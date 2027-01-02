"""Statistical assistant orchestration; isolated from the regular query API."""
from dataclasses import dataclass, field
import hashlib
import json
import logging
import os
from threading import BoundedSemaphore
from time import monotonic
from math import ceil

import psycopg
from fastapi.encoders import jsonable_encoder

from api.guards import ResponseCache
from assistant.contracts import MAX_QUESTION_CHARS, MAX_RESULT_ROWS
from assistant.groq_planner import DEFAULT_MODEL, GroqPlanner, ProviderRateLimited, ProviderFailure
from assistant.intent_checks import check_intent, preflight_intent, simple_player_plan
from assistant.presentation import FEATURE_NAME, IDENTITY, present
from assistant.quota import DEFAULT_PER_DAY, DEFAULT_PER_MINUTE, PostgresQuota
from assistant.service import PlannerUnavailable

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Reply:
    body: dict
    http_status: int = 200
    headers: dict = field(default_factory=dict)


def _reply(status, message, http_status, retry_after=None, **extra):
    headers = {"Cache-Control": "no-store"}
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return Reply({"status": status, "message": message, **extra}, http_status, headers)


class AssistantRuntime:
    """One provider call at a time, persistent quota, bounded successful-result cache."""

    def __init__(self, planner=None, quota=None, *, namespace="", clock=monotonic,
                 cache_ttl=600):
        self.planner = planner
        self.quota = quota
        self.namespace = namespace
        self.clock = clock
        self.cache = ResponseCache(ttl=cache_ttl, max_entries=128,
                                   max_bytes=4*1024*1024, max_item=128*1024,
                                   clock=clock)
        self.slot = BoundedSemaphore(1)
        self.cooldown_until = 0.0

    @classmethod
    def from_env(cls, stats_url):
        # An invalid or missing assistant setting never prevents the site starting.
        if os.getenv("AI_ENABLED", "").lower() != "true":
            return cls()
        try:
            model = os.getenv("AI_GROQ_MODEL", DEFAULT_MODEL)
            planner = GroqPlanner(model=model)
            quota_url = os.getenv("AI_QUOTA_DATABASE_URL")
            if not quota_url:
                if os.getenv("APP_ENV") == "production":
                    raise ValueError("Production needs an independent quota database role")
                quota_url = stats_url  # local development only
            if os.getenv("APP_ENV") == "production" and quota_url == stats_url:
                raise ValueError("Production quota role must be separate")
            quota = PostgresQuota(
                quota_url,
                int(os.getenv("AI_CALLS_PER_MINUTE", DEFAULT_PER_MINUTE)),
                int(os.getenv("AI_CALLS_PER_DAY", DEFAULT_PER_DAY)),
            )
            namespace = hashlib.sha256(stats_url.encode()).hexdigest() + ":" + model
            return cls(planner, quota, namespace=namespace)
        except (ValueError, PlannerUnavailable):
            logger.warning("Assistant disabled: incomplete or invalid server configuration")
            return cls()

    @property
    def enabled(self):
        return self.planner is not None and self.quota is not None

    def status(self):
        return {"enabled": self.enabled, "scope": "mens_ipl",
                "max_question_chars": MAX_QUESTION_CHARS, "max_result_rows": MAX_RESULT_ROWS,
                "feature_name": FEATURE_NAME, "identity": IDENTITY}

    def _cached(self, key):
        raw = self.cache.get(key)
        if raw is None:
            return None
        return Reply(json.loads(raw), headers={"X-Cache": "HIT", "Cache-Control": "no-store"})

    def _finish(self, result, key, source):
        code = result.get("status")
        if code == "invalid_plan":
            return Reply(result, 502, {"Cache-Control": "no-store"})
        if code not in {"ok", "clarify", "unsupported"}:
            return _reply("unavailable", "The statistical assistant is temporarily unavailable.", 503, 10)
        result = jsonable_encoder(result)
        result["plan_source"] = source
        result["presentation"] = present(result)
        raw_result = json.dumps(result, ensure_ascii=False, separators=(",", ":"),
                                allow_nan=False).encode("utf-8")
        saved = self.cache.put(key, raw_result)
        return Reply(result, headers={"X-Cache": "MISS" if saved else "BYPASS",
                                      "Cache-Control": "no-store"})

    def answer(self, request, load_catalog, execute_plan):
        if not self.enabled:
            return _reply("disabled", "The statistical assistant is not enabled. You can still use the Stats Explorer.", 503)
        # Exact trimmed question only. Don't case-fold names or rewrite the request.
        key = (self.namespace, hashlib.sha256(request.question.encode("utf-8", errors="surrogatepass")).hexdigest())
        hit = self._cached(key)
        if hit is not None:
            return hit
        if not self.slot.acquire(blocking=False):
            return _reply("busy", "I'm checking another question right now. Try again shortly.", 503, 5)
        try:
            hit = self._cached(key)
            if hit is not None:
                return hit
            # Scope and operation checks can answer locally, even during quota
            # exhaustion. No provider reservation is needed for these replies.
            catalog = load_catalog()
            early = preflight_intent(request.question, catalog)
            if early is not None:
                early["plan_source"] = "local_guard"
                early["presentation"] = present(early)
                return Reply(early, headers={"X-Cache": "BYPASS", "Cache-Control": "no-store"})
            local = simple_player_plan(request.question, catalog)
            if local is not None:
                # Same strict plan boundary, read-only connection and cache as
                # the model route, without a provider request or quota charge.
                return self._finish(execute_plan(local, catalog), key, "local_query")
            remaining = ceil(self.cooldown_until - self.clock())
            if remaining > 0:
                return _reply("quota_exhausted", "The AI provider needs a breather. Try again later, or use the Stats Explorer.", 429,
                              remaining, reason="provider_limit")
            try:
                reservation = self.quota.reserve()
            except psycopg.Error as exc:
                logger.warning("Assistant quota unavailable: %s", type(exc).__name__)
                return _reply("unavailable", "The assistant cannot check its allowance right now. The Stats Explorer is still available.", 503, 10)
            if not reservation.allowed:
                return _reply("quota_exhausted", "The assistant has reached its current free-use allowance. Try again later or use the Stats Explorer.", 429,
                              reservation.retry_after, reason="local_limit")
            try:
                raw = self.planner.plan(request.question, catalog)
            except ProviderRateLimited as exc:
                self.cooldown_until = self.clock() + exc.retry_after
                return _reply("quota_exhausted", "The AI provider has reached its allowance. Try again later or use the Stats Explorer.", 429,
                              exc.retry_after, reason="provider_limit")
            except ProviderFailure as exc:
                diagnostic = {"reason": exc.code}
                if exc.http_status is not None:
                    diagnostic["provider_http_status"] = exc.http_status
                if exc.provider_code is not None:
                    diagnostic["provider_code"] = exc.provider_code
                if exc.tool_diagnostic is not None:
                    diagnostic["tool_diagnostic"] = exc.tool_diagnostic
                logger.warning("Assistant provider failure: %s | HTTP=%s | code=%s | tool=%s",
                               exc.code, exc.http_status, exc.provider_code, exc.tool_diagnostic)
                return _reply("unavailable", "The statistical assistant is temporarily unavailable. Use the Stats Explorer directly.", 503, 10, **diagnostic)
            except PlannerUnavailable:
                logger.warning("Assistant provider unavailable")
                return _reply("unavailable", "The statistical assistant is temporarily unavailable. Use the Stats Explorer directly.", 503, 10, reason="provider_unavailable")
            # Only after completing the provider call: execute with a read-only
            # connection supplied by the API. All query validation still applies.
            mismatch = check_intent(request.question, raw, catalog)
            if mismatch is not None:
                # Never execute or cache a conflicting plan. A user may retry
                # manually within the same persistent allowance.
                mismatch["plan_source"] = "model_guard"
                mismatch["presentation"] = present(mismatch)
                return Reply(mismatch, headers={"X-Cache": "BYPASS", "Cache-Control": "no-store"})
            return self._finish(execute_plan(raw, catalog), key, "model")
        finally:
            self.slot.release()

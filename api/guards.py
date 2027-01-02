"""Small, process-local safeguards for the single-worker public statistics API."""
from collections import OrderedDict
from math import ceil
from threading import Lock
from time import monotonic

from starlette.responses import JSONResponse


class ResponseCache:
    """Thread-safe LRU with absolute TTL and byte/entry limits. No mutable results."""
    def __init__(self, ttl=300, max_entries=512, max_bytes=16*1024*1024,
                 max_item=256*1024, clock=monotonic):
        self.ttl, self.max_entries, self.max_bytes = ttl, max_entries, max_bytes
        self.max_item, self.clock = max_item, clock
        self.items = OrderedDict()
        self.bytes = 0
        self.lock = Lock()

    def _remove(self, key):
        _, value = self.items.pop(key)
        self.bytes -= len(value)

    def get(self, key):
        with self.lock:
            if key not in self.items:
                return None
            expires, value = self.items[key]
            if expires <= self.clock():
                self._remove(key)
                return None
            self.items.move_to_end(key)
            return value

    def put(self, key, value):
        if self.ttl <= 0 or len(value) > min(self.max_item, self.max_bytes):
            return False
        with self.lock:
            if key in self.items:
                self._remove(key)
            now = self.clock()
            for expired in [k for k, (t, _) in self.items.items() if t <= now]:
                self._remove(expired)
            self.items[key] = (now + self.ttl, value)
            self.bytes += len(value)
            while len(self.items) > self.max_entries or self.bytes > self.max_bytes:
                self._remove(next(iter(self.items)))
        return True

    def clear(self):
        with self.lock:
            self.items.clear()
            self.bytes = 0


class RequestBudget:
    """Fixed windows with a shared cap and bounded per-peer state.
    Peer address is taken from ASGI, not arbitrary forwarding headers.
    """
    def __init__(self, per_peer=180, total=360, interval=60, max_peers=2048,
                 clock=monotonic):
        self.per_peer, self.total, self.interval = per_peer, total, interval
        self.max_peers, self.clock = max_peers, clock
        self.lock = Lock()
        self.window = -1
        self.peers = {}
        self.count = 0

    def allow(self, peer):
        now = self.clock()
        window = int(now // self.interval)
        with self.lock:
            if window != self.window:
                self.window = window
                self.peers.clear()
                self.count = 0
            count = self.peers.get(peer, 0)
            if (self.count >= self.total or count >= self.per_peer
                    or (peer not in self.peers and len(self.peers) >= self.max_peers)):
                return False, max(1, ceil((window+1)*self.interval-now))
            self.count += 1
            self.peers[peer] = count + 1
            return True, 0


class RequestGuard:
    """Limit rate and cap actual incoming POST bytes (even without Content-Length)."""
    def __init__(self, app, budget, max_body=16*1024, assistant_budget=None):
        self.app, self.budget, self.max_body = app, budget, max_body
        self.assistant_budget = assistant_budget

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope["path"] != "/health/live":
            peer = scope.get("client") or ("unknown", 0)
            path = scope["path"]
            limiter = self.assistant_budget if self.assistant_budget is not None and (
                path == "/assistant" or path.startswith("/assistant/")) else self.budget
            allowed, retry = limiter.allow(peer[0])
            if not allowed:
                await JSONResponse({"detail": "Too many requests. Please wait and try again."},
                                   status_code=429, headers={"Retry-After": str(retry),
                                                             "Cache-Control": "no-store"})(scope, receive, send)
                return
        if scope["method"] == "POST":
            body = bytearray()
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                chunk = message.get("body", b"")
                if len(body) + len(chunk) > self.max_body:
                    await JSONResponse({"detail": "Request body is too large."},
                                       status_code=413)(scope, receive, send)
                    return
                body.extend(chunk)
                if not message.get("more_body", False):
                    break
            delivered = False

            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(body), "more_body": False}
                return await receive()
            await self.app(scope, replay, send)
            return
        await self.app(scope, receive, send)

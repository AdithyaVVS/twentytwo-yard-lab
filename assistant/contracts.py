"""Strict boundary between untrusted model output and the statistics engine.

A planner proposes a single typed action. It never proposes SQL or statistical
values. The same StatsQuery used by the existing API is nested in both data actions.
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from pydantic import (
    BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter,
    ValidationError, model_validator,
)

from query.metrics import METRICS, UNSORTABLE
from query.spec import StatsQuery

MAX_QUESTION_CHARS = 500
MAX_PLAN_BYTES = 8192
MAX_RESULT_ROWS = 20

Discipline = Literal["batting", "bowling"]
ClarifyReason = Literal[
    "ambiguous_metric", "ambiguous_discipline", "ambiguous_filter",
    "missing_minimum", "player_name_needed", "other",
]
UnsupportedReason = Literal[
    "other_format", "unsupported_statistic", "unsupported_operation",
    "out_of_scope",
]

QuestionText = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=3, max_length=MAX_QUESTION_CHARS
)]
PlayerName = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=2, max_length=80
)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AssistantRequest(StrictModel):
    question: QuestionText


class Coverage(StrictModel):
    first_season: int
    last_season: int
    latest_match: date
    source: Literal["Cricsheet"] = "Cricsheet"

    @model_validator(mode="after")
    def ordered(self):
        if self.first_season > self.last_season:
            raise ValueError("Invalid dataset coverage")
        return self


class Catalog(StrictModel):
    """Trusted server data, NOT a model-supplied action argument."""
    coverage: Coverage
    teams: tuple[str, ...]
    grounds: tuple[str, ...]
    # Local-only registry names. Duplicate names remain ambiguous at execution.
    player_names: tuple[str, ...] = ()

    @classmethod
    def from_meta(cls, meta: dict, *, player_names=()) -> Catalog:
        # The existing /meta is the source of truth; ignore its unrelated counts.
        coverage = meta["coverage"]
        latest = coverage["latest_match"]
        if isinstance(latest, str):
            latest = date.fromisoformat(latest)
        return cls(
            coverage=Coverage(
                first_season=coverage["first_season"],
                last_season=coverage["last_season"],
                latest_match=latest,
                source=coverage["source"],
            ),
            teams=tuple(meta["teams"]),
            grounds=tuple(meta["grounds"]),
            player_names=tuple(player_names),
        )


class QueryAction(StrictModel):
    query: StatsQuery

    @model_validator(mode="after")
    def bounded_query(self):
        q = self.query
        if q.limit > MAX_RESULT_ROWS or q.offset != 0:
            raise ValueError("Assistant queries return at most 20 rows, from offset zero")
        # Require the planner to choose an explicit, supported metric.
        if q.sort_by not in METRICS[q.discipline] or q.sort_by in UNSORTABLE:
            raise ValueError("Select an explicit sortable metric for the discipline")
        return self


class RankingPlan(QueryAction):
    action: Literal["rankings"]


class PlayerStatsPlan(QueryAction):
    action: Literal["player_stats"]
    player_name: PlayerName


class MetricPlan(StrictModel):
    action: Literal["metric_definition"]
    discipline: Discipline
    metric: Annotated[str, StringConstraints(min_length=1, max_length=64)]

    @model_validator(mode="after")
    def known_metric(self):
        if self.metric not in METRICS[self.discipline]:
            raise ValueError("Unknown metric")
        return self


class ClarifyPlan(StrictModel):
    action: Literal["clarify"]
    reason: ClarifyReason


class UnsupportedPlan(StrictModel):
    action: Literal["unsupported"]
    reason: UnsupportedReason


Plan = Annotated[
    RankingPlan | PlayerStatsPlan | MetricPlan | ClarifyPlan | UnsupportedPlan,
    Field(discriminator="action"),
]
PLAN_ADAPTER = TypeAdapter(Plan)


class InvalidPlan(ValueError):
    """Provider returned something the assistant cannot safely execute."""


def parse_plan(raw: str) -> Plan:
    # The adapter remains the single entry point for untrusted planner output.
    if not isinstance(raw, str) or len(raw.encode("utf-8", errors="replace")) > MAX_PLAN_BYTES:
        raise InvalidPlan("Invalid assistant plan")
    try:
        return PLAN_ADAPTER.validate_json(raw, strict=True)
    except ValidationError:
        # Do not expose arbitrary model text, secret-looking fields, or tracebacks.
        raise InvalidPlan("Invalid assistant plan") from None


def plan_schema() -> dict:
    """Export schema for provider/prompt integration; server validation is mandatory."""
    return PLAN_ADAPTER.json_schema()

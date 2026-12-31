"""The one description of a statistics question, shared by the API and (later) the assistant."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Result = Literal["won", "lost", "tied", "no result"]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season_from: int | None = None
    season_to: int | None = None
    team: str | None = None            # the side the player was playing for
    opposition: str | None = None
    ground: str | None = None
    innings: Literal[1, 2] | None = None
    results: list[Result] | None = Field(None, min_length=1)  # for the player's side
    playoffs: bool | None = None
    positions: list[int] | None = Field(None, min_length=1)   # batting only


class Qualification(BaseModel):
    """Minimums, applied to the figures left after filtering."""
    model_config = ConfigDict(extra="forbid")

    innings: int | None = Field(None, ge=0)
    runs: int | None = Field(None, ge=0)     # scored (batting) or conceded (bowling)
    balls: int | None = Field(None, ge=0)    # faced (batting) or bowled (bowling)
    wickets: int | None = Field(None, ge=0)  # bowling only


class StatsQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    discipline: Literal["batting", "bowling"]
    group_by: Literal["player", "player_season"] = "player"
    filters: Filters = Field(default_factory=Filters)
    minimum: Qualification = Field(default_factory=Qualification)
    sort_by: str | None = None         # defaults to runs (batting) or wickets (bowling)
    order: Literal["asc", "desc"] = "desc"
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0)

    @model_validator(mode="after")
    def check_discipline(self):
        if self.discipline == "batting" and self.minimum.wickets is not None:
            raise ValueError("minimum.wickets applies to bowling only")
        if self.discipline == "bowling" and self.filters.positions is not None:
            raise ValueError("filters.positions applies to batting only")
        return self

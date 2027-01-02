"""The one description of a statistics question, shared by the API and (later) the assistant."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Result = Literal["won", "lost", "tied", "no result"]


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")

    season_from: int | None = Field(None, ge=1900, le=2200)
    season_to: int | None = Field(None, ge=1900, le=2200)
    team: str | None = Field(None, max_length=160)            # the side the player was playing for
    opposition: str | None = Field(None, max_length=160)
    ground: str | None = Field(None, max_length=160)
    innings: Literal[1, 2] | None = None
    results: list[Result] | None = Field(None, min_length=1, max_length=16)  # for the player's side
    playoffs: bool | None = None
    positions: list[Annotated[int, Field(ge=1, le=20)]] | None = Field(None, min_length=1, max_length=20)   # batting only


class Qualification(BaseModel):
    """Minimums, applied to the figures left after filtering."""
    model_config = ConfigDict(extra="forbid")

    innings: int | None = Field(None, ge=0, le=2147483647)
    runs: int | None = Field(None, ge=0, le=2147483647)     # scored (batting) or conceded (bowling)
    balls: int | None = Field(None, ge=0, le=2147483647)    # faced (batting) or bowled (bowling)
    wickets: int | None = Field(None, ge=0, le=2147483647)  # bowling only


class StatsQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    discipline: Literal["batting", "bowling"]
    group_by: Literal["player", "player_season"] = "player"
    filters: Filters = Field(default_factory=Filters)
    minimum: Qualification = Field(default_factory=Qualification)
    sort_by: str | None = Field(None, max_length=64)         # defaults to runs (batting) or wickets (bowling)
    order: Literal["asc", "desc"] = "desc"
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=100000)

    @model_validator(mode="after")
    def check_discipline(self):
        if (self.filters.season_from is not None and self.filters.season_to is not None
                and self.filters.season_from > self.filters.season_to):
            raise ValueError("season_from cannot be after season_to")
        if self.filters.team and self.filters.team == self.filters.opposition:
            raise ValueError("team and opposition must be different")
        if self.discipline == "batting" and self.minimum.wickets is not None:
            raise ValueError("minimum.wickets applies to bowling only")
        if self.discipline == "bowling" and self.filters.positions is not None:
            raise ValueError("filters.positions applies to batting only")
        return self

"""Contracts for the simulation and its providers."""
from datetime import date
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

Period = Literal["morning", "afternoon", "evening"]
PERIODS: tuple[Period, ...] = ("morning", "afternoon", "evening")


class Character(BaseModel):
    key: str
    name: str
    role: str


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    town: str
    key: str
    label: str
    source: str | None = None
    through: date | None = None
    start: date
    days: int
    periods: tuple[Period, ...]
    status: Literal["not_started"] = "not_started"
    cast: list[Character]
    places: dict[str, str]


class Perception(BaseModel):
    resident: Character
    day: date
    period: Period
    memory: tuple[str, ...]


class Intent(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", revalidate_instances="always",
                              str_strip_whitespace=True, str_min_length=1)
    actor: str
    place: str
    action: str


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", revalidate_instances="always", strict=True,
                              str_strip_whitespace=True, str_min_length=1)
    facts: list[str]
    fact_actors: list[str] | None = None
    observations: dict[str, list[str]]
    caused_by: list[int]


class CharacterWriter(Protocol):
    async def propose(self, view: Perception) -> Intent: ...


class WorldModeller(Protocol):
    async def resolve(self, state: dict, intents: tuple[Intent, ...]) -> Decision: ...

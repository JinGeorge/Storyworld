"""Contracts only. Providers and the scheduler are deliberately unbound."""
from datetime import date
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

Period = Literal["morning", "afternoon", "evening"]


class Character(BaseModel):
    key: str
    name: str
    role: str


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")
    town: str
    source: str
    through: date
    start: date
    days: int = 7
    periods: tuple[Period, ...] = ("morning", "afternoon", "evening")
    status: Literal["not_started"] = "not_started"
    cast: list[Character]
    places: dict[str, str]


class Perception(BaseModel):
    resident: Character
    day: date
    period: Period
    memory: tuple[str, ...]


class Intent(BaseModel):
    actor: str
    place: str
    action: str


class Decision(BaseModel):
    facts: list[str]
    observations: dict[str, list[str]]
    caused_by: list[int]


class CharacterWriter(Protocol):
    async def propose(self, view: Perception) -> Intent: ...


class WorldModeller(Protocol):
    async def resolve(self, state: dict, intents: tuple[Intent, ...]) -> Decision: ...

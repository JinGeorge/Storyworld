"""Load a story by key. Only the public Scenario projection goes to setup."""
import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import alderwick
from .domain import Character, Period, Scenario

DEFAULT = alderwick.KEY
STORIES = alderwick.ROOT / "stories"


class Role(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)
    name: str
    role: str
    brief: str
    aliases: dict[str, str] = Field(default_factory=dict)


class Story(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)
    key: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]*$")
    title: str
    label: str
    setting: str
    start: date
    days: int = Field(gt=0)
    periods: list[Period] = Field(min_length=1)
    places: dict[str, str] = Field(min_length=1)
    residents: dict[str, Role] = Field(min_length=1)
    modeller: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_references(self):
        if len(set(self.periods)) != len(self.periods):
            raise ValueError("Duplicate periods")
        for person in self.residents.values():
            if set(person.aliases.values()) - self.places.keys():
                raise ValueError("Unknown alias destination")
        return self

    def snapshot(self) -> dict:
        state = self.model_dump(mode="json")
        for key, person in state["residents"].items():
            person["key"] = key
        state.update(history_length=0, period=self.periods[0])
        return {"state": state, "events": []}


def definition(key: str) -> Story:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key):
        raise FileNotFoundError(key)
    story = Story.model_validate_json((STORIES / key / "story.json").read_bytes())
    if story.key != key:
        raise ValueError("Story key does not match its folder")
    return story


def snapshot(key: str) -> dict:
    if key == DEFAULT:
        return alderwick.reconstruct()
    return definition(key).snapshot()


def scenario(key: str) -> Scenario:
    if key == DEFAULT:
        return alderwick.preview(alderwick.SOURCE)
    story = definition(key)
    return Scenario(key=key, town=story.title, label=story.label, start=story.start,
                    days=story.days, periods=tuple(story.periods), places=story.places,
                    cast=[Character(key=k, name=r.name, role=r.role)
                          for k, r in story.residents.items()])


def restore(key: str, state: dict) -> dict:
    # Pre-Phase 1 saves had no embedded story identity or schedule.
    if key == alderwick.KEY and "key" not in state:
        return {**state, **alderwick.METADATA}
    if state.get("key") != key:
        raise ValueError("Saved story key mismatch")
    return state

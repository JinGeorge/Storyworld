"""Advance a saved Alderwick week one simultaneous turn at a time."""
import asyncio
from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .domain import DAYS, PERIODS, CharacterWriter, Decision, Intent, Perception, Period, WorldModeller
from .runs import monday_view


class StaleTurn(RuntimeError):
    """Another worker committed the same slot while providers were running."""


@dataclass(frozen=True)
class Slot:
    seq: int
    day: date
    period: Period


def _slot(initial: dict, completed: int) -> Slot | None:
    day, period = divmod(completed, len(PERIODS))
    if day >= DAYS:
        return None
    return Slot(initial["history_length"] + completed + 1,
                date.fromisoformat(initial["start"]) + timedelta(days=day), PERIODS[period])


def _load(conn: Connection, run: UUID):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT initial_state FROM runs WHERE id=%s AND world_key='alderwick'", (run,))
        row = cur.fetchone()
        if not row:
            raise LookupError("Unknown run")
        initial = row["initial_state"]
        cur.execute("""SELECT seq, story_date::text AS day, period, actor, place, outcome
                       FROM events WHERE run_id=%s ORDER BY seq""", (run,))
        history = cur.fetchall()
    baseline = initial["history_length"]
    if [e["seq"] for e in history] != list(range(1, len(history)+1)) or len(history) < baseline:
        raise ValueError("Incomplete run history")
    for i, event in enumerate(history[baseline:]):
        expected = _slot(initial, i)
        if (not expected or event["day"] != expected.day.isoformat()
                or event["period"] != expected.period or event["actor"] != "modeller"):
            raise ValueError("Unexpected turn history")
    return initial, history, _slot(initial, len(history) - baseline)


def _view(conn: Connection, run: UUID, actor: str, baseline: int, slot: Slot) -> Perception:
    opening = monday_view(conn, run, actor)
    rows = conn.execute(
        """SELECT perception FROM observations
           WHERE run_id=%s AND character_key=%s AND seq>%s AND seq<%s ORDER BY seq""",
        (run, actor, baseline, slot.seq),
    ).fetchall()
    if len(rows) != slot.seq - baseline - 1:
        raise ValueError("Incomplete turn memory")
    return Perception(resident=opening.resident, day=slot.day, period=slot.period,
                      memory=opening.memory + tuple(row[0] for row in rows))


def _commit(conn: Connection, run: UUID, slot: Slot, intents: tuple[Intent, ...], decision: Decision):
    outcome = {"intents": [i.model_dump() for i in intents], "facts": decision.facts,
               "caused_by": decision.caused_by, "fact_actors": decision.fact_actors}
    with conn.transaction(), conn.cursor() as cur:
        # The primary key claims this slot without holding locks during provider calls.
        cur.execute("""INSERT INTO events (run_id, seq, story_date, period, actor, place, outcome)
                       VALUES (%s,%s,%s,%s,'modeller','alderwick',%s)
                       ON CONFLICT (run_id,seq) DO NOTHING""",
                    (run, slot.seq, slot.day, slot.period, Jsonb(outcome)))
        if not cur.rowcount:
            raise StaleTurn("Turn already saved")
        for cause in decision.caused_by:
            cur.execute("INSERT INTO causes (run_id,effect,cause) VALUES (%s,%s,%s)",
                        (run, slot.seq, cause))
        for intent in intents:
            memory = "\n".join([f"{slot.day} {slot.period} / {intent.place}",
                                f"You attempted: {intent.action}", *decision.observations[intent.actor]])
            cur.execute("""INSERT INTO observations (run_id,seq,character_key,perception)
                           VALUES (%s,%s,%s,%s)""", (run, slot.seq, intent.actor, memory))


async def advance(conn: Connection, run: UUID, writers: dict[str, CharacterWriter],
                  modeller: WorldModeller) -> Slot | None:
    """Return the committed slot, or None when the seven days are complete."""
    with conn.transaction():
        initial, history, slot = _load(conn, run)
        if slot is None:
            return None
        cast = initial["residents"]
        if writers.keys() != cast.keys():
            raise ValueError("Expected one writer for each resident")
        views = {k: _view(conn, run, k, initial["history_length"], slot) for k in cast}

    async with asyncio.TaskGroup() as group:
        tasks = {k: group.create_task(writers[k].propose(view)) for k, view in views.items()}
    proposals = []
    for actor, task in tasks.items():
        intent = Intent.model_validate(task.result())
        place = cast[actor]["aliases"].get(intent.place, intent.place)
        if intent.actor != actor or place not in initial["places"]:
            raise ValueError(f"Invalid actor or destination for {actor}")
        proposals.append(intent.model_copy(update={"place": place}))
    intents = tuple(proposals)
    state = {"initial": initial, "history": history, "day": slot.day.isoformat(),
             "period": slot.period, "seq": slot.seq}
    decision = Decision.model_validate(await modeller.resolve(state, intents))
    if (not decision.facts or decision.observations.keys() != views.keys()
            or not all(decision.observations.values())):
        raise ValueError("Expected resolved facts and an observation for each resident")
    if decision.fact_actors is not None and (
        len(decision.fact_actors) != len(decision.facts) or set(decision.fact_actors) != views.keys()
    ):
        raise ValueError("Expected an actor for every scene and coverage of the cast")
    causes = decision.caused_by
    if len(set(causes)) != len(causes) or any(c < 1 or c >= slot.seq for c in causes):
        raise ValueError("Causes must reference distinct earlier events")
    _commit(conn, run, slot, intents, decision)
    return slot

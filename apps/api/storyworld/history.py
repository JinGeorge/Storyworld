"""Reader projection for recorded periods. Never send this to a writer."""
from uuid import UUID

from .scheduler import _load


def history(conn, run: UUID) -> dict:
    initial, events, _ = _load(conn, run)
    baseline = initial["history_length"]
    observations = {(seq, key): text for seq, key, text in conn.execute(
        "SELECT seq,character_key,perception FROM observations WHERE run_id=%s AND seq>%s",
        (run, baseline))}
    periods = []
    for event in events[baseline:]:
        outcome = event["outcome"]
        actors = outcome.get("fact_actors")
        moments = []
        for intent in outcome["intents"]:
            key = intent["actor"]
            facts = [fact for i, fact in enumerate(outcome["facts"]) if not actors or actors[i] == key]
            prefix = f"{event['day']} {event['period']} / {intent['place']}\nYou attempted: {intent['action']}\n"
            moments.append(dict(actor=key, place=initial["places"][intent["place"]],
                                action=intent["action"], outcome="\n".join(facts),
                                learned=observations[event["seq"], key].removeprefix(prefix),
                                start=event["period"].capitalize(), end="", thought=None, reply=None))
        periods.append(dict(date=event["day"], period=event["period"].capitalize(), events=moments))
    return dict(town=initial["title"], label=initial["label"], key=initial["key"],
                archive=initial.get("archive"), days=periods, people={
        k: dict(name=r["name"], role=r["role"], bio=r["brief"]) for k, r in initial["residents"].items()
    })

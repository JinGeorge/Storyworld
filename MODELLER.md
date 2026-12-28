# Running an episode with Codex

Use this procedure when asked to run a Storyworld episode. You are the single world modeller. The three writers work independently. You own all NPCs, physical events, evidence, time, and the canonical third-person text. A writer owns their lead’s choices, voice and private interpretation.

## Start or resume

1. For a fresh take, run `node world.js start take-02` with the requested new folder. Pick a free name if none is specified. Only the opening world is copied. For a resume, use the existing take and check whether `pending.json` already contains moves.
2. Read that take’s `world.json` and run `node world.js check --dir=take-02`. Treat `modeller`, NPC briefs, item locations and character secrets as backstage information. Never use a previous take’s ending to guide a fresh take.
3. Use the actual take folder instead of `take-02` in every command below. Stop when the clock reaches the last entry. If an interruption lost the agents, re-create their roles from the current briefs.

## Each turn

**Collect independent moves.** Run each command separately.

```powershell
node world.js brief mara --dir=take-02
node world.js brief daniel --dir=take-02
node world.js brief elias --dir=take-02
```

Spawn one subagent per writer with `fork_turns="none"` and only that writer’s brief. Keep these same three agents across turns with follow-ups. Never send the world file, reader, unused intentions, private prose or other agents’ messages wholesale. For returning writers the final observation and time update suffice if they still have their own history. Keep all writers off tools and files. Collect all three moves before showing anyone a consequence. If a move asserts someone else’s decision, ask its writer to restate it as an attempt.

**Stage the scene.** In the take folder write `pending.json` with the turn’s start time and a `moves` object keyed by writer ID. Each value is the writer’s returned JSON verbatim. Run `node world.js stage --dir=take-02`. These groups show who intends to be in the same place.

Check access and travel before finalising moves. If a writer cannot enter a proposed room, explain the obstacle privately and ask for a feasible destination and revised attempt. Characters can affect each other by telephone, noise or evidence even in separate locations. Avoid creating a meeting solely to increase the encounter count.

**Invite responses.** When one writer’s attempted action materially affects another, tell each involved writer only what they perceive, including relevant spoken words. Request a brief first-person response. Handle the NPCs yourself. Keep private motives out of dialogue unless the writer chooses to reveal them. If two attempts cannot both succeed, consider timing, access and established facts. Ask for a reaction to the obstacle or a corrected line if resolution would change a writer’s voluntary choice. Leave a contested outcome open when the evidence cannot settle it. There is no automatic approval step.

**Record the outcome.** Add the following fields to `pending.json`. Use the scene order in which the reader should encounter the events.

| Field | Contents |
| --- | --- |
| `time`, `title` | Clock entry at the start of the turn, and a short chapter title. |
| `moves` | All three original objects containing `to`, `attempt` and `pov`. |
| `replies` | Optional map of participating writer IDs to their actual words or gestures. |
| `scenes` | Array of objects with `at`, `text` and `observed`. Give every occupied destination a scene. Multiple cuts to the same place are fine. |
| `private` | Optional map from a writer ID to a fact or message only they perceived. |
| `changes` | Ordered array of triples such as `["master","mara","len"]`. Use `[]` if nothing changed. |

`text` is the shared literary account. `observed` is the factual update for **every** lead at that destination. Use neutral phrasing and name the actor when more than one is present. Put whispers, discoveries made before another lead entered, and one-sided calls in `private`. Make clear whether a claim is testimony or verified fact. Preserve the writers’ original prose in `moves` and respect their words when weaving the scene.

The engine places leads at their chosen destinations first. Apply NPC travel and item transfers in the order they occur there. A carried object follows its holder. A handoff requires co-location, and the current owner must match the recorded source. Only the modeller writes the pending file or commits turns.

```powershell
node world.js commit --dir=take-02
node world.js check --dir=take-02
```

A successful commit archives a numbered turn and removes the pending draft. If validation fails, correct the cause in the draft and retry. Repeat until the final time. Run `node world.js render --dir=take-02` and return links to `index.html` and `episode.md`, plus one observation about how the independent choices interacted.

# Storyworld

### Storyworld Explorer

Start the API and web app as described below, then open [Explorer](http://localhost:3000/explorer). Pick a day and an event to inspect its action, private thought, outcome and observation. **Follow character** keeps one resident selected across days. Playback advances a day every six seconds and stops on Sunday. This view uses the read-only Experiment 02 archive. Its API includes private journal entries for readers and must stay separate from agent prompts.

Can a shared world produce a story when each character follows their own plans? Storyworld explores that question with three independent AI writers and one world modeller. The first two experiments are complete. The interactive simulator is in development.

## v0.1 simulator scaffold

The read-only preview loads the seven saved Alderwick days and displays the cast, locations and proposed next week. The previous experiment files remain the source of truth. No model credentials or database are needed to preview the setup.

### Local development

Dependencies are installed in this workspace. In separate PowerShell terminals at the repository root, run `./dev.ps1 api` and `./dev.ps1 web`. Visit [the setup screen](http://127.0.0.1:3000) or [API documentation](http://127.0.0.1:8000/docs). Use Ctrl+C in each terminal to stop. Run `./dev.ps1 test` for the original checks, API tests and TypeScript checks. Stop the development frontend before running `./dev.ps1 build`.

For a clean installation use Node 22 or newer, npm 10 or newer, Python 3.12 or newer and uv. From the root:

```sh
uv sync --project apps/api --locked
npm ci --prefix apps/web
```

On other platforms start the API from `apps/api` with `uv run uvicorn storyworld.main:app` and the frontend from `apps/web` with `npm run dev`. The web server reads `STORYWORLD_API_URL` from its environment, defaulting to local port 8000. No client credentials are used.

### Project boundaries

- [Web](apps/web/app/page.tsx) renders a server-side Next.js preview from the FastAPI scenario endpoint.
- [API](apps/api/storyworld/main.py) checks the source dates and cast. Its response excludes private briefs and previous turns.
- [Agent contracts](apps/api/storyworld/domain.py) define a character's perception, proposed action and the modeller's decision. The scheduler supports manual entries and scripted rehearsals. Live model providers are pending.
- [Database](db/001_init.sql) defines runs, ordered events, links to earlier causes and private observations. For optional local PostgreSQL, copy `.env.example` to `.env`, set a local password, and run `docker compose up -d db`. The schema initializes an empty volume on first start. The service uses port 5433 on loopback. `docker compose down` preserves the volume. The preview does not write to it.

### Add a story

Copy [the two-character example](stories/relay-test/story.json) to `stories/<key>/story.json` and change its `key` to match the folder. Use lowercase letters, digits, hyphens and underscores. The key `alderwick` is reserved for the archive adapter. A standalone story starts at event 1 with no imported history.

- Set the title, label, shared setting, ISO start date and number of days. List the daily periods in play order. The supported values are morning, afternoon and evening, each at most once.
- Define place keys and display names. Each character in `residents` has a name, role, brief and optional aliases referring to place keys. The modeller receives the entire state, including the optional `modeller` instructions.
- Open `/?story=relay-test` for the example setup or request `GET /api/scenarios/relay-test`. Setup excludes private briefs and modeller instructions. Explorer is an all-perspectives reader, including character briefs.
- Run `./dev.ps1 seed relay-test` or `uv run python -m storyworld.runs --story relay-test` from the API directory for the Python command. Use the returned run ID with verify, brief, rehearse, manual and Explorer. Supply one manual entry per character. The next sequence is printed by rehearse.
- Each run stores its own configuration. Editing a definition affects future seeds. Existing Alderwick runs recover their original metadata in memory without database migrations.

### Start a Monday run

Once the local database above is configured, run these commands from the repository root in PowerShell. Use a plain, unquoted password in the local `.env` file or set `STORYWORLD_DATABASE_URL` to override the local connection.

```powershell
docker compose up -d --wait db
./dev.ps1 seed
./dev.ps1 verify <run-uuid>
```

Replace `<run-uuid>` with the ID printed by seed. Each seed creates an independent run. Verify reopens the saved Monday morning views without reading the archive or advancing time. On other platforms set `STORYWORLD_DATABASE_URL` and run `uv run python -m storyworld.runs` from `apps/api`, adding `--verify <run-uuid>` to check a run.

[The importer](snapshot.js) replays Experiment 02 through Sunday 18 May 2025. It keeps all 64 visits and orders the 21 focal events by date and local start time. Afternoon begins at noon and evening at 18:00. The last recorded stops do not establish overnight locations. The pending list is manually reviewed against the source days and must be reviewed again if the story changes.

[Run storage](apps/api/storyworld/runs.py) saves the snapshot, events and observations in one transaction. The first new event will be sequence 22. Use `opening_view(conn, run_id, actor)` for an opening perspective. The scheduler adds later observations for each subsequent turn. The snapshot and reader history contain private information across the cast. The setup page remains a preview independent of saved runs.

Set `STORYWORLD_TEST_DATABASE_URL` to run PostgreSQL tests with `./dev.ps1 test`. They create temporary schemas inside rolled-back transactions. Pull request CI provides its own database.

### Record a manual turn

Use `./dev.ps1 brief <run-uuid> janet` to read Janet's current view. Repeat separately for `janice` and `diane`. Give each writer only their own view. Collect all three attempts before deciding outcomes. The modeller reviews the attempts and writes a local JSON file under `.cache`. The first turn uses sequence 22. Increase it by one per period.

```json
{
  "run": "<run-uuid>",
  "seq": 22,
  "entries": {
    "janet": {"place":"work","action":"I check my thread.","outcome":"Janet found a full reel.","learned":"You have a full reel."},
    "janice": {"place":"home","action":"I look for my keys.","outcome":"The keys were in her bag.","learned":"Your keys are in your bag."},
    "diane": {"place":"home","action":"I open my sewing box.","outcome":"Diane lifted the lid.","learned":"The box is open."}
  },
  "caused_by": []
}
```

Replace both UUID placeholders with the same run ID. Use place keys or the resident's home/work aliases. List only earlier event numbers that caused this turn in `caused_by`. Run `./dev.ps1 manual <run-uuid> .cache/turn.json` to commit one period. Reusing a stale sequence fails. The file and the reader view contain multiple perspectives and must stay separate from writer inputs.

With the API and web servers running, open `/explorer?run=<run-uuid>` for playback. The plain `/explorer` route retains Experiment 02. Use the local API only on loopback. Run history has no authentication.

### Rehearse the next turn

Run `./dev.ps1 rehearse <run-uuid>` to exercise the next slot with scripted writers and a scripted modeller. The rehearsal rolls back every write. Live model providers are still pending.

The [scheduler](apps/api/storyworld/scheduler.py) exposes `await advance(conn, run_id, writers, modeller)`. Pass an idle psycopg connection, a UUID, a dictionary of independent writers keyed by resident, and a world modeller. Each writer receives only their own view. All three propose concurrently before the modeller sees the combined intents, initial snapshot and ordered event history. The modeller must distinguish attempted actions from resolved facts and keep each observation appropriate for its recipient.

One resolved period creates one event containing the three intents and shared facts, with separate causal links and private observations. The next call resumes from saved history. The saved schedule determines the next date and period. After the final period the function returns `None`. A failed turn can be retried. A competing save raises `StaleTurn` so the caller can discard its proposals and check the new time before continuing.

## Experiment 02 · A Week in Alderwick

[Seven days](alderwick/episode.md) · [Interactive reader](alderwick/index.html) · [Findings and limits](alderwick/findings.md)

Run `node world.js check --dir=alderwick` to replay the calendar and `node world.js render --dir=alderwick` to rebuild both editions. Each day records one choice per resident and timed stops. The simulator checks the actual addresses and intervals before considering encounters.

## Experiment 01 · The Long Table

One world modeller runs a shared clock, plays every NPC and writes the scenes. Three independent Codex subagents each write one protagonist. The first run produced **The Long Table**, a short mystery set during the Saltmere Hotel’s final hour.

[Read the shared story](story/episode.md) · [Open the offline reader](story/index.html) · [Modeller instructions](MODELLER.md)

Open `story/index.html` in a browser to move between the four chapters. Switch to a name to see that writer’s private prose, proposed action and encounter reply. Expand “What … learned” for the information carried forward. All three perspectives are in the reader, so keep it away from the writers during a run.

| Writer | Character | Starting pressure |
| --- | --- | --- |
| Mara | Desk clerk | Keep a promise to a missing guest through the last shift. |
| Daniel | Reporter | Verify a story without betraying another source. |
| Elias | Heir to a photographic archive | Recover a missing proof before the collection is sold. |

The modeller owns Len, the porter, and Iris, the missing guest. Four fifteen-minute turns run from 18:00 until the 19:00 launch. For example, a phone call initiated by Daniel at the desk becomes a ringing phone heard through a locked door by Elias. His brief omits the caller’s identity.

## Run it again

In this workspace, give Codex this instruction.

> Follow MODELLER.md and run a fresh Saltmere episode in take-02. Be the world modeller. Use three independent subagents for Mara, Daniel and Elias. Finish the hour and render both editions.

Codex provides the four agents. The local Node.js commands prepare individual prompts, group encounters, validate records and render the story. They do not call a model or launch agents on their own. Node 14.16 or newer suffices, with no packages, server or API key required for the local tools.

```powershell
node world.js check
node world.js render
node test.js
```

The first two commands replay the completed example in `story/`. The tests use a temporary run. To start a different take, copy only the initial conditions with `node world.js start take-02`, then add `--dir=take-02` to each subsequent command. An existing folder is never overwritten by `start`.

## What the experiment covers

Each writer received a separate context and sent an action plus a diary entry before the modeller resolved that turn. There were twelve independent moves and eight short encounter replies. Each pair met at least once. The world rules supplied a shared mystery and a timed phone call. The writers chose their own routes and responses.

The opening rounds were coordinated in conversation and recorded in the turn files as the tools were built. The last round used the generated information for each writer and the staging and commit commands. The complete episode replays from the saved records.

This prototype checks times, destinations, missing writers, scene coverage and physical custody of tracked objects. The modeller decides what a character could plausibly see, whether a locked door opens, how to settle conflicting attempts and which claims are trustworthy. Location groups are potential encounters. The tools cannot detect a secret accidentally written into a public observation. Separation is by prompt and agent instructions, with all source files in one workspace.

A useful next experiment would give two characters conflicting reasons to take the same object. This run featured a voluntary handoff, so it did not test a contested outcome or a writer veto.

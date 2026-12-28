export const dynamic = "force-dynamic";

type Scenario = {
  town: string;
  source: string;
  through: string;
  start: string;
  days: number;
  periods: string[];
  places: Record<string, string>;
  cast: { key: string; name: string; role: string }[];
};

async function preview(): Promise<Scenario | null> {
  const base = process.env.STORYWORLD_API_URL ?? "http://127.0.0.1:8000";
  try {
    const response = await fetch(base + "/api/scenarios/alderwick", {
      cache: "no-store", signal: AbortSignal.timeout(4000)
    });
    return response.ok ? await response.json() : null;
  } catch { return null; }
}

function date(value: string) {
  return new Date(value).toLocaleDateString("en-GB", {
    timeZone: "UTC", day: "numeric", month: "long", year: "numeric"
  });
}

export default async function Home() {
  const world = await preview();
  return <main>
    <header><strong>Storyworld</strong><small>Simulator · v0.1</small></header>
    {!world ? <section><h1>Preview unavailable</h1>
      <p>Check the Storyworld API and the seven Alderwick source files, then reload.</p></section> :
      <>
        <section><small>Experiment 03 &nbsp; / &nbsp; Not started</small>
          <h1>{world.town}</h1>
          <p>{world.source} ended on {date(world.through)}. The next week is ready for setup.</p>
        </section>
        <div className="grid">
          <div><h2>Residents</h2>{world.cast.map((person, index) =>
            <div className="person" key={person.key}>
              <small>0{index+1}</small><div>{person.name}<span>{person.role}</span></div>
            </div>)}</div>
          <aside><h2>Proposed schedule</h2>
            <p>{date(world.start)}</p>
            <span>{world.days} days · {world.days * world.periods.length} turns</span>
            <span>{world.periods.join(" / ")}</span>
            <details><summary>{Object.keys(world.places).length} recorded places</summary>
              <ul>{Object.values(world.places).map(p => <li key={p}>{p}</li>)}</ul>
            </details>
          </aside>
        </div>
      </>}
    <footer>Read-only preview · Simulation controls are not connected.</footer>
  </main>;
}

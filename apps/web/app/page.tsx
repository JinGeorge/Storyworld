export const dynamic = "force-dynamic";

type Scenario = {
  town: string;
  label: string;
  source: string | null;
  through: string | null;
  start: string;
  days: number;
  periods: string[];
  places: Record<string, string>;
  cast: { key: string; name: string; role: string }[];
};

async function preview(story?: string): Promise<Scenario | null> {
  const base = process.env.STORYWORLD_API_URL ?? "http://127.0.0.1:8000";
  try {
    if (story && !/^[a-z0-9][a-z0-9_-]*$/.test(story)) return null;
    const response = await fetch(base + "/api/scenarios" + (story ? "/" + story : ""), {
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

export default async function Home({ searchParams }: { searchParams: Promise<{story?: string}> }) {
  const world = await preview((await searchParams).story);
  return <main>
    <header><strong>Storyworld</strong><small>Simulator · v0.1</small></header>
    {!world ? <section><h1>Preview unavailable</h1>
      <p>Check the story key and Storyworld API, then reload.</p></section> :
      <>
        <section><small>{world.label} &nbsp; / &nbsp; Not started</small>
          <h1>{world.town}</h1>
          {world.through && <p>{world.source} ended on {date(world.through)}.</p>}
        </section>
        <div className="grid">
          <div><h2>Characters</h2>{world.cast.map((person, index) =>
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
    {world?.source && <footer><a href="/explorer">Explore {world.source} →</a></footer>}
  </main>;
}

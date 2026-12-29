import Explorer from "./Explorer";

export const dynamic = "force-dynamic";
export const metadata = { title: "Storyworld Explorer" };

export default async function History({ searchParams }: { searchParams: Promise<{run?: string}> }) {
  const { run } = await searchParams;
  const base = process.env.STORYWORLD_API_URL ?? "http://127.0.0.1:8000";
  const path = run ? "/api/runs/" + encodeURIComponent(run) + "/history" : "/api/experiments/02";
  const response = await fetch(base + path, {
    cache: "no-store", signal: AbortSignal.timeout(5000)
  }).catch(() => null);
  if (!response?.ok) return <main><h1>History unavailable</h1>
    <p>Check the Storyworld API and reload this page.</p><a href="/">Back to setup</a></main>;
  const history = await response.json();
  if (!history.days.length) return <main><h1>No turns recorded yet</h1><a href={"/?story=" + encodeURIComponent(history.key)}>Back to setup</a></main>;
  return <Explorer key={run ?? "archive"} history={history} />;
}

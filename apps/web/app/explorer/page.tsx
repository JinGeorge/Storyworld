import Explorer from "./Explorer";

export const dynamic = "force-dynamic";
export const metadata = { title: "Alderwick · Storyworld Explorer" };

export default async function History() {
  const base = process.env.STORYWORLD_API_URL ?? "http://127.0.0.1:8000";
  const response = await fetch(base + "/api/experiments/02", {
    cache: "no-store", signal: AbortSignal.timeout(5000)
  }).catch(() => null);
  if (!response?.ok) return <main><h1>History unavailable</h1>
    <p>Check the Storyworld API and reload this page.</p><a href="/">Back to setup</a></main>;
  return <Explorer history={await response.json()} />;
}

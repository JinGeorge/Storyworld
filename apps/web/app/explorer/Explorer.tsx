"use client";

import { useState, useEffect } from "react";
import "./explorer.css";

type Resident = { name: string; role: string; bio: string };
type Moment = {
  actor: string; place: string; start: string; end: string;
  action: string; thought: string | null; outcome: string; learned: string; reply: string | null;
};
type History = {
  town: string; label: string; archive?: string; key?: string; people: Record<string, Resident>;
  days: { date: string; weather?: string; period?: string; events: Moment[] }[];
};
const format = (date: string, weekday: "short" | "long") =>
  new Date(date).toLocaleDateString("en-GB", { weekday, day: "numeric",
    month: weekday === "long" ? "long" : undefined, timeZone: "UTC" });

export default function Explorer({ history: { days, people, town, label, archive, key } }: { history: History }) {
  const [index, setIndex] = useState(0);
  const [playing, play] = useState(false);
  const [focus, select] = useState("");
  const [resident, follow] = useState("");
  const last = days.length - 1;
  const day = days[index];
  const unit = day.period ? "turn" : "day";
  const event = day.events.find(e => e.actor === (resident || focus)) ?? day.events[0];
  const person = people[event.actor];

  function jump(i: number) {
    play(false);
    setIndex(i);
    select("");
  }

  useEffect(() => {
    if (!playing) return;
    if (index === last) { play(false); return; }
    const timer = setTimeout(() => setIndex(index + 1), 6000);
    return () => clearTimeout(timer);
  }, [playing, index, last]);

  return <main className="explorer">
    <header><strong>Storyworld <em>Explorer</em></strong><a href={key ? "/?story=" + encodeURIComponent(key) : "/"}>Setup ↗</a></header>
    <div className="overview">
      <div><small>{label} · {day.date.slice(0,4)}</small><h1>{town}</h1>
        {archive && <a href="/explorer">← {archive}</a>}</div>
      <span>{Object.keys(people).length} characters · {days.length} {unit}{days.length === 1 ? "" : "s"} · {days.flatMap(d => d.events).length} scenes</span>
    </div>
    <nav aria-label="Story timeline">
      {days.map((d, i) => <button key={d.date + (d.period ?? "")} onClick={() => jump(i)}
        aria-pressed={i === index}>{format(d.date,"short")}{d.period && <><br/>{d.period}</>}</button>)}
    </nav>
    <div className="controls">
      <div aria-live="polite">{format(day.date,"long")}<span>{day.period ?? day.weather}</span></div>
      <div>
        <button disabled={!index} aria-label={"Previous " + unit} onClick={() => jump(index-1)}>←</button>
        <button className="play" onClick={() => {
          if (!playing) { if (index === last) setIndex(0); select(""); }
          play(!playing);
        }}>{playing ? "Ⅱ Pause" : index === last ? "↻ Replay" : "▶ Play"}</button>
        <button disabled={index === last} aria-label={"Next " + unit} onClick={() => jump(index+1)}>→</button>
      </div>
    </div>
    <div className="spread">
      <div>
        <h2>{day.period ? "Perspectives" : "Day timeline"}</h2>
        {day.events.map(e => <button key={e.actor} className="moment"
          aria-pressed={e === event} onClick={() => {
            play(false); follow(""); select(e.actor);
          }}>
          {!day.period && <time>{e.start}</time>}<div>{people[e.actor].name}<span>{e.place}</span></div>
        </button>)}
      </div>
      <article>
        <small>{event.start}{event.end && " – " + event.end} · {event.place}</small>
        <h3>{person.name}</h3>
        <span>{person.role}</span>
        <div className="profile">
          <details key={event.actor} onToggle={e => { if (e.currentTarget.open) play(false); }}>
            <summary>Character profile</summary><p>{person.bio}</p>
          </details>
          <button aria-pressed={!!resident} onClick={() => {
            play(false); select(event.actor); follow(resident ? "" : event.actor);
          }}>{resident ? "Following ✓" : "Follow character"}</button>
        </div>
        {event.thought && <blockquote>{event.thought}</blockquote>}
        <h2>Intention</h2><p>{event.action}</p>
        <h2>What happened</h2><p>{event.outcome}</p>
        {event.reply && <><h2>In their words</h2><p>{event.reply}</p></>}
        <h2>What they learned</h2><p>{event.learned}</p>
      </article>
    </div>
    <footer>Playback advances one {unit} every six seconds. Follow a character to keep their perspective.</footer>
  </main>;
}

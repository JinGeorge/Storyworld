"use client";

import { useState, useEffect } from "react";
import "./explorer.css";

type Resident = { name: string; role: string; bio: string };
type Moment = {
  actor: string; place: string; start: string; end: string;
  action: string; thought: string; outcome: string; learned: string; reply: string | null;
};
type History = {
  town: string; people: Record<string, Resident>;
  days: { date: string; weather: string; events: Moment[] }[];
};
const format = (date: string, weekday: "short" | "long") =>
  new Date(date).toLocaleDateString("en-GB", { weekday, day: "numeric",
    month: weekday === "long" ? "long" : undefined, timeZone: "UTC" });

export default function Explorer({ history: { days, people, town } }: { history: History }) {
  const [index, setIndex] = useState(0);
  const [playing, play] = useState(false);
  const [focus, select] = useState("");
  const [resident, follow] = useState("");
  const last = days.length - 1;
  const day = days[index];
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
    <header><strong>Storyworld <em>Explorer</em></strong><a href="/">Setup ↗</a></header>
    <div className="overview">
      <div><small>Experiment 02 · May 2025</small><h1>{town}</h1></div>
      <span>{Object.keys(people).length} residents · {days.length} days · {days.flatMap(d => d.events).length} events</span>
    </div>
    <nav aria-label="Week timeline">
      {days.map((d, i) => <button key={d.date} onClick={() => jump(i)}
        aria-pressed={i === index}>{format(d.date,"short")}</button>)}
    </nav>
    <div className="controls">
      <div aria-live="polite">{format(day.date,"long")}<span>{day.weather}</span></div>
      <div>
        <button disabled={!index} aria-label="Previous day" onClick={() => jump(index-1)}>←</button>
        <button className="play" onClick={() => {
          if (!playing) { if (index === last) setIndex(0); select(""); }
          play(!playing);
        }}>{playing ? "Ⅱ Pause" : index === last ? "↻ Replay" : "▶ Play"}</button>
        <button disabled={index === last} aria-label="Next day" onClick={() => jump(index+1)}>→</button>
      </div>
    </div>
    <div className="spread">
      <div>
        <h2>Day timeline</h2>
        {day.events.map(e => <button key={e.actor} className="moment"
          aria-pressed={e === event} onClick={() => {
            play(false); follow(""); select(e.actor);
          }}>
          <time>{e.start}</time><div>{people[e.actor].name}<span>{e.place}</span></div>
        </button>)}
      </div>
      <article>
        <small>{event.start} – {event.end} · {event.place}</small>
        <h3>{person.name}</h3>
        <span>{person.role}</span>
        <div className="profile">
          <details key={event.actor} onToggle={e => { if (e.currentTarget.open) play(false); }}>
            <summary>Resident profile</summary><p>{person.bio}</p>
          </details>
          <button aria-pressed={!!resident} onClick={() => {
            play(false); select(event.actor); follow(resident ? "" : event.actor);
          }}>{resident ? "Following ✓" : "Follow this week"}</button>
        </div>
        <blockquote>{event.thought}</blockquote>
        <h2>Intention</h2><p>{event.action}</p>
        <h2>What happened</h2><p>{event.outcome}</p>
        {event.reply && <><h2>In their words</h2><p>{event.reply}</p></>}
        <h2>What they learned</h2><p>{event.learned}</p>
      </article>
    </div>
    <footer>Recorded week · Playback advances one day every six seconds. Follow a resident to keep their perspective.</footer>
  </main>;
}

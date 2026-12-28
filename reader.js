'use strict';

const fs = require('fs');
const path = require('path');

const html = str => String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;')
  .replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const paras = text => text.split(/\n\n+/).map(p => `<p>${html(p)}</p>`).join('');
const resource = file => fs.readFileSync(path.join(__dirname, 'reader', file), 'utf8');

function entry(turn, id, writer, places) {
  const { to, pov, attempt } = turn.moves[id];
  const reply = turn.replies?.[id];
  const facts = turn.scenes.filter(s => s.who ? s.who.includes(id) : s.at === to).map(s => s.observed);
  if (turn.private?.[id]) facts.push(turn.private[id]);
  return `<section class="view" hidden>
    <div class="kicker">${html(writer.role)} &nbsp; / &nbsp; ${html(places[writer.aliases?.[to] || to])}</div>
    <div class="diary">${paras(pov)}</div>
    <h3>Intended action</h3>${paras(attempt)}
${reply ? '    <h3>In the encounter</h3>' + paras(reply) : ''}
    <details><summary>What ${html(writer.name.split(' ')[0])} learned</summary>
    ${facts.map(paras).join('')}</details>
  </section>`;
}

// An offline reading copy. Do not include NPC instructions or unrevealed world notes.
module.exports = function render({ world, turns }) {
  if (!turns.length) throw Error('Finish at least one turn before rendering');
  const ids = Object.keys(world.writers);
  const daily = world.mode === 'daily';
  const labels = { lobby: 'Lobby', bar: 'Bar', darkroom: 'Darkroom', room304: 'Room 304', landing: 'Third-floor landing' };
  for (const key of Object.keys(world.places)) if (!labels[key]) labels[key] = key;
  if (daily) Object.assign(labels, world.places);
  const views = ['Shared story', ...ids.map(id => world.writers[id].name)];
  const tabs = views.map((label, i) => `<button aria-pressed="${!i}">${html(label)}</button>`).join('');
  const timeline = turns.map((turn, i) => `<button aria-current="${!i ? 'step' : 'false'}">
    <time>${html(daily ? turn.title.slice(0,3) : turn.time)}</time><span>${html(daily ? turn.time.slice(8) + ' May' : turn.title)}</span></button>`).join('');
  const articles = turns.map((turn, i) => {
    let last;
    const scenes = turn.scenes.map(scene => {
      if (daily) return scene.who.map(id => '<h3>' + html(turn.moves[id].from + ' · ' + world.writers[id].name + ' · ' + labels[scene.at]) +
        '</h3><div class="diary">' + paras(turn.moves[id].pov) + '</div>').join('') + paras(scene.text);
      const label = scene.at === last ? '' : `<h3>${html(labels[scene.at])}</h3>`;
      last = scene.at;
      return label + paras(scene.text);
    }).join('');
    return `<article ${i ? 'hidden' : ''}>
      <div class="kicker">Chapter ${String(i + 1).padStart(2, '0')} &nbsp; / &nbsp; ${daily ? html(world.weather[i]) : turn.time + ' – ' + world.clock[i+1]}</div>
      <h2 tabindex="-1">${html(turn.title)}</h2>
      <section class="view">${scenes}</section>
      ${ids.map(id => entry(turn, id, world.writers[id], labels)).join('')}
    </article>`;
  }).join('');
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${html(world.title)} · Storyworld</title>
<style>${resource('style.css')}</style></head>
<body>
<header><div class="brand"><svg width="30" height="26" viewBox="0 0 30 26" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><path d="M2 5Q9 4 15 10Q21 4 28 5V21Q21 20 15 24Q9 20 2 21ZM15 10V24M6 1Q12 2 15 6Q18 2 24 1"/></svg>Storyworld</div>
<span class="date">${html(world.date)}</span></header>
<main>
<div class="hero"><div class="copy"><div class="kicker">${html(world.venue)}</div>
<h1>${html(world.title)}</h1><p>${html(world.intro || world.setting)}</p></div>
${daily ? '<div class="cast">' + ids.map(id => '<p><strong>' + html(world.writers[id].name) + '</strong><br>' + html(world.writers[id].role) + '</p>').join('') + '</div>' : resource('saltmere.svg')}</div>
<nav aria-label="Reading perspective" class="views">${tabs}</nav>
<div class="layout">
<aside><div class="kicker">Timeline</div>
<nav aria-label="Choose a chapter" class="timeline">${timeline}</nav></aside>
<div class="reading"><div aria-live="polite">${articles}</div>
<footer><button id="prev" disabled>← Previous</button>
<button id="next">Next chapter →</button></footer></div>
</div></main>
<script>${resource('navigation.js')}</script>
</body></html>`;
};

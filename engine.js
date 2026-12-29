'use strict';

const fs = require('fs');
const path = require('path');
const assert = require('assert').strict;

const has = (object, id) => Object.prototype.hasOwnProperty.call(object, id);
const read = file => JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, ''));
const filled = value => typeof value === 'string' && value.trim().length > 0;
const number = n => String(n).padStart(2, '0');

function initial(world) {
  const { writers, npcs, items, places, offstage, clock } = world;
  const people = { ...writers, ...npcs };
  const all = [writers, npcs, items, places].flatMap(Object.keys).concat(offstage);
  assert.equal(new Set(all).size, all.length, 'Names of people, items and locations must be unique');
  assert.equal(Object.keys(writers).length, 3, 'Expected three lead writers');
  if (world.mode === 'daily') {
    assert(clock.length > 1 && clock.every((t, i) => /^\d{4}-\d\d-\d\d$/.test(t)
      && new Date(t).toISOString().slice(0,10) === t
      && (!i || Date.parse(t) - Date.parse(clock[i - 1]) === 86400000)), 'Dates must be consecutive');
  } else {
    assert(clock.length > 1 && clock.every((t, i) => /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t)
      && (!i || t > clock[i - 1])), 'Clock must advance within a single day');
  }
  const at = {};
  for (const [id, entity] of Object.entries({ ...people, ...items })) {
    const allowed = has(places, entity.at) || (has(items, id) && has(people, entity.at))
      || (!has(writers, id) && offstage.includes(entity.at));
    assert(allowed, 'Unknown start location for ' + id);
    at[id] = entity.at;
  }
  return { world, turns: [], at };
}

// 'home' and 'work' are relative to the writer, never public meeting places.
const address = (world, id, key) => world.writers[id].aliases?.[key] || key;
const watches = (scene, id, move) => scene.who ? scene.who.includes(id) : scene.at === move.to;

function schedule(world, moves, extra) {
  const visits = [];
  const overlaps = [];
  const validTime = t => /^(?:[01]\d|2[0-3]):[0-5]\d$/.test(t);
  for (const id of Object.keys(extra)) assert(has(moves,id), 'Unknown additional visitor');
  for (const [id, m] of Object.entries(moves)) {
    assert(Array.isArray(m.stops) && m.stops.length <= 3, id + ': expected up to three stops');
    for (const [place, from, until] of [[m.to, m.from, m.until], ...m.stops, ...(extra[id] || [])]) {
      const at = address(world, id, place);
      assert(has(world.places, at), id + ': unknown stop ' + at);
      assert(validTime(from) && validTime(until) && from < until, id + ': invalid interval');
      visits.push({ id, at, from, until });
    }
  }
  visits.sort((a,b) => a.from.localeCompare(b.from));
  for (const [i, a] of visits.entries()) {
    for (const b of visits.slice(i+1)) {
      if (b.from >= a.until) break;
      assert(a.id !== b.id, a.id + ': overlapping visits');
      if (a.at === b.at) overlaps.push({ at:a.at, who:[a.id,b.id], from:b.from,
        until: a.until < b.until ? a.until : b.until });
    }
  }
  return { visits, overlaps };
}

// Only the modeller sees these groups. Writers receive their own brief and local observations.
function stage(run, moves, extra = {}) {
  const { writers, places, clock } = run.world;
  assert(run.turns.length < clock.length - 1, 'The episode has ended');
  assert.deepEqual(Object.keys(moves).sort(), Object.keys(writers).sort(), 'Need one move per lead');
  const groups = new Map();
  for (const [id, { to, attempt, pov }] of Object.entries(moves)) {
    assert(has(places, address(run.world, id, to)), id + ': unknown destination ' + to);
    assert(filled(attempt) && filled(pov), id + ': missing action or private writing');
    if (!groups.has(to)) groups.set(to, []);
    groups.get(to).push(id);
  }
  return run.world.mode === 'daily' ? schedule(run.world, moves, extra) : Object.fromEntries(groups);
}

// Replay in order. A failed check must never partially change the preceding state.
function resolve(run, turn) {
  const { world, turns } = run;
  const { moves, scenes, changes, replies = {} } = turn;
  const groups = stage(run, moves, turn.extra);
  const at = { ...run.at };
  assert.equal(turn.time, world.clock[turns.length], 'Out-of-order turn');
  assert(filled(turn.title), 'Missing title');
  const daily = world.mode === 'daily';
  for (const [id, move] of Object.entries(moves)) at[id] = address(world, id, move.to);
  for (const section of [replies, turn.private || {}]) {
    for (const [id, text] of Object.entries(section)) {
      assert(has(moves, id) && filled(text), 'Invalid writer or empty note: ' + id);
    }
  }
  for (const scene of scenes) {
    if (daily) {
      assert(Array.isArray(scene.who) && scene.who.length, 'Explicit witnesses required');
      const visits = scene.who.map(id => groups.visits.filter(v => v.at === scene.at && v.id === id));
      assert(visits[0].length && visits.flat().some(start =>
        visits.every(options => options.some(v => v.from <= start.from && start.from < v.until))),
      'Witnesses do not share a location and time');
    } else {
      assert(has(groups, scene.at), 'No lead present at ' + scene.at);
    }
    assert(filled(scene.text) && filled(scene.observed), 'Scene needs prose and a local observation');
  }
  for (const [id, move] of Object.entries(moves)) {
    assert(scenes.some(scene => scene.at === at[id] && watches(scene,id,move)), 'No resolution for ' + id);
  }
  // Positions are unique. A logged transfer must start with the current custodian.
  for (const [id, from, to] of changes) {
    const item = has(world.items, id);
    assert(item || has(world.npcs, id), 'Only items and NPCs move via changes: ' + id);
    assert.equal(at[id], from, id + ': stale location or holder');
    const location = name => has(world.writers, name) || has(world.npcs, name) ? at[name] : name;
    if (item) assert.equal(location(from), location(to), id + ': transfer across locations');
    assert(has(world.places, to) || world.offstage.includes(to)
      || (item && (has(world.writers, to) || has(world.npcs, to))), 'Invalid destination: ' + to);
    at[id] = to;
  }
  if (daily) for (const visit of groups.visits) at[visit.id] = visit.at;
  return { world, turns: [...turns, turn], at };
}

function load(dir) {
  let run = initial(read(path.join(dir, 'world.json')));
  const folder = path.join(dir, 'turns');
  for (const file of fs.readdirSync(folder).filter(f => f.endsWith('.json')).sort()) {
    assert.equal(file, number(run.turns.length + 1) + '.json', 'Turn files must be sequential');
    run = resolve(run, read(path.join(folder, file)));
  }
  return run;
}

function memory(turn, id) {
  const move = turn.moves[id];
  const lines = [turn.time + ' / ' + move.to, 'You attempted: ' + move.attempt, 'Private: ' + move.pov];
  if (turn.replies?.[id]) lines.push('Your reply: ' + turn.replies[id]);
  // Shared prose can contain whispers and off-camera information. Never send it to a writer.
  for (const scene of turn.scenes) if (watches(scene, id, move)) lines.push(scene.observed);
  if (turn.private?.[id]) lines.push(turn.private[id]);
  return lines;
}

function brief(run, id) {
  const { world, turns, at } = run;
  const n = turns.length;
  assert(has(world.writers, id), 'Choose a lead: ' + Object.keys(world.writers).join(', '));
  assert(n < world.clock.length - 1, 'The episode has ended');
  const writer = world.writers[id];
  const lines = [
    'You are the sole writer of ' + writer.name + '. Stay in role on follow-ups.',
    'Use only these messages. No tools, files or contact with other agents.',
    'The world modeller plays every NPC. Do not invent evidence, outcomes or other people’s actions.',
    world.date + '. ' + world.setting,
    ...(world.mode === 'daily' ? [] : Object.entries(world.places).map(([key, value]) => key + ' — ' + value)),
    'Your starting brief: ' + writer.brief
  ];
  for (const turn of turns) lines.push(...memory(turn, id));
  if (world.mode === 'daily') return lines.concat([
    world.clock[n] + '. ' + world.weather[n] + '. Choose an ordinary moment without planning a plot.',
    'Use home, work, coop, bakery, cafe, garage, library, school, rec, surgery, laundry, pub, river, bus, highstreet or a specific local address.',
    'Return only JSON {"to":"venue id","from":"HH:MM","until":"HH:MM","attempt":"one action up to 35 words without assuming results","pov":"private first-person fragment, 40–65 words","stops":[["place","HH:MM","HH:MM"]]}. Include 0–3 other visits, all times non-overlapping.'
  ]).join('\n');
  lines.push('Now ' + world.clock[n] + '–' + world.clock[n + 1] + '. You are at ' + at[id] + '.',
    n === world.clock.length - 2 ? 'Final turn. Choose one last action.' : 'Choose your next move.',
    'Return only JSON {"to":"place id","attempt":"one action, including any dialogue, max 35 words","pov":"private first person diary fragment of 45–75 words, no foreknowledge or assumed result"}.');
  return lines.join('\n');
}

module.exports = { initial, load, resolve, stage, brief, memory, read, number };

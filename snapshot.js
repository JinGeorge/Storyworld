'use strict';

// Trusted importer only. The full replay contains every resident's private material.
const { load, memory, stage } = require('./engine');
const assert = require('node:assert/strict');
const { world, turns, at } = load(process.argv[2]);
assert.equal(world.mode, 'daily');
assert.deepEqual(Object.keys(world.writers).sort(), ['diane', 'janet', 'janice']);
assert.equal(turns.length, 7);
assert.equal(world.clock.at(-1), '2025-05-19');

const events = [];
for (const [index, turn] of turns.entries()) {
  const { visits } = stage({ world, turns: turns.slice(0, index) }, turn.moves, turn.extra);
  const actors = Object.keys(turn.moves).sort((a,b) =>
    turn.moves[a].from.localeCompare(turn.moves[b].from) || a.localeCompare(b));
  for (const actor of actors) {
    const move = turn.moves[actor];
    const place = world.writers[actor].aliases[move.to] || move.to;
    const scenes = turn.scenes.filter(s => s.at === place && s.who.includes(actor));
    assert.equal(scenes.length, 1);
    const period = move.from < '12:00' ? 'morning' : move.from < '18:00' ? 'afternoon' : 'evening';
    events.push({
      day: turn.time, actor, place, period,
      outcome: { from: move.from, until: move.until, text: scenes[0].text,
        visits: visits.filter(v => v.id === actor), weather: world.weather[index] },
      perception: memory(turn, actor).join('\n')
    });
  }
}

// Reviewed against the indicated daily observations. Never derive promises from attempts.
const pending = [
  ['janice', 4, 'booked', '2025-05-20', 'Clutch repair at 08:00. £465 by card on collection.'],
  ['janice', 5, 'agreed', '2025-05-23', 'Martin agreed to £35 board.'],
  ['janice', 5, 'conditional', '2025-05-30', '£40 board from this date if Martin gets his full hours.'],
  ['janice', 7, 'unbooked', null, 'Whitby twin for four nights from 26 August. £440 with £110 to reserve.'],
  ['diane', 5, 'offered', '2025-05-19', 'Chemist assistant offered to check for small thumb supports.'],
  ['diane', 3, 'agreed', null, 'Shorten Steph’s curtains. The pinned pair arrived Saturday. The centre pin is half an inch high.'],
  ['janet', 7, 'unfinished', null, 'Trouser pieces cut and darts marked.'],
  ['janet', 4, 'unconfirmed', null, 'No new rent amount confirmed.']
];
const state = {
  start: world.clock.at(-1), period: 'morning', through: turns.at(-1).time,
  setting: world.setting, places: world.places, npcs: world.npcs, items: world.items,
  modeller: world.modeller, last_recorded: at, history_length: events.length,
  residents: Object.fromEntries(Object.entries(world.writers).map(([key, w]) =>
    [key, { key, name: w.name, role: w.role, brief: w.brief, aliases: w.aliases }])),
  pending: pending.map(([actor, day, status, date, description]) =>
    ({ actor, source_day: world.clock[day - 1], status, date, description }))
};
process.stdout.write(JSON.stringify({ state, events }));

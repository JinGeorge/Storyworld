'use strict';

const assert = require('assert').strict;
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
const engine = require('./engine');
const render = require('./reader');
const story = path.join(__dirname, 'story');
const { world, turns } = engine.load(story);
const [first, second, third, fourth] = turns;
const start = engine.initial(world);
const t1 = engine.resolve(start, first);
const t2 = engine.resolve(t1, second);
const t3 = engine.resolve(t2, third);

let count = 0;
test('Alderwick records seven days, separate homes and 64 non-intersecting intervals', () => {
  const week = engine.load(path.join(__dirname, 'alderwick'));
  const start = engine.initial(week.world);
  assert.equal(week.turns.length, 7);
  const days = week.turns.map(t => engine.stage(start,t.moves,t.extra));
  assert.equal(days.flatMap(day => day.visits).length,64);
  assert.deepEqual(days.flatMap(day => day.overlaps),[]);
  const sunday = JSON.parse(JSON.stringify(week.turns[6].moves));
  sunday.janet.stops[0][1] = '15:05';
  assert.equal(engine.stage(start,sunday).overlaps.length,0);
  sunday.janet.stops[0][1] = '15:04';
  assert.deepEqual(engine.stage(start,sunday).overlaps,[{ at:'coop', who:['janice','janet'], from:'15:04', until:'15:05' }]);
  const afterMonday = engine.resolve(start,week.turns[0]);
  assert(!engine.brief(afterMonday,'diane').includes('King Street'));
  assert.equal((render(week).match(/<section class="view"/g) || []).length,28);
});
function test(name, check) {
  check();
  console.log('OK', ++count, name);
}

test('The desk and the landing have separate witnesses', () => {
  assert.deepEqual(engine.stage(start, first.moves), { lobby: ['mara', 'daniel'], landing: ['elias'] });
  assert(engine.brief(t1, 'elias').includes('twelve times'));
  assert(!engine.brief(t1, 'elias').includes('Daniel Shaw'));
  assert(!engine.brief(t1, 'daniel').includes('12.10, staff door'));
  assert(!engine.brief(t1, 'mara').includes('cost him his job'));
});

test('Only Daniel receives the call content, even in a shared room', () => {
  for (const id of Object.keys(world.writers)) {
    const prompt = engine.brief(t3, id);
    assert.equal(prompt.includes('I stood on the bar'), id === 'daniel');
    assert(!prompt.includes('provisions boat'));
    assert(!prompt.includes('second coin into the slot'));
    for (const other of Object.keys(world.writers)) {
      assert.equal(prompt.includes(third.moves[other].pov), id === other);
    }
  }
});

test('All leads must move to known locations and receive a resolution', () => {
  assert.throws(() => engine.stage(start, { mara: first.moves.mara }), /one move/);
  assert.throws(() => engine.stage(start, { ...first.moves, mara: { to: 'pier' } }), /destination/);
  assert.throws(() => engine.resolve(start, { ...first, scenes: first.scenes.slice(0, 1) }), /resolution/);
  assert.throws(() => engine.resolve(start, { ...first, private: { nobody: 'x' } }), /writer/);
});

test('Out-of-order and post-ending moves fail', () => {
  assert.throws(() => engine.resolve(t1, third), /Out-of-order/);
  assert.throws(() => engine.stage(engine.resolve(t3, fourth), first.moves), /ended/);
});

test('The master key returns and the proof changes hands once retrieved', () => {
  assert.equal(t2.at.master, 'mara');
  assert.equal(t2.at.proof, 'darkroom');
  assert.equal(t3.at.proof, 'elias');
  assert.throws(() => engine.resolve(t2, { ...third, changes: [...third.changes, ['proof','daniel','elias']] }), /stale/);
  assert.throws(() => engine.resolve(t2, { ...third, changes: [['proof','darkroom','mara']] }), /across locations/);
  assert.equal(t2.at.proof, 'darkroom');
});

test('The HTML escapes prose and leaves out hidden world instructions', () => {
  const page = render({ ...t1, world: { ...world, title: '</title><script>alert(1)' } });
  assert(page.includes('&lt;script&gt;alert(1)'));
  assert(!page.includes('provisions boat'));
  assert(!page.includes('You badly need the money'));
});

test('Changing perspective preserves the chapter and navigation wraps', () => {
  // Run the actual UI handlers against just their DOM interface, without a browser.
  const button = () => ({ setAttribute(k, v) { this[k] = v; } });
  const buttons = () => Array.from({ length: 4 }, button);
  const tabs = buttons(), times = buttons(), prev = button(), next = button();
  const articles = buttons().map(() => {
    const panels = buttons();
    return { panels, querySelectorAll: () => panels, querySelector: () => ({ focus() {} }) };
  });
  const document = {
    querySelectorAll: sel => ({ '.views button': tabs, '.timeline button': times, article: articles })[sel],
    getElementById: id => ({ prev, next })[id],
    querySelector: () => ({ getBoundingClientRect: () => ({ top: 0 }), scrollIntoView() {} })
  };
  const nav = fs.readFileSync(path.join(__dirname, 'reader', 'navigation.js'), 'utf8');
  require('vm').runInNewContext(nav, { document });
  assert(prev.disabled);
  for (let t = 0; t < times.length; t++) {
    times[t].onclick();
    for (let v = 0; v < tabs.length; v++) {
      tabs[v].onclick();
      assert.equal(articles.filter(a => !a.hidden).length, 1);
      assert(!articles[t].hidden);
      assert.equal(articles[t].panels.filter(a => !a.hidden).length, 1);
      assert(!articles[t].panels[v].hidden);
    }
  }
  prev.onclick();
  assert(!articles[2].hidden);
  next.onclick();
  next.onclick();
  assert(prev.disabled && !articles[0].hidden && !articles[0].panels[3].hidden);
});

test('CLI starts a clean run, rejects a partial commit and reproduces both editions', () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'storyworld-test-'));
  const dir = path.join(tmp, 'new-run');
  const pending = path.join(dir, 'pending.json');
  const cli = (...args) => execFileSync(process.execPath, [path.join(__dirname, 'world.js'), ...args],
    { encoding: 'utf8', stdio: 'pipe' });
  const run = (...args) => cli(...args, '--dir=' + dir);
  try {
    cli('start', dir);
    assert.throws(() => cli('start', dir));
    assert(run('brief', 'mara').includes('18:00–18:15'));
    fs.writeFileSync(pending, JSON.stringify({ moves: first.moves }));
    assert(run('stage').includes('landing'));
    assert.throws(() => run('commit'));
    assert(fs.existsSync(pending));
    assert.equal(engine.load(dir).turns.length, 0);
    for (const turn of turns) {
      fs.writeFileSync(pending, JSON.stringify(turn));
      run('commit');
      assert(!fs.existsSync(pending));
    }
    run('render');
    for (const file of ['index.html', 'episode.md']) {
      assert.equal(fs.readFileSync(path.join(dir, file), 'utf8'), fs.readFileSync(path.join(story, file), 'utf8'));
    }
  } finally {
    // Only remove files created by this test, under its fresh temporary directory.
    for (const file of ['pending.json', 'world.json', 'episode.md', 'index.html',
      ...turns.map((_, i) => 'turns/' + engine.number(i + 1) + '.json')]) {
      const p = path.join(dir, file);
      if (fs.existsSync(p)) fs.unlinkSync(p);
    }
    for (const p of [path.join(dir, 'turns'), dir, tmp]) if (fs.existsSync(p)) fs.rmdirSync(p);
  }
});

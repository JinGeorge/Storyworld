'use strict';

const fs = require('fs');
const path = require('path');
const { load, read, stage, brief, resolve, number } = require('./engine');

const args = process.argv.slice(2);
const option = args.find(arg => arg.startsWith('--dir='));
const dir = option ? path.resolve(option.slice(6)) : path.join(__dirname, 'story');
const [command = 'check', value] = args.filter(arg => arg !== option);

function main() {
  const run = load(dir);
  const { world, turns, at } = run;
  const next = number(turns.length + 1);
  switch (command) {
    case 'check':
      console.log(world.title, '—', turns.length, '/', world.clock.length - 1, 'turns');
      for (const t of turns) console.log(t.time, t.title);
      console.log('Time', world.clock[turns.length], at);
      break;
    case 'start': {
      if (!value) throw Error('Provide a new directory name');
      const dest = path.resolve(value);
      fs.mkdirSync(dest);
      fs.mkdirSync(path.join(dest, 'turns'));
      fs.copyFileSync(path.join(dir, 'world.json'), path.join(dest, 'world.json'));
      console.log('New run at', dest, '— use --dir=' + value);
      break;
    }
    case 'brief':
      console.log(brief(run, value));
      break;
    case 'stage': {
      const pending = read(path.join(dir, 'pending.json'));
      console.log(stage(run, pending.moves, pending.extra));
      break;
    }
    case 'commit': {
      const file = path.join(dir, 'pending.json');
      const turn = read(file);
      resolve(run, turn);
      fs.writeFileSync(path.join(dir, 'turns', next + '.json'), JSON.stringify(turn, null, 2) + '\n', { flag: 'wx' });
      fs.unlinkSync(file);
      console.log('Recorded', next, turn.title);
      break;
    }
    case 'render': {
      const file = path.join(dir, 'index.html');
      fs.writeFileSync(file, require('./reader')(run));
      const chapters = turns.map(t => ['## ' + t.time + ' · ' + t.title, ...t.scenes.map(s => {
        if (world.mode !== 'daily') return s.text;
        return s.who.map(id => '### ' + t.moves[id].from + ' · ' + world.writers[id].name +
          ' · ' + world.places[s.at] + '\n\n> ' + t.moves[id].pov).join('\n\n') + '\n\n' + s.text;
      })].join('\n\n'));
      const story = ['# ' + world.title, '*' + world.venue + ' · ' + world.date + '*',
        world.intro || world.setting, ...chapters].join('\n\n');
      fs.writeFileSync(path.join(dir, 'episode.md'), story + '\n');
      console.log(file);
      break;
    }
    default:
      throw Error('Options: check | start NEW_FOLDER | brief WRITER | stage | commit | render [--dir=FOLDER]');
  }
}

try {
  main();
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}

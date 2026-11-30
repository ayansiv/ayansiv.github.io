import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync, statSync} from 'node:fs';
import {buildScore, stateAt} from '../../../bolero/score.js';

const root = new URL('../../../bolero/', import.meta.url);
const read = name => JSON.parse(readFileSync(new URL(name + '.json', root), 'utf8'));
const cues = read('cues'), subjects = read('subjects'), manifest = read('manifest');
const rhythm = read('rhythm'), cutTicks = read('cut-ticks');
const strokes = new Map(rhythm.events.map(stroke => [stroke.tick, stroke.at]));
assert.equal(createHash('sha256').update(readFileSync(new URL(cues.audio, root))).digest('hex'), rhythm.sha256);
assert.equal(strokes.size, rhythm.events.length);
assert(rhythm.events.every((e, i, all) => !i || (e.tick > all[i-1].tick && e.at > all[i-1].at)));
const ordered = subjects.toSorted((a, b) => a.order - b.order);
assert.deepEqual(manifest.subjects.map(s => s.slug), subjects.map(s => s.slug));
assert.equal(new Set(subjects.map(s => s.slug)).size, 95);
assert.equal(manifest.styles.length, 14);
assert.equal(cutTicks.length, 95);

const expected = new Set(['final']);
const assets = [manifest.final];
for (const [i, subject] of manifest.subjects.entries()) {
  assert.equal(subject.frames.length, 14);
  assert.equal(ordered[i].order, i + 1);
  assert.equal(cutTicks[i].length, 14);
  assert.equal(cutTicks[i][0] % 6, 0, 'Subject entrances are on quarter notes');
  subject.frames.forEach((editions, style) => {
    assets.push(editions);
    expected.add(i + '/' + style);
  });
}
for (const editions of assets) {
  for (const height of [720, 1080]) {
    const {path, bytes, luminance} = editions[height];
    assert.equal(statSync(new URL(path, root)).size, bytes, path);
    assert(luminance > 0 && luminance < 1, path);
  }
}

for (const still of [false, true]) {
  const score = buildScore(cues, subjects, still, rhythm, cutTicks);
  const seen = new Set();
  for (const [i, event] of score.events.entries()) {
    const next = score.events[i + 1];
    if (next) assert(event.at + event.fade <= next.at);
    assert.equal(event.hit, strokes.get(event.tick), 'Recording-specific rhythmic cue');
    assert.equal(stateAt(score, event.at).key, event.key);
    if (event.fade) assert(Math.abs(stateAt(score, event.hit).mix - 0.5) < 1e-9, 'Acoustic midpoint');
    assert(expected.has(event.key));
    assert(!seen.has(event.key), 'Repeated image-style pairing: ' + event.key);
    seen.add(event.key);
    if (!still && i >= 3) {
      const earlier = score.events[i - 3];
      assert(event.at - (earlier.at + earlier.fade) > 1, 'Four transition envelopes within one second');
    }
  }
  if (still) {
    assert.equal(seen.size, 96);
    assert.equal(new Set(score.events.slice(0,-1).map(e => e.key.split('/')[0])).size, 95);
  } else {
    assert.deepEqual(seen, expected, 'Exactly one exposure of each subject in each medium');
    assert.equal(stateAt(score, strokes.get(72)).key, '0/4', 'Flute entrance');
    assert.equal(stateAt(score, strokes.get(5868)).key, '21/12', 'Modulation');
    // Phrase averages must keep falling, including both sides of each harmonic turn.
    const landmarks = [0, ...cues.statements.slice(1).map(t => Math.round(t * rhythm.bpm / 60 * rhythm.ticks_per_beat)),
      5868, 6012, 6102];
    let previousInterval = Infinity;
    for (const [i, tick] of landmarks.slice(1).entries()) {
      const from = score.events.findIndex(e => e.tick === landmarks[i]);
      const to = score.events.findIndex(e => e.tick === tick);
      assert(from >= 0 && to > from, 'Missing phrase boundary at tick ' + tick);
      const interval = (score.events[to].hit - score.events[from].hit) / (to - from);
      assert(interval < previousInterval, 'Cadence slows in phrase ending at tick ' + tick);
      previousInterval = interval;
    }
    const modulationIndex = score.events.findIndex(e => e.tick === 5868);
    assert(score.events[modulationIndex + 1].hit - strokes.get(5868) < .5, 'The key change keeps its pulse');
    const finalRun = score.events.filter(e => e.tick >= 6012);
    assert(finalRun.slice(1).every((e, i) => e.hit - finalRun[i].hit < .65), 'The final run stalls');
    assert.equal(score.events.at(-2).key, '21/13', 'Light cone dissolves into noise');
  }
  assert.equal(stateAt(score, 0).key, '0/0');
  assert.equal(stateAt(score, strokes.get(6102)).key, 'final');
  assert.equal(stateAt(score, cues.end + 4).opacity, 0);
  assert.equal(stateAt(score, cues.end + 8).replay, 1);
  console.log(still ? 'Still edition' : 'Moving edition', seen.size, 'distinct exposures');
}
console.log(assets.length * 2, 'delivery files verified');

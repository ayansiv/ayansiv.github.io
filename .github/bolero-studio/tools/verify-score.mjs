import assert from 'node:assert/strict';
import {readFileSync, statSync} from 'node:fs';
import {buildScore, stateAt} from '../../../bolero/score.js';

const publicRoot = new URL('../../../bolero/', import.meta.url);
const read = path => JSON.parse(readFileSync(new URL(path, publicRoot), 'utf8'));
const cues = read('cues.json');
const subjects = read('subjects.json');
const manifest = read('manifest.json');
assert.deepEqual(manifest.subjects.map(s => s.slug), subjects.map(s => s.slug));
assert.equal(subjects.length, 22);
assert.equal(manifest.styles.length, 14);
const assets = [manifest.final];
for (const [i, subject] of manifest.subjects.entries()) {
  assert.equal(subject.frames.length, manifest.styles.length);
  assert(Number.isInteger(subjects[i].refrain) && subjects[i].refrain >= 0 && subjects[i].refrain < 14);
  assets.push(...subject.frames);
  for (const style of [10, 13]) {
    assert.equal(subject.variants[style].length, 2);
    assets.push(...subject.variants[style]);
  }
}
for (const variants of assets) {
  for (const size of [720, 1080]) {
    const {path, bytes, luminance} = variants[size];
    assert.equal(statSync(new URL(path, publicRoot)).size, bytes, path);
    assert(luminance > 0 && luminance < 1, path);
  }
}
for (const still of [false, true]) {
  const score = buildScore(cues, subjects, still);
  for (const [index, event] of score.events.entries()) {
    const next = score.events[index + 1];
    assert.equal(stateAt(score, event.at).key, event.key);
    if (next) {
      assert(next.at > event.at);
      assert(event.at + event.fade <= next.at + 1e-8);
    }
    if (event.key !== 'final') {
      const [subject, style, variant] = event.key.split('/').map(Number);
      const plates = manifest.subjects[subject];
      assert(variant ? plates?.variants?.[style]?.[variant - 1] : plates?.frames[style], event.key);
    }
  }
  assert.equal(stateAt(score, 0).key, '0/0');
  if (!still) {
    assert.equal(stateAt(score, cues.statements[0]).key, '0/4');
    assert.equal(new Set(score.events.map(e => e.key)).size, assets.length, 'Every impression is projected');
    assert(score.events[1].at < 2, 'Movement begins in the snare introduction');
    for (const [i, event] of score.events.entries()) {
      if (i < 3) continue;
      const earlier = score.events[i - 3];
      assert(event.at - (earlier.at + earlier.fade) > 1, 'Four transition envelopes in one second');
    }
  }
  assert.equal(stateAt(score, cues.modulation).key, '21/12');
  assert.equal(stateAt(score, cues.final_crash).key, 'final');
  assert.equal(stateAt(score, cues.end + 4).opacity, 0);
  assert.equal(stateAt(score, cues.end + 8).replay, 1);
  assert.equal(score.starts.length, 22);
  console.log(still ? 'Still edition' : 'Moving edition', score.events.length, 'events verified');
}
assert.throws(() => buildScore({...cues, statements:cues.statements.slice(1)}, subjects));
console.log(assets.length * 2, 'delivery assets verified');

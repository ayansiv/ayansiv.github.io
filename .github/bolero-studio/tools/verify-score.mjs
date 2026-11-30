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
for (const subject of manifest.subjects) {
  assert.equal(subject.frames.length, manifest.styles.length);
  assets.push(...subject.frames);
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
      const [subject, style] = event.key.split('/').map(Number);
      assert(manifest.subjects[subject]?.frames[style], event.key);
    }
  }
  assert.equal(stateAt(score, 0).key, '0/0');
  if (!still) assert.equal(stateAt(score, cues.statements[0]).key, '0/1');
  assert.equal(stateAt(score, cues.modulation).key, '21/12');
  assert.equal(stateAt(score, cues.final_crash).key, 'final');
  assert.equal(stateAt(score, cues.end + 4).opacity, 0);
  assert.equal(stateAt(score, cues.end + 8).replay, 1);
  assert.equal(score.starts.length, 22);
  console.log(still ? 'Still edition' : 'Moving edition', score.events.length, 'events verified');
}
assert.throws(() => buildScore({...cues, statements:cues.statements.slice(1)}, subjects));
console.log(assets.length * 2, 'delivery assets verified');

// Each row is a complete pass through the media. The last and first media
// of adjacent rows match, so a cut can exchange the object inside one texture.
const PASSES = [
  [0,1,2,3,4,5,6,7,8,9,10,11,12,13],
  [13,11,6,5,3,0,1,2,7,8,9,10,12,4],
  [4,3,2,7,8,10,5,6,9,11,13,12,1,0],
];
const clamp = value => Math.min(1, Math.max(0, value));

function placeStyle(pass, style, position) {
  const previous = pass.indexOf(style);
  [pass[position], pass[previous]] = [pass[previous], pass[position]];
}

export function buildScore(cues, subjects, still, rhythm, cutTicks) {
  if (rhythm.audio !== cues.audio || cutTicks.length !== subjects.length ||
      subjects.some((subject, i) => subject.id !== i + 1)) {
    throw new Error('The rhythm, edit and subject catalogue do not match.');
  }
  const strokes = new Map(rhythm.events.map(stroke => [stroke.tick, stroke]));
  const ordered = [...subjects].sort((a, b) => a.order - b.order);
  const cone = ordered.at(-1);
  const modulationTick = 5868;
  const modulationRow = cutTicks.findIndex(row => row.includes(modulationTick));
  const modulationObject = ordered[modulationRow];
  if (!modulationObject || cone.slug !== 'light-cone') throw new Error('Check the coda edit.');
  const events = [];
  const starts = [];

  function add(hit, key, tick, fade) {
    // The instant of equal image weight sits on the acoustic attack.
    // The opening plate is already up when the first snare stroke sounds.
    const at = events.length ? hit - fade / 2 : 0;
    if (!Number.isFinite(hit) || at < (events.at(-1)?.at ?? 0)) {
      throw new Error('Out-of-order or missing attack at tick ' + tick);
    }
    events.push({at, hit, key, tick, fade});
  }

  for (const [i, subject] of ordered.entries()) {
    const row = cutTicks[i];
    if (row.length !== 14 || subject.order !== i + 1) throw new Error('Incomplete subject edit.');
    const first = strokes.get(row[0]).at;
    starts.push(i ? first : 0);
    if (still) {
      add(first, (subject.id - 1) + '/' + (i ? 12 : 0), row[0], i ? 1.2 : 0);
      continue;
    }
    const pass = [...PASSES[i % PASSES.length]];
    if (!i) {
      const flute = row.indexOf(72);
      if (flute < 0) throw new Error('Missing flute entrance.');
      placeStyle(pass, 4, flute);
    }
    if (subject === modulationObject) placeStyle(pass, 12, row.indexOf(modulationTick));
    if (subject === cone) placeStyle(pass, 13, 13);
    for (const [j, tick] of row.entries()) {
      const style = pass[j];
      let object = subject;
      // The cone's clear exposure belongs to the key change. Exchange the
      // two photographic plates so both objects still use every medium once.
      if (style === 12 && subject === modulationObject) object = cone;
      else if (style === 12 && subject === cone) object = modulationObject;
      const accent = tick % 6 === 0;
      const fade = tick === 0 || tick === modulationTick ? 0 : accent ? .08 : .05;
      add(strokes.get(tick).at, (object.id - 1) + '/' + style, tick, fade);
    }
  }
  const crash = rhythm.events.at(-1);
  if (Math.abs(crash.at - cues.final_crash) > .2 || cues.end <= crash.at) {
    throw new Error('The soundtrack and final attack do not agree.');
  }
  add(crash.at, 'final', crash.tick, still ? 1 : 0);
  return {events, starts, end: cues.end};
}

export function stateAt(score, time) {
  let lo = 0;
  let hi = score.events.length;
  while (lo + 1 < hi) {
    const mid = (lo + hi) >>> 1;
    if (score.events[mid].at <= time) lo = mid;
    else hi = mid;
  }
  const event = score.events[lo];
  const mix = event.fade ? clamp((time - event.at) / event.fade) : 1;
  return {
    index: lo, key: event.key, previous: score.events[Math.max(0, lo - 1)].key, mix,
    opacity: 1 - clamp((time - score.end - 2) / 2),
    replay: clamp(time - score.end - 7),
  };
}

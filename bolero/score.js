// Times are positions in the distributed audio, including its silent tail.
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const NOISE = 'final';
const frame = (subject, style) => subject + '/' + style;
const increasing = values => values.every((t, i) =>
  Number.isFinite(t) && t >= 0 && (!i || t > values[i - 1]));

export function buildScore(cues, subjects, still = false) {
  const notes = cues.statements;
  if (!Array.isArray(notes) || !notes.length || !increasing([...notes, cues.modulation, cues.final_crash, cues.end])) {
    throw new Error('The musical cues must be in chronological order.');
  }
  if (!cues.subject_starts && notes.length !== 18) {
    throw new Error('This arrangement needs explicit subject_starts for this recording.');
  }
  const starts = cues.subject_starts ?? subjects.map(({statement, fraction = 0}, i) => {
    if (!i) return 0;
    const start = notes[statement - 1];
    return start + ((notes[statement] ?? cues.modulation) - start) * fraction;
  });
  if (starts.length !== subjects.length || starts[0] !== 0 || !increasing([...starts, cues.modulation])) {
    throw new Error('Check the subject cues.');
  }
  const events = [];
  const add = (at, key, fade) => events.push({at, key, fade});
  // Integrating the rate gives phase. Inverting it gives exact transition times
  // without advancing a counter on the animation clock.
  const growth = Math.log(2.65 / 0.3) / cues.modulation;
  for (const [i, start] of starts.entries()) {
    const stop = starts[i + 1] ?? cues.modulation;
    const act = subjects[i].act;
    const subjectFade = still ? 1.2 : 1.2 - (act - 1) * 0.25;
    add(start, frame(i, still && i ? 12 : 0), i ? subjectFade : 0);
    if (still) continue;
    if (act <= 3) {
      // One passage through the media. Later objects linger on the first
      // impression, then burn through the last impressions closer together.
      const firstChange = i ? start + Math.min(5.6, (stop - start) / 6) : notes[0];
      const curvature = 0.42 + start / cues.modulation;
      for (let style = 1; style < 14; style++) {
        const u = (style - 1) / 13;
        const fraction = -Math.expm1(-curvature * u) / -Math.expm1(-curvature);
        const at = firstChange + (stop - firstChange) * fraction;
        if (at > start && at < stop - 0.5) add(at, frame(i, style), null);
      }
    } else {
      const rate = 0.3 * Math.exp(growth * start);
      for (let n = 1; ; n++) {
        const at = start + Math.log1p(n * growth / rate) / growth;
        if (at > stop - 0.5) break;
        add(at, frame(i, n % 14), null);
      }
    }
  }
  add(cues.modulation, frame(subjects.length - 1, 12), still ? 0.8 : 0);
  add(cues.final_crash, NOISE, still ? 1 : 0);
  for (let i = 0; i < events.length; i++) {
    const gap = (events[i + 1]?.at ?? cues.end + 2) - events[i].at;
    events[i].fade = Math.min(events[i].fade ?? clamp(gap * 0.35, 0.1, 1.2), gap);
  }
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
  const mix = event.fade ? clamp((time - event.at) / event.fade, 0, 1) : 1;
  return {
    index: lo, key: event.key, previous: score.events[Math.max(0, lo - 1)].key, mix,
    opacity: 1 - clamp((time - score.end - 2) / 2, 0, 1),
    replay: clamp(time - score.end - 7, 0, 1),
  };
}

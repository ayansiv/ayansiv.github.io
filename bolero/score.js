// Times are positions in the distributed audio, including its silent tail.
const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const NOISE = 'final';
const increasing = values => values.every((t, i) =>
  Number.isFinite(t) && t >= 0 && (!i || t > values[i - 1]));

// Onset positions in the two bars of the snare ostinato. Six ticks per beat
// put both the eighth notes and the triplet figures on the same musical grid.
const RHYTHMS = [
  [[0,12,18,27,33], [0,9,18,24,30]],
  [[0,6,12,18,27,30], [0,6,12,18,22,26,30]],
  [[0,6,9,12,18,22,26,30,33], [0,6,9,12,15,18,24,27,30]],
  [[0,3,6,12,15,18,22,26,30,33], [0,6,9,12,15,18,21,24,27,30,33]],
  [[0,3,6,9,12,15,18,21,24,27,30,33], [0,3,6,12,15,18,21,24,27,30,33]],
];

// After the first technological progression, a material associated with the
// object keeps returning. A loom card returns to woven thread, DNA to phosphor.
const REFRAINS = [
  [-1,10,4,13,10,13,-1,2,3,4,7,6],
  [-1,13,6,10,13,10,-1,9,6,5,8,11],
  [-1,10,11,13,10,13,-1,7,4,6,9,12],
];

function musicalGrid(cues) {
  const notes = cues.statements;
  const intro = notes[0] > 0 ? 12 : 0;
  const last = intro + (notes.length - 1) * 54;
  const beats = notes.map((_, i) => intro + i * 54);
  const times = [...notes];
  if (intro) { beats.unshift(0); times.unshift(0); }
  // The final B theme reaches E major after sixteen bars. Thirteen more
  // bars carry the recording from that harmonic turn to the last attack.
  beats.push(last + 48, last + 87);
  times.push(cues.modulation, cues.final_crash);
  function interpolate(point, from, to) {
    let i = 0;
    while (i + 2 < from.length && point > from[i + 1]) i++;
    const fraction = (point - from[i]) / (from[i + 1] - from[i]);
    return to[i] + fraction * (to[i + 1] - to[i]);
  }
  return {time: b => interpolate(b, beats, times), beat: t => interpolate(t, times, beats)};
}

function movingEvents(cues, subjects, starts) {
  const grid = musicalGrid(cues);
  const events = [];
  const visits = subjects.map(() => ({10: 0, 13: 0}));
  function expose(at, subject, style, fade) {
    const variant = style === 10 || style === 13 ? visits[subject][style]++ % 3 : 0;
    const key = subject + '/' + style + (variant ? '/' + variant : '');
    if (events.at(-1)?.key !== key) events.push({at, key, fade});
  }
  if (cues.statements[0] > 0) {
    const opening = [[0,0],[2,1],[3,0],[5,1],[6,2],[7.5,1],[9,2],[10.5,3]];
    for (const [beat, style] of opening) {
      const at = grid.time(beat);
      if (at < (starts[1] ?? cues.modulation)) expose(at, 0, style, beat ? 0.15 : 0);
    }
  }
  for (const [i, subject] of subjects.entries()) {
    const start = i ? starts[i] : cues.statements[0];
    const stop = starts[i + 1] ?? cues.modulation;
    const firstBeat = grid.beat(start), lastBeat = grid.beat(stop);
    const rhythm = RHYTHMS[subject.act - 1];
    let note = !i && start > 0 ? 4 : 0;
    let previousStyle = 0, foreseen = false, remembered = false;
    for (let barPair = 0; firstBeat + 6 * barPair < lastBeat; barPair++) {
      for (const tick of rhythm[barPair % rhythm.length]) {
        const beat = firstBeat + 6 * barPair + tick / 6;
        const at = grid.time(beat);
        if (at >= stop - 0.36) break;
        let style = note;
        if (note >= 14) {
          const reprise = note - 14;
          const phrase = REFRAINS[(i + Math.floor(reprise / 12)) % REFRAINS.length];
          style = phrase[reprise % phrase.length];
          if (style === -1) style = subject.refrain ?? 4;
        }
        let object = i;
        // A one-pulse match cut lets the next object appear in the same
        // material. Later, an earlier object also surfaces inside the phrase.
        if (!foreseen && i + 1 < subjects.length && lastBeat - beat <= 3 && lastBeat - beat > 1) {
          object = i + 1; style = previousStyle; foreseen = true;
        } else if (!remembered && i && subject.act >= 2 && note >= 14 &&
                   beat - firstBeat >= (lastBeat - firstBeat) * 0.55 && tick === 0) {
          object = i - 1; style = previousStyle; remembered = true;
        }
        expose(at, object, style, tick === 0 ? 0.14 : 0.075);
        previousStyle = style;
        note++;
      }
    }
  }
  const cone = subjects.length - 1;
  const modulation = grid.beat(cues.modulation);
  expose(cues.modulation, cone, 12, 0);
  // A single bar of stillness at the key change. The clear cone keeps
  // surfacing through its afterimages until the return to C, eight bars in.
  const refraction = [9,12,11,12,6,10,12,13,9,11,12,6,13,12];
  refraction.forEach((style, i) => expose(grid.time(modulation + 3 + 1.5 * i), cone, style, 0.14));
  const collapse = [4,6,10,11,13,12,6,10,13,7];
  for (let i = 0; i < 30; i++) {
    expose(grid.time(modulation + 24 + i / 2), cone, collapse[i % collapse.length], 0.075);
  }
  events.push({at: cues.final_crash, key: NOISE, fade: 0});
  return events;
}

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
  const events = still
    ? [...starts.map((at, i) => ({at, key: i + '/' + (i ? 12 : 0), fade: i ? 1.2 : 0})),
       {at: cues.final_crash, key: NOISE, fade: 1}]
    : movingEvents(cues, subjects, starts);
  for (let i = 0; i < events.length; i++) {
    const gap = (events[i + 1]?.at ?? cues.end + 2) - events[i].at;
    events[i].fade = Math.min(events[i].fade, gap);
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

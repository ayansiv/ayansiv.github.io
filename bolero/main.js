import {buildScore, stateAt} from './score.js?v=4';
import {FrameBank} from './frames.js?v=3';

const $ = id => document.getElementById(id);
const theater = $('theater');
const canvas = document.querySelector('canvas');
const ctx = canvas.getContext('2d', {alpha: false});
const audio = document.querySelector('audio');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
const still = $('still');
still.checked = motion.matches;
let userChoseMotion = false;
let cues, subjects, rhythm, cutTicks, score, bank, phase = 'start', wake;
let raf = 0, prepared = -1, lastDraw = '', controlTimer, startAt = 0, entryAt = 0;
let canStart = false, starting = false, mediaFailed = false;

function setPhase(value) {
  phase = value;
  document.body.dataset.screen = value;
  $('gate').hidden = value !== 'start';
  $('controls').hidden = value === 'start' || value === 'replay';
  $('replay').hidden = value !== 'replay';
  $('pause').className = 'icon ' + (value === 'paused' ? 'play' : 'pause');
  $('pause').setAttribute('aria-label', value === 'paused' ? 'Resume' : 'Pause');
  if (value === 'paused') showControls();
  else if (value !== 'playing') hideControls();
}

function hideControls() {
  clearTimeout(controlTimer);
  document.body.classList.remove('controls');
  $('controls').inert = true;
}

function showControls() {
  if ($('controls').hidden) return;
  document.body.classList.add('controls');
  $('controls').inert = false;
  clearTimeout(controlTimer);
  if (phase === 'playing') controlTimer = setTimeout(() => {
    if (!$('controls').matches(':has(:focus-visible)')) hideControls();
  }, 2000);
}

async function keepAwake() {
  if (wake || document.hidden || phase !== 'playing') return;
  try {
    const lock = await navigator.wakeLock?.request('screen');
    if (!lock) return;
    if (phase !== 'playing' || document.hidden) { await lock.release(); return; }
    wake = lock;
    lock.addEventListener('release', () => { if (wake === lock) wake = null; });
  } catch { /* The browser can decline a wake lock. */ }
}

function requestScreen() {
  if (!document.fullscreenElement && theater.requestFullscreen) {
    theater.requestFullscreen().catch(() => {});
  }
}

function prepare(index) {
  if (index === prepared) { bank.pump(); return; }
  prepared = index;
  const current = score.events[index];
  const previous = score.events[Math.max(0, index - 1)];
  const next = score.events.slice(index + 1, index + 7).map(e => e.key);
  // Current, previous and two upcoming textures. The remaining lookahead
  // stays compressed. Unwanted requests are cancelled on a seek.
  bank.select([current.key, previous.key, ...next], 4);
}

function draw(state) {
  const current = bank.get(state.key);
  const previous = state.mix < 1 ? bank.get(state.previous) : null;
  if (!current || (state.mix < 1 && !previous)) return;
  const bounds = theater.getBoundingClientRect();
  const scale = Math.min(devicePixelRatio || 1, 2, 2160 / Math.max(bounds.width, bounds.height, 1));
  const width = Math.max(1, Math.round(bounds.width * scale));
  const height = Math.max(1, Math.round(bounds.height * scale));
  const signature = [state.key, state.mix, state.opacity, width, height].join(':');
  if (lastDraw === signature) return;
  lastDraw = signature;
  if (canvas.width !== width || canvas.height !== height) {
    canvas.width = width;
    canvas.height = height;
    ctx.imageSmoothingQuality = 'high';
  }
  // Keep the entire central square on even the narrowest phone.
  const size = Math.min(width, height);
  const w = size * current.width / current.height;
  const x = (width - w) / 2, y = (height - size) / 2;
  ctx.fillStyle = 'black';
  ctx.globalAlpha = 1;
  ctx.fillRect(0, 0, width, height);
  if (previous) ctx.drawImage(previous, x, y, w, size);
  ctx.globalAlpha = state.mix;
  ctx.drawImage(current, x, y, w, size);
  if (state.opacity < 1) {
    ctx.globalAlpha = 1 - state.opacity;
    ctx.fillRect(0, 0, width, height);
  }
  ctx.globalAlpha = 1;
}

function queue() {
  if (!raf && !document.hidden) raf = requestAnimationFrame(tick);
}

function tick() {
  raf = 0;
  if (!bank) return;
  const state = stateAt(score, phase === 'start' ? startAt : audio.currentTime);
  prepare(state.index);
  if (phase === 'start') {
    canStart = Boolean(bank.get(state.key) && (state.mix === 1 || bank.get(state.previous)));
    $('play').disabled = starting || !canStart;
    if (!starting && !mediaFailed) {
      const message = canStart ? '' : bank.failed(state.key) ? 'Reconnecting…' : 'Loading…';
      if ($('status').textContent !== message) $('status').textContent = message;
    }
    if (!canStart) queue();
    return;
  }
  draw(state);
  if (state.replay > 0 || audio.ended) {
    if (phase !== 'replay') {
      setPhase('replay');
      $('replay').focus({preventScroll: true});
      wake?.release().catch(() => {});
    }
    $('replay').style.opacity = audio.ended ? 1 : state.replay;
  }
  if (!audio.paused && !audio.ended) queue();
}

function selectEdition() {
  if (!cues) return;
  score = buildScore(cues, subjects, still.checked, rhythm, cutTicks);
  prepared = -1;
  lastDraw = '';
  if (phase === 'start') {
    canStart = false;
    $('play').disabled = true;
  }
  queue();
}

function playbackFailure() {
  if (phase !== 'start') startAt = audio.currentTime || 0;
  audio.pause();
  starting = false;
  mediaFailed = true;
  setPhase('start');
  $('status').textContent = 'Audio unavailable. Press play to retry.';
  $('play').disabled = !canStart;
  queue();
}

function play(fromGate = false) {
  if (!score || !bank) { location.reload(); return; }
  if (starting || (fromGate && !canStart)) return;
  starting = true;
  if (mediaFailed) { mediaFailed = false; audio.load(); }
  if (fromGate || phase === 'replay') {
    if (phase === 'replay') startAt = entryAt;
    if (audio.currentTime !== startAt) audio.currentTime = startAt;
    $('play').disabled = true;
    $('status').textContent = 'Starting…';
    prepare(stateAt(score, startAt).index);
  }
  // Start sound within the activation handler, before any asynchronous work.
  const promise = audio.play();
  if (fromGate) requestScreen();
  // Replay can rewind during the silent tail while the media is still
  // playing. WebKit need not emit a second "playing" event in that case.
  promise.then(enterPlayback, playbackFailure);
}

function toggle() {
  if (phase === 'start') play(true);
  else if (phase === 'replay' || audio.paused) play();
  else audio.pause();
}

function toggleMute() {
  audio.muted = !audio.muted;
  $('mute').setAttribute('aria-pressed', String(audio.muted));
  $('mute').setAttribute('aria-label', audio.muted ? 'Unmute' : 'Mute');
  showControls();
}

function enterPlayback() {
  starting = false;
  mediaFailed = false;
  if (!audio.paused && phase !== 'playing' && audio.currentTime < score.end + 7) {
    setPhase('playing');
    hideControls();
    keepAwake();
  }
  queue();
}
audio.addEventListener('playing', enterPlayback);
audio.addEventListener('pause', () => {
  if (phase === 'playing' && !audio.ended) setPhase('paused');
  wake?.release().catch(() => {});
  queue();
});
for (const event of ['seeking', 'seeked', 'timeupdate', 'ended']) audio.addEventListener(event, queue);
audio.addEventListener('error', playbackFailure);
$('play').onclick = () => play(true);
$('replay').onclick = () => play();
$('pause').onclick = toggle;
$('mute').onclick = toggleMute;
canvas.onclick = toggle;
$('full').hidden = !document.fullscreenEnabled;
$('full').onclick = () => document.fullscreenElement ? document.exitFullscreen().catch(() => {}) : requestScreen();
document.addEventListener('fullscreenchange', () => {
  $('full').setAttribute('aria-label', document.fullscreenElement ? 'Leave full screen' : 'Enter full screen');
  queue();
});
theater.addEventListener('pointermove', e => { if (e.pointerType === 'mouse') showControls(); });
theater.addEventListener('focusout', () => { if (phase === 'playing') showControls(); });
still.onchange = () => { userChoseMotion = true; selectEdition(); };
motion.addEventListener('change', () => {
  if (!userChoseMotion) { still.checked = motion.matches; selectEdition(); }
});
document.addEventListener('keydown', e => {
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === 'Tab') { showControls(); return; }
  if (e.repeat) return;
  if (e.code === 'Space' && !e.target.closest('button, input, a')) {
    e.preventDefault();
    toggle();
  } else if (e.key.toLowerCase() === 'm' && phase !== 'start') toggleMute();
});
window.addEventListener('resize', queue);
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) { keepAwake(); queue(); }
});

async function json(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path + ' HTTP ' + response.status);
  return response.json();
}

function linkedEntry() {
  const fragment = /^#t=(\d+(?:\.\d+)?)$/.exec(location.hash);
  const linkedTime = fragment ? Number(fragment[1]) : NaN;
  return linkedTime >= 0 && linkedTime < cues.end ? linkedTime : (cues.excerpt_start ?? 0);
}

window.addEventListener('hashchange', () => {
  if (!bank) return;
  entryAt = startAt = linkedEntry();
  audio.pause();
  setPhase('start');
  canStart = false;
  $('play').disabled = true;
  queue();
});

async function initialize() {
  let manifest;
  [cues, subjects, rhythm, cutTicks, manifest] = await Promise.all(
    ['cues.json', 'subjects.json?v=3', 'rhythm.json?v=4', 'cut-ticks.json?v=4', 'manifest.json?v=3'].map(json)
  );
  if (subjects.length !== manifest.subjects.length || subjects.some((s, i) => manifest.subjects[i].slug !== s.slug)) {
    throw new Error('Frame manifest and subject score disagree.');
  }
  entryAt = linkedEntry();
  startAt = entryAt;
  if (!Number.isFinite(startAt) || startAt < 0 || startAt >= cues.end) throw new Error('Invalid excerpt start.');
  selectEdition();
  const rasterHeight = Math.min(innerWidth, innerHeight) * (devicePixelRatio || 1);
  const small = navigator.connection?.saveData || navigator.deviceMemory <= 3 || rasterHeight <= 800;
  bank = new FrameBank(manifest, small ? 720 : 1080, queue);
  audio.src = cues.audio;
  queue();
}

initialize().catch(error => {
  console.error(error);
  $('status').textContent = 'Couldn’t load the piece. Press play to retry.';
  $('play').disabled = false;
});

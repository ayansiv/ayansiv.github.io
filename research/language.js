const input = document.querySelector('#prompt');
const distribution = document.querySelector('#distribution');
const list = document.querySelector('#tokens');
const remainder = document.querySelector('#remaining-mass');
const status = document.querySelector('#model-status');
const retry = document.querySelector('#retry');
const percent = new Intl.NumberFormat('en', {style: 'percent', maximumFractionDigits: 1, minimumFractionDigits: 1});

const cache = new Map();
let timer, worker, active = null, queued = null;
let composing = false;
let ready = false;
const loadingMessage = 'Loading model (330 MB)…';

function render(tokens) {
  const rows = document.createDocumentFragment();
  let shown = 0;
  for (const [token, mass] of tokens) {
    const row = document.createElement('li');
    const name = document.createElement('span');
    name.className = 'token';
    name.textContent = JSON.stringify(token);
    const track = document.createElement('span');
    track.className = 'measure';
    track.setAttribute('aria-hidden', 'true');
    const bar = document.createElement('i');
    bar.style.width = mass * 100 + '%';
    track.append(bar);
    const number = document.createElement('span');
    number.className = 'amount';
    number.textContent = mass > 0 && mass < .0005 ? '<0.1%' : percent.format(mass);
    row.append(name, track, number);
    rows.append(row);
    shown += mass;
  }
  list.replaceChildren(rows);
  remainder.textContent = percent.format(Math.max(0, 1 - shown));
  distribution.style.visibility = '';
  retry.hidden = true;
  status.textContent = '';
}

function finish({tokens, error}) {
  const text = active;
  active = null;
  if (tokens) {
    if (cache.size >= 12) cache.delete(cache.keys().next().value);
    cache.set(text, tokens);
  }
  if (text === input.value && !composing) {
    clearTimeout(timer);
    queued = null;
    if (tokens) render(tokens);
    else {
      status.textContent = error || 'Couldn’t load the probabilities.';
      retry.hidden = false;
    }
  }
  runNext();
}

function workerFailed(error) {
  worker?.terminate();
  worker = null;
  ready = false;
  if (active === null) {
    active = queued;
    queued = null;
  }
  finish({error});
}

// Keep only the latest waiting edit while a download or inference is in flight.
function runNext() {
  if (active !== null || queued === null) return;
  try {
    if (!worker) {
      worker = new Worker(new URL('./language-worker.js', import.meta.url), { type: 'module' });
      worker.onmessage = ({data}) => {
        if (data.ready) {
          ready = true;
          runNext();
        } else if (ready) finish(data);
        else workerFailed(data.error);
      };
      worker.onerror = () => workerFailed('The model could not start.');
    }
    if (!ready) {
      status.textContent = loadingMessage;
      return;
    }
    active = queued;
    queued = null;
    status.textContent = 'Computing probabilities…';
    worker.postMessage(active);
  } catch {
    workerFailed('The model could not start.');
  }
}

function edit() {
  clearTimeout(timer);
  queued = null;
  retry.hidden = true;
  const text = input.value;
  if (!composing && cache.has(text)) return render(cache.get(text));
  // Keep the input in place while the updated distribution is being calculated.
  distribution.style.visibility = 'hidden';
  if (!text || composing) {
    status.textContent = '';
    return;
  }
  status.textContent = worker && !ready ? loadingMessage : 'Updating…';
  timer = setTimeout(() => { queued = text; runNext(); }, ready ? 75 : 250);
}
input.addEventListener('compositionstart', () => { composing = true; edit(); });
input.addEventListener('compositionend', () => { composing = false; edit(); });
input.addEventListener('input', edit);
input.addEventListener('keydown', event => {
  if (event.key === 'Escape' && !event.defaultPrevented && !event.isComposing && !composing) {
    event.preventDefault();
    input.blur();
  }
});
retry.addEventListener('click', edit);
document.querySelector('.language').hidden = false;
edit();

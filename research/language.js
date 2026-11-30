const input = document.querySelector('#prompt');
const distribution = document.querySelector('#distribution');
const list = document.querySelector('#tokens');
const remainder = document.querySelector('#remaining-mass');
const status = document.querySelector('#model-status');
const retry = document.querySelector('#retry');
const percent = new Intl.NumberFormat('en', {style: 'percent', maximumFractionDigits: 1, minimumFractionDigits: 1});

// From the pinned browser model. The opening prompt renders before the first download.
const opening = [
  [' lap', .176654014], [' back', .068862755], [' side', .054848376], [' bed', .052321715],
  [' desk', .045009433], [' shoulder', .043559286], [' left', .020558297], [' couch', .016323053],
  [' feet', .013743711], [' chest', .013440609], [' sofa', .013124600], [' shoulders', .013119194],
  [' table', .011828491], [' head', .011698939], [' arm', .011639556], [' right', .010449125],
  [' hand', .010276105], [' leg', .009657817], [' hands', .009595096], [' front', .009348972],
  [' porch', .009338350], [' chair', .008925583], [' knee', .008770293], [' stomach', .007607042],
  [' face', .007444983], [' neck', .006959689], [' stool', .006452984], [' bench', .006175806],
  [' legs', .005881541], [' knees', .004128799], [' balcony', .003834133], [' forehead', .003595808]
];
const cache = new Map([[input.defaultValue, opening]]);
let timer, worker, active = null, queued = null;
let composing = false;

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
    // Preserve the opening example and a few recent edits for immediate backspacing.
    if (cache.size >= 12) cache.delete(Array.from(cache.keys())[1]);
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

// Keep only the latest waiting edit while a download or inference is in flight.
function runNext() {
  if (active !== null || queued === null) return;
  active = queued;
  queued = null;
  try {
    if (!worker) {
      worker = new Worker(new URL('./language-worker.js', import.meta.url), { type: 'module' });
      worker.onmessage = ({data}) => {
        if (data.status) {
          if (active === input.value && !composing) status.textContent = data.status;
        } else finish(data);
      };
      worker.onerror = () => {
        worker.terminate();
        worker = null;
        finish({error: 'The model could not start.'});
      };
    }
    worker.postMessage(active);
  } catch {
    finish({error: 'The model could not start.'});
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
  status.textContent = 'Updating…';
  timer = setTimeout(() => { queued = text; runNext(); }, 250);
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

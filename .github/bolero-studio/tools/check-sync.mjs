// Compare actual canvas draws with measured soundtrack attacks at normal speed.
import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';

const [base = 'http://127.0.0.1:8000', position = '730', duration = '20'] = process.argv.slice(2);
const start = Number(position), stop = start + Number(duration);
const browser = await chromium.launch({channel: 'chrome'});
try {
  const page = await browser.newPage({viewport: {width: 1440, height: 900}});
  await page.addInitScript(() => {
    const urls = new WeakMap();
    const blob = Response.prototype.blob;
    Response.prototype.blob = async function (...args) {
      const result = await blob.apply(this, args);
      urls.set(result, this.url);
      return result;
    };
    const decode = window.createImageBitmap.bind(window);
    window.createImageBitmap = async (source, ...args) => {
      const bitmap = await decode(source, ...args);
      urls.set(bitmap, urls.get(source));
      return bitmap;
    };
    const draw = CanvasRenderingContext2D.prototype.drawImage;
    let dominant, last, queued = false;
    window.projections = [];
    CanvasRenderingContext2D.prototype.drawImage = function (image, ...args) {
      draw.call(this, image, ...args);
      if (this.globalAlpha >= .5) dominant = urls.get(image);
      if (queued) return;
      queued = true;
      // A dissolve draws both plates synchronously. Inspect the resulting
      // dominant exposure once both layers have been submitted to canvas.
      queueMicrotask(() => {
        queued = false;
        if (!dominant || dominant === last) return;
        last = dominant;
        window.projections.push({path: new URL(dominant).pathname, at: document.querySelector('audio').currentTime});
      });
    };
  });
  await page.goto(new URL('/bolero/#t=' + start, base).href);
  await page.locator('#play').click();
  await page.waitForFunction(t => document.querySelector('audio').currentTime >= t &&
    document.body.dataset.screen === 'playing', stop, {timeout: (stop - start + 40) * 1000});
  const samples = await page.evaluate(async ({start, stop}) => {
    const read = async name => (await fetch(name)).json();
    const {buildScore} = await import('./score.js?v=4');
    const [cues, subjects, rhythm, ticks] = await Promise.all(
      ['cues.json','subjects.json?v=3','rhythm.json?v=4','cut-ticks.json?v=4'].map(read));
    const score = buildScore(cues, subjects, false, rhythm, ticks);
    const expected = score.events.filter(e => e.hit >= start + .5 && e.hit < stop - .25);
    return expected.map(event => {
      let segment = '/final-noise.webp';
      if (event.key !== 'final') {
        const [subject, style] = event.key.split('/').map(Number);
        segment = '-' + subjects[subject].slug + '/' + String(style + 1).padStart(2,'0') + '-';
      }
      const actual = window.projections.find(p => p.path.includes(segment));
      return {key: event.key, lag: actual ? (actual.at - event.hit) * 1000 : null};
    });
  }, {start, stop});
  assert(samples.length && samples.every(s => s.lag !== null), 'A scheduled exposure was missed');
  const lag = samples.map(s => s.lag).sort((a,b) => a - b);
  const percentile = p => lag[Math.floor(p * (lag.length - 1))];
  console.log(samples.length, 'attacks between', start, 'and', stop, 'seconds: median / p95 / max draw delay (ms)',
    ...[percentile(.5), percentile(.95), lag.at(-1)].map(n => n.toFixed(1)));
  assert(lag[0] > -10 && percentile(.95) < 85, 'Check canvas presentation against the soundtrack clock');
} finally {
  await browser.close();
}

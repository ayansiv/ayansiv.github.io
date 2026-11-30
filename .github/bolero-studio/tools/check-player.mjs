// Regression check for replaying during the silent tail on touch browsers.
import assert from 'node:assert/strict';
import {chromium, devices, webkit} from 'playwright-core';

const [engine = 'webkit', base = 'http://127.0.0.1:8000'] = process.argv.slice(2);
assert(['webkit', 'chromium'].includes(engine), 'Choose webkit or chromium.');
const apple = engine === 'webkit';
const browser = apple ? await webkit.launch() : await chromium.launch({channel: 'chrome'});
try {
  const page = await browser.newPage({
    ...devices[apple ? 'iPhone 13' : 'Pixel 7'],
    reducedMotion: 'reduce',
  });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto(new URL('/bolero/', base).href);
  const cues = await page.evaluate(async () => (await fetch('cues.json')).json());
  const phase = value => page.waitForFunction(
    expected => document.body.dataset.screen === expected, value,
  );
  const seek = async time => {
    await page.locator('audio').evaluate((audio, position) => { audio.currentTime = position; }, time);
    await page.waitForFunction(target => {
      const audio = document.querySelector('audio');
      return !audio.seeking && Math.abs(audio.currentTime - target) < 1;
    }, time);
  };
  assert(await page.locator('#still').isChecked());
  await page.locator('#play').tap();
  await phase('playing');
  await page.waitForFunction(() => document.querySelector('audio').currentTime > 0.1);
  await page.locator('canvas').tap({position: {x: 30, y: 50}});
  await phase('paused');
  await page.locator('#pause').tap();
  await phase('playing');
  await seek(cues.end + 7.15);
  await phase('replay');
  // The audio may already be playing when replay seeks back to the start.
  await page.locator('#replay').tap();
  await phase('playing');
  assert(await page.locator('audio').evaluate(a => a.currentTime < 2 && !a.paused));
  assert.deepEqual(errors, []);
  console.log(engine + ' touch playback and silent-tail replay passed.');
} finally {
  await browser.close();
}

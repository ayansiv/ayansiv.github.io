# Boléro studio

The score, player, and finished editions live in `bolero/` at the repository root. The existing GitHub Pages workflow publishes that directory on pushes to `main`. The production workspace sits under `.github/`, which the Pages artifact excludes.

## Rebuild

From the repository root, use Python 3.12 and Node 22 or newer.

```sh
python -m pip install -r .github/bolero-studio/requirements-frames.txt
python .github/bolero-studio/art/prepare_masters.py
python .github/bolero-studio/build_frames.py
python .github/bolero-studio/audio/prepare.py
node .github/bolero-studio/tools/verify-score.mjs
python .github/bolero-studio/tools/serve.py
```

The audio step uses FFmpeg. Its source, license, and cue derivation are documented in [the recording notes](audio/README.md). Generated object portraits are retained in `art/sources/`. The first art step expands each square composition onto a 3840 × 2160 canvas. Large intermediate files are ignored by Git. The plate builder accepts optional 4K manually prepared woodcut, engraving, chrome, and dream prints in `prerendered/NN-slug/`. For the shipped edition it derives every treatment from the registered master itself. The manifest records the compressed size and measured luminance of each finished WebP.

Open `http://localhost:8000/bolero/` to play. To replace the recording, open `http://localhost:8000/.github/bolero-studio/tools/cue-tapper.html`, bring in the new audio, and mark the melody entrances, modulation, crash, and audible end. The exported path is relative to `bolero/`. Leave at least eight seconds of digital silence after the audible-end cue for the replay glyph to finish appearing.

## Edit the piece

`bolero/subjects.json` sets the order and positions of the twenty-two objects. Statement numbers start at one. A fractional position divides the time until the next melody entrance. For a different arrangement, an explicit `subject_starts` array of twenty-two ascending seconds in the cue sheet overrides these positions. The first subject starts at zero. Optional `excerpt_start` begins playback inside the complete score.

`bolero/score.js` compiles the recording’s cues into a sequence of still frames and fades. The opening wheel waits for the flute. Acts I–III pass through the fourteen treatments once per object. Acts IV–V cycle through the treatments on an exponential curve. At the modulation the light cone holds a single clear exposure. The last chord cuts to frozen noise. The still edition uses one image per object with long dissolves. Both editions use the same media clock for the black and the replay fade.

The browser retains four priority textures and fetches a small number of upcoming images in compressed form. In portrait the image fits the complete central square. The start control works inline when the browser declines full screen. No runtime assets come from another host.

See [film and flash proofs](tools/proofing.md) for the offline film renderer, the compression comparison, and the flash-screening procedure.

For the touch-playback regression check, install `playwright-core` locally inside this studio directory and use its CLI to install WebKit. With the preview server running, run `node .github/bolero-studio/tools/check-player.mjs webkit` from the repository root. Pass `chromium` to exercise an installed Google Chrome. The check uses phone emulation, a single tap to start audio, pause/resume, and replay while the silent tail is still playing.

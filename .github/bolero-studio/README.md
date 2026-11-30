# Boléro studio

The score, player, and finished editions live in `bolero/` at the repository root. The existing GitHub Pages workflow publishes that directory on pushes to `main`. The production workspace sits under `.github/`, which the Pages artifact excludes.

## Rebuild

From the repository root, use Python 3.12 and Node 22 or newer.

```sh
python -m pip install -r .github/bolero-studio/requirements-frames.txt
python .github/bolero-studio/art/prepare_masters.py
python .github/bolero-studio/build_frames.py
python .github/bolero-studio/audio/prepare.py
python .github/bolero-studio/tools/compose_cuts.py
node .github/bolero-studio/tools/verify-score.mjs
python .github/bolero-studio/tools/serve.py
```

The audio step uses FFmpeg. Its source, license, and cue derivation are documented in [the recording notes](audio/README.md). Generated object portraits are retained in `art/sources/`. The first art step expands each square composition onto a 3840 × 2160 canvas. Large intermediate files are ignored by Git. The plate builder accepts optional 4K manually prepared woodcut, engraving, chrome, and dream prints in `prerendered/NN-slug/`. For the shipped edition it derives every treatment from the registered master itself.

The builder reads permanent numeric asset IDs and slugs from `bolero/subjects.json`. Each object has fourteen prints at each size. Glitch and noise choose their techniques deterministically by asset ID. Dither and pixel plates use their exact palettes in lossless WebP. ASCII uses a 48-color terminal palette to preserve the small counters in each glyph. To reprint a selection, run `build_frames.py --only 23 46 --styles ascii dither`. After incremental prints, `build_frames.py --finish-only` checks the dimensions and exposure of both editions, reports sizes by medium, and writes paths, byte counts, and measured luminances to the manifest. The frozen-noise exposure is anchored to object 22, the original light cone.

Open `http://localhost:8000/bolero/` to play. The cue tapper at `/.github/bolero-studio/tools/cue-tapper.html` edits the melodic landmarks. The recording-specific percussion map lives in `bolero/rhythm.json`. The [recording notes](audio/README.md) describe how to reproduce its measurements from the distributed AAC. A different performance needs its own attack map. Leave at least eight seconds of silence after the audible-end cue for the replay glyph.

## Edit the piece

`bolero/subjects.json` lists the 95 objects by permanent asset ID. Its `order` field gives the editorial sequence within the five acts. Optional `excerpt_start` in `cues.json` begins playback inside the complete score.

`tools/compose_cuts.py` distributes the 1,330 exposures along one accelerating curve from the first drum stroke to the crash. It rounds the cumulative count at two-bar boundaries, then places each exposure on the recording’s rhythm map, favoring recurring snare figures, prominent attacks and quarter-note subject entrances. The opening flute, key change, return to C and final chord keep their written positions. Three eighth-note subdivisions carry the pulse through the held orchestral note in the last snare rest. The output, `bolero/cut-ticks.json`, contains 95 rows of 14 cues. The studio check verifies that every image–style pairing appears once and that average shot duration falls across successive musical phrases.

`bolero/score.js` places the halfway point of each 50 or 80 ms dissolve on its rhythmic cue. The first plate is visible at zero. Adjacent objects can share a medium at the handoff. At the modulation, the clear light cone cuts in on E major and the next image arrives an eighth note later. The cone’s photograph exchanges places with the photograph of the object on screen at the key change so each pairing appears once. The cone’s noise treatment leads into a separate frozen noise frame on the last chord. The still edition shows each object once with a longer dissolve. Both editions follow the media clock into the black and replay fade.

The browser retains four priority textures and fetches a small number of upcoming images in compressed form. In portrait the image fits the complete central square. A link such as `/bolero/#t=370` opens at a musical cue in seconds, with the usual play and still-image controls. Replay returns to that entry point. The start control works inline when the browser declines full screen. No runtime assets come from another host.

See [film and flash proofs](tools/proofing.md) for the offline film renderer, the compression comparison, and the flash-screening procedure.

To measure the player at normal speed, run `node .github/bolero-studio/tools/check-sync.mjs http://127.0.0.1:8000 730 20` with the preview server running. The last two arguments are the starting media time and sample duration in seconds. The test compares the first canvas draw dominated by each incoming plate with its soundtrack attack. It reports delays against the browser’s audio clock.

For the touch-playback regression check, install `playwright-core` locally inside this studio directory and use its CLI to install WebKit. With the preview server running, run `node .github/bolero-studio/tools/check-player.mjs webkit` from the repository root. Pass `chromium` to exercise an installed Google Chrome. The check uses phone emulation, a single tap to start audio, pause/resume, and replay while the silent tail is still playing.

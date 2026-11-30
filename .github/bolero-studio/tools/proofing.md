# Film and flash proofs

Run the commands from the repository root. The film renderer needs Node, Python, Pillow and FFmpeg with libx264. The flash screen additionally uses NumPy and Numba.

```sh
python .github/bolero-studio/tools/proof_film.py opening.mp4 --start 0 --stop 58 --video-kbps 750 --verify-hits
python .github/bolero-studio/tools/proof_film.py coda.mp4 --start 805 --stop 860.99 --video-kbps 750 --verify-hits
python .github/bolero-studio/tools/proof_film.py attacks.mp4 --height 720 --fps 60 --start 0 --stop 16 --verify-hits
python .github/bolero-studio/tools/proof_film.py closing-attacks.mp4 --height 720 --fps 60 --start 844 --stop 850 --verify-hits
python .github/bolero-studio/tools/proof_film.py still.mp4 --height 720 --fps 60 --start 13.5 --stop 16.5 --still --verify-hits
python .github/bolero-studio/tools/audit_flashes.py --height 1080 --width 1920 --screen-height 1080
python .github/bolero-studio/tools/audit_flashes.py --height 1080 --width 1024 --screen-height 576
python .github/bolero-studio/tools/audit_flashes.py --height 720 --width 390 --screen-height 844
```

## Film comparison

The renderer calls the release's `buildScore` and `stateAt` in Node with the same cue sheet, subject order, attack map and edit as the player. It resolves each frame through the delivery manifest, composites the delivered WebPs in sRGB, synchronizes the release audio, and leaves the film black through the end of the tail. Replay is a browser control. Omit the excerpt limits to render the whole score and add `--still` for the still edition. Omit `--video-kbps` for CRF 20. Pass `--ffmpeg` for a local executable.

The 1080p24 budget proof uses 750 kbps for video and 160 kbps for audio. Those nominal rates together project to 97.9 MB over 861 seconds before container overhead. The opening 58 seconds use 6.33 MB. The closing 55.99 seconds use 5.55 MB, including the silent tail.

Comparing decoded film frames with the source WebPs at matching moments, the opening engraving at 1.875 seconds measured 26.3 dB RGB PSNR and retained 73% of the mean horizontal luma difference between adjacent pixels. The ASCII wheel at 10.208 seconds measured 22.9 dB and retained 74% of its horizontal fine contrast. The clear light cone at 815.167 seconds measured 40.4 dB, and the frozen noise at 847.667 seconds retained 77% of its fine contrast. The player delivers the original WebPs directly.

## Attack-centered timing

The 1,330 object exposures select distinct positions in the recording-specific percussion map. There are 1,037 measured attacks and 290 positions estimated from local snare phase. The remaining three positions, ticks 6090, 6093 and 6096, follow the meter through the last snare rest. The first engraved wheel reaches equal weight with the woodcut at 1.693 seconds. The ASCII plate reaches equal weight on the flute entrance at 10.031 seconds. The clear cone cuts in at 815.022 seconds on the E-major entrance. Frozen noise follows the object exposures at the measured final attack at 847.521 seconds. [Measurement method](../audio/README.md)

The moving edition starts each 80 ms quarter-note dissolve 40 ms before its target. It starts each 50 ms subdivision dissolve 25 ms ahead. The still edition starts each 1.2-second subject dissolve 600 ms ahead, and its final one-second noise dissolve begins 500 ms ahead. The opening image is already visible at the first drum stroke. The proof renderer calls the browser's score function at every target time, checking the selected plate and 50% blend weight for all 1,328 moving dissolves and 95 still dissolves. The score function's midpoint error is below a microsecond. Screens present on their own refresh cycle.

With `--verify-hits`, the renderer decodes its finished film, takes the stable pictures on either side of each transition, and estimates each intermediate picture's relative weight by projection onto the difference in RGB. At 60 fps, all 14 transitions in the opening 16-second study first showed a majority of the arriving picture between +0.3 and +15.0 ms from the target, with a median of +4.7 ms. The closing six-second study measured nine transitions, including the three through the snare rest, from −1.0 to +15.7 ms, with a median of +7.0 ms. The first still-edition dissolve reached that threshold at +4.3 ms. The 24 fps capped films gave medians of +11.0 ms for 55 opening transitions and +29.5 ms for 100 coda transitions. These measurements include video compression and presentation-frame quantization.

## Flash screen

The tool reads the actual cue sheet, score events and decoded WebPs. It checks every rolling one-second window at the instant a new transition enters it, including fades that begin before the window. An opening cut from black and the ending fade to black count as transitions. The still edition can be checked separately with `--still`.

A canvas tween interpolates three sRGB channels between two fixed colors. Relative luminance is a positively weighted sum of their convex sRGB-to-linear transfer functions. Along a tween it can have one interior minimum. This bounds a pixel to at most two opposing changes in a single tween, even when the before and after luminances are identical. The timing test counts each entire intersecting tween as a potential full general flash regardless of luminance, area or how little of the tween falls inside the window. If more than three envelopes intersect, it constructs an upper and lower luminance bound at each pixel using the per-channel extrema across every intersecting fade. Every location capable of a single 0.10 luminance change from a darker level below 0.80 is included, even if the pixel never reverses. A candidate area above 25% in any 341×256 field requires editing or further review.

For red, the test samples each fade at intervals of at most 1/60 second, including both endpoints. It calculates linear-light saturated-red membership and CIE 1976 u′v′ path length at every potentially relevant pixel. Four completed red flashes in a second would require at least six more qualifying chromaticity transitions after the first completion, each greater than 0.2. The initial candidate mask includes every pixel with at least 1.2 of chromaticity travel and a saturated-red sample in any intersecting transition. It includes whole transitions that extend outside the second and counts travel in every direction. A sliding 341×256 CSS-pixel rectangle measures the area of that mask.

If a field exceeds 25%, a second check looks for six separate changes. It counts a possible change as soon as the bounding box of encountered u′v′ values has a diagonal of 0.2 and has encountered saturated red. It restarts the box at that moment. The enclosing box permits false positives, and red anywhere in that box qualifies. A field exceeding 25% after this second check requires review. The screen uses no exemption for noise or fine patterns. [WCAG 2.2 flash definitions](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

| Screen and delivered edition | Maximum tween envelopes in one second, animated / still | Maximum candidate red field, animated / still |
| --- | --- | --- |
| 1920×1080, 1080p | 3 / 1 | 15.05% / 24.05% |
| 1024×576, 1080p | 3 / 1 | 7.44% / 15.67% |
| 390×844, 720p | 3 / 1 | 4.11% / 9.88% |

The moving edit was screened at all three viewports. Its native and 1024-pixel red peaks occurred at 511.64 seconds. The portrait peak occurred at 846.94 seconds. Every moving window intersected at most three transitions, and none required the separate red-change check.

The still-edition figures carry over from the previous 95-object edit. The source WebP tree, ordered pairs of still images and fade durations are identical. The shortest stable hold between fades is 4.620 seconds, so a rolling one-second window can intersect only one fade, giving the same set of pixel transitions in this test. Five native-size still windows needed the separate-change check. Every tested combination fell below the 25% review threshold.

These are offline checks of authored playback at the specified viewports. The red test samples finite times, and uses Pillow's resampling and rounding for the browser's sRGB canvas. GPU interpolation, presentation timing, display calibration, viewing distance, zoom, user-triggered seeks and recovery from stalled image delivery can differ. The warning and still edition remain part of the work. Repeat the checks when frames or timing change.

# Film and flash proofs

Run the commands from the repository root. The film renderer needs Node, Python, Pillow and FFmpeg with libx264. The flash screen additionally uses NumPy and Numba.

```sh
python .github/bolero-studio/tools/proof_film.py opening.mp4 --start 0 --stop 58 --video-kbps 750
python .github/bolero-studio/tools/proof_film.py coda.mp4 --start 805 --stop 860.99 --video-kbps 750
python .github/bolero-studio/tools/audit_flashes.py --height 1080 --width 1920 --screen-height 1080
python .github/bolero-studio/tools/audit_flashes.py --height 1080 --width 1024 --screen-height 576
python .github/bolero-studio/tools/audit_flashes.py --height 720 --width 390 --screen-height 844
```

## Film comparison

The renderer calls the release's `buildScore` and `stateAt` in Node. It resolves each frame through the delivery manifest, including alternate glitch and noise plates chosen by the score. It composites the delivered WebPs in sRGB, synchronizes the release audio, and leaves the film black through the end of the tail. Replay is a browser control. Omit the excerpt limits to render the whole score and add `--still` for the still edition. Omit `--video-kbps` for CRF 20. Pass `--ffmpeg` for a local executable.

The 1080p24 budget proof uses 750 kbps for video and 160 kbps for audio. Those nominal rates together project to 97.9 MB over 861 seconds before container overhead. The opening 58 seconds of the recut use 6.54 MB. The closing 55.99 seconds use 5.33 MB, including the silent tail.

Comparing decoded film frames with the source WebPs at matching moments, the opening engraving at 2 seconds measured 24.8 dB RGB PSNR and retained 63% of the mean horizontal luminance difference between adjacent pixels. The ASCII wheel at 10.5 seconds measured 24.6 dB. The alternate noise plate at 24 seconds measured 21.7 dB and retained 70% of its horizontal fine contrast. The clear light cone at 816 seconds measured 42.6 dB, and the frozen final noise at 849 seconds retained 73% of its fine contrast. The same score delivered as WebPs keeps these printed textures intact.

## Recut timing

The four opening bars occupy 10 seconds in this recording. The first image change lands on the third beat at 1.667 seconds and the flute enters at 10.0. Every 45-second statement contains nine two-bar snare cells. All 1,334 exposures fall on the shared sixth-beat grid, 265 choose an alternate noise or glitch plate, and 60.6% land on quarter notes. The score holds the clear cone for one bar at the E-major modulation at 815.0 seconds, resumes movement at 817.5, moves to eighth-note cuts on the return to C at 835.0, and freezes on noise at the last attack at 847.5.

## Flash screen

The tool reads the actual cue sheet, score events and decoded WebPs. It checks every rolling one-second window at the instant a new transition enters it, including fades that begin before the window. An opening cut from black and the ending fade to black count as transitions. The still edition can be checked separately with `--still`.

A canvas tween interpolates three sRGB channels between two fixed colors. Relative luminance is a positively weighted sum of their convex sRGB-to-linear transfer functions. Along a tween it can have one interior minimum. This bounds a pixel to at most two opposing changes in a single tween, even when the before and after luminances are identical. The timing test counts each entire intersecting tween as a potential full general flash regardless of luminance, area or how little of the tween falls inside the window. If more than three envelopes intersect, it constructs an upper and lower luminance bound at each pixel using the per-channel extrema across every intersecting fade. Every location capable of a single 0.10 luminance change from a darker level below 0.80 is included, even if the pixel never reverses. A candidate area above 25% in any 341×256 field requires editing or further review.

For red, the test samples each fade at intervals of at most 1/60 second, including both endpoints. It calculates linear-light saturated-red membership and CIE 1976 u′v′ path length at every potentially relevant pixel. Four completed red flashes in a second would require at least six more qualifying chromaticity transitions after the first completion, each greater than 0.2. The initial candidate mask includes every pixel with at least 1.2 of chromaticity travel and a saturated-red sample in any intersecting transition. It includes whole transitions that extend outside the second and counts travel in every direction. A sliding 341×256 CSS-pixel rectangle measures the area of that mask.

If a field exceeds 25%, a second check looks for six separate changes. It counts a possible change as soon as the bounding box of encountered u′v′ values has a diagonal of 0.2 and has encountered saturated red. It restarts the box at that moment. The enclosing box permits false positives, and red anywhere in that box qualifies. A field exceeding 25% after this second check requires review. The screen uses no exemption for noise or fine patterns. [WCAG 2.2 flash definitions](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

| Screen and delivered edition | Maximum tween envelopes in one second, animated / still | Maximum candidate red field, animated / still |
| --- | --- | --- |
| 1920×1080, 1080p | 3 / 1 | 11.00% / 22.98% |
| 1024×576, 1080p | 3 / 1 | 7.76% / 17.08% |
| 390×844, 720p | 3 / 1 | 3.81% / 12.03% |

Five windows in the native-size still edition needed the separate-change check. Every tested combination fell below the 25% review threshold.

These are offline checks of authored playback at the specified viewports. The red test samples finite times, and uses Pillow's resampling and rounding for the browser's sRGB canvas. GPU interpolation, presentation timing, display calibration, viewing distance, zoom, user-triggered seeks and recovery from stalled image delivery can differ. The warning and still edition remain part of the work. Repeat the checks when frames or timing change.

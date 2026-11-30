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

The renderer calls the release's `buildScore` and `stateAt` in Node. It composites the delivered WebPs in sRGB, synchronizes the release audio, and leaves the film black through the end of the tail. Replay is a browser control. Omit the excerpt limits to render the whole score and add `--still` for the still edition. Omit `--video-kbps` for CRF 20. Pass `--ffmpeg` for a local executable.

The 1080p24 budget proof uses 750 kbps for video and 160 kbps for audio. Those nominal rates together project to 97.9 MB over 861 seconds before container overhead. The opening 58 seconds use 5.96 MB. The final 55.99 seconds use 3.66 MB, including the long held light cone and silent tail.

Comparing decoded film frames with the source WebPs at matching moments, the wheel engraving at 12 seconds measured 26.3 dB RGB PSNR and retained 74% of the mean horizontal luminance difference between adjacent pixels. The wheel noise at 53.5 seconds retained 50%, and the fast light-cone noise at 813.875 seconds retained 63%. The held light cone at 825 seconds measured 47.9 dB PSNR. These excerpts motivated distributing the artwork as independently decodable frames.

## Flash screen

The tool reads the actual cue sheet, score events and decoded WebPs. It checks every rolling one-second window at the instant a new transition enters it, including fades that begin before the window. An opening cut from black and the ending fade to black count as transitions. The still edition can be checked separately with `--still`.

A canvas tween interpolates three sRGB channels between two fixed colors. Relative luminance is a positively weighted sum of their convex sRGB-to-linear transfer functions. Along a tween it can have one interior minimum. This bounds a pixel to at most two opposing changes in a single tween, even when the before and after luminances are identical. The timing test counts each entire intersecting tween as a potential full general flash regardless of luminance, area or how little of the tween falls inside the window. More than three calls for review.

For red, the test samples each fade at intervals of at most 1/60 second, including both endpoints. It calculates linear-light saturated-red membership and CIE 1976 u′v′ path length at every potentially relevant pixel. Four completed red flashes in a second would require at least six more qualifying chromaticity transitions after the first completion, each greater than 0.2. The initial candidate mask includes every pixel with at least 1.2 of chromaticity travel and a saturated-red sample in any intersecting transition. It includes whole transitions that extend outside the second and counts travel in every direction. A sliding 341×256 CSS-pixel rectangle measures the area of that mask.

If a field exceeds 25%, a second check looks for six separate changes. It counts a possible change as soon as the bounding box of encountered u′v′ values has a diagonal of 0.2 and has encountered saturated red. It restarts the box at that moment. The enclosing box permits false positives, and red anywhere in that box qualifies. A field exceeding 25% after this second check requires review. The screen uses no exemption for noise or fine patterns. [WCAG 2.2 flash definitions](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)

| Screen and delivered edition | Maximum tween envelopes in one second, animated / still | Maximum candidate red field, animated / still |
| --- | --- | --- |
| 1920×1080, 1080p | 3 / 1 | 17.73% / 22.98% |
| 1024×576, 1080p | 3 / 1 | 7.22% / 17.08% |
| 390×844, 720p | 3 / 1 | 3.58% / 12.03% |

Five windows in the native-size still edition needed the separate-change check. Every tested combination fell below the 25% review threshold.

These are offline checks of authored playback at the specified viewports. The red test samples finite times, and uses Pillow's resampling and rounding for the browser's sRGB canvas. GPU interpolation, presentation timing, display calibration, viewing distance, zoom, user-triggered seeks and recovery from stalled image delivery can differ. The warning and still edition remain part of the work. Repeat the checks when frames or timing change.

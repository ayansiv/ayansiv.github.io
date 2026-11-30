# Boléro recording and cues

Maurice Ravel composed *Boléro*. Omega13a made this digital orchestration in MuseScore 4 with MuseSounds and published it in 2025 under CC BY 4.0. The release transcodes the stereo Opus file to AAC at 160 kbps, tapers the last quarter-second of room sound, and appends nine seconds of silence. Both the release page and the audio metadata credit the source. [Original recording](https://commons.wikimedia.org/wiki/File:Bol%C3%A9ro_%E2%80%93_Maurice_Ravel.ogg) · [License](https://creativecommons.org/licenses/by/4.0/)

Run `python .github/bolero-studio/audio/prepare.py` with FFmpeg on PATH to reproduce the soundtrack. The script verifies the source hash and downloads into a temporary directory. It also accepts a local original via `--source` and an executable via `--ffmpeg`.

This rendering holds quarter note = 72 throughout. There are four introductory bars in triple meter. The first flute melody enters at 10 seconds and subsequent melody entrances fall at 45-second intervals. The cue sheet marks the entrance of the melody, two bars after each interlude begins. These timings belong to this recording.

The bass moves to E at the 815-second bar line, bar 327, and back to C at 835 seconds. The final downbeat falls at 847.5 seconds, bar 340. The final accent in the decoded recording arrives at 847.521 seconds. The reverberation decays through 851.99 seconds, and the nine added seconds keep pause, replay, and the visual ending on a single media clock. [Score](https://github.com/nsceaux/Ravel_Bolero)

## Percussion timing

Run `python .github/bolero-studio/audio/measure_rhythm.py` with Python, NumPy, SciPy and FFmpeg to rebuild `bolero/rhythm.json`. The release map was generated with Python 3.12.7, NumPy 1.26.4, SciPy 1.13.1 and FFmpeg 9.0.2. The script fingerprints the distributed AAC, decodes its stereo stream at 32 kHz and works in 15-second chunks. The recording and the score give 169 two-bar snare figures followed by the written ending. This yields 4,064 possible attacks. A tick is one sixth of one quarter note. [Notated snare part](https://github.com/nsceaux/Ravel_Bolero/blob/master/notes/tambour.ily)

Each snare entry gives the score tick, the attack time in media seconds, a confidence label, and the attack's spectral salience rank within its two-bar phrase. A measured attack is a local maximum in the positive rate of energy change across five bands spanning 400 Hz to 14.5 kHz. The detector uses zero-phase filters, 2 ms sampling, and 12 ms differences in smoothed log energy. It requires at least three bands to rise together and compares each peak with its local background. The 2,991 measured entries satisfy these conditions. Another 1,073 snare entries use the locally observed phase of neighboring eighth-note or triplet attacks. The full orchestral mix limits how reliably an individual snare stroke can be isolated, particularly in the final tutti.

In bar 339, the upper strings descend in triplet sixteenths and tie the third note through the middle of the bar while the snare rests. Three metrical markers continue the visual eighth-note pulse here. The builder interpolates between snare ticks 6087 (845.427 s) and 6097 (846.812 s), giving ticks 6090, 6093 and 6096 at 845.843, 846.258 and 846.674 s. These entries carry `source: "metrical"`, `confidence: "interpolated"` and zero measured accent. The header lists their absolute ticks in `metrical_ticks`. [First violin part](https://github.com/nsceaux/Ravel_Bolero/blob/master/notes/violon1.ily) · [Snare part](https://github.com/nsceaux/Ravel_Bolero/blob/master/notes/tambour.ily)

| Score passage | Measured attacks | Median measured delay after nominal tick |
| --- | ---: | ---: |
| 0–10 s, four-bar introduction | 39 of 48 | 31 ms |
| 10–235 s | 838 of 1,080 | 38 ms |
| 235–370 s | 384 of 648 | 22 ms |
| 370–550 s | 761 of 864 | 12 ms |
| 550–730 s | 611 of 864 | 14 ms |
| 730–815 s | 269 of 408 | 21 ms |
| 815 s to the final accent | 89 of 152 | 14 ms |

The first bar's ten measured centers are 0.013, 0.445, 0.587, 0.735, 0.867, 1.283, 1.419, 1.559, 1.693 and 2.113 seconds. The grid marks the opening flute bar at 10.0 seconds, and the measured percussion transient lands at 10.031. During the four intro bars, measured quarter-beat strokes trail the grid by a median of 29 ms and intervening triplet subdivisions by 32 ms. From 805 seconds through the final accent those medians are 19 ms and 26 ms.

In the previous 1,334-exposure cut, 53 hits occupied rests in the written drum part. Among 950 visual cues coinciding with measured attacks, the midpoint of the previous fade arrived late on 93.6% of cues. Median lateness was 25.8 ms, with the 10th–90th percentile spanning 5.2–47.2 ms. The beat map lets an edit place the midpoint directly on the recorded rise.

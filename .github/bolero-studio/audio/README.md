# Boléro recording and cues

Maurice Ravel composed *Boléro*. Omega13a made this digital orchestration in MuseScore 4 with MuseSounds and published it in 2025 under CC BY 4.0. The release transcodes the stereo Opus file to AAC at 160 kbps, tapers the last quarter-second of room sound, and appends nine seconds of silence. Both the release page and the audio metadata credit the source. [Original recording](https://commons.wikimedia.org/wiki/File:Bol%C3%A9ro_%E2%80%93_Maurice_Ravel.ogg) · [License](https://creativecommons.org/licenses/by/4.0/)

Run `python .github/bolero-studio/audio/prepare.py` with FFmpeg on PATH to reproduce the soundtrack. The script verifies the source hash and downloads into a temporary directory. It also accepts a local original via `--source` and an executable via `--ffmpeg`.

This rendering holds quarter note = 72 throughout. There are four introductory bars in triple meter. The first flute melody enters at 10 seconds and subsequent melody entrances fall at 45-second intervals. The cue sheet marks the entrance of the melody, two bars after each interlude begins. These timings belong to this recording.

The bass moves to E at 815 seconds, bar 327, and back to C at 835 seconds. The last tutti attack lands at 847.5 seconds, bar 340. These pitches and attacks were checked in the decoded audio. The last 4.49 seconds are the decay of that final attack. The audible-end cue is 851.99 seconds, and the nine added seconds keep pause, replay, and the visual ending on a single media clock. [Score](https://github.com/nsceaux/Ravel_Bolero)

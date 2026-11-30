"""Locate scored drum attacks in the released AAC, in the player's media time."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import butter, sosfiltfilt


SITE = Path(__file__).resolve().parents[3] / "bolero"
RATE, HOP = 32000, 64
STEP = HOP / RATE
BANDS = [(400, 1000), (1000, 2500), (2500, 5300), (5300, 9500), (9500, 14500)]
CELL = [0,3,4,5,6,9,10,11,12,15,18,21,22,23,24,27,28,29,30,31,32,33,34,35]
ENDING = [0,3,13,14,15,16,17,18]
METRICAL_TICKS = [6090, 6093, 6096]
SIXTHS_PER_SECOND = 72 / 60 * 6
RELEASE_SHA256 = "46d252394f044fcb6ebc6aa76468833a5931ffdaf1742cb8fa9afb674336ad5d"


def spectral_rise(samples):
    """Positive changes in log energy across five bands at 2 ms resolution."""
    window = RATE * 15
    pad = RATE // 4
    envelopes = np.empty((len(BANDS), len(samples)//HOP), np.float32)
    for band, (lo, hi) in enumerate(BANDS):
        kernel = butter(3, [lo,hi], btype="bandpass", fs=RATE, output="sos")
        for first in range(0, len(samples)//HOP*HOP, window):
            stop = min(len(samples)//HOP*HOP, first + window)
            left, right = max(0,first-pad), min(len(samples),stop+pad)
            # Filter forwards and backwards to avoid shifting the acoustic onset.
            audio = sosfiltfilt(kernel, samples[left:right], axis=0)
            blocks = audio[first-left:stop-left].reshape(-1, HOP, 2)
            envelopes[band, first//HOP:stop//HOP] = np.mean(blocks**2, axis=(1,2))
    smoothed = uniform_filter1d(envelopes, 5, axis=1, mode="nearest")
    decibels = 10*np.log10(np.maximum(smoothed, 1e-14))
    padded = np.pad(decibels, ((0,0),(3,3)), mode="edge")
    return np.maximum(0, padded[:,6:] - padded[:,:-6])


def locate(samples):
    ticks = np.array([36*n + beat for n in range(169) for beat in CELL] +
                     [169*36 + beat for beat in ENDING])
    nominal = ticks / SIXTHS_PER_SECOND
    rise = spectral_rise(samples)
    frames = (np.arange(rise.shape[1]) + .5)*STEP
    # Evaluate on the media's sample grid. The shortest written interval is
    # 138.9 ms; adjacent search windows do not share an attack.
    lags = np.arange(-24, 42)*STEP
    indices = np.rint((nominal[:,None] + lags)/STEP - .5).astype(int)
    indices = np.clip(indices, 0, len(frames)-1)
    local = rise[:,indices]
    average = np.mean(local, axis=0)
    baselines = np.median(average, axis=1)
    mad = np.median(abs(average - baselines[:,None]), axis=1)
    normalized = (average - baselines[:,None]) / (.13 + mad[:,None])
    # Pool the surrounding ~20-25 seconds within each articulation family.
    # It constrains the search in the loud final tutti, where pitched attacks
    # sometimes produce stronger spectral novelty than the drum does.
    prior = np.empty(len(ticks))
    for family in (ticks % 3 == 0, ticks % 3 != 0):
        profile = median_filter(np.clip(normalized[family], -3, 8), size=(49,1), mode="reflect")
        pool = (lags >= -.030) & (lags <= .066)
        prior[family] = lags[pool][np.argmax(profile[:,pool], axis=1)]
    events, strengths = [], []
    for i, tick in enumerate(ticks):
        # Prefer a distinct multiband rise near the local instrumental phase.
        # In its absence keep the phase estimate and expose that uncertainty.
        weights = np.exp(-.5*((lags - prior[i]) / .018)**2)
        available = abs(lags-prior[i]) <= .026
        if i == 0:
            available &= lags >= .010
        peaks = (average[i] >= np.roll(average[i],1)) & (average[i] >= np.roll(average[i],-1))
        candidates = np.flatnonzero(available & peaks)
        if len(candidates):
            idx = candidates[np.argmax(weights[candidates] * np.maximum(normalized[i,candidates],0))]
            bands_heard = int(np.count_nonzero(local[:,i,idx] >= .45))
            reliable = (normalized[i,idx] >= 1.8 and bands_heard >= 3 and
                        average[i,idx] >= .55)
        else:
            idx, reliable = int(np.argmin(abs(lags-prior[i]))), False
        at = frames[indices[i,idx]] if reliable else nominal[i]+prior[i]
        events.append(dict(tick=int(tick), at=round(float(at),3),
                           confidence="measured" if reliable else "estimated"))
        strengths.append(average[i,idx])

    # Accent is relative to the local two-bar cell, so the opening remains
    # rhythmically legible despite a dynamic range of over 30 dB.
    strengths = np.asarray(strengths)
    for cell in np.unique(ticks//36):
        members = np.flatnonzero(ticks//36 == cell)
        ranks = np.argsort(np.argsort(strengths[members], kind="stable"), kind="stable")
        for i, rank in zip(members, ranks):
            events[i]["accent"] = round(float(rank)/max(1,len(members)-1),2)
    if not all(a["at"] < b["at"] for a,b in zip(events,events[1:])):
        raise ValueError("Measured attacks are out of order.")
    return events


def add_closing_pulse(snare):
    """Continue the visual eighth-note pulse across the held orchestral chord."""
    strokes = {event["tick"]: event for event in snare}
    left, right = 6087, 6097
    span = right - left
    left_ms = round(strokes[left]["at"] * 1000)
    duration_ms = round(strokes[right]["at"] * 1000) - left_ms
    markers = []
    for tick in METRICAL_TICKS:
        offset_ms = (duration_ms * (tick-left) + span//2) // span
        markers.append(dict(tick=tick, at=(left_ms + offset_ms)/1000,
                            source="metrical", confidence="interpolated", accent=0.0))
    return sorted([*snare, *markers], key=lambda event: event["tick"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--site", type=Path, default=SITE)
    args = parser.parse_args()
    cues = json.loads((args.site/"cues.json").read_text(encoding="utf-8"))
    source = args.site/cues["audio"]
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest != RELEASE_SHA256:
        parser.error("The score and AAC fingerprint belong to the shipped Omega13a recording.")
    with tempfile.TemporaryDirectory() as folder:
        pcm = Path(folder)/"analysis.f32"
        subprocess.run([args.ffmpeg,"-hide_banner","-loglevel","error","-i",str(source),
                        "-t",str(cues["end"]),"-ar",str(RATE),"-ac","2","-f","f32le",str(pcm)],check=True)
        samples = np.memmap(pcm, dtype="<f4", mode="r").reshape(-1,2)
        snare = locate(samples)
        del samples
    events = add_closing_pulse(snare)
    # One event per line keeps a specific hit easy to inspect in Git.
    header = dict(audio=cues["audio"], sha256=digest, ticks_per_beat=6, beats_per_bar=3,
                  bpm=72, cell_ticks=CELL, cell_repeats=169, closing_ticks=ENDING,
                  metrical_ticks=METRICAL_TICKS)
    fields = json.dumps(header, separators=(",",":"))[:-1]
    rows = ",\n".join("    "+json.dumps(e,separators=(",",":")) for e in events)
    (args.site/"rhythm.json").write_text(fields+',\n  "events":[\n'+rows+'\n  ]\n}\n',encoding="utf-8")
    count = sum(e["confidence"]=="measured" for e in snare)
    print(f"{len(snare)} snare attacks: {count} measured, {len(snare)-count} locally estimated; "
          f"{len(METRICAL_TICKS)} interpolated metrical markers")


if __name__ == "__main__":
    main()

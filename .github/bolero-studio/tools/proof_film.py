"""Render the browser's score offline with the release WebPs and soundtrack."""

import argparse
import functools
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image


SITE = Path(__file__).resolve().parents[3] / "bolero"
NODE_SCORE = """
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import path from 'node:path';
const [site, still, start, stop, fps] = process.argv.slice(1);
const {buildScore, stateAt} = await import(pathToFileURL(path.resolve(site, 'score.js')));
const read = filename => JSON.parse(fs.readFileSync(path.join(site,filename), 'utf8'));
const cues = read('cues.json'), subjects = read('subjects.json');
const score = buildScore(cues, subjects, still === 'true', read('rhythm.json'), read('cut-ticks.json'));
for (const event of score.events) {
    const atHit = stateAt(score, event.hit);
    const expected = event.fade ? 0.5 : 1;
    if (atHit.key !== event.key || Math.abs(atHit.mix - expected) > 1e-8) {
        throw Error('The projected frame misses attack tick ' + event.tick);
    }
}
const samples = [];
for(let i=0; i<Math.ceil((Number(stop) - Number(start)) * Number(fps)); i++){
    const time = Number(start) + i / Number(fps);
    const s = stateAt(score, time);
    samples.push([s.previous, s.key, s.mix, s.opacity]);
}
console.log(JSON.stringify({events:score.events, samples}));
"""


def score(site, still=False, start=0, stop=0, fps=24):
    invocation = ["node", "--input-type=module", "-e", NODE_SCORE, str(site),
                  str(still).lower(), str(start), str(stop), str(fps)]
    return json.loads(subprocess.check_output(invocation))


def frame_paths(site, height):
    # The manifest may still be assembling when proofing selected subjects.
    manifest_file = site / "manifest.json"
    if manifest_file.is_file():
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        paths = {f"{i}/{j}": site / frame[str(height)]["path"]
                 for i, subject in enumerate(manifest["subjects"])
                 for j, frame in enumerate(subject["frames"])}
        for i, subject in enumerate(manifest["subjects"]):
            for style, variants in subject.get("variants", {}).items():
                for number, frame in enumerate(variants, 1):
                    paths[f"{i}/{style}/{number}"] = site / frame[str(height)]["path"]
        paths["final"] = site / manifest["final"][str(height)]["path"]
        return paths
    directory = site / "frames" / str(height)
    paths = {"final": directory / "final-noise.webp"}
    for image in directory.glob("[0-9][0-9]-*/[0-9][0-9]-*.webp"):
        key = f"{int(image.parent.name[:2]) - 1}/{int(image.name[:2]) - 1}"
        variant = re.search(r"-v(\d+)$", image.stem)
        if variant:
            key += "/" + variant.group(1)
        paths[key] = image
    return paths


def source_loader(paths):
    @functools.lru_cache(maxsize=4)
    def load(key):
        with Image.open(paths[key]) as source:
            return source.convert("RGB")
    return load


def compose(load, state):
    previous, current, mix, opacity = state
    result = load(current)
    if mix < 1:
        result = Image.blend(load(previous), result, mix)
    if opacity < 1:
        result = result.point([round(i * opacity) for i in range(256)] * 3)
    return result


def verify_encoded_hits(ffmpeg, movie, events, start, stop, fps):
    """Find the first decoded picture with at least half the arriving plate."""
    import numpy as np
    intervals = []
    for event in events[1:]:
        first = math.floor((event["at"] - .05 - start)*fps)
        last = math.ceil((event["at"] + event["fade"] + .05 - start)*fps)
        if intervals:
            first = max(first, intervals[-1][1] + 1)
        if 0 <= first < last < math.floor((stop-start)*fps) and start + first/fps <= event["at"]:
            intervals.append((first,last,event["hit"]))
    if not intervals:
        raise ValueError("The excerpt needs a complete transition to check.")
    command = [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(movie),
               "-an", "-vf", "scale=96:54:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    frame_length = 96*54*3
    pointer, offsets, samples = 0, [], []
    with subprocess.Popen(command, stdout=subprocess.PIPE) as reader:
        for index in range(math.ceil((stop-start)*fps)):
            frame = reader.stdout.read(frame_length)
            if len(frame) != frame_length:
                raise ValueError("Incomplete decoded film frame.")
            if pointer == len(intervals):
                continue
            first,last,target = intervals[pointer]
            if first <= index <= last:
                samples.append(np.frombuffer(frame,dtype=np.uint8).astype(np.float32))
            if index == last:
                # Measure against the encoded stable pictures on both sides.
                # Reject nearly indistinguishable plate pairs at this proof size.
                difference = samples[-1] - samples[0]
                power = np.dot(difference,difference)
                if power >= 4*frame_length:
                    for offset, sample in enumerate(samples):
                        mix = np.dot(sample-samples[0],difference)/power
                        if mix >= .5:
                            offsets.append(1000*(start + (first+offset)/fps - target))
                            break
                samples.clear()
                pointer += 1
        reader.stdout.close()
        if reader.wait():
            raise RuntimeError("Could not decode the completed film.")
    if not offsets:
        raise ValueError("The excerpt has no distinguishable encoded transition.")
    print(f"Decoded fade/cut midpoint: {len(offsets)}/{len(intervals)} distinct, "
          f"median {np.median(offsets):+.1f} ms, range {min(offsets):+.1f} to {max(offsets):+.1f} ms "
          f"from audio attack at {fps} fps.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--site", type=Path, default=SITE)
    parser.add_argument("--height", type=int, choices=[720, 1080], default=1080)
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--stop", type=float, help="Absolute recording time in seconds")
    parser.add_argument("--fps", type=int, choices=[24, 30, 60], default=24)
    parser.add_argument("--still", action="store_true")
    parser.add_argument("--video-kbps", type=int, help="Average and peak video bitrate for a capped proof")
    parser.add_argument("--verify-hits", action="store_true", help="Measure the cut midpoint in the encoded pictures (NumPy)")
    args = parser.parse_args()
    cues = json.loads((args.site / "cues.json").read_text(encoding="utf-8"))
    stop = args.stop if args.stop is not None else cues["end"] + 9
    if not (0 <= args.start < stop <= cues["end"] + 9.01):
        parser.error("Use a nonempty interval within the recording and its nine-second tail.")
    if args.video_kbps is not None and args.video_kbps <= 0:
        parser.error("A video bitrate must be positive.")
    projection = score(args.site, args.still, args.start, stop, args.fps)
    states = projection["samples"]
    load = source_loader(frame_paths(args.site, args.height))
    width = args.height * 16 // 9
    encoding = ["-crf", "20"]
    if args.video_kbps:
        kbps = args.video_kbps
        encoding = ["-b:v", f"{kbps}k", "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as staging:
        movie = Path(staging) / "proof.mp4"
        command = [
            args.ffmpeg, "-hide_banner", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{args.height}",
            "-r", str(args.fps), "-i", "pipe:0", "-ss", str(args.start),
            "-i", str(args.site / cues["audio"]), "-t", str(stop - args.start),
            "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "160k",
            "-c:v", "libx264", "-threads", "3", "-preset", "veryfast", *encoding,
            "-vf", "scale=out_color_matrix=bt709", "-pix_fmt", "yuv420p", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "iec61966-2-1", "-movflags", "+faststart",
            "-metadata", "title=Boléro", "-metadata", "artist=Omega13a (digital orchestration)",
            "-metadata", "comment=Soundtrack: https://commons.wikimedia.org/wiki/File:Bol%C3%A9ro_%E2%80%93_Maurice_Ravel.ogg | CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ | Transcoded, tail faded and padded, synchronized with artwork.",
            str(movie),
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            last, pixels = None, None
            for state in states:
                if state != last:
                    pixels = compose(load, state).tobytes()
                    last = state
                encoder.stdin.write(pixels)
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("FFmpeg could not finish the proof.")
        movie.replace(args.output)
    size = args.output.stat().st_size
    print(f"{args.output}: {len(states)} frames, {size:,} bytes, {8 * size / (stop - args.start) / 1000:.0f} kbps")
    if args.verify_hits:
        verify_encoded_hits(args.ffmpeg,args.output,projection["events"],args.start,stop,args.fps)


if __name__ == "__main__":
    main()

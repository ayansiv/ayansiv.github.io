"""Rebuild the release soundtrack from Omega13a's published source recording."""

import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen


REPO = Path(__file__).resolve().parents[3]
SOURCE = "https://upload.wikimedia.org/wikipedia/commons/0/0c/Bol%C3%A9ro_%E2%80%93_Maurice_Ravel.ogg"
SHA256 = "f17865cfa7a0a6a6017289a628d72e79ee3982c248c60d64169d494acdd4aac7"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
SOURCE_PAGE = "https://commons.wikimedia.org/wiki/File:Bol%C3%A9ro_%E2%80%93_Maurice_Ravel.ogg"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Previously downloaded original Ogg Opus")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable")
    parser.add_argument("--output", type=Path, default=REPO / "bolero/audio/bolero.m4a")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        source = args.source
        if source is None:
            source = Path(temp) / "original.ogg"
            request = Request(SOURCE, headers={"User-Agent": "BoleroArtProject/1.0 (ayansiv.github.io/bolero/)"})
            with urlopen(request, timeout=120) as response, source.open("wb") as output:
                shutil.copyfileobj(response, output)
        if hashlib.sha256(source.read_bytes()).hexdigest() != SHA256:
            raise SystemExit("The recording differs from the source used to author cues.json.")

        # MuseScore's file ends while a little room tone is still decaying.
        # Smooth the last quarter-second and keep the media clock running through the replay cue.
        with tempfile.TemporaryDirectory(dir=args.output.parent) as stage:
            encoded = Path(stage) / "audio.m4a"
            command = [
                args.ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(source),
                "-map", "0:a:0", "-map_metadata", "-1", "-vn",
                "-af", "afade=t=out:st=851.74:d=0.25,apad=pad_dur=9",
                "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                "-metadata", "title=Boléro", "-metadata", "composer=Maurice Ravel",
                "-metadata", "artist=Omega13a", "-metadata", "date=2025",
                "-metadata", f"copyright=Recording by Omega13a, CC BY 4.0 {LICENSE}",
                "-metadata", f"comment=Source: {SOURCE_PAGE} | Transcoded to AAC, tail faded and padded for the visual ending.",
                str(encoded),
            ]
            subprocess.run(command, check=True)
            encoded.replace(args.output)
    print(f"{args.output} ({args.output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

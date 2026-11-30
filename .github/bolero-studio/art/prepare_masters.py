"""Expand the original square art into deterministic 16:9 projection masters."""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image


ART = Path(__file__).resolve().parent
MASTERS = ART.parent / "masters"
WIDTH, HEIGHT = 3840, 2160


def prepare(source):
    with Image.open(source) as original:
        image = original.convert("RGB")
    side = min(image.size)
    left = (image.width - side) // 2
    top = (image.height - side) // 2
    image = image.crop((left, top, left + side, top + side))

    # Feather only the far margins of the photographed ground. The whole
    # central composition survives a square projection on portrait screens.
    pixels = np.asarray(image, dtype=np.float32)
    coordinates = np.linspace(-1, 1, side, dtype=np.float32)
    distance = np.maximum(abs(coordinates[:, None]), abs(coordinates[None, :]))
    edge = np.clip((1 - distance) / 0.13, 0, 1)
    edge = edge * edge * (3 - 2 * edge)
    pixels *= edge[:, :, None]
    square = Image.fromarray(np.rint(pixels).astype(np.uint8))
    canvas = Image.new("RGB", (WIDTH, HEIGHT))
    canvas.paste(square.resize((HEIGHT, HEIGHT), Image.Resampling.LANCZOS),
                 ((WIDTH - HEIGHT) // 2, 0))
    MASTERS.mkdir(exist_ok=True)
    destination = MASTERS / (source.stem + ".png")
    # A watcher can begin rendering a master as soon as it appears.
    staging = destination.with_suffix(".part")
    canvas.save(staging, format="PNG", compress_level=3)
    staging.replace(destination)
    print(destination.name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="*", type=Path)
    args = parser.parse_args()
    for path in args.sources or sorted((ART / "sources").glob("*.jpg")):
        prepare(path)

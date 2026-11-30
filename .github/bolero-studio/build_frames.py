"""Build the two static Boléro frame editions and their delivery manifest."""

import argparse
from functools import partial
import io
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import cv2
import numpy as np
from PIL import Image

from treatments import LANCZOS, Plate, STYLES, frozen_noise, render

STUDIO = Path(__file__).resolve().parent
SITE = STUDIO.parents[1] / "bolero"
SIZES = {1080: (1920, 1080), 720: (1280, 720)}
CAP = {1080: 188_000, 720: 115_000}
WEIGHTS = np.array([.2126, .7152, .0722])
SRGB = np.arange(256) / 255
LINEAR = np.where(SRGB <= .04045, SRGB / 12.92, ((SRGB + .055) / 1.055) ** 2.4)
PRINTS = {"woodcut", "engraving", "chrome", "dream"}
SIGNALS = {"glitch", "noise"}


def luminance_histogram(image):
    counts = np.asarray(image.histogram(), dtype=float).reshape(3, 256)
    return WEIGHTS @ counts / (image.width * image.height)


def luminance(image):
    return float(luminance_histogram(image) @ LINEAR)


def expose(image, target):
    histogram = luminance_histogram(image)
    current = histogram @ LINEAR
    if abs(current - target) <= .008 * target:
        return image

    # Solve in linear light. Accounting for clipped highlights makes bright
    # dither dots and low-density plotter strokes land on the same mean.
    lo, hi = 0., 1.
    while histogram @ np.minimum(1, LINEAR * hi) < target and hi < 128:
        hi *= 2
    for _ in range(15):
        scale = (lo + hi) / 2
        if histogram @ np.minimum(1, LINEAR * scale) < target:
            lo = scale
        else:
            hi = scale
    linear = np.minimum(1, LINEAR * hi)
    corrected = np.where(linear <= .0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - .055)
    table = np.rint(255 * corrected).astype(int).tolist()
    return image.point(table * 3)


def guide(image):
    small = np.asarray(image.convert("L").resize((768, 432), LANCZOS))
    smooth = cv2.GaussianBlur(small, (5, 5), 0)
    dx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0)
    dy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1)
    magnitude = cv2.magnitude(dx, dy)
    return cv2.GaussianBlur(np.minimum(1, magnitude / max(16, np.percentile(magnitude, 97))), (5, 5), 0)


def register(override, master, name):
    if override.size != (3840, 2160):
        raise ValueError(f"{name}: supplied print must share the 3840 × 2160 master canvas")
    ref = guide(master)
    moving = guide(override)
    affine = np.eye(2, 3, dtype=np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 180, 1e-6)
    try:
        correlation, affine = cv2.findTransformECC(ref, moving, affine, cv2.MOTION_AFFINE, criteria)
    except cv2.error as error:
        raise ValueError(f"{name}: alignment failed; check the silhouette and anchor details") from error
    aligned = cv2.warpAffine(moving, affine, (768, 432), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    edges = (aligned > .25).astype(np.uint8)
    distances = cv2.distanceTransform(1 - edges, cv2.DIST_L2, 5)
    features = ref > .32
    # At least four fifths of the master's strong marks must land within 3 px
    # of a mark on the supplied proof in our 768-pixel-wide registration guide.
    if (not np.any(features) or correlation < .35 or
            np.quantile(distances[features], .8) > 3 or
            np.max(np.abs(affine[:, :2] - np.eye(2))) > .14 or
            np.max(np.abs(affine[:, 2])) > 36):
        raise ValueError(f"{name}: print exceeds registration tolerance (correlation {correlation:.3f})")
    affine[:, 2] *= override.width / 768
    aligned = cv2.warpAffine(np.asarray(override), affine, override.size,
                             flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                             borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(aligned).resize(SIZES[1080], LANCZOS)


def encode(image, quality, budget):
    for q in range(quality, 11, -5):
        buff = io.BytesIO()
        image.save(buff, "WEBP", quality=q, method=4)
        data = buff.getvalue()
        if len(data) <= budget:
            return data
    # Exceptionally intricate plates may need smaller detail to stay printable.
    # Keep the delivery dimensions fixed, and downsample only as much as needed.
    smaller = image.resize((image.width * 3 // 4, image.height * 3 // 4), LANCZOS)
    softened = smaller.resize(image.size, LANCZOS)
    if softened.tobytes() == image.tobytes():
        raise ValueError("Unable to meet WebP frame budget")
    return encode(softened, 42, budget)


def write_edition(image, path, height, target, quality, budget=None):
    if image.size != SIZES[height]:
        image = image.resize(SIZES[height], LANCZOS)
    base = image
    adjustment = target
    for _ in range(4):
        image = expose(base, adjustment)
        data = encode(image, quality, budget or CAP[height])
        with Image.open(io.BytesIO(data)) as delivered:
            measured = luminance(delivered.convert("RGB"))
        if target * .955 <= measured <= target * 1.045:
            break
        adjustment *= target / max(measured, 1e-8)
    if abs(measured - target) > .09 * target:
        raise ValueError(f"{path}: WebP luminance {measured:.5f} is outside target {target:.5f}")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def plate_path(output, height, slug, index, style, variant):
    suffix = f"-v{variant}" if variant else ""
    return output / "frames" / str(height) / slug / f"{index:02}-{style}{suffix}.webp"


def subject(source, output, overrides):
    cv2.setNumThreads(1)
    with Image.open(source) as master:
        if master.size != (3840, 2160):
            raise ValueError(f"{source}: expected 3840 × 2160 master")
        image = master.convert("RGB").resize(SIZES[1080], LANCZOS)
    plate = Plate(image)
    number = int(source.name[:2])
    # The photographic exposure stays the anchor of each individual subject.
    # This also keeps the low-energy dust mote dark next to a sheet of cream card.
    target = luminance(image)
    for i, style in enumerate(STYLES, start=1):
        replacement = overrides / source.stem / (style + ".png")
        for variant in range(3 if style in SIGNALS else 1):
            if style in PRINTS and replacement.is_file():
                with Image.open(replacement) as print_image:
                    art = register(print_image.convert("RGB"), image, str(replacement))
            else:
                seed = [1928, number, i] + ([variant] if variant else [])
                art = render(plate, style, np.random.default_rng(seed), subject=number, variant=variant)
            for height in SIZES:
                path = plate_path(output, height, source.stem, i, style, variant)
                quality = 75 if height == 1080 else 70
                # Give tightly spaced type and fine interference lines room in
                # the encoder. The full edition still has a shared 60 MB limit.
                detailed = style == "ascii" or style in SIGNALS
                budget = int(CAP[height] * 1.6) if detailed else CAP[height]
                write_edition(art, path, height, target, quality + 8 * detailed, budget)
    print(f"Printed {source.stem}", flush=True)


def metadata(output, path):
    with Image.open(path) as frame:
        mean = luminance(frame.convert("RGB"))
    return {"path": path.relative_to(output).as_posix(), "bytes": path.stat().st_size,
            "luminance": round(mean, 7)}


def finish(sources, output):
    subjects, report = [], {style: {h: 0 for h in SIZES} for style in (*STYLES, "final")}
    for source in sources:
        frames, variants = [], {}
        for i, style in enumerate(STYLES, start=1):
            impressions = []
            for variant in range(3 if style in SIGNALS else 1):
                editions = {}
                for height in SIZES:
                    path = plate_path(output, height, source.stem, i, style, variant)
                    info = metadata(output, path)
                    editions[height] = info
                    report[style][height] += info["bytes"]
                impressions.append(editions)
            frames.append(impressions[0])
            if style in SIGNALS:
                variants[str(i - 1)] = impressions[1:]
        subjects.append({"slug": source.stem[3:], "frames": frames, "variants": variants})

    with Image.open(sources[-1]) as master:
        image = master.convert("RGB").resize(SIZES[1080], LANCZOS)
    rng = np.random.default_rng([1928, 0])
    art = frozen_noise(image.size, rng)
    final = {}
    for height in SIZES:
        path = output / "frames" / str(height) / "final-noise.webp"
        write_edition(art, path, height, luminance(image), 68)
        final[height] = metadata(output, path)
        report["final"][height] = final[height]["bytes"]

    print("Style           1080p MB     720p MB")
    for key, editions in report.items():
        print(f"{key:12}  {editions[1080] / 1e6:9.3f}  {editions[720] / 1e6:9.3f}")
    totals = {height: sum(edition[height] for edition in report.values()) for height in SIZES}
    print(f"{'total':12}  {totals[1080] / 1e6:9.3f}  {totals[720] / 1e6:9.3f}")
    if totals[1080] > 60_000_000:
        raise ValueError("1080p edition exceeds its 60 MB budget")

    poster_subject = next(s for s in subjects if s["slug"] == "llull-volvelle")
    poster_source = output / poster_subject["frames"][13][1080]["path"]
    with Image.open(poster_source) as hero:
        hero = hero.convert("RGB").resize((1200, 675), LANCZOS)
        hero.crop((0, 22, 1200, 652)).save(output / "poster.jpg", quality=88, optimize=True)
    manifest = {"version": 2, "styles": STYLES, "sizes": list(SIZES), "subjects": subjects, "final": final}
    temp = output / "manifest.tmp"
    temp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(output / "manifest.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--masters", type=Path, default=STUDIO / "masters")
    parser.add_argument("--overrides", type=Path, default=STUDIO / "prerendered")
    parser.add_argument("--output", type=Path, default=SITE)
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--only", type=int, nargs="+", help="Proof selected subjects without replacing the manifest")
    parser.add_argument("--finish-only", action="store_true", help="Assemble the manifest from existing printed plates")
    args = parser.parse_args()
    sources = sorted(args.masters.glob("[0-9][0-9]-*.png"))
    expected = set(args.only or range(1, 23))
    selected = [path for path in sources if int(path.name[:2]) in expected]
    if sorted(int(p.name[:2]) for p in selected) != sorted(expected):
        parser.error("Missing or duplicate masters in the selected subjects")
    if not args.finish_only:
        worker = partial(subject, output=args.output, overrides=args.overrides)
        if args.jobs == 1:
            for source in selected:
                worker(source)
        else:
            with ProcessPoolExecutor(max_workers=args.jobs) as pool:
                list(pool.map(worker, selected))
    if not args.only:
        finish(selected, args.output)


if __name__ == "__main__":
    main()

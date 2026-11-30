"""Raster failures and latent-image studies for the Boléro projection."""

import cv2
import numpy as np
from PIL import Image


# Additive primaries leave a cold black ground and turn pale at intersections.
MINT = np.array([.22, .97, .81], np.float32)
VIOLET = np.array([.59, .27, 1.0], np.float32)
GOLD = np.array([1.0, .74, .26], np.float32)
PETROL = np.array([.03, .43, .63], np.float32)


def compose(*layers):
    """Expose several monochrome separations through colored filters."""
    rgb = np.zeros((*layers[0][0].shape, 3), np.float32)
    for density, color in layers:
        rgb += density[:, :, None] * color
    return np.rint(255 * np.clip(rgb, 0, 1)).astype(np.uint8)


def coordinates(tone):
    height, width = tone.shape
    return np.meshgrid(np.arange(width, dtype=np.float32),
                       np.arange(height, dtype=np.float32))


def sample(tone, x, y):
    return cv2.remap(tone, x.astype(np.float32), y.astype(np.float32),
                     cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def block_field(rng, width, height, pitch_x, pitch_y):
    grid = rng.random(((height + pitch_y - 1) // pitch_y,
                       (width + pitch_x - 1) // pitch_x), dtype=np.float32)
    return np.repeat(np.repeat(grid, pitch_y, axis=0), pitch_x, axis=1)[:height, :width]


def line_tears(tone, rng):
    """Line sync slips, the signal drags horizontally, the color head arrives late."""
    h, w = tone.shape
    x, y = coordinates(tone)
    drift = np.zeros(h, np.float32)
    phase = rng.uniform(0, 2 * np.pi)
    for center in rng.integers(h // 12, h * 11 // 12, size=11):
        height = rng.integers(5, 32)
        distance = np.arange(min(height, h - center))
        attack = np.exp(-distance / (.45 * height))
        drift[center:center + len(distance)] += rng.uniform(-.15, .15) * w * attack
    drift += 4.5 * np.sin(phase + np.arange(h) / 29)
    main = sample(tone, x + drift[:, None], y)
    echo = sample(tone, x + 1.7 * drift[:, None] - w * .018, y - 3)
    after = sample(tone, x + .45 * drift[:, None] + w * .011, y + 1)
    # A few bright scan lines repeat the last good column across a short stretch.
    stretch = np.where((y.astype(int) % 14 < 2) & (abs(drift[:, None]) > 8),
                       np.floor(x / 34) * 34, x)
    hold = sample(main, stretch, y)
    carrier = .72 + .28 * np.cos(2 * np.pi * y / 4)
    return compose((.9 * main ** .83 * carrier, MINT),
                   (.76 * echo * (1.1 - .3 * carrier), VIOLET),
                   (.39 * after, GOLD), (.25 * hold, PETROL))


def macroblocks(tone, rng):
    """Independent tile clocks and an eight-level quantizer split the color planes."""
    h, w = tone.shape
    x, y = coordinates(tone)
    clock = block_field(rng, w, h, 44, 20)
    dx = np.select([clock < .24, clock < .48, clock > .82], [-69, 24, 78], default=0)
    dy = np.where(clock > .68, 14, 0)
    stepped = sample(tone, x + dx, y + dy)
    # Whole macroblocks carry their mean as an abrupt, flat register among fine detail.
    tiles = cv2.resize(tone, ((w + 17) // 18, (h + 11) // 12), interpolation=cv2.INTER_AREA)
    mosaic = cv2.resize(tiles, (w, h), interpolation=cv2.INTER_NEAREST)
    quartz = np.floor(np.minimum(.999, np.sqrt(stepped)) * 8) / 7
    gold = sample(mosaic, x - 48, y + 12)
    violet = sample(tone, x + 38, y - 16)
    return compose((.66 * quartz * np.where(clock > .51, .32, 1), MINT),
                   (.94 * violet ** .76 * np.where(clock < .51, .35, 1), VIOLET),
                   (.86 * gold ** .82 * np.where(clock < .35, 1, .19), GOLD),
                   (.47 * stepped + .2 * mosaic, PETROL))


def pixel_sort(tone, rng):
    """Sort successive vertical runs into hanging ruled curtains of light."""
    h, w = tone.shape
    # Each column represents a scanner head several pixels wide in the projection.
    small = cv2.resize(tone, (w // 3, h), interpolation=cv2.INTER_AREA)
    ordered = small.copy()
    direction = rng.choice([-1, 1])
    if direction < 0:
        small, ordered = small[::-1], ordered[::-1]
    for column in range(small.shape[1]):
        trace = small[:, column]
        lit = np.flatnonzero(trace > .075)
        if len(lit) < 3:
            continue
        start = max(0, int(lit[0] - rng.integers(0, 33)))
        end = min(h, int(lit[-1] + rng.integers(12, 99)))
        fall = np.sort(trace[start:end])[::-1]
        offset = min(end - start - 1, int(rng.integers(0, 36)))
        ordered[start:end, column] = np.roll(fall, offset)
    if direction < 0:
        ordered = ordered[::-1]
    silk = cv2.resize(ordered, (w, h), interpolation=cv2.INTER_NEAREST)
    spine = np.maximum(tone - .6 * silk, 0)
    _, y = coordinates(tone)
    band = .5 + .5 * np.sin(y / 50 + rng.uniform(0, 6.28))
    return compose((silk ** .72 * (.2 + .79 * band), GOLD),
                   (.98 * silk ** .72 * (1 - .65 * band), VIOLET),
                   (.93 * spine ** .82, MINT), (.35 * tone, PETROL))


def interference(tone, rng):
    """Contour-distance fringes continue outside the photographed solid."""
    h, w = tone.shape
    x, y = coordinates(tone)
    relief = cv2.GaussianBlur(tone, (0, 0), 3)
    ink = cv2.morphologyEx(np.uint8(relief > .095), cv2.MORPH_CLOSE,
                          np.ones((7, 7), np.uint8))
    distance = cv2.distanceTransform(1 - ink, cv2.DIST_L2, 5)
    phase = rng.uniform(0, 2 * np.pi)
    wave = (distance / 13 + 5.2 * relief + .63 * np.sin(y / 48 + phase)
            + .29 * np.sin(x / 51 + y / 31) + x / 130)
    envelope = np.exp(-distance / 29) * (.82 + .18 * np.cos(y / 40 + phase))
    inside = .55 + .45 * np.sqrt(tone)
    fringe = np.maximum(0, np.cos(2 * np.pi * wave)) ** 3 * envelope * inside
    paired = np.maximum(0, np.cos(2 * np.pi * wave + 2.7)) ** 6 * envelope
    chroma = .5 + .5 * np.sin(.023 * y - .016 * x + 3.2 * relief + phase)
    return compose((.89 * fringe * (.21 + .79 * chroma), MINT),
                   (.99 * fringe * (1 - .58 * chroma), VIOLET),
                   (.55 * paired * (.72 - .44 * chroma), GOLD),
                   (.33 * relief + .19 * envelope, PETROL))


def dot_currents(tone, rng):
    """Sample particles from the exposure, then advect them through a curved field."""
    h, w = tone.shape
    values = np.maximum(tone - .025, 0) ** 1.22
    probability = values.ravel().astype(np.float64)
    total = probability.sum()
    if total <= 0:
        return np.zeros((h, w, 3), np.uint8)
    count = int(np.clip(total * .75, 4400, 44000))
    indices = rng.choice(probability.size, size=count, p=probability / total)
    y, x = np.divmod(indices, w)
    phase = rng.uniform(0, 2 * np.pi)
    push = rng.random(count) ** 2.1 * (.24 + .76 * x / w) * w * .39
    direction = rng.choice([-1, 1])
    dx = direction * push * (.72 + .28 * np.cos(y / 65 + phase))
    dy = -push * (.15 + .52 * np.sin(x / 90 + y / 110 + phase))
    dust = []
    for k, color in enumerate((GOLD, MINT, VIOLET)):
        select = np.arange(k, count, 3)
        field = np.zeros_like(tone)
        # More exposed grains keep their short trails. A long integrated blur
        # would turn them into a uniform fog at phone resolution.
        for length, opacity in [(1, 1.0), (.98, .45), (.96, .19)]:
            px = np.rint(x[select] + length * dx[select]).astype(int)
            py = np.rint(y[select] + length * dy[select]).astype(int)
            keep = (px >= 0) & (px < w) & (py >= 0) & (py < h)
            np.add.at(field, (py[keep], px[keep]), opacity)
        field = cv2.GaussianBlur(field, (0, 0), .67) * 2.9
        dust.append((1 - np.exp(-field), color))
    return compose(*dust, (.18 * tone, PETROL))


def diffraction(tone, rng):
    """Iridescent granules and split diffraction orders through a tilted aperture."""
    h, w = tone.shape
    x, y = coordinates(tone)
    relief = cv2.GaussianBlur(tone, (0, 0), 3)
    facet = cv2.resize(rng.normal(0, 1, (h // 13 + 1, w // 13 + 1)).astype(np.float32),
                       (w, h), interpolation=cv2.INTER_CUBIC)
    grain = cv2.resize(rng.random((h // 3 + 1, w // 3 + 1), dtype=np.float32),
                       (w, h), interpolation=cv2.INTER_LINEAR)
    angle = rng.uniform(-1.2, 1.2)
    # The refractive surface follows the photograph; complementary ghosts split
    # at hard highlights, and a coarser angle-dependent grain survives downscaling.
    displacement = 6 + 31 * np.sqrt(relief) + 8 * facet
    dx, dy = displacement * np.cos(angle), displacement * np.sin(angle)
    left, right = sample(tone, x - dx, y - dy), sample(tone, x + dx, y + dy)
    surface = .62 * relief + .38 * tone
    hue = x / 42 + y / 61 + 8 * surface + 1.05 * facet + angle
    sparkle = .48 + 1.04 * grain ** 2
    return compose((left ** .82 * sparkle * (.72 + .35 * np.cos(hue)), VIOLET),
                   (right ** .80 * sparkle * (.72 + .35 * np.cos(hue + 2.1)), MINT),
                   (surface ** .79 * sparkle * (.48 + .46 * np.cos(hue + 4.2)), GOLD),
                   (.36 * np.maximum(left, right), PETROL))


FAMILIES = {"glitch": (line_tears, macroblocks, pixel_sort),
            "noise": (interference, dot_currents, diffraction)}


def signal_plate(p, name, rng, subject, variant):
    """Print one fixed signal exposure. Subject numbers are one-based."""
    number = int(str(subject).split("-", 1)[0])
    family = (number - 1 + (number // 5 if name == "noise" else 0) + int(variant)) % 3
    # Grain pitches are specified on this signal raster as on a real image tube.
    width = 960
    height = max(1, round(p.h * width / p.w))
    source = cv2.resize(p.tone, (width, height), interpolation=cv2.INTER_AREA)
    rgb = FAMILIES[name][family](source, rng)
    return Image.fromarray(rgb).resize((p.w, p.h), Image.Resampling.BICUBIC)

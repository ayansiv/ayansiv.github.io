"""The fourteen printing, display, and photographic processes used in Boléro.

Every renderer receives the same registered image. Coordinates are at delivery
resolution (1080 lines); the smaller edition is sampled from the finished plate.
"""

import io

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


STYLES = (
    "woodcut", "engraving", "woven", "typewriter", "ascii", "plotter", "phosphor",
    "dither", "pixel", "chrome", "glitch", "dream", "photoreal", "noise",
)
LANCZOS = Image.Resampling.LANCZOS
NEAREST = Image.Resampling.NEAREST


def clamp(x):
    return np.clip(x, 0, 1)


def byte(x):
    return np.uint8(np.clip(x + 0.5, 0, 255))


def wash(paper, ink, amount):
    amount = clamp(amount)
    channels = [byte(a + amount * (b - a)) for a, b in zip(paper, ink)]
    return Image.fromarray(np.stack(channels, axis=-1))


def blur(values, sigma):
    return cv2.GaussianBlur(values, (0, 0), sigma, borderType=cv2.BORDER_REPLICATE)


def smoothstep(lo, hi, value):
    t = clamp((value - lo) / (hi - lo))
    return t * t * (3 - 2 * t)


class Plate:
    def __init__(self, image):
        self.image = image
        self.rgb = np.asarray(image)
        gray = cv2.cvtColor(self.rgb, cv2.COLOR_RGB2GRAY)
        # Lift the shoulder of the tone curve in very dark macro photographs.
        black, white = np.percentile(gray, [8, 99.7])
        self.tone = clamp((gray.astype(np.float32) - min(black, 23)) /
                          max(74, white - min(black, 23)))
        self.h, self.w = gray.shape
        self.x = np.arange(self.w, dtype=np.float32)[None, :]
        self.y = np.arange(self.h, dtype=np.float32)[:, None]
        smooth = cv2.bilateralFilter(byte(255 * self.tone), 7, 36, 5)
        self.smooth = smooth.astype(np.float32) / 255
        self.edges = cv2.Canny(smooth, 28, 75, L2gradient=True)
        self.contours = []
        paths, _ = cv2.findContours(self.edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for path in paths:
            if cv2.arcLength(path, False) >= 9:
                self.contours.append(cv2.approxPolyDP(path, 0.85, False))

    def lines(self, thickness=1):
        linework = np.zeros((self.h, self.w), dtype=np.uint8)
        cv2.polylines(linework, self.contours, False, 255, thickness, cv2.LINE_AA)
        return linework.astype(np.float32) / 255


def woodcut(p, rng):
    # Curved lozenge cuts follow the volume of the underlying object. Cross-cuts
    # are sparse enough for the teeth of the gouge to survive a phone-sized view.
    relief = blur(p.smooth, 7)
    grain = cv2.resize(rng.normal(0, 1, (30, 120)).astype(np.float32),
                       (p.w, p.h), interpolation=cv2.INTER_CUBIC)
    phase = (p.y * .82 + p.x * .34) / 10 + 1.9 * relief + .18 * grain
    grooves = np.abs(((phase + .5) % 1) - .5)
    cut = smoothstep(.27 - .32 * relief, .34 - .32 * relief, grooves)
    cut *= smoothstep(.03, .30, relief)
    bevel = np.maximum(0, relief - blur(relief, 14))
    splinters = np.maximum(0, np.sin(p.x * .24 - p.y * .09 + grain))
    ink = .16 * p.tone + .78 * cut + .08 * splinters * relief + 1.4 * bevel
    ink += .30 * p.lines(2)
    return wash((9, 8, 9), (235, 213, 166), ink)


def engraving(p, rng):
    volume = blur(p.smooth, 8)
    grain = cv2.resize(rng.normal(0, .16, (35, 64)).astype(np.float32),
                       (p.w, p.h), interpolation=cv2.INTER_CUBIC)
    first = np.abs(np.sin((p.y * .76 + p.x * .39) * .47 + 6 * volume + grain))
    second = np.abs(np.sin((p.y * .24 - p.x * .66) * .47 + 5 * volume))
    hatch = smoothstep(.87 - .57 * volume, .98 - .57 * volume, first)
    cross = smoothstep(.95 - .32 * volume, .995 - .32 * volume, second)
    ink = (.16 + .55 * hatch + .30 * cross) * np.sqrt(volume)
    ink += .14 * p.lines() + .32 * np.maximum(0, p.tone - volume)
    return wash((9, 7, 8), (238, 184, 134), ink)


def woven(p, rng):
    # Two families of threads cross in an alternating over-under weave. Sample
    # at each crossing so a single bright cell reads as a stitch or a punched hole.
    pitch = 20
    sw, sh = (p.w + pitch - 1) // pitch, (p.h + pitch - 1) // pitch
    grid = cv2.resize(p.tone, (sw, sh), interpolation=cv2.INTER_AREA)
    value = np.repeat(np.repeat(grid, pitch, axis=0), pitch, axis=1)[:p.h, :p.w]
    dx = np.abs((p.x + .5) % pitch - pitch / 2) / (pitch / 2)
    dy = np.abs((p.y + .5) % pitch - pitch / 2) / (pitch / 2)
    over = ((p.x // pitch + p.y // pitch) % 2) == 0
    warp = np.where(over, dx, dy)
    weft = np.where(over, dy, dx)
    textile = .18 + .76 * np.exp(-4.4 * warp * warp) * (1 - .35 * weft)
    # Occasional pinholes are confined to the woven image.
    hole = (dx * dx + dy * dy < .10) & (value > .67)
    return wash((9, 9, 10), (218, 171, 105), value ** .75 * textile * (1 - .76 * hole))


def glyph_plate(p, rng, typing):
    # Pillow includes its default scalable font. Only punctuation and single
    # marks occur in the ramp, so neighboring characters cannot spell words.
    cell_w, cell_h = (20, 25) if typing else (15, 19)
    font = ImageFont.load_default(size=cell_h - 2)
    ramp = " .:~+*%=#@" if typing else " .,:;!+*%#@"
    cols = (p.w + cell_w - 1) // cell_w
    rows = (p.h + cell_h - 1) // cell_h
    samples = cv2.resize(p.tone, (cols, rows), interpolation=cv2.INTER_AREA)
    levels = np.minimum(len(ramp) - 1, (samples ** .79 * len(ramp)).astype(int))
    result = Image.new("L", (p.w, p.h))
    draw = ImageDraw.Draw(result)
    for row, col in zip(*np.nonzero(levels)):
        level = levels[row, col]
        dx, dy = rng.integers(-1, 2, size=2) if typing else (0, 0)
        x, y = int((col + .5) * cell_w + dx), int((row + .5) * cell_h + dy)
        color = int(128 + 127 * samples[row, col])
        glyph = ramp[level]
        if typing and level > 3:
            draw.text((x - 1, y + 1), glyph, font=font, fill=color // 2, anchor="mm")
            if level > 6:
                draw.text((x, y), "+", font=font, fill=color - 16, anchor="mm")
        draw.text((x, y), glyph, font=font, fill=color, anchor="mm")
    density = np.asarray(result).astype(np.float32) / 255
    density += (.105 if typing else .035) * p.smooth
    return wash((9, 8, 10), (227, 189, 157) if typing else (184, 224, 231), density)


def plotter(p, rng):
    # Curved, parallel passes act like a pen plotter tracing sampled scan lines.
    hatching = np.zeros((p.h, p.w), dtype=np.uint8)
    surface = blur(p.smooth, 5)
    xs = np.arange(0, p.w, 3)
    for y in range(7, p.h, 11):
        level = surface[y, xs]
        ys = y - 16 * level
        boundaries = np.flatnonzero(np.diff(np.r_[False, level > .055, False]))
        for start, stop in boundaries.reshape(-1, 2):
            if stop - start > 3:
                points = np.column_stack((xs[start:stop], ys[start:stop])).astype(np.int32)
                cv2.polylines(hatching, [points], False, 188, 1, cv2.LINE_AA)
    strokes = np.maximum(.76 * p.lines(2), hatching.astype(np.float32) / 255)
    return wash((8, 10, 13), (192, 200, 225), strokes + .18 * p.smooth)


def phosphor(p, rng):
    lines = p.lines(2)
    glow = .52 * blur(lines, 3) + 1.55 * blur(lines, 12)
    scan = .83 + .17 * np.cos(p.y * np.pi / 2)
    return wash((5, 10, 9), (117, 241, 173), (lines + glow + .19 * p.smooth) * scan)


def dither(p, rng):
    source = cv2.resize(np.sqrt(p.tone), (512, 288), interpolation=cv2.INTER_AREA)
    h, w = source.shape
    # Atkinson intentionally diffuses six eighths, leaving solid shadow areas.
    values = np.pad(source, ((0, 2), (1, 2))).tolist()
    dots = np.zeros((h, w), dtype=np.uint8)
    for y in range(h):
        curr, following, last = values[y:y + 3]
        for x in range(1, w + 1):
            val = curr[x]
            bit = int(val >= .5)
            dots[y, x - 1] = bit * 255
            error = (val - bit) / 8
            curr[x + 1] += error
            curr[x + 2] += error
            following[x - 1] += error
            following[x] += error
            following[x + 1] += error
            last[x] += error
    return wash((11, 11, 14), (219, 218, 202), dots / 255).resize((p.w, p.h), NEAREST)


PIXELS = (
    (9, 10, 16), (22, 24, 37), (37, 35, 49), (51, 48, 64),
    (58, 73, 77), (73, 55, 56), (94, 76, 73), (99, 91, 113),
    (98, 133, 134), (132, 103, 83), (148, 128, 126), (145, 155, 155),
    (182, 150, 111), (190, 174, 153), (211, 201, 182), (232, 223, 195),
)


def pixel(p, rng):
    small = p.image.resize((160, 90), Image.Resampling.BOX)
    palette = Image.new("P", (1, 1))
    palette.putpalette([v for color in PIXELS for v in color] + list(PIXELS[0]) * 240)
    return small.quantize(palette=palette, dither=Image.Dither.NONE).convert("RGB").resize((p.w, p.h), NEAREST)


def chrome(p, rng):
    # A bas-relief normal map reflects an analytic horizon with two strip lights
    # and a checker floor. All reflectors belong to the same photographed solid.
    relief = blur(p.smooth, 12)
    dx = cv2.Sobel(relief, cv2.CV_32F, 1, 0, ksize=3) * 6.5
    dy = cv2.Sobel(relief, cv2.CV_32F, 0, 1, ksize=3) * 6.5
    nx = np.tanh(dx + .25 * (p.x - p.w / 2) / p.h)
    ny = np.tanh(dy + .65 * (p.y - p.h / 2) / p.h + .22 * np.sin(5 * relief))
    horizon = smoothstep(-.23, -.10, ny)
    strip = np.exp(-((ny - .12 + .04 * nx) / .09) ** 2)
    warm_strip = np.exp(-((ny + .38 - .10 * nx) / .055) ** 2)
    checks = (np.floor(6 * nx) + np.floor(6 * ny)) % 2
    silver = .12 + .16 * (1 - horizon) + .37 * strip + .25 * warm_strip + .11 * horizon * checks
    mask = smoothstep(.025, .22, relief)
    result = wash((8, 10, 13), (189, 207, 228), mask * silver + .15 * p.tone)
    rgb = np.asarray(result).astype(np.float32)
    rgb[:, :, 0] += 67 * warm_strip * mask
    rgb[:, :, 2] += 21 * strip * mask
    return Image.fromarray(byte(rgb))


def glitch(p, rng):
    layer = p.image.resize((896, 504), LANCZOS)
    for quality in [14, 8, 11]:
        buf = io.BytesIO()
        layer.save(buf, format="JPEG", quality=quality)
        buf.seek(0)
        layer = Image.open(buf).convert("RGB")
    damaged = np.array(layer)
    for _ in range(30):
        top = int(rng.integers(0, 62)) * 8
        height = int(rng.choice([2, 4, 8, 16]))
        row = damaged[top:top + height].copy()
        shift = int(rng.integers(-5, 6)) * 8
        if rng.random() < .38:
            row[:, :, 0] = np.roll(row[:, :, 0], shift + 7, axis=1)
            row[:, :, 2] = np.roll(row[:, :, 2], shift - 4, axis=1)
        damaged[top:top + height] = np.roll(row, shift, axis=1)
    return Image.fromarray(damaged).resize((p.w, p.h), NEAREST)


def dream(p, rng):
    # Grow recursive patterns inside existing gradients; preserve the silhouette
    # and dark stage. The local detail is reused at three displaced scales.
    relief = blur(p.smooth, 5)
    ethereal = np.zeros_like(relief)
    for pitch, strength in [(67, .50), (25, .31), (11, .19)]:
        dx = np.sin(p.y / pitch + relief * 8) * pitch * .17
        dy = np.cos(p.x / pitch - relief * 9) * pitch * .21
        warped = cv2.remap(p.smooth, p.x + dx, p.y + dy, cv2.INTER_LINEAR)
        phase = np.sin((p.x + dx) / pitch + 11 * warped) + np.cos((p.y + dy) / pitch - 8 * warped)
        ethereal += strength * np.exp(-3.2 * phase * phase)
    mask = smoothstep(.025, .35, relief)
    rgb = .48 * p.rgb.astype(np.float32)
    iridescence = 2.5 * ethereal + 2.4 * relief
    for channel, (shift, intensity) in enumerate([(2.0, 130), (3.4, 83), (.4, 142)]):
        rgb[:, :, channel] += mask * intensity * (.42 + .58 * ethereal) * (.50 + .50 * np.sin(iridescence + shift))
    return Image.fromarray(byte(rgb))


def diffusion(p, rng, pure=False):
    # Sample a single (frozen) Gaussian latent. Work at grain scale rather
    # than encoding two million independent pixels that collapse in WebP.
    latent = rng.normal(0, 1, (288, 512)).astype(np.float32)
    field = np.float32(26 + 15 * latent)
    grain = cv2.resize(field, (p.w, p.h), interpolation=cv2.INTER_LINEAR)
    if pure:
        return Image.fromarray(byte(np.repeat(grain[:, :, None], 3, axis=2)))
    residual = .224 * p.rgb.astype(np.float32)
    return Image.fromarray(byte(.975 * grain[:, :, None] + residual))


def render(p, name, rng):
    if name == "typewriter" or name == "ascii":
        return glyph_plate(p, rng, name == "typewriter")
    if name == "photoreal":
        return p.image
    if name == "noise":
        return diffusion(p, rng)
    renderers = {
        "woodcut": woodcut, "engraving": engraving, "woven": woven, "plotter": plotter,
        "phosphor": phosphor, "dither": dither, "pixel": pixel, "chrome": chrome,
        "glitch": glitch, "dream": dream,
    }
    return renderers[name](p, rng)

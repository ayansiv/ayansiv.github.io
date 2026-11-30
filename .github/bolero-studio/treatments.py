"""The fourteen printing, display, and photographic processes used in Boléro.

Every renderer receives the same registered image. Coordinates are at delivery
resolution (1080 lines); the smaller edition is sampled from the finished plate.
"""

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from glyphs import terminal_image
from signal_plates import signal_plate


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


def spectrum(value, colors):
    """Interpolate an ink or illumination strip in sRGB at 256 levels."""
    strip = np.asarray(colors, dtype=np.float32)
    samples = np.linspace(0, len(strip) - 1, 256)
    lut = np.column_stack([np.interp(samples, np.arange(len(strip)), inks)
                           for inks in strip.T]).astype(np.float32)
    return lut[byte(255 * clamp(value))]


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
    # A diamond twill with dyed warp and flax weft. The Jacquard lift changes
    # with the image, so the figure appears in the woven structure itself.
    pitch = 12
    sw, sh = (p.w + pitch - 1) // pitch, (p.h + pitch - 1) // pitch
    grid = cv2.resize(p.tone, (sw, sh), interpolation=cv2.INTER_AREA)
    value = np.repeat(np.repeat(grid, pitch, axis=0), pitch, axis=1)[:p.h, :p.w]
    dx = np.abs((p.x + .5) % pitch - pitch / 2) / (pitch / 2)
    dy = np.abs((p.y + .5) % pitch - pitch / 2) / (pitch / 2)
    column, row = p.x // pitch, p.y // pitch
    twill = np.abs((column + 4) % 8 - 4)
    lift = ((row + twill) % 4) < (.6 + 2.9 * value)
    warp = np.exp(-3.6 * dx ** 2) * (1 - .18 * dy)
    weft = np.exp(-3.1 * dy ** 2) * (1 - .18 * dx)
    # Fine raised fibres on the threads catch the key light.
    warp *= .85 + .15 * np.cos(2.8 * p.x + .5 * p.y)
    weft *= .85 + .15 * np.cos(2.8 * p.y - .4 * p.x)
    warp *= np.where(lift, 1, .32)
    weft *= np.where(lift, .28, 1)
    body = clamp(value ** .66 + .36 * np.maximum(0, p.tone - value))
    warp_ink = spectrum(value, ((28, 41, 49), (48, 101, 105), (104, 169, 152), (218, 226, 178)))
    weft_ink = spectrum(value, ((49, 33, 29), (150, 92, 54), (222, 172, 111), (243, 221, 165)))
    rgb = (warp_ink * warp[:, :, None] + weft_ink * weft[:, :, None]) * body[:, :, None]
    return Image.fromarray(byte(rgb + (3, 4, 6)))


def typewriter(p, rng):
    # Pillow includes its default scalable font. Only punctuation and single
    # marks occur in the ramp, so neighboring characters cannot spell words.
    cell_w, cell_h = 17, 22
    font = ImageFont.load_default(size=cell_h - 2)
    ramp = " .:~+*%=#@"
    cols = (p.w + cell_w - 1) // cell_w
    rows = (p.h + cell_h - 1) // cell_h
    samples = cv2.resize(p.tone, (cols, rows), interpolation=cv2.INTER_AREA)
    levels = np.minimum(len(ramp) - 1, (samples ** .79 * len(ramp)).astype(int))
    result = Image.new("L", (p.w, p.h))
    draw = ImageDraw.Draw(result)
    for row, col in zip(*np.nonzero(levels)):
        level = levels[row, col]
        dx, dy = rng.integers(-1, 2, size=2)
        x, y = int((col + .5) * cell_w + dx), int((row + .5) * cell_h + dy)
        color = int(128 + 127 * samples[row, col])
        glyph = ramp[level]
        if level > 3:
            draw.text((x - 1, y + 1), glyph, font=font, fill=color // 2, anchor="mm")
            if level > 6:
                draw.text((x, y), "+", font=font, fill=color - 16, anchor="mm")
        draw.text((x, y), glyph, font=font, fill=color, anchor="mm")
    density = np.asarray(result).astype(np.float32) / 255
    density += .17 * p.smooth
    return wash((5, 4, 6), (227, 189, 157), density)


def ascii_print(p, subject):
    ink, body, rim = terminal_image(p)
    # Amber cathode, blue-green halftones, and near-white counter edges. The
    # late palette travels from petrol into iris in the surrounding cell glow.
    later = min(1, (subject - 1) / 21)
    key = clamp(.76 * body + .34 * rim + .055 * np.sin(p.x / 83 - p.y / 64))
    shadow = (29 + 10 * later, 91 - 26 * later, 107 + 42 * later)
    middle = (69 + 26 * later, 194 - 23 * later, 180 + 23 * later)
    color = spectrum(key, (shadow, middle, (207, 228, 160), (255, 218, 159)))
    rgb = color * ink[:, :, None]
    return Image.fromarray(byte(rgb + (2, 5, 9)))


def plotter(p, rng):
    # Three technical pens share the bed. A blue path follows the outline,
    # lilac gives the displaced scan lines depth, and brass marks each crest.
    drawing = np.zeros((p.h, p.w, 3), dtype=np.uint8)
    surface = blur(p.smooth, 5)
    xs = np.arange(0, p.w, 3)
    pens = [(77, 171, 174), (146, 127, 193), (198, 166, 106)]
    for index, y in enumerate(range(6, p.h, 9)):
        level = surface[y, xs]
        ys = y - 27 * level
        boundaries = np.flatnonzero(np.diff(np.r_[False, level > .055, False]))
        for start, stop in boundaries.reshape(-1, 2):
            if stop - start > 3:
                points = np.column_stack((xs[start:stop], ys[start:stop])).astype(np.int32)
                cv2.polylines(drawing, [points], False, pens[index % 3], 2 if index % 3 == 0 else 1, cv2.LINE_AA)
    # Nested elevation contours cross the scan lines at their measured height.
    for rank, level in enumerate((.19, .32, .47, .65, .82)):
        paths, _ = cv2.findContours(byte(255 * (surface > level)), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        paths = [cv2.approxPolyDP(path, 1.4, True) for path in paths if cv2.arcLength(path, True) > 37]
        cv2.polylines(drawing, paths, True, (144, 133 + 13 * rank, 178 - 10 * rank), 1, cv2.LINE_AA)
    outline = p.lines(2)[:, :, None] * np.array([148, 210, 198], dtype=np.float32)
    underprint = p.smooth[:, :, None] * np.array([33, 27, 46], dtype=np.float32)
    return Image.fromarray(byte(np.maximum(outline, drawing) + underprint + (3, 5, 9)))


def phosphor(p, rng):
    lines = p.lines(2)
    glass = blur(lines, 15)
    persistent = cv2.warpAffine(blur(lines, 3), np.float32([[1, 0, 5], [0, 1, 2]]),
                                (p.w, p.h))
    scan = .85 + .15 * np.cos(p.y * np.pi / 2)
    upstroke = (.85 * lines + .70 * blur(lines, 2) + .22 * p.smooth) * scan
    rgb = upstroke[:, :, None] * np.array([115, 245, 184], dtype=np.float32)
    rgb += glass[:, :, None] * np.array([30, 169, 160], dtype=np.float32)
    rgb += persistent[:, :, None] * np.array([34, 26, 93], dtype=np.float32)
    return Image.fromarray(byte(rgb + (1, 5, 7)))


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
    return wash((7, 10, 17), (184, 212, 210), dots / 255).resize((p.w, p.h), NEAREST)


PIXELS = (
    (4, 7, 15), (21, 27, 52), (53, 41, 82), (36, 70, 94),
    (47, 103, 112), (112, 71, 108), (117, 98, 158), (78, 148, 150),
    (164, 108, 108), (116, 169, 160), (154, 141, 192), (191, 142, 115),
    (190, 178, 161), (219, 184, 123), (198, 220, 189), (240, 224, 177),
)


def pixel(p, rng):
    tone = cv2.resize(p.tone, (160, 90), interpolation=cv2.INTER_AREA)
    # A small 4×4 threshold texture breaks the flat ramps without softening
    # their rectangular pixels. The palette is the same across all objects.
    halftone = np.array([[0, 8, 2, 10], [12, 4, 14, 6],
                         [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16 - .5
    screen = np.tile(halftone, (23, 40))[:90]
    bank = np.floor(15 * tone ** .73 + .5 + .93 * screen).astype(int)
    rgb = np.array(PIXELS, dtype=np.uint8)[np.clip(bank, 0, 15)]
    return Image.fromarray(rgb).resize((p.w, p.h), NEAREST)


def chrome(p, rng):
    # Reconstruct a rounded relief from the silhouette, retaining details in
    # its local normal. The surface reflects a drawn sunset and a tiled ground.
    relief = blur(p.smooth, 10)
    mask = np.uint8(relief > .038)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE,
                            cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (29, 29)))
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    shape = blur(1 - np.exp(-distance / 86), 8)
    height = .68 * shape + .32 * relief
    dx = cv2.Sobel(height, cv2.CV_32F, 1, 0) * 18
    dy = cv2.Sobel(height, cv2.CV_32F, 0, 1) * 18
    nx = np.tanh(dx + .70 * (p.x - p.w * .5) / p.h)
    ny = np.tanh(dy + .9 * (p.y - p.h * .48) / p.h + .15 * np.sin(5 * relief))
    sky = spectrum(clamp(.47 + .85 * ny),
                   ((32, 26, 58), (137, 118, 162), (235, 207, 160),
                    (35, 64, 91), (77, 155, 166), (215, 232, 212)))
    checks = (np.floor(6 * nx) + np.floor(7 * ny)) % 2
    floor = smoothstep(.16, .44, ny)
    sky *= (1 - .49 * floor * checks)[:, :, None]
    rim = np.exp(-((ny + .20 + .12 * nx) / .059) ** 2)
    strength = smoothstep(.012, .19, relief) * (.50 + .34 * shape + .16 * p.tone)
    rgb = (sky + 110 * rim[:, :, None]) * strength[:, :, None]
    return Image.fromarray(byte(rgb + (2, 4, 8)))


def dream(p, rng):
    # Feature amplification recurs at three scales. A cellular field reads as
    # feathers, irises, or petals depending on the gradients in the master.
    relief = blur(p.smooth, 5)
    ethereal = np.zeros_like(relief)
    for pitch, strength in [(67, .50), (25, .31), (11, .19)]:
        dx = np.sin(p.y / pitch + relief * 8) * pitch * .17
        dy = np.cos(p.x / pitch - relief * 9) * pitch * .21
        warped = cv2.remap(p.smooth, p.x + dx, p.y + dy, cv2.INTER_LINEAR)
        phase = np.sin((p.x + dx) / pitch + 11 * warped) + np.cos((p.y + dy) / pitch - 8 * warped)
        ethereal += strength * np.exp(-3.2 * phase * phase)
    # Almond-shaped rosettes form within the image, with counter-rotating
    # rings and a tiny vitreous highlight at each center.
    u = p.x / 48 + 1.4 * relief + .34 * np.sin(p.y / 49)
    v = p.y / 32 + .8 * relief + .24 * np.cos(p.x / 55)
    row = np.floor(v)
    ox = ((u + .5 * (row % 2)) % 1 - .5) * 2
    oy = ((v % 1) - .5) * 2
    almond = np.sqrt(ox ** 2 + (1.95 * oy / (1 - .38 * abs(ox))) ** 2)
    rings = np.exp(-95 * (almond - .58) ** 2) + .64 * np.exp(-90 * (almond - .27) ** 2)
    rosette = rings * (.18 + .82 * ethereal)
    value = clamp(.70 * ethereal + .48 * relief + .28 * rosette)
    enamel = spectrum(value, ((23, 31, 58), (43, 120, 126), (96, 83, 153),
                              (153, 124, 189), (97, 201, 171), (237, 191, 125)))
    body = smoothstep(.022, .28, relief) * (.36 + .53 * relief + .41 * rosette)
    rgb = enamel * body[:, :, None] + .30 * p.rgb.astype(np.float32)
    glint = np.exp(-110 * ((ox + .09) ** 2 + (oy + .05) ** 2))
    rgb += (glint * body)[:, :, None] * np.array([128, 140, 100], dtype=np.float32)
    return Image.fromarray(byte(rgb))


def frozen_noise(size, rng):
    # Sample a single (frozen) Gaussian latent. Work at grain scale rather
    # than encoding two million independent pixels that collapse in WebP.
    latent = rng.normal(0, 1, (288, 512)).astype(np.float32)
    field = np.float32(26 + 15 * latent)
    grain = cv2.resize(field, size, interpolation=cv2.INTER_LINEAR)
    return Image.fromarray(byte(np.repeat(grain[:, :, None], 3, axis=2)))


def render(p, name, rng, subject=1, variant=0):
    if name in ("glitch", "noise"):
        return signal_plate(p, name, rng, subject, variant)
    if name == "ascii":
        number = int(subject.split("-", 1)[0]) if isinstance(subject, str) else subject
        return ascii_print(p, number)
    if name == "photoreal":
        return p.image
    renderers = {
        "woodcut": woodcut, "engraving": engraving, "woven": woven, "plotter": plotter,
        "typewriter": typewriter, "phosphor": phosphor, "dither": dither,
        "pixel": pixel, "chrome": chrome, "dream": dream,
    }
    return renderers[name](p, rng)

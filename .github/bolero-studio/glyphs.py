"""A tiny fixed-pitch terminal face drawn for Boléro.

The matrices are marks, never letters. Each cell has a visible counter or
aperture even at the heaviest weight, and its own one-pixel interletter space.
"""

from functools import lru_cache

import cv2
import numpy as np


# Seven five-bit scanlines per character, ordered from hairline to reverse ink.
ROWS = (
    (0, 0, 0, 0, 0, 0, 0),                      # space
    (0, 0, 0, 0, 0, 4, 4),                      # .
    (0, 4, 4, 0, 0, 4, 4),                      # :
    (0, 2, 2, 0, 0, 2, 4),                      # ;
    (0, 0, 0, 31, 0, 0, 0),                    # -
    (0, 0, 31, 0, 31, 0, 0),                   # =
    (0, 4, 4, 31, 4, 4, 0),                    # +
    (0, 17, 10, 4, 10, 17, 0),                 # ×
    (0, 21, 14, 31, 14, 21, 0),                # *
    (10, 10, 31, 10, 31, 10, 10),              # #
    (25, 26, 4, 4, 8, 11, 19),                 # %
    (14, 17, 23, 21, 23, 16, 15),              # @
    (14, 27, 27, 14, 27, 27, 14),              # 8
    (14, 31, 27, 31, 27, 31, 14),              # bold 8
    (31, 31, 27, 31, 27, 31, 31),              # reverse ink
    (1, 2, 2, 4, 8, 8, 16),                    # /
    (16, 8, 8, 4, 2, 2, 1),                    # backslash
    (4, 4, 4, 4, 4, 4, 4),                     # |
    (0, 0, 4, 14, 4, 0, 0),                    # diamond point
)


@lru_cache(maxsize=1)
def terminal_atlas():
    width, height = 8, 11
    glyphs = []
    for rows in ROWS:
        pixels = np.array([[(row >> shift) & 1 for shift in range(4, -1, -1)]
                           for row in rows], dtype=np.float32)
        face = cv2.resize(pixels, (width - 1, height - 2), interpolation=cv2.INTER_LINEAR)
        cell = np.zeros((height, width), dtype=np.float32)
        cell[1:-1, :width - 1] = face
        glyphs.append(cell)
    return np.stack(glyphs)


def expanded(grid, cell_w, cell_h, width, height):
    return grid.repeat(cell_h, axis=0).repeat(cell_w, axis=1)[:height, :width]


def terminal_image(plate):
    atlas = terminal_atlas()
    cell_h, cell_w = atlas.shape[1:]
    cols, rows = (plate.w + cell_w - 1) // cell_w, (plate.h + cell_h - 1) // cell_h
    # Pad before area sampling so the last partial row never shifts the grid.
    pad = ((0, rows * cell_h - plate.h), (0, cols * cell_w - plate.w))
    padded = np.pad(plate.tone, pad, mode="edge")
    tone = padded.reshape(rows, cell_h, cols, cell_w).mean(axis=(1, 3))
    local = cv2.GaussianBlur(tone, (0, 0), 2.3)
    dx = cv2.Sobel(local, cv2.CV_32F, 1, 0, ksize=3)
    dy = cv2.Sobel(local, cv2.CV_32F, 0, 1, ksize=3)
    ridge = np.clip(1.55 * cv2.magnitude(dx, dy), 0, 1)
    impression = np.clip(tone ** .66 + .65 * (tone - local) + .21 * ridge, 0, 1)
    levels = np.rint(impression * 14).astype(np.int32)
    # Tangential strokes describe the ridges with /, |, - and reverse slash.
    # Interleaving these with the tonal alphabet avoids outlining every cell.
    yy, xx = np.indices(tone.shape)
    accents = (ridge > .25) & ((xx + 2 * yy) % 3 == 0)
    orientation = np.where(abs(dx) > 2.5 * abs(dy), 17,
                           np.where(abs(dy) > 2.5 * abs(dx), 4,
                                    np.where(dx * dy > 0, 15, 16)))
    levels = np.where(accents, orientation, levels)
    marks = atlas[levels].transpose(0, 2, 1, 3).reshape(rows * cell_h, cols * cell_w)
    marks = marks[:plate.h, :plate.w]
    strength = expanded(impression, cell_w, cell_h, plate.w, plate.h)
    rim = expanded(ridge, cell_w, cell_h, plate.w, plate.h)
    # A low cell-phosphor pedestal carries mass between apertures; the grid
    # survives WebP and the silhouette remains legible after phone downsampling.
    emission = np.clip(.19 * strength + marks * (.36 + .56 * strength + .13 * rim), 0, 1)
    return emission, strength, rim

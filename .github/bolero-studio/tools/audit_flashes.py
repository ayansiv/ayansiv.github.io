"""Screen the authored sRGB transitions against WCAG 2.3.1 flash criteria.

Run with NumPy, Pillow, Numba and Node. See proofing.md for assumptions.
"""

import argparse
from collections import defaultdict, deque
from functools import lru_cache
import json
import math
from pathlib import Path

import numpy as np
from numba import get_num_threads, njit, prange, set_num_threads
from PIL import Image

from proof_film import SITE, frame_paths, score, source_loader


LOOKUP = np.arange(256, dtype=np.float64) / 255
LOOKUP = np.where(LOOKUP <= .04045, LOOKUP / 12.92, ((LOOKUP + .055) / 1.055) ** 2.4)
FOV = (341, 256)


@njit
def color(r, g, b, table):
    r, g, b = table[r], table[g], table[b]
    y = .2126729*r + .7151522*g + .072175*b
    x = .4124564*r + .3575761*g + .1804375*b
    z = .0193339*r + .119192*g + .9503041*b
    denominator = x + 15*y + 3*z
    # Black has no defined chromaticity. Counting the jump to/from (0,0)
    # overstates travel for flashes that fade all the way into black.
    if denominator == 0:
        return 0., 0., False
    return 4*x/denominator, 9*y/denominator, r >= 4*(g+b)


@njit(parallel=True)
def red_reach(begin, end, table):
    """Enclose every possible quantized RGB value in eight small color boxes."""
    rows, cols, _ = begin.shape
    result = np.zeros((rows, cols), dtype=np.bool_)
    for row in prange(rows):
        for col in range(cols):
            r, g, b = (np.int32(begin[row,col,0]), np.int32(begin[row,col,1]), np.int32(begin[row,col,2]))
            nr, ng, nb = (np.int32(end[row,col,0]), np.int32(end[row,col,1]), np.int32(end[row,col,2]))
            if (r <= g and nr <= ng) or (r <= b and nr <= nb):
                continue
            dr, dg, db = nr-r, ng-g, nb-b
            pr, pg, pb = r, g, b
            for k in range(1, 9):
                frac = k / 8.
                ar, ag, ab = round(r+frac*dr), round(g+frac*dg), round(b+frac*db)
                hi = table[max(pr,ar)]
                if hi > 0 and hi >= 4*(table[min(pg,ag)]+table[min(pb,ab)]):
                    result[row,col] = True
                    break
                pr, pg, pb = ar, ag, ab
    return result


@njit(parallel=True)
def transition(begin, end, samples, table, relevant):
    """Chromaticity travel and saturated-red membership over the actual tween."""
    rows, cols, _ = begin.shape
    distance = np.zeros((rows, cols), dtype=np.float32)
    red = np.zeros((rows, cols), dtype=np.bool_)
    for row in prange(rows):
        for col in range(cols):
            if not relevant[row,col]:
                continue
            r, g, b = (np.int32(begin[row,col,0]), np.int32(begin[row,col,1]), np.int32(begin[row,col,2]))
            dr = np.int32(end[row,col,0]) - r
            dg = np.int32(end[row,col,1]) - g
            db = np.int32(end[row,col,2]) - b
            u, v, touched = color(r, g, b, table)
            total = 0.
            if dr or dg or db:
                for k in range(1, samples + 1):
                    a = k / samples
                    nr, ng, nb = round(r+a*dr), round(g+a*dg), round(b+a*db)
                    u1, v1, isred = color(nr, ng, nb, table)
                    du, dv = u-u1, v-v1
                    total += math.sqrt(du*du + dv*dv)
                    touched |= isred
                    u,v = u1,v1
            distance[row,col] = total
            red[row,col] = touched
    return distance, red


@njit(parallel=True)
def count_traversals(begin, end, samples, relevant, table, first, boxes, touched, counts):
    """Greedy upper bound on disjoint red transitions with chroma chord > .2."""
    for i in prange(begin.shape[0]):
        for j in range(begin.shape[1]):
            if not relevant[i,j] or counts[i,j] >= 6:
                continue
            r,g,b = np.int32(begin[i,j,0]), np.int32(begin[i,j,1]), np.int32(begin[i,j,2])
            dr,dg,db = np.int32(end[i,j,0])-r, np.int32(end[i,j,1])-g, np.int32(end[i,j,2])-b
            ulo,uhi,vlo,vhi = boxes[i,j,0], boxes[i,j,1], boxes[i,j,2], boxes[i,j,3]
            hit, count = touched[i,j], counts[i,j]
            for k in range(samples + 1):
                a = k/samples
                u,v,red = color(round(r+a*dr),round(g+a*dg),round(b+a*db),table)
                if k == 0 and first:
                    ulo,uhi,vlo,vhi = u,u,v,v
                ulo,uhi,vlo,vhi = min(ulo,u),max(uhi,u),min(vlo,v),max(vhi,v)
                hit |= red
                if hit and (uhi-ulo)**2 + (vhi-vlo)**2 >= .2**2:
                    count += 1
                    ulo,uhi,vlo,vhi = u,u,v,v
                    hit = red
                    if count >= 6:
                        break
            boxes[i,j,0],boxes[i,j,1],boxes[i,j,2],boxes[i,j,3] = ulo,uhi,vlo,vhi
            touched[i,j],counts[i,j] = hit,count


def maximum_area(mask):
    if not mask.any():
        return 0.
    # The padded viewport in portrait is black. Windows may extend into it.
    width, height = FOV
    area = np.pad(mask, [(1,0),(1,0)]).astype(np.int32)
    np.cumsum(area, axis=0, dtype=np.int32, out=area)
    np.cumsum(area, axis=1, dtype=np.int32, out=area)
    w, h = min(width,mask.shape[1]), min(height,mask.shape[0])
    counts = area[h:,w:] - area[:-h,w:] - area[h:,:-w] + area[:-h,:-w]
    return float(counts.max())/(width*height)


@njit(parallel=True)
def general_bounds(begin, end, table):
    """Enclose each pixel's linear luminance over a complete sRGB tween."""
    rows, cols, _ = begin.shape
    lo = np.empty((rows, cols), dtype=np.float32)
    hi = np.empty((rows, cols), dtype=np.float32)
    for row in prange(rows):
        for col in range(cols):
            floor, ceiling = 0., 0.
            for channel, weight in enumerate((.2126,.7152,.0722)):
                first = begin[row,col,channel]
                last = end[row,col,channel]
                floor += weight * table[min(first,last)]
                ceiling += weight * table[max(first,last)]
            lo[row,col], hi[row,col] = floor, ceiling
    return lo, hi


def audit(site, height, view_width, view_height, still):
    cues = json.loads((site / "cues.json").read_text(encoding="utf-8"))
    events = score(site, still)["events"]
    load = source_loader(frame_paths(site, height))
    size = min(view_width, view_height)
    output_width = round(size * 16 / 9)
    # Trim where the canvas itself clips. Leave any external black bars implicit.
    left = max(0, (output_width - view_width)//2)
    right = min(output_width, left + view_width)
    extent = (size, right-left, 3)

    @lru_cache(maxsize=4)
    def image(key):
        if key == "black":
            return np.zeros(extent, dtype=np.uint8)
        plate = load(key).resize((output_width, size), Image.Resampling.LANCZOS)
        return np.asarray(plate.crop((left, 0, right, size)))

    intervals = [(e["at"], e["fade"], p["key"], e["key"])
                 for p, e in zip(events, events[1:])]
    intervals.extend([(0., 0., "black", events[0]["key"]),
                      (cues["end"] + 2, 2., events[-1]["key"], "black")])
    intervals.sort()
    # A pixel that cannot turn saturated red anywhere in the tested second
    # cannot contribute to its red flash area. Reuse packed bounds across
    # repeated cycles, then evaluate every sample only on the remaining pixels.
    neighbors = defaultdict(set)
    recent = deque()
    for start, fade, a, b in intervals:
        while recent and recent[0][0] < start - 1:
            recent.popleft()
        pair = (a,b)
        recent.append((start+fade, pair))
        for _, previous in recent:
            neighbors[pair].add(previous)
            neighbors[previous].add(pair)

    @lru_cache(maxsize=None)
    def packed_reach(pair):
        return np.packbits(red_reach(image(pair[0]), image(pair[1]), LOOKUP))

    @lru_cache(maxsize=17)
    def segment(a, b, samples):
        reach = np.bitwise_or.reduce([packed_reach(pair) for pair in neighbors[(a,b)]])
        relevant = np.unpackbits(reach, count=extent[0]*extent[1]).view(bool).reshape(extent[:2])
        return transition(image(a), image(b), samples, LOOKUP, relevant)

    @lru_cache(maxsize=8)
    def luma_bounds(a, b):
        return general_bounds(image(a), image(b), LOOKUP)

    active = deque()
    most_envelopes, max_area, max_area_at, reviews = 0, 0., 0., 0
    max_general_area, general_peak_at, general_reviews = 0., 0., 0
    for start, fade, a, b in intervals:
        # Test the one-second window ending when each new tween enters it.
        # The set of intersected full tweens can only shrink until the next one.
        while active and active[0][0] < start - 1:
            active.popleft()
        samples = max(1, math.ceil(fade * 60))
        travel, red = segment(a, b, samples)
        active.append((start + fade, travel, red, a, b, samples))
        most_envelopes = max(most_envelopes, len(active))
        if len(active) > 3:
            # No assumption about synchrony, direction, spatial overlap between
            # flashes, or transient luminance dips inside a crossfade. Include
            # every location that could change enough even once in this window.
            ranges = [luma_bounds(previous, current) for _,_,_,previous,current,_ in active]
            low = np.minimum.reduce([bounds[0] for bounds in ranges])
            high = np.maximum.reduce([bounds[1] for bounds in ranges])
            # Widen the bounds for the float32 storage of linear-light values.
            general = maximum_area((low < .800001) & (high-low >= .099999))
            general_reviews += 1
            if general > max_general_area:
                max_general_area, general_peak_at = general, start
        # Four completed flashes require six qualifying traversals AFTER the
        # first completion. Pool all chromaticity travel, including that first
        # flash, portions outside the second, and travel in unrelated directions.
        # These deliberate overcounts avoid classifying individual red pulses.
        summed = sum(entry[1] for entry in active)
        possible = (summed >= 6*.2) & np.logical_or.reduce([entry[2] for entry in active])
        fraction = maximum_area(possible)
        if fraction > .25:
            # Counting the length of every tiny jitter in a dark, slowly
            # changing color overstates the number of separate large changes.
            # Greedily end an interval as soon as its enclosing u′v′ box can
            # hold two samples .2 apart and some sample is red. Such a box
            # may finish early and never finishes later than a qualifying pair.
            boxes = np.zeros((*possible.shape,4), dtype=np.float64)
            touched = np.zeros_like(possible)
            counts = np.zeros(possible.shape, dtype=np.uint8)
            for i, (_, _, _, previous, current, steps) in enumerate(active):
                count_traversals(image(previous),image(current),steps,possible,LOOKUP,
                                 i == 0,boxes,touched,counts)
            fraction = maximum_area(counts >= 6)
            reviews += 1
        if fraction > max_area:
            max_area, max_area_at = fraction, start
    return dict(edition=height, viewport=[view_width,view_height], still=still,
                max_transition_envelopes=most_envelopes,
                general_area_windows=general_reviews,
                max_candidate_general_field_fraction=round(max_general_area,5),
                general_peak_at=round(general_peak_at,2),
                max_candidate_red_field_fraction=round(max_area,5), red_peak_at=round(max_area_at,2),
                refined_windows=reviews)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=SITE)
    parser.add_argument("--height", type=int, choices=[720,1080], default=1080)
    parser.add_argument("--width", type=int, default=1024)
    parser.add_argument("--screen-height", type=int, default=576)
    parser.add_argument("--still", action="store_true")
    args = parser.parse_args()
    set_num_threads(min(3,get_num_threads()))
    if args.width < 1 or args.screen_height < 1:
        parser.error("Viewport dimensions must be positive.")
    result = audit(args.site, args.height, args.width, args.screen_height, args.still)
    print(json.dumps(result), flush=True)
    if max(result["max_candidate_general_field_fraction"],result["max_candidate_red_field_fraction"]) > .25:
        raise SystemExit("Investigate this score/viewport combination.")


if __name__ == "__main__":
    main()

"""Seat the visual score on the audible strokes of this recording of Boléro."""

from bisect import bisect_left, bisect_right
import json
from pathlib import Path


SITE = Path(__file__).resolve().parents[3] / "bolero"
# Number of objects per melodic statement. The last A/B pair shares one
# continuous acceleration, followed by the modulation and the return to C.
GROUPS = [4, 3, 3, 3, 3, 4, 4, 4, 6, 6, 5, 6, 7, 6, 7, 7, 14, 1, 2]
E_MAJOR, RETURN_C, CRASH = 5868, 6012, 6102
# Repeated two-bar gestures, written in sixths of a quarter note. The extra
# attacks in a busier cell belong mainly to the snare fill in its second bar.
CELLS = {
    4: (0, 12, 18, 30),
    5: (0, 12, 18, 27, 33),
    6: (0, 6, 12, 18, 24, 30),
    7: (0, 6, 12, 18, 22, 27, 30),
    8: (0, 6, 9, 12, 18, 24, 30, 33),
    9: (0, 6, 9, 12, 18, 22, 27, 30, 33),
    10: (0, 3, 6, 12, 15, 18, 22, 27, 30, 33),
    11: (0, 3, 6, 9, 12, 15, 18, 21, 24, 30, 33),
    12: tuple(range(0, 36, 3)),
}


def phrase_targets(start, stop, count):
    if start == E_MAJOR:
        # The clear cone holds for one bar before the other objects reappear.
        return [start] + [start + 18 + i * (stop - start - 18) / (count - 1)
                          for i in range(count - 1)]
    targets = []
    for left in range(start, stop, 36):
        length = min(36, stop - left)
        total = round(count * (left + length - start) / (stop - start))
        seats = total - len(targets)
        if length == 36 and seats in CELLS:
            targets.extend(left + t for t in CELLS[seats])
        else:
            targets.extend(left + i * length / seats for i in range(seats))
    return targets


def seat_phrase(start, stop, count, strokes, ticks, history):
    targets = phrase_targets(start, stop, count) + [stop]
    fixed = {0: start, count: stop}
    # Give the solo entrances and the coda their actual recorded attacks.
    for landmark in [12, *(72 + i * 324 for i in range(18)), E_MAJOR + 18]:
        if start < landmark < stop:
            nearest = min(range(1, count), key=lambda i: abs(targets[i] - landmark))
            fixed[nearest] = landmark
    frontier = {tuple(history[-3:]): 0.0}
    trace = []
    for i, target in enumerate(targets):
        if i in fixed:
            candidates = [fixed[i]]
        else:
            candidates = ticks[bisect_left(ticks, max(start + 1, target - 10)):
                               bisect_right(ticks, min(stop - 1, target + 10))]
            if i % 14 == 0:
                candidates = [tick for tick in candidates if tick % 6 == 0]
        following, parents = {}, {}
        for tick in candidates:
            stroke = strokes[tick]
            cost = ((tick - target) / 3) ** 2 + .65 * (1 - stroke["accent"])
            cost += 0 if tick % 6 == 0 else .3
            if i % 14 == 0 and tick % 18:
                cost += 1.5
            for past, previous_cost in frontier.items():
                if past and tick - past[-1] < 2:
                    continue
                if len(past) == 3 and stroke["at"] - strokes[past[0]]["at"] <= 1.09:
                    continue
                rhythm_cost = 0
                if i and past:
                    expected = targets[i] - targets[i - 1]
                    rhythm_cost = .1 * ((tick - past[-1] - expected) / 3) ** 2
                score = previous_cost + cost + rhythm_cost
                key = (*past[-2:], tick)
                if score < following.get(key, float("inf")):
                    following[key], parents[key] = score, past
        if not following:
            raise ValueError(f"No musical placement for cue {i} in phrase beginning at tick {start}")
        trace.append(parents)
        frontier = following
    past = min(frontier, key=frontier.get)
    chosen = []
    for parents in reversed(trace):
        chosen.append(past[-1])
        past = parents[past]
    return list(reversed(chosen))[0:-1]


def main():
    rhythm = json.loads((SITE / "rhythm.json").read_text(encoding="utf8"))
    strokes = {event["tick"]: event for event in rhythm["events"]}
    ticks = sorted(strokes)
    boundaries = [0, *(72 + i * 324 for i in range(1, 17)), E_MAJOR, RETURN_C, CRASH]
    selected = []
    for start, stop, objects in zip(boundaries[:-1], boundaries[1:], GROUPS, strict=True):
        selected.extend(seat_phrase(start, stop, 14 * objects, strokes, ticks, selected))
    rows = [selected[i:i + 14] for i in range(0, len(selected), 14)]
    assert len(rows) == len(json.loads((SITE / "subjects.json").read_text(encoding="utf8")))
    (SITE / "cut-ticks.json").write_text(
        "[\n" + ",\n".join("  " + json.dumps(row) for row in rows) + "\n]\n", encoding="utf8")
    print(f"{len(selected)} attacks, {len(rows)} subject entrances")


if __name__ == "__main__":
    main()

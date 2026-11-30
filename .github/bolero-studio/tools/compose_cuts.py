"""Fit an accelerating visual score to the rhythm of this recording of Boléro."""

from bisect import bisect_left, bisect_right
import json
from pathlib import Path


SITE = Path(__file__).resolve().parents[3] / "bolero"
E_MAJOR, RETURN_C, CRASH = 5868, 6012, 6102
STYLES = 14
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


def phrase_targets(start, stop, count_at):
    targets = []
    for left in range(start, stop, 36):
        length = min(36, stop - left)
        seats = count_at(left + length) - count_at(left)
        if length == 36 and seats in CELLS:
            targets.extend(left + t for t in CELLS[seats])
        else:
            targets.extend(left + i * length / seats for i in range(seats))
    return targets


def seat_phrase(start, stop, count_at, strokes, ticks, history):
    targets = phrase_targets(start, stop, count_at) + [stop]
    count = len(targets) - 1
    fixed = {0: start, count: stop}
    # The first phrase includes the opening drum gesture and the flute entrance.
    for landmark in (12, 72):
        if start < landmark < stop:
            nearest = min(range(1, count), key=lambda i: abs(targets[i] - landmark))
            fixed[nearest] = landmark
    frontier = {tuple(history[-3:]): 0.0}
    trace = []
    for i, target in enumerate(targets):
        entrance = (len(history) + i) % STYLES == 0
        if i in fixed:
            candidates = [fixed[i]]
        else:
            candidates = ticks[bisect_left(ticks, max(start + 1, target - 10)):
                               bisect_right(ticks, min(stop - 1, target + 10))]
            if entrance:
                candidates = [tick for tick in candidates if tick % 6 == 0]
        following, parents = {}, {}
        for tick in candidates:
            stroke = strokes[tick]
            cost = ((tick - target) / 3) ** 2 + .65 * (1 - stroke["accent"])
            cost += 0 if tick % 6 == 0 else .3
            if entrance and tick % 18:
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
    subjects = json.loads((SITE / "subjects.json").read_text(encoding="utf8"))
    total = len(subjects) * STYLES
    ticks_per_second = rhythm["bpm"] * rhythm["ticks_per_beat"] / 60
    baseline = .95 * CRASH / ticks_per_second

    def count_at(tick):
        # Begin at .95 cuts/second. Distribute the remaining exposures using
        # a rising pulse over the whole performance, including the coda.
        elapsed = tick / CRASH
        return round(baseline * elapsed + (total - baseline) * elapsed ** 2.35)

    boundaries = [0, *(72 + i * 324 for i in range(1, 18)), E_MAJOR, RETURN_C, CRASH]
    selected = []
    for start, stop in zip(boundaries, boundaries[1:]):
        selected.extend(seat_phrase(start, stop, count_at, strokes, ticks, selected))
    assert len(selected) == total
    rows = [selected[i:i + STYLES] for i in range(0, total, STYLES)]
    (SITE / "cut-ticks.json").write_text(
        "[\n" + ",\n".join("  " + json.dumps(row) for row in rows) + "\n]\n", encoding="utf8")
    print(f"{len(selected)} rhythmic cues, {len(rows)} subject entrances")


if __name__ == "__main__":
    main()

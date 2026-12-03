"""Rolling-origin comparison for every site in the reduced OPSD fixture."""
import csv
import json
import math
import random
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

from extract import START, END, HOUR

FIRST_TEST = (datetime(2016, 5, 1, tzinfo=timezone.utc) - START).days
DAYS = (END - START).days
LEVELS = (0.1, 0.5, 0.9)
EXPERTS = ("weekly", "daily", "flat", "central")
METHODS = ("weekly", "central", "uniform", "weighted")


def centers(load, origin, h, correction):
    target = origin + h
    weeks = [load[i] for w in range(1, 5) if (i := target - 168*w) in load]
    return {
        "weekly": load.get(target - 168),
        "daily": load.get(target - 24),
        "flat": load.get(origin - 1),
        "central": max(0, median(weeks) + correction) if len(weeks) >= 2 else None,
    }


def quantile(sorted_values, q):
    return sorted_values[math.ceil(q * len(sorted_values)) - 1]


def loss(actual, band):
    return sum(max(q * (actual - f), (q - 1) * (actual - f))
               for q, f in zip(LEVELS, band)) / len(LEVELS)


def weights(names, history):
    matched = [row for _, row in history if all(n in row for n in names)]
    if len(matched) < 168:
        return [1.0] * len(names)
    return [1 / max(0.001, mean(row[n] for row in matched)) for n in names]


def pool(bands, names, w):
    return [sum(a * bands[n][i] for a, n in zip(w, names)) / sum(w)
            for i in range(len(LEVELS))]


def paired_intervals(daily):
    # Resample paired daily sums and counts; days with no scores stay in place.
    rng = random.Random(20260501)
    series = {n: [] for n in METHODS if n != "weighted"}
    for _ in range(2000):
        days = []
        while len(days) < len(daily):
            start = rng.randrange(len(daily))
            days.extend(daily[(start + j) % len(daily)] for j in range(7))
        days = days[:len(daily)]
        count = sum(d["count"] for d in days)
        if count:
            for n, values in series.items():
                values.append(sum(d["weighted"] - d[n] for d in days) / count)
    result = {}
    for n, values in series.items():
        values.sort()
        result[n] = {
            "delta_kwh": round(sum(d["weighted"] - d[n] for d in daily)
                               / sum(d["count"] for d in daily), 6),
            "ci95_kwh": [round(quantile(values, q), 6) for q in (0.025, 0.975)],
            "valid_replicates": len(values),
        }
    return result


def evaluate(load):
    residuals = {(n, h): deque() for n in EXPERTS for h in range(24)}
    history = deque()
    available = dict.fromkeys(METHODS, 0)
    scores = {n: [] for n in METHODS}
    daily = []
    for day in range(DAYS):
        origin = 24 * day
        diffs = [load[i] - load[i-168] for i in range(origin-24, origin)
                 if i in load and i-168 in load]
        correction = median(diffs) if len(diffs) >= 12 else 0
        while history and history[0][0] < day - 28:
            history.popleft()
        day_weights = {}
        day_history = []
        sums = dict.fromkeys((*METHODS, "count"), 0)
        for h in range(24):
            center = centers(load, origin, h, correction)
            bands = {}
            actual = load.get(origin + h)
            for n, base in center.items():
                # Each lead has independent history: this update is first
                # readable for forecasting the same lead on the following day.
                errors = residuals[n, h]
                while errors and errors[0][0] < day - 56:
                    errors.popleft()
                if base is not None:
                    if len(errors) >= 14:
                        ordered = sorted(e for _, e in errors)
                        bands[n] = [max(0, base + quantile(ordered, q)) for q in LEVELS]
                    if actual is not None:
                        errors.append((day, actual - base))
            if actual is not None:
                day_history.append((day, {n: loss(actual, b) for n, b in bands.items()}))
            names = tuple(bands)
            if day < FIRST_TEST:
                continue
            if len(names) >= 2:
                if names not in day_weights:
                    day_weights[names] = weights(names, history)
                bands["uniform"] = pool(bands, names, [1] * len(names))
                bands["weighted"] = pool(bands, names, day_weights[names])
            for n in METHODS:
                available[n] += n in bands
            if actual is None or not all(n in bands for n in METHODS):
                continue
            sums["count"] += 1
            for n in METHODS:
                lo, _, hi = bands[n]
                pinball = loss(actual, bands[n])
                sums[n] += pinball
                scores[n].append((pinball, lo <= actual <= hi, hi - lo))
        history.extend(day_history)
        if day >= FIRST_TEST:
            daily.append(sums)
    count = len(scores["weekly"])
    total = 24 * len(daily)
    return {
        "target_hours": total, "observed_hours": sum(i >= 24 * FIRST_TEST for i in load),
        "forecast_hours": available, "paired_hours": count,
        "paired_days": sum(d["count"] > 0 for d in daily),
        "paired_fraction": round(count / total, 6),
        "paired_metrics": {n: dict(zip(("pinball_kwh", "coverage80", "width_kwh"),
                                       [round(mean(col), 6) for col in zip(*rows)]))
                           for n, rows in scores.items()} if count else None,
        "weighted_minus_comparator": paired_intervals(daily) if count else None,
    }


def main():
    with Path(__file__).with_name("hourly.csv").open() as f:
        reader = csv.DictReader(f)
        loads = {n: {} for n in reader.fieldnames if n != "hour_utc"}
        for i, row in enumerate(reader):
            if datetime.fromisoformat(row["hour_utc"]) != START + i * HOUR:
                raise ValueError("Hourly fixture timestamp mismatch")
            for n, load in loads.items():
                if row[n]:
                    value = float(row[n])
                    if not math.isfinite(value) or value < 0:
                        raise ValueError("Invalid hourly load")
                    load[i] = value
        if i + 1 != DAYS * 24:
            raise ValueError("Wrong fixture duration")
    print(json.dumps({n: evaluate(load) for n, load in loads.items()}, indent=2))


if __name__ == "__main__":
    main()

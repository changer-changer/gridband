"""Deterministic 24-hour rolling-origin probabilistic load benchmark."""
import csv
import json
from datetime import datetime, timedelta, timezone
from math import ceil
from pathlib import Path
from statistics import mean

HOUR = timedelta(hours=1)
DAY = 24 * HOUR
START = datetime(2017, 1, 1, tzinfo=timezone.utc)
SPLIT = datetime(2017, 3, 1, tzinfo=timezone.utc)
END = datetime(2017, 4, 1, tzinfo=timezone.utc)
LEVELS = (0.1, 0.5, 0.9)


def score(load, lagged_time):
    # Each midnight issues all leads together. Fit separate residuals by lead.
    losses = {q: [] for q in LEVELS}
    covered = []
    for lead in range(24):
        residuals = []
        origin = START + 7 * DAY
        while origin < SPLIT:
            target = origin + lead * HOUR
            residuals.append(load[target] - load[lagged_time(origin, target)])
            origin += DAY
        residuals.sort()
        offsets = [residuals[ceil(q * len(residuals)) - 1] for q in LEVELS]
        origin = SPLIT
        while origin < END:
            target = origin + lead * HOUR
            base = load[lagged_time(origin, target)]
            forecasts = [max(0.0, base + offset) for offset in offsets]
            actual = load[target]
            covered.append(forecasts[0] <= actual <= forecasts[-1])
            for q, forecast in zip(LEVELS, forecasts):
                error = actual - forecast
                losses[q].append(max(q * error, (q - 1) * error))
            origin += DAY
    return {
        "scored_hours": len(covered),
        "pinball_kwh": {str(q): round(mean(losses[q]), 6) for q in LEVELS},
        "mean_pinball_kwh": round(mean(mean(v) for v in losses.values()), 6),
        "coverage_q10_q90": round(mean(covered), 6),
    }


if __name__ == "__main__":
    with Path(__file__).with_name("hourly.csv").open() as f:
        load = {datetime.fromisoformat(row["hour_utc"]): float(row["grid_import_kwh"])
                for row in csv.DictReader(f)}
    print(json.dumps({
        "persistence": score(load, lambda origin, target: origin - HOUR),
        "weekly_seasonal": score(load, lambda origin, target: target - 7 * DAY),
    }, indent=2))

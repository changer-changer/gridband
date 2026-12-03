"""Reproduce the predeclared one-day operator versus weekly comparison."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

PILOT = Path(__file__).with_name("prospective")
TARGET = "2026-12-04"
PREFIX = f"DE-AT-LU-{TARGET}"
REGIONS = {"DE", "AT", "LU"}
TRUTH_GATE = datetime(2026, 12, 6, 12, tzinfo=timezone.utc)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(snapshot, region):
    start = datetime.fromisoformat(snapshot["start_utc"])
    stop = datetime.fromisoformat(snapshot["stop_utc"])
    values = snapshot["regions"][region]["rows"]
    first = int(start.timestamp()) * 1000
    end = int(stop.timestamp()) * 1000
    require([hour for hour, _ in values] == list(range(first, end, 3_600_000))
            and len(values) == 24, f"{region}: expected every ordered pilot-hour label")
    result = [None if v is None else Decimal(v) for _, v in values]
    require(all(v is None or (v.is_finite() and v >= 0) for v in result),
            f"{region}: invalid electricity value")
    return result


def score(operator, weekly, actual):
    require([s["series_id"] for s in (operator, weekly, actual)] == [411, 410, 410],
            "wrong SMARD series")
    require([s["target_local_date"] for s in (operator, weekly, actual)]
            == [TARGET, "2026-11-27", TARGET], "wrong pilot dates")
    for s in (operator, weekly, actual):
        require(set(s["regions"]) == REGIONS and s["unit"] == "MWh per elapsed hour",
                "wrong regions or units")
    start = datetime.fromisoformat(operator["start_utc"])
    stop = datetime.fromisoformat(operator["stop_utc"])
    require(start == datetime(2026, 12, 3, 23, tzinfo=timezone.utc)
            and stop == start + timedelta(hours=24), "wrong target interval")
    require(actual["start_utc"] == operator["start_utc"]
            and actual["stop_utc"] == operator["stop_utc"], "misaligned actual")
    require(datetime.fromisoformat(weekly["start_utc"]) == start - timedelta(days=7)
            and datetime.fromisoformat(weekly["stop_utc"]) == stop - timedelta(days=7),
            "misaligned weekly input")
    require(all(datetime.fromisoformat(s["captured_utc"]) < start for s in (operator, weekly)),
            "prediction or weekly inputs were captured after the cutoff")
    require(datetime.fromisoformat(actual["captured_utc"]) >= TRUTH_GATE,
            "truth was captured before the fixed settlement gate")
    report = {}
    for region in sorted(REGIONS):
        matched = [(o, w, a) for o, w, a in zip(*(rows(s, region) for s in (operator, weekly, actual)))
                   if o is not None and w is not None and a is not None]
        n = len(matched)
        mae = lambda i: str((sum(abs(t[i] - t[2]) for t in matched) / n).quantize(
            Decimal("0.001"))) if n else None
        report[region] = dict(paired_hours=n, eligible_hours=24, operator_mae_mwh=mae(0),
                              weekly_mae_mwh=mae(1))
    return dict(target_local_date=TARGET, result_type="operator benchmark pilot, not miner scores",
                regions=report)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("actual", type=Path)
    inputs = [PILOT / f"{PREFIX}-{k}.json" for k in ("operator", "weekly-input")]
    inputs.append(p.parse_args().actual)
    print(json.dumps(score(*(json.loads(f.read_text()) for f in inputs)), indent=2))

"""Capture actual snapshots; never recreate a missed pre-delivery cutoff."""
import argparse
import hashlib
import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from urllib.request import urlopen
from zoneinfo import ZoneInfo

BASE = "https://www.smard.de/app/chart_data"
REGIONS = ("DE", "AT", "LU")  # individual countries, NOT the DE-LU bidding zone
BERLIN = ZoneInfo("Europe/Berlin")
UTC = timezone.utc


def fetch(url):
    with urlopen(url, timeout=10) as response:
        raw = response.read(1_000_000)
    return json.loads(raw, parse_float=Decimal), hashlib.sha256(raw).hexdigest()


def ms(dt):
    return int(dt.timestamp()) * 1000


def snapshot(target, series):
    start = datetime.combine(target, time(), BERLIN).astimezone(UTC)
    stop = datetime.combine(target + timedelta(days=1), time(), BERLIN).astimezone(UTC)
    wanted = range(ms(start), ms(stop), 3600 * 1000)
    if series == 411 and datetime.now(UTC) >= start:
        raise ValueError("forecast capture window closed; cannot backfill it")
    if series == 410 and datetime.now(UTC) < stop:
        raise ValueError("cannot settle before the end of the target day")
    regions = {}
    for region in REGIONS:
        path = f"{BASE}/{series}/{region}"
        index, _ = fetch(f"{path}/index_hour.json")
        timestamps = sorted(set(index["timestamps"]))
        anchors = sorted({max(t for t in timestamps if t <= hour) for hour in wanted})
        rows, sources = {}, []
        for anchor in anchors:
            url = f"{path}/{series}_{region}_hour_{anchor}.json"
            payload, sha = fetch(url)
            sources.append(dict(url=url, sha256=sha, metadata=payload.get("meta_data")))
            for hour, value in payload["series"]:
                if hour in wanted:
                    if hour in rows:
                        raise ValueError("duplicate delivery hour")
                    rows[hour] = None if value is None else str(value)
        regions[region] = dict(rows=[[hour, rows.get(hour)] for hour in wanted], sources=sources)
    finished = datetime.now(UTC)
    if series == 411 and finished >= start:
        raise ValueError("capture completed after the forecast cutoff")
    return dict(captured_utc=finished.isoformat(), target_local_date=target.isoformat(),
                start_utc=start.isoformat(), stop_utc=stop.isoformat(), series_id=series,
                unit="MWh per elapsed hour", source="Bundesnetzagentur | SMARD.de (CC BY 4.0)",
                regions=regions)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("kind", choices=("forecast", "actual"))
    cli.add_argument("date", type=date.fromisoformat)
    args = cli.parse_args()
    print(json.dumps(snapshot(args.date, 411 if args.kind == "forecast" else 410), indent=2))

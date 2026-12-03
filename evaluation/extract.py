"""Stream a pinned OPSD CSV into a reduced hourly grid-import fixture."""
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import sys

START = datetime(2016, 1, 1, tzinfo=timezone.utc)
END = datetime(2016, 7, 1, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
SOURCE_HASH = "15956440b27465686eae2abf5895cbc3dab80f934a891bcb2f4f944428e97d60"


def extract(path):
    if sha256(path.read_bytes()).hexdigest() != SOURCE_HASH:
        raise ValueError("Unexpected OPSD source hash")
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        sites = sorted(c for c in reader.fieldnames if c.endswith("_grid_import"))
        out = csv.writer(sys.stdout, lineterminator="\n")
        out.writerow(["hour_utc", *sites])
        readings = {}
        for row in reader:
            t = datetime.fromisoformat(row["utc_timestamp"].replace("Z", "+00:00"))
            if START - HOUR <= t < END:
                if t in readings:
                    raise ValueError(f"Duplicate hour {t}")
                valid = {}
                for site in sites:
                    if row[site] and site.lower() not in row["interpolated"].lower():
                        value = Decimal(row[site])
                        if value.is_finite():
                            valid[site] = value
                readings[t] = valid
    t = START
    while t < END:
        values = []
        for site in sites:
            a = readings.get(t - HOUR, {}).get(site)
            b = readings.get(t, {}).get(site)
            values.append(b - a if a is not None and b is not None and b >= a else "")
        out.writerow([t.isoformat(), *values])
        t += HOUR


if __name__ == "__main__":
    extract(Path(sys.argv[1]))

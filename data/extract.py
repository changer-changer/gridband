"""Rebuild the small, attributed fixture from the pinned upstream CSV."""
import csv
import hashlib
import io
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

SOURCE_HASH = "15956440b27465686eae2abf5895cbc3dab80f934a891bcb2f4f944428e97d60"
CHANNEL = "DE_KN_industrial1_grid_import"
HOUR = timedelta(hours=1)
START = datetime(2017, 1, 1, tzinfo=timezone.utc)
END = datetime(2017, 4, 1, tzinfo=timezone.utc)


def extract(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_HASH:
        raise ValueError("Unexpected upstream file digest")
    readings = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        t = datetime.fromisoformat(row["utc_timestamp"].replace("Z", "+00:00"))
        if START - HOUR <= t < END:
            if CHANNEL in row["interpolated"] or not row[CHANNEL] or t in readings:
                raise ValueError(f"Missing, flagged or duplicate reading: {t}")
            readings[t] = Decimal(row[CHANNEL])
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(("hour_utc", "grid_import_kwh"))
    t = START
    while t < END:
        change = readings[t] - readings[t - HOUR]
        if change < 0:
            raise ValueError(f"Meter reset: {t}")
        writer.writerow((t.isoformat(), change))
        t += HOUR


if __name__ == "__main__":
    extract(Path(sys.argv[1]))

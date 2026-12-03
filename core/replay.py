"""Run a deterministic synthetic load replay, printing exact rational values."""

import json

from gridband import Forecast, Round, commitment


def replay():
    rows = []
    history = [96, 100]
    for i, actual in enumerate([105, 105, 101]):
        start = 1800000000 + i * 3600
        last = history[-1]
        trend = max(2, last + last - history[-2])
        forecast = Forecast(trend - 2, trend, trend + 2)
        r = Round(f"synthetic-{i}", start, start + 60, start + 120, start + 3600, last)
        entries = {"trend": forecast, "copy": forecast, "flat": r.baseline}
        for miner, f in entries.items():
            r.commit(start, miner, commitment(r.round_id, miner, f, "fixture-" + miner))
        for miner, f in entries.items():
            r.reveal(start + 60, miner, f, "fixture-" + miner)
        base, scores, rewards = r.settle(r.target, actual)
        rows.append(dict(target=r.target, actual_kw=actual, persistence_loss=str(base),
                         trend_loss=str(scores[forecast]), rewards={k: str(v) for k, v in rewards.items()}))
        history.append(actual)
    return {"source": "synthetic offline", "rounds": rows}


if __name__ == "__main__":
    print(json.dumps(replay(), sort_keys=True, indent=2))

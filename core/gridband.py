"""Offline, single-validator round. Times are trusted receipt times in UTC epoch seconds."""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True, order=True)
class Forecast:
    p10: int
    p50: int
    p90: int

    def __post_init__(self):
        points = (self.p10, self.p50, self.p90)
        if any(type(x) is not int for x in points) or not 0 <= self.p10 <= self.p50 <= self.p90:
            raise ValueError("expected ordered nonnegative integer kW")


def commitment(round_id, miner, forecast, nonce):
    """Use a fresh secret random nonce in practice; the replay uses public fixtures."""
    if not all(isinstance(x, str) and x for x in (round_id, miner, nonce)):
        raise ValueError("round, miner and nonce must be nonempty strings")
    payload = ["gridband-v1", round_id, miner, forecast.p10, forecast.p50, forecast.p90, nonce]
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def loss(forecast, actual):
    """Mean pinball loss at the three declared quantiles; lower is better."""
    if type(actual) is not int or actual < 0:
        raise ValueError("expected nonnegative integer actual kW")
    total = 0
    for point, tenth in ((forecast.p10, 1), (forecast.p50, 5), (forecast.p90, 9)):
        error = actual - point
        total += max(tenth * error, (tenth - 10) * error)
    return Fraction(total, 30)


class Round:
    def __init__(self, round_id, opens, commit_end, reveal_end, target, last_kw):
        times = (opens, commit_end, reveal_end, target)
        if any(type(t) is not int for t in times) or not opens < commit_end < reveal_end <= target:
            raise ValueError("invalid schedule")
        self.round_id = round_id
        self.opens, self.commit_end, self.reveal_end, self.target = times
        self.baseline = Forecast(last_kw, last_kw, last_kw)
        self.commits = {}
        self.reveals = {}
        self._clock = opens
        self._settled = False

    def _receive(self, now):
        if self._settled or type(now) is not int or now < self._clock:
            raise ValueError("closed round or invalid receipt time")
        self._clock = now

    def commit(self, now, miner, digest):
        self._receive(now)
        if not self.opens <= now < self.commit_end or miner in self.commits:
            raise ValueError("commit window closed or miner already committed")
        if not isinstance(miner, str) or not miner or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError("invalid miner or SHA-256 digest")
        self.commits[miner] = (now, digest)

    def reveal(self, now, miner, forecast, nonce):
        self._receive(now)
        if not self.commit_end <= now < self.reveal_end or miner in self.reveals:
            raise ValueError("reveal window closed or already revealed")
        digest = commitment(self.round_id, miner, forecast, nonce)
        if miner not in self.commits or self.commits[miner][1] != digest:
            raise ValueError("commitment mismatch")
        self.reveals[miner] = (now, forecast)

    def settle(self, now, actual):
        self._receive(now)
        if now < self.target:
            raise ValueError("target observation not due")
        baseline_loss = loss(self.baseline, actual)
        copies = Counter(f for _, f in self.reveals.values())
        # Perfect persistence leaves no improvement to reward. Each distinct
        # forecast competes once; divide its share equally across exact copies.
        scores = {f: loss(f, actual) for f in copies}
        skill = {f: max(0, 1 - score / baseline_loss) if baseline_loss else 0
                 for f, score in scores.items()}
        denominator = max(1, sum(skill.values()))
        rewards = {miner: Fraction(0) for miner in self.commits}
        for miner, (_, forecast) in self.reveals.items():
            rewards[miner] = Fraction(skill[forecast]) / denominator / copies[forecast]
        self._settled = True
        return baseline_loss, scores, rewards

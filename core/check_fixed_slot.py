"""Exact finite audit of fixed-slot payments alongside the legacy counterexample."""

from fractions import Fraction
from itertools import combinations_with_replacement

from fixed_slot import FixedSlotPayment
from gridband import Forecast, Round, commitment


def legacy_payment(f, y):
    r = Round("fixture", 0, 1, 2, 3, 0)
    r.commit(0, "a", commitment("fixture", "a", f, "salt"))
    r.reveal(1, "a", f, "salt")
    return r.settle(3, y)[2]["a"]


def counterexample():
    rule = FixedSlotPayment(0, 100, (("a", Fraction(1)),))
    expected = []
    for point in (0, 100):
        f = Forecast(point, point, point)
        old = new = Fraction(0)
        for y, probability in ((0, Fraction(19, 20)), (100, Fraction(1, 20))):
            old += probability * legacy_payment(f, y)
            new += probability * dict(rule.settle(y, (("a", f),)))["a"]
        expected.append((old, new))
    return tuple(expected)


def finite_audit():
    domain = range(3)
    reports = tuple(combinations_with_replacement(domain, 3))
    rule = FixedSlotPayment(0, 2, (("a", Fraction(1)),))
    payments = {r: [dict(rule.settle(y, (("a", Forecast(*r)),)))["a"] for y in domain]
                for r in reports}
    cases = 0
    for n0 in range(11):
        for n1 in range(11 - n0):
            counts = (n0, n1, 10 - n0 - n1)
            expected = {r: sum(n * p for n, p in zip(counts, payments[r])) / 10 for r in reports}
            best = max(expected.values())
            for r in reports:
                # F(q-) <= tau <= F(q), including nonunique discrete quantiles.
                truthful = all(sum(counts[:q]) <= tenth <= sum(counts[:q + 1])
                               for q, tenth in zip(r, (1, 5, 9)))
                if truthful != (expected[r] == best):
                    raise AssertionError((counts, r, expected[r], best))
            cases += 1
    return cases, len(reports)


if __name__ == "__main__":
    for name, (old, new) in zip(("honest", "false"), counterexample()):
        print(f"{name}: legacy={old}, fixed_slot={new}")
    cases, reports = finite_audit()
    print(f"{cases} distributions x {reports} ordered reports = {cases * reports} exact checks passed")

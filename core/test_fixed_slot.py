import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction

from check_fixed_slot import counterexample, finite_audit
from fixed_slot import FixedSlotPayment
from gridband import Forecast


class FixedSlotTests(unittest.TestCase):
    def setUp(self):
        self.slots = (("a", Fraction(1, 4)), ("b", Fraction(3, 4)))
        self.rule = FixedSlotPayment(10, 16, self.slots)

    def test_counterexample(self):
        self.assertEqual(counterexample(), ((0, Fraction(19, 20)), (Fraction(1, 20), Fraction(1, 20))))

    def test_exhaustive_quantile_optimality_including_ties(self):
        self.assertEqual(finite_audit(), (66, 10))

    def test_bounds_budget_missing_and_peer_independence(self):
        low, high = Forecast(10, 10, 10), Forecast(16, 16, 16)
        self.assertEqual(self.rule.max_loss, Fraction(3))
        self.assertEqual(self.rule.settle(10, ()), (("a", 0), ("b", 0)))
        self.assertEqual(self.rule.settle(10, (("a", low), ("b", low))), self.slots)
        self.assertEqual(self.rule.settle(16, (("a", low), ("b", low))), (("a", 0), ("b", 0)))
        solo = dict(self.rule.settle(11, (("a", low),)))
        self.assertEqual(solo, {"a": Fraction(5, 24), "b": 0})
        for peer in (low, high):
            both = dict(self.rule.settle(11, (("b", peer), ("a", low))))
            self.assertEqual(both["a"], solo["a"])
            self.assertLessEqual(sum(both.values()), 1)
            self.assertTrue(all(type(x) is Fraction for x in both.values()))

    def test_frozen_terms_and_rejections(self):
        for slots in (list(self.slots), (list(self.slots[0]),), self.slots * 2,
                      (("a", Fraction(2)),), (("a", 0.5),), (("a", Fraction(0)),)):
            with self.assertRaises(ValueError):
                FixedSlotPayment(10, 16, slots)
        with self.assertRaises(FrozenInstanceError):
            self.rule.min_kw = 1
        with self.assertRaises(ValueError):
            FixedSlotPayment(10, 10, self.slots)
        f = Forecast(11, 12, 13)
        for y, reveals in ((17, ()), (12.5, ()), (12, [("a", f)]), (12, (("c", f),)),
                           (12, (("a", f), ("a", f))), (12, (("a", Forecast(9, 10, 10)),))):
            with self.assertRaises(ValueError):
                self.rule.settle(y, reveals)

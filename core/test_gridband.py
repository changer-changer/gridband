import unittest
from fractions import Fraction

from gridband import Forecast, Round, commitment, loss
from replay import replay


class GridBandTests(unittest.TestCase):
    def test_pinball(self):
        f = Forecast(8, 10, 12)
        self.assertEqual(loss(f, 10), Fraction(2, 15))
        self.assertEqual(loss(f, 15), Fraction(59, 30))
        self.assertEqual(loss(f, 5), Fraction(59, 30))
        for points in ((3, 2, 4), (-1, 1, 2), (1, 2.5, 4)):
            with self.assertRaises(ValueError):
                Forecast(*points)

    def test_windows_binding_and_finality(self):
        r = Round("r", 1, 3, 5, 7, 9)
        f = Forecast(1, 2, 3)
        digest = commitment("r", "a", f, "salt")
        self.assertNotEqual(digest, commitment("other", "a", f, "salt"))
        with self.assertRaises(ValueError):
            r.commit(0, "a", digest)
        r.commit(1, "a", digest)
        r.commit(1, "b", digest)
        with self.assertRaises(ValueError):
            r.commit(2, "a", digest)
        with self.assertRaises(ValueError):
            r.reveal(2, "a", f, "salt")
        with self.assertRaises(ValueError):
            r.commit(3, "c", digest)
        with self.assertRaises(ValueError):
            r.commit(2, "c", digest)
        for miner, pred, nonce in (("b", f, "salt"), ("a", f, "wrong"), ("a", r.baseline, "salt")):
            with self.assertRaises(ValueError):
                r.reveal(3, miner, pred, nonce)
        r.reveal(3, "a", f, "salt")
        with self.assertRaises(ValueError):
            r.reveal(4, "a", f, "salt")
        with self.assertRaises(ValueError):
            r.reveal(5, "b", f, "salt")
        with self.assertRaises(ValueError):
            r.settle(6, 2)
        _, _, rewards = r.settle(7, 2)
        self.assertEqual(rewards["b"], 0)
        with self.assertRaises(ValueError):
            r.settle(8, 3)

    def test_copy_group_share_and_budget(self):
        def settle(count):
            r = Round("r", 0, 1, 2, 3, 20)
            forecasts = {"other": Forecast(8, 10, 12), "worse": Forecast(30, 30, 30)}
            forecasts.update({str(i): Forecast(10, 10, 10) for i in range(count)})
            for name, f in forecasts.items():
                r.commit(0, name, commitment("r", name, f, name))
            for name, f in forecasts.items():
                r.reveal(1, name, f, name)
            return r.settle(3, 10)[2]

        one, three = settle(1), settle(3)
        self.assertEqual(sum(three.values()), 1)
        self.assertEqual(three["worse"], 0)
        self.assertEqual(one["other"], three["other"])
        self.assertGreater(one["other"], 0)
        for i in range(3):
            self.assertEqual(three[str(i)], one["0"] / 3)

    def test_replay(self):
        rows = replay()["rounds"]
        self.assertEqual(rows[0]["rewards"], {"trend": "11/25", "copy": "11/25", "flat": "0"})
        self.assertEqual(rows[1]["persistence_loss"], "0")
        self.assertEqual(set(rows[1]["rewards"].values()), {"0"})
        self.assertEqual(rows[2]["rewards"]["trend"], "2/15")


if __name__ == "__main__":
    unittest.main()

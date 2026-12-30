"""Regression cases for the byte-budget payout simulation."""
import pathlib
import sys
import unittest

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "lib"))
from payout_model import byte_draw, byte_rule


class Grid:
    """Fixed tie order and evenly spaced points in the work distribution."""
    def random(self, shape):
        if isinstance(shape, tuple):
            return np.broadcast_to(np.arange(shape[1]) / shape[1], shape)
        return (np.arange(shape) + 0.5) / shape


class ByteBudget(unittest.TestCase):
    def test_mixed_prizes(self):
        # Each ticket has length 2/3. Paying in proportion to size requires
        # sampling the 74-byte outcome with probability 74/105.
        s = np.array([43, 31, 31])
        w = s / 105
        pay, used = byte_draw(w, s, *byte_rule(w, s, 74), 210, Grid())
        self.assertEqual(np.count_nonzero(used == 74), 148)
        np.testing.assert_allclose(pay.sum(axis=1), 1)
        np.testing.assert_allclose(pay.mean(axis=0), w)

    def test_largest_safe_count(self):
        w = np.full(20, 0.05)
        s = np.repeat([31, 43], 10)
        for budget, count in [(548, 14), (549, 15), (559, 15), (579, 15), (580, 16)]:
            pay, used = byte_draw(w, s, *byte_rule(w, s, budget), 2000,
                                  np.random.default_rng(806))
            self.assertLessEqual(used.max(), budget)
            np.testing.assert_array_equal((pay > 0).sum(axis=1), count)
            np.testing.assert_allclose(pay.sum(axis=1), 1, atol=1e-12, rtol=0)
            if budget == 559:
                self.assertEqual(set(used), {537, 549})

    def test_integer_prefix(self):
        # The first group has exactly k slots. Even 9 additions of 1/9
        # can put the boundary just above 1 at offset zero.
        class Zero:
            random = staticmethod(np.zeros)

        for large, small, k in [(9, 9, 1), (931, 69, 59)]:
            w = np.repeat([k * small, large], [large, small])
            s = np.repeat([43, 31], [large, small])
            budget = k * 43 + 31
            rule = byte_rule(w, s, budget, False)
            pay, used = byte_draw(w, s, *rule, 1, Zero())
            self.assertEqual(used[0], budget)
            self.assertEqual(np.count_nonzero(pay), k + 1)

    def test_exact_head_and_limits(self):
        w = np.array([0.7, 0.2, 0.1])
        s = np.array([31, 43, 31])
        for mode in (True, False):
            with self.assertRaises(ValueError):
                byte_rule(w, s, 42, mode)
            for budget, count in [(43, 1), (74, 2), (105, 3)]:
                rule = byte_rule(w, s, budget, mode)
                pay, used = byte_draw(w, s, *rule, 300, Grid())
                self.assertLessEqual(used.max(), budget)
                np.testing.assert_array_equal((pay > 0).sum(axis=1), count)
                np.testing.assert_allclose(pay.mean(axis=0), w)
                if count > 1:
                    np.testing.assert_array_equal(pay[:, 0], w[0])


if __name__ == "__main__":
    unittest.main()

import math
import unittest

from cts import stats


class StatsTest(unittest.TestCase):
    def test_poisson_tail_known_value(self):
        direct = 1.0 - sum(math.exp(-4) * 4 ** k / math.factorial(k) for k in range(12))
        self.assertAlmostEqual(stats.poisson_upper_tail(12, 4.0), direct, delta=1e-12)

    def test_poisson_tail_c_zero_is_one(self):
        self.assertEqual(stats.poisson_upper_tail(0, 3.7), 1.0)
        self.assertEqual(stats.poisson_upper_tail(0, 0.0), 1.0)

    def test_poisson_tail_large_e_no_overflow(self):
        p = stats.poisson_upper_tail(560, 500.0)
        self.assertTrue(0.0 < p < 0.01, p)
        # Reference by recurrence p_k = p_(k-1) * e / k (exp(-500) still fits in a double).
        term, total = math.exp(-500.0), 0.0
        for k in range(500):
            total += term
            term *= 500.0 / (k + 1)
        self.assertAlmostEqual(stats.poisson_upper_tail(500, 500.0), 1.0 - total, delta=1e-9)

    def test_poisson_tail_monotonic_in_c(self):
        values = [stats.poisson_upper_tail(c, 6.5) for c in range(0, 30)]
        for a, b in zip(values, values[1:]):
            self.assertGreaterEqual(a, b)

    def test_ucl_formula(self):
        u0, n = 0.002, 5000
        self.assertAlmostEqual(stats.ucl(u0, n), u0 + 3 * math.sqrt(u0 / n), places=15)

    def test_z_formula(self):
        self.assertAlmostEqual(stats.z_score(20, 10000, 0.001), (0.002 - 0.001) / math.sqrt(0.001 / 10000))

    def test_varying_n_changes_ucl(self):
        self.assertGreater(stats.ucl(0.001, 5000), stats.ucl(0.001, 15000))

    def test_u0_from_sums_not_mean_of_rates(self):
        pairs = [(1, 1000), (30, 10000)]
        self.assertAlmostEqual(stats.baseline_rate(pairs), 31 / 11000)
        mean_of_rates = (1 / 1000 + 30 / 10000) / 2
        self.assertNotAlmostEqual(stats.baseline_rate(pairs), mean_of_rates)

    def test_rate_per_1000_rounding(self):
        self.assertEqual(stats.per_1000(12 / 10000), "1.200")
        self.assertEqual(stats.per_1000(1 / 3000), "0.333")
        self.assertEqual(stats.per_1000(2 / 3000), "0.667")

    def test_lcl_floor_at_zero(self):
        self.assertEqual(stats.lcl(0.001, 1000), 0.0)
        self.assertGreater(stats.lcl(0.01, 100000), 0.0)


if __name__ == "__main__":
    unittest.main()

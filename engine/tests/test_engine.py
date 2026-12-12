"""Unit tests for the engine's building blocks and invariants."""

import math
import random
import unittest
from datetime import date

from brecha.analysis import analyse
from brecha.baselines import monthly_pay
from brecha.bench import prf, wilson
from brecha.decompose import Design, decompose
from brecha.generator import GroupSpec, SexProfile, build_company, demo_company, true_gaps
from brecha.linalg import cholesky_solve, ols
from brecha.model import BASE, EXTRA_PAY, ContractPeriod, PayLine, Worker
from brecha.register import attributed_amount, build_register, build_worker_years


class LinalgTests(unittest.TestCase):
    def test_solves_known_system(self):
        a = [[4.0, 2.0], [2.0, 3.0]]
        x = cholesky_solve(a, [10.0, 8.0])
        self.assertAlmostEqual(x[0], 1.75, places=6)
        self.assertAlmostEqual(x[1], 1.5, places=6)

    def test_ols_recovers_coefficients(self):
        rng = random.Random(1)
        rows = [[1.0, rng.random(), rng.random()] for _ in range(200)]
        y = [2 + 3 * r[1] - 1.5 * r[2] for r in rows]
        b = ols(rows, y)
        for got, want in zip(b, [2, 3, -1.5]):
            self.assertAlmostEqual(got, want, places=5)

    def test_all_zero_column_gets_zero(self):
        rows = [[1.0, float(i), 0.0] for i in range(10)]
        b = ols(rows, [1 + 2 * i for i in range(10)])
        self.assertAlmostEqual(b[2], 0.0, places=6)


class AttributionTests(unittest.TestCase):
    def test_paga_split_across_years_sums_to_amount(self):
        w = Worker("w", "F", "G", "L", date(2020, 1, 1), [ContractPeriod(date(2020, 1, 1), date(2027, 12, 31))])
        line = PayLine("w", 2026, 6, EXTRA_PAY, 1000.0, date(2025, 7, 1), date(2026, 6, 30))
        total = attributed_amount(line, w, 2025) + attributed_amount(line, w, 2026)
        self.assertAlmostEqual(total, 1000.0, places=9)

    def test_worker_without_hours_is_left_out_with_warning(self):
        w = Worker("w", "F", "G", "L", date(2020, 1, 1), [ContractPeriod(date(2025, 1, 1), date(2025, 12, 31))])
        recs, warnings = build_worker_years([w], [PayLine("w", 2026, 1, BASE, 500.0)], [], 2026, 1800)
        self.assertEqual(recs, [])
        self.assertEqual(len(warnings), 1)


class DemoCompanyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = demo_company()
        cls.a = analyse(cls.c.workers, cls.c.pay_lines, cls.c.hours_lines, cls.c.year, cls.c.ft_annual_hours,
                        bootstrap=60)

    def test_decomposition_identity(self):
        """raw log gap = explained + unexplained in every testable group (exact up to the 1e-9 ridge)."""
        for g, d in self.a.decomposition.items():
            if d.testable:
                self.assertAlmostEqual(d.raw_log, sum(d.explained_log.values()) + d.unexplained_log, places=6, msg=g)

    def test_explained_pct_adds_up_to_raw(self):
        for d in self.a.decomposition.values():
            if d.testable:
                self.assertAlmostEqual(sum(d.explained_pct().values()) + d.unexplained_pct, d.raw_pct, places=6)

    def test_small_group_suppressed(self):
        g = next(x for x in self.a.indicators["g_by_group"] if x["group"] == "Servicios técnicos")
        self.assertTrue(g["suppressed"])
        self.assertIsNone(g["mean_gap"])
        v = next(v for v in self.a.verdicts if v.group == "Servicios técnicos")
        self.assertEqual(v.code, "too_small")

    def test_register_cells_suppressed_below_min_n(self):
        reg = build_register(self.a.records, min_n=5)
        cells = [r for r in reg if r.group == "Servicios técnicos"]
        self.assertTrue(all(r.women.suppressed and r.women.mean is None for r in cells))

    def test_expected_stories(self):
        """The demo exists to show these four outcomes; guard them."""
        v = {x.group: x for x in self.a.verdicts}
        self.assertEqual(v["Sala y bar"].code, "justified")  # raw >= 5% from night/holiday mix
        self.assertTrue(v["Cocina"].flagged)  # gap hidden by composition
        self.assertLess(self.a.raw_hourly["Cocina"], 5)
        self.assertTrue(v["Recepción"].flagged)
        self.assertGreater(self.a.naive_monthly["Pisos y limpieza"], 5)  # Excel false flag
        self.assertFalse(v["Pisos y limpieza"].flagged)

    def test_ci_contains_estimate(self):
        for v in self.a.verdicts:
            if v.ci:
                self.assertLessEqual(v.ci[0], v.unexplained)
                self.assertLessEqual(v.unexplained, v.ci[1])

    def test_draft_cites_measured_factors(self):
        text = self.a.drafts["Sala y bar"]
        self.assertIn("plus de nocturnidad", text)
        self.assertIn("inferior al 5 %", text)

    def test_monthly_baseline_penalises_part_time(self):
        mp = monthly_pay(self.c.workers, self.c.pay_lines, self.c.year)
        recs = {r.id: r for r in self.a.records}
        pt = [i for i, r in recs.items() if abs(r.hours.avg_parttime - 0.5) < 1e-9 and r.hours.active_days == 365]
        ft = [i for i, r in recs.items() if r.hours.avg_parttime == 1.0 and r.hours.active_days == 365]
        self.assertLess(sum(mp[i] for i in pt) / len(pt), 0.7 * sum(mp[i] for i in ft) / len(ft))


class GeneratorTests(unittest.TestCase):
    def _company(self, gap):
        prof = SexProfile(night=0.1, holiday=0.05, parttime_prob=0.3, fd_prob=0.2, seniority=4)
        return build_company("t", [GroupSpec("Cocina", 120, 0.5, gap, prof, prof)], ["Barcelona"], seed=5)

    def test_truth_is_zero_without_planted_gap(self):
        c = self._company(0.0)
        recs, _ = build_worker_years(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours)
        self.assertAlmostEqual(true_gaps(c, recs)["Cocina"], 0.0, places=9)

    def test_truth_tracks_planted_gap(self):
        c = self._company(0.08)
        recs, _ = build_worker_years(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours)
        t = true_gaps(c, recs)["Cocina"]
        self.assertTrue(6.0 < t < 8.0, t)  # ordinary pay is ~90% of hourly pay

    def test_engine_recovers_planted_gap(self):
        c = self._company(0.08)
        recs, _ = build_worker_years(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours)
        d = decompose(recs, bootstrap=100)["Cocina"]
        lo, hi = d.ci_pct
        self.assertTrue(lo <= true_gaps(c, recs)["Cocina"] <= hi)

    def test_design_has_one_female_column_per_group(self):
        c = demo_company()
        recs, _ = build_worker_years(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours)
        d = Design(recs)
        self.assertEqual(sum(1 for k, _ in d.cols if k == "female"), len(d.groups))


class MetricTests(unittest.TestCase):
    def test_wilson_interval(self):
        p, lo, hi = wilson(95, 100)
        self.assertAlmostEqual(p, 0.95)
        self.assertAlmostEqual(lo, 0.8882, places=3)
        self.assertAlmostEqual(hi, 0.9785, places=3)

    def test_prf(self):
        rows = [{"truth": 6, "x": 1}, {"truth": 6, "x": 0}, {"truth": 1, "x": 1}, {"truth": 1, "x": 0}]
        p, r, f1, tp, fp, fn = prf(rows, lambda r: r["x"] == 1)
        self.assertEqual((tp, fp, fn), (1, 1, 1))
        self.assertAlmostEqual(f1, 0.5)


if __name__ == "__main__":
    unittest.main()

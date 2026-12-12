"""40 hand-worked golden cases. The expected value of each case is written as the arithmetic a
person does on paper (full-time = 1,800 h/year, 2026 has 365 days), never computed by the engine.
Every value must match to +-0.01 (euros, hours or percentage points)."""

import math
import unittest
from datetime import date

from brecha.decompose import GroupDecomposition, decompose
from brecha.hours import year_hours
from brecha.indicators import compute
from brecha.model import (BASE, EXTRA_PAY, FIJO_DISCONTINUO, NIGHT, ContractPeriod, HoursLine, PayLine, Worker)
from brecha.register import attributed_amount, build_register, build_worker_years
from brecha.verdict import decide

FT = 1800.0
Y = 2026
D = date


def W(wid="w", sex="F", contracts=None, group="G", hired=D(2020, 1, 1), level="L1", site="S"):
    return Worker(wid, sex, group, level, hired, contracts if contracts is not None else [ContractPeriod(D(2020, 1, 1), D(Y, 12, 31))], site)


def CP(s, e, pt=1.0, kind="indefinido"):
    return ContractPeriod(s, e, kind, pt)


def hours(w, lines=()):
    return year_hours(w, list(lines), Y, FT)


def rec(wid, month, h, night=0.0):
    return HoursLine(wid, Y, month, h, night)


# ---- a small company for the indicator cases: (base €/h, supplement €/h) per worker, all
# full-time full-year, so annual pay = rate x 1,800 h. Totals: men 10,11,12,13,14,20; women 9,10,11,12,12,14.
MEN = [(10, 0), (10, 1), (11, 1), (12, 1), (12, 2), (18, 2)]
WOMEN = [(9, 0), (10, 0), (10, 1), (11, 1), (12, 0), (12, 2)]


def small_company(men=MEN, women=WOMEN, group="G"):
    workers, pay = [], []
    for sex, rows in (("M", men), ("F", women)):
        for i, (b, s) in enumerate(rows, start=1):
            wid = f"{'m' if sex == 'M' else 'w'}{i}"  # ids m1..m6, w1..w6
            workers.append(W(wid, sex, group=group))
            pay.append(PayLine(wid, Y, 6, BASE, b * FT))
            if s:
                pay.append(PayLine(wid, Y, 6, NIGHT, s * FT))
    recs, _ = build_worker_years(workers, pay, [], Y, FT)
    return recs


IND = compute(small_company())
# Quartile bands need min_n people each, so 12 workers are shown with min_n = 3.
IND3 = compute(small_company(), min_n=3)


def quartile_women(k):
    return IND3["f_quartiles"][k - 1]["women_pct"]


def share(concept, sex):
    return next(r for r in IND["e_share_receiving"] if r["concept"] == concept)[sex]


# ---- noise-free decomposition: ln(hourly) = 2.3 + 0.2 x night_share, women x exp(-0.05)
def exact_decomposition():
    workers, pay, hl = [], [], []
    nights = {"M": [0.1, 0.2, 0.3, 0.4, 0.5, 0.3], "F": [0.0, 0.1, 0.2, 0.1, 0.0, 0.2]}
    for sex in "MF":
        for i, n in enumerate(nights[sex], start=1):
            wid = f"{sex}{i}"
            workers.append(W(wid, sex))
            rate = math.exp(2.3 + 0.2 * n - (0.05 if sex == "F" else 0.0))
            pay.append(PayLine(wid, Y, 1, BASE, rate * 1800))
            for m in range(1, 13):
                hl.append(HoursLine(wid, Y, m, 150.0, 150.0 * n))
    recs, _ = build_worker_years(workers, pay, hl, Y, FT)
    return decompose(recs, min_n=5, bootstrap=0)["G"]


EXACT = exact_decomposition()

SUMMER = PayLine("w", Y, 6, EXTRA_PAY, 1000.0, D(2025, 7, 1), D(2026, 6, 30))


def verdict(u, lo, hi, raw):
    d = GroupDecomposition("G", 10, 10, True)
    d.unexplained_log = -math.log(1 - u / 100)
    d.ci_log = (-math.log(1 - lo / 100), -math.log(1 - hi / 100))
    return decide(d, raw).code


GOLDEN = [
    # ---- hours worked (denominator)
    ("H01 full-time, full year, no time recording", lambda: hours(W()).worked, 1800.0),
    ("H02 part-time 50%, full year", lambda: hours(W(contracts=[CP(D(2026, 1, 1), D(2026, 12, 31), 0.5)])).worked, 1800 * 0.5),
    ("H03 fijo-discontinuo called 1 Apr - 31 Oct (214 days)",
     lambda: hours(W(contracts=[CP(D(2026, 4, 1), D(2026, 10, 31), kind=FIJO_DISCONTINUO)])).worked, 1800 * 214 / 365),
    ("H04 joined 1 Aug (153 days)", lambda: hours(W(contracts=[CP(D(2026, 8, 1), D(2026, 12, 31))])).worked, 1800 * 153 / 365),
    ("H05 50% to 100% on 1 Jul", lambda: hours(W(contracts=[CP(D(2026, 1, 1), D(2026, 6, 30), 0.5),
                                                            CP(D(2026, 7, 1), D(2026, 12, 31))])).worked,
     1800 * (0.5 * 181 + 184) / 365),
    ("H06 recorded hours replace contracted", lambda: hours(W(), [rec("w", m, 160) for m in range(1, 13)]).worked, 12 * 160),
    ("H07 recorded Jan-Jun, contracted Jul-Dec",
     lambda: hours(W(), [rec("w", m, 140) for m in range(1, 7)]).worked, 6 * 140 + 1800 * 184 / 365),
    ("H08 left on 15 Mar (74 days)", lambda: hours(W(contracts=[CP(D(2020, 1, 1), D(2026, 3, 15))])).worked, 1800 * 74 / 365),
    ("H09 fijo-discontinuo, two calls at 75%", lambda: hours(W(contracts=[
        CP(D(2026, 3, 1), D(2026, 5, 31), 0.75, FIJO_DISCONTINUO),
        CP(D(2026, 7, 1), D(2026, 9, 30), 0.75, FIJO_DISCONTINUO)])).worked, 1800 * 0.75 * (92 + 92) / 365),
    ("H10 night share over recorded months only (x100)",
     lambda: 100 * hours(W(), [rec("w", m, 150, 30) for m in range(1, 7)]).night_share, 100 * 180 / 900),
    ("H11 day-weighted part-time share (x100)", lambda: 100 * hours(W(contracts=[
        CP(D(2026, 1, 1), D(2026, 6, 30), 0.5), CP(D(2026, 7, 1), D(2026, 12, 31))])).avg_parttime, 100 * 274.5 / 365),
    ("H12 inactive fijo-discontinuo month with no line counts 0",
     lambda: hours(W(contracts=[CP(D(2026, 7, 1), D(2026, 7, 31), kind=FIJO_DISCONTINUO)]), [rec("w", 7, 170)]).worked, 170.0),
    # ---- attributing pay to the year
    ("P13 monthly line paid in the year", lambda: attributed_amount(PayLine("w", Y, 3, BASE, 1234.5), W(), Y), 1234.5),
    ("P14 line paid in the previous year", lambda: attributed_amount(PayLine("w", 2025, 12, BASE, 900.0), W(), Y), 0.0),
    ("P15 summer paga Jul-Jun, active all window", lambda: attributed_amount(SUMMER, W(), Y), 1000 * 181 / 365),
    ("P16 summer paga, hired 1 Jan 2026", lambda: attributed_amount(SUMMER, W(contracts=[CP(D(2026, 1, 1), D(2026, 12, 31))]), Y), 1000.0),
    ("P17 profit share paid Mar 2027 for 2026", lambda: attributed_amount(
        PayLine("w", 2027, 3, EXTRA_PAY, 1000.0, D(2026, 1, 1), D(2026, 12, 31)), W(), Y), 1000.0),
    ("P18 same profit share seen from 2027", lambda: attributed_amount(
        PayLine("w", 2027, 3, EXTRA_PAY, 1000.0, D(2026, 1, 1), D(2026, 12, 31)), W(), 2027), 0.0),
    ("P19 Christmas paga of a fijo-discontinuo (Apr-Oct)", lambda: attributed_amount(
        PayLine("w", Y, 10, EXTRA_PAY, 600.0, D(2026, 1, 1), D(2026, 12, 31)),
        W(contracts=[CP(D(2026, 4, 1), D(2026, 10, 31), kind=FIJO_DISCONTINUO)]), Y), 600.0),
    ("P20 window with no contract data: calendar days", lambda: attributed_amount(SUMMER, W(contracts=[]), Y), 1000 * 181 / 365),
    # ---- hourly register
    ("R21 hourly pay, part-time 50%", lambda: build_worker_years(
        [W(contracts=[CP(D(2026, 1, 1), D(2026, 12, 31), 0.5)])], [PayLine("w", Y, 6, BASE, 9000.0)], [], Y, FT)[0][0].hourly,
     9000 / 900),
    ("R22 annual FTE of that worker", lambda: build_worker_years(
        [W(contracts=[CP(D(2026, 1, 1), D(2026, 12, 31), 0.5)])], [PayLine("w", Y, 6, BASE, 9000.0)], [], Y, FT)[0][0].annual_fte,
     10 * 1800),
    ("R23 hourly night plus", lambda: build_worker_years(
        [W(contracts=[CP(D(2026, 1, 1), D(2026, 12, 31), 0.5)])],
        [PayLine("w", Y, 6, BASE, 9000.0), PayLine("w", Y, 6, NIGHT, 450.0)], [], Y, FT)[0][0].hourly_concept(NIGHT), 450 / 900),
    ("R24 annual gap, full-timer vs fijo-discontinuo at the same rate", lambda: next(
        r.mean_gap for r in build_register(build_worker_years(
            [W("m", "M"), W("f", "F", contracts=[CP(D(2026, 4, 1), D(2026, 10, 31), kind=FIJO_DISCONTINUO)])],
            [PayLine("m", Y, 6, BASE, 18000.0), PayLine("f", Y, 6, BASE, 10 * 1800 * 214 / 365)], [], Y, FT)[0], min_n=1)
        if r.group == "G" and r.concept == "total" and r.measure == "annual"), (18000 - 10 * 1800 * 214 / 365) / 18000 * 100),
    ("R25 hourly gap, same two workers", lambda: next(
        r.mean_gap for r in build_register(build_worker_years(
            [W("m", "M"), W("f", "F", contracts=[CP(D(2026, 4, 1), D(2026, 10, 31), kind=FIJO_DISCONTINUO)])],
            [PayLine("m", Y, 6, BASE, 18000.0), PayLine("f", Y, 6, BASE, 10 * 1800 * 214 / 365)], [], Y, FT)[0], min_n=1)
        if r.group == "G" and r.concept == "total" and r.measure == "hourly"), 0.0),
    # ---- indicators (art. 11.1)
    ("I26 a) mean gap", lambda: IND["a_mean_gap"], (80 / 6 - 68 / 6) / (80 / 6) * 100),
    ("I27 c) median gap", lambda: IND["c_median_gap"], (12.5 - 11.5) / 12.5 * 100),
    ("I28 b) mean gap in supplements", lambda: IND["b_mean_gap_supplements"], (7 / 6 - 4 / 6) / (7 / 6) * 100),
    ("I29 d) median gap in supplements", lambda: IND["d_median_gap_supplements"], (1 - 0.5) / 1 * 100),
    ("I30 e) men receiving a supplement", lambda: share("any", "men"), 5 / 6 * 100),
    ("I31 e) women receiving a supplement", lambda: share("any", "women"), 3 / 6 * 100),
    ("I32 f) women in Q1", lambda: quartile_women(1), 2 / 3 * 100),
    ("I33 f) women in Q2", lambda: quartile_women(2), 1 / 3 * 100),
    ("I34 f) women in Q3 (ties broken by id)", lambda: quartile_women(3), 2 / 3 * 100),
    ("I35 f) women in Q4", lambda: quartile_women(4), 1 / 3 * 100),
    ("I36 g) base-pay gap in the group", lambda: IND["g_by_group"][0]["base_mean_gap"], (73 / 6 - 64 / 6) / (73 / 6) * 100),
    ("I37 negative gap when women earn more", lambda: compute(small_company(
        men=[(10, 0)] * 5, women=[(11, 0)] * 5))["a_mean_gap"], (10 - 11) / 10 * 100),
    # ---- decomposition and decision rule
    ("D38 noise-free unexplained gap", lambda: EXACT.unexplained_pct, (1 - math.exp(-0.05)) * 100),
    ("D39 noise-free night-hours contribution (log points x100)", lambda: 100 * EXACT.explained_log["Night hours"],
     100 * 0.2 * ((0.1 + 0.2 + 0.3 + 0.4 + 0.5 + 0.3) / 6 - (0.0 + 0.1 + 0.2 + 0.1 + 0.0 + 0.2) / 6)),
    ("D40 verdict codes match the rule in 4 of 4 cases", lambda: sum(a == b for a, b in zip(
        [verdict(6, 5.5, 7, 6), verdict(6, 4, 8, 6), verdict(3, 1, 5.5, 4), verdict(1, -1, 3, 7)],
        ["correct", "likely", "review", "justified"])), 4),
]


class GoldenCases(unittest.TestCase):
    def test_there_are_40(self):
        self.assertEqual(len(GOLDEN), 40)

    def test_golden(self):
        for name, fn, expected in GOLDEN:
            with self.subTest(name):
                self.assertAlmostEqual(fn(), expected, delta=0.01, msg=name)


if __name__ == "__main__":
    unittest.main()

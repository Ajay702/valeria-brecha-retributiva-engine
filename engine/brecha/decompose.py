"""Explained vs unexplained gap per equal-value group (the 5% justification of art. 28.3 ET).

Model (one regression per company, men and women pooled):

    ln(hourly_i) = a_g + d_g * female_i + sum_k b_k * x_ik + level_i + e_i

  * a_g   intercept per equal-value group g
  * d_g   group-specific female coefficient: the unexplained part in group g
  * x_ik  lawful factors shared company-wide (convenio rules apply to everyone): seniority,
          share of night hours, share of holiday hours, share of overtime, part-time depth,
          fijo-discontinuo and temporary contract
  * level convenio level inside the group (dummies)
  * site  work centre (dummies): multi-site groups apply different provincial convenios

This is the pooled twofold Oaxaca-Blinder decomposition with a group indicator (Fortin 2008,
Jann 2008), done per group. Because the model has an intercept and a female dummy per group,
OLS residuals average zero in each group x sex cell, so for every group exactly:

    mean ln(men) - mean ln(women) = sum_k b_k (xbar_men_k - xbar_women_k)  +  (-d_g)
            raw gap               =            explained                  +  unexplained

Men are the reference: gaps are expressed as a share of men's pay. Sharing the factor returns
across groups is what makes small hospitality groups testable at all; the price is that a factor
paid differently in one group is absorbed into that group's unexplained part (SPEC.md, limits).

Confidence intervals: stratified pairs bootstrap (resample workers within each group x sex cell,
refit the whole model) gives a standard error; the 95% interval is estimate +- 1.96 x SE x
CI_INFLATION. On synthetic companies the plain bootstrap SE came out about 10% too small
(z-scores with sd ~1.1), so the factor is calibrated on a separate set of companies (seeds
1-120, `python -m brecha.cli calibrate`) that the benchmark never uses (seeds 1000+).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Optional

from .linalg import cholesky_solve, packed_outer, unpack
from .model import FIJO_DISCONTINUO, TEMPORAL
from .register import WorkerYear

CI_INFLATION = 1.14  # from `python -m brecha.cli calibrate`, see module docstring

FACTORS = [
    ("seniority", "Seniority", lambda r: r.seniority_years / 10.0),
    ("night", "Night hours", lambda r: r.hours.night_share),
    ("holiday", "Holiday hours", lambda r: r.hours.holiday_share),
    ("overtime", "Overtime", lambda r: r.hours.overtime_share),
    ("parttime", "Contract type", lambda r: 1.0 - r.hours.avg_parttime),
    ("fijo_discontinuo", "Contract type", lambda r: 1.0 if r.kind == FIJO_DISCONTINUO else 0.0),
    ("temporal", "Contract type", lambda r: 1.0 if r.kind == TEMPORAL else 0.0),
]
LEVEL_FAMILY = "Convenio level"
SITE_FAMILY = "Site convenio"
FAMILIES = ["Seniority", "Night hours", "Holiday hours", "Overtime", "Contract type", LEVEL_FAMILY, SITE_FAMILY]


def to_pct(log_gap: float) -> float:
    """Log gap (men minus women) as a percentage of men's pay."""
    return (1.0 - math.exp(-log_gap)) * 100.0


@dataclass
class GroupDecomposition:
    group: str
    n_men: int
    n_women: int
    testable: bool
    raw_log: float = 0.0
    explained_log: dict[str, float] = field(default_factory=dict)  # family -> log points
    unexplained_log: float = 0.0
    ci_log: Optional[tuple[float, float]] = None
    se_log: Optional[float] = None

    @property
    def raw_pct(self) -> float:
        return to_pct(self.raw_log)

    @property
    def unexplained_pct(self) -> float:
        return to_pct(self.unexplained_log)

    @property
    def ci_pct(self) -> Optional[tuple[float, float]]:
        return None if self.ci_log is None else (to_pct(self.ci_log[0]), to_pct(self.ci_log[1]))

    def explained_pct(self) -> dict[str, float]:
        """Factor contributions in percentage points of men's pay, scaled so that they and the
        unexplained part add up to the raw gap."""
        explained_total_pct = self.raw_pct - self.unexplained_pct
        total_log = sum(self.explained_log.values())
        if abs(total_log) < 1e-9:
            return {k: 0.0 for k in self.explained_log}
        return {k: v / total_log * explained_total_pct for k, v in self.explained_log.items()}


class Design:
    """Builds the design matrix once; fits it on the full sample or a bootstrap draw."""

    def __init__(self, records: list[WorkerYear], min_n: int = 5):
        self.records = [r for r in records if r.hourly > 0]
        self.groups = sorted({r.group for r in self.records})
        self.levels: dict[str, list[str]] = {}
        for g in self.groups:
            self.levels[g] = sorted({r.level for r in self.records if r.group == g})
        cols: list[tuple[str, str]] = []  # (kind, key)
        for g in self.groups:
            cols.append(("intercept", g))
        for g in self.groups:
            cols.append(("female", g))
        for g in self.groups:
            for lv in self.levels[g][1:]:
                cols.append(("level", f"{g}\u0000{lv}"))
        self.sites = sorted({r.site for r in self.records})
        for site in self.sites[1:]:  # work-centre dummies: the provincial convenio tables differ
            cols.append(("site", site))
        for key, _, _ in FACTORS:
            cols.append(("factor", key))
        self.cols = cols
        self.p = len(cols)
        self.idx = {c: i for i, c in enumerate(cols)}
        self.x = [self._row(r) for r in self.records]
        self.y = [math.log(r.hourly) for r in self.records]
        self.packed = [packed_outer(x) for x in self.x]
        self.xy = [tuple(v * yi for v in x) for x, yi in zip(self.x, self.y)]
        self.cells: dict[tuple[str, str], list[int]] = {}
        for i, r in enumerate(self.records):
            self.cells.setdefault((r.group, r.sex), []).append(i)
        self.min_n = min_n

    def _row(self, r: WorkerYear) -> list[float]:
        x = [0.0] * len(self.cols)
        x[self.idx[("intercept", r.group)]] = 1.0
        if r.sex == "F":
            x[self.idx[("female", r.group)]] = 1.0
        key = ("level", f"{r.group}\u0000{r.level}")
        if key in self.idx:
            x[self.idx[key]] = 1.0
        if ("site", r.site) in self.idx:
            x[self.idx[("site", r.site)]] = 1.0
        for k, _, fn in FACTORS:
            x[self.idx[("factor", k)]] = fn(r)
        return x

    def fit(self, sample: Optional[list[int]] = None) -> list[float]:
        rows = range(len(self.x)) if sample is None else sample
        packed = [sum(t) for t in zip(*(self.packed[i] for i in rows))]
        xty = [sum(t) for t in zip(*(self.xy[i] for i in rows))]
        return cholesky_solve(unpack(packed, self.p), xty)

    def testable(self, g: str) -> bool:
        return (len(self.cells.get((g, "M"), [])) >= self.min_n
                and len(self.cells.get((g, "F"), [])) >= self.min_n)

    def decompose_group(self, g: str, beta: list[float]) -> GroupDecomposition:
        men = self.cells.get((g, "M"), [])
        women = self.cells.get((g, "F"), [])
        d = GroupDecomposition(g, len(men), len(women), self.testable(g))
        if not d.testable:
            return d
        mean_y = lambda ix: sum(self.y[i] for i in ix) / len(ix)  # noqa: E731
        mean_x = lambda ix, j: sum(self.x[i][j] for i in ix) / len(ix)  # noqa: E731
        d.raw_log = mean_y(men) - mean_y(women)
        d.unexplained_log = -beta[self.idx[("female", g)]]
        contrib: dict[str, float] = {f: 0.0 for f in FAMILIES}
        for (kind, key), j in self.idx.items():
            if kind == "factor":
                family = next(lbl for k, lbl, _ in FACTORS if k == key)
            elif kind == "level" and key.startswith(g + "\u0000"):
                family = LEVEL_FAMILY
            elif kind == "site":
                family = SITE_FAMILY
            else:
                continue
            contrib[family] += beta[j] * (mean_x(men, j) - mean_x(women, j))
        d.explained_log = contrib
        return d


def decompose(records: list[WorkerYear], min_n: int = 5, bootstrap: int = 200, seed: int = 7,
              z: float = 1.96, inflation: float | None = None) -> dict[str, GroupDecomposition]:
    infl = CI_INFLATION if inflation is None else inflation
    design = Design(records, min_n=min_n)
    beta = design.fit()
    result = {g: design.decompose_group(g, beta) for g in design.groups}
    testable = [g for g in design.groups if result[g].testable]
    if bootstrap and testable:
        rng = random.Random(seed)
        draws: dict[str, list[float]] = {g: [] for g in testable}
        cells = list(design.cells.values())
        fidx = {g: design.idx[("female", g)] for g in testable}
        for _ in range(bootstrap):
            sample: list[int] = []
            for ix in cells:
                sample.extend(rng.choice(ix) for _ in range(len(ix)))
            b = design.fit(sample)
            for g in testable:
                draws[g].append(-b[fidx[g]])
        for g in testable:
            xs = draws[g]
            m = sum(xs) / len(xs)
            se = math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))
            u = result[g].unexplained_log
            result[g].ci_log = (u - z * infl * se, u + z * infl * se)
            result[g].se_log = se
    return result


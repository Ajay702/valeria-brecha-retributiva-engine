"""One call from payroll data to the four outputs: register, indicators, 5% table, flag list."""

from __future__ import annotations

from dataclasses import dataclass

from . import baselines, indicators
from .decompose import GroupDecomposition, decompose
from .justify import draft
from .model import HoursLine, PayLine, Worker
from .register import RegisterRow, WorkerYear, build_register, build_worker_years
from .verdict import Verdict, decide, rank


@dataclass
class Analysis:
    year: int
    records: list[WorkerYear]
    warnings: list[str]
    register: list[RegisterRow]
    indicators: dict
    decomposition: dict[str, GroupDecomposition]
    raw_hourly: dict[str, float | None]
    naive_monthly: dict[str, float | None]
    verdicts: list[Verdict]  # ranked
    drafts: dict[str, str]


def analyse(workers: list[Worker], pay_lines: list[PayLine], hours_lines: list[HoursLine], year: int,
            ft_annual_hours: float, min_n: int = 5, bootstrap: int = 200, seed: int = 7,
            with_register: bool = True, inflation: float | None = None) -> Analysis:
    records, warnings = build_worker_years(workers, pay_lines, hours_lines, year, ft_annual_hours)
    reg = build_register(records, min_n=min_n) if with_register else []
    ind = indicators.compute(records, min_n=min_n)
    dec = decompose(records, min_n=min_n, bootstrap=bootstrap, seed=seed, inflation=inflation)
    raw = baselines.raw_hourly_gaps(records, min_n=min_n)
    naive = baselines.naive_monthly_gaps(workers, pay_lines, year, min_n=min_n)
    verdicts = [decide(dec[g], raw.get(g)) for g in sorted(dec)]
    drafts = {v.group: draft(dec[v.group], v, raw.get(v.group), year) for v in verdicts}
    return Analysis(year, records, warnings, reg, ind, dec, raw, naive, rank(verdicts), drafts)

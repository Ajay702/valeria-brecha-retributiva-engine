"""Pay attribution and the RD 902/2020 art. 5 register (annual and per hour worked).

Pay is attributed to the reference year on an accrual basis: a line without an accrual window
belongs to the month it was paid in; a line with one (pagas extra, finiquito pro-rata, a profit
share paid the next spring) is split by the worker's active contract days inside the window.
This keeps numerator and denominator on the same period, which the hourly figure needs.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Optional

from .hours import YearHours, active_days, overlap_days, year_hours
from .model import CONCEPTS, FIJO_DISCONTINUO, SUPPLEMENTS, TEMPORAL, HoursLine, PayLine, Worker


def attributed_amount(line: PayLine, worker: Worker, year: int) -> float:
    """Share of a payroll line that belongs to the reference year."""
    if line.accrual_start is None or line.accrual_end is None:
        return line.amount if line.year == year else 0.0
    ys, ye = date(year, 1, 1), date(year, 12, 31)
    window_active = active_days(worker.contracts, line.accrual_start, line.accrual_end)
    if window_active == 0:
        # No contract data covers the window: fall back to calendar days.
        total = (line.accrual_end - line.accrual_start).days + 1
        inside = overlap_days(line.accrual_start, line.accrual_end, ys, ye)
        return line.amount * inside / total if total else 0.0
    s, e = max(line.accrual_start, ys), min(line.accrual_end, ye)
    inside = active_days(worker.contracts, s, e) if e >= s else 0
    return line.amount * inside / window_active


@dataclass
class WorkerYear:
    """One worker's reference-year record: what the register, indicators and decomposition use."""

    id: str
    sex: str
    group: str
    level: str
    site: str
    pay: dict[str, float]  # concept -> amount attributed to the year
    hours: YearHours
    seniority_years: float
    kind: str  # dominant contract type in the year
    ft_annual_hours: float

    @property
    def total(self) -> float:
        return sum(self.pay.values())

    @property
    def supplements(self) -> float:
        return sum(self.pay.get(c, 0.0) for c in SUPPLEMENTS)

    @property
    def hourly(self) -> float:
        return self.total / self.hours.worked if self.hours.worked > 0 else 0.0

    def hourly_concept(self, concept: str) -> float:
        return self.pay.get(concept, 0.0) / self.hours.worked if self.hours.worked > 0 else 0.0

    @property
    def hourly_supplements(self) -> float:
        return self.supplements / self.hours.worked if self.hours.worked > 0 else 0.0

    @property
    def annual_fte(self) -> float:
        """Annual pay normalised to a full-time, full-year worker (equiparación)."""
        return self.hourly * self.ft_annual_hours


def build_worker_years(
    workers: Iterable[Worker],
    pay_lines: Iterable[PayLine],
    hours_lines: Iterable[HoursLine],
    year: int,
    ft_annual_hours: float,
) -> tuple[list[WorkerYear], list[str]]:
    """Returns the records for workers with hours in the year, plus a list of warnings."""
    workers = list(workers)
    pay_by: dict[str, list[PayLine]] = {}
    for ln in pay_lines:
        pay_by.setdefault(ln.worker_id, []).append(ln)
    hours_by: dict[str, list[HoursLine]] = {}
    for ln in hours_lines:
        hours_by.setdefault(ln.worker_id, []).append(ln)
    out: list[WorkerYear] = []
    warnings: list[str] = []
    ye = date(year, 12, 31)
    for w in workers:
        hy = year_hours(w, hours_by.get(w.id, []), year, ft_annual_hours)
        pay = {c: 0.0 for c in CONCEPTS}
        for ln in pay_by.get(w.id, []):
            pay[ln.concept] = pay.get(ln.concept, 0.0) + attributed_amount(ln, w, year)
        if hy.worked <= 0:
            if any(v > 0 for v in pay.values()):
                warnings.append(f"{w.id}: pay attributed to {year} but no hours; left out of hourly figures")
            continue
        # Dominant contract type by active days in the year.
        kinds: dict[str, int] = {}
        for c in w.contracts:
            kinds[c.kind] = kinds.get(c.kind, 0) + overlap_days(c.start, c.end, date(year, 1, 1), ye)
        kind = max(kinds, key=lambda k: kinds[k]) if kinds else "indefinido"
        last_day = min(ye, max((c.end for c in w.contracts), default=ye))
        seniority = max(0.0, (last_day - w.hired).days / 365.25)
        out.append(WorkerYear(w.id, w.sex, w.group, w.level, w.site, pay, hy, seniority, kind, ft_annual_hours))
    return out, warnings


# ---------------------------------------------------------------------------------------------
# Register tables
# ---------------------------------------------------------------------------------------------


def mean(xs: list[float]) -> Optional[float]:
    return sum(xs) / len(xs) if xs else None


def median(xs: list[float]) -> Optional[float]:
    return statistics.median(xs) if xs else None


def gap_pct(men: Optional[float], women: Optional[float]) -> Optional[float]:
    """(men - women) / men x 100, the convention of RD 902/2020 and Directive (EU) 2023/970."""
    if men is None or women is None or men == 0:
        return None
    return (men - women) / men * 100.0


@dataclass
class Cell:
    n: int
    mean: Optional[float]
    median: Optional[float]
    suppressed: bool = False


def _cell(values: list[float], min_n: int) -> Cell:
    if len(values) < min_n:
        return Cell(len(values), None, None, suppressed=True)
    return Cell(len(values), mean(values), median(values))


MEASURES = {
    "annual": lambda r, c: r.pay.get(c, 0.0) if c else r.total,
    "hourly": lambda r, c: r.hourly_concept(c) if c else r.hourly,
    "annual_fte": lambda r, c: (r.hourly_concept(c) if c else r.hourly) * r.ft_annual_hours,
}


@dataclass
class RegisterRow:
    group: str
    concept: str  # "total" or a concept key
    measure: str  # annual | hourly | annual_fte
    men: Cell
    women: Cell
    mean_gap: Optional[float] = None
    median_gap: Optional[float] = None
    extra: dict = field(default_factory=dict)


def build_register(records: list[WorkerYear], min_n: int = 5, by: str = "group") -> list[RegisterRow]:
    """Mean and median by sex for every group x concept x measure (art. 5.2 RD 902/2020)."""
    groups: dict[str, list[WorkerYear]] = {"All workers": list(records)}
    for r in records:
        groups.setdefault(getattr(r, by), []).append(r)
    rows: list[RegisterRow] = []
    for g, rs in groups.items():
        for measure, fn in MEASURES.items():
            for concept in ("total",) + CONCEPTS:
                key = None if concept == "total" else concept
                men = _cell([fn(r, key) for r in rs if r.sex == "M"], min_n)
                women = _cell([fn(r, key) for r in rs if r.sex == "F"], min_n)
                row = RegisterRow(g, concept, measure, men, women)
                if not (men.suppressed or women.suppressed):
                    row.mean_gap = gap_pct(men.mean, women.mean)
                    row.median_gap = gap_pct(men.median, women.median)
                rows.append(row)
    return rows


def round_or_none(x: Optional[float], nd: int = 2) -> Optional[float]:
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    return round(x, nd)


def kind_label(kind: str) -> str:
    return {FIJO_DISCONTINUO: "Fijo-discontinuo", TEMPORAL: "Temporary"}.get(kind, "Permanent")

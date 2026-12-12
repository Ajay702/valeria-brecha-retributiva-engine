"""Hours actually worked in the reference year: the denominator of every hourly figure.

Rules (see SPEC.md section 2):
  * A month with a time-recording line uses the recorded hours (ordinary + overtime).
  * A month without one falls back to contracted hours: active contract days x the daily
    full-time convenio hours x the part-time share. The fallback is reported per worker so the
    register can show how much of the denominator is estimated.
  * Days outside every contract period count zero: partial-year joiners and leavers, and the
    inactive weeks of fijos-discontinuos between calls.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

from .model import ContractPeriod, HoursLine, Worker


def days_in_year(year: int) -> int:
    return 366 if calendar.isleap(year) else 365


def month_bounds(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def overlap_days(a_start: date, a_end: date, b_start: date, b_end: date) -> int:
    start = max(a_start, b_start)
    end = min(a_end, b_end)
    return (end - start).days + 1 if end >= start else 0


def active_days(contracts: Iterable[ContractPeriod], start: date, end: date) -> int:
    return sum(overlap_days(c.start, c.end, start, end) for c in contracts)


def contracted_hours(contracts: Iterable[ContractPeriod], start: date, end: date, ft_annual_hours: float) -> float:
    """Contracted hours between start and end (inclusive). A day is worth ft_annual / days in
    its own calendar year, so ranges that cross a year end stay exact."""
    total = 0.0
    for c in contracts:
        s = max(c.start, start)
        e = min(c.end, end)
        while s <= e:
            year_end = min(e, date(s.year, 12, 31))
            n = (year_end - s).days + 1
            total += n * c.parttime * ft_annual_hours / days_in_year(s.year)
            s = year_end + timedelta(days=1)
    return total


@dataclass
class YearHours:
    worked: float  # hours actually worked (denominator)
    contracted: float  # contracted hours in the year
    night: float
    holiday: float
    overtime: float
    active_days: int
    recorded_months: int  # months taken from the time-recording system
    estimated_months: int  # active months that fell back to contracted hours
    avg_parttime: float  # day-weighted part-time share over active days
    recorded: float = 0.0  # hours in months that came from time recording

    # Shares of night / holiday / overtime hours are taken over recorded months only. A month
    # without time recording has no split, so dividing by all hours would understate the
    # shares of workers with gaps in their records and bias the decomposition.
    @property
    def night_share(self) -> float:
        return self.night / self.recorded if self.recorded else 0.0

    @property
    def holiday_share(self) -> float:
        return self.holiday / self.recorded if self.recorded else 0.0

    @property
    def overtime_share(self) -> float:
        return self.overtime / self.recorded if self.recorded else 0.0


def year_hours(worker: Worker, lines: Iterable[HoursLine], year: int, ft_annual_hours: float) -> YearHours:
    by_month: dict[int, HoursLine] = {}
    for ln in lines:
        if ln.year == year and ln.worker_id == worker.id:
            prev = by_month.get(ln.month)
            if prev is None:
                by_month[ln.month] = ln
            else:  # two lines in one month (e.g. a correction): add them up
                by_month[ln.month] = HoursLine(ln.worker_id, year, ln.month, prev.recorded + ln.recorded,
                                               prev.night + ln.night, prev.holiday + ln.holiday,
                                               prev.overtime + ln.overtime)
    worked = contracted = night = holiday = overtime = recorded = 0.0
    recorded_m = estimated_m = 0
    for m in range(1, 13):
        ms, me = month_bounds(year, m)
        c = contracted_hours(worker.contracts, ms, me, ft_annual_hours)
        contracted += c
        ln = by_month.get(m)
        if ln is not None:
            worked += ln.recorded
            recorded += ln.recorded
            night += ln.night
            holiday += ln.holiday
            overtime += ln.overtime
            recorded_m += 1
        elif c > 0:
            worked += c
            estimated_m += 1
    ys, ye = date(year, 1, 1), date(year, 12, 31)
    days = active_days(worker.contracts, ys, ye)
    pt_days = sum(overlap_days(c.start, c.end, ys, ye) * c.parttime for c in worker.contracts)
    return YearHours(
        worked=worked,
        contracted=contracted,
        night=night,
        holiday=holiday,
        overtime=overtime,
        active_days=days,
        recorded_months=recorded_m,
        estimated_months=estimated_m,
        avg_parttime=(pt_days / days) if days else 0.0,
        recorded=recorded,
    )

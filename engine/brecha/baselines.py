"""The methods we compare against.

A  "Excel register": mean monthly gross pay per group (cash paid in the year divided by the
   months with a payslip), raw gap between men and women, flag at >= 5%. This is how most
   registers are rebuilt by hand from payslip exports.
B  "Raw hourly gap": the correct hourly register (this engine's denominator) but no
   decomposition: flag every group whose raw mean hourly gap is >= 5%.
"""

from __future__ import annotations

from typing import Iterable, Optional

from .model import PayLine, Worker
from .register import WorkerYear, gap_pct, mean


def monthly_pay(workers: Iterable[Worker], pay_lines: Iterable[PayLine], year: int) -> dict[str, float]:
    totals: dict[str, float] = {}
    months: dict[str, set[int]] = {}
    for ln in pay_lines:
        if ln.year != year:
            continue
        totals[ln.worker_id] = totals.get(ln.worker_id, 0.0) + ln.amount
        months.setdefault(ln.worker_id, set()).add(ln.month)
    return {w.id: totals[w.id] / len(months[w.id]) for w in workers if w.id in totals}


def naive_monthly_gaps(workers: list[Worker], pay_lines: list[PayLine], year: int, min_n: int = 5) -> dict[str, Optional[float]]:
    mp = monthly_pay(workers, pay_lines, year)
    out: dict[str, Optional[float]] = {}
    for g in sorted({w.group for w in workers}):
        men = [mp[w.id] for w in workers if w.group == g and w.sex == "M" and w.id in mp]
        women = [mp[w.id] for w in workers if w.group == g and w.sex == "F" and w.id in mp]
        out[g] = gap_pct(mean(men), mean(women)) if len(men) >= min_n and len(women) >= min_n else None
    return out


def raw_hourly_gaps(records: list[WorkerYear], min_n: int = 5) -> dict[str, Optional[float]]:
    out: dict[str, Optional[float]] = {}
    for g in sorted({r.group for r in records}):
        men = [r.hourly for r in records if r.group == g and r.sex == "M"]
        women = [r.hourly for r in records if r.group == g and r.sex == "F"]
        out[g] = gap_pct(mean(men), mean(women)) if len(men) >= min_n and len(women) >= min_n else None
    return out

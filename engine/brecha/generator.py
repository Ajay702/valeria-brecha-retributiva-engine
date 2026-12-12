"""Synthetic multi-site hospitality companies with planted, labelled pay gaps.

Pay rules follow the structure of public hospitality convenios (built from their published
shape, not copied tables): an annual base rate per hour by level and provincial convenio, paid
in 12 monthly payments plus two pagas extra (summer: accrues July-June, paid in June;
Christmas: accrues January-December, paid in December; leavers get both pro-rata in their last
month), seniority at 4% of base per trienio, a night plus of 25% of base per night hour, a
holiday plus of 75% of base per holiday hour, overtime at 125%, and a personal plus (mejora
voluntaria) set by the employer.

Planted gap: in a group with planted gap g, each woman's ordinary pay (base + seniority +
personal plus) is (1 - g) times what a man with the same characteristics gets; it is taken out
of the personal plus, which is where unjustified gaps usually live (the convenio floor cannot
be undercut). Confounders correlated with sex (night and holiday hours, part-time, fijos-
discontinuos, seniority, level and site mix) are drawn per group, in either direction.

Ground truth per group is exact, not assumed: for every woman we also compute her pay with
g = 0 and the same random draws, push both through the same hourly pipeline, and average the
log difference. truth_pct = (1 - exp(-mean)) x 100, the same units the engine estimates in.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from .hours import contracted_hours, month_bounds
from .model import (BASE, EXTRA_PAY, FIJO_DISCONTINUO, HOLIDAY, INDEFINIDO, NIGHT, OVERTIME, PERSONAL,
                    SENIORITY, TEMPORAL, ContractPeriod, HoursLine, PayLine, Worker)

YEAR = 2026
FT_ANNUAL_HOURS = 1792.0  # full-time annual hours, typical of hospitality convenios

# Equal-value groups with two convenio levels each: (level, annual base pay per hour in EUR).
GROUPS: dict[str, list[tuple[str, float]]] = {
    "Sala y bar": [("Camarero/a", 10.90), ("Jefe/a de rango", 12.30)],
    "Cocina": [("Ayudante de cocina", 10.70), ("Cocinero/a", 12.20)],
    "Pisos y limpieza": [("Camarero/a de pisos", 10.70), ("Gobernante/a", 12.00)],
    "Recepción": [("Recepcionista", 11.60), ("Jefe/a de recepción", 14.10)],
    "Servicios técnicos": [("Ayudante de mantenimiento", 10.90), ("Técnico/a de mantenimiento", 12.70)],
    "Gestión y mandos": [("Coordinador/a", 15.40), ("Director/a de centro", 19.80)],
}
DEFAULT_FEMALE_SHARE = {
    "Sala y bar": 0.55, "Cocina": 0.35, "Pisos y limpieza": 0.88,
    "Recepción": 0.65, "Servicios técnicos": 0.10, "Gestión y mandos": 0.42,
}
# Provincial convenio multiplier per site.
SITES = {"Barcelona": 1.00, "Sitges": 1.00, "Palma": 1.06, "Madrid": 0.96}

NIGHT_RATE = 0.25
HOLIDAY_RATE = 0.75
OVERTIME_RATE = 1.25
TRIENIO_RATE = 0.04


@dataclass
class SexProfile:
    night: float = 0.05  # mean share of ordinary hours at night
    holiday: float = 0.05
    parttime_prob: float = 0.2
    fd_prob: float = 0.1  # fijo-discontinuo
    seniority: float = 4.0  # mean years
    senior_level_prob: float = 0.2
    site_weights: tuple[float, ...] = (1.0, 1.0, 1.0, 1.0)


@dataclass
class GroupSpec:
    name: str
    size: int
    female_share: float
    planted_gap: float  # fraction, e.g. 0.06
    men: SexProfile = field(default_factory=SexProfile)
    women: SexProfile = field(default_factory=SexProfile)


@dataclass
class Company:
    name: str
    year: int
    workers: list[Worker]
    pay_lines: list[PayLine]
    hours_lines: list[HoursLine]
    specs: list[GroupSpec]
    sites: list[str]
    cf_extra: dict[str, float]  # woman id -> extra pay she would get with no planted gap
    ft_annual_hours: float = FT_ANNUAL_HOURS


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def _contracts(rng: random.Random, prof: SexProfile, year: int) -> tuple[date, list[ContractPeriod], str, float]:
    """Hire date, contract periods (from hire, or 1 Jan of the previous year if earlier),
    kind and part-time share."""
    parttime = rng.choice((0.5, 0.625, 0.75)) if rng.random() < prof.parttime_prob else 1.0
    year_end = date(year, 12, 31)
    u = rng.random()
    if u < prof.fd_prob:
        kind = FIJO_DISCONTINUO
        seniority = rng.expovariate(1.0 / max(prof.seniority, 0.5))
        hired = year_end - timedelta(days=int(seniority * 365.25))
        start_m, end_m = rng.choice((3, 4, 5)), rng.choice((9, 10, 11))
        periods = []
        for y in (year - 1, year):
            s = max(date(y, start_m, 1), hired)
            e = month_bounds(y, end_m)[1]
            if e >= s:
                periods.append(ContractPeriod(s, e, kind, parttime))
        if not periods:  # hired after this year's season ended: give a short call in December
            periods.append(ContractPeriod(max(hired, date(year, 12, 1)), year_end, kind, parttime))
        return hired, periods, kind, parttime
    if u < prof.fd_prob + 0.14:
        kind = TEMPORAL
        start = date(year, rng.randint(1, 10), 1)
        months = rng.randint(2, 8)
        end_m = min(12, start.month + months - 1)
        return start, [ContractPeriod(start, month_bounds(year, end_m)[1], kind, parttime)], kind, parttime
    kind = INDEFINIDO
    seniority = rng.expovariate(1.0 / max(prof.seniority, 0.5))
    hired = year_end - timedelta(days=int(seniority * 365.25))
    end = year_end
    if rng.random() < 0.12:  # leaver during the year
        end = month_bounds(year, rng.randint(1, 11))[1]
        if end < hired:
            end = year_end
    start = max(hired, date(year - 1, 1, 1))
    return hired, [ContractPeriod(start, end, kind, parttime)], kind, parttime


def _monthly_value_hours(contracts: list[ContractPeriod], y: int, m: int) -> float:
    s, e = month_bounds(y, m)
    return contracted_hours(contracts, s, e, FT_ANNUAL_HOURS)


def _simulate_worker(rng: random.Random, wid: str, sex: str, spec: GroupSpec, sites: list[str],
                     year: int, gap: float, recording_gap: float) -> tuple[Worker, list[PayLine], list[HoursLine], float]:
    prof = spec.men if sex == "M" else spec.women
    levels = GROUPS[spec.name]
    level_name, level_rate = levels[1] if rng.random() < prof.senior_level_prob else levels[0]
    weights = list(prof.site_weights[: len(sites)]) or [1.0]
    site = rng.choices(sites, weights=weights)[0]
    base_h = level_rate * SITES.get(site, 1.0)
    hired, contracts, kind, parttime = _contracts(rng, prof, year)
    worker = Worker(wid, sex, spec.name, level_name, hired, contracts, site)

    night_share = _clip(rng.gauss(prof.night, 0.04), 0.0, 0.7)
    holiday_share = _clip(rng.gauss(prof.holiday, 0.025), 0.0, 0.35)
    ot_share = rng.uniform(0.01, 0.06) if rng.random() < 0.3 else 0.0
    personal = _clip(rng.gauss(0.18, 0.05), 0.0, 0.5)
    personal_actual = personal if sex == "M" else max(0.0, (1 + personal) * (1 - gap) - 1)

    def antig_at(d: date) -> float:
        return TRIENIO_RATE * min(10, int(max(0.0, (d - hired).days / 365.25) // 3))

    pay: list[PayLine] = []
    hours: list[HoursLine] = []
    cf_extra = 0.0
    last_day = max(c.end for c in contracts)
    summer_accrued = 0.0
    christmas_accrued = 0.0
    # Summer paga accrues July of the previous year to June of this year.
    for (y, m) in [(year - 1, mm) for mm in range(7, 13)] + [(year, mm) for mm in range(1, 13)]:
        ch = _monthly_value_hours(contracts, y, m)
        if ch <= 0:
            continue
        ms, me = month_bounds(y, m)
        antig = antig_at(me)
        value = base_h * (1 + antig) * ch  # annual-rate value of the month (base + seniority)
        if (y, m) <= (year, 6):
            summer_accrued += value / 14
        if y == year:
            christmas_accrued += value / 14
        if y != year:
            continue
        pay.append(PayLine(wid, y, m, BASE, round(base_h * ch * 12 / 14, 2)))
        if antig > 0:
            pay.append(PayLine(wid, y, m, SENIORITY, round(base_h * antig * ch * 12 / 14, 2)))
        if personal_actual > 0:
            pay.append(PayLine(wid, y, m, PERSONAL, round(base_h * personal_actual * ch, 2)))
        cf_extra += base_h * (personal - personal_actual) * ch
        ordinary = ch * (1 + rng.gauss(0, 0.012))
        ot = ordinary * ot_share / (1 - ot_share) if ot_share else 0.0
        night_h = ordinary * night_share
        hol_h = ordinary * holiday_share
        if night_h > 0:
            pay.append(PayLine(wid, y, m, NIGHT, round(NIGHT_RATE * base_h * night_h, 2)))
        if hol_h > 0:
            pay.append(PayLine(wid, y, m, HOLIDAY, round(HOLIDAY_RATE * base_h * hol_h, 2)))
        if ot > 0:
            pay.append(PayLine(wid, y, m, OVERTIME, round(OVERTIME_RATE * base_h * (1 + antig) * ot, 2)))
        if rng.random() >= recording_gap:  # otherwise the month is missing from time recording
            hours.append(HoursLine(wid, y, m, round(ordinary + ot, 2), round(night_h, 2), round(hol_h, 2), round(ot, 2)))
        # Pagas: paid in June / December, or pro-rata in the leaving month.
        leaving = last_day.year == year and last_day.month == m and last_day < date(year, 12, 31)
        if (m == 6 or (leaving and m < 6)) and summer_accrued > 0:
            pay.append(PayLine(wid, y, m, EXTRA_PAY, round(summer_accrued, 2), date(year - 1, 7, 1), date(year, 6, 30)))
            summer_accrued = 0.0
        if (m == 12 or leaving) and christmas_accrued > 0:
            pay.append(PayLine(wid, y, m, EXTRA_PAY, round(christmas_accrued, 2), date(year, 1, 1), date(year, 12, 31)))
            christmas_accrued = 0.0
    return worker, pay, hours, cf_extra


def build_company(name: str, specs: list[GroupSpec], sites: list[str], seed: int, year: int = YEAR,
                  recording_gap: float = 0.06) -> Company:
    rng = random.Random(seed)
    workers: list[Worker] = []
    pay: list[PayLine] = []
    hours: list[HoursLine] = []
    cf: dict[str, float] = {}
    k = 0
    for spec in specs:
        n_f = round(spec.size * spec.female_share)
        for i in range(spec.size):
            k += 1
            sex = "F" if i < n_f else "M"
            wid = f"W{k:05d}"
            wseed = rng.randrange(1 << 30)
            w, p, h, extra = _simulate_worker(random.Random(wseed), wid, sex, spec, sites, year,
                                              spec.planted_gap if sex == "F" else 0.0, recording_gap)
            workers.append(w)
            pay.extend(p)
            hours.extend(h)
            if sex == "F":
                cf[wid] = extra
    return Company(name, year, workers, pay, hours, specs, sites, cf)


def true_gaps(company: Company, records) -> dict[str, float]:
    """Exact planted unexplained gap per group, in % of men's pay (see module docstring)."""
    acc: dict[str, list[float]] = {}
    for r in records:
        if r.sex != "F" or r.hours.worked <= 0:
            continue
        cf_total = r.total + company.cf_extra.get(r.id, 0.0)
        acc.setdefault(r.group, []).append(math.log(cf_total / r.total))
    return {g: (1 - math.exp(-sum(v) / len(v))) * 100 for g, v in acc.items()}


# ---------------------------------------------------------------------------------------------
# Random companies for the benchmark
# ---------------------------------------------------------------------------------------------

PLANTED_GRID = (0.0, 0.02, 0.04, 0.06, 0.08, 0.10)
GROUP_WEIGHTS = {"Sala y bar": 0.28, "Cocina": 0.18, "Pisos y limpieza": 0.24, "Recepción": 0.12,
                 "Servicios técnicos": 0.08, "Gestión y mandos": 0.10}


def random_company(seed: int) -> Company:
    rng = random.Random(seed)
    n = rng.randint(100, 700)
    names = sorted(GROUPS)
    chosen = sorted(rng.sample(names, rng.randint(4, 6)))
    total_w = sum(GROUP_WEIGHTS[g] for g in chosen)
    sites = rng.sample(list(SITES), rng.randint(1, 3))
    specs = []
    for g in chosen:
        size = max(12, round(n * GROUP_WEIGHTS[g] / total_w * rng.uniform(0.8, 1.2)))
        fshare = _clip(DEFAULT_FEMALE_SHARE[g] + rng.uniform(-0.15, 0.15), 0.05, 0.95)

        def pair(base: float, spread: float, lo: float, hi: float) -> tuple[float, float]:
            d = rng.uniform(-spread, spread)
            return _clip(base + d / 2, lo, hi), _clip(base - d / 2, lo, hi)

        night = pair(rng.uniform(0.02, 0.18), 0.20, 0.0, 0.6)
        hol = pair(rng.uniform(0.02, 0.12), 0.10, 0.0, 0.3)
        pt = pair(rng.uniform(0.1, 0.45), 0.5, 0.0, 0.9)
        fd = pair(rng.uniform(0.0, 0.25), 0.25, 0.0, 0.6)
        sen = pair(rng.uniform(2.0, 7.0), 6.0, 0.5, 15.0)
        lvl = pair(rng.uniform(0.1, 0.35), 0.3, 0.02, 0.8)
        site_m = tuple(rng.uniform(0.3, 1.0) for _ in sites)
        site_f = tuple(max(0.05, w + rng.uniform(-0.4, 0.4)) for w in site_m)
        men = SexProfile(night[0], hol[0], pt[0], fd[0], sen[0], lvl[0], site_m)
        women = SexProfile(night[1], hol[1], pt[1], fd[1], sen[1], lvl[1], site_f)
        specs.append(GroupSpec(g, size, fshare, rng.choice(PLANTED_GRID), men, women))
    return build_company(f"Synthetic company {seed}", specs, sites, seed=seed * 7919 + 1)


# ---------------------------------------------------------------------------------------------
# The demo company
# ---------------------------------------------------------------------------------------------

DEMO_NAME = "Grupo Hotelero Litoral (synthetic)"


def demo_company(seed: int = 2026) -> Company:
    """1,200 workers, four sites. Each group is set up to show one way the naive register goes wrong."""
    w4 = (1.0, 0.8, 0.9, 0.7)
    specs = [
        # Part-time and fijo-discontinuo mix, no planted gap: the monthly Excel register flags it.
        GroupSpec("Pisos y limpieza", 300, 0.88, 0.0,
                  men=SexProfile(night=0.02, holiday=0.05, parttime_prob=0.10, fd_prob=0.05, seniority=4.0,
                                 senior_level_prob=0.10, site_weights=w4),
                  women=SexProfile(night=0.02, holiday=0.05, parttime_prob=0.55, fd_prob=0.40, seniority=4.0,
                                   senior_level_prob=0.10, site_weights=w4)),
        # Men work most night and holiday shifts, no planted gap: the raw hourly gap is above 5%.
        GroupSpec("Sala y bar", 330, 0.52, 0.0,
                  men=SexProfile(night=0.26, holiday=0.10, parttime_prob=0.15, fd_prob=0.15, seniority=4.0,
                                 senior_level_prob=0.22, site_weights=w4),
                  women=SexProfile(night=0.05, holiday=0.04, parttime_prob=0.40, fd_prob=0.25, seniority=4.0,
                                   senior_level_prob=0.20, site_weights=w4)),
        # Planted 9% gap hidden by women's longer seniority, holiday work and level mix.
        GroupSpec("Cocina", 220, 0.36, 0.09,
                  men=SexProfile(night=0.04, holiday=0.03, parttime_prob=0.10, fd_prob=0.10, seniority=2.0,
                                 senior_level_prob=0.20, site_weights=w4),
                  women=SexProfile(night=0.06, holiday=0.11, parttime_prob=0.10, fd_prob=0.10, seniority=9.0,
                                   senior_level_prob=0.45, site_weights=w4)),
        # Planted 7% gap, no confounding: every method should catch it.
        GroupSpec("Recepción", 160, 0.64, 0.07,
                  men=SexProfile(night=0.12, holiday=0.06, parttime_prob=0.15, fd_prob=0.05, seniority=4.0,
                                 senior_level_prob=0.20, site_weights=w4),
                  women=SexProfile(night=0.10, holiday=0.06, parttime_prob=0.20, fd_prob=0.05, seniority=4.0,
                                   senior_level_prob=0.18, site_weights=w4)),
        # Very few women: indicators suppressed, reviewed by hand.
        GroupSpec("Servicios técnicos", 120, 0.035, 0.0,
                  men=SexProfile(night=0.05, holiday=0.05, parttime_prob=0.05, fd_prob=0.05, seniority=5.0,
                                 senior_level_prob=0.35, site_weights=w4),
                  women=SexProfile(night=0.05, holiday=0.05, parttime_prob=0.05, fd_prob=0.05, seniority=5.0,
                                   senior_level_prob=0.35, site_weights=w4)),
        # Small group, planted 4%: below the threshold, but the interval cannot rule 5% out.
        GroupSpec("Gestión y mandos", 70, 0.43, 0.04,
                  men=SexProfile(night=0.02, holiday=0.03, parttime_prob=0.02, fd_prob=0.0, seniority=7.0,
                                 senior_level_prob=0.35, site_weights=w4),
                  women=SexProfile(night=0.02, holiday=0.03, parttime_prob=0.08, fd_prob=0.0, seniority=6.0,
                                   senior_level_prob=0.30, site_weights=w4)),
    ]
    return build_company(DEMO_NAME, specs, list(SITES), seed=seed)

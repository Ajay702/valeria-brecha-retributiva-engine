"""Benchmark: planted-gap recovery on many synthetic companies.

For every company and equal-value group we know the exact unexplained gap (generator.true_gaps).
The label is "unjustified gap of 5% or more" (truth >= 5). Three methods predict it:

  A      naive monthly Excel register: raw mean monthly pay gap >= 5%
  B      raw hourly gap (correct denominator, no decomposition) >= 5%
  engine unexplained gap (point estimate) >= 5%

Groups with fewer than five women or five men are suppressed for every method and counted.
Uncertainty: precision / recall / F1 get a 95% interval from a cluster bootstrap over companies;
proportions (coverage, false-flag rates) get a Wilson 95% interval.
"""

from __future__ import annotations

import math
import random
from concurrent.futures import ProcessPoolExecutor
from typing import Optional

from .analysis import analyse
from .generator import random_company, true_gaps

THRESHOLD = 5.0


def run_company(args: tuple) -> list[dict]:
    seed, bootstrap = args[0], args[1]
    inflation = args[2] if len(args) > 2 else None
    c = random_company(seed)
    a = analyse(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours,
                bootstrap=bootstrap, seed=seed, with_register=False, inflation=inflation)
    truth = true_gaps(c, a.records)
    planted = {s.name: s.planted_gap * 100 for s in c.specs}
    rows = []
    for v in a.verdicts:
        d = a.decomposition[v.group]
        rows.append({
            "company": seed,
            "n_workers": len(c.workers),
            "group": v.group,
            "n_men": d.n_men,
            "n_women": d.n_women,
            "testable": d.testable,
            "planted": planted[v.group],
            "truth": truth.get(v.group),
            "naive_monthly": a.naive_monthly.get(v.group),
            "raw_hourly": a.raw_hourly.get(v.group),
            "unexplained": v.unexplained,
            "ci": list(v.ci) if v.ci else None,
            "se": d.se_log,
            "truth_log": None if truth.get(v.group) is None else -math.log(1 - truth[v.group] / 100),
            "unexplained_log": d.unexplained_log if d.testable else None,
            "verdict": v.code,
        })
    return rows


def wilson(k: int, n: int, z: float = 1.96) -> tuple[Optional[float], Optional[float], Optional[float]]:
    if n == 0:
        return None, None, None
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, max(0.0, centre - half), min(1.0, centre + half)


def prf(rows: list[dict], pred) -> tuple[float, float, float, int, int, int]:
    tp = sum(1 for r in rows if pred(r) and r["truth"] >= THRESHOLD)
    fp = sum(1 for r in rows if pred(r) and r["truth"] < THRESHOLD)
    fn = sum(1 for r in rows if not pred(r) and r["truth"] >= THRESHOLD)
    p = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * rc / (p + rc) if p + rc else 0.0
    return p, rc, f1, tp, fp, fn


METHODS = {
    "naive_monthly": ("A. Excel register, monthly pay", lambda r: (r["naive_monthly"] or -99) >= THRESHOLD),
    "raw_hourly": ("B. Raw hourly gap", lambda r: (r["raw_hourly"] or -99) >= THRESHOLD),
    "engine": ("This engine, unexplained gap", lambda r: r["unexplained"] >= THRESHOLD),
    "engine_strict": ("This engine, only if the whole CI is above 5%", lambda r: r["verdict"] == "correct"),
}


def summarise(all_rows: list[dict], boot: int = 1000, seed: int = 11) -> dict:
    rows = [r for r in all_rows if r["testable"] and r["truth"] is not None]
    companies = sorted({r["company"] for r in rows})
    by_company: dict[int, list[dict]] = {}
    for r in rows:
        by_company.setdefault(r["company"], []).append(r)
    rng = random.Random(seed)
    methods = {}
    for key, (label, pred) in METHODS.items():
        p, rc, f1, tp, fp, fn = prf(rows, pred)
        stats = {"precision": [], "recall": [], "f1": []}
        for _ in range(boot):
            sample = [r for c in (rng.choice(companies) for _ in companies) for r in by_company[c]]
            bp, br, bf, *_ = prf(sample, pred)
            stats["precision"].append(bp)
            stats["recall"].append(br)
            stats["f1"].append(bf)
        ci = {k: [_q(sorted(v), 0.025), _q(sorted(v), 0.975)] for k, v in stats.items()}
        methods[key] = {"label": label, "precision": p, "recall": rc, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "ci": ci}

    errs = [abs(r["unexplained"] - r["truth"]) for r in rows]
    raw_errs = [abs((r["raw_hourly"] or 0) - r["truth"]) for r in rows]
    mae = sum(errs) / len(errs)
    mae_boot = []
    for _ in range(boot):
        s = [abs(r["unexplained"] - r["truth"]) for c in (rng.choice(companies) for _ in companies) for r in by_company[c]]
        mae_boot.append(sum(s) / len(s))
    covered = sum(1 for r in rows if r["ci"][0] <= r["truth"] <= r["ci"][1])
    cov = wilson(covered, len(rows))

    # Groups whose raw hourly gap is >= 5% but nothing unjustified was planted (gap from
    # night / holiday / part-time / seniority mix): how often each method still flags them.
    confounded = [r for r in rows if r["truth"] < THRESHOLD and (r["raw_hourly"] or -99) >= THRESHOLD]
    conf_engine = wilson(sum(1 for r in confounded if r["unexplained"] >= THRESHOLD), len(confounded))
    conf_a_rows = [r for r in rows if r["truth"] < THRESHOLD and (r["naive_monthly"] or -99) >= THRESHOLD]
    conf_a = wilson(sum(1 for r in conf_a_rows if r["unexplained"] >= THRESHOLD), len(conf_a_rows))
    # Groups with an unjustified gap >= 5% hidden by composition (raw hourly gap < 5%).
    masked = [r for r in rows if r["truth"] >= THRESHOLD and (r["raw_hourly"] or -99) < THRESHOLD]
    masked_engine = wilson(sum(1 for r in masked if r["unexplained"] >= THRESHOLD), len(masked))

    calib = []
    for g in sorted({r["planted"] for r in rows}):
        rs = [r for r in rows if r["planted"] == g]
        calib.append({
            "planted": g,
            "n": len(rs),
            "truth": _mean([r["truth"] for r in rs]),
            "engine": _mean([r["unexplained"] for r in rs]),
            "raw_hourly": _mean([r["raw_hourly"] for r in rs if r["raw_hourly"] is not None]),
            "naive_monthly": _mean([r["naive_monthly"] for r in rs if r["naive_monthly"] is not None]),
            "engine_flag_rate": _mean([1.0 if r["unexplained"] >= THRESHOLD else 0.0 for r in rs]),
            "coverage": _mean([1.0 if r["ci"][0] <= r["truth"] <= r["ci"][1] else 0.0 for r in rs]),
        })

    misses = [r for r in rows if (r["unexplained"] >= THRESHOLD) != (r["truth"] >= THRESHOLD)]
    misses.sort(key=lambda r: -abs(r["unexplained"] - r["truth"]))

    return {
        "companies": len(companies),
        "groups_total": len(all_rows),
        "groups_tested": len(rows),
        "groups_suppressed": sum(1 for r in all_rows if not r["testable"]),
        "positives": sum(1 for r in rows if r["truth"] >= THRESHOLD),
        "methods": methods,
        "mae": mae,
        "mae_ci": [_q(sorted(mae_boot), 0.025), _q(sorted(mae_boot), 0.975)],
        "mae_raw_hourly": sum(raw_errs) / len(raw_errs),
        "coverage": {"k": covered, "n": len(rows), "p": cov[0], "lo": cov[1], "hi": cov[2]},
        "confounded_false_flags": {"n": len(confounded), "engine": conf_engine,
                                   "raw_hourly": 1.0 if confounded else None},
        "naive_false_flag_groups": {"n": len(conf_a_rows), "engine": conf_a},
        "masked": {"n": len(masked), "engine_recall": masked_engine},
        "calibration": calib,
        "misses": [{k: r[k] for k in ("company", "group", "n_men", "n_women", "planted", "truth", "unexplained",
                                      "ci", "raw_hourly", "naive_monthly", "verdict")} for r in misses],
    }


def _mean(xs: list[float]) -> Optional[float]:
    return sum(xs) / len(xs) if xs else None


def _q(xs: list[float], q: float) -> float:
    pos = q * (len(xs) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def calibrate(n_companies: int = 120, bootstrap: int = 200, start_seed: int = 1) -> dict:
    """Fit CI_INFLATION on companies the benchmark never sees: the sd of
    (estimate - truth) / bootstrap SE, in log points."""
    rows = []
    with ProcessPoolExecutor() as ex:
        for res in ex.map(run_company, [(start_seed + i, bootstrap, 1.0) for i in range(n_companies)], chunksize=4):
            rows.extend(r for r in res if r["testable"] and r["se"])
    zs = [(r["unexplained_log"] - r["truth_log"]) / r["se"] for r in rows]
    m = sum(zs) / len(zs)
    sd = math.sqrt(sum((x - m) ** 2 for x in zs) / (len(zs) - 1))
    return {"groups": len(zs), "z_mean": m, "z_sd": sd, "inflation": round(sd, 2)}


def run(n_companies: int = 300, bootstrap: int = 200, workers: int = 0, start_seed: int = 1000) -> tuple[list[dict], dict]:
    args = [(start_seed + i, bootstrap) for i in range(n_companies)]
    rows: list[dict] = []
    if workers == 1:
        for a in args:
            rows.extend(run_company(a))
    else:
        with ProcessPoolExecutor(max_workers=workers or None) as ex:
            for res in ex.map(run_company, args, chunksize=4):
                rows.extend(res)
    return rows, summarise(rows)

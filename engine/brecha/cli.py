"""Command line.

  python -m brecha.cli demo        run the engine on the 1,200-worker demo company; writes the
                                    web app data (public/data/demo.json) and a Markdown report
  python -m brecha.cli bench       300 synthetic companies; writes results/ and public/data/bench.json
  python -m brecha.cli bench --quick --check
                                    40 companies, fails if F1 / MAE / coverage regress (check_cmd)
  python -m brecha.cli calibrate   fit the CI inflation factor on held-out companies
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import bench as bench_mod
from .analysis import Analysis, analyse
from .baselines import monthly_pay
from .decompose import FAMILIES
from .generator import Company, demo_company, true_gaps
from .model import CONCEPT_LABELS, CONCEPTS
from .register import kind_label, round_or_none
from .report import markdown_report

ROOT = Path(__file__).resolve().parents[2]

# Thresholds the quick benchmark must keep (check_cmd). Set below the full-run values with room
# for the smaller sample.
CHECK = {"f1_min": 0.83, "mae_max": 1.6, "coverage_min": 0.89, "coverage_max": 0.99, "f1_margin_over_b": 0.12}


# What each demo group was set up to show (see generator.demo_company).
DEMO_STORIES = {
    "Pisos y limpieza": "Women mostly part-time or fijo-discontinuo. No planted gap.",
    "Sala y bar": "Men work most night and holiday shifts. No planted gap.",
    "Cocina": "Gap hidden by women's longer seniority and holiday shifts.",
    "Recepción": "Plain gap, no confounding.",
    "Servicios técnicos": "Four women: suppressed for privacy.",
    "Gestión y mandos": "Small group, gap just under 5%.",
}


def _r(x, nd=2):
    return round_or_none(x, nd)


def demo_payload(c: Company, a: Analysis) -> dict:
    truth = true_gaps(c, a.records)
    planted = {s.name: s.planted_gap * 100 for s in c.specs}
    rows = []
    for v in a.verdicts:
        d = a.decomposition[v.group]
        naive = a.naive_monthly.get(v.group)
        raw = a.raw_hourly.get(v.group)
        t = truth.get(v.group, 0.0)
        actual = t >= 5
        naive_flag = naive is not None and naive >= 5
        if naive is None:
            story = "Too few women or men: suppressed in every method."
        elif naive_flag and not actual:
            story = "Excel register flags it, but nothing unjustified was planted."
        elif not naive_flag and actual:
            story = "Excel register misses a planted unjustified gap."
        elif naive_flag and actual:
            story = "Every method catches it."
        else:
            story = "No gap, and no method flags it."
        rows.append({
            "group": v.group,
            "n_men": d.n_men,
            "n_women": d.n_women,
            "naive_monthly": _r(naive),
            "naive_flag": naive_flag,
            "raw_hourly": _r(raw),
            "raw_flag": raw is not None and raw >= 5,
            "unexplained": _r(v.unexplained),
            "ci": [_r(v.ci[0]), _r(v.ci[1])] if v.ci else None,
            "verdict": v.code,
            "verdict_text": v.text,
            "flagged": v.flagged,
            "explained": [{"factor": k, "pp": _r(x)} for k, x in d.explained_pct().items()] if d.testable else [],
            "planted": planted.get(v.group),
            "truth": _r(t),
            "story": DEMO_STORIES.get(v.group, story),
            "draft_es": a.drafts[v.group],
        })

    reg = []
    for row in a.register:
        if row.measure not in ("annual", "hourly"):
            continue
        reg.append({
            "group": row.group, "concept": row.concept, "measure": row.measure,
            "men_n": row.men.n, "women_n": row.women.n,
            "men_mean": _r(row.men.mean), "women_mean": _r(row.women.mean),
            "men_median": _r(row.men.median), "women_median": _r(row.women.median),
            "mean_gap": _r(row.mean_gap), "median_gap": _r(row.median_gap),
            "suppressed": row.men.suppressed or row.women.suppressed,
        })

    mp = monthly_pay(c.workers, c.pay_lines, c.year)
    by_id = {w.id: w for w in c.workers}

    def pick(pred):
        for r in sorted(a.records, key=lambda r: r.id):
            if pred(r, by_id[r.id]):
                return r
        return None

    examples = []
    chosen = [
        ("Full-time, full year", pick(lambda r, w: r.hours.avg_parttime == 1.0 and r.hours.active_days >= 365
                                      and r.kind == "indefinido" and r.level == "Camarero/a" and r.sex == "F")),
        ("Part-time 50%, full year", pick(lambda r, w: abs(r.hours.avg_parttime - 0.5) < 1e-9 and r.hours.active_days >= 365
                                          and r.level == "Camarero/a" and r.sex == "F")),
        ("Fijo-discontinuo, one season", pick(lambda r, w: r.kind == "fijo_discontinuo" and r.hours.avg_parttime == 1.0
                                              and r.level == "Camarero/a" and r.sex == "F")),
        ("Joined in August", pick(lambda r, w: w.hired >= date(c.year, 8, 1) and w.hired < date(c.year, 9, 1)
                                  and r.kind == "indefinido" and r.hours.avg_parttime == 1.0 and r.level == "Camarero/a")),
    ]
    for label, r in chosen:
        if r is None:
            continue
        w = by_id[r.id]
        examples.append({
            "label": label,
            "id": r.id,
            "level": r.level,
            "contract": f"{kind_label(r.kind)}, {round(r.hours.avg_parttime * 100)}% of full time",
            "active_days": r.hours.active_days,
            "monthly_avg": _r(mp.get(r.id)),
            "annual": _r(r.total),
            "hours": _r(r.hours.worked, 1),
            "hourly": _r(r.hourly),
            "annual_fte": _r(r.annual_fte, 0),
            "estimated_months": r.hours.estimated_months,
            "periods": [[p.start.isoformat(), p.end.isoformat()] for p in w.contracts if p.end.year >= c.year],
        })

    est = sum(r.hours.estimated_months for r in a.records)
    active = sum(r.hours.estimated_months + r.hours.recorded_months for r in a.records)
    return {
        "company": {
            "name": c.name,
            "year": c.year,
            "workers": len(c.workers),
            "workers_with_hours": len(a.records),
            "sites": c.sites,
            "groups": len(rows),
            "ft_annual_hours": c.ft_annual_hours,
            "pay_lines": len(c.pay_lines),
            "hours_lines": len(c.hours_lines),
            "estimated_month_share": _r(100 * est / active if active else 0, 1),
            "women": sum(1 for r in a.records if r.sex == "F"),
            "men": sum(1 for r in a.records if r.sex == "M"),
        },
        "indicators": a.indicators,
        "groups": rows,
        "register": reg,
        "concepts": [{"key": k, "label": CONCEPT_LABELS[k]} for k in CONCEPTS],
        "factor_families": FAMILIES,
        "examples": examples,
        "warnings": a.warnings,
    }


def cmd_demo(args) -> int:
    c = demo_company()
    a = analyse(c.workers, c.pay_lines, c.hours_lines, c.year, c.ft_annual_hours, bootstrap=args.bootstrap)
    payload = demo_payload(c, a)
    out = ROOT / "public" / "data" / "demo.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1))
    rep = ROOT / "reports" / "grupo-hotelero-litoral.md"
    rep.parent.mkdir(parents=True, exist_ok=True)
    rep.write_text(markdown_report(c, a, payload))
    print(f"wrote {out.relative_to(ROOT)} and {rep.relative_to(ROOT)}")
    for g in payload["groups"]:
        print(f"  {g['group']:<20} naive={g['naive_monthly']} raw={g['raw_hourly']} "
              f"unexplained={g['unexplained']} ci={g['ci']} truth={g['truth']} -> {g['verdict']}")
    return 0


def _round_tree(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: _round_tree(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round_tree(v) for v in x]
    return x


def cmd_bench(args) -> int:
    n = 40 if args.quick else args.companies
    rows, summary = bench_mod.run(n, bootstrap=args.bootstrap)
    m = summary["methods"]
    print(f"{summary['companies']} companies, {summary['groups_tested']} groups tested "
          f"({summary['groups_suppressed']} suppressed), {summary['positives']} with a planted gap >= 5%")
    for k, v in m.items():
        print(f"  {v['label']:<48} P={v['precision']:.3f} R={v['recall']:.3f} F1={v['f1']:.3f} "
              f"[{v['ci']['f1'][0]:.3f}, {v['ci']['f1'][1]:.3f}]")
    cov = summary["coverage"]
    print(f"  MAE unexplained vs truth: {summary['mae']:.2f} pp [{summary['mae_ci'][0]:.2f}, {summary['mae_ci'][1]:.2f}]"
          f" (raw hourly gap as estimate: {summary['mae_raw_hourly']:.2f} pp)")
    print(f"  95% CI coverage: {cov['p']:.3f} [{cov['lo']:.3f}, {cov['hi']:.3f}]")
    if not args.quick:
        res = ROOT / "results"
        res.mkdir(exist_ok=True)
        (res / "bench_summary.json").write_text(json.dumps(_round_tree(summary), ensure_ascii=False, indent=1))
        (res / "bench_rows.json").write_text(json.dumps(_round_tree(rows), ensure_ascii=False))
        (ROOT / "public" / "data" / "bench.json").write_text(json.dumps(_round_tree(summary), ensure_ascii=False, indent=1))
        print("wrote results/bench_summary.json, results/bench_rows.json, public/data/bench.json")
    if args.check:
        failures = []
        if m["engine"]["f1"] < CHECK["f1_min"]:
            failures.append(f"engine F1 {m['engine']['f1']:.3f} < {CHECK['f1_min']}")
        if m["engine"]["f1"] - m["raw_hourly"]["f1"] < CHECK["f1_margin_over_b"]:
            failures.append("engine no longer clearly beats the raw hourly baseline")
        if summary["mae"] > CHECK["mae_max"]:
            failures.append(f"MAE {summary['mae']:.2f} > {CHECK['mae_max']}")
        if not CHECK["coverage_min"] <= cov["p"] <= CHECK["coverage_max"]:
            failures.append(f"coverage {cov['p']:.3f} outside [{CHECK['coverage_min']}, {CHECK['coverage_max']}]")
        if failures:
            print("BENCHMARK REGRESSION: " + "; ".join(failures))
            return 1
        print("benchmark thresholds: ok")
    return 0


def cmd_calibrate(args) -> int:
    print(bench_mod.calibrate(args.companies, args.bootstrap))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="brecha")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("demo")
    d.add_argument("--bootstrap", type=int, default=400)
    b = sub.add_parser("bench")
    b.add_argument("--companies", type=int, default=300)
    b.add_argument("--bootstrap", type=int, default=200)
    b.add_argument("--quick", action="store_true")
    b.add_argument("--check", action="store_true")
    c = sub.add_parser("calibrate")
    c.add_argument("--companies", type=int, default=120)
    c.add_argument("--bootstrap", type=int, default=200)
    args = p.parse_args(argv)
    return {"demo": cmd_demo, "bench": cmd_bench, "calibrate": cmd_calibrate}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

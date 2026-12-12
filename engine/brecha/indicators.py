"""The seven indicators of art. 11.1 RD 902/2020 (as amended by RDL 39/2026), on hourly pay.

  a) mean gap                     b) mean gap in supplements (complementos salariales)
  c) median gap                   d) median gap in supplements
  e) share of women and men receiving supplements (per supplement and any)
  f) share of women and men in each quartile of the hourly pay distribution
  g) gaps by equal-value group, split into base pay and supplements

Cells where either sex has fewer than `min_n` people are suppressed (value None) so individual
pay cannot be inferred (art. 28.2 ET and art. 15 RD 902/2020).
"""

from __future__ import annotations

from typing import Optional

from .model import BASE, EXTRA_PAY, SUPPLEMENTS
from .register import WorkerYear, gap_pct, mean, median, round_or_none


def _split(records: list[WorkerYear]):
    return [r for r in records if r.sex == "M"], [r for r in records if r.sex == "F"]


def _gap(men: list[float], women: list[float], fn, min_n: int) -> Optional[float]:
    if len(men) < min_n or len(women) < min_n:
        return None
    return gap_pct(fn(men), fn(women))


def quartile_bands(records: list[WorkerYear]) -> list[list[WorkerYear]]:
    """Sort by hourly pay (ties by id) and cut into four bands; rank i (0-based) of n goes to
    band floor(4 i / n). Band 1 is the lowest paid."""
    ordered = sorted(records, key=lambda r: (r.hourly, r.id))
    n = len(ordered)
    bands: list[list[WorkerYear]] = [[], [], [], []]
    for i, r in enumerate(ordered):
        bands[min(3, (4 * i) // n)].append(r)
    return bands


def compute(records: list[WorkerYear], min_n: int = 5) -> dict:
    men, women = _split(records)
    hm = [r.hourly for r in men]
    hw = [r.hourly for r in women]
    sm = [r.hourly_supplements for r in men]
    sw = [r.hourly_supplements for r in women]
    am = [r.total for r in men]
    aw = [r.total for r in women]

    out: dict = {
        "n_men": len(men),
        "n_women": len(women),
        "a_mean_gap": round_or_none(_gap(hm, hw, mean, min_n)),
        "b_mean_gap_supplements": round_or_none(_gap(sm, sw, mean, min_n)),
        "c_median_gap": round_or_none(_gap(hm, hw, median, min_n)),
        "d_median_gap_supplements": round_or_none(_gap(sm, sw, median, min_n)),
        "annual_mean_gap": round_or_none(_gap(am, aw, mean, min_n)),
        "annual_median_gap": round_or_none(_gap(am, aw, median, min_n)),
    }

    # e) share receiving each supplement, and any supplement
    share = []
    for concept in SUPPLEMENTS + ("any",):
        def receives(r: WorkerYear) -> bool:
            if concept == "any":
                return r.supplements > 0
            return r.pay.get(concept, 0.0) > 0

        row = {"concept": concept}
        for sex, rs in (("men", men), ("women", women)):
            row[sex] = round_or_none(100.0 * sum(receives(r) for r in rs) / len(rs)) if len(rs) >= min_n else None
        share.append(row)
    out["e_share_receiving"] = share

    # f) quartiles of hourly pay
    quart = []
    if len(records) >= 4 * min_n:
        for k, band in enumerate(quartile_bands(records), start=1):
            nw = sum(1 for r in band if r.sex == "F")
            quart.append({
                "quartile": k,
                "n": len(band),
                "women_pct": round_or_none(100.0 * nw / len(band)),
                "men_pct": round_or_none(100.0 * (len(band) - nw) / len(band)),
                "min_hourly": round_or_none(band[0].hourly),
                "max_hourly": round_or_none(band[-1].hourly),
            })
    out["f_quartiles"] = quart

    # g) by equal-value group, base vs supplements
    groups: dict[str, list[WorkerYear]] = {}
    for r in records:
        groups.setdefault(r.group, []).append(r)
    by_group = []
    for g in sorted(groups):
        gm, gw = _split(groups[g])
        suppressed = len(gm) < min_n or len(gw) < min_n
        base = lambda rs: [r.hourly_concept(BASE) + r.hourly_concept(EXTRA_PAY) for r in rs]  # noqa: E731
        by_group.append({
            "group": g,
            "n_men": len(gm),
            "n_women": len(gw),
            "suppressed": suppressed,
            "mean_gap": None if suppressed else round_or_none(gap_pct(mean([r.hourly for r in gm]), mean([r.hourly for r in gw]))),
            "median_gap": None if suppressed else round_or_none(gap_pct(median([r.hourly for r in gm]), median([r.hourly for r in gw]))),
            "base_mean_gap": None if suppressed else round_or_none(gap_pct(mean(base(gm)), mean(base(gw)))),
            "supplements_mean_gap": None if suppressed else round_or_none(
                gap_pct(mean([r.hourly_supplements for r in gm]), mean([r.hourly_supplements for r in gw]))),
        })
    out["g_by_group"] = by_group
    return out

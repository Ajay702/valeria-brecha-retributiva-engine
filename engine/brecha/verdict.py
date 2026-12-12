"""Decision rule per equal-value group and the ranked flag list.

  unexplained >= 5% and CI lower bound >= 5%   -> "correct"   (plan a correction, <= 6 months)
  unexplained >= 5%, CI reaches below 5%       -> "likely"    (probably unjustified, check first)
  unexplained <  5%, CI upper bound >= 5%      -> "review"    (cannot rule out 5%)
  unexplained CI below 5%, raw gap >= 5%       -> "justified" (gap explained by lawful factors)
  otherwise                                    -> "ok"
  group too small to test                      -> "too_small"

For precision/recall the engine "flags" a group when the point estimate is >= 5%
(correct + likely). The raw gap of >= 5% still has to be justified in the register by law
(art. 28.3 ET); the verdict says whether that justification holds up.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .decompose import GroupDecomposition

THRESHOLD = 5.0

VERDICT_TEXT = {
    "correct": "Unexplained gap of 5% or more. Plan a correction within six months.",
    "likely": "Probably unjustified. The interval reaches below 5%, so check the data first.",
    "review": "Below 5%, but the interval reaches 5%. Review before signing the register.",
    "justified": "The gap is explained by lawful factors. Keep the justification on file.",
    "ok": "No gap of 5% or more.",
    "too_small": "Too few women or men to test. Review by hand.",
}

ORDER = {"correct": 0, "likely": 1, "review": 2, "justified": 3, "too_small": 4, "ok": 5}


@dataclass
class Verdict:
    group: str
    code: str
    text: str
    flagged: bool  # point estimate of the unexplained gap >= 5%
    raw_mean_gap: Optional[float]
    unexplained: Optional[float]
    ci: Optional[tuple[float, float]]


def decide(d: GroupDecomposition, raw_mean_gap: Optional[float], threshold: float = THRESHOLD) -> Verdict:
    if not d.testable or d.ci_pct is None:
        return Verdict(d.group, "too_small", VERDICT_TEXT["too_small"], False, raw_mean_gap, None, None)
    u = d.unexplained_pct
    lo, hi = d.ci_pct
    if u >= threshold:
        code = "correct" if lo >= threshold else "likely"
    elif hi >= threshold:
        code = "review"
    elif raw_mean_gap is not None and raw_mean_gap >= threshold:
        code = "justified"
    else:
        code = "ok"
    return Verdict(d.group, code, VERDICT_TEXT[code], u >= threshold, raw_mean_gap, u, (lo, hi))


def rank(verdicts: list[Verdict]) -> list[Verdict]:
    return sorted(verdicts, key=lambda v: (ORDER[v.code], -(v.ci[0] if v.ci else -99.0)))

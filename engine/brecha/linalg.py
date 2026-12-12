"""Small dense least squares in pure Python.

The normal equations are accumulated as the upper triangle of X'X (packed row by row), which
lets the bootstrap re-weight rows with C-level sum/zip instead of Python loops per element.
"""

from __future__ import annotations

import math
from typing import Sequence


def packed_outer(x: Sequence[float]) -> tuple[float, ...]:
    """Upper triangle of x x', row-major: (x0x0, x0x1, ..., x0xp, x1x1, ...)."""
    p = len(x)
    return tuple(x[i] * x[j] for i in range(p) for j in range(i, p))


def unpack(packed: Sequence[float], p: int) -> list[list[float]]:
    a = [[0.0] * p for _ in range(p)]
    k = 0
    for i in range(p):
        for j in range(i, p):
            a[i][j] = a[j][i] = packed[k]
            k += 1
    return a


def cholesky_solve(a: list[list[float]], b: list[float], ridge: float = 1e-9) -> list[float]:
    """Solve a x = b for symmetric positive semi-definite a. A tiny ridge keeps columns that are
    all zero in a sample (e.g. no fijos-discontinuos in one bootstrap draw) at coefficient 0
    instead of failing."""
    p = len(a)
    scale = max((a[i][i] for i in range(p)), default=1.0) or 1.0
    eps = ridge * scale + 1e-12
    L = [[0.0] * p for _ in range(p)]
    for i in range(p):
        for j in range(i + 1):
            s = a[i][j] - sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                L[i][i] = math.sqrt(max(s + eps, eps))
            else:
                L[i][j] = s / L[j][j]
    y = [0.0] * p
    for i in range(p):
        y[i] = (b[i] - sum(L[i][k] * y[k] for k in range(i))) / L[i][i]
    x = [0.0] * p
    for i in reversed(range(p)):
        x[i] = (y[i] - sum(L[k][i] * x[k] for k in range(i + 1, p))) / L[i][i]
    return x


def ols(rows: Sequence[Sequence[float]], y: Sequence[float]) -> list[float]:
    p = len(rows[0])
    packed = [sum(t) for t in zip(*(packed_outer(r) for r in rows))]
    xty = [sum(r[j] * yi for r, yi in zip(rows, y)) for j in range(p)]
    return cholesky_solve(unpack(packed, p), xty)

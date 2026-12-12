"""brecha: pay-gap register and 5% justification engine for Spain's RDL 39/2026.

Pure Python 3 standard library. Modules:
  model       data classes for workers, contract periods, payroll and hours lines
  hours       hours actually worked per worker and year (part-time, fijos-discontinuos, partial years)
  register    pay attribution to the reference year and the annual / hourly register (RD 902/2020 art. 5)
  indicators  the seven art. 11 indicators, with small-group suppression
  linalg      tiny dense least squares (Cholesky) used by the decomposition
  decompose   pooled Oaxaca-Blinder decomposition per equal-value group, with bootstrap CIs
  verdict     decision rule and ranking of groups that likely need correction
  justify     plain-language justification draft (Spanish) per group
  baselines   the naive methods we compare against
  generator   synthetic hospitality companies with planted, labelled gaps
  bench       benchmark over many synthetic companies
"""

__version__ = "0.1.0"

# Brecha retributiva engine for RDL 39/2026

An unofficial demo for Valeria, built only from public information: a pay-gap register engine for shift,
part-time and fijo-discontinuo workforces that says which 5% gaps a company can defend and which it must fix.

## The problem
RDL 39/2026 ([BOE-A-2026-24121](https://www.boe.es/diario_boe/txt.php?id=BOE-A-2026-24121)) requires mean and median pay by
sex and concept "tanto en cómputo anual como por hora de trabajo", a justification for any group gap of "al menos, el cinco
por ciento", correction within six months, and (for 150+ staff) the indicators "antes del 8 de junio de 2027". In hospitality
the denominator is the hard part, and a raw per-category gap mixes lawful factors (night and holiday pluses, seniority,
contract type) with discrimination. An Excel register on monthly pay flags the wrong groups and misses others.

## What the demo shows
`npm install && npm run dev`, then open http://localhost:5173. On a synthetic 1,200-worker, four-site hotel group:
1. hours worked per contract type (part-time, fijo-discontinuo, mid-year joiner) and a small contract playground;
2. the register, annual vs per hour (17% vs 4% gap), and the art. 11 indicators;
3. the 5% test per group: Excel register vs raw hourly gap vs this engine, against the planted truth;
4. the explained/unexplained split per group and a Spanish justification draft;
5. the benchmark on 300 companies, with the misses.

## Results (300 synthetic companies, 1,329 groups tested)
| Method | Precision | Recall | F1 (95% CI) |
|---|---|---|---|
| A. Excel register, monthly pay gap >= 5% | 0.54 | 0.52 | 0.53 (0.50–0.56) |
| B. Raw hourly gap >= 5% | 0.67 | 0.66 | 0.66 (0.63–0.70) |
| This engine, unexplained gap >= 5% | 0.92 | 0.87 | 0.89 (0.88–0.91) |

Error of the unexplained estimate 1.23 pp (1.17–1.29, cluster bootstrap) vs 4.90 pp for the raw hourly gap. 95% intervals
contain the truth 95.7% of the time (Wilson 94.5–96.7%). The 141 misses are in `results/bench_summary.json`: 138 have an
interval crossing 5% (so they show as "likely" or "review"), 38 have fewer than ten women or men. 40 hand-worked golden cases match to ±0.01.

## How it works (`engine/brecha`, Python 3 stdlib only)
- `hours.py`: hours worked = recorded hours, else active contract days × daily full-time hours × part-time share; zero between
  fijo-discontinuo calls. Night/holiday shares use recorded months only (gaps in time records otherwise bias them).
- `register.py`: pagas extra and other accrued pay are split by active days in their accrual window, so pay and hours cover the same year.
- `indicators.py`: the seven art. 11.1 indicators, cells with fewer than 5 women or men suppressed.
- `decompose.py`: one pooled Oaxaca-Blinder regression per company on log hourly pay, an intercept and female dummy per
  equal-value group, convenio level and work-centre dummies, shared lawful factors. Per group, raw = explained + unexplained
  exactly. Stratified bootstrap SE; the CI width factor (×1.14) is calibrated on companies the benchmark never sees.
- `verdict.py`, `justify.py`: decision rule (correct / likely / review / justified) and the draft text.
- `generator.py`: synthetic companies with planted gaps in the personal plus; the truth per group is computed exactly by
  re-running each woman's pay without the gap. `bench.py`: metrics and intervals. Full mapping of law to formulas: `SPEC.md`.

## Run
```
npm install && npm run dev      # the UI (reads public/data/*.json, already generated)
./check.sh                      # unit + golden tests, 40-company benchmark with thresholds, UI build
npm run engine:demo             # regenerate the demo data and reports/grupo-hotelero-litoral.md
npm run engine:bench            # full 300-company benchmark (about 1 minute on 10 cores)
```

## How it would plug into Valeria
Valeria already holds every input: payroll lines by concept, contracts with fijo-discontinuo calls, shifts and time records,
and the convenio of each work centre. The engine could run after each payroll close and keep the register, the June 2027
indicators and the justification annex current, instead of a yearly Excel rebuild.

## Limits
Synthetic data only (generated from the public structure of hospitality convenios; no personal data, no INE microdata used).
Equal-value groups are an input. Convenio level counts as a lawful factor. Factor returns are shared across groups. IT
supplements, dietas and pay in kind are not modelled. Not legal advice. Not affiliated with Valeria. MIT licence.

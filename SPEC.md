# Spec: legal figures to formulas

Source: Real Decreto-ley 39/2026 (BOE-A-2026-24121), which amends art. 28 of the Estatuto de los
Trabajadores (ET) and RD 902/2020. Quotes are from the BOE text; the formulas are this engine's
reading of them, not legal advice.

## 1. Register (art. 5.2 RD 902/2020)

> "la media aritmética y la mediana de lo realmente percibido, tanto en cómputo anual como por hora de trabajo"
> "por cada uno de estos conceptos en cada grupo profesional, categoría profesional, nivel retributivo"

For each group, level and the whole company, each sex, each concept c (base, pagas extra, seniority,
night plus, holiday plus, overtime, personal plus) and the total:

- annual: `pay_c(i)` = pay of worker i attributed to the year (section 3)
- hourly: `pay_c(i) / hours(i)` with hours from section 2
- annual FTE (extra column, the "equiparación" view): `hourly(i) x full-time annual convenio hours`
- mean and median over workers of each sex; gap = `(men - women) / men x 100`

## 2. Hours actually worked (`hours.py`)

- month with a time-recording line (registro de jornada): recorded hours, overtime included
- month without one: contracted hours = active contract days x `FT_annual / days_in_year` x part-time share
- no contract that day (before joining, after leaving, between fijo-discontinuo calls): 0
- night / holiday / overtime shares are taken over recorded months only, so a gap in the time
  records does not shrink them (this bias was measured: it pushed a truly 0% group to 1.9%)

## 3. Pay attributed to the year (`register.attributed_amount`)

- a line without an accrual window counts in the year it was paid
- a line with one (pagas extra, finiquito pro-rata, a profit share paid next spring) is split by the
  worker's active contract days inside the window; calendar days if no contract data covers it

Accrual is used rather than cash so that numerator and denominator cover the same period. Cash basis
inflates the hourly pay of anyone whose summer paga includes months worked last year.

## 4. Indicators (art. 11.1 RD 902/2020), on hourly pay

| Letter | Text in the BOE | Formula |
|---|---|---|
| a | "la brecha retributiva de género" | gap of mean hourly total pay |
| b | "... en los complementos salariales" | gap of mean hourly supplements (all concepts except base and pagas) |
| c | "la brecha retributiva de género mediana" | gap of median hourly total pay |
| d | "... mediana en los complementos salariales" | gap of median hourly supplements |
| e | "la proporción de trabajadoras y de trabajadores que reciben complementos salariales" | % of each sex with > 0 of each supplement, and of any |
| f | "la proporción ... en cada cuartil de la banda retributiva" | sort by hourly pay (ties by id), rank i of n goes to band `floor(4i/n)`; % women and men per band |
| g | "la brecha ... por categorías, grupos o agrupaciones de puestos de igual valor" | a and c per equal-value group, split into base (+ pagas) and supplements |

Small groups: a cell is suppressed when either sex has fewer than `min_n = 5` people (art. 28.2 ET:
the register must not let anyone "identificar, directa o indirectamente, la retribución individual").
Quartiles are shown only with at least `4 x min_n` workers.

## 5. The 5% justification (art. 28.3 ET)

> "el empresario deberá incluir en el Registro salarial una justificación" when "la diferencia entre
> promedios de uno u otro sexo sea de, al menos, el cinco por ciento"

Any group with a raw mean gap of 5% or more must carry a justification. The engine tests whether the
justification holds: pooled Oaxaca-Blinder on `ln(hourly)` with an intercept and a female dummy per
group, convenio level and work-centre dummies, and company-wide lawful factors (seniority, night,
holiday and overtime shares, part-time depth, fijo-discontinuo, temporary). Men are the reference.
Per group, exactly: `raw = explained + unexplained` in log points; percentages are `1 - exp(-x)`.

95% interval: stratified pairs bootstrap SE x 1.96 x 1.14 (inflation calibrated on held-out
synthetic companies, section 7).

## 6. Decision rule (`verdict.py`)

| Unexplained point estimate | 95% interval | Verdict |
|---|---|---|
| >= 5% | lower bound >= 5% | correct: plan a correction within six months (arts. 8.1.c, 11.6) |
| >= 5% | reaches below 5% | likely: probably unjustified, check the data first |
| < 5% | upper bound >= 5% | review |
| < 5% | below 5%, raw gap >= 5% | justified: keep the draft on file |
| < 5% | below 5%, raw gap < 5% | ok |
| fewer than 5 of either sex | | too small: review by hand |

## 7. Not covered

- Which jobs are of equal value (art. 4 RD 902/2020) is an input, not computed. Convenio level is
  treated as a lawful factor inside a group; if two levels are of equal value, that is a choice the
  company must defend.
- Sick leave (IT) supplements, extrasalarial pay (dietas, transport) and in-kind pay are not modelled.
- Factor returns are shared across groups; a group paying a plus at its own rate pushes that
  difference into its unexplained part.
- Thresholds for who must report (50 / 100 / 150 / 250 workers) and deadlines (8 June 2027 for 150+)
  are not enforced in code.

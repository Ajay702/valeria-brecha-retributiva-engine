"""Input data model. Mirrors what a payroll product already stores: workers, contract
periods, monthly payroll lines by concept, and monthly hours from the time-recording system."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

# Pay concepts and how the register classifies them (RD 902/2020 art. 5.2: salario base,
# cada complemento salarial, percepciones extrasalariales).
BASE = "salario_base"
EXTRA_PAY = "paga_extra"
SENIORITY = "antiguedad"
NIGHT = "plus_nocturnidad"
HOLIDAY = "plus_festivos"
OVERTIME = "horas_extra"
PERSONAL = "mejora_voluntaria"

CONCEPTS = (BASE, EXTRA_PAY, SENIORITY, NIGHT, HOLIDAY, OVERTIME, PERSONAL)
# Complementos salariales: everything that is neither base salary nor the pagas extraordinarias.
SUPPLEMENTS = (SENIORITY, NIGHT, HOLIDAY, OVERTIME, PERSONAL)

CONCEPT_LABELS = {
    BASE: "Base salary",
    EXTRA_PAY: "Extra pay (pagas)",
    SENIORITY: "Seniority",
    NIGHT: "Night plus",
    HOLIDAY: "Holiday plus",
    OVERTIME: "Overtime",
    PERSONAL: "Personal plus",
}

INDEFINIDO = "indefinido"
TEMPORAL = "temporal"
FIJO_DISCONTINUO = "fijo_discontinuo"


@dataclass(frozen=True)
class ContractPeriod:
    """One contract period. Dates are inclusive. A fijo-discontinuo worker has one period per
    call (llamamiento); the gaps between calls are inactive, unpaid and have no hours."""

    start: date
    end: date
    kind: str = INDEFINIDO
    parttime: float = 1.0  # share of the full-time convenio working day, 0 < parttime <= 1


@dataclass
class Worker:
    id: str
    sex: str  # "M" or "F"
    group: str  # equal-value group (grupo profesional / agrupación de puestos de igual valor)
    level: str  # convenio category / level inside the group
    hired: date  # seniority start
    contracts: list[ContractPeriod] = field(default_factory=list)
    site: str = ""


@dataclass(frozen=True)
class PayLine:
    worker_id: str
    year: int
    month: int  # month the line was paid in
    concept: str
    amount: float
    # Accrual window (devengo). If set, the amount is attributed to the reference year in
    # proportion to the worker's active contract days inside the window (pagas extra,
    # finiquito pro-rata, paga de beneficios paid the following spring).
    accrual_start: Optional[date] = None
    accrual_end: Optional[date] = None


@dataclass(frozen=True)
class HoursLine:
    """Monthly hours from the time-recording system (registro de jornada). recorded includes
    overtime. night / holiday / overtime are subsets of recorded."""

    worker_id: str
    year: int
    month: int
    recorded: float
    night: float = 0.0
    holiday: float = 0.0
    overtime: float = 0.0

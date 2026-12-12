"""Plain-language justification draft per group, in Spanish, for the register's annex
(art. 28.3 ET). It only cites factors that the decomposition measured; a person must review it."""

from __future__ import annotations

from .decompose import GroupDecomposition
from .verdict import Verdict

FACTOR_ES = {
    "Seniority": "la antigüedad (complemento de antigüedad del convenio)",
    "Night hours": "la mayor proporción de horas nocturnas, retribuidas con el plus de nocturnidad",
    "Holiday hours": "la mayor proporción de horas en festivos, retribuidas con el plus de festivos",
    "Overtime": "las horas extraordinarias realizadas",
    "Contract type": "el tipo de contrato (tiempo parcial, fijo-discontinuo o temporal)",
    "Convenio level": "el nivel retributivo del convenio dentro del grupo",
    "Site convenio": "el centro de trabajo y su convenio provincial",
}


def _fmt(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")


def draft(d: GroupDecomposition, v: Verdict, raw_mean_gap: float | None, year: int) -> str:
    if v.code == "too_small":
        return (f"Grupo «{d.group}»: hay menos de cinco mujeres o cinco hombres, por lo que no se "
                f"publican medias por sexo y la diferencia se revisa de forma individual.")
    raw = raw_mean_gap if raw_mean_gap is not None else d.raw_pct
    contrib = d.explained_pct()
    # Factors that narrow women's pay relative to men's, largest first.
    pos = sorted(((k, v_) for k, v_ in contrib.items() if v_ >= 0.3), key=lambda kv: -kv[1])
    neg = sorted(((k, v_) for k, v_ in contrib.items() if v_ <= -0.3), key=lambda kv: kv[1])
    lo, hi = v.ci
    who = "inferior" if raw >= 0 else "superior"
    parts = [
        f"Grupo «{d.group}», año {year}. La retribución media por hora efectivamente trabajada de las "
        f"mujeres es un {_fmt(abs(raw))} % {who} a la de los hombres ({d.n_women} mujeres, {d.n_men} hombres)."
    ]
    if pos:
        items = "; ".join(f"{FACTOR_ES[k]} ({_fmt(val)} puntos)" for k, val in pos)
        parts.append(f"Factores objetivos que explican una retribución menor de las mujeres: {items}.")
    if neg:
        items = "; ".join(f"{FACTOR_ES[k]} ({_fmt(-val)} puntos)" for k, val in neg)
        parts.append(f"Factores objetivos que, en sentido contrario, elevan la retribución de las mujeres: {items}.")
    tail = f"{_fmt(v.unexplained)} % (intervalo de confianza del 95 %: {_fmt(lo)} % a {_fmt(hi)} %)"
    if v.code == "correct":
        parts.append(
            f"A igualdad de estos factores, las mujeres perciben un {tail} menos que los hombres, igual o superior al 5 %. "
            f"No puede justificarse con los factores analizados: se propone una medida correctora en un plazo "
            f"máximo de seis meses y su revisión con la representación legal de las personas trabajadoras.")
    elif v.code == "likely":
        parts.append(
            f"Descontados estos factores, la diferencia no explicada es del {tail}. Probablemente no está "
            f"justificada; antes de cerrar el registro deben revisarse los datos de jornada y los complementos "
            f"personales del grupo.")
    elif v.code == "review":
        parts.append(
            f"Descontados estos factores, la diferencia no explicada es del {tail}. Es inferior al 5 %, pero "
            f"el intervalo no permite descartarlo; se recomienda revisar el grupo antes de firmar el registro.")
    elif v.code == "justified":
        parts.append(
            f"Descontados estos factores, la diferencia no explicada es del {tail}, inferior al 5 %. La "
            f"diferencia responde a criterios objetivos y ajenos al sexo previstos en el convenio.")
    else:
        parts.append(f"La diferencia no explicada es del {tail}. No se alcanza el umbral del 5 %.")
    return " ".join(parts)

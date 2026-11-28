"""OP-7 · Versión reproducible de los costes de futuros con las tarifas corregidas (sin tocar resultados antiguos).

    python scripts/futures_op7_costs.py

Lee ``config/futures/fees.yaml`` y escribe ``docs/futures/evidencia/OP7_costes_2026-11-28.md``: la tabla de
tarifas, el coste en R antes y después de OP-7 y la auditoría de los 0,75 USD de MNQ. Sin red.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ON = date(2026, 11, 28)
MICROS = {"MES": (5.0, 1.25, (3, 5, 8, 12)), "MGC": (10.0, 1.00, (3, 5, 8, 12)), "MNQ": (2.0, 0.50, (5, 10, 15, 20))}
AUDIT = [  # (dónde, qué era, clasificación tras OP-7, acción)
    ("config/futures/execution.yaml (lab_commission_per_side)", "comisión de papel por defecto",
     "supuesto conservador all-in del laboratorio", "valor sin cambios; reclasificado en el comentario"),
    ("src/tradinglab/futures/research_a_eval.py (Spec.commission_side)", "comisión de FUT-RA-1",
     "supuesto conservador all-in (≥ TopstepX 0,61)", "valor sin cambios (RA-1 no está registrada)"),
    ("docs/futures/research/RA_spec.md §4", "comisión de FUT-RA-1", "supuesto conservador all-in",
     "texto reclasificado; tabla de coste anterior conservada"),
    ("docs/futures/research/RB_spec.md §5 (fila MNQ)", "comisión del operador (NQF)", "supuesto conservador",
     "fila actualizada con TopstepX; RB-1 usa MES/MGC"),
    ("docs/futures/research/execution_spec.md §4 y V15", "comisión de papel", "supuesto conservador",
     "texto reclasificado"),
    ("docs/futures/risk/sim/risk_sim.py y propfirms_2026-11/sim/ev_sim.py", "coste de simulaciones antiguas",
     "supuesto de esos estudios", "NO se tocan: son resultados históricos"),
    ("docs/futures/00_AUDITORIA_REPO.md (FUT-03)", "auditoría inicial", "documento histórico", "NO se toca"),
]


def cost_rows() -> list[tuple]:
    from tradinglab.futures.fees import fee_for, lab_assumption, load_fees

    fees = load_fees()
    rows = []
    for micro, (pv, tv, stops) in MICROS.items():
        s = fee_for(fees, firm="topstep", platform="topstepx", instrument=micro, on=ON)
        lab = lab_assumption(fees, micro)
        before = lab["all_in"] if lab else 0.0          # antes de OP-7: MNQ 0,75 (supuesto); MES y MGC sin comisión
        for stop in stops:
            rows.append((micro, stop, 2 * (before + tv) / (stop * pv), s.cost_in_r(stop, pv, tv)))
    return rows


def render() -> str:
    from tradinglab.futures.fees import fee_for, load_fees

    fees = load_fees()
    lines = ["# OP-7 · Costes de futuros corregidos (2026-11-28)", "",
             f"Tabla `config/futures/fees.yaml`, versión {fees['version']}. Decisión del operador con la fuente "
             "oficial de TopstepX. Por contrato.", "",
             "| Instrumento | Comisión | Bolsa | NFA | All-in por lado | Round turn |", "|---|---:|---:|---:|---:|---:|"]
    for micro in MICROS:
        s = fee_for(fees, firm="topstep", platform="topstepx", instrument=micro, on=ON)
        lines.append(f"| {micro} (TopstepX) | {s.commission:.2f} | {s.exchange_fee:.2f} | {s.nfa_fee:.2f} | "
                     f"{s.all_in:.2f} | {s.round_turn():.2f} |")
    lines += ["", "Solo para Topstep en TopstepX: no se aplica a NinjaTrader Brokerage ni a otras firmas "
              "(`fee_for` no cae en otra firma ni en otra plataforma).", "",
              "## Coste en R con 1 tick de deslizamiento por lado (1 contrato)", "",
              "Antes de OP-7: MES y MGC sin comisión (Sin datos); MNQ con el supuesto de 0,75. Después: all-in de "
              "TopstepX.", "", "| Micro | Stop (pt) | Antes | Después (OP-7) |", "|---|---:|---:|---:|"]
    for micro, stop, before, after in cost_rows():
        lines.append(f"| {micro} | {stop} | {before:.3f} R | {after:.3f} R |")
    lines += ["", "## Auditoría de los 0,75 USD de MNQ", "",
              "Origen: dato del operador para el forward NQF (2026-11-25), sin desglose. **No es la tarifa de "
              "TopstepX** (0,61 all-in). Se conserva como supuesto conservador del laboratorio, sin cambiar ningún "
              "resultado ya calculado.", "", "| Dónde | Qué era | Clasificación | Acción |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in AUDIT]
    lines += ["", "Lo que SÍ cambia: el conteo y la prueba FUT-RB-1 (todavía sin registrar) usan ahora MES 0,61 y "
              "MGC 0,96 por lado; el RiskCheck ya no bloquea MES y MGC de Topstep por coste desconocido."]
    return "\n".join(lines) + "\n"


def main() -> None:
    out = ROOT / "docs" / "futures" / "evidencia" / "OP7_costes_2026-11-28.md"
    out.write_text(render(), encoding="utf-8")
    print(render())


if __name__ == "__main__":
    main()

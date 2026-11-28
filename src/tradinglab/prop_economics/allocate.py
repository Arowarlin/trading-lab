"""Rejilla de políticas, selección con restricciones y escalera de evidencia (ORPAE §2.3-2.6) — FUT-O4.

Regla de decisión (risk/01 §5, sin cambios): maximizar el EV a 12 meses SUJETO A mediana > 0,
P(ruina del presupuesto a 24 m) ≤ ε y P(neto > 0) ≥ 60 %, con la ventaja en su COTA INFERIOR.
Empate → menor capital requerido (P95). Si nada cumple: no comprar.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .paths import DayPath, shift
from .policies import SizingPolicy
from .project import ProjectConfig, session_offsets, simulate_project
from .rules import Program
from .simulate import mean_block_length, stationary_bootstrap_indices

H12, H24 = 365, 730

# Escalera de evidencia (risk/01 §5): umbral de la cota inferior de la ventaja neta en R → peldaño.
LADDER = (
    (0.25, "E: riesgo de 1.000 USD si el escalado lo permite"),
    (0.15, "D: 500 USD por operación (E solo con más presupuesto)"),
    (0.08, "D: 500 USD por operación (25 % del MLL)"),
    (0.03, "no comprar todavía"),
)


def ladder_step(mu_lcb_r: float) -> str:
    """Peldaño de la escalera para una cota inferior de la ventaja neta en R."""
    if mu_lcb_r <= 0:
        return "no comprar evaluaciones (solo paper/forward)"
    for threshold, step in LADDER:
        if mu_lcb_r >= threshold:
            return step
    return "no comprar todavía"


def select(rows: list[dict], *, ruin_max: float = 0.10, p_pos_min: float = 0.60) -> dict | None:
    """Elige la política con mayor EV a 12 m que cumpla las restricciones; None = no comprar."""
    ok = [r for r in rows if r["median12"] > 0 and r["ruin24"] <= ruin_max and r["p_pos12"] >= p_pos_min]
    if not ok:
        return None
    return sorted(ok, key=lambda r: (-r["ev12"], r["cap_p95"]))[0]


def evaluate_grid(program: Program, pool: list[DayPath], policies: list[SizingPolicy], cfg: ProjectConfig, *,
                  n_paths: int, seed: int, delta: float = 0.0, mean_block: float | None = None) -> list[dict]:
    """Simula cada política con números aleatorios comunes (misma matriz de días) a 12 y 24 meses."""
    shifted = [shift(d, delta) for d in pool] if delta else list(pool)
    if mean_block is None:
        mean_block = mean_block_length(np.asarray([float(d.marks[-1]) for d in pool]))
    base_cfg = replace(cfg, horizons_days=(182, H12, H24))
    n_days = len(session_offsets(base_cfg.start_date, H24))
    idx = stationary_bootstrap_indices(len(pool), n_days, n_paths, mean_block, seed)
    rows = []
    for pol in policies:
        res = simulate_project(program, shifted, replace(base_cfg, sizing=pol), n_paths=n_paths, seed=seed, idx=idx)
        h6, h12, h24 = (res["horizons"][h] for h in (182, H12, H24))
        rows.append({"policy": pol.name, "ev6": h6["ev"], "ev12": h12["ev"], "se12": h12["se"],
                     "median12": h12["median"], "p5_12": h12["p5"], "p95_12": h12["p95"],
                     "p_pos12": h12["p_net_pos"], "p_payout12": h12["p_one_payout_received"],
                     "ev24": h24["ev"], "median24": h24["median"], "ruin24": h24["p_ruin"],
                     "accounts24": h24["accounts_bought"], "cap_p95": h24["capital_required_p95"]})
    return rows


# ------------------------------------------------------------------ cartera (risk/05 §2.7) — FUT-F5

def fleet_row(name: str, fleet_result: dict, *, within_kelly: bool, h12: int = H12, h24: int = H24) -> dict:
    """Fila de decisión a partir de ``fleet.simulate_fleet`` (con la ventaja en su COTA INFERIOR)."""
    a, b = fleet_result["horizons"][h12], fleet_result["horizons"][h24]
    return {"name": name, "ev12": a["ev"], "ev24": b["ev"], "growth12": a["log_growth"], "roc12": a["roc"],
            "p_total_loss12": a["p_total_loss"], "sd12": a["sd"], "capital_p95": max(a["capital_p95"], b["capital_p95"]),
            "lost_fraction12": a["lost_fraction"], "within_kelly": within_kelly}


def _dominates(x: dict, y: dict) -> bool:
    ge = (x["ev12"] >= y["ev12"] and x["capital_p95"] <= y["capital_p95"]
          and x["p_total_loss12"] <= y["p_total_loss12"] and x["sd12"] <= y["sd12"])
    gt = (x["ev12"] > y["ev12"] or x["capital_p95"] < y["capital_p95"]
          or x["p_total_loss12"] < y["p_total_loss12"] or x["sd12"] < y["sd12"])
    return ge and gt


def select_portfolio(rows: list[dict], *, roc_min: float = 0.25, eps_total_loss: float = 1.0) -> dict:
    """Criterio D1-D5 de risk/05 §2.7. Perder cuentas NO descarta: ``lost_fraction12`` solo se informa.

    D1 EV a 12 y 24 m > 0 (filas calculadas con la ventaja en su cota inferior); D2 crecimiento logarítmico
    > 0 y dentro de la fracción de Kelly del perfil; D3 ROC ≥ ``roc_min``; D4 P(pérdida total) ≤
    ``eps_total_loss``; D5 no dominada (EV ≥, capital ≤, P(pérdida total) ≤, SD ≤, alguna estricta).
    Elegida: la de mayor EV a 12 m entre las no dominadas (empate → menos capital). ``None`` = no comprar.
    """
    discarded: list[tuple[str, list[str]]] = []
    ok: list[dict] = []
    for r in rows:
        why = []
        if not (r["ev12"] > 0 and r["ev24"] > 0):
            why.append("D1: EV ≤ 0 con la ventaja en su cota inferior")
        if not (r["growth12"] > 0) or not r["within_kelly"]:
            why.append("D2: crecimiento del bankroll ≤ 0 o tamaño por encima de la fracción de Kelly")
        if r["roc12"] is None or r["roc12"] < roc_min:
            why.append(f"D3: ROC < {roc_min:g}")
        if r["p_total_loss12"] > eps_total_loss:
            why.append(f"D4: P(pérdida total) > {eps_total_loss:g}")
        (discarded.append((r["name"], why)) if why else ok.append(r))
    pareto = [r for r in ok if not any(_dominates(o, r) for o in ok if o is not r)]
    for r in ok:
        if r not in pareto:
            discarded.append((r["name"], ["D5: dominada"]))
    chosen = sorted(pareto, key=lambda r: (-r["ev12"], r["capital_p95"]))[0] if pareto else None
    return {"chosen": chosen, "pareto": [r["name"] for r in pareto], "discarded": discarded}

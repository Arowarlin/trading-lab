"""Método «0,75 a 1» (arriesgar todo el drawdown por día para ganar consistencia × objetivo) con el MOTOR REAL.

HIPOTÉTICO: pool sintético de 1 operación/día; la entrada del método no es pública. Mide lo que el vídeo no
mide: costes, el día 2 pegado al límite, la fase fondeada y el EV por cuenta. Cada cuenta es UNA apuesta.

Unidad: 1 MNQ con stop de 50 puntos (100 USD) + coste ida y vuelta de cada plataforma + 1 tick por lado.
Evaluación: 20 MNQ (≈ 2.000 USD de riesgo). Fondeada: 20 (igual) o 5 MNQ (prudente).

Uso: python -I docs/futures/risk/sim/metodo_075.py --paths 20000 --out docs/futures/risk/sim/metodo_075.json
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date
from pathlib import Path

import numpy as np

from tradinglab.config import ROOT
from tradinglab.prop_economics.pools import synthetic_pool
from tradinglab.prop_economics.project import ProjectConfig, simulate_project
from tradinglab.prop_economics.rules import load_program

UNIT_RISK = 100.0           # 1 MNQ, stop de 50 puntos
SLIP_RT = 1.0               # 1 tick por lado en MNQ (0,25 × 2 USD × 2)
PROGRAMS = {                # consistencia de la evaluación (YAML verificado) y supuestos ya documentados
    "topstep_50k_combine_xfa": {"cons": 0.55, "cost_rt": 1.22 + SLIP_RT, "assume": (), "processing": 3},
    "myfundedfutures_rapid_50k": {"cons": 0.50, "cost_rt": 1.90 + SLIP_RT,
                                  "assume": (("max_fraction_of_balance", 1.0), ("cap_per_payout", math.inf)),
                                  "processing": None},
    "lucid_flex_50k": {"cons": 0.40, "cost_rt": 1.00 + SLIP_RT, "assume": (("fees.evaluation", 125.0),),
                       "processing": None},
}
EDGES = (-0.05, 0.0, 0.05, 0.10)          # ventaja BRUTA en R por operación
HORIZONS = (182, 365, 730)
EVAL_CONTRACTS = 20


def run(pid: str, meta: dict, rr: float, mu: float, funded: int, paths: int, seed: int) -> dict:
    prog = load_program(ROOT / "config" / "prop_economics" / "programs" / f"{pid}.yaml")
    pool = synthetic_pool(mu_gross_r=mu, rr=rr, risk_usd=UNIT_RISK, cost_rt=meta["cost_rt"], n_days=2000, seed=seed)
    cfg = ProjectConfig(contracts_eval=EVAL_CONTRACTS, contracts_funded=funded, budget=1e6,
                        start_date=date(2027, 1, 4), horizons_days=HORIZONS, assume_processing_days=meta["processing"],
                        assume=meta["assume"], max_accounts=1)
    res = simulate_project(prog, pool, cfg, n_paths=paths, seed=seed, mean_block=1.0)
    pp = res["per_path"]
    p_win = (mu + 1) / (rr + 1)
    win_net = EVAL_CONTRACTS * (rr * UNIT_RISK - meta["cost_rt"])
    k_needed = math.ceil(3000 / win_net - 1e-9)
    passed = float((pp["passed"] > 0).mean())
    paid = pp["received"] > 0
    out = {"program": pid, "rr": rr, "mu_gross_r": mu, "funded_mnq": funded, "p_win": round(p_win, 4),
           "mu_net_r": round(mu - meta["cost_rt"] / UNIT_RISK, 4), "win_net_eval": round(win_net, 2),
           "wins_needed": k_needed, "pass_theory_pk": round(p_win ** k_needed, 4), "pass_sim": passed,
           "pi_payout_24m": float(paid.mean()), "m_received": float(pp["received"][paid].mean()) if paid.any() else 0.0,
           "cost_per_account": float(pp["fees"].mean()),
           "cost_per_funded": float(pp["fees"].mean()) / passed if passed > 0 else None}
    for h in HORIZONS:
        net = res["net_paths"][h]
        out[f"ev_{h}"] = float(net.mean())
        out[f"se_{h}"] = float(net.std(ddof=1) / np.sqrt(net.size))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=21)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = []
    for pid, meta in PROGRAMS.items():
        for rr in sorted({0.75, round(meta["cons"] * 3000 / 2000, 4)}):
            for funded in (EVAL_CONTRACTS, 5):
                for mu in EDGES:
                    rows.append(run(pid, meta, rr, mu, funded, args.paths, args.seed))
        print(pid, "ok", flush=True)
    Path(args.out).write_text(json.dumps({"config": {"paths": args.paths, "seed": args.seed, "unit_risk": UNIT_RISK,
                                                     "eval_contracts": EVAL_CONTRACTS, "slip_rt": SLIP_RT,
                                                     "programs": {k: {**v, "assume": [list(a) for a in v["assume"]]}
                                                                  for k, v in PROGRAMS.items()}},
                                          "rows": rows}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()

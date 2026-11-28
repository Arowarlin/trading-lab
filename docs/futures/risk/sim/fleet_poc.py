"""Cartera agresiva de cuentas (risk/05) — prueba de concepto con el MOTOR REAL. HIPOTÉTICO.

Cada cuenta es UNA apuesta (``max_accounts=1``): se compra, se opera con la política de tamaño del perfil y,
si se pierde, no se recompra. La cartera son N cuentas compradas el mismo día (o escalonadas):

* ``indep``: estrategias independientes (cada cuenta con su propia secuencia de días);
* ``stagger``: la MISMA estrategia, cuenta j empieza Δ sesiones después (mismos días de mercado);
* ``simul``: la MISMA estrategia y el mismo día de inicio (N copias idénticas: N veces la misma apuesta).

Ventajas HIPOTÉTICAS (pool sintético, sin estrategia validada). No es una recomendación de compra.

Uso:
    python -I docs/futures/risk/sim/fleet_poc.py --paths 2000 --out docs/futures/risk/sim/fleet_poc.json
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

from tradinglab.config import ROOT
from tradinglab.prop_economics.policies import SizingPolicy
from tradinglab.prop_economics.pools import synthetic_pool
from tradinglab.prop_economics.project import ProjectConfig, session_offsets, simulate_project
from tradinglab.prop_economics.rules import load_program
from tradinglab.prop_economics.simulate import stationary_bootstrap_indices

PROGRAMS = {
    "topstep_50k_combine_xfa": {"cost_rt": 1.22 + 1.0, "assume": (), "processing": 3},
    "myfundedfutures_rapid_50k": {"cost_rt": 1.90 + 1.0,
                                  "assume": (("max_fraction_of_balance", 1.0), ("cap_per_payout", float("inf"))),
                                  "processing": None},
}
EDGES = {"sin_ventaja": 0.0, "debil_+0.08R": 0.08, "moderada_+0.13R": 0.13, "solida_+0.20R": 0.20}
PROFILES = {"conservador": 250.0, "moderado": 500.0, "agresivo": 1000.0, "muy_agresivo": 1500.0,
            "extremo_experimental": 2000.0}
RISK_PER_MNQ = 50.0          # stop de 25 puntos en MNQ
HORIZONS = {"6m": 182, "12m": 365, "24m": 730}
NS = (1, 3, 5, 10)
STAGGER = 10                 # sesiones entre cuentas escalonadas
BANKROLLS = (2000.0, 5000.0, 10000.0)


def account_runs(prog, pool, cfg, idx_by_account: list[np.ndarray], h: int) -> dict[str, np.ndarray]:
    c = replace(cfg, horizons_days=(h,))
    nets, recv, fees = [], [], []
    for idx in idx_by_account:
        r = simulate_project(prog, pool, c, n_paths=idx.shape[0], seed=0, idx=idx)
        nets.append(r["net_paths"][h])
        recv.append(r["per_path"]["received"])
        fees.append(r["per_path"]["fees"])
    return {"net": np.vstack(nets), "recv": np.vstack(recv), "fees": np.vstack(fees)}


def portfolio_metrics(acc: dict[str, np.ndarray], n: int) -> dict:
    net = acc["net"][:n].sum(axis=0)
    recv = acc["recv"][:n]
    fees = acc["fees"][:n].sum(axis=0)
    k = (recv > 0).sum(axis=0)
    q = np.percentile(net, [5, 50, 95])
    cap95 = float(np.percentile(fees, 95))
    ev = float(net.mean())
    out = {"N": n, "ev": ev, "se": float(net.std(ddof=1) / np.sqrt(net.size)), "sd": float(net.std(ddof=1)),
           "p5": float(q[0]), "median": float(q[1]), "p95": float(q[2]), "p_net_pos": float((net > 0).mean()),
           "payout_accounts_mean": float(k.mean()), "p_at_least_one_payout": float((k > 0).mean()),
           "lost_fraction_mean": float(1 - k.mean() / n), "p_total_loss": float((recv.sum(axis=0) == 0).mean()),
           "received_mean": float(recv.sum(axis=0).mean()), "fees_mean": float(fees.mean()), "capital_p95": cap95,
           "roc": ev / cap95 if cap95 > 0 else None}
    for w in BANKROLLS:
        x = 1 + net / w
        out[f"log_growth_W{int(w)}"] = float(np.log(x).mean()) if (x > 0).all() else float("-inf")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows, singles = [], []
    for pid, meta in PROGRAMS.items():
        prog = load_program(ROOT / "config" / "prop_economics" / "programs" / f"{pid}.yaml")
        # caja holgada: paga renovaciones y activación de ESA cuenta; max_accounts=1 impide recomprar con ella.
        # Lo que cuesta la apuesta se mide en ``fees`` (compra + renovaciones + activación), no en el presupuesto.
        budget = 1e6
        rpc = RISK_PER_MNQ + meta["cost_rt"]
        start = date(2027, 1, 4)
        n_days = len(session_offsets(start, max(HORIZONS.values())))
        for edge, mu in EDGES.items():
            pool = synthetic_pool(mu_gross_r=mu, rr=1.5, risk_usd=RISK_PER_MNQ, cost_rt=meta["cost_rt"],
                                  n_days=1000, seed=args.seed)
            long_idx = stationary_bootstrap_indices(len(pool), n_days + STAGGER * (max(NS) - 1), args.paths, 1.0,
                                                    args.seed)
            stag = [long_idx[:, j * STAGGER: j * STAGGER + n_days] for j in range(max(NS))]
            indep = [stationary_bootstrap_indices(len(pool), n_days, args.paths, 1.0, args.seed + 1000 * (j + 1))
                     for j in range(max(NS))]
            for prof, risk in PROFILES.items():
                cfg = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=budget, start_date=start,
                                    assume_processing_days=meta["processing"], assume=meta["assume"], max_accounts=1,
                                    sizing=SizingPolicy("fixed", rpc, risk_usd=risk))
                for hname, h in HORIZONS.items():
                    acc = {"indep": account_runs(prog, pool, cfg, indep, h),
                           "stagger": account_runs(prog, pool, cfg, stag, h)}
                    acc["simul"] = {k: np.repeat(v[:1], max(NS), axis=0) for k, v in acc["stagger"].items()}
                    a0 = acc["indep"]
                    pay = a0["recv"] > 0
                    singles.append({"program": pid, "edge": edge, "mu_gross_r": mu, "profile": prof, "risk_usd": risk,
                                    "horizon": hname, "pi_payout": float(pay.mean()),
                                    "m_received_given_payout": float(a0["recv"][pay].mean()) if pay.any() else 0.0,
                                    "c_fees": float(a0["fees"].mean()), "ev_account": float(a0["net"].mean())})
                    s0, s1 = acc["stagger"]["net"][0], acc["stagger"]["net"][1]
                    corr = float(np.corrcoef(s0, s1)[0, 1]) if s0.std() > 0 and s1.std() > 0 else None
                    for mode, a in acc.items():
                        for n in NS:
                            r = portfolio_metrics(a, n)
                            r.update(program=pid, edge=edge, mu_gross_r=mu, profile=prof, risk_usd=risk,
                                     horizon=hname, mode=mode, corr_stagger_pair=corr if mode == "stagger" else None)
                            rows.append(r)
            print(pid, edge, "ok", flush=True)
    out = {"config": {"paths": args.paths, "seed": args.seed, "stagger_sessions": STAGGER, "Ns": NS,
                      "bankrolls": BANKROLLS, "stop_pts": 25, "rr": 1.5, "horizons": HORIZONS,
                      "programs": {k: {"cost_rt": v["cost_rt"], "assume": [list(a) for a in v["assume"]],
                                       "processing": v["processing"]} for k, v in PROGRAMS.items()}},
           "singles": singles, "rows": rows}
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()

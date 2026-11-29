"""FUT-RN-3 · Continuación tras romper un número redondo (xx00) en NQ (docs/futures/research/RN3_spec.md).

Reutiliza ``round_levels`` (velas, ATR, stop, sesiones, salidas y costes de FUT-RN-1) SIN modificarlo. Solo cambia la
señal: una vela de 3 min con cuerpo ≥ 50 % del rango cruza un nivel de apertura a cierre; se entra a favor.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import round_levels as rl

TEST, PLACEBO, INFO = (0.0,), (35.0,), (50.0,)
T_CRIT, N_MIN = 1.6449, 890
SPLIT = rl.SPLIT


def break_signals(b3: pd.DataFrame, sl: np.ndarray, offsets: tuple[float, ...], sessions: set) -> pd.DataFrame:
    """Rupturas de los niveles ``100·k + d`` (d en ``offsets``). Sin desenlaces."""
    o, h, lo, c = (b3[x].to_numpy(dtype=float) for x in ("open", "high", "low", "close"))
    r = h - lo
    up = (c > o) & ((c - o) >= 0.5 * r)
    dn = (c < o) & ((o - c) >= 0.5 * r)
    lvl = np.full(len(o), np.nan)
    side = np.zeros(len(o), dtype=int)
    base = np.floor(o / 100.0) * 100.0
    for d in offsets:
        # alcista: el nivel más cercano por encima de la apertura que el cierre supera
        for k in (0, 1, 2):
            L = base + 100.0 * k + d
            hit = up & (o < L) & (L < c) & np.isnan(lvl)
            lvl = np.where(hit, L, lvl)
            side = np.where(hit, 1, side)
        # bajista: el nivel más cercano por debajo de la apertura que el cierre rompe
        for k in (0, -1, -2):
            L = base + 100.0 * k + d
            hit = dn & (o > L) & (L > c) & np.isnan(lvl)
            lvl = np.where(hit, L, lvl)
            side = np.where(hit, -1, side)
    t = b3.index.time
    in_win = (t >= rl.WIN_START) & (t <= rl.WIN_LAST)
    dates = b3.index.date
    in_sess = np.array([d in sessions for d in dates])
    keep = (side != 0) & in_win & in_sess
    idx = np.flatnonzero(keep)
    return pd.DataFrame({"i": idx, "time": b3.index[idx], "session": dates[idx], "side": side[idx],
                         "level": lvl[idx], "sl": sl[idx]})


def count(m1: pd.DataFrame) -> dict:
    b3, sl, sessions = rl.prepare(m1)
    out = {"sessions_valid": len(sessions), "sets": {}}
    for name, offs in (("RN3-00", TEST), ("RN3-35", PLACEBO), ("RN3-50", INFO)):
        sig = break_signals(b3, sl, offs, sessions)
        by_year = sig.groupby(pd.to_datetime(sig["time"]).dt.year).size().to_dict() if len(sig) else {}
        out["sets"][name] = {"signals": int(len(sig)), "by_year": {int(k): int(v) for k, v in by_year.items()}}
    return out


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    b3, sl, sessions = rl.prepare(m1)
    res, trades = {}, {}
    for name, offs in (("RN3-00", TEST), ("RN3-35", PLACEBO), ("RN3-50", INFO)):
        sig = break_signals(b3, sl, offs, sessions)
        tr = rl.simulate(b3, sig, 1)
        trades[name] = (sig, tr)
        res[name] = rl._summary(tr)
    sig, tr = trades["RN3-00"]
    main, plac = res["RN3-00"], res["RN3-35"]
    if main["n"] < 3:
        return {"verdict": "Sin datos", **res}
    tr2 = rl.simulate(b3, sig, 2)
    tr4 = rl.simulate(b3, sig, 4)
    first = tr.loc[tr["session"] < SPLIT, "r_net"]
    second = tr.loc[tr["session"] >= SPLIT, "r_net"]
    se1, se2 = main["se_hac"], plac.get("se_hac")
    t_diff = ((main["mean_r"] - plac["mean_r"]) / np.sqrt(se1 ** 2 + se2 ** 2)
              if se1 and se2 and plac["mean_r"] is not None else None)
    out = {**res, "t_diff_vs_placebo": t_diff, "mean_r_2ticks": float(tr2["r_net"].mean()),
           "mean_r_4ticks_info": float(tr4["r_net"].mean()),
           "mean_first": float(first.mean()) if len(first) else None,
           "mean_second": float(second.mean()) if len(second) else None,
           "mde_r": float((t_crit + 0.8416) * main["sd_r"] / np.sqrt(main["n"])), "t_crit": t_crit, "n_min": n_min}
    if main["n"] < n_min:
        out["verdict"] = "sin potencia (n < n mínimo)"
    elif main["t_hac"] < t_crit:
        out["verdict"] = "rechazada"
    elif t_diff is None or t_diff < t_crit:
        out["verdict"] = "rechazada: no supera al placebo"
    elif out["mean_r_2ticks"] <= 0:
        out["verdict"] = "rechazada por costes"
    elif out["mean_first"] is None or out["mean_second"] is None or np.sign(out["mean_first"]) != np.sign(out["mean_second"]):
        out["verdict"] = "inconclusa"
    else:
        out["verdict"] = "candidata"
    return out

"""FUT-ST-1 · Análisis de etapas de Weinstein (Ted Zack) como filtro de dirección del día en NQ
(docs/futures/research/CF_ST1_spec.md).

Etapa de la semana anterior con medias simples semanales de 10, 30 y 40 semanas: etapa 2 → largo de 9:30 a 15:55,
etapa 4 → corto, etapas 1 y 3 → fuera. Sin stop (es un filtro de dirección, no un modelo de entrada). Unidad de
riesgo: el rango medio de la sesión regular de los 14 días anteriores. Costes de MNQ como en el resto de familias.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import m1_exec as mx

OPEN, CLOSE = mx.T(9, 30), mx.T(15, 54)
RTH_END = mx.T(16, 0)
ATR_N = 14
T_CRIT, N_MIN = 1.6449, 1400


def stages(wc: np.ndarray) -> np.ndarray:
    """2 = tendencia alcista, 4 = bajista, 0 = base o techo (etapas 1 y 3)."""
    s = pd.Series(wc, dtype=float)
    s10, s30, s40 = s.rolling(10).mean(), s.rolling(30).mean(), s.rolling(40).mean()
    sl30 = s30.diff()
    st2 = (s > s10) & (s10 > s30) & (s30 > s40) & (sl30 > 0)
    st4 = (s < s10) & (s10 < s30) & (s30 < s40) & (sl30 < 0)
    return np.where(st2.to_numpy(), 2, np.where(st4.to_numpy(), 4, 0))


def _days(d: mx.Days) -> pd.DataFrame:
    """Por día válido: posición (por la etapa de la semana anterior), apertura 9:30, cierre 15:55 y unidad ATR."""
    _, _, cl = mx.daily(d)
    week = (d.order + 3) // 7                       # semanas de lunes a domingo
    wk, last = np.unique(week[::-1], return_index=True)
    wclose = cl[len(cl) - 1 - last]                 # cierre del último día de cada semana
    st = stages(wclose)
    rows = []
    rngs: list[float] = []
    for p, t in enumerate(d.order):
        t = int(t)
        i0, i1 = int(d.i0[p]), int(d.i1[p])
        a, b = mx.first_at(d, i0, i1, OPEN), mx.first_at(d, i0, i1, RTH_END)
        if t not in d.sessions or b - a < 300 or d.tdm[a] != OPEN:
            continue
        k = mx.last_at(d, i0, i1, CLOSE)
        prev = int(np.searchsorted(wk, week[p], side="left")) - 1
        atr = float(np.mean(rngs[-ATR_N:])) if len(rngs) >= ATR_N else None
        if prev >= 0 and atr:
            pos = {2: 1, 4: -1}.get(int(st[prev]), 0)
            rows.append({"day": mx.to_day(t), "pos": pos, "stage": int(st[prev]), "g": d.c[k] - d.o[a], "atr": atr})
        rngs.append(float(d.h[a:b].max() - d.l[a:b].min()))
    return pd.DataFrame(rows)


def count(m1: pd.DataFrame) -> dict:
    df = _days(mx.build(m1))
    return {"days": int(len(df)), "stage2": int((df["stage"] == 2).sum()), "stage4": int((df["stage"] == 4).sum()),
            "flat": int((df["stage"] == 0).sum()), "in_position": int((df["pos"] != 0).sum())}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    from . import round_levels as rl

    df = _days(mx.build(m1))
    inpos = df[df["pos"] != 0]
    tr = pd.DataFrame({"day": inpos["day"], "side": inpos["pos"], "entry": np.nan, "exit": np.nan, "how": "time",
                       "gross_pts": inpos["pos"] * inpos["g"], "risk_pts": inpos["atr"]})
    # (b) la etapa 2 debe dar días mejores que el resto: diferencia de medias de g/ATR (largo), t con EE HAC
    gn = (df["g"] / df["atr"]).to_numpy()
    m2 = (df["stage"] == 2).to_numpy()
    s_in = rl._summary(pd.DataFrame({"r_net": gn[m2]}))
    s_out = rl._summary(pd.DataFrame({"r_net": gn[~m2]}))
    t_diff = None
    if s_in.get("se_hac") and s_out.get("se_hac"):
        t_diff = float((s_in["mean_r"] - s_out["mean_r"]) / np.sqrt(s_in["se_hac"] ** 2 + s_out["se_hac"] ** 2))
    out = mx.judge(tr.reset_index(drop=True), t_crit=t_crit, n_min=n_min,
                   extra=(t_diff, "la etapa 2 no da días mejores que el resto"))
    out.update({"t_diff_stage2_vs_rest": t_diff, "stage2_mean_g_atr": s_in["mean_r"], "rest_mean_g_atr": s_out["mean_r"],
                "days": int(len(df)), "days_stage2": int(m2.sum()), "days_stage4": int((df["stage"] == 4).sum()),
                "always_long_mean_g_atr": float(gn.mean())})
    return out

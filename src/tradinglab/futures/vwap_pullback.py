"""FUT-VW-1 · Retroceso al VWAP a favor de la tendencia (parte de gráfico del método de Matías), NQ
(docs/futures/research/CF_VW1_spec.md). Sin Bookmap ni order flow: no tenemos esos datos.

Sesgo: las 24 velas de 5 min anteriores (2 h) cerraron todas del mismo lado del VWAP del día (anclado a las 18:00).
Señal: una vela de 5 min toca el VWAP, cierra del lado de la tendencia y deja mecha ≥ 50 % del rango en contra.
Entrada a mercado en el minuto siguiente; stop = el adaptativo de FUT-RN-1 (0,8 · ATR de 10 min, 15-45 puntos);
objetivo 2 · stop; punto de equilibrio al tocar +1 · stop; máximo 3 operaciones al día, una a la vez.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import m1_exec as mx
from . import round_levels as rl

WIN = (mx.T(3, 0), mx.T(11, 30))
EXIT = mx.T(15, 54)
LOOK, RR, MAX_DAY, WICK = 24, 2.0, 3, 0.5
T_CRIT, N_MIN = 1.6449, 1000
BAR_NS = 5 * mx.MIN_NS


def vwap(d: mx.Days) -> np.ndarray:
    """VWAP de cada minuto con el precio típico, acumulado desde el inicio del día de negociación."""
    pv = (d.h + d.l + d.c) / 3.0 * d.v
    cpv, cv = np.cumsum(pv), np.cumsum(d.v)
    d0 = np.repeat(d.i0, d.i1 - d.i0)
    bpv = np.where(d0 > 0, cpv[np.maximum(d0 - 1, 0)], 0.0)
    bv = np.where(d0 > 0, cv[np.maximum(d0 - 1, 0)], 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(cv - bv > 0, (cpv - bpv) / (cv - bv), np.nan)


def vw_signals(o, h, lo, c, vw, tdm, ns) -> tuple[np.ndarray, np.ndarray]:
    """Velas de 5 min con señal y su lado (+1 largo, −1 corto). Sin desenlaces."""
    above = (c > vw).astype(int)          # una comparación con NaN da False
    below = (c < vw).astype(int)
    ca, cb = np.concatenate(([0], np.cumsum(above))), np.concatenate(([0], np.cumsum(below)))
    n = len(c)
    j = np.arange(n)
    ok = j >= LOOK
    jj = np.where(ok, j, LOOK)
    prev_a = ca[jj] - ca[jj - LOOK]
    prev_b = cb[jj] - cb[jj - LOOK]
    contiguous = ok & ((ns[jj] - ns[jj - LOOK]) == LOOK * BAR_NS)
    rng = h - lo
    win = (tdm >= WIN[0]) & (tdm < WIN[1]) & (rng > 0) & ~np.isnan(vw)
    lw = np.minimum(o, c) - lo
    uw = h - np.maximum(o, c)
    longs = contiguous & (prev_a == LOOK) & (lo <= vw) & (c > vw) & (lw >= WICK * rng) & win
    shorts = contiguous & (prev_b == LOOK) & (h >= vw) & (c < vw) & (uw >= WICK * rng) & win
    idx = np.flatnonzero(longs | shorts)
    return idx, np.where(longs[idx], 1, -1)


def _prep(m1: pd.DataFrame):
    d = mx.build(m1)
    b5 = mx.bars(d, 5)
    vw_min = vwap(d)
    vw5 = vw_min[b5.i1]
    j, side = vw_signals(b5.o, b5.h, b5.l, b5.c, vw5, b5.tdm, b5.ns)
    keep = np.array([int(t) in d.sessions for t in b5.td[j]], dtype=bool) if len(j) else np.zeros(0, bool)
    return d, b5, j[keep], side[keep]


def count(m1: pd.DataFrame) -> dict:
    d, b5, j, side = _prep(m1)
    years = pd.Series([str(mx.to_day(t))[:4] for t in b5.td[j]]).value_counts().sort_index().to_dict() if len(j) else {}
    return {"sessions_valid": len(d.sessions), "signals": int(len(j)), "long": int((side > 0).sum()),
            "short": int((side < 0).sum()), "by_year": {int(k): int(v) for k, v in years.items()}}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    d, b5, j, side = _prep(m1)
    b10 = rl.aggregate(m1, 10)
    idx5 = pd.DatetimeIndex(pd.to_datetime(b5.ns, utc=True)).tz_convert(rl.NY)
    sl5 = rl.stop_points(rl.atr_for(pd.DataFrame(index=idx5), b10))
    pos = {int(t): p for p, t in enumerate(d.order)}
    rows, last_td, n_today, free = [], None, 0, -1
    for jj, sd in zip(j, side):
        t = int(b5.td[jj])
        if t != last_td:
            last_td, n_today = t, 0
        if n_today >= MAX_DAY:
            continue
        k = int(b5.i1[jj]) + 1
        p = pos[t]
        i0, i1 = int(d.i0[p]), int(d.i1[p])
        k_last = mx.last_at(d, i0, i1, EXIT)
        if k <= free or k > k_last or d.ns[k] - d.ns[k - 1] != mx.MIN_NS:
            continue
        sl = float(sl5[jj])
        entry = d.o[k]
        stop, target, be = entry - sd * sl, entry + sd * RR * sl, entry + sd * sl
        px, kx, how = mx.exec_trade(d, k, k_last, int(sd), entry, stop, target, be_level=be, be_touch=True)
        rows.append({"day": mx.to_day(t), "side": int(sd), "entry": entry, "exit": px, "how": how,
                     "gross_pts": sd * (px - entry), "risk_pts": sl})
        n_today, free = n_today + 1, kx
    tr = mx.trades_frame(rows)
    out = mx.judge(tr, t_crit=t_crit, n_min=n_min)
    out["signals"] = int(len(j))
    out["by_exit"] = tr["how"].value_counts().to_dict() if len(tr) else {}
    return out

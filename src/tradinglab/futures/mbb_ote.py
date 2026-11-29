"""FUT-MM-1 · Modelo «market maker» + entrada OTE de MBB, mecanizado para NQ (docs/futures/research/CF_MM1_spec.md).

Sesgo diario (cierre de ayer frente a su media de 20 días) → barrido del máximo/mínimo de ayer → ruptura con
desplazamiento en 15 min (MSS) → orden límite en el 62 % del tramo, stop en el 90 %, objetivo en el 0 %, punto de
equilibrio cuando una vela de 15 min cierra más allá del 20 %. Ejecución y costes en ``m1_exec``.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import m1_exec as mx

SWEEP_FROM, WIN_END, MSS_FROM = mx.T(2, 0), mx.T(11, 30), mx.T(8, 0)
FILL_LAST, EXIT = mx.T(11, 59), mx.T(15, 54)
ENTRY_F, STOP_F, BE_F = 0.62, 0.90, 0.20
MIN_RISK, MIN_RISK_FILL, SMA_N, REF_BARS = 10.0, 5.0, 20, 4
T_CRIT, N_MIN = 1.6449, 540


def levels(d: mx.Days) -> dict:
    """Para cada día con 20 días previos: (máximo de ayer, mínimo de ayer, sesgo −1/0/+1)."""
    hi, lo, cl = mx.daily(d)
    out = {}
    for p in range(SMA_N, len(d.order)):
        sma = cl[p - SMA_N:p].mean()
        out[int(d.order[p])] = (hi[p - 1], lo[p - 1], int(np.sign(cl[p - 1] - sma)))
    return out


def mm_setup(o, h, lo, c, tdm, level: float, side: int):
    """Barrido de ``level`` y MSS con desplazamiento en velas de 15 min del día. Sin desenlaces.

    Devuelve (vela del MSS, extremo del barrido, vela del extremo) o None."""
    sw = np.flatnonzero(h > level) if side < 0 else np.flatnonzero(lo < level)
    if not len(sw):
        return None
    s = int(sw[0])
    if not (SWEEP_FROM <= tdm[s] < WIN_END):
        return None
    ext, hb = (h[s] if side < 0 else lo[s]), s
    for j in range(s + 1, len(o)):
        if tdm[j] >= WIN_END:
            return None
        if (side < 0 and h[j] > ext) or (side > 0 and lo[j] < ext):
            ext, hb = (h[j] if side < 0 else lo[j]), j
            continue
        a = max(0, hb - REF_BARS)
        if hb - a < 1:
            continue
        rng = h[j] - lo[j]
        if side < 0:
            ref = lo[a:hb].min()
            disp = c[j] < ref and c[j] < o[j] and (o[j] - c[j]) >= 0.5 * rng
        else:
            ref = h[a:hb].max()
            disp = c[j] > ref and c[j] > o[j] and (c[j] - o[j]) >= 0.5 * rng
        if disp:
            return (j, float(ext), hb) if tdm[j] >= MSS_FROM else None
    return None


def mm_fill(d, k_start: int, k_last: int, side: int, one: float, zero: float):
    """Orden límite en el 62 % que se recalcula con cada nuevo extremo del tramo. Devuelve el llenado o None."""
    for k in range(k_start, k_last + 1):
        rng = abs(one - zero)
        e = zero + ENTRY_F * (one - zero)
        if (STOP_F - ENTRY_F) * rng >= MIN_RISK:
            hit = d.h[k] >= e if side < 0 else d.l[k] <= e
            if hit:
                fill = max(e, d.o[k]) if side < 0 else min(e, d.o[k])
                stop = zero + STOP_F * (one - zero)
                if abs(stop - fill) < MIN_RISK_FILL or (side < 0 and fill >= stop) or (side > 0 and fill <= stop):
                    return None
                return k, float(fill), float(stop), float(zero), float(zero + BE_F * (one - zero))
        zero = min(zero, d.l[k]) if side < 0 else max(zero, d.h[k])
    return None


def _days(d: mx.Days):
    b15 = mx.bars(d, 15)
    starts = np.searchsorted(b15.td, d.order, side="left")
    ends = np.searchsorted(b15.td, d.order, side="right")
    return b15, {int(t): (int(a), int(b)) for t, a, b in zip(d.order, starts, ends)}


def setups(d: mx.Days) -> list[dict]:
    lv = levels(d)
    b15, span = _days(d)
    out = []
    for p, t in enumerate(d.order):
        t = int(t)
        if t not in d.sessions or t not in lv:
            continue
        pdh, pdl, bias = lv[t]
        if bias == 0:
            continue
        a, b = span[t]
        side = -1 if bias < 0 else 1
        r = mm_setup(b15.o[a:b], b15.h[a:b], b15.l[a:b], b15.c[a:b], b15.tdm[a:b], pdh if side < 0 else pdl, side)
        if r is None:
            continue
        j, ext, hb = r
        zero = b15.l[a + hb:a + j + 1].min() if side < 0 else b15.h[a + hb:a + j + 1].max()
        out.append({"td": t, "p": p, "side": side, "one": ext, "zero": float(zero), "k_start": int(b15.i1[a + j]) + 1})
    return out


def count(m1: pd.DataFrame) -> dict:
    d = mx.build(m1)
    ss = setups(d)
    years = pd.Series([str(mx.to_day(s["td"]))[:4] for s in ss]).value_counts().sort_index().to_dict() if ss else {}
    return {"sessions_valid": len(d.sessions), "setups": len(ss), "long": sum(s["side"] > 0 for s in ss),
            "short": sum(s["side"] < 0 for s in ss), "by_year": {int(k): int(v) for k, v in years.items()}}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    d = mx.build(m1)
    ss = setups(d)
    mask15 = (d.tdm % 15) == 14
    rows = []
    for s in ss:
        i0, i1 = int(d.i0[s["p"]]), int(d.i1[s["p"]])
        if s["k_start"] >= i1:
            continue
        k_fill_last = mx.last_at(d, i0, i1, FILL_LAST)
        f = mm_fill(d, s["k_start"], k_fill_last, s["side"], s["one"], s["zero"])
        if f is None:
            continue
        k, fill, stop, target, be = f
        k_last = mx.last_at(d, i0, i1, EXIT)
        px, _, how = mx.exec_trade(d, k, k_last, s["side"], fill, stop, target, be_level=be, be_touch=False,
                                   be_mask=mask15)
        rows.append({"day": mx.to_day(s["td"]), "side": s["side"], "entry": fill, "exit": px, "how": how,
                     "gross_pts": s["side"] * (px - fill), "risk_pts": abs(stop - fill)})
    tr = mx.trades_frame(rows)
    out = mx.judge(tr, t_crit=t_crit, n_min=n_min)
    out["setups"], out["fills"] = len(ss), int(len(tr))
    out["by_exit"] = tr["how"].value_counts().to_dict() if len(tr) else {}
    return out

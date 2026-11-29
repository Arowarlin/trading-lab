"""FUT-FP-1 · «Fair price theory»: vuelta del NQ al precio de apertura de las 9:30 (docs/futures/research/CF_FP1_spec.md).

Tras la apertura, el precio se aleja del precio de las 9:30. Cuando, después del extremo de la sesión, salen 3 velas de
1 min seguidas hacia la apertura con cuerpo ≥ 50 % del rango (mechas pequeñas), se entra en el minuto siguiente hacia la
apertura. Objetivo: el 90 % del camino de vuelta (por debajo del nivel, como dice el autor). Riesgo: objetivo / 1,5.
Máximo 2 operaciones al día, una a la vez. Ejecución y costes en ``m1_exec``.
"""

from __future__ import annotations

import pandas as pd

from . import m1_exec as mx

OPEN, ENTRY_FROM, ENTRY_LAST, EXIT = mx.T(9, 30), mx.T(9, 33), mx.T(10, 59), mx.T(15, 54)
N_CANDLES, BODY, TP_F, RR, MIN_RISK, MAX_DAY = 3, 0.5, 0.9, 1.5, 5.0, 2
T_CRIT, N_MIN = 1.6449, 800


def fp_signals(o, h, lo, c, tdm, ref: float) -> list[tuple[int, int]]:
    """(minuto de la tercera vela de la racha, lado). Los arrays empiezan en el minuto de las 9:30. Sin desenlaces."""
    out, low, high, up, dn = [], lo[0], h[0], 0, 0
    for k in range(1, len(c)):
        rng = h[k] - lo[k]
        bull = c[k] > o[k] and (c[k] - o[k]) >= BODY * rng
        bear = c[k] < o[k] and (o[k] - c[k]) >= BODY * rng
        if lo[k] < low:
            low, up = lo[k], 0
        else:
            up = up + 1 if bull else 0
        if h[k] > high:
            high, dn = h[k], 0
        else:
            dn = dn + 1 if bear else 0
        if ENTRY_FROM <= tdm[k] + 1 <= ENTRY_LAST + 1:
            if up >= N_CANDLES and c[k] < ref:
                out.append((k, 1))
                up = 0
            elif dn >= N_CANDLES and c[k] > ref:
                out.append((k, -1))
                dn = 0
    return out


def _signals(d: mx.Days) -> list[dict]:
    out = []
    for p, t in enumerate(d.order):
        t = int(t)
        if t not in d.sessions:
            continue
        i0, i1 = int(d.i0[p]), int(d.i1[p])
        a = mx.first_at(d, i0, i1, OPEN)
        if a >= i1 or d.tdm[a] != OPEN:
            continue
        b = mx.last_at(d, i0, i1, ENTRY_LAST) + 1
        ref = float(d.o[a])
        for k, side in fp_signals(d.o[a:b], d.h[a:b], d.l[a:b], d.c[a:b], d.tdm[a:b], ref):
            ke = a + k + 1
            if ke >= i1 or d.ns[ke] - d.ns[ke - 1] != mx.MIN_NS or d.tdm[ke] > ENTRY_LAST:
                continue
            e = float(d.o[ke])
            gap = side * (ref - e)
            risk = TP_F * gap / RR
            if gap <= 0 or risk < MIN_RISK:
                continue
            out.append({"td": t, "p": p, "k": ke, "side": side, "entry": e, "target": e + side * TP_F * gap,
                        "stop": e - side * risk})
    return out


def count(m1: pd.DataFrame) -> dict:
    d = mx.build(m1)
    ss = _signals(d)
    years = pd.Series([str(mx.to_day(s["td"]))[:4] for s in ss]).value_counts().sort_index().to_dict() if ss else {}
    return {"sessions_valid": len(d.sessions), "signals": len(ss), "long": sum(s["side"] > 0 for s in ss),
            "short": sum(s["side"] < 0 for s in ss), "by_year": {int(k): int(v) for k, v in years.items()}}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    d = mx.build(m1)
    ss = _signals(d)
    rows, last_td, n_today, free = [], None, 0, -1
    for s in ss:
        if s["td"] != last_td:
            last_td, n_today = s["td"], 0
        p, k = s["p"], s["k"]
        k_last = mx.last_at(d, int(d.i0[p]), int(d.i1[p]), EXIT)
        if n_today >= MAX_DAY or k <= free or k > k_last:
            continue
        sd, e = s["side"], s["entry"]
        px, kx, how = mx.exec_trade(d, k, k_last, sd, e, s["stop"], s["target"])
        rows.append({"day": mx.to_day(s["td"]), "side": sd, "entry": e, "exit": px, "how": how,
                     "gross_pts": sd * (px - e), "risk_pts": abs(e - s["stop"])})
        n_today, free = n_today + 1, kx
    tr = mx.trades_frame(rows)
    out = mx.judge(tr, t_crit=t_crit, n_min=n_min)
    out["signals"] = len(ss)
    out["by_exit"] = tr["how"].value_counts().to_dict() if len(tr) else {}
    return out

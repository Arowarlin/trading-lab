"""FUT-VA-1 · Subasta fallida fuera del área de valor de ayer y vuelta al POC (modelo 2 de Fabio Valentini), NQ
(docs/futures/research/CF_VA1_spec.md). Sin order flow (burbujas, CVD): no tenemos esos datos.

Perfil de volumen de la sesión regular de ayer (9:30-15:59, volumen de cada minuto repartido por igual entre los
ticks de su rango): POC y área de valor del 70 %. En Londres (velas de 5 min de 3:00 a 8:59) una vela cierra fuera del
área de valor y otra posterior cierra dentro: se entra a favor de la vuelta en el minuto siguiente, stop 1 tick por
dentro del extremo de la escapada, objetivo el POC, punto de equilibrio al tocar +1 R, salida a las 9:25.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import m1_exec as mx

WIN = (mx.T(3, 0), mx.T(9, 0))
EXIT = mx.T(9, 24)
RTH = (mx.T(9, 30), mx.T(16, 0))
VA_PCT, MIN_RISK, MIN_RR, MAX_DAY, MIN_RTH_MIN = 0.70, 5.0, 1.0, 3, 300
T_CRIT, N_MIN = 1.6449, 750


def profile(lo: np.ndarray, hi: np.ndarray, vol: np.ndarray) -> tuple[float, float, float]:
    """(POC, VAL, VAH) por ticks de 0,25. Empates: el POC más bajo; al ampliar, gana el lado de arriba."""
    lt = np.round(lo / mx.TICK).astype(np.int64)
    ht = np.round(hi / mx.TICK).astype(np.int64)
    base = int(lt.min())
    size = int(ht.max()) - base + 1
    w = vol / (ht - lt + 1)
    diff = np.zeros(size + 1)
    np.add.at(diff, lt - base, w)
    np.add.at(diff, ht - base + 1, -w)
    arr = np.cumsum(diff)[:size]
    poc = int(np.argmax(arr))
    total, acc, a, b = arr.sum(), arr[poc], poc, poc
    while acc < VA_PCT * total:
        up = arr[b + 1] if b + 1 < size else -1.0
        dn = arr[a - 1] if a > 0 else -1.0
        if up < 0 and dn < 0:
            break
        if up >= dn:
            b += 1
            acc += up
        else:
            a -= 1
            acc += dn
    return (base + poc) * mx.TICK, (base + a) * mx.TICK, (base + b) * mx.TICK


def va_signals(h, lo, c, tdm, val: float, vah: float) -> list[tuple[int, int, float]]:
    """(vela, lado, stop) de cada subasta fallida. Recorre el día desde las 18:00; señales solo en la ventana."""
    out, up, dn, xh, xl = [], False, False, -np.inf, np.inf
    for j in range(len(c)):
        if up:
            xh = max(xh, h[j])
            if c[j] < vah:
                if WIN[0] <= tdm[j] < WIN[1]:
                    out.append((j, -1, float(xh - mx.TICK)))
                up = False
        elif c[j] > vah:
            up, xh = True, h[j]
        if dn:
            xl = min(xl, lo[j])
            if c[j] > val:
                if WIN[0] <= tdm[j] < WIN[1]:
                    out.append((j, 1, float(xl + mx.TICK)))
                dn = False
        elif c[j] < val:
            dn, xl = True, lo[j]
    return out


def _signals(d: mx.Days):
    b5 = mx.bars(d, 5)
    starts = np.searchsorted(b5.td, d.order, side="left")
    ends = np.searchsorted(b5.td, d.order, side="right")
    out = []
    for p in range(1, len(d.order)):
        t = int(d.order[p])
        if t not in d.sessions:
            continue
        q0, q1 = int(d.i0[p - 1]), int(d.i1[p - 1])
        r0, r1 = mx.first_at(d, q0, q1, RTH[0]), mx.first_at(d, q0, q1, RTH[1])
        if r1 - r0 < MIN_RTH_MIN:
            continue
        poc, val, vah = profile(d.l[r0:r1], d.h[r0:r1], d.v[r0:r1])
        a, b = int(starts[p]), int(ends[p])
        for j, side, stop in va_signals(b5.h[a:b], b5.l[a:b], b5.c[a:b], b5.tdm[a:b], val, vah):
            k = int(b5.i1[a + j]) + 1
            if k >= int(d.i1[p]) or d.ns[k] - d.ns[k - 1] != mx.MIN_NS:
                continue
            entry = d.o[k]
            risk, reward = side * (entry - stop), side * (poc - entry)
            if risk < MIN_RISK or reward < MIN_RR * risk:
                continue
            out.append({"td": t, "p": p, "k": k, "side": side, "entry": float(entry), "stop": stop, "poc": float(poc)})
    return d, out


def count(m1: pd.DataFrame) -> dict:
    d, ss = _signals(mx.build(m1))
    years = pd.Series([str(mx.to_day(s["td"]))[:4] for s in ss]).value_counts().sort_index().to_dict() if ss else {}
    return {"sessions_valid": len(d.sessions), "signals": len(ss), "long": sum(s["side"] > 0 for s in ss),
            "short": sum(s["side"] < 0 for s in ss), "by_year": {int(k): int(v) for k, v in years.items()}}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    d, ss = _signals(mx.build(m1))
    rows, last_td, n_today, free = [], None, 0, -1
    for s in ss:
        if s["td"] != last_td:
            last_td, n_today = s["td"], 0
        p, k = s["p"], s["k"]
        k_last = mx.last_at(d, int(d.i0[p]), int(d.i1[p]), EXIT)
        if n_today >= MAX_DAY or k <= free or k > k_last:
            continue
        sd, e, st = s["side"], s["entry"], s["stop"]
        risk = sd * (e - st)
        px, kx, how = mx.exec_trade(d, k, k_last, sd, e, st, s["poc"], be_level=e + sd * risk, be_touch=True)
        rows.append({"day": mx.to_day(s["td"]), "side": sd, "entry": e, "exit": px, "how": how,
                     "gross_pts": sd * (px - e), "risk_pts": risk})
        n_today, free = n_today + 1, kx
    tr = mx.trades_frame(rows)
    out = mx.judge(tr, t_crit=t_crit, n_min=n_min)
    out["signals"] = len(ss)
    out["by_exit"] = tr["how"].value_counts().to_dict() if len(tr) else {}
    return out

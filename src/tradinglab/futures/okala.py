"""FUT-RN-2 · Port fiel de «Estrategia 80/20 · Modelo Okala» v4 (docs/futures/research/RN2_spec.md §4).

Velas de 3 min de NQ (todas las horas), valor del punto de MNQ. Cada regla y valor por defecto es el de
``integrations/tradingview/Estrategia_8020_Okala_v4.pine``. Los llenados siguen la convención del laboratorio
(objetivo atravesado en 1 tick, el stop gana si la vela toca los dos), más prudente que el emulador de TradingView.
El OOS-2 no se lee (``round_levels.load_m1``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import time

import numpy as np
import pandas as pd

from .research_b import newey_west_t
from .round_levels import aggregate, atr_for, stop_points, valid_sessions

TICK, PV = 0.25, 2.0
COMM_SIDE, SLIP_USD_TICK = 0.61, 0.50
LEVELS = (20.0, 80.0)
TOUCH, PIERCE_MIN = 3.0, 5.0
TP1R, TP2R, TP3R, TP3MAXR = 1.5, 3.0, 5.0, 8.0
RISK = {"A+": 500.0, "B": 425.0, "C": 350.0}
MAX_QTY, DAILY_LOSS, MAX_LOSSES = 20, 1000.0, 3
MIN_CONF, COOLDOWN, LOSS_COOL, MAX_BARS = 2, 3, 15, 60
CAP_PTS, CAP_LOOK, WICK, BODY, FORK_TOL, H_LOOK = 50.0, 6, 0.5, 0.35, 3.0, 8
CROSS_BODY, CROSS_GAP, REP_TOL, REP_BODY, MAG_MAX = 0.8, 1.0, 0.25, 0.3, 40
WIN_START, WIN_LAST = time(9, 30), time(11, 57)
NEWS = ((time(8, 28), time(8, 35)), (time(9, 58), time(10, 3)))
SPLIT = pd.Timestamp("2017-01-01").date()
T_CRIT, N_MIN = 1.6449, 1045


def f_split(n: int) -> tuple[int, int, int]:
    q1 = n - n // 2
    r = n - q1
    q2 = r // 2 if r >= 2 else 0
    return q1, q2, r - q2


def qty(grade: str, sl: float) -> int:
    return min(MAX_QTY, int(math.floor(RISK[grade] / (sl * PV) + 1e-9)))


def near_level(p: float, tol: float) -> bool:
    base = math.floor(p / 100.0) * 100.0
    return any(abs(p - (base + 100.0 * k + d)) <= tol for k in (-1, 0, 1) for d in LEVELS)


def find_levels(o, h, lo, c, sl) -> tuple[np.ndarray, np.ndarray]:
    """f_findLevel de la v4 (niveles 20/80) para todas las velas."""
    r = h - lo
    pierce = np.maximum(PIERCE_MIN, 0.25 * sl)
    long_lvl = np.full(len(o), np.nan)
    short_lvl = np.full(len(o), np.nan)
    base_l = np.floor(lo / 100.0) * 100.0
    base_h = np.floor(h / 100.0) * 100.0
    for k in (-1, 0, 1):
        for d in LEVELS:
            L = base_l + 100.0 * k + d
            hit = (lo <= L + TOUCH) & (lo >= L - pierce) & (o > L) & (c > L) & ((c - lo) >= 0.5 * r)
            long_lvl = np.where(np.isnan(long_lvl) & hit, L, long_lvl)
            S = base_h + 100.0 * k + d
            hit_s = (h >= S - TOUCH) & (h <= S + pierce) & (o < S) & (c < S) & ((h - c) >= 0.5 * r)
            short_lvl = np.where(np.isnan(short_lvl) & hit_s, S, short_lvl)
    return long_lvl, short_lvl


def _last_true(mask: np.ndarray) -> np.ndarray:
    idx = np.where(mask, np.arange(mask.size), -1)
    return np.maximum.accumulate(idx)


def features(b3: pd.DataFrame, sl: np.ndarray) -> dict:
    o, h, lo, c = (b3[x].to_numpy(dtype=float) for x in ("open", "high", "low", "close"))
    prev_c = np.r_[np.nan, c[:-1]]
    tr = np.nanmax(np.vstack([h - lo, np.abs(h - prev_c), np.abs(lo - prev_c)]), axis=0)
    atr = pd.Series(tr).ewm(alpha=1.0 / 14, adjust=False).mean().to_numpy()
    rng, body = h - lo, np.abs(c - o)
    o1, h1, l1, c1 = (np.r_[np.nan, x[:-1]] for x in (o, h, lo, c))
    rng1 = h1 - l1
    init_l = (rng1 > 0) & ((np.minimum(o1, c1) - l1) >= WICK * rng1) & (np.abs(c1 - o1) <= BODY * rng1)
    init_s = (rng1 > 0) & ((h1 - np.maximum(o1, c1)) >= WICK * rng1) & (np.abs(c1 - o1) <= BODY * rng1)
    hh6 = pd.Series(h).rolling(CAP_LOOK).max().shift(1).to_numpy()
    ll6 = pd.Series(lo).rolling(CAP_LOOK).min().shift(1).to_numpy()
    fork_l = init_l & ((hh6 - l1) >= CAP_PTS) & (lo >= l1) & (lo <= l1 + FORK_TOL) & (h > h1) & (c > o)
    fork_s = init_s & ((h1 - ll6) >= CAP_PTS) & (h <= h1) & (h >= h1 - FORK_TOL) & (lo < l1) & (c < o)
    up_rej = (rng > 0.5 * atr) & ((h - np.maximum(o, c)) >= WICK * rng)
    dn_rej = (rng > 0.5 * atr) & ((np.minimum(o, c) - lo) >= WICK * rng)
    lu, ld = _last_true(up_rej), _last_true(dn_rej)
    i = np.arange(len(o))
    bs_up, bs_dn = i - lu, i - ld
    h_short = (lu >= 0) & (bs_up >= 1) & (bs_up <= H_LOOK) & (h < h[np.maximum(lu, 0)]) & (c < o)
    h_long = (ld >= 0) & (bs_dn >= 1) & (bs_dn <= H_LOOK) & (lo > lo[np.maximum(ld, 0)]) & (c > o)
    strong_bull = (c > o) & (body >= CROSS_BODY * atr)
    strong_bear = (c < o) & (body >= CROSS_BODY * atr)
    sb1, sr1 = np.r_[False, strong_bull[:-1]], np.r_[False, strong_bear[:-1]]
    lvl_l, lvl_s = find_levels(o, h, lo, c, sl)
    return {"o": o, "h": h, "l": lo, "c": c, "atr": atr, "fork_l": fork_l, "fork_s": fork_s, "h_long": h_long,
            "h_short": h_short, "rep_up": (c < o) & ((h - o) <= REP_TOL) & (body >= REP_BODY * atr),
            "rep_dn": (c > o) & ((o - lo) <= REP_TOL) & (body >= REP_BODY * atr),
            "cross_up": strong_bull & sb1 & (np.abs(o - c1) <= CROSS_GAP),
            "cross_dn": strong_bear & sr1 & (np.abs(o - c1) <= CROSS_GAP), "lvl_l": lvl_l, "lvl_s": lvl_s,
            "pierce": np.maximum(PIERCE_MIN, 0.25 * sl), "sl": sl}


def f_tp3(is_long: bool, e: float, t2: float, sl: float, mags: list) -> float | None:
    lim = e + TP3MAXR * sl if is_long else e - TP3MAXR * sl
    best = None
    for lvl, _bar, _kind in mags:
        ok = (t2 < lvl <= lim) if is_long else (lim <= lvl < t2)
        if ok and (best is None or (lvl < best if is_long else lvl > best)):
            best = lvl
    base = math.floor(e / 100.0) * 100.0
    for k in (-1, 0, 1, 2):
        for d in LEVELS:
            L = base + 100.0 * k + d
            ok = (t2 < L <= lim) if is_long else (lim <= L < t2)
            if ok and (best is None or (L < best if is_long else L > best)):
                best = L
    return best


@dataclass
class Trade:
    side: int
    sig: int
    e: float
    s: float
    t1: float
    t2: float
    tf: float
    sl: float
    grade: str
    n: int
    legs: list = field(default_factory=list)      # [cantidad, objetivo, abierta]
    state: int = 0
    entry: float | None = None
    pnl: float = 0.0


def step_trade(tr: Trade, i: int, o: float, h: float, lo: float, nxt_open: float | None, slip: float) -> int:
    """Una vela de gestión (spec §4.9-4.12). Devuelve el código de cierre (0 = sigue abierta)."""
    side = tr.side
    if tr.entry is None:
        tr.entry = o + side * slip                       # entrada a mercado en la apertura, con deslizamiento
    stop_lv = tr.t1 if tr.state == 2 else (tr.e if tr.state >= 1 else tr.s)
    hit_stop = lo <= stop_lv if side > 0 else h >= stop_lv

    def realize(leg, px):
        q = leg[0]
        tr.pnl += side * (px - tr.entry) * PV * q - 2 * COMM_SIDE * q
        leg[2] = False

    if hit_stop:
        px = (min(stop_lv, o) - slip) if side > 0 else (max(stop_lv, o) + slip)
        for leg in tr.legs:
            if leg[2]:
                realize(leg, px)
        return 5 if tr.state == 2 else (3 if tr.state >= 1 else -1)

    def crossed(target):
        return h >= target + TICK if side > 0 else lo <= target - TICK

    for k, leg in enumerate(tr.legs):
        if not leg[2] or not crossed(leg[1]):
            continue
        if k == 1 and tr.state < 1:
            continue
        realize(leg, leg[1])
        tr.state = max(tr.state, 1 if k == 0 else 2)
    if not any(leg[2] for leg in tr.legs):
        return 10
    if i - tr.sig >= MAX_BARS:
        px = (nxt_open if nxt_open is not None else o) - side * slip
        for leg in tr.legs:
            if leg[2]:
                realize(leg, px)
        return 4
    return 0


def run(b3: pd.DataFrame, sessions: set, sl: np.ndarray, *, slip_ticks: int = 1, trade: bool = True):
    """Recorre las velas. ``trade=False``: solo cuenta velas candidatas (sin desenlaces)."""
    f = features(b3, sl)
    o, h, lo, c = f["o"], f["h"], f["l"], f["c"]
    n_bars = len(o)
    dates = b3.index.date
    tod = b3.index.time
    in_win = np.array([WIN_START <= t <= WIN_LAST for t in tod])
    news = np.array([any(a <= t < b for a, b in NEWS) for t in tod])
    valid = np.array([d in sessions for d in dates])
    slip = slip_ticks * TICK
    mags: list = []
    day, day_pnl, day_losses = None, 0.0, 0
    tr: Trade | None = None
    release = -1
    last_l = last_s = -1000
    loss_l = loss_s = -100000
    out, candidates = [], 0
    for i in range(n_bars):
        if dates[i] != day:
            day, day_pnl, day_losses = dates[i], 0.0, 0
        pier = f["pierce"][i]
        cross_l = cross_s = None
        keep = []
        for m in reversed(mags):
            lvl, bar, kind = m
            done = False
            if i > bar:
                if kind == 1 and h[i] >= lvl:
                    done = True
                elif kind == -1 and lo[i] <= lvl:
                    done = True
                elif kind == 2 and i - bar >= 2 and lo[i] <= lvl + TOUCH:
                    if lo[i] >= lvl - pier and c[i] > lvl and cross_l is None:
                        cross_l = lvl
                    done = True
                elif kind == -2 and i - bar >= 2 and h[i] >= lvl - TOUCH:
                    if h[i] <= lvl + pier and c[i] < lvl and cross_s is None:
                        cross_s = lvl
                    done = True
            if not done:
                keep.append(m)
        mags = keep[::-1]
        for cond, lvl, kind in ((f["rep_up"][i], o[i], 1), (f["rep_dn"][i], o[i], -1),
                                (f["cross_up"][i], c[i - 1] if i else np.nan, 2),
                                (f["cross_dn"][i], c[i - 1] if i else np.nan, -2)):
            if cond:
                mags.append((float(lvl), i, kind))
                if len(mags) > MAG_MAX:
                    mags.pop(0)

        if trade and tr is not None and i > tr.sig:
            st = step_trade(tr, i, o[i], h[i], lo[i], o[i + 1] if i + 1 < n_bars else None, slip)
            if st != 0:
                r = tr.pnl / (tr.n * tr.sl * PV)
                out.append({"session": dates[tr.sig], "side": tr.side, "grade": tr.grade, "n": tr.n, "sl": tr.sl,
                            "close": st, "pnl": tr.pnl, "r": r})
                day_pnl += tr.pnl
                if st == -1:
                    day_losses += 1
                    if tr.side > 0:
                        loss_l = i
                    else:
                        loss_s = i
                release = i if st == 4 else i - 1
                tr = None

        if not (valid[i] and in_win[i]) or news[i]:
            continue
        if trade and (tr is not None or i <= release or day_pnl <= -DAILY_LOSS or day_losses >= MAX_LOSSES):
            continue
        long_sig = False
        for side in (1, -1):
            if side < 0 and long_sig:
                break
            lvl = f["lvl_l"][i] if side > 0 else f["lvl_s"][i]
            has_lvl_now = not np.isnan(lvl)
            cross = cross_l if side > 0 else cross_s
            fork = f["fork_l"][i] if side > 0 else f["fork_s"][i]
            hpat = f["h_long"][i] if side > 0 else f["h_short"][i]
            last, loss = (last_l, loss_l) if side > 0 else (last_s, loss_s)
            if trade and (i - last < COOLDOWN or i - loss < LOSS_COOL):
                continue
            if not (has_lvl_now or cross is not None or fork):
                continue
            ref = lo[i - 1] if side > 0 else h[i - 1]
            conf = int(has_lvl_now)
            if cross is not None:
                conf += 1
                if not has_lvl_now and near_level(cross, TOUCH):
                    conf += 1
            if fork:
                conf += 1
                if not has_lvl_now and near_level(ref, TOUCH + pier):
                    conf += 1
            if hpat:
                conf += 1
            has_lvl = has_lvl_now or (cross is not None and near_level(cross, TOUCH)) or (
                fork and near_level(ref, TOUCH + pier))
            grade = "A+" if conf >= 3 else ("B" if conf == 2 else "C")
            s_pts = float(f["sl"][i])
            n = qty(grade, s_pts)
            if not (conf >= MIN_CONF and n >= 1 and has_lvl):
                continue
            if not trade:
                candidates += 1
                if side > 0:
                    long_sig = True
                continue
            e = c[i]
            t1, t2 = e + side * TP1R * s_pts, e + side * TP2R * s_pts
            tp3 = f_tp3(side > 0, e, t2, s_pts, mags)
            tf = tp3 if tp3 is not None else e + side * TP3R * s_pts
            q1, q2, q3 = f_split(n)
            legs = [[q1, t1 if (q2 or q3) else (t1), True]]
            if q2:
                legs.append([q2, t2, True])
            if q3:
                legs.append([q3, tf, True])
            tr = Trade(side, i, e, e - side * s_pts, t1, t2, tf, s_pts, grade, n, legs)
            if side > 0:
                last_l, long_sig = i, True
            else:
                last_s = i
            break
    return candidates if not trade else pd.DataFrame(out)


def _prep(m1: pd.DataFrame):
    b3 = aggregate(m1, 3)
    b10 = aggregate(m1, 10)
    return b3, valid_sessions(m1), stop_points(atr_for(b3, b10))


def count(m1: pd.DataFrame) -> dict:
    b3, sessions, sl = _prep(m1)
    return {"sessions_valid": len(sessions), "candidates": int(run(b3, sessions, sl, trade=False))}


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = N_MIN) -> dict:
    b3, sessions, sl = _prep(m1)
    tr = run(b3, sessions, sl, slip_ticks=1)
    if len(tr) < 3:
        return {"verdict": "Sin datos", "n": int(len(tr))}
    tr2 = run(b3, sessions, sl, slip_ticks=2)
    r = tr["r"].to_numpy()
    t = newey_west_t(r)
    pnl = tr["pnl"].to_numpy()
    cum = np.cumsum(pnl)
    dd = float((np.maximum.accumulate(cum) - cum).max())
    gross_win, gross_loss = pnl[pnl > 0].sum(), -pnl[pnl < 0].sum()
    first = tr.loc[tr["session"] < SPLIT, "r"]
    second = tr.loc[tr["session"] >= SPLIT, "r"]
    sd = float(r.std(ddof=1))
    res = {"n": int(r.size), "mean_r": float(r.mean()), "t_hac": t, "sd_r": sd,
           "mde_r": float((t_crit + 0.8416) * sd / np.sqrt(r.size)), "mean_r_2ticks": float(tr2["r"].mean()),
           "mean_first": float(first.mean()) if len(first) else None,
           "mean_second": float(second.mean()) if len(second) else None,
           "pnl_usd": float(pnl.sum()), "profit_factor": float(gross_win / gross_loss) if gross_loss > 0 else None,
           "win_rate": float((pnl > 0).mean()), "max_dd_usd": dd,
           "per_year": {int(k): int(v) for k, v in pd.to_datetime(tr["session"]).dt.year.value_counts().sort_index().items()},
           "by_grade": {g: {"n": int(len(x)), "mean_r": float(x["r"].mean())} for g, x in tr.groupby("grade")},
           "t_crit": t_crit, "n_min": n_min}
    if res["n"] < n_min:
        res["verdict"] = "sin potencia (n < n mínimo)"
    elif t < t_crit:
        res["verdict"] = "rechazada"
    elif res["mean_r_2ticks"] <= 0:
        res["verdict"] = "rechazada por costes"
    elif res["mean_first"] is None or res["mean_second"] is None or np.sign(res["mean_first"]) != np.sign(res["mean_second"]):
        res["verdict"] = "inconclusa"
    else:
        res["verdict"] = "candidata"
    return res

"""FUT-RN-1 · Reacción en niveles 20/80 del NQ frente a niveles de control (docs/futures/research/RN_spec.md).

Regla fija (RN_spec §4): velas de 3 min, ATR(14) de 10 min, stop = clamp(0,8·ATR, 15, 45) puntos, toque con
tolerancia de 3 puntos y penetración ≤ max(5, 0,25·stop), mecha ≥ 50 % del rango, entrada en la apertura de la
vela siguiente, objetivo 1,5·stop, salida por tiempo a las 60 velas, una posición a la vez, costes de MNQ.
El OOS-2 (≥ 2024-01-01) no se lee: ``load_m1`` lo filtra al leer el parquet.
"""

from __future__ import annotations

from datetime import time

import numpy as np
import pandas as pd

from ..discovery.calendars import CME, early_close_hhmm, is_holiday
from .research_b import newey_west_t

NY = "America/New_York"
OOS2_START = pd.Timestamp("2024-01-01", tz=NY)
TEST, PLACEBO, INFO = (20.0, 80.0), (35.0, 65.0), (0.0, 50.0)
TICK, PV = 0.25, 2.0                      # MNQ
COMM_SIDE, SLIP_USD_TICK = 0.61, 0.50     # TopstepX all-in (OP-7) y 1 tick de MNQ
TOUCH, PIERCE_MIN, SL_MIN, SL_MAX, SL_ATR = 3.0, 5.0, 15.0, 45.0, 0.8
RR, MAX_BARS = 1.5, 60
WIN_START, WIN_LAST = time(9, 30), time(11, 57)
CHECK_START, CHECK_END = time(9, 30), time(14, 59)     # D-1: minutos exigidos
SPLIT = pd.Timestamp("2017-01-01").date()
T_CRIT = 1.6449
OUTCOME_WORDS = ("r_net", "pnl", "exit", "target_hit", "stop_hit")


def load_m1(path) -> pd.DataFrame:
    """M1 con índice NY y SIN el OOS-2 (filtro de parquet: esas filas no se leen)."""
    cutoff = OOS2_START.tz_convert("UTC")
    frame = pd.read_parquet(path, filters=[("time", "<", cutoff)])
    idx = pd.DatetimeIndex(frame.index)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    frame.index = idx.tz_convert(NY)
    if len(frame) and frame.index.max() >= OOS2_START:
        raise RuntimeError("fila del OOS-2 leída")
    return frame.sort_index()


def aggregate(m1: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Velas de ``minutes`` minutos (bloques desde las 00:00 NY); solo bloques completos. Índice = inicio."""
    key = m1.index.floor(f"{minutes}min")
    g = m1.groupby(key)
    out = pd.DataFrame({"open": g["open"].first(), "high": g["high"].max(), "low": g["low"].min(),
                        "close": g["close"].last(), "n": g["open"].size()})
    return out.loc[out["n"] == minutes].drop(columns="n")


def atr_for(b3: pd.DataFrame, b10: pd.DataFrame, n: int = 14) -> np.ndarray:
    """ATR de Wilder de 10 min de la última vela de 10 min TERMINADA antes del inicio de cada vela de 3 min."""
    prev = b10["close"].shift(1)
    tr = pd.concat([b10["high"] - b10["low"], (b10["high"] - prev).abs(), (b10["low"] - prev).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1.0 / n, adjust=False).mean().to_numpy()
    ends = (b10.index + pd.Timedelta(minutes=10)).as_unit("ns").asi8
    pos = np.searchsorted(ends, b3.index.as_unit("ns").asi8, side="right") - 1
    out = np.full(len(b3), np.nan)
    ok = pos >= n
    out[ok] = atr[pos[ok]]
    return out


def stop_points(atr: np.ndarray) -> np.ndarray:
    raw = np.round(SL_ATR * np.nan_to_num(atr, nan=SL_MIN) * 4) / 4.0
    return np.minimum(SL_MAX, np.maximum(SL_MIN, raw))


def valid_sessions(m1: pd.DataFrame) -> set:
    """D-1 (todos los minutos 9:30-14:59) y D-3 (festivos y cierres anticipados del calendario CME)."""
    t = m1.index.time
    win = m1.loc[(t >= CHECK_START) & (t <= CHECK_END)]
    need = (CHECK_END.hour * 60 + CHECK_END.minute) - (CHECK_START.hour * 60 + CHECK_START.minute) + 1
    counts = win.groupby(win.index.date).size()
    return {d for d, c in counts.items() if c == need and not is_holiday(CME, d) and early_close_hhmm(CME, d) is None}


def signals(b3: pd.DataFrame, sl: np.ndarray, offsets: tuple[float, float], sessions: set) -> pd.DataFrame:
    """Señales de reacción en los niveles ``100·k + d`` (d en ``offsets``). Sin desenlaces."""
    o, h, lo, c = (b3[x].to_numpy() for x in ("open", "high", "low", "close"))
    r = h - lo
    pierce = np.maximum(PIERCE_MIN, 0.25 * sl)
    long_lvl = np.full(len(b3), np.nan)
    short_lvl = np.full(len(b3), np.nan)
    base_l = np.floor(lo / 100.0) * 100.0
    base_h = np.floor(h / 100.0) * 100.0
    for k in (-1, 0, 1):
        for d in offsets:
            L = base_l + 100.0 * k + d
            hit = (lo <= L + TOUCH) & (lo >= L - pierce) & (o > L) & (c > L) & ((c - lo) >= 0.5 * r)
            long_lvl = np.where(np.isnan(long_lvl) & hit, L, long_lvl)
            S = base_h + 100.0 * k + d
            hit_s = (h >= S - TOUCH) & (h <= S + pierce) & (o < S) & (c < S) & ((h - c) >= 0.5 * r)
            short_lvl = np.where(np.isnan(short_lvl) & hit_s, S, short_lvl)
    t = b3.index.time
    in_win = (t >= WIN_START) & (t <= WIN_LAST)
    dates = b3.index.date
    in_sess = np.array([d in sessions for d in dates])
    side = np.where(~np.isnan(long_lvl), 1, np.where(~np.isnan(short_lvl), -1, 0))
    keep = (side != 0) & in_win & in_sess
    idx = np.flatnonzero(keep)
    return pd.DataFrame({"i": idx, "time": b3.index[idx], "session": dates[idx], "side": side[idx],
                         "level": np.where(side[idx] > 0, long_lvl[idx], short_lvl[idx]), "sl": sl[idx]})


def simulate(b3: pd.DataFrame, sig: pd.DataFrame, slip_ticks: int = 1) -> pd.DataFrame:
    """Desenlaces con una posición a la vez (RN_spec §4.7-4.10)."""
    o, h, lo, c = (b3[x].to_numpy() for x in ("open", "high", "low", "close"))
    starts = b3.index.as_unit("ns").asi8
    step = pd.Timedelta(minutes=3).value
    rows, busy_until = [], -1
    for s in sig.itertuples(index=False):
        i = int(s.i)
        j = i + 1
        if i <= busy_until or j >= len(b3) or starts[j] - starts[i] != step:
            continue
        side, sl = int(s.side), float(s.sl)
        entry = o[j]
        stop = entry - side * sl
        target = entry + side * RR * sl
        exit_px, exit_k, how = None, None, "time"
        last = j
        for k in range(j, min(j + MAX_BARS, len(b3))):
            if k > j and starts[k] - starts[k - 1] != step:
                break
            last = k
            if (lo[k] <= stop) if side > 0 else (h[k] >= stop):
                exit_px = min(stop, o[k]) if side > 0 else max(stop, o[k])
                exit_k, how = k, "stop"
                break
            if (h[k] >= target + TICK) if side > 0 else (lo[k] <= target - TICK):
                exit_px, exit_k, how = target, k, "target"
                break
        if exit_px is None:
            exit_px, exit_k = c[last], last
        cost = 2 * (COMM_SIDE + slip_ticks * SLIP_USD_TICK)
        r = (side * (exit_px - entry) * PV - cost) / (sl * PV)
        rows.append({"session": s.session, "side": side, "entry": entry, "stop": stop, "target": target,
                     "exit": exit_px, "how": how, "sl": sl, "r_net": r})
        busy_until = exit_k
    return pd.DataFrame(rows)


def _summary(tr: pd.DataFrame) -> dict:
    if len(tr) < 3:
        return {"n": int(len(tr)), "mean_r": None, "t_hac": None, "se_hac": None}
    x = tr["r_net"].to_numpy()
    t = newey_west_t(x)
    m = float(x.mean())
    return {"n": int(x.size), "mean_r": m, "t_hac": t, "se_hac": (m / t) if t not in (0.0, float("inf")) else None,
            "sd_r": float(x.std(ddof=1)), "win_rate": float((x > 0).mean())}


def prepare(m1: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, set]:
    b3 = aggregate(m1, 3)
    b10 = aggregate(m1, 10)
    sl = stop_points(atr_for(b3, b10))
    return b3, sl, valid_sessions(m1)


def count(m1: pd.DataFrame) -> dict:
    """Conteo SIN desenlaces: sesiones válidas y señales por conjunto de niveles y año."""
    b3, sl, sessions = prepare(m1)
    out = {"sessions_valid": len(sessions), "sets": {}}
    for name, offs in (("RN-2080", TEST), ("RN-3565", PLACEBO), ("RN-0050", INFO)):
        sig = signals(b3, sl, offs, sessions)
        by_year = sig.groupby(pd.to_datetime(sig["time"]).dt.year).size().to_dict() if len(sig) else {}
        out["sets"][name] = {"signals": int(len(sig)), "by_year": {int(k): int(v) for k, v in by_year.items()}}
    bad = [k for k in out if any(w in k for w in OUTCOME_WORDS)]
    assert not bad
    return out


def evaluate(m1: pd.DataFrame, *, t_crit: float = T_CRIT, n_min: int = 890) -> dict:
    """Lectura ÚNICA de FUT-RN-1 (RN_spec §5). Solo se llama tras registrar y con aprobación del operador."""
    b3, sl, sessions = prepare(m1)
    res = {}
    trades = {}
    for name, offs in (("RN-2080", TEST), ("RN-3565", PLACEBO), ("RN-0050", INFO)):
        sig = signals(b3, sl, offs, sessions)
        tr = simulate(b3, sig, 1)
        trades[name] = (sig, tr)
        res[name] = _summary(tr)
    sig, tr = trades["RN-2080"]
    main, plac = res["RN-2080"], res["RN-3565"]
    if main["n"] < 3:
        return {"verdict": "Sin datos", **res}
    tr2 = simulate(b3, sig, 2)
    tr4 = simulate(b3, sig, 4)
    first = tr.loc[tr["session"] < SPLIT, "r_net"]
    second = tr.loc[tr["session"] >= SPLIT, "r_net"]
    se1, se2 = main["se_hac"], plac.get("se_hac")
    t_diff = ((main["mean_r"] - plac["mean_r"]) / np.sqrt(se1 ** 2 + se2 ** 2)
              if se1 and se2 and plac["mean_r"] is not None else None)
    mde = (t_crit + 0.8416) * main["sd_r"] / np.sqrt(main["n"])
    out = {**res, "t_diff_vs_placebo": t_diff, "mean_r_2ticks": float(tr2["r_net"].mean()),
           "mean_r_4ticks_info": float(tr4["r_net"].mean()),
           "mean_first": float(first.mean()) if len(first) else None,
           "mean_second": float(second.mean()) if len(second) else None, "mde_r": float(mde),
           "t_crit": t_crit, "n_min": n_min}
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

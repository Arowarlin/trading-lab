"""Ejecución común en velas de 1 minuto para FUT-MM-1, FUT-ST-1, FUT-VW-1 y FUT-VA-1 (docs/futures/research/CF_*.md).

Reutiliza costes, OOS-2 y el filtro de sesiones de ``round_levels`` SIN modificarlo. Convenciones comunes:
- minuto a minuto: primero el stop (relleno en el stop, o peor si la apertura del minuto lo salta), después el
  objetivo, que exige atravesarlo 1 tick y no cuenta en el minuto de entrada; si un minuto toca los dos, gana el stop;
- punto de equilibrio: el stop pasa a la entrada desde el minuto siguiente al disparo;
- salida por tiempo al cierre del último minuto permitido;
- coste por operación y contrato de MNQ: 2 · (comisión TopstepX + deslizamiento), y R = PnL / (riesgo · 2 USD).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import round_levels as rl

TICK, PV = rl.TICK, rl.PV
MIN_NS = 60_000_000_000
SPLIT_DAY = np.datetime64(rl.SPLIT, "D")


def T(hh: int, mm: int) -> int:
    """Minutos desde las 18:00 NY, inicio del día de negociación CME."""
    return (hh * 60 + mm - 1080) % 1440


@dataclass
class Days:
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray  # noqa: E741
    c: np.ndarray
    v: np.ndarray
    ns: np.ndarray        # inicio del minuto, ns UTC
    lns: np.ndarray       # inicio del minuto, ns de la hora local NY (para agrupar velas)
    tdm: np.ndarray       # minutos desde las 18:00 del día de negociación
    td: np.ndarray        # día de negociación de cada minuto (días desde 1970)
    order: np.ndarray     # días de negociación presentes, en orden
    i0: np.ndarray        # primer minuto de cada día (alineado con order)
    i1: np.ndarray        # fin exclusivo de cada día
    sessions: set         # días válidos D-1 y D-3 (enteros)


@dataclass
class Bars:
    i0: np.ndarray        # primer minuto de la vela
    i1: np.ndarray        # último minuto de la vela (incluido)
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray  # noqa: E741
    c: np.ndarray
    td: np.ndarray
    tdm: np.ndarray       # tdm del inicio
    ns: np.ndarray        # ns UTC del inicio


def build(m1: pd.DataFrame) -> Days:
    idx = pd.DatetimeIndex(m1.index)
    local = idx.tz_localize(None).as_unit("ns")
    mod = (local.hour * 60 + local.minute).to_numpy()
    td = (local + pd.Timedelta(hours=6)).to_numpy().astype("datetime64[D]").astype(np.int64)
    order, i0 = np.unique(td, return_index=True)
    i1 = np.append(i0[1:], len(td))
    sess = {int(np.datetime64(d, "D").astype(np.int64)) for d in rl.valid_sessions(m1)}
    return Days(o=m1["open"].to_numpy(float), h=m1["high"].to_numpy(float), l=m1["low"].to_numpy(float),
                c=m1["close"].to_numpy(float), v=m1["volume"].to_numpy(float), ns=idx.as_unit("ns").asi8,
                lns=local.asi8, tdm=(mod - 1080) % 1440, td=td, order=order, i0=i0, i1=i1, sessions=sess)


def bars(d: Days, minutes: int) -> Bars:
    """Velas completas de ``minutes`` minutos alineadas al reloj de NY (nunca cruzan el día de negociación)."""
    key = d.lns // (minutes * MIN_NS)
    cut = np.flatnonzero(np.diff(key) != 0) + 1
    s = np.concatenate(([0], cut))
    e = np.append(cut, len(key)) - 1
    ok = ((e - s + 1) == minutes) & ((d.ns[e] - d.ns[s]) == (minutes - 1) * MIN_NS)
    hh = np.maximum.reduceat(d.h, s)[ok]
    ll = np.minimum.reduceat(d.l, s)[ok]
    s, e = s[ok], e[ok]
    return Bars(i0=s, i1=e, o=d.o[s], h=hh, l=ll, c=d.c[e], td=d.td[s], tdm=d.tdm[s], ns=d.ns[s])


def daily(d: Days) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Máximo, mínimo y cierre de cada día de negociación (alineados con ``d.order``)."""
    return np.maximum.reduceat(d.h, d.i0), np.minimum.reduceat(d.l, d.i0), d.c[d.i1 - 1]


def first_at(d: Days, i0: int, i1: int, tdm_min: int) -> int:
    return i0 + int(np.searchsorted(d.tdm[i0:i1], tdm_min, side="left"))


def last_at(d: Days, i0: int, i1: int, tdm_max: int) -> int:
    return i0 + int(np.searchsorted(d.tdm[i0:i1], tdm_max, side="right")) - 1


def exec_trade(d, k0: int, k_last: int, side: int, entry: float, stop: float, target: float, *,
               be_level: float | None = None, be_touch: bool = True, be_mask: np.ndarray | None = None):
    """Recorre los minutos k0..k_last. Devuelve (precio de salida, minuto de salida, motivo)."""
    o, h, lo, c = d.o, d.h, d.l, d.c
    be_done = be_level is None
    for k in range(k0, k_last + 1):
        if side > 0:
            if lo[k] <= stop:
                return min(stop, o[k]), k, "stop"
            if k > k0 and h[k] >= target + TICK:
                return target, k, "target"
        else:
            if h[k] >= stop:
                return max(stop, o[k]), k, "stop"
            if k > k0 and lo[k] <= target - TICK:
                return target, k, "target"
        if k == k_last:
            return c[k], k, "time"
        if not be_done:
            if be_touch:
                hit = h[k] >= be_level if side > 0 else lo[k] <= be_level
            else:
                hit = bool(be_mask[k]) and (c[k] > be_level if side > 0 else c[k] < be_level)
            if hit:
                stop, be_done = entry, True
    return c[k_last], k_last, "time"


def r_of(tr: pd.DataFrame, slip_ticks: int) -> np.ndarray:
    cost = 2 * (rl.COMM_SIDE + slip_ticks * rl.SLIP_USD_TICK)
    return ((tr["gross_pts"].to_numpy() * PV - cost) / (tr["risk_pts"].to_numpy() * PV))


def judge(tr: pd.DataFrame, *, t_crit: float, n_min: int, extra: tuple[float | None, str] | None = None) -> dict:
    """(a) t HAC ≥ t crítico; [extra: otro t ≥ t crítico]; (c) media con 2 ticks > 0; (d) mismo signo en las mitades."""
    if len(tr) < 3:
        return {"verdict": "Sin datos", "n": int(len(tr))}
    r1, r2, r4 = r_of(tr, 1), r_of(tr, 2), r_of(tr, 4)
    s = rl._summary(pd.DataFrame({"r_net": r1}))
    day = tr["day"].to_numpy()
    first, second = r1[day < SPLIT_DAY], r1[day >= SPLIT_DAY]
    out = {**s, "mean_r_2ticks": float(r2.mean()), "mean_r_4ticks_info": float(r4.mean()),
           "mean_first": float(first.mean()) if len(first) else None,
           "mean_second": float(second.mean()) if len(second) else None,
           "mde_r": float((t_crit + 0.8416) * s["sd_r"] / np.sqrt(s["n"])), "t_crit": t_crit, "n_min": n_min}
    if "side" in tr:
        for nm, sd in (("long", 1), ("short", -1)):
            m = tr["side"].to_numpy() == sd
            out[f"{nm}_n"] = int(m.sum())
            out[f"{nm}_mean_r"] = float(r1[m].mean()) if m.any() else None
    if s["n"] < n_min:
        out["verdict"] = "sin potencia (n < n mínimo)"
    elif s["t_hac"] is None or s["t_hac"] < t_crit:
        out["verdict"] = "rechazada"
    elif extra is not None and (extra[0] is None or extra[0] < t_crit):
        out["verdict"] = "rechazada: " + extra[1]
    elif out["mean_r_2ticks"] <= 0:
        out["verdict"] = "rechazada por costes"
    elif out["mean_first"] is None or out["mean_second"] is None or np.sign(out["mean_first"]) != np.sign(out["mean_second"]):
        out["verdict"] = "inconclusa"
    else:
        out["verdict"] = "candidata"
    return out


def trades_frame(rows: list[dict]) -> pd.DataFrame:
    cols = ["day", "side", "entry", "exit", "how", "gross_pts", "risk_pts"]
    return pd.DataFrame(rows, columns=cols)


def to_day(td: int) -> np.datetime64:
    return np.datetime64(int(td), "D")

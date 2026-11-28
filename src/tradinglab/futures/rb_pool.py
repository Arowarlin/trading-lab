"""Puente Research B → motor EV: los eventos operables de una prueba como pool de días (``prop_economics``).

Uso permitido SOLO después de la lectura única IS de FUT-RB-1 y SOLO para pruebas candidatas (lo comprueba
``scripts/futures_rb_pool.py``): construir el pool calcula desenlaces.

Por sesión válida de la prueba (sin exclusión D-1…D-3), un día:
* con un evento operable → una operación de 1 contrato del micro: ``pnl_net`` = R neta × riesgo en USD (la
  misma cifra que ``research_b.outcome``), y excursiones medidas en las velas M1 entre la entrada y la salida;
* sin evento operable → un día sin operaciones (cuenta para el calendario, no como día operado).

Las excursiones son conservadoras: el valle incluye el coste completo de ida y vuelta, y ``from_trades`` pone
el pico antes del valle.
"""

from __future__ import annotations

import pandas as pd

from ..prop_economics.paths import DayPath, TradeSpec, from_trades
from .rb_count import WINDOWS, classify_events, session_flags, spec_for, to_ny
from .research_b import Event, Spec, outcome, seal


def _exit_index(ev: Event, path: pd.DataFrame, spec: Spec) -> int:
    """Última vela que ocupa la operación, con las mismas reglas que ``research_b.outcome``."""
    for k, (_, bar) in enumerate(path.iterrows()):
        if (bar["low"] <= ev.stop) if ev.side > 0 else (bar["high"] >= ev.stop):
            return k
        if ev.target is not None:
            hit = bar["high"] >= ev.target + spec.tick if ev.side > 0 else bar["low"] <= ev.target - spec.tick
            if hit:
                return k
    return len(path) - 1


def trade_spec(ev: Event, bars: pd.DataFrame, spec: Spec) -> TradeSpec | None:
    r = outcome(ev, bars, spec, 1)
    if r is None:
        return None
    risk_usd = abs(ev.entry - ev.stop) * spec.point_value
    cost = 2 * (spec.commission_side + spec.tick_value)
    path = bars.loc[(bars.index >= ev.entry_time) & (bars.index <= ev.exit_time)]
    held = path.iloc[: _exit_index(ev, path, spec) + 1]
    best = held["high"].max() if ev.side > 0 else held["low"].min()
    worst = held["low"].min() if ev.side > 0 else held["high"].max()
    mfe_gross = max(0.0, ev.side * (best - ev.entry) * spec.point_value)
    mae_gross = max(0.0, ev.side * (ev.entry - worst) * spec.point_value)
    pnl = r * risk_usd
    return TradeSpec(pnl_net=pnl, mfe=max(0.0, pnl, mfe_gross - cost), mae=max(0.0, -pnl, mae_gross + cost),
                     cost=cost)


def pool_from_test(bars_raw: pd.DataFrame, hypothesis: str, root: str, *, source: str = "is_fut-rb-1") -> list[DayPath]:
    """Pool de días de una prueba de FUT-RB-1 (1 contrato del micro), solo sesiones válidas y sin OOS-2."""
    bars = seal(to_ny(bars_raw))
    spec = spec_for(root)
    flags = session_flags(bars, WINDOWS[(hypothesis, root)])
    valid = flags.index[~(flags["d1"] | flags["d2"] | flags["d3"])] if len(flags) else []
    trades = {}
    for ev, status in classify_events(bars, hypothesis, root, flags):
        if status == "tradable":
            ts = trade_spec(ev, bars, spec)
            if ts is not None:
                trades[ev.session] = (ts, abs(ev.entry - ev.stop) * spec.point_value)
    pool = []
    for d in valid:
        if d in trades:
            ts, risk = trades[d]
            day = from_trades(d, [ts], risk_usd=risk, source=source)
        else:
            day = from_trades(d, [], source=source)
        day.validate()
        pool.append(day)
    return pool

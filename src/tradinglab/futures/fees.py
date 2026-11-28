"""Tarifas de futuros por firma, plataforma, instrumento y vigencia (OP-7) — ``config/futures/fees.yaml``.

* Por lado y por contrato: ``commission``, ``exchange_fee``, ``nfa_fee`` y ``all_in`` (= la suma; se comprueba).
* ``fee_for`` NUNCA cae en otra firma ni en otra plataforma: sin tarifa exacta → ``FeeError`` (Sin datos).
  Así la tarifa de TopstepX no se aplica a NinjaTrader Brokerage ni a otras firmas.
* Los supuestos del laboratorio (MNQ 0,75) viven aparte, en ``lab_assumptions``, y no son tarifas oficiales.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from ..config import ROOT

FEES_PATH = ROOT / "config" / "futures" / "fees.yaml"


class FeeError(LookupError):
    pass


@dataclass(frozen=True)
class FeeSchedule:
    firm: str
    platform: str
    instrument: str
    commission: float
    exchange_fee: float
    nfa_fee: float
    all_in: float
    effective_from: date
    source: str

    def entry_cost(self, qty: int = 1) -> float:
        return round(self.all_in * qty, 2)

    def exit_cost(self, qty: int = 1) -> float:
        return round(self.all_in * qty, 2)

    def round_turn(self, qty: int = 1) -> float:
        return round(2 * self.all_in * qty, 2)

    def cost_in_r(self, stop_points: float, point_value: float, tick_value: float, slip_ticks: int = 1) -> float:
        """Coste de ida y vuelta (tarifas + ``slip_ticks`` por lado) en unidades de R de 1 contrato."""
        return 2 * (self.all_in + slip_ticks * tick_value) / (stop_points * point_value)


def load_fees(path: str | Path = FEES_PATH) -> dict:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    schedules = []
    seen = set()
    for row in raw.get("schedules") or []:
        s = FeeSchedule(str(row["firm"]), str(row["platform"]), str(row["instrument"]), float(row["commission"]),
                        float(row["exchange_fee"]), float(row["nfa_fee"]), float(row["all_in"]),
                        date.fromisoformat(str(row["effective_from"])), str(row["source"]))
        parts = round(s.commission + s.exchange_fee + s.nfa_fee, 2)
        if abs(parts - s.all_in) > 1e-9:
            raise FeeError(f"{s.firm}/{s.platform}/{s.instrument}: all_in {s.all_in} ≠ suma {parts} (cargo duplicado "
                           "o que falta)")
        key = (s.firm, s.platform, s.instrument, s.effective_from)
        if key in seen:
            raise FeeError(f"tarifa repetida: {key}")
        seen.add(key)
        schedules.append(s)
    return {"version": str(raw.get("version")), "schedules": schedules,
            "lab_assumptions": list(raw.get("lab_assumptions") or [])}


def fee_for(fees: dict, *, firm: str, platform: str, instrument: str, on: date) -> FeeSchedule:
    """La tarifa vigente el día ``on`` para esa firma, plataforma e instrumento. Sin coincidencia exacta: error."""
    rows = [s for s in fees["schedules"] if (s.firm, s.platform, s.instrument) == (firm, platform, instrument)
            and s.effective_from <= on]
    if not rows:
        raise FeeError(f"Sin datos: no hay tarifa de {firm}/{platform}/{instrument} vigente el {on.isoformat()}")
    return max(rows, key=lambda s: s.effective_from)


def lab_assumption(fees: dict, instrument: str) -> dict | None:
    """Supuesto del laboratorio (no es una tarifa oficial de ninguna firma)."""
    return next((a for a in fees["lab_assumptions"] if a.get("instrument") == instrument), None)

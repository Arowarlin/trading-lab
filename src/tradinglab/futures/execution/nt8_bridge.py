"""``NT8Bridge``: intercambio por ficheros con una estrategia NinjaScript (execution_spec.md §5) — FUT-J4.

Python escribe cada intent APROBADO en ``outbox/<intent_id>.json``; la estrategia
``integrations/nt8/TradingLabBridge.cs`` lo lee, lo envía SOLO a una cuenta Sim/Playback/DEMO y escribe
``inbox/<intent_id>.ack.json``. Nada de live: el puente rechaza cuentas que no sean de simulación y la
NinjaScript lo vuelve a comprobar (defensa en profundidad), con su propio límite de contratos.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from ...config import ROOT
from .intent import OrderIntent
from .paper import Ack
from .riskcheck import RiskResult

BRIDGE_DIR = ROOT / "data" / "futures" / "nt8_bridge"
# DEMO: cuenta demo de la conexión «Simulation» de NT 8.1.9 con inicio de sesión (sin Sim101). Papel.
SIM_PREFIXES = ("Sim", "Playback", "DEMO")


class NT8Bridge:
    name = "nt8"

    def __init__(self, root: str | Path = BRIDGE_DIR, *, nt_account: str, max_contracts: int,
                 allowed_accounts: tuple[str, ...] | list[str] | None = None):
        if not nt_account.startswith(SIM_PREFIXES):
            raise ValueError("el puente solo admite cuentas Sim, Playback o DEMO de NinjaTrader")
        # el prefijo es solo un nombre: con la lista exacta del operador (execution.yaml) manda la lista
        if allowed_accounts is not None and nt_account not in set(allowed_accounts):
            raise ValueError(f"cuenta {nt_account!r} fuera de nt8_accounts_allowed (config/futures/execution.yaml)")
        self.outbox = Path(root) / "outbox"
        self.inbox = Path(root) / "inbox"
        self.outbox.mkdir(parents=True, exist_ok=True)
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.nt_account = nt_account
        self.max_contracts = int(max_contracts)

    def submit(self, intent: OrderIntent, result: RiskResult) -> Ack:
        if intent.adapter != "nt8":
            return Ack(intent.intent_id, None, "rejected", ("wrong_adapter",))
        if not result.ok:
            return Ack(intent.intent_id, None, "rejected", tuple(result.reasons))
        if intent.qty > self.max_contracts:
            return Ack(intent.intent_id, None, "rejected", ("bridge_max_contracts",))
        payload = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in asdict(intent).items()}
        payload.update(nt_account=self.nt_account, max_contracts=self.max_contracts, version=1)
        tmp = self.outbox / f"{intent.intent_id}.json.tmp"
        tmp.write_text(json.dumps(payload, default=str), encoding="utf-8")
        tmp.replace(self.outbox / f"{intent.intent_id}.json")       # escritura atómica: NT8 nunca lee a medias
        return Ack(intent.intent_id, None, "queued_nt8")

    def read_ack(self, intent_id: str) -> dict | None:
        path = self.inbox / f"{intent_id}.ack.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def read_fill(self, intent_id: str) -> dict | None:
        """FUT-J4c: fill de la entrada con el stop y el objetivo que NT8 colocó desde ese fill."""
        path = self.inbox / f"{intent_id}.fill.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

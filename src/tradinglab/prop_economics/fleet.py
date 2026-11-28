"""Flota de cuentas con tesorería COMÚN (risk/05 §2.2-§2.8, §4) — FUT-F2 (usa FUT-F4 para la parada).

Modelo:
* ``n_slots`` ranuras. La ranura k lanza su primera cuenta en la sesión ``k·launch_spacing``. Al perder la
  cuenta queda libre y, si ``replace``, se reemplaza en la siguiente sesión de la rejilla ``replace_every``
  cuando hay caja (bankroll − tarifas + retiros RECIBIDOS ≥ tarifa + reserva), no se ha parado el programa
  y no se ha llegado a ``max_accounts_total``.
* Cada cuenta es UNA apuesta (``ProjectConfig.max_accounts=1``) simulada por el motor vectorizado desde su
  sesión de inicio, con las mismas reglas, tamaño y política de retiro. Las cuentas no interactúan entre sí
  salvo por la caja: por eso cada cuenta se simula una vez por sesión de inicio y la tesorería solo decide
  CUÁNDO se lanza, con la información disponible en ese momento (nada del futuro).
* ``independent=False``: la MISMA estrategia en todas las ranuras (mismos días de mercado; una cuenta
  lanzada en la sesión s es idéntica en todas las ranuras). ``True``: cada ranura con su propia secuencia de
  días (estrategias sin correlación).
* Parada bayesiana (``stop_pi_star``): se dejan de lanzar cuentas cuando ``P(π < π*) ≥ stop_conf`` con las
  cuentas TERMINADAS (cobró algo → éxito; terminó sin cobrar → fracaso). Una cuenta con un retiro pendiente
  al terminar cuenta como fracaso hasta que llega (sesgo pequeño y conservador).
* Kelly exterior (``max_stake_fraction`` = κ·f*): una cuenta se lanza solo si su tarifa (con la misma
  estrategia, la de todas las activas más ella) ≤ κ·f* × caja actual. Sin este tope, el reemplazo reinvierte
  todo el bankroll y el crecimiento logarítmico cae a −∞ (risk/05 §6.4).
* Exposición agregada: cuentas activas × riesgo por cuenta (con la política ``fixed`` es exacta; con
  ``cushion`` es una cota superior, ``r_max``).

Horizontes en días naturales desde ``start_date`` (6, 12, 24 meses = 182, 365, 730).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from datetime import date, timedelta

import numpy as np

from .paths import DayPath
from .project import ProjectConfig, session_offsets, simulate_project
from .rules import Program
from .simulate import mean_block_length, stationary_bootstrap_indices
from .stopping import should_stop


@dataclass(frozen=True)
class FleetConfig:
    n_slots: int
    bankroll: float
    horizons_days: tuple[int, ...] = (182, 365, 730)
    launch_spacing: int = 0
    replace: bool = True
    replace_every: int = 5
    max_accounts_total: int | None = None
    independent: bool = False
    reserve: float = 0.0
    stop_pi_star: float | None = None
    stop_conf: float = 0.95
    prior: tuple[float, float] = (1.0, 1.0)
    risk_per_account: float | None = None
    max_stake_fraction: float | None = None   # Kelly exterior sobre la caja ACTUAL (κ·f*); None = sin tope
    stake_cost: float | None = None           # coste por cuenta con el que se calculó f* (c); None = tarifa inicial

    def __post_init__(self) -> None:
        if self.n_slots < 1 or self.bankroll <= 0 or self.replace_every < 1 or self.launch_spacing < 0:
            raise ValueError("n_slots ≥ 1, bankroll > 0, replace_every ≥ 1, launch_spacing ≥ 0")


def _account_cfg(cfg: ProjectConfig, start: date, max_h: int) -> ProjectConfig:
    return replace(cfg, start_date=start, budget=1e12, max_accounts=1, horizons_days=(max_h,))


def risk_per_account(cfg: ProjectConfig) -> float | None:
    """Riesgo en USD de una cuenta en un stop: ``fixed`` → contratos × riesgo por contrato; ``cushion`` → r_max."""
    s = cfg.sizing
    if s is None:
        return None
    if s.kind == "fixed":
        return float(s.contracts(1e12)) * s.risk_per_contract
    return float(s.r_max)


def simulate_fleet(program: Program, pool: list[DayPath], cfg: ProjectConfig, fleet: FleetConfig, *, n_paths: int,
                   seed: int, mean_block: float | None = None, idx: np.ndarray | None = None,
                   idx_by_slot: list[np.ndarray] | None = None) -> dict:
    max_h = max(fleet.horizons_days)
    offsets = session_offsets(cfg.start_date, max_h)
    T = len(offsets)
    if mean_block is None:
        mean_block = mean_block_length(np.asarray([float(d.marks[-1]) for d in pool]))
    if fleet.independent:
        if idx_by_slot is None:
            idx_by_slot = [stationary_bootstrap_indices(len(pool), 2 * T, n_paths, mean_block, seed + 1000 * (k + 1))
                           for k in range(fleet.n_slots)]
        if len(idx_by_slot) < fleet.n_slots:
            raise ValueError("idx_by_slot: una matriz por ranura")
        P = idx_by_slot[0].shape[0]
    else:
        if idx is None:
            idx = stationary_bootstrap_indices(len(pool), 2 * T, n_paths, mean_block, seed)
        P = idx.shape[0]

    cache: dict[tuple[int, int], dict] = {}

    def account(slot: int, s: int) -> dict:
        key = (slot if fleet.independent else 0, s)
        if key not in cache:
            src = idx_by_slot[slot] if fleet.independent else idx
            width = T + 40                     # el calendario local puede tener alguna sesión más que el global
            while src.shape[1] < s + width:
                src = np.concatenate([src, src[:, : s + width - src.shape[1]]], axis=1)   # cola reciclada
            start = cfg.start_date + timedelta(days=int(offsets[s]))
            res = simulate_project(program, pool, _account_cfg(cfg, start, max_h), n_paths=P, seed=0,
                                   idx=src[:, s: s + width], daily=True)
            pp = res["per_path"]
            local_T = pp["fees_daily"].shape[1]
            fees = np.zeros((P, T))
            recv = np.zeros((P, T))
            n = min(local_T, T)
            fees[:, :n] = pp["fees_daily"][:, :n]
            recv[:, :n] = pp["received_daily"][:, :n]
            if n < T:                          # el calendario local acaba antes: se arrastra el último valor
                fees[:, n:] = fees[:, n - 1: n]
                recv[:, n:] = recv[:, n - 1: n]
            first = np.where((recv > 0).any(axis=1), (recv > 0).argmax(axis=1), -1)
            cache[key] = {"fees": fees, "recv": recv, "end": pp["end_t"], "first": first}
        return cache[key]

    cum_f = np.zeros((P, T))
    cum_r = np.zeros((P, T))
    active_d = np.zeros((P, T + 1), dtype=np.int64)     # diferencias: +1 al lanzar, −1 tras la última sesión
    launched = np.zeros((P, T), dtype=np.int64)
    paid_d = np.zeros((P, T + 1), dtype=np.int64)       # diferencias: +1 en la sesión del primer retiro
    busy_until = np.full((P, fleet.n_slots), -1, dtype=np.int64)     # última sesión ocupada (−1: nunca usada)
    used = np.zeros((P, fleet.n_slots), dtype=bool)
    bought = np.zeros(P, dtype=np.int64)
    # cuentas lanzadas para la regla de parada: (máscara de caminos, sesión de inicio, datos de la cuenta)
    history: list[tuple[np.ndarray, int, dict]] = []
    stopped_t = np.full(P, -1, dtype=np.int64)
    ruin_t = np.full(P, -1, dtype=np.int64)
    fee = None

    grid = set(range(0, T, fleet.replace_every)) | {k * fleet.launch_spacing for k in range(fleet.n_slots)}
    for t in sorted(g for g in grid if g < T):
        cash = fleet.bankroll - (cum_f[:, t - 1] if t > 0 else 0.0) + (cum_r[:, t - 1] if t > 0 else 0.0)
        if fleet.stop_pi_star is not None and history:
            succ = np.zeros(P, dtype=np.int64)
            fail = np.zeros(P, dtype=np.int64)
            for mask, s, acc in history:
                ended = mask & (acc["end"] >= 0) & (s + acc["end"] < t)
                got = acc["recv"][:, max(t - 1 - s, 0)] > 0
                succ += ended & got
                fail += ended & ~got
            stop_now = should_stop(succ, fail, fleet.stop_pi_star, conf=fleet.stop_conf, prior=fleet.prior)
            stopped_t = np.where(stop_now & (stopped_t < 0), t, stopped_t)
        for k in range(fleet.n_slots):
            first_launch = t == k * fleet.launch_spacing
            free = busy_until[:, k] < t
            want = (~used[:, k] & first_launch) | (used[:, k] & free & fleet.replace)
            if not want.any():
                continue
            acc = account(k, t)
            if fee is None:
                fee = float(acc["fees"][:, 0].min())
            ok = want & (cash >= fee + fleet.reserve) & (stopped_t < 0)
            if fleet.max_stake_fraction is not None:
                # misma estrategia: las cuentas activas son UNA apuesta → su coste conjunto ≤ κ·f*·caja;
                # independientes: cada cuenta por separado ≤ κ·f*·caja
                n_act = (busy_until >= t).sum(axis=1) if not fleet.independent else np.zeros(P, dtype=np.int64)
                stake = fleet.stake_cost if fleet.stake_cost is not None else fee
                ok &= (n_act + 1) * stake <= fleet.max_stake_fraction * np.maximum(cash, 0.0)
            if fleet.max_accounts_total is not None:
                ok &= bought < fleet.max_accounts_total
            if not ok.any():
                continue
            span = T - t
            cum_f[ok, t:] += acc["fees"][ok, :span]
            cum_r[ok, t:] += acc["recv"][ok, :span]
            end = np.minimum(np.where(acc["end"] >= 0, t + acc["end"], T - 1), T - 1)
            rows = np.flatnonzero(ok)
            active_d[rows, t] += 1
            np.add.at(active_d, (rows, end[rows] + 1), -1)
            fp = acc["first"][rows]
            has = (fp >= 0) & (t + fp < T)
            np.add.at(paid_d, (rows[has], t + fp[has]), 1)
            launched[ok, t] += 1
            bought += ok
            busy_until[ok, k] = end[ok]
            used[ok, k] = True
            history.append((ok.copy(), t, acc))
            cash = cash - np.where(ok, acc["fees"][:, 0], 0.0)
        idle = (busy_until < t).all(axis=1) & used.any(axis=1)
        broke = fleet.replace & idle & (cash < (fee or 0.0) + fleet.reserve) & (stopped_t < 0) & (ruin_t < 0)
        ruin_t = np.where(broke, t, ruin_t)

    active = np.cumsum(active_d, axis=1)[:, :T]
    paid_n = np.cumsum(paid_d, axis=1)[:, :T]
    rpa =fleet.risk_per_account if fleet.risk_per_account is not None else risk_per_account(cfg)
    outflow = np.maximum.accumulate(cum_f - cum_r, axis=1)
    bought_cum = np.cumsum(launched, axis=1)
    first_pay = np.where((cum_r > 0).any(axis=1), (cum_r > 0).argmax(axis=1), -1)
    horizons, net_paths = {}, {}
    for h in fleet.horizons_days:
        i = int(np.searchsorted(offsets, h, side="left")) - 1
        net = cum_r[:, i] - cum_f[:, i]
        net_paths[h] = net
        q = np.percentile(net, [5, 25, 50, 75, 95])
        x = 1 + net / fleet.bankroll
        horizons[h] = {
            "ev": float(net.mean()), "se": float(net.std(ddof=1) / math.sqrt(P)) if P > 1 else 0.0,
            "sd": float(net.std(ddof=1)) if P > 1 else 0.0, "p5": float(q[0]), "p25": float(q[1]),
            "median": float(q[2]), "p75": float(q[3]), "p95": float(q[4]), "p_net_pos": float((net > 0).mean()),
            "received": float(cum_r[:, i].mean()), "fees": float(cum_f[:, i].mean()),
            "accounts_bought": float(bought_cum[:, i].mean()), "accounts_paid": float(paid_n[:, i].mean()),
            "lost_fraction": float(1 - paid_n[:, i].sum() / max(bought_cum[:, i].sum(), 1)),
            "p_total_loss": float((cum_r[:, i] == 0).mean()),
            "p_first_payout": float(((first_pay >= 0) & (first_pay <= i)).mean()),
            "t_first_payout_median": float(np.median(first_pay[(first_pay >= 0) & (first_pay <= i)]))
            if ((first_pay >= 0) & (first_pay <= i)).any() else None,
            "capital_p95": float(np.percentile(np.maximum(outflow[:, i], 0.0), 95)),
            "p_ruin": float(((ruin_t >= 0) & (ruin_t <= i)).mean()),
            "p_stopped": float(((stopped_t >= 0) & (stopped_t <= i)).mean()),
            "log_growth": float(np.log(x).mean()) if (x > 0).all() else -math.inf,
            "roc": float(net.mean()) / float(np.percentile(np.maximum(outflow[:, i], 0.0), 95))
            if np.percentile(np.maximum(outflow[:, i], 0.0), 95) > 0 else None,
            "max_active_mean": float(active[:, : i + 1].max(axis=1).mean()),
            "exposure_max_usd": float(active[:, : i + 1].max() * rpa) if rpa is not None else None,
        }
    return {"horizons": horizons, "net_paths": net_paths, "n_paths": P, "n_sessions": T,
            "per_path": {"cum_fees": cum_f, "cum_received": cum_r, "active": active, "bought": bought,
                         "ruin_t": ruin_t, "stopped_t": stopped_t, "paid": paid_n}}

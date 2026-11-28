"""La cuenta como apuesta y el Kelly EXTERIOR de la cartera (risk/05 §2.1-§2.4, §2.6) — FUT-F1 y FUT-F3.

Notación por cuenta: ``C`` coste total (compra + renovaciones + activación), ``X`` retiros RECIBIDOS,
``Y = X − C``. ``π = P(X > 0)``, ``m = E[X | X > 0]``, ``c = E[C]``.

* Rentable en esperanza ⇔ ``π·m > c`` ⇔ ``π > π* = c/m`` (el número de cuentas perdidas no entra).
* Kelly exterior: cada cuenta es una apuesta de coste ``c`` con cuota neta ``b = m/c − 1``;
  ``f* = π − (1 − π)/b`` (aproximación binaria). Con caminos reales se maximiza ``E[ln(1 + S_N/W)]``.
* Nada aquí dimensiona operaciones dentro de una cuenta: eso es ``sizing_diag``/``policies`` (Kelly interior).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .sizing_diag import optimal_f


@dataclass(frozen=True)
class BetStats:
    n: int
    pi: float                 # P(la cuenta cobra algo)
    m: float                  # retiro medio recibido de las que cobran
    c: float                  # coste medio por cuenta
    ev: float                 # π·m − c
    pi_star: float            # c/m (inf si m = 0)
    b: float                  # cuota neta m/c − 1
    kelly: float              # f* binario (fracción del bankroll por cuenta); ≤ 0 → no apostar
    t1_median: float | None   # mediana de la sesión del primer retiro entre las que cobran


def bet_stats(received: np.ndarray, costs: np.ndarray, t_first: np.ndarray | None = None) -> BetStats:
    """Estadística de UNA cuenta-apuesta a partir de caminos (retiros recibidos y costes por camino)."""
    x = np.asarray(received, dtype=np.float64)
    cst = np.asarray(costs, dtype=np.float64)
    if x.shape != cst.shape or x.size == 0:
        raise ValueError("received y costs: mismo tamaño y no vacíos")
    paid = x > 0
    pi = float(paid.mean())
    m = float(x[paid].mean()) if paid.any() else 0.0
    c = float(cst.mean())
    pi_star = c / m if m > 0 else math.inf
    b = m / c - 1 if c > 0 else math.inf
    kelly = binary_kelly(pi, b) if c > 0 and m > 0 else 0.0
    t1 = None
    if t_first is not None and paid.any():
        tf = np.asarray(t_first)[paid]
        t1 = float(np.median(tf))
    return BetStats(int(x.size), pi, m, c, pi * m - c, pi_star, b, kelly, t1)


def binary_kelly(pi: float, b: float) -> float:
    """``f* = π − (1 − π)/b``: fracción del bankroll que se arriesga en UNA cuenta (se pierde entera si no cobra)."""
    if not 0 <= pi <= 1:
        raise ValueError("π en [0, 1]")
    if b <= 0:
        return 0.0 if pi < 1 else 1.0
    return pi - (1 - pi) / b


def kelly_curve(pi: float, b: float, fs: np.ndarray) -> np.ndarray:
    """Crecimiento esperado ``g(f) = π·ln(1 + f·b) + (1 − π)·ln(1 − f)`` (−inf con f ≥ 1)."""
    f = np.asarray(fs, dtype=np.float64)
    with np.errstate(divide="ignore", invalid="ignore"):
        g = pi * np.log1p(f * b) + (1 - pi) * np.log1p(-f)
    return np.where(f < 1, g, -np.inf)


def break_even_pi(c: float, m: float) -> float:
    return c / m if m > 0 else math.inf


def breakeven_receipt(n_paid: int, n_total: int, c: float) -> float:
    """Retiro medio que necesitan las ``n_paid`` cuentas que cobran para cubrir ``n_total`` costes iguales."""
    if not 0 < n_paid <= n_total:
        raise ValueError("0 < n_paid <= n_total")
    return n_total * c / n_paid


def p_at_least_one(n: int, pi: float) -> float:
    """Independientes: ``1 − (1 − π)^N``."""
    return 1 - (1 - pi) ** n


def count_variance(n: int, pi: float, rho: float) -> float:
    """Var(K) de cuentas que cobran con correlación intraclase ρ (beta-binomial): ``Nπ(1−π)[1 + (N−1)ρ]``."""
    return n * pi * (1 - pi) * (1 + (n - 1) * rho)


def min_bankroll(c: float, pi: float, eps: float) -> tuple[int, float]:
    """Intentos ``n = ⌈ln ε / ln(1 − π)⌉`` y bankroll ``W = c·n`` para que P(agotarlo sin cobrar) ≤ ε."""
    if not 0 < pi < 1 or not 0 < eps < 1:
        raise ValueError("π y ε en (0, 1)")
    n = math.ceil(math.log(eps) / math.log(1 - pi) - 1e-12)
    return n, c * n


def log_growth(net: np.ndarray, bankroll: float) -> float:
    """``E[ln(1 + S/W)]`` sobre caminos; −inf si algún camino pierde todo el bankroll o más."""
    x = 1 + np.asarray(net, dtype=np.float64) / bankroll
    if (x <= 0).any():
        return -math.inf
    return float(np.log(x).mean())


def growth_by_n(account_nets: np.ndarray, bankroll: float) -> dict[int, float]:
    """``g(N)`` para N = 1..A con las A cuentas en el orden dado (filas = cuentas, columnas = caminos)."""
    a = np.asarray(account_nets, dtype=np.float64)
    cum = np.cumsum(a, axis=0)
    return {n + 1: log_growth(cum[n], bankroll) for n in range(a.shape[0])}


def kelly_n(account_nets: np.ndarray, bankroll: float, kappa: float = 1.0) -> dict:
    """N de Kelly exterior (máximo de ``g``) y el N fraccionario ``⌊κ·N*⌋`` (mínimo 1 si N* ≥ 1)."""
    if not 0 < kappa <= 1:
        raise ValueError("κ en (0, 1]: por encima de Kelly el crecimiento cae y hacia 2·Kelly llega a 0")
    g = growth_by_n(account_nets, bankroll)
    finite = {n: v for n, v in g.items() if math.isfinite(v)}
    if not finite or max(finite.values()) <= 0:
        return {"n_kelly": 0, "n_fractional": 0, "growth": g}
    n_star = max(finite, key=lambda n: (finite[n], -n))
    return {"n_kelly": n_star, "n_fractional": max(1, math.floor(kappa * n_star + 1e-9)), "growth": g}


def optimal_f_accounts(nets: np.ndarray, cost: float) -> tuple[float, float]:
    """Optimal f de Vince con los resultados por cuenta en unidades de su coste (peor caso ≈ −1)."""
    if cost <= 0:
        raise ValueError("cost > 0")
    return optimal_f(np.asarray(nets, dtype=np.float64) / cost)

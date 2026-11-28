"""Continuar, reemplazar o detener (risk/05 §2.8) — FUT-F4.

* Parada del programa: posterior ``π ~ Beta(α₀ + éxitos, β₀ + fracasos)``; se para cuando
  ``P(π < π*) ≥ conf``. Con prior uniforme y 0 éxitos: ``P = 1 − (1 − π*)^(n+1)``, así que se para tras
  ``n = ⌈ln(1 − conf) / ln(1 − π*)⌉ − 1`` fracasos seguidos.
* Reemplazo de una cuenta perdida: solo si la ventaja en su cota inferior sigue creando valor, la caja cubre
  la tarifa más la reserva, el tamaño cabe en la fracción de Kelly del perfil y hay hueco bajo el tope de
  cuentas de la firma.
* Reset frente a cuenta nueva: con la misma tarifa (Topstep: reset 49 = suscripción 49) son la misma apuesta
  y el reemplazo lo cubre. Cuando el reset es más barato que la compra, resetear domina a comprar si la
  cuenta está perdida. La tabla ``V(estado)`` para resetear una cuenta VIVA queda fuera de esta versión
  (FUT-F4b): el motor no modela el reset de una cuenta en curso.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.stats import beta


def prob_below(successes, failures, pi_star: float, prior: tuple[float, float] = (1.0, 1.0)):
    """``P(π < π* | datos)`` con prior Beta(α₀, β₀). Acepta escalares o arrays."""
    if not 0 < pi_star < 1:
        raise ValueError("π* en (0, 1)")
    a0, b0 = prior
    return beta.cdf(pi_star, a0 + np.asarray(successes), b0 + np.asarray(failures))


def should_stop(successes, failures, pi_star: float, *, conf: float = 0.95,
                prior: tuple[float, float] = (1.0, 1.0)):
    """True donde ``P(π < π*) ≥ conf``."""
    return np.asarray(prob_below(successes, failures, pi_star, prior)) >= conf


def failures_to_stop(pi_star: float, conf: float = 0.95) -> int:
    """Fracasos seguidos (0 éxitos, prior uniforme) tras los que se para."""
    if not 0 < pi_star < 1 or not 0 < conf < 1:
        raise ValueError("π* y conf en (0, 1)")
    return math.ceil(math.log(1 - conf) / math.log(1 - pi_star) - 1e-12) - 1


def replace_decision(*, ev_lcb: float, cash: float, fee: float, reserve: float, active: int, max_accounts: int | None,
                     stake_fraction: float, kelly_fraction: float, kappa: float) -> tuple[bool, str]:
    """Reemplazar una cuenta perdida: devuelve (sí/no, motivo)."""
    if ev_lcb <= 0:
        return False, "la cota inferior del EV por cuenta ya no es positiva"
    if cash < fee + reserve:
        return False, "sin caja para la tarifa y la reserva"
    if max_accounts is not None and active >= max_accounts:
        return False, "sin hueco bajo el tope de cuentas de la firma"
    if stake_fraction > kappa * kelly_fraction:
        return False, "el tamaño supera la fracción de Kelly del perfil"
    return True, "reemplazar"


def reset_or_buy(*, reset_fee: float | None, buy_fee: float) -> str:
    """Cuenta perdida: con reset más barato (y disponible), resetear; si no, comprar. Misma apuesta."""
    if reset_fee is not None and reset_fee < buy_fee:
        return "reset"
    return "buy"

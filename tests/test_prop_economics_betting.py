"""FUT-F1/F3 · la cuenta como apuesta y el Kelly exterior (risk/05 §2; T-F5, T-F6, T-F8, T-F10)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from tradinglab.prop_economics.betting import (
    bet_stats,
    binary_kelly,
    break_even_pi,
    breakeven_receipt,
    count_variance,
    growth_by_n,
    kelly_curve,
    kelly_n,
    log_growth,
    min_bankroll,
    optimal_f_accounts,
    p_at_least_one,
)


def test_bet_stats_exact():
    received = np.array([0, 0, 0, 0, 0, 0, 0, 1000.0, 2000.0, 0])
    costs = np.array([100.0] * 10)
    s = bet_stats(received, costs, t_first=np.array([0, 0, 0, 0, 0, 0, 0, 40, 60, 0]))
    assert (s.n, s.pi, s.m, s.c, s.ev) == (10, 0.2, 1500.0, 100.0, 200.0)
    assert s.pi_star == pytest.approx(100 / 1500) and s.b == pytest.approx(14.0)
    assert s.kelly == pytest.approx(0.2 - 0.8 / 14) and s.t1_median == 50.0


def test_tf10_ten_accounts_three_paid_breakeven():
    m = breakeven_receipt(3, 10, 100.0)
    assert m == pytest.approx(1000 / 3)
    assert 3 * m - 10 * 100.0 == pytest.approx(0.0)
    assert break_even_pi(100.0, m) == pytest.approx(0.3)


def test_tf5_binary_kelly_and_growth_curve():
    assert binary_kelly(0.3, 4.0) == pytest.approx(0.125)
    fs = np.linspace(0.0, 0.5, 5001)
    g = kelly_curve(0.3, 4.0, fs)
    assert fs[int(np.argmax(g))] == pytest.approx(0.125, abs=1e-3)
    # el crecimiento cruza cero cerca de 2·Kelly (exacto en el límite continuo; con b = 4, en ≈ 2,2·f*)
    zero = fs[np.flatnonzero((g[1:] < 0) & (g[:-1] >= 0))[0] + 1]
    assert 0.25 < zero < 0.30
    assert binary_kelly(0.1, 4.0) < 0                                            # sin ventaja: no apostar


def test_tf6_count_variance_beta_binomial_matches_mc():
    n, pi, rho = 10, 0.2, 0.3
    a = pi * (1 / rho - 1)
    b = (1 - pi) * (1 / rho - 1)
    rng = np.random.default_rng(5)
    p = rng.beta(a, b, size=200_000)
    k = rng.binomial(n, p)
    se = k.var() * math.sqrt(2 / k.size) * 3
    assert abs(k.var() - count_variance(n, pi, rho)) < se
    assert count_variance(n, pi, 0.0) == pytest.approx(n * pi * (1 - pi))
    assert p_at_least_one(10, 0.2) == pytest.approx(1 - 0.8**10)


def test_tf8_min_bankroll():
    assert min_bankroll(100.0, 0.1, 0.05) == (29, 2900.0)


def test_growth_by_n_and_kelly_n():
    nets = np.array([[-100.0, 900.0, -100.0, -100.0],
                     [-100.0, -100.0, 900.0, -100.0],
                     [-100.0, -100.0, -100.0, -100.0]])
    g = growth_by_n(nets, 1000.0)
    assert g[1] == pytest.approx(np.mean(np.log([0.9, 1.9, 0.9, 0.9])))
    assert g[3] == pytest.approx(np.mean(np.log([0.7, 1.7, 1.7, 0.7])))
    k = kelly_n(nets, 1000.0, kappa=0.5)
    assert k["n_kelly"] == max(g, key=lambda n: (g[n], -n)) and k["n_fractional"] >= 1
    assert log_growth(np.array([-1000.0, 10.0]), 1000.0) == -math.inf
    with pytest.raises(ValueError):
        kelly_n(nets, 1000.0, kappa=1.5)


def test_optimal_f_accounts_scale():
    f, frac = optimal_f_accounts(np.array([-100.0, -100.0, 400.0]), 100.0)
    assert 0 < f < 1 and frac == pytest.approx(f)

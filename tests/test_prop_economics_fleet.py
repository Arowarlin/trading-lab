"""FUT-F2 · flota con tesorería común (risk/05 §4; T-F1 a T-F4 y T-F11)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pytest
from test_prop_economics_project import START, day, synthetic

from tradinglab.config import ROOT
from tradinglab.prop_economics.fleet import FleetConfig, risk_per_account, simulate_fleet
from tradinglab.prop_economics.policies import SizingPolicy
from tradinglab.prop_economics.pools import synthetic_pool
from tradinglab.prop_economics.project import ProjectConfig, session_offsets, simulate_project
from tradinglab.prop_economics.rules import load_program
from tradinglab.prop_economics.simulate import stationary_bootstrap_indices

TOPSTEP = load_program(ROOT / "config" / "prop_economics" / "programs" / "topstep_50k_combine_xfa.yaml")
POOL = synthetic_pool(mu_gross_r=0.13, rr=1.5, risk_usd=50.0, cost_rt=2.22, n_days=300, seed=7, start=START)
CFG = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=START, assume_processing_days=3,
                    sizing=SizingPolicy("fixed", 52.22, risk_usd=500.0))
H = 120


def single(idx: np.ndarray, h: int = H) -> np.ndarray:
    c = replace(CFG, budget=1e12, max_accounts=1, horizons_days=(h,))
    return simulate_project(TOPSTEP, POOL, c, n_paths=idx.shape[0], seed=0, idx=idx)["net_paths"][h]


def test_tf1_one_slot_without_replacement_equals_single_bet():
    T = len(session_offsets(START, H))
    idx = stationary_bootstrap_indices(len(POOL), 2 * T, 200, 1.0, 3)
    fl = simulate_fleet(TOPSTEP, POOL, CFG, FleetConfig(n_slots=1, bankroll=1e9, horizons_days=(H,), replace=False),
                        n_paths=200, seed=0, idx=idx)
    assert np.allclose(fl["net_paths"][H], single(idx[:, :T]), atol=1e-9)


def test_tf2_independent_slots_sum_of_single_bets():
    T = len(session_offsets(START, H))
    by_slot = [stationary_bootstrap_indices(len(POOL), 2 * T, 150, 1.0, 10 + k) for k in range(3)]
    fl = simulate_fleet(TOPSTEP, POOL, CFG, FleetConfig(n_slots=3, bankroll=1e9, horizons_days=(H,), replace=False,
                                                        independent=True), n_paths=150, seed=0, idx_by_slot=by_slot)
    expected = sum(single(m[:, :T]) for m in by_slot)
    assert np.allclose(fl["net_paths"][H], expected, atol=1e-9)
    assert fl["horizons"][H]["accounts_bought"] == 3.0


def test_tf3_identical_days_staggered_accounts_are_shifted_copies():
    prog = synthetic()
    pool = [day([0, 600])]                         # todos los días iguales: aprueba y cobra igual
    c = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=START)
    fl = simulate_fleet(prog, pool, c, FleetConfig(n_slots=2, bankroll=1e6, horizons_days=(40,), launch_spacing=5,
                                                   replace=False), n_paths=3, seed=0, mean_block=1.0)
    f = fl["per_path"]["cum_fees"]
    r = fl["per_path"]["cum_received"]
    one = simulate_fleet(prog, pool, c, FleetConfig(n_slots=1, bankroll=1e6, horizons_days=(40,), replace=False),
                         n_paths=3, seed=0, mean_block=1.0)["per_path"]
    f1, r1 = one["cum_fees"], one["cum_received"]
    assert np.allclose(f[:, 5:], f1[:, 5:] + f1[:, :-5]) and np.allclose(r[:, 5:], r1[:, 5:] + r1[:, :-5])
    assert np.allclose(f, f[0]) and fl["per_path"]["active"][:, 5].tolist() == [2, 2, 2]


def test_tf4_treasury_cannot_replace_without_cash_and_capital():
    prog = synthetic()                             # tarifa única 100, activación 150
    pool = [day([0, -2500])]                       # rompe el primer día
    c = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=START)
    fl = simulate_fleet(prog, pool, c, FleetConfig(n_slots=1, bankroll=250.0, horizons_days=(30,), replace_every=1),
                        n_paths=2, seed=0, mean_block=1.0)
    pp, h = fl["per_path"], fl["horizons"][30]
    assert pp["bought"].tolist() == [2, 2]         # 250 de caja: dos compras de 100; la tercera no cabe
    assert (h["fees"], h["capital_p95"], h["p_ruin"], h["p_total_loss"]) == (200.0, 200.0, 1.0, 1.0)
    assert pp["ruin_t"].tolist() == [2, 2]


def test_tf11_exposure_three_fixed_accounts():
    assert risk_per_account(CFG) == pytest.approx(9 * 52.22)
    prog = synthetic()
    pool = [day([0, 100])]
    c = replace(CFG, start_date=START)
    fl = simulate_fleet(prog, pool, c, FleetConfig(n_slots=3, bankroll=1e6, horizons_days=(30,), replace=False),
                        n_paths=2, seed=0, mean_block=1.0)
    assert fl["horizons"][30]["exposure_max_usd"] == pytest.approx(1409.94)



def test_kelly_stake_caps_concurrent_accounts():
    prog = synthetic()                             # tarifa 100
    pool = [day([0, 100])]                         # nunca rompe: las cuentas siguen activas
    c = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=START)
    # caja 1.000 y κ·f* = 0,25 → coste conjunto ≤ 250 → solo 2 de las 5 cuentas (misma estrategia)
    fl = simulate_fleet(prog, pool, c, FleetConfig(n_slots=5, bankroll=1000.0, horizons_days=(30,),
                                                   max_stake_fraction=0.25), n_paths=2, seed=0, mean_block=1.0)
    assert fl["per_path"]["bought"].tolist() == [2, 2]
    ind = simulate_fleet(prog, pool, c, FleetConfig(n_slots=5, bankroll=1000.0, horizons_days=(30,), independent=True,
                                                    max_stake_fraction=0.25), n_paths=2, seed=0, mean_block=1.0)
    # independientes: cada cuenta ≤ 0,25 × caja; tras cada compra la caja baja 100 → 1000, 900, 800, 700, 600
    assert ind["per_path"]["bought"].tolist() == [5, 5]
    # con el coste esperado por cuenta c = 300 (no la tarifa inicial de 100) no cabe ninguna: 300 > 0,25 × 1.000
    none = simulate_fleet(prog, pool, c, FleetConfig(n_slots=5, bankroll=1000.0, horizons_days=(30,),
                                                     max_stake_fraction=0.25, stake_cost=300.0),
                          n_paths=2, seed=0, mean_block=1.0)
    assert none["per_path"]["bought"].tolist() == [0, 0]


def test_stop_rule_halts_replacement():
    prog = synthetic()
    pool = [day([0, -2500])]
    c = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=date(2027, 2, 1))
    fl = simulate_fleet(prog, pool, c, FleetConfig(n_slots=1, bankroll=1e6, horizons_days=(90,), replace_every=1,
                                                   stop_pi_star=0.10), n_paths=2, seed=0, mean_block=1.0)
    # cada cuenta rompe el día que empieza: tras ver 28 fracasos la regla para y no se lanza la 29.ª
    assert fl["per_path"]["bought"].tolist() == [28, 28]
    assert fl["horizons"][90]["p_stopped"] == 1.0 and fl["horizons"][90]["p_ruin"] == 0.0

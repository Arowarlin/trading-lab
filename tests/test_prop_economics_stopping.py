"""FUT-F4 · continuar, reemplazar o detener (risk/05 §2.8; T-F7)."""

from __future__ import annotations

import numpy as np
import pytest

from tradinglab.prop_economics.stopping import (
    failures_to_stop,
    prob_below,
    replace_decision,
    reset_or_buy,
    should_stop,
)


def test_tf7_failures_to_stop_uniform_prior():
    assert failures_to_stop(0.10) == 28 and failures_to_stop(0.05) == 58
    assert prob_below(0, 28, 0.10) == pytest.approx(1 - 0.9**29)
    assert bool(should_stop(0, 28, 0.10)) and not bool(should_stop(0, 27, 0.10))
    assert should_stop(np.array([0, 3]), np.array([28, 28]), 0.10).tolist() == [True, False]


def test_replace_decision_reasons():
    base = dict(ev_lcb=50.0, cash=500.0, fee=49.0, reserve=100.0, active=2, max_accounts=5, stake_fraction=0.01,
                kelly_fraction=0.05, kappa=0.5)
    assert replace_decision(**base) == (True, "reemplazar")
    assert replace_decision(**{**base, "ev_lcb": 0.0})[0] is False
    assert replace_decision(**{**base, "cash": 120.0})[0] is False
    assert replace_decision(**{**base, "active": 5})[0] is False
    assert replace_decision(**{**base, "stake_fraction": 0.03})[0] is False


def test_reset_or_buy():
    assert reset_or_buy(reset_fee=49.0, buy_fee=49.0) == "buy"
    assert reset_or_buy(reset_fee=30.0, buy_fee=49.0) == "reset"
    assert reset_or_buy(reset_fee=None, buy_fee=49.0) == "buy"

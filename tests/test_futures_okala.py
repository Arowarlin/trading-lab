"""FUT-RN-2 · port de Okala v4: piezas con cifras exactas (sin datos reales)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradinglab.futures import okala as ok


def test_split_and_qty_like_pine():
    assert [ok.f_split(n) for n in (1, 2, 3, 4, 20)] == [(1, 0, 0), (1, 0, 1), (2, 0, 1), (2, 1, 1), (10, 5, 5)]
    assert (ok.qty("A+", 15.0), ok.qty("B", 15.0), ok.qty("B", 45.0), ok.qty("A+", 5.0)) == (16, 14, 4, 20)


def test_near_level_and_tp3():
    assert ok.near_level(21018.0, 3.0) and ok.near_level(20983.0, 3.0) and not ok.near_level(21050.0, 3.0)
    # largo: e = 21000, sl = 15 -> t2 = 21045, límite 21120; imán 21060 gana al nivel 21080
    assert ok.f_tp3(True, 21000.0, 21045.0, 15.0, [(21060.0, 1, 1)]) == 21060.0
    assert ok.f_tp3(True, 21000.0, 21045.0, 15.0, []) == 21080.0
    assert ok.f_tp3(True, 21000.0, 21095.0, 15.0, []) == 21120.0          # límite incluido (≤ 8·sl)
    assert ok.f_tp3(True, 21000.0, 21125.0, 15.0, []) is None


def _trade(legs):
    return ok.Trade(side=1, sig=0, e=100.0, s=85.0, t1=122.5, t2=145.0, tf=175.0, sl=15.0, grade="B", n=4,
                    legs=legs)


def test_tp1_then_breakeven_stop():
    tr = _trade([[2, 122.5, True], [1, 145.0, True], [1, 175.0, True]])
    slip = 0.25
    # vela 1: entrada 100 + 0,25; atraviesa TP1 -> 2 contratos fuera, BE desde la siguiente
    assert ok.step_trade(tr, 1, 100.0, 122.75, 99.5, None, slip) == 0 and tr.state == 1
    # vela 2: toca el precio de la señal (100) -> el resto sale en BE menos el deslizamiento
    assert ok.step_trade(tr, 2, 110.0, 111.0, 99.0, None, slip) == 3
    expected = (2 * (122.5 - 100.25) * 2 - 2 * 0.61 * 2) + 2 * ((99.75 - 100.25) * 2 - 2 * 0.61)
    assert tr.pnl == pytest.approx(expected)


def test_stop_wins_same_bar_and_time_exit():
    tr = _trade([[2, 122.5, True], [1, 145.0, True], [1, 175.0, True]])
    assert ok.step_trade(tr, 1, 100.0, 130.0, 80.0, None, 0.25) == -1     # toca stop y TP1: gana el stop
    assert tr.pnl == pytest.approx(4 * ((84.75 - 100.25) * 2 - 2 * 0.61))
    tr = _trade([[2, 122.5, True], [1, 145.0, True], [1, 175.0, True]])
    tr.sig = 0
    assert ok.step_trade(tr, ok.MAX_BARS, 100.0, 101.0, 99.0, 100.5, 0.25) == 4
    assert tr.pnl == pytest.approx(4 * ((100.25 - 100.25) * 2 - 2 * 0.61))


def test_fork_detection_long():
    rows = [(100.0, 160.0, 95.0, 150.0)] * 5 + [(150.0, 155.0, 100.0, 120.0),     # caída grande (cap)
                                               (108.0, 110.0, 100.0, 107.0),     # iniciación: mecha inferior
                                               (107.0, 112.0, 101.0, 111.0)]     # horquilla: mínimo >= anterior
    idx = pd.date_range("2023-03-01 09:30", periods=len(rows), freq="3min", tz="America/New_York")
    b3 = pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"])
    f = ok.features(b3, np.full(len(rows), 15.0))
    assert bool(f["fork_l"][-1]) and not bool(f["fork_l"][-2])

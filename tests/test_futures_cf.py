"""Tanda «Chart Fanatics» (FUT-MM-1, FUT-ST-1, FUT-VW-1, FUT-VA-1): piezas con cifras exactas, sin datos reales."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np

from tradinglab.futures import m1_exec as mx
from tradinglab.futures import mbb_ote as mm
from tradinglab.futures import stage_analysis as st
from tradinglab.futures import value_area_reversion as va
from tradinglab.futures import vwap_pullback as vw


def _d(rows):
    a = np.array(rows, dtype=float)
    return SimpleNamespace(o=a[:, 0], h=a[:, 1], l=a[:, 2], c=a[:, 3])


def test_exec_breakeven_target_and_gap():
    d = _d([(100, 105, 99, 104), (104, 111, 103, 110), (110, 112, 99.5, 100)])
    # BE al tocar 110 en el minuto 1; el minuto 2 baja a 100 -> salida en la entrada
    assert mx.exec_trade(d, 0, 2, 1, 100.0, 90.0, 120.0, be_level=110.0) == (100.0, 2, "stop")
    d = _d([(100, 101, 99, 100), (100, 120, 99, 119), (119, 120.25, 118, 120)])
    assert mx.exec_trade(d, 0, 2, 1, 100.0, 90.0, 120.0) == (120.0, 2, "target")   # 120 exacto no basta
    d = _d([(100, 101, 99, 100), (107, 108, 106, 107)])
    assert mx.exec_trade(d, 0, 1, -1, 100.0, 105.0, 90.0) == (107.0, 1, "stop")    # hueco por encima del stop
    d = _d([(100, 101, 99, 100), (100, 102, 98, 101.5)])
    assert mx.exec_trade(d, 0, 1, 1, 100.0, 90.0, 120.0) == (101.5, 1, "time")


def test_mbb_sweep_and_mss():
    rows = [(98, 99, 97.5, 98.5), (98.5, 99.5, 98, 99), (98, 102, 97, 101), (101, 104, 100, 103),
            (103, 103.5, 96, 96.5)]
    o, h, lo, c = (np.array(x) for x in zip(*rows))
    tdm = np.array([mx.T(1, 0), mx.T(1, 15), mx.T(2, 0), mx.T(2, 15), mx.T(8, 0)])
    assert mm.mm_setup(o, h, lo, c, tdm, 100.0, -1) == (4, 104.0, 3)
    tdm[4] = mx.T(7, 45)                                   # MSS antes de las 8:00 -> no se opera
    assert mm.mm_setup(o, h, lo, c, tdm, 100.0, -1) is None


def test_value_area_profile_and_failed_auction():
    lo = np.array([100.0, 101.0, 102.0, 103.0])
    poc, val, vah = va.profile(lo, lo.copy(), np.array([10.0, 50.0, 30.0, 10.0]))
    assert (poc, val, vah) == (101.0, 101.0, 102.0)
    h = np.array([111.0, 113.0, 112.5])
    lw = np.array([107.0, 110.5, 109.0])
    c = np.array([111.0, 112.0, 109.5])
    tdm = np.array([mx.T(3, 0), mx.T(3, 5), mx.T(3, 10)])
    assert va.va_signals(h, lw, c, tdm, 100.0, 110.0) == [(2, -1, 112.75)]


def test_vwap_pullback_signal():
    n = 25
    o = np.full(n, 101.0)
    h = np.full(n, 101.5)
    lo = np.full(n, 100.5)
    c = np.full(n, 101.0)
    o[-1], h[-1], lo[-1], c[-1] = 101.0, 101.5, 99.5, 101.2
    vwv = np.full(n, 100.0)
    tdm = np.full(n, mx.T(9, 0))
    ns = np.arange(n) * vw.BAR_NS
    j, side = vw.vw_signals(o, h, lo, c, vwv, tdm, ns)
    assert j.tolist() == [24] and side.tolist() == [1]


def test_fair_price_signal_after_local_low():
    from tradinglab.futures import fair_price as fp

    rows = [(100, 100.5, 98, 98.5), (98.5, 98.6, 96, 96.2), (96.2, 97.0, 96.1, 96.9), (96.9, 97.6, 96.8, 97.5),
            (97.5, 98.2, 97.4, 98.1)]
    o, h, lo, c = (np.array(x) for x in zip(*rows))
    tdm = np.array([mx.T(9, 30 + i) for i in range(5)])
    assert fp.fp_signals(o, h, lo, c, tdm, 100.0) == [(4, 1)]
    lo[3] = 95.5                                           # mínimo nuevo en la 2.ª vela: la racha vuelve a cero
    assert fp.fp_signals(o, h, lo, c, tdm, 100.0) == []


def test_stages():
    up = np.arange(1.0, 61.0)
    assert st.stages(up)[-1] == 2 and st.stages(up[::-1])[-1] == 4
    assert st.stages(np.full(60, 50.0))[-1] == 0

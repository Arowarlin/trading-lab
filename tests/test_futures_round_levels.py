"""FUT-RN-1 · niveles 20/80 frente a placebo, con velas sintéticas (cifras exactas)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from tradinglab.futures import round_levels as rl

NY = "America/New_York"


def bars(start: str, rows: list[tuple[float, float, float, float]], minutes: int = 3) -> pd.DataFrame:
    idx = pd.date_range(start, periods=len(rows), freq=f"{minutes}min", tz=NY)
    return pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"])


def test_aggregate_3min_exact_and_incomplete_block_dropped():
    idx = pd.date_range("2023-03-01 09:30", periods=5, freq="min", tz=NY)
    m1 = pd.DataFrame({"open": [1, 2, 3, 4, 5.0], "high": [2, 5, 4, 6, 7.0], "low": [0.5, 1, 2, 3, 4.0],
                       "close": [2, 3, 4, 5, 6.0], "volume": 1}, index=idx)
    b = rl.aggregate(m1, 3)
    assert len(b) == 1 and b.iloc[0].tolist() == [1.0, 5.0, 0.5, 4.0]


def test_long_signal_on_level_20_and_not_on_placebo():
    b3 = bars("2023-03-01 09:30", [(21025.0, 21030.0, 21019.0, 21028.0)])
    sl = np.array([15.0])
    s = rl.signals(b3, sl, rl.TEST, {pd.Timestamp("2023-03-01").date()})
    assert s[["side", "level"]].values.tolist() == [[1, 21020.0]]
    assert rl.signals(b3, sl, rl.PLACEBO, {pd.Timestamp("2023-03-01").date()}).empty


def test_signal_outside_window_or_invalid_session_dropped():
    b3 = bars("2023-03-01 12:00", [(21025.0, 21030.0, 21019.0, 21028.0)])
    assert rl.signals(b3, np.array([15.0]), rl.TEST, {pd.Timestamp("2023-03-01").date()}).empty
    b3 = bars("2023-03-01 09:30", [(21025.0, 21030.0, 21019.0, 21028.0)])
    assert rl.signals(b3, np.array([15.0]), rl.TEST, set()).empty


def test_simulate_target_stop_first_and_time_exit_exact():
    day = pd.Timestamp("2023-03-01").date()
    sig = pd.DataFrame({"i": [0], "time": [pd.Timestamp("2023-03-01 09:30", tz=NY)], "session": [day], "side": [1],
                        "level": [21020.0], "sl": [15.0]})
    # entrada 21030 en la vela 1; objetivo 21052,5 atravesado en 1 tick en la vela 2
    b3 = bars("2023-03-01 09:30", [(21025, 21030, 21019, 21028), (21030, 21040, 21025, 21035),
                                   (21035, 21052.75, 21030, 21050)])
    tr = rl.simulate(b3, sig)
    assert tr["how"].tolist() == ["target"] and tr["r_net"].iloc[0] == pytest.approx((22.5 * 2 - 2.22) / 30)
    # misma vela toca stop (21015) y objetivo: gana el stop
    b3 = bars("2023-03-01 09:30", [(21025, 21030, 21019, 21028), (21030, 21060, 21010, 21035)])
    tr = rl.simulate(b3, sig)
    assert tr["how"].tolist() == ["stop"] and tr["r_net"].iloc[0] == pytest.approx((-15 * 2 - 2.22) / 30)
    # objetivo tocado sin atravesar y sin stop: salida por tiempo al cierre de la última vela
    b3 = bars("2023-03-01 09:30", [(21025, 21030, 21019, 21028), (21030, 21052.5, 21025, 21040)])
    tr = rl.simulate(b3, sig)
    assert tr["how"].tolist() == ["time"] and tr["exit"].iloc[0] == 21040


def test_one_position_at_a_time():
    day = pd.Timestamp("2023-03-01").date()
    sig = pd.DataFrame({"i": [0, 1], "time": pd.to_datetime(["2023-03-01 09:30", "2023-03-01 09:33"]).tz_localize(NY),
                        "session": [day, day], "side": [1, 1], "level": [21020.0, 21020.0], "sl": [15.0, 15.0]})
    b3 = bars("2023-03-01 09:30", [(21025, 21030, 21019, 21028), (21030, 21040, 21025, 21035),
                                   (21035, 21040, 21030, 21038)])
    assert len(rl.simulate(b3, sig)) == 1


def test_stop_points_clamp():
    assert rl.stop_points(np.array([5.0, 30.0, 100.0, np.nan])).tolist() == [15.0, 24.0, 45.0, 15.0]


def test_load_never_reads_oos2(tmp_path):
    idx = pd.DatetimeIndex(["2023-12-29 15:00", "2024-01-02 15:00"], tz="UTC", name="time")
    pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "volume": 1}, index=idx).to_parquet(
        tmp_path / "nq.parquet")
    m1 = rl.load_m1(tmp_path / "nq.parquet")
    assert len(m1) == 1 and m1.index.max() < rl.OOS2_START

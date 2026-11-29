"""FUT-RN-3 · rupturas de niveles redondos, con velas sintéticas (cifras exactas)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from tradinglab.futures import round_breaks as rb

NY = "America/New_York"
DAY = {pd.Timestamp("2023-03-01").date()}


def bars(start: str, rows):
    idx = pd.date_range(start, periods=len(rows), freq="3min", tz=NY)
    return pd.DataFrame(rows, index=idx, columns=["open", "high", "low", "close"])


def test_bull_break_of_00_and_not_placebo():
    b3 = bars("2023-03-01 09:30", [(20990.0, 21012.0, 20988.0, 21010.0)])   # cuerpo 20 de rango 24
    s = rb.break_signals(b3, np.array([15.0]), rb.TEST, DAY)
    assert s[["side", "level"]].values.tolist() == [[1, 21000.0]]
    assert rb.break_signals(b3, np.array([15.0]), rb.PLACEBO, DAY).empty


def test_bear_break_and_weak_body_rejected():
    b3 = bars("2023-03-01 09:30", [(21010.0, 21012.0, 20988.0, 20990.0)])
    assert rb.break_signals(b3, np.array([15.0]), rb.TEST, DAY)[["side", "level"]].values.tolist() == [[-1, 21000.0]]
    b3 = bars("2023-03-01 09:30", [(20995.0, 21040.0, 20960.0, 21005.0)])   # cuerpo 10 de rango 80: débil
    assert rb.break_signals(b3, np.array([15.0]), rb.TEST, DAY).empty


def test_nearest_level_when_crossing_two():
    b3 = bars("2023-03-01 09:30", [(20950.0, 21160.0, 20945.0, 21150.0)])
    assert rb.break_signals(b3, np.array([15.0]), rb.TEST, DAY)["level"].tolist() == [21000.0]


def test_window_and_session_filters():
    b3 = bars("2023-03-01 12:00", [(20990.0, 21012.0, 20988.0, 21010.0)])
    assert rb.break_signals(b3, np.array([15.0]), rb.TEST, DAY).empty
    b3 = bars("2023-03-01 09:30", [(20990.0, 21012.0, 20988.0, 21010.0)])
    assert rb.break_signals(b3, np.array([15.0]), rb.TEST, set()).empty

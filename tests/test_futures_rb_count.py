"""FUT-D2 · scripts/futures_rb_count.py con velas sintéticas (sin datos reales)."""

from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rb_count", ROOT / "scripts" / "futures_rb_count.py")
rbc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rbc)


def day(d: str, inst: int = 1, start: str = "00:00", end: str = "16:59", drop: tuple[str, ...] = ()) -> pd.DataFrame:
    idx = pd.date_range(f"{d} {start}", f"{d} {end}", freq="min", tz="America/New_York")
    idx = idx[~idx.strftime("%H:%M").isin(drop)]
    return pd.DataFrame({"open": 100.0, "high": 100.25, "low": 99.75, "close": 100.0, "volume": 10,
                         "instrument_id": inst}, index=idx)


def to_parquet(bars: pd.DataFrame, path: Path) -> Path:
    frame = bars.copy()
    frame.insert(0, "ts_event", frame.index.tz_convert("UTC"))
    frame.reset_index(drop=True).to_parquet(path, index=False)
    return path


def test_load_never_reads_oos2(tmp_path):
    p = to_parquet(pd.concat([day("2023-12-29"), day("2024-01-02")]), tmp_path / "ES.parquet")
    bars = rbc.load_bars(p)
    assert bars.index.max() < pd.Timestamp("2024-01-01", tz="America/New_York")
    assert set(bars.index.date) == {date(2023, 12, 29)}


def test_sessions_roll_and_early_close():
    bars = pd.concat([day("2023-03-13", 1), day("2023-03-14", 1), day("2023-03-15", 2),
                      day("2023-03-16", 2, end="12:59")])
    s = rbc.sessions_table(bars, "ES")
    assert s["roll_excluded"].tolist() == [False, True, True, False]
    assert s["early_close"].tolist() == [False, False, False, True]


def test_count_excludes_gap_roll_early_close_and_has_no_outcome_columns():
    days = [day(d.date().isoformat()) for d in pd.bdate_range("2023-03-01", "2023-03-07")]   # 5 sesiones
    days[1] = day("2023-03-02", drop=("09:45",))                       # hueco dentro de la ventana RB-02
    days[4] = day("2023-03-07", end="12:59")                           # cierre anticipado
    c = rbc.count_family_test(pd.concat(days), "RB-02", "ES")
    row = c.loc[2023]
    assert (row["sessions_rth"], row["excl_d1_gap"], row["excl_d2_roll"], row["excl_d3_early_close"],
            row["sessions_valid"]) == (5, 1, 0, 1, 3)
    assert row["window_coverage"] == round(299 / 300, 4) and bool(row["d1_ok"])   # 1 minuto de 300 ausente
    assert row["events"] == 0                                              # velas planas: sin impulso
    assert not {"pnl", "r_net", "outcome", "exit", "target_hit", "stop_hit"} & {x.lower() for x in c.columns}

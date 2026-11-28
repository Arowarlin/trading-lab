"""FUT-D2: conteo de FUT-RB-1 sin desenlaces, exclusiones D-1…D-3 y contaminación en solo lectura."""

from __future__ import annotations

import sqlite3
from datetime import date

import pandas as pd
import pytest

from tradinglab.futures import rb_count as rc

NY = "America/New_York"


def norm_day(d: str, iid: int, *, drive: bool = True, skip: tuple[str, ...] = ()) -> pd.DataFrame:
    """Un día de ES como lo deja ``build_ohlcv`` (``ts_event`` UTC); con ``drive`` hay un opening drive largo."""
    idx = pd.date_range(f"{d} 09:30", f"{d} 15:59", freq="min", tz=NY)
    df = pd.DataFrame({"open": 100.0, "high": 100.25, "low": 99.75, "close": 100.0, "volume": 10,
                       "instrument_id": iid}, index=idx)
    if drive:   # 9:30 abre 100 y 9:34 cierra 101: largo en 9:35, stop bajo el mínimo 97,00 − 1 tick (3,25 pt)
        df.loc[pd.Timestamp(f"{d} 09:31", tz=NY), ["low"]] = 97.0
        df.loc[pd.Timestamp(f"{d} 09:34", tz=NY), ["high", "close"]] = [101.0, 101.0]
    df = df.loc[~df.index.strftime("%H:%M").isin(skip)]
    return df.reset_index(names="ts_event").assign(ts_event=lambda f: f["ts_event"].dt.tz_convert("UTC"))


def test_output_has_no_outcome_columns():
    banned = ("pnl", "r_net", "exit", "target", "hit", "win", "outcome")
    assert not [c for c in rc.COLUMNS if any(b in c.lower() for b in banned)]


def test_rb02_es_counts_events_and_seals_oos2():
    days = ["2023-12-27", "2023-12-28", "2023-12-29", "2024-01-02", "2024-01-03"]
    bars = pd.concat([norm_day(d, 7) for d in days])
    out = rc.count_family({"ES": bars})
    df = out[("RB-02", "ES")]
    assert list(df.index) == [2023]                                   # 2024 no se lee
    assert (df.loc[2023, "sessions"], df.loc[2023, "events"], df.loc[2023, "tradable"]) == (3, 3, 3)
    assert df.loc[2023, "coverage_pct"] == 100.0
    assert ("RB-02", "GC") not in out                                 # GC sin barras: Sin datos
    md = rc.to_markdown(out, rc.contamination("no-existe.db"), today=date(2026, 11, 28))
    assert "Sin datos: RB-02-GC, RB-04-GC" in md and "MES 0,61 y MGC 0,96" in md and "| RB-02-ES | 3 | 3 |" in md


def test_d1_gap_d2_roll_and_d3_early_close():
    days = ["2023-11-20", "2023-11-21", "2023-11-22", "2023-11-24", "2023-11-27", "2023-11-28"]
    frames = []
    for d in days:
        iid = 8 if d >= "2023-11-27" else 7                           # roll: el 27 cambia de contrato
        skip = ("09:33",) if d == "2023-11-21" else ()                # hueco dentro de la ventana de RB-02
        frames.append(norm_day(d, iid, skip=skip))
    flags = rc.session_flags(rc.to_ny(pd.concat(frames)), rc.WINDOWS[("RB-02", "ES")])
    assert flags.loc[date(2023, 11, 21), "d1"]
    assert flags.loc[date(2023, 11, 24), "d3"]                        # día después de Acción de Gracias: cierre anticipado
    assert flags.loc[date(2023, 11, 27), "d2"] and flags.loc[date(2023, 11, 24), "d2"]    # roll y sesión anterior
    assert not flags.loc[date(2023, 11, 28), "d2"] and not flags.loc[date(2023, 11, 20), "d1"]
    df = rc.count_test(rc.to_ny(pd.concat(frames)), "RB-02", "ES")
    row = df.loc[2023]
    assert (row["sessions"], row["excl_d3"], row["excl_d2"], row["excl_d1"], row["sessions_valid"]) == (6, 1, 1, 1, 3)
    assert row["events_excl_d3"] == 1 and row["events_excl_d2"] == 1 and row["tradable"] == 3


def test_contamination_reads_only(tmp_path):
    db = tmp_path / "lab.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE strategy_trials (id INTEGER PRIMARY KEY, family TEXT, symbol TEXT, "
                "window_start TEXT, window_end TEXT)")
    con.executemany("INSERT INTO strategy_trials (family, symbol, window_start, window_end) VALUES (?, ?, ?, ?)",
                    [("orb", "US500", "2017-01-01", "2026-01-01"), ("orb", "US500", "2018-01-01", "2025-01-01"),
                     ("trend", "EURUSD", "2010-01-01", "2020-01-01")])
    con.commit()
    con.close()
    out = rc.contamination(db)
    assert out.to_dict("records") == [{"family": "orb", "symbol": "US500", "trials": 2,
                                       "first_window": "2017-01-01", "last_window": "2026-01-01"}]
    ro = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        ro.execute("DELETE FROM strategy_trials")
    ro.close()



def test_cost_filter_uses_topstepx_all_in_fees():
    """OP-7: MES 0,61 por lado. Stop de 2,5 pt: 2·(0,61+1,25)/(2,5·5) = 0,2976 > 0,25 → no se opera."""
    assert rc.spec_for("ES").commission_side == 0.61 and rc.spec_for("GC").commission_side == 0.96
    day = norm_day("2023-12-27", 7)
    hhmm = day["ts_event"].dt.tz_convert(NY).dt.strftime("%H:%M")
    day.loc[hhmm == "09:31", "low"] = 97.75                       # stop 97,50: 2,5 pt desde 100
    df = rc.count_test(rc.to_ny(day), "RB-02", "ES")
    assert (df.loc[2023, "events"], df.loc[2023, "cost_filter"], df.loc[2023, "tradable"]) == (1, 1, 0)

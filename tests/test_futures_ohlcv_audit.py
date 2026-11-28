"""Auditoría de los M1 de Research B (scripts/futures_ohlcv_audit.py) con datos sintéticos."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ohlcv_audit", ROOT / "scripts" / "futures_ohlcv_audit.py")
aud = importlib.util.module_from_spec(spec)
spec.loader.exec_module(aud)


def day(d: str, inst: int, end: str = "16:59") -> pd.DataFrame:
    idx = pd.date_range(f"{d} 00:00", f"{d} {end}", freq="min", tz="America/New_York")
    return pd.DataFrame({"ts_event": idx.tz_convert("UTC"), "open": 100.0, "high": 100.25, "low": 99.75,
                         "close": 100.0, "volume": 5, "instrument_id": inst})


def test_audit_counts_rolls_early_close_and_coverage(tmp_path):
    norm = tmp_path / "futures" / "norm" / "ohlcv-1m"
    norm.mkdir(parents=True)
    frame = pd.concat([day("2023-03-13", 1), day("2023-03-14", 2), day("2023-03-15", 2, end="12:59")])
    frame.to_parquet(norm / "ES.parquet", index=False)
    r = aud.audit_root(tmp_path / "futures", "ES")
    assert (r["rows"], r["monotonic"], r["dup_ts"], r["price_le_0"], r["ohlc_bad"]) == (len(frame), True, 0, 0, 0)
    assert [(x["date"], x["from"], x["to"]) for x in r["rolls"]] == [("2023-03-14", "id 1", "id 2")]
    (cov,) = r["coverage"]
    assert (cov["sessions"], cov["early_close"], cov["rth_coverage"], cov["sessions_full_rth"]) == (3, 1, 1.0, 2)
    assert r["raw"]["ohlcv-1m"]["files"] == 0 and r["ids_without_definition"] == "Sin datos"


def test_missing_norm_file_is_sin_datos(tmp_path):
    assert aud.audit_root(tmp_path, "GC")["error"].startswith("Sin datos")

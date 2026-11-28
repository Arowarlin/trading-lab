"""Puente Research B → motor EV: pool de días con la misma R neta que el evaluador (sintético)."""

from __future__ import annotations

import pandas as pd
import pytest
from test_futures_rb_count import norm_day

from tradinglab.futures import rb_count as rc
from tradinglab.futures.rb_pool import pool_from_test
from tradinglab.futures.research_b import outcome

NY = "America/New_York"


def test_pool_matches_outcomes_and_keeps_no_trade_days():
    days = ["2023-12-26", "2023-12-27", "2023-12-28", "2023-12-29"]
    frames = [norm_day(d, 7, drive=(d != "2023-12-27")) for d in days]          # el 27 sin impulso
    bars = pd.concat(frames)
    pool = pool_from_test(bars, "RB-02", "ES")
    assert [d.session_date.isoformat() for d in pool] == days                  # sesiones válidas, con o sin evento
    assert [d.n_trades for d in pool] == [1, 0, 1, 1]
    spec = rc.spec_for("ES")
    ny = rc.to_ny(bars)
    evs = [e for e, s in rc.classify_events(ny, "RB-02", "ES") if s == "tradable"]
    for day, ev in zip([d for d in pool if d.n_trades], evs, strict=True):
        risk = abs(ev.entry - ev.stop) * spec.point_value
        assert day.marks[-1] == pytest.approx(outcome(ev, ny, spec, 1) * risk)   # misma R neta que D3
        assert day.risk_usd == risk and day.cost == pytest.approx(2 * (0.61 + 1.25))
        assert min(day.marks) <= -day.cost                                       # el valle incluye el coste
        assert day.source == "is_fut-rb-1"


def test_pool_drops_excluded_sessions_and_oos2():
    bars = pd.concat([norm_day("2023-11-24", 7), norm_day("2023-12-29", 7), norm_day("2024-01-02", 7)])
    pool = pool_from_test(bars, "RB-02", "ES")
    assert [d.session_date.isoformat() for d in pool] == ["2023-12-29"]       # 24-nov: cierre anticipado; 2024: sellado


def test_pool_script_only_for_registered_candidates():
    import importlib.util

    from tradinglab.config import ROOT
    spec = importlib.util.spec_from_file_location("rb_pool_script", ROOT / "scripts" / "futures_rb_pool.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reads = [{"kind": "IS", "event": "claimed"},
             {"kind": "IS-result", "results": [{"test": "RB-02-ES", "verdict": "rechazada"},
                                               {"test": "RB-02P-ES", "verdict": "candidata", "placebo": True},
                                               {"test": "RB-07-ES", "verdict": "candidata, no monetizable todavía en prop"}]}]
    assert mod.candidate_verdict(reads, "RB-02-ES") == "rechazada"
    assert mod.candidate_verdict(reads, "RB-02P-ES") is None                # el placebo nunca vale
    assert mod.candidate_verdict(reads, "RB-07-ES").startswith("candidata")
    assert mod.candidate_verdict(reads[:1], "RB-07-ES") is None              # reservada pero sin resultado

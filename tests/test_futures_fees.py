"""OP-7: tarifas por firma, plataforma, instrumento y vigencia; entrada, salida y round turn de MES, MGC y MNQ."""

from __future__ import annotations

from datetime import date

import pytest

from tradinglab.config import ROOT
from tradinglab.futures.fees import FeeError, fee_for, lab_assumption, load_fees
from tradinglab.prop_economics.rules import load_program

ON = date(2026, 11, 28)
EXPECTED = {  # (comisión, bolsa, NFA, all-in por lado, round turn) — decisión del operador, OP-7
    "MES": (0.25, 0.35, 0.01, 0.61, 1.22),
    "MGC": (0.25, 0.70, 0.01, 0.96, 1.92),
    "MNQ": (0.25, 0.35, 0.01, 0.61, 1.22),
}


@pytest.mark.parametrize("instrument", sorted(EXPECTED))
def test_topstepx_breakdown_entry_exit_and_round_turn(instrument):
    s = fee_for(load_fees(), firm="topstep", platform="topstepx", instrument=instrument, on=ON)
    c, ex, nfa, all_in, rt = EXPECTED[instrument]
    assert (s.commission, s.exchange_fee, s.nfa_fee, s.all_in) == (c, ex, nfa, all_in)
    assert (s.entry_cost(), s.exit_cost(), s.round_turn()) == (all_in, all_in, rt)
    assert s.round_turn(3) == round(3 * rt, 2) and s.entry_cost(3) + s.exit_cost(3) == pytest.approx(s.round_turn(3))
    assert "8284213-topstepx-commissions-and-fees" in s.source


def test_cost_in_r_includes_fees_and_one_tick_per_side():
    mes = fee_for(load_fees(), firm="topstep", platform="topstepx", instrument="MES", on=ON)
    mgc = fee_for(load_fees(), firm="topstep", platform="topstepx", instrument="MGC", on=ON)
    assert mes.cost_in_r(5.0, 5.0, 1.25) == pytest.approx(2 * (0.61 + 1.25) / 25.0)     # 0,1488 R
    assert mgc.cost_in_r(5.0, 10.0, 1.00) == pytest.approx(2 * (0.96 + 1.00) / 50.0)    # 0,0784 R


def test_no_fallback_to_other_firms_platforms_or_earlier_dates():
    fees = load_fees()
    for firm, platform in (("ninjatrader_brokerage", "nt8"), ("lucid", "nt8"), ("topstep", "nt8")):
        with pytest.raises(FeeError, match="Sin datos"):
            fee_for(fees, firm=firm, platform=platform, instrument="MES", on=ON)
    with pytest.raises(FeeError, match="Sin datos"):
        fee_for(fees, firm="topstep", platform="topstepx", instrument="MES", on=date(2026, 11, 27))


def test_all_in_must_equal_its_parts(tmp_path):
    bad = tmp_path / "fees.yaml"
    bad.write_text("version: x\nschedules:\n  - {firm: f, platform: p, instrument: MES, commission: 0.25, "
                   "exchange_fee: 0.35, nfa_fee: 0.01, all_in: 0.75, effective_from: '2026-11-28', source: s}\n",
                   encoding="utf-8")
    with pytest.raises(FeeError, match="suma"):
        load_fees(bad)


def test_lab_075_is_a_conservative_assumption_not_a_topstepx_fee():
    fees = load_fees()
    lab = lab_assumption(fees, "MNQ")
    assert lab["all_in"] == 0.75 and "conservador" in lab["classification"] and "TopstepX" in lab["not"]
    assert lab["all_in"] > fee_for(fees, firm="topstep", platform="topstepx", instrument="MNQ", on=ON).all_in
    assert fees["version"] == "2026-11-28.1" and "0,75" in open(ROOT / "config" / "futures" / "fees.yaml",
                                                                encoding="utf-8").read()


def test_topstep_program_commissions_match_the_fee_table():
    """Una sola verdad: el programa Topstep y la tabla de tarifas dicen lo mismo (sin cargos duplicados)."""
    prog = load_program(ROOT / "config" / "prop_economics" / "programs" / "topstep_50k_combine_xfa.yaml")
    fees = load_fees()
    for instrument in EXPECTED:
        s = fee_for(fees, firm="topstep", platform="topstepx", instrument=instrument, on=ON)
        assert prog.commissions_per_side[instrument].value == s.all_in


def test_op7_report_is_reproducible_and_keeps_the_old_version():
    import importlib.util
    spec = importlib.util.spec_from_file_location("op7", ROOT / "scripts" / "futures_op7_costs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rows = {(m, s): (b, a) for m, s, b, a in mod.cost_rows()}
    assert rows[("MES", 5)] == (pytest.approx(2 * 1.25 / 25), pytest.approx(2 * (0.61 + 1.25) / 25))
    assert rows[("MNQ", 5)] == (pytest.approx(0.25), pytest.approx(2 * (0.61 + 0.50) / 10))     # 0,25 R antes
    md = mod.render()
    assert md == mod.render() and "| MGC (TopstepX) | 0.25 | 0.70 | 0.01 | 0.96 | 1.92 |" in md


def test_risk_check_uses_platform_fee_table_and_never_another_firms():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from tradinglab.futures.execution.intent import commission_per_side, load_execution_config
    cfg = load_execution_config()
    topstep = load_program(ROOT / "config" / "prop_economics" / "programs" / "topstep_50k_combine_xfa.yaml")
    lucid = load_program(ROOT / "config" / "prop_economics" / "programs" / "lucid_flex_50k.yaml")
    on = datetime(2026, 12, 1, tzinfo=ZoneInfo("America/New_York")).date()
    for adapter in ("projectx", "ticket", "paper"):
        assert commission_per_side(topstep, "MGC", adapter, cfg, on=on) == (0.96, False)     # tabla TopstepX
    assert commission_per_side(topstep, "NQ", "projectx", cfg, on=on) == (1.89, False)      # programa (FUT-A1b)
    assert commission_per_side(topstep, "ES", "projectx", cfg, on=on) == (None, True)       # sin dato: bloquea
    # otra firma: nunca la tarifa de TopstepX (Lucid no tiene MES verificado → supuesto solo en paper, o nada)
    assert commission_per_side(lucid, "MES", "nt8", cfg, on=on) == (None, True)

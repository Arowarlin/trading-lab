"""FUT-F5 (selección D1-D5 con Pareto, T-F9) y FUT-F6 (compatibilidad de cartera en PFIE)."""

from __future__ import annotations

from tradinglab.prop_economics.allocate import select_portfolio
from tradinglab.prop_economics.compat import fleet_verdict
from tradinglab.prop_economics.registry import load_firms, load_programs

FIRMS = load_firms()
PROGRAMS = load_programs()


def row(name, ev12, cap, ptl, sd, *, ev24=None, growth=0.1, roc=None, kelly=True, lost=0.5):
    return {"name": name, "ev12": ev12, "ev24": ev12 if ev24 is None else ev24, "growth12": growth,
            "roc12": ev12 / cap if roc is None else roc, "p_total_loss12": ptl, "sd12": sd, "capital_p95": cap,
            "lost_fraction12": lost, "within_kelly": kelly}


def test_tf9_pareto_and_choice():
    rows = [row("agresivo", 4500, 1400, 0.41, 3000, lost=0.91),
            row("moderado", 2600, 1500, 0.10, 1800, lost=0.79),
            row("dominada", 2500, 1600, 0.12, 1900),
            row("extremo", 4000, 1400, 0.70, 3500, lost=0.96)]
    res = select_portfolio(rows, roc_min=0.25, eps_total_loss=0.75)
    assert res["pareto"] == ["agresivo", "moderado"]
    assert res["chosen"]["name"] == "agresivo"                    # pierde el 91 % de las cuentas y se elige
    assert dict(res["discarded"]) == {"dominada": ["D5: dominada"], "extremo": ["D5: dominada"]}


def test_d1_to_d4_reasons():
    rows = [row("ev_neg", -10, 500, 0.5, 100),
            row("ev24_neg", 100, 500, 0.5, 100, ev24=-1),
            row("sobre_kelly", 900, 500, 0.5, 100, kelly=False),
            row("crec_neg", 900, 500, 0.5, 100, growth=-0.01),
            row("roc_bajo", 100, 1000, 0.5, 100),
            row("perdida_total", 900, 500, 0.95, 100)]
    res = select_portfolio(rows, roc_min=0.25, eps_total_loss=0.9)
    why = dict(res["discarded"])
    assert why["ev_neg"][0].startswith("D1") and why["ev24_neg"][0].startswith("D1")
    assert why["sobre_kelly"][0].startswith("D2") and why["crec_neg"][0].startswith("D2")
    assert why["roc_bajo"] == ["D3: ROC < 0.25"] and why["perdida_total"] == ["D4: P(pérdida total) > 0.9"]
    assert res["chosen"] is None


def test_fleet_verdict_topstep_and_lucid():
    top = PROGRAMS["topstep_50k_combine_xfa"]
    st, why = fleet_verdict(FIRMS["topstep"], top, n_accounts=6, same_strategy=True, automated=True,
                            risk_fraction_mll=0.25)
    assert st == "incompatible" and why[0] == "6 cuentas > máximo 5 (phases.funded.max_accounts)"
    st, why = fleet_verdict(FIRMS["topstep"], top, n_accounts=5, same_strategy=True, automated=True,
                            risk_fraction_mll=0.5)
    assert st == "con_condiciones"
    assert any("copiador unverified" in w for w in why) and any("todo o nada" in w for w in why)
    st, why = fleet_verdict(FIRMS["lucid"], PROGRAMS["lucid_flex_50k"], n_accounts=3, same_strategy=False,
                            automated=False, risk_fraction_mll=0.1)
    assert st == "con_condiciones" and "máximo de cuentas financiadas: Sin datos" in why

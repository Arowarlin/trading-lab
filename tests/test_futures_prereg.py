"""Registro congelado y lectura única de las familias de futuros (FUT-RB-1 / FUT-RA-1)."""

from __future__ import annotations

import shutil
from datetime import date

import pandas as pd
import pytest

from tradinglab.config import ROOT
from tradinglab.futures import prereg as pr
from tradinglab.futures import rb_count as rc

TODAY = date(2026, 12, 1)
TESTS = ["RB-02-ES", "RB-02-GC"]
COUNTS = {"RB-02-ES": {"tradable": 3000}, "RB-02-GC": {"tradable": 2300}, "RB-08-ES": {"tradable": 900}}


@pytest.fixture()
def repo(tmp_path):
    """Copia mínima del repo: spec, código congelado y manifiesto de datos."""
    for entry in pr.FROZEN["FUT-RB-1"]:
        dst = tmp_path / entry["path"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / entry["path"], dst)
    man = tmp_path / "data" / "futures" / "catalog" / "manifest.jsonl"
    man.parent.mkdir(parents=True)
    man.write_text('{"sha256": "abc"}\n', encoding="utf-8")
    return tmp_path


def test_bonferroni_critical_values_match_the_specs():
    assert pr.t_crit(5) == pytest.approx(2.326, abs=1e-3)      # RB_spec §8
    assert pr.t_crit(6) == pytest.approx(2.394, abs=1e-3)      # RA_spec §7


def test_register_needs_confirm_n_min_and_never_overwrites(repo):
    reg = repo / "registro"
    with pytest.raises(pr.PreregError, match="confirm"):
        pr.register("FUT-RB-1", TESTS, COUNTS, confirm=False, today=TODAY, root=repo, registry_dir=reg)
    with pytest.raises(pr.PreregError, match="RB-08-ES"):
        pr.register("FUT-RB-1", ["RB-08-ES"], COUNTS, confirm=True, today=TODAY, root=repo, registry_dir=reg)
    with pytest.raises(pr.PreregError, match="K máximo"):
        pr.register("FUT-RB-1", [f"T{i}" for i in range(6)], COUNTS, confirm=True, today=TODAY, root=repo,
                    registry_dir=reg)
    path = pr.register("FUT-RB-1", TESTS, COUNTS, confirm=True, today=TODAY, root=repo, registry_dir=reg)
    rec = pr.verify(path, root=repo)
    assert (rec["k"], rec["t_crit"], rec["tradable"]) == (2, round(pr.t_crit(2), 4), {"RB-02-ES": 3000,
                                                                                    "RB-02-GC": 2300})
    with pytest.raises(pr.PreregError, match="ya está registrada"):
        pr.register("FUT-RB-1", TESTS, COUNTS, confirm=True, today=TODAY, root=repo, registry_dir=reg)


def test_verify_blocks_changes_to_rules_code_or_data_but_not_to_the_task_table(repo):
    path = pr.register("FUT-RB-1", TESTS, COUNTS, confirm=True, today=TODAY, root=repo, registry_dir=repo / "r")
    spec = repo / "docs" / "futures" / "research" / "RB_spec.md"
    spec.write_text(spec.read_text(encoding="utf-8") + "\n| 8 | fila nueva de estado | operador | hecho |\n",
                    encoding="utf-8")                          # §10, fuera de las reglas: se permite
    pr.verify(path, root=repo)
    code = repo / "src" / "tradinglab" / "futures" / "research_b.py"
    original = code.read_text(encoding="utf-8")
    code.write_text(original + "\n# cambio\n", encoding="utf-8")
    with pytest.raises(pr.PreregError, match="research_b.py"):
        pr.verify(path, root=repo)
    code.write_text(original, encoding="utf-8")
    text = spec.read_text(encoding="utf-8").replace("Cierre forzado al cierre de la vela 15:54",
                                                    "Cierre forzado al cierre de la vela 15:50")
    spec.write_text(text, encoding="utf-8")                    # §4: regla cambiada
    with pytest.raises(pr.PreregError, match="RB_spec.md"):
        pr.verify(path, root=repo)


def test_reading_is_claimed_before_computing_and_only_once(repo):
    path = pr.register("FUT-RB-1", TESTS, COUNTS, confirm=True, today=TODAY, root=repo, registry_dir=repo / "r")
    with pytest.raises(pr.PreregError, match="reservada"):
        pr.record_result(path, "IS", [])
    pr.claim_reading(path, "IS", today=TODAY)
    with pytest.raises(pr.PreregError, match="no se repite"):
        pr.claim_reading(path, "IS", today=TODAY)              # aunque la primera no terminara
    pr.record_result(path, "IS", [{"test": "RB-02-ES", "verdict": "rechazada"}])
    pr.claim_reading(path, "OOS-2", today=TODAY)                # otra lectura distinta, con su aprobación
    assert [r["kind"] for r in pr.readings(path)] == ["IS", "IS-result", "OOS-2"]


def test_evaluate_test_uses_exactly_the_tradable_events_of_the_count():
    """Un día con stop < 2 ticks se cuenta pero no se evalúa (RB_spec §4)."""
    from test_futures_rb_count import norm_day
    days = [d.date().isoformat() for d in pd.bdate_range("2023-10-02", "2023-10-13")]
    frames = [norm_day(d, 7) for d in days]
    tight = norm_day("2023-10-16", 7)
    hhmm = tight["ts_event"].dt.tz_convert("America/New_York").dt.strftime("%H:%M")
    tight.loc[hhmm.isin(["09:30", "09:31", "09:32", "09:33", "09:34"]), "low"] = 100.0   # stop 99,75: 1 tick
    frames.append(tight)
    bars = pd.concat(frames)
    counts = rc.count_test(rc.to_ny(bars), "RB-02", "ES").sum()
    res = rc.evaluate_test(bars, "RB-02", "ES", t_crit=2.326)
    assert counts["events"] == 11 and counts["stop_lt_2_ticks"] == 1 and counts["tradable"] == 10
    assert res["tradable_events"] == 10 and res["n"] == 10


def test_eval_report_marks_placebo_and_power():
    import importlib.util
    spec = importlib.util.spec_from_file_location("rb_eval", ROOT / "scripts" / "futures_rb_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rec = {"family": "FUT-RB-1", "registered_on": "2026-12-01", "k": 3, "t_crit": 2.128}
    base = {"tradable_events": 2400, "n": 2400, "mean_r": 0.02, "t_hac": 0.9, "mean_r_2ticks": 0.0,
            "mean_first": 0.01, "mean_second": 0.03, "mean_r_4ticks_info": -0.04, "mean_r_comm15_info": 0.01,
            "mde_r": 0.09, "mde_note": "un rechazo NO descarta una ventaja útil (MDE > μ*)", "verdict": "rechazada"}
    md = mod.report(rec, [{**base, "test": "RB-02-ES"}, {**base, "test": "RB-02P-ES", "placebo": True}])
    assert "placebo, no decide (rechazada)" in md and "RB-02-ES: un rechazo NO descarta" in md
    assert md.count("RB-02P-ES: ") == 0                              # el placebo no entra en la potencia

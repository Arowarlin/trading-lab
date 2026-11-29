"""Tanda «Chart Fanatics» · Lectura ÚNICA (IS) de las familias registradas. Solo con aprobación EXPLÍCITA del operador.

    .\\.venv\\Scripts\\python.exe scripts\\futures_cf_eval.py --approved-by-operator --families FUT-MM-1 FUT-ST-1 ...

Para cada familia: verifica el registro (reglas, código y manifiesto sin cambios), reserva la lectura ANTES de
calcular, evalúa y escribe docs/futures/evidencia/cf_eval_IS.md. El OOS-2 sigue sellado.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(r"E:\trading-lab\data\cache\databento\US100_M1.parquet")
EXPECTED_SHA = "51ab097106fa72c94bedf99cd3aed2983cd1dd17c99b8dd174eb8f3737090b10"
BATCH_T = 2.2414          # Bonferroni informativo sobre la tanda (K = 4, α = 0,05 unilateral)
NAMES = {"FUT-MM-1": "MBB market maker + OTE", "FUT-ST-1": "Etapas de Weinstein (filtro del día)",
         "FUT-VW-1": "Matías: retroceso al VWAP", "FUT-VA-1": "Fabio: subasta fallida → POC",
         "FUT-FP-1": "Fair price: vuelta a la apertura"}


def fmt(v) -> str:
    return "Sin datos" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))


def main() -> None:
    from tradinglab.futures import (
        fair_price,
        mbb_ote,
        round_levels,
        stage_analysis,
        value_area_reversion,
        vwap_pullback,
    )
    from tradinglab.futures.prereg import REGISTRY_DIR, PreregError, claim_reading, record_result, verify

    mods = {"FUT-MM-1": mbb_ote, "FUT-ST-1": stage_analysis, "FUT-VW-1": vwap_pullback,
            "FUT-VA-1": value_area_reversion, "FUT-FP-1": fair_price}
    ap = argparse.ArgumentParser()
    ap.add_argument("--approved-by-operator", action="store_true")
    ap.add_argument("--families", nargs="+", required=True, choices=sorted(mods))
    args = ap.parse_args()
    if not args.approved_by_operator:
        raise SystemExit("sin --approved-by-operator no se evalúa: es la lectura única (AGENTS.md)")
    if hashlib.sha256(DATA.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise SystemExit("el NQ M1 cambió respecto al manifiesto")
    today = datetime.now(ZoneInfo("America/New_York")).date()
    recs = {}
    for fam in args.families:
        path = REGISTRY_DIR / f"{fam}.json"
        if not path.exists():
            raise SystemExit(f"{fam} no está registrada")
        try:
            recs[fam] = (path, verify(path))
            claim_reading(path, "IS", today=today)
        except PreregError as exc:
            raise SystemExit(f"no se evalúa {fam}: {exc}") from exc
    m1 = round_levels.load_m1(DATA)
    lines = ["# Tanda «Chart Fanatics» · Lectura IS (única)", "",
             "- Muestra 2010-06 → 2023-12; OOS-2 sellado. Costes MNQ TopstepX + 1 tick por lado. **Ninguna es una "
             "estrategia validada.**",
             f"- Bonferroni informativo sobre la tanda de 4: t ≥ {BATCH_T}.", "",
             "| Familia | n | Media R | t HAC | Acierto | 2 ticks | 4 ticks | 2010-16 / 2017-23 | Largos / cortos (R) | "
             "MDE | Veredicto |", "|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|"]
    notes, verdicts = [], {}
    for fam, (path, rec) in recs.items():
        res = mods[fam].evaluate(m1, t_crit=rec["t_crit"], n_min=rec["n_min"])
        record_result(path, "IS", [json.loads(json.dumps(res, default=str))])
        verdicts[fam] = res["verdict"]
        lines.append(f"| {fam} · {NAMES[fam]} | {res.get('n')} | {fmt(res.get('mean_r'))} | {fmt(res.get('t_hac'))} | "
                     f"{fmt(res.get('win_rate'))} | {fmt(res.get('mean_r_2ticks'))} | {fmt(res.get('mean_r_4ticks_info'))} | "
                     f"{fmt(res.get('mean_first'))} / {fmt(res.get('mean_second'))} | "
                     f"{fmt(res.get('long_mean_r'))} ({res.get('long_n')}) / {fmt(res.get('short_mean_r'))} "
                     f"({res.get('short_n')}) | {fmt(res.get('mde_r'))} | **{res['verdict']}** |")
        extra = {k: res[k] for k in ("setups", "fills", "signals", "by_exit", "t_diff_stage2_vs_rest",
                                     "stage2_mean_g_atr", "rest_mean_g_atr", "always_long_mean_g_atr",
                                     "days_stage2", "days_stage4") if k in res}
        notes.append(f"- {fam}: " + ", ".join(f"{k} = {fmt(v) if not isinstance(v, dict) else v}" for k, v in extra.items()))
    lines += ["", "Detalle informativo:", *notes, "",
              "No se repite ninguna con otros parámetros: una variante es otra prueba, con su +1."]
    (ROOT / "docs" / "futures" / "evidencia" / "cf_eval_IS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps(verdicts, ensure_ascii=False))


if __name__ == "__main__":
    main()

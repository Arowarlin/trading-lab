"""FUT-RN-2 · Lectura ÚNICA (IS) de Okala v4 completa, registrada. Solo con aprobación EXPLÍCITA del operador.

    .\\.venv\\Scripts\\python.exe scripts\\futures_okala_eval.py --approved-by-operator

Verifica el registro (reglas, código y manifiesto sin cambios), reserva la lectura antes de calcular, evalúa y
escribe docs/futures/evidencia/okala_eval_IS.md. El OOS-2 sigue sellado.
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


def fmt(v) -> str:
    return "Sin datos" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))


def main() -> None:
    from tradinglab.futures import okala
    from tradinglab.futures import round_levels as rl
    from tradinglab.futures.prereg import REGISTRY_DIR, PreregError, claim_reading, record_result, verify

    ap = argparse.ArgumentParser()
    ap.add_argument("--approved-by-operator", action="store_true")
    args = ap.parse_args()
    if not args.approved_by_operator:
        raise SystemExit("sin --approved-by-operator no se evalúa: es la lectura única (AGENTS.md)")
    path = REGISTRY_DIR / "FUT-RN-2.json"
    if not path.exists():
        raise SystemExit("FUT-RN-2 no está registrada")
    if hashlib.sha256(DATA.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise SystemExit("el NQ M1 cambió respecto al manifiesto")
    try:
        record = verify(path)
        claim_reading(path, "IS", today=datetime.now(ZoneInfo("America/New_York")).date())
    except PreregError as exc:
        raise SystemExit(f"no se evalúa: {exc}") from exc
    res = okala.evaluate(rl.load_m1(DATA), t_crit=record["t_crit"], n_min=record["n_min"])
    record_result(path, "IS", [res])
    lines = ["# FUT-RN-2 · Lectura IS (única) · Okala v4 completa", "",
             f"- Registrada el {record['registered_on']}: K = {record['k']}, t crítico {record['t_crit']}, "
             f"n mínimo {record['n_min']}. Muestra 2010-06 → 2023-12; OOS-2 sellado. MNQ, costes TopstepX + 1 tick.", "",
             "| Medida | Valor |", "|---|---:|",
             f"| Operaciones | {res.get('n')} |", f"| Media R | {fmt(res.get('mean_r'))} |",
             f"| t HAC | {fmt(res.get('t_hac'))} |", f"| Media R con 2 ticks | {fmt(res.get('mean_r_2ticks'))} |",
             f"| Mitad 2010-2016 / 2017-2023 | {fmt(res.get('mean_first'))} / {fmt(res.get('mean_second'))} |",
             f"| P&L total (USD) | {fmt(res.get('pnl_usd'))} |", f"| Factor de beneficio | {fmt(res.get('profit_factor'))} |",
             f"| Acierto | {fmt(res.get('win_rate'))} |", f"| Máx. drawdown (USD) | {fmt(res.get('max_dd_usd'))} |",
             f"| MDE (80 %) | {fmt(res.get('mde_r'))} R |", "",
             f"- Por grado: {res.get('by_grade')}", f"- Operaciones por año: {res.get('per_year')}", "",
             f"**Veredicto: {res['verdict']}**", "",
             "No se repite con otros parámetros: una variante es otra prueba, con su +1."]
    (ROOT / "docs" / "futures" / "evidencia" / "okala_eval_IS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps({"verdict": res["verdict"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

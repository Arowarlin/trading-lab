"""FUT-RN-3 · Lectura ÚNICA (IS) de la prueba registrada. Solo con aprobación EXPLÍCITA del operador.

    .\\.venv\\Scripts\\python.exe scripts\\futures_rn3_eval.py --approved-by-operator

Verifica el registro (reglas, código y manifiesto sin cambios), reserva la lectura antes de calcular, evalúa y
escribe docs/futures/evidencia/rn3_eval_IS.md. El OOS-2 sigue sellado.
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
    from tradinglab.futures import round_breaks as rb
    from tradinglab.futures import round_levels as rl
    from tradinglab.futures.prereg import REGISTRY_DIR, PreregError, claim_reading, record_result, verify

    ap = argparse.ArgumentParser()
    ap.add_argument("--approved-by-operator", action="store_true")
    args = ap.parse_args()
    if not args.approved_by_operator:
        raise SystemExit("sin --approved-by-operator no se evalúa: es la lectura única (AGENTS.md)")
    path = REGISTRY_DIR / "FUT-RN-3.json"
    if not path.exists():
        raise SystemExit("FUT-RN-3 no está registrada")
    if hashlib.sha256(DATA.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise SystemExit("el NQ M1 cambió respecto al manifiesto")
    try:
        record = verify(path)
        claim_reading(path, "IS", today=datetime.now(ZoneInfo("America/New_York")).date())
    except PreregError as exc:
        raise SystemExit(f"no se evalúa: {exc}") from exc
    res = rb.evaluate(rl.load_m1(DATA), t_crit=record["t_crit"], n_min=record["n_min"])
    record_result(path, "IS", [res])
    rows = [("RN3-00 (prueba)", res["RN3-00"]), ("RN3-35 (placebo)", res["RN3-35"]),
            ("RN3-50 (informativo)", res["RN3-50"])]
    lines = ["# FUT-RN-3 · Lectura IS (única)", "",
             f"- Registrada el {record['registered_on']}: K = {record['k']}, t crítico {record['t_crit']}, "
             f"n mínimo {record['n_min']}.",
             "- Ruptura de números redondos con cuerpo ≥ 50 %, a favor. Muestra 2010-06 → 2023-12; OOS-2 sellado. "
             "Costes MNQ TopstepX + 1 tick. **No es una estrategia validada.**", "",
             "| Niveles | n | Media R | t HAC | Acierto | σ R |", "|---|---:|---:|---:|---:|---:|"]
    for name, s in rows:
        lines.append(f"| {name} | {s['n']} | {fmt(s['mean_r'])} | {fmt(s['t_hac'])} | {fmt(s.get('win_rate'))} | "
                     f"{fmt(s.get('sd_r'))} |")
    lines += ["", f"- t de la diferencia xx00 − xx35: {fmt(res.get('t_diff_vs_placebo'))}",
              f"- Media con 2 ticks por lado: {fmt(res.get('mean_r_2ticks'))}; con 4 (informativo): "
              f"{fmt(res.get('mean_r_4ticks_info'))}",
              f"- Mitades 2010-2016 / 2017-2023: {fmt(res.get('mean_first'))} / {fmt(res.get('mean_second'))}",
              f"- MDE (80 %): {fmt(res.get('mde_r'))} R", "", f"**Veredicto: {res['verdict']}**", "",
              "No se repite con otros niveles, cuerpos, stops ni ventanas: una variante es otra prueba, con su +1."]
    (ROOT / "docs" / "futures" / "evidencia" / "rn3_eval_IS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(json.dumps({"verdict": res["verdict"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()

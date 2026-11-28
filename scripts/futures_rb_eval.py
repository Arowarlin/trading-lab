"""FUT-D3 · Evaluación ÚNICA (IS) de FUT-RB-1 registrada. Solo con aprobación EXPLÍCITA del operador.

    .\\.venv\\Scripts\\python.exe scripts\\futures_rb_eval.py --approved-by-operator

1. Comprueba el registro: reglas, código y manifiesto de datos sin cambios desde el registro.
2. Reserva la lectura IS ANTES de calcular nada: una segunda ejecución se niega.
3. Evalúa SOLO las pruebas registradas, con los eventos operables del conteo D2 y el t crítico del registro.
4. Escribe ``docs/futures/evidencia/rb_eval_IS.md``. El OOS-2 sigue sellado (otra lectura, otra aprobación).
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def report(record: dict, results: list[dict]) -> str:
    lines = [f"# FUT-D3 · Lectura IS de {record['family']} (única)", "",
             f"- Registrada el {record['registered_on']}: K = {record['k']}, t crítico = {record['t_crit']}.",
             "- Muestra 2010-06 → 2023-12; el OOS-2 sigue sellado. **No es una estrategia validada.**", "",
             "| Prueba | Operables | n con desenlace | Media R | t HAC | Media R (2 ticks) | 1.ª mitad | 2.ª mitad | Veredicto |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in results:
        def f(key):
            v = r.get(key)
            return "Sin datos" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))
        lines.append(f"| {r['test']} | {r['tradable_events']} | {f('n')} | {f('mean_r')} | {f('t_hac')} | "
                     f"{f('mean_r_2ticks')} | {f('mean_first')} | {f('mean_second')} | {r['verdict']} |")
    lines += ["", "No se repite con otros parámetros (RB_spec §8). Una variante es otra prueba, con su +1."]
    return "\n".join(lines) + "\n"


def main() -> None:
    from tradinglab.futures import rb_count as rc
    from tradinglab.futures.prereg import REGISTRY_DIR, PreregError, claim_reading, record_result, verify

    ap = argparse.ArgumentParser()
    ap.add_argument("--approved-by-operator", action="store_true")
    ap.add_argument("--norm-dir", default=str(ROOT / "data" / "futures" / "norm" / "ohlcv-1m"))
    args = ap.parse_args()
    if not args.approved_by_operator:
        raise SystemExit("sin --approved-by-operator no se evalúa: es la lectura única (AGENTS.md)")
    path = REGISTRY_DIR / "FUT-RB-1.json"
    if not path.exists():
        raise SystemExit("FUT-RB-1 no está registrada: primero scripts/futures_register.py")
    today = datetime.now(ZoneInfo("America/New_York")).date()
    try:
        record = verify(path)
        claim_reading(path, "IS", today=today)
    except PreregError as exc:
        raise SystemExit(f"no se evalúa: {exc}") from exc
    bars = {root: pd.read_parquet(Path(args.norm_dir) / f"{root}.parquet") for root in ("ES", "GC")
            if (Path(args.norm_dir) / f"{root}.parquet").exists()}
    results = []
    for test in record["tests"]:
        h, root = test.rsplit("-", 1)
        if root not in bars:
            results.append({"test": test, "tradable_events": 0, "verdict": "Sin datos"})
            continue
        results.append(rc.evaluate_test(bars[root], h, root, t_crit=record["t_crit"]))
    record_result(path, "IS", results)
    md = report(record, results)
    (ROOT / "docs" / "futures" / "evidencia" / "rb_eval_IS.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

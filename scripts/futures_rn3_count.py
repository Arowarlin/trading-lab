"""FUT-RN-3 · Conteo SIN desenlaces de las rupturas de niveles xx00, placebo xx35 e informativo xx50.

    .\\.venv\\Scripts\\python.exe scripts\\futures_rn3_count.py

Lee el NQ M1 de la caché SIN el OOS-2, comprueba su sha256 contra el manifiesto FUT-B3 y escribe
docs/futures/evidencia/rn3_conteo.json y .md. Ninguna cifra es un desenlace.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(r"E:\trading-lab\data\cache\databento\US100_M1.parquet")
EXPECTED_SHA = "51ab097106fa72c94bedf99cd3aed2983cd1dd17c99b8dd174eb8f3737090b10"


def main() -> None:
    from tradinglab.futures import round_breaks as rb
    from tradinglab.futures import round_levels as rl

    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    args = ap.parse_args()
    sha = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"el NQ M1 no es el del manifiesto FUT-B3 ({sha[:16]})")
    c = rb.count(rl.load_m1(args.data))
    counts = {"RN3-00-NQ": {"tradable": c["sets"]["RN3-00"]["signals"], "sessions_valid": c["sessions_valid"]},
              "RN3-35-NQ": {"tradable": c["sets"]["RN3-35"]["signals"]},
              "RN3-50-NQ": {"tradable": c["sets"]["RN3-50"]["signals"]}}
    out = ROOT / "docs" / "futures" / "evidencia"
    (out / "rn3_conteo.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    lines = ["# FUT-RN-3 · Conteo sin desenlaces", "",
             f"- Datos: `US100_M1.parquet` sha256 `{sha[:16]}…`, 2010-06-07 → 2023-12-31 (OOS-2 sin leer).",
             f"- Sesiones válidas (D-1, D-3): {c['sessions_valid']}.",
             "- «Señales» = velas de ruptura en la ventana; las operaciones serán menos (una posición a la vez). "
             "n mínimo de la evaluación: 890.", "",
             "| Conjunto | Señales | Por año |", "|---|---:|---|"]
    for name, v in c["sets"].items():
        lines.append(f"| {name} | {v['signals']} | " + ", ".join(f"{y}: {n}" for y, n in v["by_year"].items()) + " |")
    (out / "rn3_conteo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

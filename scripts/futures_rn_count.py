"""FUT-RN-1 · Conteo SIN desenlaces de las señales en niveles 20/80, placebo 35/65 e informativo 00/50.

    .\\.venv\\Scripts\\python.exe scripts\\futures_rn_count.py

Lee el NQ M1 de la caché SIN el OOS-2, comprueba su sha256 contra el manifiesto FUT-B3 y escribe
docs/futures/evidencia/rn_conteo.json y .md. Ninguna cifra es un desenlace.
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
    from tradinglab.futures import round_levels as rl

    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    args = ap.parse_args()
    sha = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"el NQ M1 no es el del manifiesto FUT-B3 ({sha[:16]})")
    c = rl.count(rl.load_m1(args.data))
    counts = {"RN-2080-NQ": {"tradable": c["sets"]["RN-2080"]["signals"], "sessions_valid": c["sessions_valid"]},
              "RN-3565-NQ": {"tradable": c["sets"]["RN-3565"]["signals"]},
              "RN-0050-NQ": {"tradable": c["sets"]["RN-0050"]["signals"]}}
    out = ROOT / "docs" / "futures" / "evidencia"
    (out / "rn_conteo.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    lines = ["# FUT-RN-1 · Conteo sin desenlaces", "",
             f"- Datos: `US100_M1.parquet` sha256 `{sha[:16]}…`, 2010-06-07 → 2023-12-31 (OOS-2 sin leer).",
             f"- Sesiones válidas (D-1, D-3): {c['sessions_valid']}.",
             "- «Señales» = velas que cumplen la regla en la ventana; las operaciones serán menos (una posición a "
             "la vez). n mínimo de la evaluación: 890.", "",
             "| Conjunto | Señales | Por año |", "|---|---:|---|"]
    for name, v in c["sets"].items():
        lines.append(f"| {name} | {v['signals']} | " + ", ".join(f"{y}: {n}" for y, n in v["by_year"].items()) + " |")
    (out / "rn_conteo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

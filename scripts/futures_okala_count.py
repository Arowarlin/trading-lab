"""FUT-RN-2 · Conteo SIN desenlaces de las velas candidatas de Okala v4 completa.

    .\\.venv\\Scripts\\python.exe scripts\\futures_okala_count.py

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
    from tradinglab.futures import okala
    from tradinglab.futures import round_levels as rl

    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    args = ap.parse_args()
    sha = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"el NQ M1 no es el del manifiesto FUT-B3 ({sha[:16]})")
    c = okala.count(rl.load_m1(args.data))
    counts = {"OKALA-V4-NQ": {"tradable": c["candidates"], "sessions_valid": c["sessions_valid"]}}
    out = ROOT / "docs" / "futures" / "evidencia"
    (out / "okala_conteo.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")
    lines = ["# FUT-RN-2 · Conteo sin desenlaces (Okala v4 completa)", "",
             f"- Datos: `US100_M1.parquet` sha256 `{sha[:16]}…`, 2010-06-07 → 2023-12-31 (OOS-2 sin leer).",
             f"- Sesiones válidas: {c['sessions_valid']}. Velas candidatas (confluencias ≥ 2 con nivel, en la ventana, "
             f"sin contar posición abierta ni límites diarios): **{c['candidates']}**.",
             "- Las operaciones serán menos (una a la vez, enfriamientos, límites diarios). n mínimo: 1.045."]
    (out / "okala_conteo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

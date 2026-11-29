"""Tanda «Chart Fanatics» · Conteo SIN desenlaces de FUT-MM-1, FUT-ST-1, FUT-VW-1 y FUT-VA-1.

    .\\.venv\\Scripts\\python.exe scripts\\futures_cf_count.py

Lee el NQ M1 de la caché SIN el OOS-2, comprueba su sha256 y escribe docs/futures/evidencia/cf_conteo.json y .md.
Ninguna cifra es un desenlace: setups, señales y días por etapa.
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
    from tradinglab.futures import (
        fair_price,
        mbb_ote,
        round_levels,
        stage_analysis,
        value_area_reversion,
        vwap_pullback,
    )

    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    args = ap.parse_args()
    sha = hashlib.sha256(Path(args.data).read_bytes()).hexdigest()
    if sha != EXPECTED_SHA:
        raise SystemExit(f"el NQ M1 no es el del manifiesto FUT-B3 ({sha[:16]})")
    m1 = round_levels.load_m1(args.data)
    mm, stc, vwc, vac = (mbb_ote.count(m1), stage_analysis.count(m1), vwap_pullback.count(m1),
                         value_area_reversion.count(m1))
    fpc = fair_price.count(m1)
    counts = {"MM1-NQ": {"tradable": mm["setups"], "sessions_valid": mm["sessions_valid"]},
              "ST1-NQ": {"tradable": stc["in_position"], "days": stc["days"]},
              "VW1-NQ": {"tradable": vwc["signals"]},
              "VA1-NQ": {"tradable": vac["signals"]},
              "FP1-NQ": {"tradable": fpc["signals"]}}
    out = ROOT / "docs" / "futures" / "evidencia"
    (out / "cf_conteo.json").write_text(json.dumps(counts, indent=1), encoding="utf-8")

    def yrs(x):
        return ", ".join(f"{y}: {n}" for y, n in x.get("by_year", {}).items())

    lines = ["# Tanda «Chart Fanatics» · Conteo sin desenlaces", "",
             f"- Datos: `US100_M1.parquet` sha256 `{sha[:16]}…`, 2010-06-07 → 2023-12-31 (OOS-2 sin leer).",
             f"- Sesiones válidas (D-1, D-3): {mm['sessions_valid']}.", "",
             "| Prueba | Cuenta | Largos / cortos | n mínimo | Por año |", "|---|---:|---|---:|---|",
             f"| FUT-MM-1 (MBB, setups MSS) | {mm['setups']} | {mm['long']} / {mm['short']} | 540 | {yrs(mm)} |",
             f"| FUT-ST-1 (etapas, días en posición) | {stc['in_position']} | etapa 2: {stc['stage2']} / etapa 4: "
             f"{stc['stage4']} (fuera: {stc['flat']}) | 1400 | |",
             f"| FUT-VW-1 (Matías, señales VWAP) | {vwc['signals']} | {vwc['long']} / {vwc['short']} | 1000 | {yrs(vwc)} |",
             f"| FUT-VA-1 (Fabio, subastas fallidas) | {vac['signals']} | {vac['long']} / {vac['short']} | 750 | "
             f"{yrs(vac)} |",
             f"| FUT-FP-1 (fair price, señales) | {fpc['signals']} | {fpc['long']} / {fpc['short']} | 800 | {yrs(fpc)} |",
             "",
             "Las operaciones serán menos que las señales (una posición a la vez, máximo diario, órdenes límite sin llenar)."]
    (out / "cf_conteo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

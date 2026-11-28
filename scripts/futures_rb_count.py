"""FUT-D2 · Conteo de FUT-RB-1 SIN desenlaces sobre las barras M1 descargadas (paquete ``rb`` de OP-4).

Se ejecuta en el equipo del operador DESPUÉS de ``scripts/futures_data_download.py --package rb``:

    .\\.venv\\Scripts\\python.exe scripts\\futures_rb_count.py

Lee ``data/futures/norm/ohlcv-1m/{ES,GC}.parquet``, corta el OOS-2 antes de nada, abre ``lab.db`` en solo
lectura para la contaminación y escribe ``docs/futures/evidencia/rb_conteo.md`` y ``.json`` (totales
para el registro). No calcula ningún
desenlace: eso es FUT-D3, después de que el operador registre la familia.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    from tradinglab.config import DEFAULT_DB
    from tradinglab.futures import rb_count as rc

    ap = argparse.ArgumentParser()
    ap.add_argument("--norm-dir", default=str(ROOT / "data" / "futures" / "norm" / "ohlcv-1m"))
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--out", default=str(ROOT / "docs" / "futures" / "evidencia" / "rb_conteo.md"))
    args = ap.parse_args()
    bars = {}
    for root in ("ES", "GC"):
        path = Path(args.norm_dir) / f"{root}.parquet"
        if path.exists():
            bars[root] = pd.read_parquet(path)
    if not bars:
        raise SystemExit(f"Sin datos: no hay parquet en {args.norm_dir} (ejecuta antes futures_data_download.py)")
    counts = rc.count_family(bars)
    md = rc.to_markdown(counts, rc.contamination(args.db), today=datetime.now(ZoneInfo("America/New_York")).date())
    Path(args.out).write_text(md, encoding="utf-8")
    import json
    Path(args.out).with_suffix(".json").write_text(json.dumps(rc.totals(counts), indent=1), encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()

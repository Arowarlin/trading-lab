"""Registro congelado de una familia de futuros (FUT-RB-1 o FUT-RA-1). Decisión del OPERADOR.

    .\\.venv\\Scripts\\python.exe scripts\\futures_register.py --family FUT-RB-1 \\
        --tests RB-02-ES,RB-02-GC,RB-04-GC,RB-07-ES,RB-08-ES --counts docs\\futures\\evidencia\\rb_conteo.json --confirm

Fija K = número de pruebas, el t crítico de Bonferroni y las huellas de reglas, código y datos. Se niega si
una prueba no llega al n mínimo, si K pasa del máximo de la spec o si la familia ya está registrada.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def main() -> None:
    from tradinglab.futures.prereg import DATA_MANIFEST, PreregError, register

    ap = argparse.ArgumentParser()
    ap.add_argument("--family", required=True, choices=["FUT-RB-1", "FUT-RA-1", "FUT-RN-1", "FUT-RN-2", "FUT-RN-3", "FUT-MM-1", "FUT-ST-1", "FUT-VW-1", "FUT-VA-1", "FUT-FP-1"])
    ap.add_argument("--tests", required=True, help="pruebas separadas por comas, p. ej. RB-02-ES,RB-02-GC")
    ap.add_argument("--counts", required=True, help="JSON de totales del conteo sin desenlaces")
    ap.add_argument("--confirm", action="store_true")
    args = ap.parse_args()
    counts = json.loads(Path(args.counts).read_text(encoding="utf-8"))
    try:
        path = register(args.family, [t.strip() for t in args.tests.split(",") if t.strip()], counts,
                        confirm=args.confirm, today=datetime.now(ZoneInfo("America/New_York")).date(),
                        **({"data_manifest": DATA_MANIFEST[args.family]} if args.family in DATA_MANIFEST else {}))
    except PreregError as exc:
        raise SystemExit(f"no registrado: {exc}") from exc
    print(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()

"""Pool de días de una prueba CANDIDATA de FUT-RB-1 para el motor EV (``lab propecon simulate --pool``).

    .\\.venv\\Scripts\\python.exe scripts\\futures_rb_pool.py --test RB-02-ES

Se niega salvo que: FUT-RB-1 esté registrada y sin cambios, la lectura IS esté hecha y esa prueba haya salido
candidata. Escribe ``data/futures/pools/<prueba>.jsonl``. No lee el OOS-2.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def candidate_verdict(readings: list[dict], test: str) -> str | None:
    """Veredicto IS de ``test`` (ignora el placebo), o None si no hay lectura con resultado."""
    for r in readings:
        if r.get("kind") == "IS-result":
            for res in r.get("results", []):
                if res.get("test") == test and not res.get("placebo"):
                    return str(res.get("verdict"))
    return None


def main() -> None:
    from tradinglab.futures.prereg import REGISTRY_DIR, PreregError, readings, verify
    from tradinglab.futures.rb_pool import pool_from_test
    from tradinglab.prop_economics.pools import dump_pool

    ap = argparse.ArgumentParser()
    ap.add_argument("--test", required=True, help="p. ej. RB-02-ES")
    ap.add_argument("--norm-dir", default=str(ROOT / "data" / "futures" / "norm" / "ohlcv-1m"))
    args = ap.parse_args()
    path = REGISTRY_DIR / "FUT-RB-1.json"
    try:
        record = verify(path)
    except (PreregError, FileNotFoundError) as exc:
        raise SystemExit(f"no: {exc}") from exc
    if args.test not in record["tests"]:
        raise SystemExit(f"{args.test} no está registrada en FUT-RB-1")
    verdict = candidate_verdict(readings(path), args.test)
    if verdict is None or not verdict.startswith("candidata"):
        raise SystemExit(f"no: {args.test} no es candidata en la lectura IS ({verdict or 'sin lectura'})")
    h, root = args.test.rsplit("-", 1)
    pool = pool_from_test(pd.read_parquet(Path(args.norm_dir) / f"{root}.parquet"), h, root)
    out = ROOT / "data" / "futures" / "pools" / f"{args.test}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    dump_pool(pool, out)
    print(f"{len(pool)} días ({sum(d.n_trades for d in pool)} con operación) → {out}")


if __name__ == "__main__":
    main()

"""FUT-D2 paso previo · Auditoría de los datos M1 de Research B (skill ``futures-data-audit``). Solo lectura.

    .\\.venv\\Scripts\\python.exe scripts\\futures_ohlcv_audit.py

Comprueba, por raíz (ES, GC):
1. Identidad: proveedor Databento, dataset GLBX.MDP3, símbolo continuo ``<raíz>.v.0``, ``instrument_id`` y su
   ``raw_symbol`` desde ``definition``.
2. Hash: cada trozo crudo contra su sha256 del manifiesto; sha256 del parquet normalizado.
3. Tiempo: monotonía, duplicados, zona (UTC en origen; sesiones en NY).
4. Rolls: cambios de ``instrument_id`` (día y contrato de origen → destino) y que el destino vence después.
5. Calidad: precios <= 0, volumen <= 0, OHLC incoherente, cobertura de minutos en la franja RTH por año,
   cierres anticipados.
6. Licencia: Requiere confirmación del proveedor.

Escribe ``reports/futures/data/rb_ohlcv_es_gc.md``. No modifica, copia ni mueve ningún dato.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from datetime import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NY = "America/New_York"
RTH = {"ES": ("09:30", "15:59"), "GC": ("08:20", "13:29")}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_zst_csv(path: Path) -> pd.DataFrame:
    import zstandard

    with path.open("rb") as fh:
        raw = zstandard.ZstdDecompressor().stream_reader(fh).read()
    return pd.read_csv(io.BytesIO(raw))


def check_raw(data_root: Path, root: str) -> dict:
    manifest = {}
    mpath = data_root / "catalog" / "manifest.jsonl"
    if mpath.exists():
        for line in mpath.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                manifest[Path(str(entry.get("path", ""))).name + "|" + str(entry.get("schema", "")) + "|"
                         + str(entry.get("root", ""))] = entry.get("sha256")
    out = {}
    for schema in ("ohlcv-1m", "definition"):
        files = sorted((data_root / "raw" / "databento" / "GLBX.MDP3" / schema / root).glob("*.csv.zst"))
        ok = bad = missing = 0
        for f in files:
            expected = manifest.get(f"{f.name}|{schema}|{root}")
            if expected is None:
                missing += 1
            elif expected == sha256(f):
                ok += 1
            else:
                bad += 1
        out[schema] = {"files": len(files), "bytes": sum(f.stat().st_size for f in files), "hash_ok": ok,
                       "hash_bad": bad, "not_in_manifest": missing}
    return out


def definitions(data_root: Path, root: str) -> pd.DataFrame:
    files = sorted((data_root / "raw" / "databento" / "GLBX.MDP3" / "definition" / root).glob("*.csv.zst"))
    if not files:
        return pd.DataFrame(columns=["instrument_id", "raw_symbol", "expiration"])
    frame = pd.concat([read_zst_csv(f) for f in files], ignore_index=True)
    frame.columns = [str(c).strip().lower() for c in frame.columns]
    keep = [c for c in ("instrument_id", "raw_symbol", "expiration") if c in frame.columns]
    return frame[keep].drop_duplicates("instrument_id", keep="last")


def audit_root(data_root: Path, root: str) -> dict:
    path = data_root / "norm" / "ohlcv-1m" / f"{root}.parquet"
    if not path.exists():
        return {"root": root, "error": f"Sin datos: no existe {path}"}
    frame = pd.read_parquet(path)
    ts = pd.to_datetime(frame["ts_event"], utc=True)
    ny = pd.DatetimeIndex(ts).tz_convert(NY)
    res: dict = {"root": root, "path": path.relative_to(data_root.parent.parent).as_posix()
                 if data_root.parent.parent in path.parents else str(path),
                 "sha256": sha256(path), "rows": int(len(frame)),
                 "first_utc": ts.min().isoformat(), "last_utc": ts.max().isoformat(),
                 "monotonic": bool(ts.is_monotonic_increasing), "dup_ts": int(ts.duplicated().sum()),
                 "price_le_0": int((frame[["open", "high", "low", "close"]] <= 0).any(axis=1).sum()),
                 "volume_le_0": int((frame["volume"] <= 0).sum()),
                 "ohlc_bad": int(((frame["high"] < frame[["open", "close", "low"]].max(axis=1))
                                  | (frame["low"] > frame[["open", "close"]].min(axis=1))).sum()),
                 "instrument_ids": int(frame["instrument_id"].nunique()), "raw": check_raw(data_root, root)}
    # rolls por cambio de instrument_id (id mayoritario de la franja RTH de cada sesión)
    s, e = (time.fromisoformat(x) for x in RTH[root])
    t = ny.time
    rth_mask = (t >= s) & (t <= e) & (ny.day_of_week < 5)
    rth = frame.loc[rth_mask, ["instrument_id"]].copy()
    rth["session"] = ny[rth_mask].date
    sess = rth.groupby("session")["instrument_id"].agg(lambda x: int(x.mode().iloc[0]))
    defs = definitions(data_root, root).set_index("instrument_id")
    sym = defs["raw_symbol"].to_dict() if "raw_symbol" in defs else {}
    exp = pd.to_datetime(defs["expiration"], utc=True, errors="coerce").to_dict() if "expiration" in defs else {}
    rolls = []
    prev_i = None
    for d, i in sess.items():
        if prev_i is not None and i != prev_i:
            forward = (exp.get(i) is not None and exp.get(prev_i) is not None and exp[i] > exp[prev_i])
            rolls.append({"date": d.isoformat(), "from": sym.get(prev_i, f"id {prev_i}"),
                          "to": sym.get(i, f"id {i}"), "forward": bool(forward) if exp else "Sin datos"})
        prev_i = i
    res["rolls"] = rolls
    res["rolls_backward"] = sum(1 for r in rolls if r["forward"] is False)
    res["ids_without_definition"] = sorted(int(i) for i in set(sess.unique()) - set(sym)) if sym else "Sin datos"
    # cobertura de minutos de la franja RTH por año y cierres anticipados
    need = (e.hour * 60 + e.minute) - (s.hour * 60 + s.minute) + 1
    per_day = pd.Series(1, index=ny[rth_mask]).groupby(ny[rth_mask].date).sum()
    before17 = pd.Series(ny.time, index=ny.date)[ny.time < time(17, 0)].groupby(level=0).max()
    early = {d for d in per_day.index if before17.get(d, time(0, 0)) < time(15, 0)}
    cov = []
    for y in sorted({d.year for d in per_day.index}):
        days = [d for d in per_day.index if d.year == y and d not in early]
        present = int(per_day.loc[days].clip(upper=need).sum()) if days else 0
        cov.append({"year": y, "sessions": len(days) + sum(1 for d in early if d.year == y),
                    "early_close": sum(1 for d in early if d.year == y),
                    "rth_coverage": round(present / (need * len(days)), 4) if days else 0.0,
                    "sessions_full_rth": int((per_day.loc[days] >= need).sum()) if days else 0})
    res["coverage"] = cov
    return res


def to_markdown(results: list[dict]) -> str:
    lines = ["# Auditoría de datos · Research B · `ohlcv-1m` de ES y GC (Databento GLBX.MDP3)", "",
             f"Generado el {pd.Timestamp.now(tz=NY).isoformat(timespec='seconds')} con "
             "`scripts/futures_ohlcv_audit.py` (skill `futures-data-audit`). Solo lectura.", "",
             "- **Proveedor:** Databento, dataset `GLBX.MDP3`, símbolo continuo `<raíz>.v.0` (por volumen).",
             "- **Licencia:** Requiere confirmación del proveedor (uso interno según la cuenta del operador).",
             "- **Zona:** `ts_event` en UTC (inicio de la vela); sesiones y ventanas en America/New_York.", ""]
    for r in results:
        if "error" in r:
            lines += [f"## {r['root']}", "", r["error"], ""]
            continue
        raw = r["raw"]
        lines += [f"## {r['root']}", "",
                  "| Campo | Valor |", "|---|---|",
                  f"| Fichero normalizado | `{r['path']}` |", f"| SHA-256 | `{r['sha256']}` |",
                  f"| Filas | {r['rows']} |", f"| Primera / última (UTC) | {r['first_utc']} / {r['last_utc']} |",
                  f"| Monótono / minutos duplicados | {r['monotonic']} / {r['dup_ts']} |",
                  f"| Precio <= 0 / volumen <= 0 / OHLC incoherente | {r['price_le_0']} / {r['volume_le_0']} / "
                  f"{r['ohlc_bad']} |",
                  f"| `instrument_id` distintos | {r['instrument_ids']} |",
                  f"| Crudo `ohlcv-1m` | {raw['ohlcv-1m']['files']} trozos, hash OK {raw['ohlcv-1m']['hash_ok']}, "
                  f"distinto {raw['ohlcv-1m']['hash_bad']}, fuera del manifiesto {raw['ohlcv-1m']['not_in_manifest']} |",
                  f"| Crudo `definition` | {raw['definition']['files']} trozos, hash OK "
                  f"{raw['definition']['hash_ok']}, distinto {raw['definition']['hash_bad']}, fuera del manifiesto "
                  f"{raw['definition']['not_in_manifest']} |",
                  f"| Rolls | {len(r['rolls'])} (hacia atrás: {r['rolls_backward']}) |",
                  f"| ids de RTH sin `definition` | {r['ids_without_definition']} |", "",
                  "| Año | Sesiones | Cierres anticipados | Cobertura RTH | Sesiones con RTH completa |",
                  "|---|---:|---:|---:|---:|"]
        lines += [f"| {c['year']} | {c['sessions']} | {c['early_close']} | {c['rth_coverage']:.4f} | "
                  f"{c['sessions_full_rth']} |" for c in r["coverage"]]
        lines += ["", "<details><summary>Rolls</summary>", "", "| Sesión | De | A | Vence después |",
                  "|---|---|---|---|"]
        lines += [f"| {x['date']} | {x['from']} | {x['to']} | {x['forward']} |" for x in r["rolls"]]
        lines += ["", "</details>", ""]
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", default=str(ROOT / "data" / "futures"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "futures" / "data" / "rb_ohlcv_es_gc.md"))
    args = ap.parse_args()
    results = [audit_root(Path(args.data_root), r) for r in ("ES", "GC")]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_markdown(results), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    for r in results:
        print(r["root"], r.get("rows"), "rolls:", len(r.get("rolls", [])), r.get("error", ""))


if __name__ == "__main__":
    main()

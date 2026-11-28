"""FUT-D2 · Conteo de eventos de la familia FUT-RB-1 SIN desenlaces (docs/futures/research/RB_spec.md §2, §3, §10).

    .\\.venv\\Scripts\\python.exe scripts\\futures_rb_count.py

* Lee ``data/futures/norm/ohlcv-1m/{ES,GC}.parquet`` con un filtro de parquet que NO carga ninguna fila con
  fecha >= 2024-01-01 (OOS-2 sellado, OP-8).
* Sesiones y exclusiones:
  - D-1: sesión con algún minuto ausente en la ventana de la hipótesis → excluida y contada; cobertura anual
    de minutos de la ventana (umbral 95 %).
  - D-2: roll = primera sesión cuyo ``instrument_id`` (mayoritario en RTH) cambia; se excluyen el día del roll
    y la sesión anterior (política F10c).
  - D-3: cierre anticipado = la última vela del día antes de las 17:00 NY es anterior a las 15:00 → excluida.
* Costes del micro (MES, MGC) con 1 tick de slippage por lado. La comisión de MES y MGC es **Sin datos**
  (OP-7): el filtro de coste se calcula con comisión 0 y queda marcado como provisional.
* Contaminación: ``strategy_trials`` de ``lab.db`` abierto con ``mode=ro`` (ES, GC, US500, XAUUSD).

Escribe ``docs/futures/evidencia/rb_conteo.md`` y ``.json``. Ninguna columna de P&L, R, salida ni objetivo.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import time
from pathlib import Path

import pandas as pd

from tradinglab.futures.research_b import OOS2_START, Spec, cost_r, detect

ROOT = Path(__file__).resolve().parents[1]
NY = "America/New_York"

SPECS = {  # costes del micro: tick, USD/punto, valor del tick; comisión Sin datos (OP-7) → 0
    "ES": Spec(tick=0.25, point_value=5.0, tick_value=1.25, commission_side=0.0),
    "GC": Spec(tick=0.10, point_value=10.0, tick_value=1.0, commission_side=0.0),
}
# Familia primaria FUT-RB-1 (RB_spec §8): (prueba, hipótesis, raíz)
FAMILY = (("1", "RB-02", "ES"), ("2", "RB-02", "GC"), ("3", "RB-04", "GC"), ("4", "RB-07", "ES"),
          ("5", "RB-08", "ES"))
# Ventana que cada hipótesis necesita completa (minutos de inicio de vela, hora NY, ambos incluidos)
WINDOWS = {("RB-02", "ES"): ("09:30", "10:29"), ("RB-02", "GC"): ("08:20", "09:19"),
           ("RB-04", "GC"): ("08:20", "13:24"), ("RB-07", "ES"): ("09:30", "15:59"),
           ("RB-08", "ES"): ("09:30", "11:29")}
RTH_PROBE = {"ES": ("09:30", "15:59"), "GC": ("08:20", "13:29")}
OUTCOME_WORDS = ("pnl", "r_net", "outcome", "exit", "target_hit", "stop_hit", "profit")


def load_bars(path: Path) -> pd.DataFrame:
    """Velas M1 con índice en hora NY. El filtro de parquet impide leer filas del OOS-2."""
    cutoff = OOS2_START.tz_convert("UTC")
    frame = pd.read_parquet(path, filters=[("ts_event", "<", cutoff)])
    ts = pd.to_datetime(frame["ts_event"], utc=True)
    if len(ts) and ts.max() >= cutoff:
        raise RuntimeError("fila del OOS-2 leída")
    frame.index = pd.DatetimeIndex(ts).tz_convert(NY)
    return frame.drop(columns=["ts_event"]).sort_index()


def _minutes(start: str, end: str) -> int:
    s, e = time.fromisoformat(start), time.fromisoformat(end)
    return (e.hour * 60 + e.minute) - (s.hour * 60 + s.minute) + 1


def _in(idx: pd.DatetimeIndex, start: str, end: str):
    t = idx.time
    return (t >= time.fromisoformat(start)) & (t <= time.fromisoformat(end))


def sessions_table(bars: pd.DataFrame, root: str) -> pd.DataFrame:
    """Una fila por sesión con RTH: id mayoritario, cierre anticipado y roll (D-2, D-3)."""
    probe = RTH_PROBE[root]
    rth = bars.loc[_in(bars.index, *probe) & (bars.index.day_of_week < 5)]
    if rth.empty:
        return pd.DataFrame(columns=["instrument_id", "early_close", "roll_excluded"])
    day_key = pd.Index(rth.index.date, name="session")
    inst = rth["instrument_id"].groupby(day_key).agg(lambda s: int(s.mode().iloc[0]))
    before17 = bars.loc[bars.index.time < time(17, 0)]
    last_bar = pd.Series(before17.index.time, index=before17.index.date).groupby(level=0).max()
    out = pd.DataFrame({"instrument_id": inst})
    out["early_close"] = [bool(last_bar.get(d, time(0, 0)) < time(15, 0)) for d in out.index]
    change = out["instrument_id"].ne(out["instrument_id"].shift()) & out["instrument_id"].shift().notna()
    roll = change | change.shift(-1, fill_value=False)          # día del roll y la sesión anterior
    out["roll_excluded"] = roll.astype(bool)
    return out


def window_gaps(bars: pd.DataFrame, sessions: pd.DataFrame, window: tuple[str, str]) -> pd.Series:
    """Minutos presentes de la ventana por sesión (D-1)."""
    w = bars.loc[_in(bars.index, *window)]
    present = w.groupby(pd.Index(w.index.date)).size()
    return pd.Series([int(present.get(d, 0)) for d in sessions.index], index=sessions.index)


def count_family_test(bars: pd.DataFrame, hypothesis: str, root: str) -> pd.DataFrame:
    spec = SPECS[root]
    sess = sessions_table(bars, root)
    window = WINDOWS[(hypothesis, root)]
    need = _minutes(*window)
    present = window_gaps(bars, sess, window)
    gap = present < need
    excl_d3 = sess["early_close"]
    excl_d2 = sess["roll_excluded"] & ~excl_d3
    excl_d1 = gap & ~excl_d2 & ~excl_d3
    valid = ~(excl_d1 | excl_d2 | excl_d3)
    events = [e for e in detect(bars, hypothesis, spec, gc=(root == "GC")) if e.session in valid.index
              and bool(valid.loc[e.session])]
    years = sorted({d.year for d in sess.index})
    rows = []
    for y in years:
        in_y = [d.year == y for d in sess.index]
        mask = pd.Series(in_y, index=sess.index)
        evy = [e for e in events if e.session.year == y]
        stop_lt2 = sum(abs(e.entry - e.stop) / spec.tick < 2 for e in evy)
        cost = sum(abs(e.entry - e.stop) / spec.tick >= 2 and cost_r(e, spec) > 0.25 for e in evy)
        cov = float(present[mask].clip(upper=need).sum()) / (need * int(mask.sum())) if mask.sum() else 0.0
        rows.append({"year": y, "sessions_rth": int(mask.sum()), "excl_d1_gap": int((excl_d1 & mask).sum()),
                     "excl_d2_roll": int((excl_d2 & mask).sum()), "excl_d3_early_close": int((excl_d3 & mask).sum()),
                     "sessions_valid": int((valid & mask).sum()), "window_coverage": round(cov, 4),
                     "d1_ok": cov >= 0.95, "events": len(evy), "stop_lt_2_ticks": int(stop_lt2),
                     "cost_filter": int(cost), "tradable": len(evy) - int(stop_lt2) - int(cost)})
    df = pd.DataFrame(rows).set_index("year")
    bad = [c for c in df.columns if any(w in c.lower() for w in OUTCOME_WORDS)]
    if bad:
        raise RuntimeError(f"columnas de desenlace prohibidas: {bad}")
    return df


def contamination(db: Path) -> list[dict]:
    if not db.exists():
        return [{"family": "Sin datos", "detail": f"no existe {db}"}]
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        q = ("select symbol, family, window_start, window_end, count(*) from strategy_trials "
             "where symbol in ('ES','GC','US500','XAUUSD') group by symbol, family, window_start, window_end "
             "order by symbol, family")
        return [dict(zip(("symbol", "family", "window_start", "window_end", "trials"), r, strict=True))
                for r in con.execute(q).fetchall()]
    finally:
        con.close()


def to_markdown(results: dict[str, pd.DataFrame], contam: list[dict], hashes: dict[str, str]) -> str:
    lines = ["# FUT-D2 · Conteo de eventos de FUT-RB-1 sin desenlaces", "",
             f"Generado el {pd.Timestamp.now(tz=NY).date().isoformat()} por `scripts/futures_rb_count.py`. Muestra 2010-06-07 → "
             "2023-12-31; **ninguna fila ≥ 2024-01-01 leída** (filtro de parquet, OP-8).", "",
             "- Costes del micro (MES 5 USD/pt, MGC 10 USD/pt) con 1 tick de slippage por lado.",
             "- **Comisión de MES y MGC: Sin datos (OP-7).** `cost_filter` se calcula con comisión 0: es una cota "
             "inferior de los eventos excluidos por coste y se recalcula cuando el operador fije la comisión.",
             "- D-1 cobertura de la ventana ≥ 95 % por año; D-2 roll por cambio de `instrument_id` (día del roll y "
             "sesión anterior); D-3 cierre anticipado (última vela < 15:00 NY).", "",
             "| Datos | SHA-256 (16) |", "|---|---|"]
    lines += [f"| `{k}` | `{v[:16]}` |" for k, v in hashes.items()]
    for key, df in results.items():
        lines += ["", f"## Prueba {key}", "", "| Año | " + " | ".join(df.columns) + " |",
                  "|---" * (len(df.columns) + 1) + "|"]
        for y, r in df.iterrows():
            lines.append(f"| {y} | " + " | ".join(str(v) for v in r.tolist()) + " |")
        tot = df.drop(columns=["window_coverage", "d1_ok"]).sum()
        lines.append("| **Total** | " + " | ".join(
            str(int(tot[c])) if c in tot else ("—" if c == "window_coverage" else str(bool(df['d1_ok'].all())))
            for c in df.columns) + " |")
    lines += ["", "## Contaminación (`lab.db`, `mode=ro`)", "",
              "US500 y XAUUSD pueden ser CFD: se listan solo para la etiqueta, sus datos no se usan.", "",
              "| Símbolo | Familia | Ventana | Pruebas |", "|---|---|---|---:|"]
    lines += [f"| {c.get('symbol', '')} | {c.get('family', '')} | {c.get('window_start', '')} → "
              f"{c.get('window_end', '')} | {c.get('trials', '')} |" for c in contam] or ["| — | — | — | 0 |"]
    lines += ["", "Solo conteos: no se ha calculado ningún desenlace. Registro de FUT-RB-1: decide el operador."]
    return "\n".join(lines) + "\n"


def main() -> None:
    import hashlib

    ap = argparse.ArgumentParser()
    ap.add_argument("--norm-dir", default=str(ROOT / "data" / "futures" / "norm" / "ohlcv-1m"))
    ap.add_argument("--lab-db", default=r"E:\trading-lab\data\lab.db")
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "futures" / "evidencia"))
    args = ap.parse_args()
    norm = Path(args.norm_dir)
    bars = {r: load_bars(norm / f"{r}.parquet") for r in ("ES", "GC")}
    hashes = {}
    for r in ("ES", "GC"):
        h = hashlib.sha256((norm / f"{r}.parquet").read_bytes()).hexdigest()
        hashes[f"norm/ohlcv-1m/{r}.parquet"] = h
    results = {f"{n} · {h} · {r}": count_family_test(bars[r], h, r) for n, h, r in FAMILY}
    contam = contamination(Path(args.lab_db))
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "rb_conteo.md").write_text(to_markdown(results, contam, hashes), encoding="utf-8")
    payload = {"hashes": hashes, "contamination": contam,
               "tests": {k: df.reset_index().to_dict(orient="records") for k, df in results.items()}}
    (out / "rb_conteo.json").write_text(json.dumps(payload, indent=1, default=str), encoding="utf-8")
    for k, df in results.items():
        print(k, "eventos:", int(df["events"].sum()), "operables:", int(df["tradable"].sum()))


if __name__ == "__main__":
    main()

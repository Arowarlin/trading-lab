"""FUT-D2 · Conteo de la familia FUT-RB-1 SIN desenlaces, con las exclusiones D-1…D-3 (RB_spec §2 y §10).

Entrada: las barras M1 normalizadas de ``data_download.build_ohlcv`` (``ts_event`` UTC = inicio de la vela,
OHLC, volumen e ``instrument_id``), una tabla por raíz (ES, GC). El OOS-2 (≥ 2024-01-01) se corta ANTES de
cualquier cálculo. La salida no tiene ninguna columna de P&L, R, salida, objetivo ni stop tocado.

Lecturas fijadas aquí, antes de ver datos:

* **Ventana de cada prueba** (la que usa su regla; D-1 la exige completa, minuto a minuto):
  RB-02 ES 9:30-10:29; RB-02 GC 8:20-9:19; RB-04 GC 8:20-13:24 (el rango nocturno solo aporta un máximo y
  un mínimo, y sus minutos sin trades no son huecos); RB-07 ES 9:30-9:59 y 15:30-15:59; RB-08 ES 9:30-11:29.
* **D-2 (rolls):** el contrato de la sesión es el ``instrument_id`` más frecuente en su ventana. Es roll la
  sesión cuyo contrato cambia respecto a la sesión anterior, o que mezcla dos; se excluyen esa sesión y la
  anterior.
* **D-3:** festivos y cierres anticipados del calendario CME de índices (`discovery.calendars`), también
  para GC: el calendario propio de COMEX es **Sin datos**.
* **Coste (OP-7, 2026-11-28):** MES y MGC con la tarifa all-in de TopstepX por lado (MES 0,61; MGC 0,96;
  ``config/futures/fees.yaml``) más 1 tick por lado. La tarifa de otra firma o plataforma no se mezcla.
* Orden de exclusión, una sola vez por evento: D-3 → D-2 → D-1 → stop < 2 ticks → filtro de coste.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd

from ..discovery.calendars import CME, early_close_hhmm, is_holiday
from .fees import fee_for, load_fees
from .research_b import Event, Spec, cost_r, detect, evaluate_events

NY = "America/New_York"
OOS2_START = pd.Timestamp("2024-01-01", tz=NY)
FAMILY = (("RB-02", "ES"), ("RB-02", "GC"), ("RB-04", "GC"), ("RB-07", "ES"), ("RB-08", "ES"))
# Costes del micro (RB_spec §5): (micro, tick, USD/punto, USD/tick) y la tarifa TopstepX vigente en esta fecha.
RB_COST = {"ES": ("MES", 0.25, 5.0, 1.25), "GC": ("MGC", 0.10, 10.0, 1.00)}
RB_FEES_ON = date(2026, 11, 28)


def spec_for(root: str) -> Spec:
    """Spec de costes de la prueba: micro + tarifa all-in de TopstepX por lado (OP-7)."""
    micro, tick, pv, tv = RB_COST[root]
    fee = fee_for(load_fees(), firm="topstep", platform="topstepx", instrument=micro, on=RB_FEES_ON)
    return Spec(tick=tick, point_value=pv, tick_value=tv, commission_side=fee.all_in)
WINDOWS: dict[tuple[str, str], tuple[tuple[str, str], ...]] = {
    ("RB-02", "ES"): (("09:30", "10:29"),),
    ("RB-02", "GC"): (("08:20", "09:19"),),
    ("RB-04", "GC"): (("08:20", "13:24"),),
    ("RB-07", "ES"): (("09:30", "09:59"), ("15:30", "15:59")),
    ("RB-08", "ES"): (("09:30", "11:29"),),
    # placebo temporal de RB-02 (RB_spec §8): informa y no decide; no está en FAMILY ni suma a K
    ("RB-02P", "ES"): (("12:30", "13:29"),),
    ("RB-02P", "GC"): (("11:30", "12:29"),),
}
PLACEBO = {"RB-02": "RB-02P"}
N_MIN = 2258
CONTAMINATION_SYMBOLS = ("ES", "GC", "US500", "XAUUSD")
COLUMNS = ["sessions", "sessions_valid", "excl_d1", "excl_d2", "excl_d3", "coverage_pct", "events",
           "events_excl_d1", "events_excl_d2", "events_excl_d3", "stop_lt_2_ticks", "cost_filter", "tradable"]


def to_ny(frame: pd.DataFrame) -> pd.DataFrame:
    """Barras con índice en hora de Nueva York (inicio de vela) y SIN el OOS-2."""
    for col in ("ts_event", "open", "high", "low", "close", "instrument_id"):
        if col not in frame.columns:
            raise ValueError(f"Sin datos: {col}")
    idx = pd.DatetimeIndex(pd.to_datetime(frame["ts_event"], utc=True)).tz_convert(NY)
    out = frame.drop(columns=["ts_event"]).set_axis(idx, axis=0).sort_index()
    if out.index.has_duplicates:
        raise ValueError("Sin datos: minutos repetidos")
    return out.loc[out.index < OOS2_START]


def _minutes(windows: tuple[tuple[str, str], ...]) -> list[str]:
    out: list[str] = []
    for start, end in windows:
        rng = pd.date_range(f"2000-01-01 {start}", f"2000-01-01 {end}", freq="min")
        out += [t.strftime("%H:%M") for t in rng]
    return out


def session_flags(bars: pd.DataFrame, windows: tuple[tuple[str, str], ...]) -> pd.DataFrame:
    """Por sesión con al menos una vela en la ventana: minutos esperados y presentes, contrato y D-1…D-3."""
    wanted = _minutes(windows)
    hhmm = pd.Series(bars.index.strftime("%H:%M"), index=bars.index)
    inside = bars.loc[hhmm.isin(set(wanted)).to_numpy()]
    rows = []
    for d, grp in inside.groupby(inside.index.date, sort=True):
        ids = grp["instrument_id"].value_counts()
        rows.append({"session": d, "expected": len(wanted), "present": int(grp.index.strftime("%H:%M").nunique()),
                     "contract": int(ids.index[0]), "mixed": len(ids) > 1,
                     "d3": bool(is_holiday(CME, d) or early_close_hhmm(CME, d) is not None)})
    flags = pd.DataFrame(rows).set_index("session") if rows else pd.DataFrame(
        columns=["expected", "present", "contract", "mixed", "d3"])
    if flags.empty:
        return flags.assign(d1=pd.Series(dtype=bool), d2=pd.Series(dtype=bool))
    flags["d1"] = flags["present"] < flags["expected"]
    changed = flags["contract"].ne(flags["contract"].shift(1)) & flags["contract"].shift(1).notna()
    roll = changed | flags["mixed"]
    flags["d2"] = roll | roll.shift(-1, fill_value=False)        # la sesión del roll y la anterior
    return flags


def count_test(bars: pd.DataFrame, hypothesis: str, root: str) -> pd.DataFrame:
    """Conteo por año de una prueba de FUT-RB-1. Columnas: ``COLUMNS``; ninguna es un desenlace."""
    flags = session_flags(bars, WINDOWS[(hypothesis, root)])
    years = sorted({d.year for d in flags.index}) if len(flags) else []
    out = pd.DataFrame(0, index=pd.Index(years, name="year"), columns=COLUMNS, dtype=float)
    for year in years:
        f = flags.loc[[d.year == year for d in flags.index]]
        d3 = f["d3"]
        d2 = f["d2"] & ~d3
        d1 = f["d1"] & ~d3 & ~d2
        out.loc[year, ["sessions", "excl_d3", "excl_d2", "excl_d1"]] = [len(f), d3.sum(), d2.sum(), d1.sum()]
        out.loc[year, "sessions_valid"] = len(f) - d3.sum() - d2.sum() - d1.sum()
        kept = f.loc[~d3]
        out.loc[year, "coverage_pct"] = round(100.0 * kept["present"].sum() / max(kept["expected"].sum(), 1), 2)
    column = {"d1": "events_excl_d1", "d2": "events_excl_d2", "d3": "events_excl_d3",
              "stop_lt_2_ticks": "stop_lt_2_ticks", "cost_filter": "cost_filter", "tradable": "tradable"}
    for ev, status in classify_events(bars, hypothesis, root, flags):
        y = ev.session.year
        if y not in out.index:
            continue
        out.loc[y, "events"] += 1
        out.loc[y, column[status]] += 1
    return out.astype({c: "int64" for c in COLUMNS if c != "coverage_pct"})


def classify_events(bars: pd.DataFrame, hypothesis: str, root: str,
                    flags: pd.DataFrame | None = None) -> list[tuple[Event, str]]:
    """Cada evento con UNA etiqueta: d3, d2, d1, stop_lt_2_ticks, cost_filter o tradable (en ese orden)."""
    spec = spec_for(root)
    if flags is None:
        flags = session_flags(bars, WINDOWS[(hypothesis, root)])
    out = []
    for ev in detect(bars, hypothesis, spec, gc=root == "GC"):
        d = ev.session
        if d not in flags.index:
            status = "d1"                                    # sin velas en la ventana: hueco total
        elif flags.loc[d, "d3"]:
            status = "d3"
        elif flags.loc[d, "d2"]:
            status = "d2"
        elif flags.loc[d, "d1"]:
            status = "d1"
        elif abs(ev.entry - ev.stop) / spec.tick < 2:
            status = "stop_lt_2_ticks"
        elif cost_r(ev, spec) > 0.25:
            status = "cost_filter"
        else:
            status = "tradable"
        out.append((ev, status))
    return out


SPLIT_C = date(2017, 1, 1)          # criterio (c): 2010-06-07 → 2016-12-31 y 2017-01-01 → 2023-12-31


def evaluate_test(bars_raw: pd.DataFrame, hypothesis: str, root: str, *, t_crit: float,
                  mu_star_r: float = 0.08) -> dict:
    """FUT-D3 de una prueba: EXACTAMENTE los eventos operables del conteo D2 (mismas exclusiones)."""
    bars = to_ny(bars_raw)
    evs = [ev for ev, status in classify_events(bars, hypothesis, root) if status == "tradable"]
    res = evaluate_events(evs, bars, spec_for(root), t_crit=t_crit, split=SPLIT_C, mu_star_r=mu_star_r)
    return {"test": f"{hypothesis}-{root}", "tradable_events": len(evs), **res}


def totals(counts: dict[tuple[str, str], pd.DataFrame]) -> dict[str, dict[str, float]]:
    """Totales por prueba para el registro (JSON): sesiones válidas, eventos y operables."""
    out = {}
    for (h, root), df in counts.items():
        tot = df.sum(numeric_only=True)
        out[f"{h}-{root}"] = {"sessions_valid": int(tot["sessions_valid"]), "events": int(tot["events"]),
                              "tradable": int(tot["tradable"]),
                              "coverage_min_pct": float(df["coverage_pct"].min()) if len(df) else None}
    return out


def count_family(bars_by_root: dict[str, pd.DataFrame]) -> dict[tuple[str, str], pd.DataFrame]:
    """Las 5 pruebas de FUT-RB-1; una raíz sin barras deja su prueba como **Sin datos** (no aparece)."""
    out = {}
    for hypothesis, root in FAMILY:
        if root in bars_by_root:
            out[(hypothesis, root)] = count_test(to_ny(bars_by_root[root]), hypothesis, root)
    return out


def contamination(db_path: str | Path) -> pd.DataFrame:
    """Pruebas ya hechas sobre ES/GC (o sus alias) en ``lab.db``, abierta en SOLO LECTURA (``mode=ro``)."""
    path = Path(db_path)
    if not path.exists():
        return pd.DataFrame(columns=["family", "symbol", "trials", "first_window", "last_window"])
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        marks = ",".join("?" * len(CONTAMINATION_SYMBOLS))
        return pd.read_sql_query(
            f"SELECT family, symbol, COUNT(*) AS trials, MIN(window_start) AS first_window, "
            f"MAX(window_end) AS last_window FROM strategy_trials WHERE symbol IN ({marks}) "
            f"GROUP BY family, symbol ORDER BY trials DESC", con, params=list(CONTAMINATION_SYMBOLS))
    finally:
        con.close()


def _md_table(df: pd.DataFrame, *, index: bool = True) -> str:
    """Tabla markdown sin dependencias (``tabulate`` solo llega como dependencia transitiva)."""
    frame = df.reset_index() if index else df
    head = "| " + " | ".join(map(str, frame.columns)) + " |"
    sep = "|" + "|".join("---" for _ in frame.columns) + "|"
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in frame.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def to_markdown(counts: dict[tuple[str, str], pd.DataFrame], contam: pd.DataFrame, *, today: date) -> str:
    lines = [f"# FUT-D2 · Conteo de FUT-RB-1 sin desenlaces ({today.isoformat()})", "",
             "- Muestra: hasta 2023-12-31 (el OOS-2 está sellado y no se ha leído).",
             "- **Sin desenlaces:** ni P&L, ni R, ni salidas, ni objetivos, ni stops tocados.",
             "- Filtro de coste con la tarifa all-in de TopstepX (OP-7): MES 0,61 y MGC 0,96 USD por lado, más 1 "
             "tick por lado (`config/futures/fees.yaml`).",
             f"- n mínimo para registrar una prueba: **{N_MIN}** eventos operables (RB_spec §7).", "",
             "| Prueba | Sesiones | Válidas | Excl. D-1/D-2/D-3 | Cobertura mín. % | Eventos | Stop < 2 ticks | "
             "Coste | Operables | ¿n mínimo? |",
             "|---|---:|---:|---|---:|---:|---:|---:|---:|---|"]
    for (h, root), df in counts.items():
        tot = df.sum(numeric_only=True)
        cov = df["coverage_pct"].min() if len(df) else float("nan")
        lines.append(f"| {h}-{root} | {int(tot['sessions'])} | {int(tot['sessions_valid'])} | "
                     f"{int(tot['excl_d1'])}/{int(tot['excl_d2'])}/{int(tot['excl_d3'])} | {cov:.2f} | "
                     f"{int(tot['events'])} | {int(tot['stop_lt_2_ticks'])} | {int(tot['cost_filter'])} | "
                     f"{int(tot['tradable'])} | {'sí' if tot['tradable'] >= N_MIN else 'no'} |")
    missing = [f"{h}-{r}" for h, r in FAMILY if (h, r) not in counts]
    if missing:
        lines += ["", "Sin datos: " + ", ".join(missing)]
    lines += ["", "## Por año", ""]
    for (h, root), df in counts.items():
        lines += [f"### {h}-{root}", "", _md_table(df), ""]
    lines += ["## Contaminación (lab.db en solo lectura)", ""]
    lines += [_md_table(contam, index=False) if len(contam) else "Sin pruebas previas sobre ES, GC, US500 ni XAUUSD.",
              "", "D-1 por año exige cobertura ≥ 95 %. K y el registro de FUT-RB-1 los fija el operador."]
    return "\n".join(lines) + "\n"

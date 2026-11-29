"""Registro congelado de una familia de futuros y lecturas únicas (RB_spec §8, RA_spec §7, ADR-F10).

* ``register`` escribe ``docs/futures/registro/<familia>.json`` UNA vez: pruebas, K, t crítico de Bonferroni
  (unilateral, α = 0,05/K), n operables del conteo sin desenlaces y la huella sha256 de las reglas (solo las
  secciones de reglas de la spec), del código que las aplica y del manifiesto de datos.
* ``verify`` recalcula las huellas: si algo cambió después de registrar, la evaluación no se permite. Una
  variante es otra prueba, con su registro y su +1.
* ``claim_reading`` reserva la lectura ANTES de calcular ningún desenlace; una segunda lectura del mismo tipo
  (IS u OOS-2) se niega aunque la primera no llegara a terminar.

Registrar y leer son decisiones del operador: este módulo solo hace que no se puedan saltar.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any

from scipy.stats import norm

from ..config import ROOT

REGISTRY_DIR = ROOT / "docs" / "futures" / "registro"
ALPHA = 0.05

FROZEN: dict[str, tuple[dict[str, str], ...]] = {
    "FUT-RB-1": (
        {"path": "docs/futures/research/RB_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/research_b.py"},
        {"path": "src/tradinglab/futures/rb_count.py"},
        {"path": "config/futures/fees.yaml"},
    ),
    "FUT-RA-1": (
        {"path": "docs/futures/research/RA_spec.md", "from": "## 3.", "to": "## 8."},
        {"path": "src/tradinglab/futures/orderflow.py"},
        {"path": "src/tradinglab/futures/research_a.py"},
        {"path": "src/tradinglab/futures/research_a_eval.py"},
    ),
    "FUT-RN-1": (
        {"path": "docs/futures/research/RN_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-RN-2": (
        {"path": "docs/futures/research/RN2_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/okala.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-RN-3": (
        {"path": "docs/futures/research/RN3_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/round_breaks.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-MM-1": (
        {"path": "docs/futures/research/CF_MM1_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/mbb_ote.py"},
        {"path": "src/tradinglab/futures/m1_exec.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-ST-1": (
        {"path": "docs/futures/research/CF_ST1_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/stage_analysis.py"},
        {"path": "src/tradinglab/futures/m1_exec.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-VW-1": (
        {"path": "docs/futures/research/CF_VW1_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/vwap_pullback.py"},
        {"path": "src/tradinglab/futures/m1_exec.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-VA-1": (
        {"path": "docs/futures/research/CF_VA1_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/value_area_reversion.py"},
        {"path": "src/tradinglab/futures/m1_exec.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
    "FUT-FP-1": (
        {"path": "docs/futures/research/CF_FP1_spec.md", "from": "## 4.", "to": "## 9."},
        {"path": "src/tradinglab/futures/fair_price.py"},
        {"path": "src/tradinglab/futures/m1_exec.py"},
        {"path": "src/tradinglab/futures/round_levels.py"},
    ),
}
K_MAX = {"FUT-RB-1": 5, "FUT-RA-1": 6, "FUT-RN-1": 1, "FUT-RN-2": 1, "FUT-RN-3": 1, "FUT-MM-1": 1, "FUT-ST-1": 1, "FUT-VW-1": 1, "FUT-VA-1": 1, "FUT-FP-1": 1}
N_MIN = {"FUT-RB-1": 2258, "FUT-RA-1": 2261, "FUT-RN-1": 890, "FUT-RN-2": 1045, "FUT-RN-3": 890, "FUT-MM-1": 540, "FUT-ST-1": 1400, "FUT-VW-1": 1000, "FUT-VA-1": 750, "FUT-FP-1": 800}
# Manifiesto de datos que congela cada familia (FUT-RN-1 usa el NQ M1 de la caché, con su hash en FUT-B3)
DATA_MANIFEST = {"FUT-RN-1": "docs/futures/evidencia/manifest_futuros.jsonl",
                 "FUT-RN-2": "docs/futures/evidencia/manifest_futuros.jsonl",
                 "FUT-RN-3": "docs/futures/evidencia/manifest_futuros.jsonl",
                 **{f: "docs/futures/evidencia/manifest_futuros.jsonl"
                    for f in ("FUT-MM-1", "FUT-ST-1", "FUT-VW-1", "FUT-VA-1", "FUT-FP-1")}}


class PreregError(RuntimeError):
    pass


def t_crit(k: int, alpha: float = ALPHA) -> float:
    """z unilateral de Bonferroni: Φ⁻¹(1 − α/K)."""
    if k < 1:
        raise PreregError("K debe ser ≥ 1")
    return float(norm.ppf(1.0 - alpha / k))


def _section(text: str, start: str, end: str) -> str:
    lines = text.splitlines()
    try:
        a = next(i for i, line in enumerate(lines) if line.startswith(start))
        b = next(i for i, line in enumerate(lines) if i > a and line.startswith(end))
    except StopIteration as exc:
        raise PreregError(f"no encuentro las secciones {start!r} → {end!r}") from exc
    return "\n".join(lines[a:b])


def fingerprint(entries: tuple[dict[str, str], ...] | list[dict[str, str]], root: Path = ROOT) -> list[dict]:
    """sha256 de cada fichero congelado (o de su tramo de secciones)."""
    out = []
    for entry in entries:
        path = Path(root) / entry["path"]
        if not path.exists():
            raise PreregError(f"Sin datos: falta {entry['path']}")
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if "from" in entry:
            text = _section(text, entry["from"], entry["to"])
        out.append({**entry, "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()})
    return out


def _file_sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def register(family: str, tests: list[str], counts: dict[str, dict[str, Any]], *, confirm: bool, today: date,
             root: Path = ROOT, registry_dir: Path = REGISTRY_DIR,
             data_manifest: str = "data/futures/catalog/manifest.jsonl") -> Path:
    """Congela la familia. Solo con ``confirm``; nunca sobrescribe; cada prueba necesita n ≥ n mínimo."""
    if not confirm:
        raise PreregError("sin --confirm no se registra nada: registrar fija K y consume la lectura")
    if family not in FROZEN:
        raise PreregError(f"familia desconocida: {family}")
    if not tests or len(set(tests)) != len(tests):
        raise PreregError("lista de pruebas vacía o repetida")
    if len(tests) > K_MAX[family]:
        raise PreregError(f"K = {len(tests)} > K máximo {K_MAX[family]} de la spec")
    short = [t for t in tests if t not in counts or int(counts[t].get("tradable", 0)) < N_MIN[family]]
    if short:
        raise PreregError(f"sin n mínimo ({N_MIN[family]} operables) o sin conteo: {', '.join(short)}")
    manifest_sha = _file_sha(Path(root) / data_manifest)
    if manifest_sha is None:
        raise PreregError(f"Sin datos: falta el manifiesto {data_manifest}")
    k = len(tests)
    record = {"family": family, "registered_on": today.isoformat(), "status": "registered", "tests": tests,
              "k": k, "alpha": ALPHA, "t_crit": round(t_crit(k), 4), "n_min": N_MIN[family],
              "tradable": {t: int(counts[t]["tradable"]) for t in tests},
              "frozen": fingerprint(FROZEN[family], root),
              "data_manifest": {"path": data_manifest, "sha256": manifest_sha}}
    registry_dir.mkdir(parents=True, exist_ok=True)
    path = registry_dir / f"{family}.json"
    try:
        with path.open("x", encoding="utf-8") as fh:            # "x": falla si ya existe
            json.dump(record, fh, ensure_ascii=False, indent=1)
    except FileExistsError as exc:
        raise PreregError(f"{family} ya está registrada: no se sobrescribe (una variante es otra prueba)") from exc
    return path


def verify(path: Path, root: Path = ROOT) -> dict:
    """El registro con sus huellas comprobadas. Cualquier cambio posterior → ``PreregError``."""
    record = json.loads(Path(path).read_text(encoding="utf-8"))
    now = fingerprint([{k: v for k, v in e.items() if k != "sha256"} for e in record["frozen"]], root)
    changed = [e["path"] for e, n in zip(record["frozen"], now, strict=True) if e["sha256"] != n["sha256"]]
    if _file_sha(Path(root) / record["data_manifest"]["path"]) != record["data_manifest"]["sha256"]:
        changed.append(record["data_manifest"]["path"])
    if changed:
        raise PreregError("cambió después del registro: " + ", ".join(changed)
                          + ". La evaluación no se permite; una variante es otra prueba (+1)")
    return record


def _readings_path(path: Path) -> Path:
    return Path(path).with_name(Path(path).stem + ".lecturas.jsonl")


def readings(path: Path) -> list[dict]:
    rp = _readings_path(path)
    if not rp.exists():
        return []
    return [json.loads(line) for line in rp.read_text(encoding="utf-8").splitlines() if line.strip()]


def claim_reading(path: Path, kind: str, *, today: date) -> None:
    """Reserva la lectura ``kind`` (IS u OOS-2) ANTES de calcular. Una segunda se niega."""
    if kind not in ("IS", "OOS-2"):
        raise PreregError(f"lectura desconocida: {kind}")
    if any(r.get("kind") == kind for r in readings(path)):
        raise PreregError(f"la lectura {kind} ya se hizo (o se empezó): no se repite")
    with _readings_path(path).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"kind": kind, "event": "claimed", "on": today.isoformat()}) + "\n")


def record_result(path: Path, kind: str, results: list[dict]) -> None:
    if not any(r.get("kind") == kind and r.get("event") == "claimed" for r in readings(path)):
        raise PreregError(f"no hay lectura {kind} reservada")
    with _readings_path(path).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"kind": f"{kind}-result", "event": "result", "results": results},
                            ensure_ascii=False, default=str) + "\n")

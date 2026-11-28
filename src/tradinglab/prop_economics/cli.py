"""``lab propecon``: motor EV de prop firms de futuros (FUT-A8).

* ``programs``: programas, caducidad e incógnitas.
* ``simulate``: proyecto Monte Carlo con un pool real (JSONL) o SINTÉTICO (hipotético) y μ* opcional.
* ``ledger …``: libro REAL; solo lo usa el operador con evidencia. El simulador nunca lo toca.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import typer
from rich.console import Console
from rich.table import Column, Table

from ..config import ROOT
from .allocate import evaluate_grid, ladder_step, select
from .ledger import add_account, add_event, open_ledger, summary
from .policies import SizingPolicy
from .pools import load_pool, synthetic_pool
from .project import ProjectConfig, simulate_project
from .report import build_report, to_markdown
from .rules import blocking_unknowns, is_expired, load_program
from .scenarios import min_profitable_edge, pool_stats

PROGRAMS_DIR = ROOT / "config" / "prop_economics" / "programs"
LEDGER_PATH = ROOT / "data" / "prop_economics" / "ledger.db"

app = typer.Typer(no_args_is_help=True,
                  help="Motor EV de prop firms de futuros: programas, simulación, μ* y libro real (separado).")
ledger_app = typer.Typer(no_args_is_help=True, help="Libro REAL (solo el operador, con evidencia).")
app.add_typer(ledger_app, name="ledger")
console = Console()


def _today() -> date:
    """Fecha de hoy en Nueva York (referencia de las sesiones CME del laboratorio)."""
    return datetime.now(ZoneInfo("America/New_York")).date()


def _assume(items: list[str]) -> tuple[tuple[str, float], ...]:
    out = []
    for item in items:
        key, _, val = item.partition("=")
        if not key or not val:
            raise typer.BadParameter(f"--assume espera clave=valor: {item}")
        out.append((key.strip(), math.inf if val.strip().lower() in {"inf", "infinito"} else float(val)))
    return tuple(out)


@app.command("programs")
def programs(today: str = typer.Option(None, help="Fecha AAAA-MM-DD (por defecto, hoy)")) -> None:
    """Programas disponibles, caducidad de sus reglas e incógnitas bloqueantes."""
    day = date.fromisoformat(today) if today else _today()
    table = Table(Column("programa", no_wrap=True), "versión", "consultado", "caducado",
                  Column("incógnitas", overflow="fold"))
    for path in sorted(PROGRAMS_DIR.glob("*.yaml")):
        p = load_program(path)
        table.add_row(p.program_id, p.rules_version, p.consulted_at.isoformat(),
                      "sí" if is_expired(p, day) else "no", ", ".join(blocking_unknowns(p)) or "—")
    console.print(table)


@app.command("simulate")
def simulate(
    program: str = typer.Option(..., help="program_id (fichero en config/prop_economics/programs)"),
    pool: Path = typer.Option(None, help="Pool JSONL de días reales (forward/oos/is)"),
    synthetic_mu: float = typer.Option(None, help="HIPOTÉTICO: ventaja bruta en R del pool sintético"),
    rr: float = typer.Option(1.5, help="Sintético: objetivo/stop"),
    risk: float = typer.Option(50.0, help="Sintético: riesgo por contrato en USD (MNQ 25 pt = 50)"),
    cost: float = typer.Option(2.22, help="Sintético: coste ida y vuelta por contrato en USD"),
    days: int = typer.Option(500, help="Sintético: días del pool"),
    contracts_eval: int = typer.Option(10), contracts_funded: int = typer.Option(10),
    budget: float = typer.Option(1500.0), paths: int = typer.Option(20000), seed: int = typer.Option(7),
    mean_block: float = typer.Option(None, help="Bloque medio del bootstrap (por defecto, óptimo de arch)"),
    assume: list[str] = typer.Option([], help="Supuesto explícito clave=valor para un sin_datos (repetible)"),
    assume_processing_days: int = typer.Option(None),
    policy: str = typer.Option("max_asap"), policy_arg: float = typer.Option(None),
    payout_fee: float = typer.Option(0.0), start: str = typer.Option("2027-01-04"),
    horizons: str = typer.Option("30,90,180,365"),
    mustar: bool = typer.Option(False, help="Calcula también la ventaja mínima rentable a 365 días"),
    out: Path = typer.Option(None, help="Fichero .md o .json del informe"),
) -> None:
    """Simula un proyecto (presupuesto, evaluaciones, financiadas y payouts) y escribe el informe."""
    prog = load_program(PROGRAMS_DIR / f"{program}.yaml")
    if pool is not None:
        days_pool = load_pool(pool)
    elif synthetic_mu is not None:
        days_pool = synthetic_pool(mu_gross_r=synthetic_mu, rr=rr, risk_usd=risk, cost_rt=cost, n_days=days, seed=seed)
    else:
        raise typer.BadParameter("hace falta --pool o --synthetic-mu")
    cfg = ProjectConfig(contracts_eval=contracts_eval, contracts_funded=contracts_funded, budget=budget,
                        start_date=date.fromisoformat(start), horizons_days=tuple(int(h) for h in horizons.split(",")),
                        policy=policy, policy_arg=policy_arg, payout_fee=payout_fee,
                        assume_processing_days=assume_processing_days, assume=_assume(assume))
    n = paths
    while True:   # 04 §6.5: si SE(EV) > max(25, 0,05·|EV|) se dobla n hasta 200.000
        res = simulate_project(prog, days_pool, cfg, n_paths=n, seed=seed, mean_block=mean_block)
        last = res["horizons"][max(res["horizons"], key=int)]
        if last["se"] <= max(25.0, 0.05 * abs(last["ev"])) or n >= 200_000:
            break
        n = min(2 * n, 200_000)
    extra = {}
    if mustar:
        extra["mu_star"] = {k: v for k, v in min_profitable_edge(
            prog, days_pool, cfg, horizon_days=365, n_paths=min(n, 4000), seed=seed, mean_block=mean_block).items()
            if k != "grid"}
    rep = build_report(prog, days_pool, cfg, res, n_paths=n, seed=seed, today=_today(), extra=extra)
    text = json.dumps(rep, ensure_ascii=False, indent=1, default=str) if out and out.suffix == ".json" \
        else to_markdown(rep)
    if out:
        out.write_text(text, encoding="utf-8")
        console.print(f"informe: {out}")
    else:
        console.print(text)


@ledger_app.command("add-account")
def ledger_add_account(account_id: str, firm: str = typer.Option(...), program: str = typer.Option(...),
                       rules_version: str = typer.Option(...), origin: str = typer.Option(...),
                       opened_at: str = typer.Option(...), platform: str = typer.Option(None),
                       db: Path = typer.Option(LEDGER_PATH)) -> None:
    """Alta de una cuenta comprada (solo el operador)."""
    con = open_ledger(db)
    add_account(con, account_id, firm_id=firm, program_id=program, rules_version=rules_version, origin=origin,
                opened_at=opened_at, platform=platform)
    console.print(f"cuenta {account_id} registrada")


@ledger_app.command("add")
def ledger_add(account_id: str, event: str,
               amount_usd: float = typer.Option(..., "--amount-usd", help="USD; los costes en negativo"),
               ts: str = typer.Option(...),
               payout_id: str = typer.Option(None), corrects_id: int = typer.Option(None),
               amount_local: float = typer.Option(None), currency_local: str = typer.Option(None),
               fx_rate: float = typer.Option(None), evidence: str = typer.Option(None),
               note: str = typer.Option(None), db: Path = typer.Option(LEDGER_PATH)) -> None:
    """Añade un evento real con su evidencia (solo el operador). Los costes van en negativo."""
    con = open_ledger(db)
    rid = add_event(con, ts=ts, account_id=account_id, event=event, amount_usd=amount_usd, payout_id=payout_id,
                    corrects_id=corrects_id, amount_local=amount_local, currency_local=currency_local,
                    fx_rate=fx_rate, evidence_path=evidence, note=note)
    console.print(f"evento {rid} registrado")


@ledger_app.command("summary")
def ledger_summary(budget: float = typer.Option(None), next_eval_price: float = typer.Option(None),
                   today: str = typer.Option(None), db: Path = typer.Option(LEDGER_PATH)) -> None:
    """Dinero real: costes, cobrado, neto, canal de payouts, tiempos y alertas (solo lectura)."""
    if not Path(db).exists():
        console.print("Sin datos: no hay libro real todavía")
        raise typer.Exit(0)
    con = open_ledger(db, readonly=True)
    s = summary(con, today=date.fromisoformat(today) if today else _today(), budget=budget,
                next_eval_price=next_eval_price)
    console.print_json(json.dumps(s, ensure_ascii=False, default=str))


@app.command("allocate")
def allocate(
    program: str = typer.Option(...), pool: Path = typer.Option(None), synthetic_mu: float = typer.Option(None),
    rr: float = typer.Option(1.5), risk: float = typer.Option(50.0), cost: float = typer.Option(2.22),
    days: int = typer.Option(500), budget: float = typer.Option(1500.0), paths: int = typer.Option(4000),
    seed: int = typer.Option(7), mean_block: float = typer.Option(None), assume: list[str] = typer.Option([]),
    assume_processing_days: int = typer.Option(None), ruin_max: float = typer.Option(0.10),
    start: str = typer.Option("2027-01-04"), out: Path = typer.Option(None),
) -> None:
    """ORPAE: rejilla de políticas, selección restringida con la COTA INFERIOR de la ventaja y escalera."""
    from .stats import mu_lcb

    prog = load_program(PROGRAMS_DIR / f"{program}.yaml")
    if pool is not None:
        days_pool = load_pool(pool)
    elif synthetic_mu is not None:
        days_pool = synthetic_pool(mu_gross_r=synthetic_mu, rr=rr, risk_usd=risk, cost_rt=cost, n_days=days, seed=seed)
    else:
        raise typer.BadParameter("hace falta --pool o --synthetic-mu")
    st = pool_stats(days_pool)
    if st["mean_risk"] is None:
        raise typer.BadParameter("el pool necesita risk_usd para medir la ventaja en R")
    rpc = st["mean_risk"] + st["mean_cost"]
    traded = [d for d in days_pool if d.n_trades > 0]
    per_trade_r = [float(d.marks[-1]) / d.n_trades / st["mean_risk"] for d in traded]
    lcb_r = mu_lcb(per_trade_r, n_boot=2000, seed=seed)
    mean_r = st["mean_net"] / st["mean_risk"]
    mll = prog.phases.evaluation.max_loss.amount
    policies = [SizingPolicy("fixed", rpc, risk_usd=mll * f) for f in (0.125, 0.25, 0.375, 0.5)]
    policies.append(SizingPolicy("cushion", rpc, kappa=0.25, r_max=0.5 * mll))
    cfg = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=budget, start_date=date.fromisoformat(start),
                        assume_processing_days=assume_processing_days, assume=_assume(assume))
    delta = (lcb_r - mean_r) * st["mean_risk"]
    decision = evaluate_grid(prog, days_pool, policies, cfg, n_paths=paths, seed=seed, delta=delta,
                             mean_block=mean_block)
    reference = evaluate_grid(prog, days_pool, policies, cfg, n_paths=paths, seed=seed, mean_block=mean_block)
    chosen = select(decision, ruin_max=ruin_max)
    hypothetical = any(d.source == "synthetic" for d in days_pool)
    lines = [f"# ORPAE · {prog.program_id} · SIMULADO", ""]
    if hypothetical:
        lines += ["> **HIPOTÉTICO:** pool sintético; la ventaja no está medida.", ""]
    lines += [f"- Ventaja neta por operación: media {mean_r:+.3f} R; cota inferior (95 %) {lcb_r:+.3f} R",
              f"- Escalera de evidencia: **{ladder_step(lcb_r)}**",
              f"- Regla: máximo EV a 12 m con mediana > 0, ruina a 24 m ≤ {ruin_max:.0%} y P(neto > 0) ≥ 60 %",
              f"- Elegida (con la cota inferior): **{chosen['policy'] if chosen else 'ninguna: no comprar'}**", ""]
    for title, rows in (("Decisión (ventaja en su cota inferior)", decision), ("Referencia (ventaja media)", reference)):
        lines += [f"## {title}", "", "| Política | EV 6 m | EV 12 m | Mediana 12 m | P5 / P95 12 m | P(neto>0) | "
                  "P(≥1 payout) | EV 24 m | Ruina 24 m | Capital P95 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for r in rows:
            lines.append(f"| {r['policy']} | {r['ev6']:.0f} | {r['ev12']:.0f} ± {r['se12']:.0f} | {r['median12']:.0f} | "
                         f"{r['p5_12']:.0f} / {r['p95_12']:.0f} | {r['p_pos12']:.2f} | {r['p_payout12']:.2f} | "
                         f"{r['ev24']:.0f} | {r['ruin24']:.3f} | {r['cap_p95']:.0f} |")
        lines.append("")
    text = "\n".join(lines)
    if out:
        out.write_text(text, encoding="utf-8")
        console.print(f"informe: {out}")
    else:
        console.print(text)


@app.command("watch")
def watch(today: str = typer.Option(None), warn_days: int = typer.Option(7)) -> None:
    """Avisos del PFIE (solo lectura, sin red): reglas caducadas o a punto, incógnitas y páginas cambiadas."""
    from .alerts import collect_alerts

    alerts = collect_alerts(date.fromisoformat(today) if today else _today(), warn_days=warn_days)
    console.print_json(json.dumps(alerts, ensure_ascii=False))


@app.command("ranking")
def ranking() -> None:
    """Ranking ponderado de firmas con evidencia (un criterio sin nota deja a la firma fuera del general)."""
    from .scoring import score_firms

    s = score_firms()
    table = Table(Column("firma", no_wrap=True), "plan", "total", "provisional", "sin nota")
    for r in s["ranking"] + s["not_ranked"]:
        table.add_row(r["firm"], str(r["plan"] or "—"), "—" if r["total"] is None else f"{r['total']:.2f}",
                      "—" if r["provisional"] is None else f"{r['provisional']:.2f}", ", ".join(r["missing"]) or "—")
    console.print(table)
    console.print(f"fuente: {s['source']}")


# ------------------------------------------------------------------ cartera (risk/05) — FUT-F7

PROFILES_PATH = ROOT / "config" / "prop_economics" / "portfolio_profiles.yaml"


def load_portfolio_profiles(path: Path = PROFILES_PATH) -> dict:
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))


@app.command("fleet")
def fleet(
    program: str = typer.Option(..., help="program_id"),
    pool: Path = typer.Option(None, help="Pool JSONL de días reales"),
    synthetic_mu: float = typer.Option(None, help="HIPOTÉTICO: ventaja bruta en R del pool sintético"),
    rr: float = typer.Option(1.5), risk: float = typer.Option(50.0, help="Sintético: riesgo por contrato (USD)"),
    cost: float = typer.Option(2.22), days: int = typer.Option(1000),
    profiles: str = typer.Option("all", help="Perfil de portfolio_profiles.yaml o 'all'"),
    n: int = typer.Option(None, help="Cuentas a la vez (por defecto, n_max del perfil)"),
    bankroll: float = typer.Option(5000.0), independent: bool = typer.Option(False, help="Estrategias independientes"),
    launch_spacing: int = typer.Option(0), replace_every: int = typer.Option(5),
    stop_pi_star: float = typer.Option(None, help="Parada bayesiana: π* (break-even)"),
    paths: int = typer.Option(2000), seed: int = typer.Option(13),
    assume: list[str] = typer.Option([]), assume_processing_days: int = typer.Option(None),
    out: Path = typer.Option(None, help="JSON con las filas y la selección"),
) -> None:
    """Cartera de cuentas con tesorería común: 6/12/24 m, Kelly exterior y selección D1-D5 (HIPOTÉTICO si sintético)."""
    from .allocate import fleet_row, select_portfolio
    from .betting import bet_stats
    from .fleet import FleetConfig, simulate_fleet

    prog = load_program(PROGRAMS_DIR / f"{program}.yaml")
    if (pool is None) == (synthetic_mu is None):
        raise typer.BadParameter("usa --pool o --synthetic-mu (uno de los dos)")
    days_pool = load_pool(pool) if pool else synthetic_pool(mu_gross_r=synthetic_mu, rr=rr, risk_usd=risk,
                                                            cost_rt=cost, n_days=days, seed=seed)
    label = "REAL" if pool else f"HIPOTÉTICO (pool sintético, μ bruta {synthetic_mu:+.2f} R)"
    conf = load_portfolio_profiles()
    names = list(conf["profiles"]) if profiles == "all" else [profiles]
    rows, details = [], {}
    for name in names:
        pr = conf["profiles"][name]
        sizing = SizingPolicy("fixed", risk + cost, risk_usd=float(pr["risk_usd"]))
        cfg = ProjectConfig(contracts_eval=1, contracts_funded=1, budget=0.0, start_date=_today(),
                            assume=_assume(assume), assume_processing_days=assume_processing_days, sizing=sizing)
        k = n or int(pr["n_max"])
        one = simulate_fleet(prog, days_pool, cfg, FleetConfig(n_slots=1, bankroll=1e9, replace=False),
                             n_paths=paths, seed=seed, mean_block=1.0)
        pp = one["per_path"]
        bs = bet_stats(pp["cum_received"][:, -1], pp["cum_fees"][:, -1])
        frac = float(pr["kappa"]) * max(bs.kelly, 0.0)      # Kelly exterior aplicado en cada lanzamiento
        within = bs.kelly > 0
        fl = FleetConfig(n_slots=k, bankroll=bankroll, launch_spacing=launch_spacing, replace=bool(pr["replace"]),
                         replace_every=replace_every, independent=independent, stop_pi_star=stop_pi_star,
                         max_stake_fraction=frac, stake_cost=bs.c)
        res = simulate_fleet(prog, days_pool, cfg, fl, n_paths=paths, seed=seed, mean_block=1.0)
        r = fleet_row(name, res, within_kelly=within)
        r.update(n=k, pi=bs.pi, m=bs.m, c=bs.c, pi_star=bs.pi_star, kelly=bs.kelly, eps=pr["eps_total_loss"])
        rows.append(r)
        details[name] = {h: v for h, v in res["horizons"].items()}
    table = Table("perfil", "N", "π", "π*", "f* Kelly", "EV 6m", "EV 12m", "EV 24m", "mediana 12m", "P(>0) 12m",
                  "% perdidas", "P(pérdida total)", "capital P95", "ROC", "g(W)")
    for r in rows:
        d = details[r["name"]]
        table.add_row(r["name"], str(r["n"]), f"{r['pi']:.3f}", f"{r['pi_star']:.3f}", f"{r['kelly']:.3f}",
                      f"{d[182]['ev']:.0f}", f"{r['ev12']:.0f}±{d[365]['se']:.0f}", f"{r['ev24']:.0f}",
                      f"{d[365]['median']:.0f}", f"{d[365]['p_net_pos']:.2f}", f"{100 * r['lost_fraction12']:.0f} %",
                      f"{r['p_total_loss12']:.2f}", f"{r['capital_p95']:.0f}",
                      "—" if r["roc12"] is None else f"{r['roc12']:.2f}", f"{r['growth12']:.3f}")
    console.print(f"[bold]{prog.program_id}[/bold] · {label} · bankroll {bankroll:.0f} USD · "
                  f"{'independientes' if independent else 'misma estrategia'}")
    console.print(table)
    roc_min = float(conf["roc_min"]["value"])
    verdicts = {}
    for r in rows:
        sel = select_portfolio([r], roc_min=roc_min, eps_total_loss=float(r["eps"]))
        verdicts[r["name"]] = sel["discarded"][0][1] if sel["discarded"] else ["admisible"]
        if details[r["name"]][365]["accounts_bought"] == 0:
            verdicts[r["name"]].insert(0, f"Kelly: con {bankroll:.0f} USD no cabe ninguna cuenta "
                                          f"(κ·f*·W = {float(conf['profiles'][r['name']]['kappa']) * max(r['kelly'], 0) * bankroll:.0f}"
                                          f" < c = {r['c']:.0f}); hace falta más bankroll o más ventaja")
    best = select_portfolio([r for r in rows if verdicts[r["name"]] == ["admisible"]], roc_min=roc_min)
    for name, why in verdicts.items():
        console.print(f"  {name}: {'; '.join(why)}")
    console.print(f"Elegida (D1-D5): {best['chosen']['name'] if best['chosen'] else 'ninguna → no comprar'}")
    console.print("Expectativa positiva ≠ garantía. Nada de esto autoriza comprar cuentas ni operar en real.")
    if out:
        out.write_text(json.dumps({"label": label, "rows": rows, "horizons": {k: {str(h): v for h, v in d.items()}
                                   for k, d in details.items()}, "selection": best, "verdicts": verdicts},
                                  ensure_ascii=False, indent=1, default=str), encoding="utf-8")

# FUT-J4b · Puente NinjaTrader 8 en Sim101

**Estado:** PARADO en el paso 2, esperando al operador (compilar y activar). 2026-11-28.

## Hecho

1. Copiado `integrations\nt8\TradingLabBridge.cs` a
   `%USERPROFILE%\Documents\NinjaTrader 8\bin\Custom\Strategies\TradingLabBridge.cs`
   (no existía antes; SHA-256 idéntico al del repo). No se movió ni borró nada.
2. Revisión estática del `.cs` antes de compilar: firmas de `SubmitOrderUnmanaged` correctas, `using`
   suficientes, guarda de cuenta Sim/Playback en `State.DataLoaded`. El extractor JSON acepta el
   espacio tras `:` que escribe `json.dumps`.

## Instrucciones al operador

En NinjaTrader: New > NinjaScript Editor > abre TradingLabBridge y pulsa F5 (compilar). Si hay errores,
cópialos aquí. Si compila: abre un gráfico de MNQ, añade la estrategia TradingLabBridge con la cuenta
Sim101, BridgeDir = `E:\tl-fut-s\data\futures\nt8_bridge`, MaxContracts = 1, y actívala.
Responde OK NT8 cuando esté activa.

## Aviso

- **BridgeDir cambia respecto al prompt:** `NT8Bridge` escribe en `<repo del código>/data/futures/nt8_bridge`.
  La prueba de humo se lanza desde `E:\tl-fut-s`, así que el directorio es `E:\tl-fut-s\data\futures\nt8_bridge`,
  no `E:\trading-lab\...`.
- **Mercado cerrado:** hoy es sábado. La estrategia solo sondea el outbox en `OnBarUpdate` en tiempo real
  (con cada tick). Sin ticks no habrá ack. La prueba necesita mercado abierto (CME reabre el domingo a las
  18:00 ET) o una conexión Playback con datos.
- Al enviar entrada a mercado y stop/objetivo a la vez, en Sim101 queda una posición de 1 MNQ con OCO.
  Cerrarla a mano tras la prueba.

## Siguiente

Tras «OK NT8» y el último precio de MNQ:
`.\.venv\Scripts\python.exe scripts\nt8_bridge_smoke.py --account Sim101 --price <precio> --stop-pts 20`

## Prueba de humo

**Fecha y hora:** 2026-11-28 15:26:20 (hora local, UTC-4; 14:26:20 America/New_York). Ejecutada **una sola vez**.

**Comando:**

```powershell
.\.venv\Scripts\python.exe scripts\nt8_bridge_smoke.py --account Sim101 --price 26753.00 --stop-pts 20
```

**Salida literal** (la consola imprimió `¿` como `�` por la página de códigos):

```text
{"risk_ok": true, "reasons": [], "risk_usd": 42.0}
Ack(intent_id='96940eb4-8b3a-453c-ada6-560db29ca243', broker_order_id=None, status='queued_nt8', reasons=())
sin ack: ¿la estrategia TradingLabBridge está activa en Sim101 con ese BridgeDir?
```

- **Intent en cola:** `E:\tl-fut-s\data\futures\nt8_bridge\outbox\96940eb4-8b3a-453c-ada6-560db29ca243.json` (656 bytes, 15:26:20). Campos: `entry_price` 26.753,00; `stop_price` 26.733,00; `target_price` 26.783,00; `qty` 1; `dry_run` true; `nt_account` Sim101.
- **Ack:** ninguno. `inbox` vacía a las 15:27:23 (más de 60 s después del envío). El `.json` sigue en `outbox` y no se ha movido a `.done`: la estrategia no lo ha procesado.
- **Log de NT8:** última entrada 14:39:53, sin actividad posterior. Contiene `Simulation: Primary connection=Connected, Price feed=Connected`, `Automated trading disabled` y `Restoring workspace 'Getting Started (Basic)'`.

**Aviso:** sin ack **no consta ninguna posición abierta**, así que no puedo afirmar que quede 1 MNQ en Sim101. El intent permanece en `outbox`; la NinjaScript no comprueba `exit_by` ni `dry_run`, de modo que si se reanudan los ticks (lunes) puede enviarse a mercado con stop 26.733 y objetivo 26.783 y dejar 1 MNQ en Sim101 con OCO. El operador debe neutralizarlo antes (detener la estrategia o retirar el `.json`) y, si aparece la posición, cerrarla a mano. No se ha borrado ni movido nada.

### Reintento 15:35 (orden del operador)

El operador neutralizó el intent anterior renombrándolo a `.json.stale` y ordenó repetir una sola vez con el precio real del gráfico, 26.753,00.

**Fecha y hora:** 2026-11-28 15:35:43 (local, UTC-4; 14:35:43 America/New_York).

**Comando:**

```powershell
.\.venv\Scripts\python.exe scripts\nt8_bridge_smoke.py --account Sim101 --price 26753.00 --stop-pts 20
```

**Salida literal** (misma página de códigos):

```text
{"risk_ok": true, "reasons": [], "risk_usd": 42.0}
Ack(intent_id='0d1b3cd0-96e6-4067-9280-471e2edf3abe', broker_order_id=None, status='queued_nt8', reasons=())
sin ack: ¿la estrategia TradingLabBridge está activa en Sim101 con ese BridgeDir?
```

- **Intent en cola:** `E:\tl-fut-s\data\futures\nt8_bridge\outbox\0d1b3cd0-96e6-4067-9280-471e2edf3abe.json` (656 bytes, 15:35:43). Mismos campos: entrada 26.753,00; stop 26.733,00; objetivo 26.783,00; `qty` 1; `dry_run` true.
- **Ack:** ninguno. `inbox` vacía a las 15:36:46. El `.json` sigue en `outbox` sin mover a `.done`.
- **Log de NT8** (15:33:53 y 15:34:00, antes del envío): `Strategy 'TradingLabBridge': Error on calling 'OnStateChange' method: TradingLabBridge solo funciona en cuentas Sim o Playback (cuenta: DEMO10109793)`.

**Causa confirmada:** la estrategia está asociada a la cuenta `DEMO10109793`, no a Sim101. Su guarda la rechaza en `State.DataLoaded`; la estrategia no arranca y por eso no sondea el outbox ni escribe ack. El puente funciona como se diseñó; no se toca código.

**Aviso:** el intent `0d1b3cd0-96e6-4067-9280-471e2edf3abe.json` sigue pendiente. Si se cambia la cuenta a Sim101 sin retirarlo, se enviará a mercado en el primer tick (stop 26.733, objetivo 26.783, 1 MNQ con OCO). Hay que neutralizarlo antes. No consta posición abierta.

**Siguiente:** el operador selecciona **Sim101** (o una cuenta Playback) en los parámetros de la estrategia, neutraliza el intent pendiente y avisa; entonces se repite **una** vez con un precio nuevo.

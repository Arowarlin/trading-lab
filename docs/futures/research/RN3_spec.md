# FUT-RN-3 · Continuación tras romper un número redondo (xx00) en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace** de esta regla. Prueba única aprobada por el
operador («prueba», 2026-11-29). Si pasa, se escribe el Pine para TradingView con estas reglas exactas; si no, se cierra
la familia de niveles redondos.

## 0. Contexto y sesgos declarados

- **FUT-RN-1** (rebote en 20/80) y **FUT-RN-2** (Okala v4 completa) están **rechazadas** sobre estos mismos datos. En
  FUT-RN-1, el rebote en 00/50 (informativo) también perdía.
- Esta prueba se decide **después** de esos rechazos. La regla no sale de los datos, sino de un mecanismo publicado
  antes: Osler (2000, 2003) describe cómo los stops se acumulan justo detrás de los números redondos y cómo, al
  romperlos, empujan el precio en la misma dirección. Aun así, cuenta con su propio +1.
- **Contaminación:** parcial (mismo NQ minado en la ventana de la mañana; FUT-RN-1 y FUT-RN-2 ya leídos).

## 1. Datos

Los de FUT-RN-1: `US100_M1.parquet` (sha256 `51ab0971…`), velas de 3 min, 2010-06-07 → 2023-12-31, OOS-2 sin leer,
y las mismas exclusiones D-1 y D-3.

## 4. Regla

1. **Velas, ATR, stop y ventana:** los de FUT-RN-1 (`RN_spec.md §4.1-4.3 y 4.6`).
   - `sl = clamp(round_¼(0,8·ATR10), 15, 45)`;
   - señales en velas que empiezan entre las 9:30 y las 11:57 NY.
2. **Niveles:** prueba = `L = 100·k` (xx00). Placebo = `L = 100·k + 35` (xx35; la misma densidad: uno por centena).
   Informativo: `100·k + 50`.
3. **Ruptura alcista** en una vela (`o, h, l, c`, rango `r`):
   - vela alcista con cuerpo ≥ 50 % del rango: `c − o ≥ 0,5·r`;
   - hay un nivel L con `o < L < c` (si cruza varios, el más cercano a la apertura).
   **Ruptura bajista:** simétrica (`o − c ≥ 0,5·r` y `c < L < o`).
4. **Entrada, salidas, costes y una posición a la vez:** exactamente los de FUT-RN-1 (`RN_spec.md §4.7-4.10`).
   - entrada en la apertura de la vela siguiente, a favor de la ruptura;
   - stop a `sl`; objetivo a `1,5·sl` (atravesado en 1 tick); salida por tiempo a las 60 velas;
   - costes de MNQ en TopstepX + 1 tick por lado.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| Criterio | Regla | Si falla |
|---|---|---|
| (a) | media de `R_net` en xx00 > 0 con t HAC ≥ 1,645 | **rechazada** |
| (b) | `(media xx00 − media xx35) / √(EE₁² + EE₂²) ≥ 1,645` | **rechazada: no supera al placebo** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y en 2017-2023 | **inconclusa** |

- **Informativos, no deciden:** los niveles xx50, el estrés de 4 ticks y la MDE.
- **Potencia:** n mínimo 890 operaciones (σ de 1,2 R, MDE de 0,10 R), como FUT-RN-1. Por debajo, el veredicto es
  «sin potencia».
- **Si pasa (a)-(d):** queda como candidata. Se escribe el Pine con estas reglas para forward (paper) y, con otra
  autorización, una sola lectura del OOS-2.
- **No se repite** con otros niveles, cuerpos, stops ni ventanas.

## 9. Código

`src/tradinglab/futures/round_breaks.py` (reutiliza `round_levels` sin modificarlo; está congelado en FUT-RN-1/2),
`tests/test_futures_round_breaks.py`, `scripts/futures_rn3_count.py` y `scripts/futures_rn3_eval.py`.

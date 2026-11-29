# FUT-MM-1 · Modelo «market maker» + OTE de MBB (Omar) en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. El operador pidió verificar y probar la estrategia
(«verificar y testear esta estrategia», 2026-11-29). **No se registra:** el conteo sin desenlaces dio 192 setups en 13,5 años (unos 14 al año), por
debajo del n mínimo de 540. No se lee y no suma al DSR. Queda escrita por si algún día se junta con otros mercados (ES,
GC), como recomienda el propio autor («considera más mercados»).

## 0. Contexto, afirmaciones y sesgos

- **Afirmaciones del vídeo:** «30 millones en financiación y 1,1 millones en pagos entre sus alumnos». La financiación de
  una prop firm es el tamaño nominal de las cuentas, no capital entregado; la cifra de pagos no dice cuántos alumnos
  perdieron. No son pruebas de ventaja.
- **El autor dice que el modelo no es mecánico** («quien diga que es totalmente mecánico miente»): lo opera en forex y
  swing, con sesgo semanal discrecional. Aquí se prueba **una mecanización fija para NQ intradía**. Si falla, falla esta
  versión, no necesariamente su discreción.
- **Contaminación:** el NQ 2010-2023 ya se usó en FUT-RN-1/2/3 y en Research B (prueba decidida tras 3 rechazos).

## 1. Datos

`US100_M1.parquet` (NQ continuo, sha256 `51ab0971…`), 2010-06-07 → 2023-12-31, OOS-2 sin leer; sesiones válidas D-1 y
D-3 (`round_levels.valid_sessions`). Día de negociación CME de 18:00 a 17:00 NY.

## 4. Regla

1. **Niveles clave:** máximo (PDH) y mínimo (PDL) del día de negociación anterior.
2. **Sesgo predeterminado:** cierre de ayer frente a la media simple de los 20 últimos cierres diarios. Por debajo →
   solo cortos (se busca el barrido del PDH); por encima → solo largos (PDL). Igual → no se opera.
3. **Barrido:** la primera vela de 15 min del día que supera el PDH (cortos) debe empezar entre las 2:00 y las 11:29 NY;
   si el primer cruce fue antes de las 2:00, no hay operación ese día.
4. **Extremo y MSS:** el extremo H es el máximo desde el barrido (se actualiza con cada máximo nuevo). Referencia: el
   mínimo de las 4 velas de 15 min anteriores a la vela de H. Hay MSS cuando una vela posterior a la de H cierra por
   debajo de la referencia, es bajista y su cuerpo es ≥ 50 % de su rango. Debe empezar entre las 8:00 y las 11:29;
   si el primer MSS es anterior a las 8:00, no se opera. Largos: simétrico con el PDL.
5. **OTE:** tramo de H (nivel 1) al mínimo desde la vela de H (nivel 0). Venta límite en el 0,62; stop en el 0,90;
   objetivo en el 0 (atravesado 1 tick). Mientras no se llene, el nivel 0 baja con cada mínimo nuevo y la orden se
   recalcula (se usa el nivel del minuto anterior). La orden solo está activa si 0,28 · tramo ≥ 10 puntos. Validez:
   hasta el minuto de las 11:59. Relleno en el precio límite o mejor si el minuto abre más allá; si el riesgo resultante
   es < 5 puntos, no se opera.
6. **Gestión:** cuando una vela de 15 min cierra más allá del nivel 0,2, el stop pasa a la entrada. Salida por tiempo al
   cierre de las 15:55. Ejecución minuto a minuto con `m1_exec` (gana el stop si un minuto toca ambos).
7. **Costes:** MNQ, 0,61 USD por lado más 1 tick de deslizamiento por lado. R = PnL / riesgo inicial.
8. Una operación por día como máximo.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| | Regla | Si falla |
|---|---|---|
| (a) | media R > 0 con t HAC (5 retardos) ≥ 1,645 | **rechazada** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y 2017-2023 | **inconclusa** |

- **Potencia:** n mínimo de 540 operaciones (σ de 1,4 R, MDE de 0,15 R). Por debajo: «sin potencia».
- **Informativos:** largos frente a cortos, 4 ticks, tasa de llenado y Bonferroni de la tanda.
- **No se repite** con otros niveles, fibs, ventanas ni sesgos. Si pasa: Pine en papel y, con otra autorización, una
  lectura del OOS-2.

## 9. Código

`src/tradinglab/futures/mbb_ote.py` y `m1_exec.py`, `tests/test_futures_cf.py`, `scripts/futures_cf_count.py` y
`scripts/futures_cf_eval.py`.

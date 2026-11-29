# FUT-VA-1 · Subasta fallida fuera del área de valor y vuelta al POC (modelo 2 de Fabio Valentini) en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. Prueba pedida por el operador («analiza bien esta
también»). Es una de las 4 pruebas registradas de la tanda «Chart Fanatics»: FUT-ST-1, FUT-VW-1, FUT-VA-1 y FUT-FP-1 (FUT-MM-1 no se registró por falta de potencia). Bonferroni informativo con K = 4: t ≥ 2,2414.

## 0. Contexto, afirmaciones y sesgos

- **Afirmaciones del vídeo:** top 3 de la Robbins World Cup con más del 500 % en 12 meses. Es un concurso con dinero
  real auditado, mejor prueba que los pagos de una prop firm. Pero un concurso de un año premia a los extremos (mucho
  apalancamiento entre miles de participantes), y su ventaja declarada es el **order flow**: burbujas de órdenes grandes
  con filtro de 20-40 contratos, CVD y delta por nivel. No tenemos esos datos (Sin datos: ticks con lado agresor).
- **Tiene dos modelos.**
  - **Modelo 1, tendencia en Nueva York:** su gatillo es la agresión del order flow, así que no se puede probar sin
    ticks. Su esqueleto de precio, la ruptura del rango de apertura, ya estaba en Research B (RB-01, sin probar).
  - **Modelo 2, reversión:** sí se puede mecanizar con velas, y es el que se prueba. Usa el perfil del día anterior,
    como él mismo propone para simplificar, en Londres, que es donde él lo usa. Lo que se mide es su esqueleto: fuera
    del valor, vuelta dentro y objetivo en el POC (parecido a la «regla del 80 %» de Market Profile).
- **Contaminación:** el NQ ya está minado. El perfil de volumen se aproxima repartiendo el volumen de cada minuto entre
  los ticks de su rango.

## 1. Datos

Los de FUT-MM-1 (`US100_M1.parquet`, sha256 `51ab0971…`, 2010-06 → 2023-12, OOS-2 sin leer, sesiones D-1 y D-3).

## 4. Regla

1. **Perfil:** sesión regular del día de negociación anterior (minutos de 9:30 a 15:59, al menos 300 minutos). El volumen
   de cada minuto se reparte por igual entre los ticks de 0,25 de su rango. POC = tick con más volumen (si hay empate, el
   más bajo). Área de valor del 70 %: se amplía tick a tick desde el POC hacia el lado con más volumen (si hay empate,
   hacia arriba). VAL y VAH son sus extremos.
2. **Escapada y fallo:** velas de 5 min del día desde las 18:00. Hay escapada cuando una vela cierra por encima del VAH,
   y el extremo de la escapada es el máximo desde esa vela. Hay subasta fallida cuando una vela posterior cierra por
   debajo del VAH. La señal solo vale si esa vela empieza entre las 3:00 y las 8:59 NY. Por abajo, simétrico con el VAL.
3. **Entrada** a mercado en la apertura del minuto siguiente, a favor de la vuelta.
   - **Stop:** 1 tick por dentro del extremo de la escapada (el «truco» del autor contra el deslizamiento).
   - **Objetivo:** el POC (atravesado 1 tick).
   - **Filtros:** se exige riesgo ≥ 5 puntos y distancia al POC ≥ 1 · riesgo.
   - **Punto de equilibrio:** al tocar +1 R.
   - **Salida por tiempo:** al cierre del minuto de las 9:24 (el autor no usa la reversión en la apertura de NY).
4. **Gestión:** una posición a la vez y como máximo 3 entradas por día. Ejecución minuto a minuto con `m1_exec`.
5. **Costes:** MNQ, 0,61 USD por lado más 1 tick de deslizamiento por lado.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| | Regla | Si falla |
|---|---|---|
| (a) | media R > 0 con t HAC ≥ 1,645 | **rechazada** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y 2017-2023 | **inconclusa** |

- **Potencia:** n mínimo de 750 operaciones (σ de 1,1 R, MDE de 0,10 R).
- **Informativos:** largos frente a cortos, 4 ticks y Bonferroni de la tanda.
- **No se repite** con otras ventanas, perfiles ni porcentajes de valor.

## 9. Código

`src/tradinglab/futures/value_area_reversion.py` y `m1_exec.py`, `tests/test_futures_cf.py`,
`scripts/futures_cf_count.py` y `scripts/futures_cf_eval.py`.

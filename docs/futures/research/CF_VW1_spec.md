# FUT-VW-1 · Retroceso al VWAP a favor de la tendencia (método de Matías, sin Bookmap) en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. Prueba pedida por el operador («y esta
estrategia»). Es una de las 4 pruebas registradas de la tanda «Chart Fanatics»: FUT-ST-1, FUT-VW-1, FUT-VA-1 y FUT-FP-1 (FUT-MM-1 no se registró por falta de potencia). Bonferroni informativo con K = 4: t ≥ 2,2414.

## 0. Contexto, afirmaciones y sesgos

- **Afirmaciones del vídeo:** «casi 500.000 USD en pagos» y «vetado en 5 prop firms». Lo presenta el dueño de una prop
  firm que vende sus retos. Las cifras se multiplican por 10 porque copia en 10 cuentas. Un día en directo (+8.400 USD
  en 10 cuentas, 3 operaciones) es una anécdota, no una muestra.
- **Su ventaja declarada es él mismo más el mapa de calor de Bookmap**: liquidez del libro y órdenes agresivas grandes.
  No tenemos esos datos (Sin datos: L2/MBO). Se prueba **solo la parte de gráfico** que él mismo describe: tendencia del
  día según el VWAP, entrada en el retroceso al VWAP con mecha, objetivo 2:1 (lo que recomienda a los nuevos), máximo
  3 operaciones al día.
- **Contaminación:** el NQ ya está minado. Research B listó el «VWAP reclaim» (RB-03) pero no lo probó.

## 1. Datos

Los de FUT-MM-1 (`US100_M1.parquet`, sha256 `51ab0971…`, 2010-06 → 2023-12, OOS-2 sin leer, sesiones D-1 y D-3).
El VWAP usa el volumen de cada minuto y el precio típico, anclado a las 18:00 (inicio del día CME).

## 4. Regla

1. **Velas de 5 min completas**, alineadas al reloj de NY. VWAP de cada vela = VWAP del último minuto de la vela.
2. **Tendencia:** las 24 velas anteriores (2 h seguidas, sin huecos) cerraron todas por encima del VWAP (largos) o
   todas por debajo (cortos).
3. **Señal larga:** la vela toca el VWAP (mínimo ≤ VWAP), cierra por encima y su mecha inferior es ≥ 50 % de su rango.
   La corta es simétrica. Ventana: velas que empiezan entre las 3:00 y las 11:29 NY (Londres y apertura de NY).
4. **Entrada** a mercado en la apertura del minuto siguiente a la vela.
   - **Stop:** el adaptativo de FUT-RN-1, `clamp(round_¼(0,8 · ATR10 de 10 min), 15, 45)` puntos. Equivale a sus 20
     puntos en el NQ actual.
   - **Objetivo:** 2 · stop.
   - **Punto de equilibrio:** al tocar +1 · stop.
   - **Salida por tiempo:** 15:55.
5. **Gestión:** una posición a la vez y como máximo 3 entradas por día. Ejecución minuto a minuto con `m1_exec`.
6. **Costes:** MNQ, 0,61 USD por lado más 1 tick de deslizamiento por lado.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| | Regla | Si falla |
|---|---|---|
| (a) | media R > 0 con t HAC ≥ 1,645 | **rechazada** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y 2017-2023 | **inconclusa** |

- **Potencia:** n mínimo de 1.000 operaciones (σ de 1,3 R, MDE de 0,102 R). Se fijó tras el conteo sin desenlaces
  (1.142 señales) y antes de cualquier lectura.
- **Informativos:** largos frente a cortos, 4 ticks y Bonferroni de la tanda.
- **No se repite** con otras ventanas, mechas ni objetivos.

## 9. Código

`src/tradinglab/futures/vwap_pullback.py` y `m1_exec.py`, `tests/test_futures_cf.py`, `scripts/futures_cf_count.py`
y `scripts/futures_cf_eval.py`.

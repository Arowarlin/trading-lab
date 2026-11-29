# FUT-FP-1 · «Fair price theory»: vuelta a la apertura de las 9:30 en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. Prueba pedida por el operador («analiza cada una
de estas estrategias»). Es una de las 4 pruebas registradas de la tanda «Chart Fanatics»: FUT-ST-1, FUT-VW-1, FUT-VA-1 y
FUT-FP-1 (FUT-MM-1 no se registró por falta de potencia). Bonferroni informativo con K = 4: t ≥ 2,2414.

## 0. Contexto, afirmaciones y sesgos

- **Afirmaciones del vídeo:** más de 250.000 USD en pagos repartidos entre varias prop firms (capturas de Topstep,
  Lucid, Tradeify y MFFU). No dice cuánto gastó en evaluaciones.
- **Su gestión de riesgo es la de la cuenta:** R:R de 1,5, que es el cociente objetivo / pérdida máxima de una
  evaluación (3.000 / 2.000). Como máximo 2 operaciones al día. Coloca la orden y se va.
- **Contaminación:** el NQ ya está minado alrededor de la apertura (Research B, FUT-RN-1/2/3). La «reversión del hueco
  de apertura» (RB-08) es otra cosa: compara con el cierre de ayer, no con el precio de las 9:30.

## 1. Datos

Los de FUT-MM-1 (`US100_M1.parquet`, sha256 `51ab0971…`, 2010-06 → 2023-12, OOS-2 sin leer, sesiones D-1 y D-3).

## 4. Regla

1. **Nivel justo:** apertura del minuto de las 9:30 NY (`ref`). El día se descarta si no hay minuto de las 9:30.
2. **Extremo local:** el mínimo (o máximo) desde las 9:30. Cada minuto que marca un mínimo nuevo pone a cero la racha
   alcista.
3. **Señal larga:** 3 velas de 1 min seguidas, alcistas y con cuerpo ≥ 50 % del rango, sin mínimo nuevo, con el cierre
   de la tercera por debajo de `ref`. La corta es simétrica, con máximos y por encima de `ref`. Tras una señal, la racha
   vuelve a cero.
4. **Entrada** a mercado en la apertura del minuto siguiente. Solo entradas entre las 9:33 y las 10:59.
   - **Objetivo:** entrada + 0,9 · (ref − entrada), es decir, por debajo del nivel, como hace el autor.
   - **Riesgo:** objetivo / 1,5 (R:R de 1,5), con stop = entrada − riesgo. Se exige un riesgo ≥ 5 puntos.
   - **Sin punto de equilibrio.** Salida por tiempo a las 15:55.
5. **Gestión:** una posición a la vez y como máximo 2 entradas por día. Ejecución minuto a minuto con `m1_exec`.
6. **Costes:** MNQ, 0,61 USD por lado más 1 tick de deslizamiento por lado.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| | Regla | Si falla |
|---|---|---|
| (a) | media R > 0 con t HAC ≥ 1,645 | **rechazada** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y 2017-2023 | **inconclusa** |

- **Potencia:** n mínimo de 800 operaciones (σ de 1,2 R, MDE de 0,105 R). Se fijó tras el conteo sin desenlaces
  (934 señales con un máximo de 2 al día) y antes de cualquier lectura.
- **Informativos:** largos frente a cortos, 4 ticks y Bonferroni de la tanda.
- **No se repite** con otras velas, objetivos ni ventanas.

## 9. Código

`src/tradinglab/futures/fair_price.py` y `m1_exec.py`, `tests/test_futures_cf.py`, `scripts/futures_cf_count.py` y
`scripts/futures_cf_eval.py`.

# FUT-RN-1 · ¿Reaccionan los niveles 20/80 del NQ mejor que niveles al azar? · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. Prueba única, aprobada por el operador
(«SI», 2026-11-29) a la propuesta «comprobar si los niveles 20/80 dan más reacciones que niveles al azar».
**Origen:** el núcleo de la estrategia «80/20 · Modelo Okala» (`integrations/tradingview/`).

## 0. Qué se prueba y qué no

- **Se prueba la premisa:** la reacción en un nivel xx20/xx80 (la regla `f_findLevel` de la estrategia) tiene
  expectativa neta positiva y supera a la misma regla en niveles de control xx35/xx65.
- **No se prueba la estrategia completa:** horquillas, patrón H, secciones transversales, grados, imanes y
  salidas parciales. Si la premisa no se sostiene, lo demás no tiene en qué apoyarse. Si se sostiene, la
  estrategia completa es otra prueba.

## 1. Mecanismo

Las órdenes límite y los objetivos de beneficio se agrupan alrededor de los números redondos (Osler, divisas;
«por verificar» en NQ). Los niveles 20/80 quedarían justo antes de los 00 y en los cuartos de la centena.
**Contra:** la regla viene de un vídeo, y los niveles 20/80 no tienen respaldo publicado propio.

## 2. Datos y partición

- `E:\trading-lab\data\cache\databento\US100_M1.parquet`: NQ continuo de Databento, velas de 1 min, sin ajustar,
  sin `instrument_id`. SHA-256 `51ab097106fa72c9…`, en `docs/futures/evidencia/manifest_futuros.jsonl`.
- **Muestra:** 2010-06-07 → 2023-12-31. **OOS-2 sellado:** ≥ 2024-01-01. No se lee ninguna fila del OOS-2.
- **Sin rolls exactos** (no hay `instrument_id`). El salto del roll ocurre fuera de la ventana de la mañana. Se
  acepta y se declara.

## 3. Contaminación

- **Parcial.** El EA `us100-ftmo1` y NASDAQ_EDGE minaron este mismo NQ en la ventana de la mañana (ORB, VWAP,
  barridos, FVG), pero **no** con niveles de números redondos.
- `lab.db` no tiene pruebas de niveles 20/80.

## 4. Regla (fija; los valores son los de la estrategia por defecto)

1. **Velas de 3 minutos** agregadas desde M1, en bloques que empiezan en minutos múltiplos de 3 contados desde
   las 00:00 NY. Una vela a la que le falte un minuto no se forma.
2. **ATR:** ATR(14) de Wilder sobre velas de 10 min (bloques desde las 00:00 NY). Cada vela de 3 min usa el ATR de
   la última vela de 10 min terminada antes de su inicio.
3. **Distancias:** `sl = min(45, max(15, redondeo_al_cuarto(0,8·ATR)))` puntos; `pierce = max(5, 0,25·sl)`;
   tolerancia de toque = 3 puntos.
4. **Niveles:** `L = 100·k + d`. Prueba: `d ∈ {20, 80}`. Control (placebo): `d ∈ {35, 65}`. Informativo:
   `d ∈ {0, 50}`.
5. **Señal larga** en una vela de 3 min (`o, h, l, c`, rango `r`), con algún nivel L de la centena del mínimo o de
   las vecinas:
   - `l ≤ L + 3` y `l ≥ L − pierce`;
   - `o > L` y `c > L`;
   - `c − l ≥ 0,5·r`.
   **Señal corta:** simétrica sobre el máximo. Si en la misma vela salen las dos, gana la larga.
6. **Ventana:** velas que empiezan entre las 9:30 y las 11:57 NY (sesión 9:30-12:00).
7. **Entrada:** apertura de la vela siguiente. Stop = entrada ∓ sl; objetivo = entrada ± 1,5·sl (el TP1 de la
   estrategia, como salida única).
8. **Salida:**
   - stop, con hueco a la apertura si es peor;
   - objetivo, solo si el precio lo atraviesa en 1 tick;
   - si la misma vela toca los dos, gana el stop;
   - si no hay ninguno, al cierre de la vela 60 (`maxBars`).
9. **Una posición a la vez.** Las señales con una posición abierta se ignoran.
10. **Costes MNQ** (2 USD/punto): 0,61 USD por lado todo incluido en TopstepX (OP-7) + 1 tick (0,50 USD) por lado.
    `R_net = (dir·(salida − entrada)·2 − 2·(0,61 + 0,50)) / (sl·2)`.
11. **Exclusiones:** sesiones con algún minuto ausente entre las 9:30 y las 14:59 (D-1), y festivos y cierres
    anticipados del calendario CME (D-3).

## 5. Estadístico y criterios (K = 1, unilateral, α = 0,05 → t crítico 1,645)

| Criterio | Regla | Si falla |
|---|---|---|
| (a) | media de `R_net` en 20/80 > 0 con t HAC (Newey-West, 5 retardos) ≥ 1,645 | **rechazada** |
| (b) | `(media 20/80 − media 35/65) / √(EE₁² + EE₂²) ≥ 1,645` (EE HAC) | **rechazada: no supera al placebo** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-06-07 → 2016-12-31 y en 2017-01-01 → 2023-12-31 | **inconclusa** |

- **Informativo, no decide:** los niveles 00/50; la MDE con el σ observado; y el estrés de 4 ticks.
- **Potencia:** con σ supuesta de 1,2 R, la MDE de 0,10 R pide `n ≥ (2,4865·1,2/0,10)² = 890` operaciones en
  20/80. Si la evaluación tiene menos, el veredicto es «sin potencia», no «rechazada».
- **Si pasa (a)-(d):** la premisa queda como candidata. Siguen la estrategia completa en forward (DEMO) y una sola
  lectura del OOS-2 con otra autorización.
- **No se repite** con otros niveles, stops ni ventanas. Una variante es otra prueba, con su +1.

## 9. Código

- `src/tradinglab/futures/round_levels.py`, tests sintéticos en `tests/test_futures_round_levels.py`.
- `scripts/futures_rn_count.py` (conteo sin desenlaces) y `scripts/futures_rn_eval.py` (lectura única con
  `prereg`).

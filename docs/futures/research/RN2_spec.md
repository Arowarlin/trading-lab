# FUT-RN-2 · Estrategia 80/20 Okala v4 COMPLETA en NQ 2010-2023 · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace** de esta regla. Prueba única, elegida por el
operador («opción 1»: probar la estrategia completa una vez en 13 años, +1 al DSR).
**Código fuente de la regla:** `integrations/tradingview/Estrategia_8020_Okala_v4.pine`, con sus valores por
defecto y sin cambiar ninguno.

## 0. Contexto y sesgos declarados

- **FUT-RN-1** (el núcleo: reacción en 20/80, salida única a 1,5 R) está **rechazada** sobre estos mismos datos:
  −0,089 R, t −6,61. Esta prueba es una **variante** de la misma familia de ideas, decidida después de ese
  rechazo, y cuenta con su propio +1.
- **Motivo:** el operador vio en TradingView +5.995 USD y PF 1,91 en 114 operaciones de las últimas semanas
  (octubre-noviembre de 2026). Esas semanas caen fuera de esta muestra (dentro del OOS-2 sellado y del forward), así
  que no la contaminan. Pero la decisión de probar viene de un resultado favorable: hay riesgo de selección.
- **Contaminación de los datos:** parcial (mismo NQ minado por el EA en la ventana de la mañana; FUT-RN-1 ya leído).

## 1. Datos

- `US100_M1.parquet` (sha256 `51ab0971…`, manifiesto FUT-B3), velas de 3 min agregadas desde M1, **todas las horas**
  (el ATR, los imanes y las horquillas usan las velas anteriores aunque sean de la noche).
- **Muestra:** 2010-06-07 → 2023-12-31; el OOS-2 no se lee. **Valor del punto:** MNQ, 2 USD.
- **Exclusiones:** las sesiones de FUT-RN-1 (D-1, D-3). En una sesión excluida no se abren operaciones.

## 4. Regla (la v4 con sus valores por defecto)

1. **Ventana de entradas:** velas que empiezan entre las 9:30 y las 11:57 NY. La vela que empieza a las 10:00 está
   bloqueada (ventana de noticias 09:58-10:03 de la v4; la de 08:28-08:35 cae fuera de la sesión).
2. **Distancias:** ATR(14) de 10 min de la última vela de 10 min terminada (`atr10`).
   - `sl = clamp(round_¼(0,8·atr10), 15, 45)`;
   - TP1 = 1,5·sl; TP2 = 3·sl; TP3 = el imán más cercano más allá de TP2 y como mucho a 8·sl; sin imán, 5·sl;
   - `pierce = max(5, 0,25·sl)`; tolerancia 3; `atr` = ATR(14) de Wilder de las velas de 3 min.
3. **Nivel (f_findLevel):** la regla de FUT-RN-1 con los niveles 20/80 (sin 00/50).
4. **Imanes:**
   - **reparación:** vela bajista con `high − open ≤ 0,25` y cuerpo ≥ 0,3·atr → imán en `open`, tipo 1; alcista
     simétrica, tipo −1;
   - **cruce:** dos velas fuertes seguidas del mismo color (cuerpo ≥ 0,8·atr), con `|open − close[1]| ≤ 1` → imán
     en `close[1]`, tipo ±2;
   - como mucho 40, se descarta el más antiguo;
   - un imán de reparación desaparece cuando el precio lo toca;
   - un cruce alcista, a partir de 2 velas después, se toca con `low ≤ lvl + 3`. Si además `low ≥ lvl − pierce`
     y `close > lvl`, da la señal `crossL`. Se borra igual;
   - los imanes se procesan del más nuevo al más antiguo, antes de añadir los de la vela.
5. **Horquilla (long):**
   - la vela anterior tiene mecha inferior ≥ 50 % del rango y cuerpo ≤ 35 %;
   - `max(high[1..6]) − low[1] ≥ 50`;
   - `low[1] ≤ low ≤ low[1] + 3`, `high > high[1]` y vela alcista.
   Short simétrico.
6. **Patrón H (long):**
   - hace entre 1 y 8 velas hubo un rechazo bajista: rango > 0,5·atr y mecha inferior ≥ 50 % del rango;
   - el mínimo actual es mayor que el de esa vela;
   - vela alcista.
   Short simétrico.
7. **Confluencias (long), en la vela de la señal:**
   - nivel +1;
   - `crossL` +1, y +1 si no hay nivel y el cruce está a ≤ 3 de un 20/80;
   - horquilla +1, y +1 si no hay nivel y `low[1]` está a ≤ 3 + pierce de un 20/80;
   - H +1;
   - **el imán de reparación como objetivo NO suma (v4).**
   Se entra si `confluencias ≥ 2` y hay nivel (o un cruce u horquilla sobre un nivel). Grado: A+ si ≥ 3; B si 2.
   La larga tiene prioridad sobre la corta en la misma vela.
8. **Tamaño:** `n = min(20, ⌊riesgo/(sl·2)⌋)` MNQ, con riesgo 500 USD (A+) o 425 USD (B).
   - Reparto (`f_split`): `q1 = n − ⌊n/2⌋`, `r = n − q1`, `q2 = ⌊r/2⌋` si r ≥ 2 (si no, 0), `q3 = r − q2`.
   - Objetivo final: TP3 si q3 > 0; TP2 si solo hay q2; TP1 si solo hay q1.
9. **Órdenes:**
   - **entrada a mercado** en la apertura de la vela siguiente a la señal;
   - stop y objetivos se fijan desde el **cierre de la vela de la señal** (como en la v4);
   - **después de llenarse TP1:** el stop del resto pasa al precio de la señal (BE);
   - **después de TP2:** el stop del corredor sube a TP1;
   - el cambio vale desde la vela siguiente;
   - **salida por tiempo:** si a las 60 velas de la señal sigue abierta, se cierra a mercado en la apertura de la
     siguiente.
10. **Protección:**
    - no se abren operaciones si la P&L del día (NY) es ≤ −1.000 USD, o tras 3 operaciones cerradas en stop
      completo antes de TP1;
    - una posición a la vez;
    - 3 velas mínimas entre señales del mismo lado;
    - 15 velas sin abrir del mismo lado tras un stop completo.
11. **Llenados (convención del laboratorio, más prudente que el emulador de TradingView):**
    - un objetivo solo se llena si el precio lo **atraviesa** en 1 tick;
    - si una vela toca el stop vigente, el stop gana a cualquier objetivo de esa vela;
    - el stop se llena al precio del stop, o en la apertura si hay hueco.
12. **Costes:** 0,61 USD por contrato y lado, todo incluido en TopstepX. Deslizamiento de 1 tick (0,50 USD) en la
    entrada, en los stops y en las salidas por tiempo; las órdenes límite no tienen deslizamiento.
13. **R de una operación** = P&L neta / (n·sl·2).

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| Criterio | Regla | Si falla |
|---|---|---|
| (a) | media de R por operación > 0 con t HAC (Newey-West, 5 retardos) ≥ 1,645 | **rechazada** |
| (b) | media con 2 ticks de deslizamiento > 0 | **rechazada por costes** |
| (c) | mismo signo en 2010-06-07 → 2016-12-31 y en 2017-01-01 → 2023-12-31 | **inconclusa** |

- **Informativos, no deciden:**
  - P&L en USD, factor de beneficio, acierto y máximo drawdown;
  - operaciones por año;
  - resultado por grado;
  - MDE con el σ observado.
- **Potencia:** σ supuesta de 1,3 R → n mínimo `(2,4865·1,3/0,10)² = 1.045` operaciones. Por debajo, el veredicto es
  «sin potencia».
- **Si pasa:** queda como candidata. Sigue el forward sin cambios (paper) y una sola lectura del OOS-2 con otra
  autorización.
- **No se repite** con otros parámetros: los 45 parámetros de la v4 quedan como están.

## 9. Código

`src/tradinglab/futures/okala.py` (port fiel de la v4) y `tests/test_futures_okala.py`.
`scripts/futures_okala_count.py` y `scripts/futures_okala_eval.py`.

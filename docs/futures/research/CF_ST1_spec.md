# FUT-ST-1 · Análisis de etapas de Weinstein (Ted Zack) como filtro de dirección del día en NQ · prerregistro

**Escrito:** 2026-11-29 por Claude, **antes de ver ningún desenlace**. Prueba pedida por el operador («y esta estrategia
también»). Es una de las 4 pruebas registradas de la tanda «Chart Fanatics»: FUT-ST-1, FUT-VW-1, FUT-VA-1 y FUT-FP-1 (FUT-MM-1 no se registró por falta de potencia). Bonferroni informativo con K = 4: t ≥ 2,2414.

## 0. Contexto, afirmaciones y sesgos

- **Afirmaciones del vídeo:** gestiona más de 50 (o 400) millones. Es un marco de inversión a largo plazo (Weinstein,
  1988) para elegir acciones en tendencia. La evidencia académica más cercana, el *time-series momentum* (Moskowitz, Ooi
  y Pedersen, 2012) y el filtro de la media de 10 meses (Faber, 2007), reduce sobre todo las caídas y mejora poco la
  rentabilidad.
- **Topstep no permite dormir con posiciones** (hay que cerrar antes de las 15:10 CT). Así que la versión fiel (aguantar
  semanas) no sirve para la cuenta del operador. Se prueba lo que el invitado afirma que sirve también a los traders
  intradía: que la etapa semanal dice **la dirección más probable del día**.
- **Contaminación:** NQ 2010-2023 ya minado intradía. Las rachas semanales son pocas, así que la potencia efectiva es
  menor que el número de días.

## 1. Datos

Los de FUT-MM-1 (`US100_M1.parquet`, sha256 `51ab0971…`, 2010-06 → 2023-12, OOS-2 sin leer, sesiones D-1 y D-3).
El continuo no está ajustado por roll: los saltos de roll afectan poco a las medias semanales y nada a la operación
intradía.

## 4. Regla

1. **Semanas** de lunes a domingo según el día de negociación. Cierre semanal = cierre del último día de la semana.
2. **Etapa de la semana w:** medias simples de 10, 30 y 40 cierres semanales.
   - **Etapa 2:** cierre > M10 > M30 > M40 y M30 sube respecto a la semana anterior.
   - **Etapa 4:** cierre < M10 < M30 < M40 y M30 baja.
   - **Etapas 1 y 3:** el resto.
3. **Cada día válido de la semana w + 1:** con etapa 2, largo en la apertura del minuto de las 9:30 y salida al cierre del
   minuto de las 15:54. Con etapa 4, corto igual. Con etapas 1 y 3, fuera.
4. **Unidad R:** media del rango de la sesión regular (9:30-15:59) de los 14 días válidos anteriores. No hay stop.
5. **Costes:** MNQ, 0,61 USD por lado más 1 tick de deslizamiento por lado.

## 5. Criterios (K = 1, unilateral, t crítico 1,645)

| | Regla | Si falla |
|---|---|---|
| (a) | media R de los días en posición > 0 con t HAC ≥ 1,645 | **rechazada** |
| (b) | `(media g/ATR en etapa 2 − media en el resto) / √(EE₁² + EE₂²) ≥ 1,645`, con g = cierre 15:55 − apertura 9:30 | **rechazada: la etapa 2 no da días mejores que el resto** |
| (c) | media con 2 ticks por lado > 0 | **rechazada por costes** |
| (d) | mismo signo en 2010-2016 y 2017-2023 | **inconclusa** |

- **Potencia:** n mínimo de 1.400 días en posición (σ de 0,75 R, MDE de 0,05 R).
- **Informativos:** largos frente a cortos, «siempre largo», 4 ticks y Bonferroni de la tanda.
- **No se repite** con otras medias ni horarios.

## 9. Código

`src/tradinglab/futures/stage_analysis.py` y `m1_exec.py`, `tests/test_futures_cf.py`, `scripts/futures_cf_count.py`
y `scripts/futures_cf_eval.py`.

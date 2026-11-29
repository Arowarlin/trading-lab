# Tres estrategias de Matteo Cantie (SQR Capital) para evaluaciones de prop firm · NinjaScript

**Fecha:** 2026-11-29. **Fuente:** entrevista de Chart Fanatics, patrocinada por la prop firm IQ Capital
(transcripción pegada por el operador). **Código:** `integrations/nt8/sqr/*.cs`. Claude no lo ha compilado: lo
compila el operador con F5.

**Estado en TradingLab:**
- **No hay backtest del laboratorio** y no se ha registrado nada.
- El histórico de NQ está contaminado para la lógica de la apertura (FUT-11). **La prueba limpia es el forward**
  en DEMO o en Playback.
- Un backtest en el Strategy Analyzer de NT8 es una «mirada»: no valida nada y, si se ajustan parámetros mirando
  sus resultados, se pierde la prueba.

**Avisos (fijados antes de mirar nada):**
- El autor dice que los parámetros (30 % del ATR, TP 800 / SL 1.500, 3 operaciones) están optimizados en la
  muestra.
- El «fuera de muestra desde 2023» y el 93,6 % de aprobación de su vídeo anterior **no están auditados**.
- El episodio lo paga una prop firm.
- **La geometría sí es la correcta para evaluaciones** (mucho acierto, R:R < 1). Es la que el motor EV premia en
  Topstep (`risk/06_METODO_075.md`). Él mismo dice que la ventaja de mercado es pequeña y que lo que importa es el
  diseño para las reglas.

## 1. Vault Break · `SqrVaultBreak` (NQ/MNQ, 30 min, solo largos)

| Regla | Valor |
|---|---|
| Ruido | apertura a medianoche CT + 0,30 × media de 15 sesiones del ATR(14) diario. Se fija a medianoche y no cambia en el día |
| VWAP | desde medianoche CT (velas de 1 min, precio típico) |
| Entrada | una barra de 30 min **cierra** por encima del ruido **y** del VWAP, con cierre entre las 10:00 y las 14:00 CT → largo en la apertura de la siguiente |
| Repetición | hasta 3 operaciones al día; tras salir, otra si las condiciones siguen cumpliéndose |
| Salida | objetivo 40 puntos (800 USD por NQ), stop 75 puntos (1.500 USD por NQ) o a las 14:30 CT |
| Tamaño | 5 MNQ (el que propone la fuente para la evaluación) |

## 2. Retroceso al VWAP con ADX · `SqrVwapAdxPullback` (NQ/MNQ, 1 min, solo largos)

| Regla | Valor |
|---|---|
| Rango de apertura | 8:30-9:00 CT |
| Armado | una vela de 1 min cierra por encima del máximo del rango |
| Toque | el mínimo de una vela ≤ VWAP (puede ser la misma vela) |
| Entrada | una vela cierra por encima del VWAP con ADX(14) > 20 y ADX ≤ el de la vela anterior → largo en la apertura de la siguiente. Si el ADX sube, se espera |
| Salida | objetivo = máximo de las 5 últimas velas (incluida la de la señal); stop = mínimo de las 20 últimas; o a las 14:55 CT |

## 3. ORB con sesgo nocturno · `SqrOvernightBiasOrb` (NQ/MNQ, 15 min, largos y cortos)

| Regla | Valor |
|---|---|
| Rango nocturno | 23:00 CT del día anterior → 8:30 CT |
| Sesgo | apertura de las 8:30 en el tercio superior del rango → solo largos; inferior → solo cortos; central → no se opera |
| Rango de apertura | la vela de 8:30-8:45 CT |
| Entrada | una vela de 15 min cierra por encima del máximo (largo) o por debajo del mínimo (corto) del rango, con ADX(14) > 20 → entrada en la apertura de la siguiente. Una al día. Si el precio rompe antes por el lado contrario, sigue valiendo |
| Salida | stop = 0,30 × media de 15 sesiones del ATR(14) diario; objetivo = 3 × stop; o a las 14:30 CT |

## 4. Lo que la fuente deja abierto y se fija aquí (antes de mirar)

1. **«Media de 15 sesiones del ATR»:** SMA(15) del ATR(14) diario, como precisa el entrevistador. El periodo de
   14 del ATR es el estándar; la fuente no lo da.
2. **VWAP de la estrategia 2:** también desde medianoche CT, como muestra su gráfico en la estrategia 1.
3. **Estrategia 2:** una operación al día y señales hasta las 14:30 CT. La fuente no lo dice.
4. **«Salida a las 3:55 CT» en la estrategia 2:** a esa hora el NQ ya está fuera de la sesión regular (cierra a las
   15:00 CT). Se toma 14:55 CT (= 15:55 ET), «antes del cierre del mercado», como dice la fuente.
5. **Estrategia 3:** última señal con cierre a las 14:00 CT.
6. **Hora:** todas las horas se convierten a Central (CT) desde la zona horaria configurada en NinjaTrader.
7. **El VWAP en la estrategia 1** se lee con 1 minuto de retraso respecto al cierre de la barra de 30 min (orden de
   proceso de las series en NT8). Es una aproximación menor.
8. **Sin gestión de la fuente fuera de las reglas:** apartar una estrategia en racha mala (Monte Carlo, percentil
   75) es una decisión del operador y no está en el código.

## 5. Uso

1. Los tres `.cs` ya están copiados en `Documentos\NinjaTrader 8\bin\Custom\Strategies\`. En el NinjaScript Editor,
   **F5**. Si hay errores, pégalos (NT8 compila todo junto: un error en estos bloquea también TradingLabBridge
   hasta que se corrija).
   - Lo más probable: `NinjaTrader.Core.Globals.GeneralOptions.TimeZoneInfo`. Si no compila, se cambia por
     `TimeZoneInfo.Local`.
2. **Solo cuentas Sim, Playback o DEMO:** con otra cuenta la estrategia se niega a arrancar.
3. **Forward primero:** gráfico de MNQ, cada estrategia en su temporalidad (30, 1 y 15 min), cuenta DEMO,
   `Quantity` = 5. Es la prueba limpia.
4. **Si quieres ver su histórico en el Strategy Analyzer:**
   - es tu decisión;
   - no cambies parámetros por lo que veas;
   - y apúntalo: es una mirada más.
5. **Siguiente en el laboratorio, si das el visto bueno:** su versión en Python sobre el pool real para el motor EV
   de Topstep (tasa de aprobación, cobro y coste por cuenta). Antes, un prerregistro: NQ solo en forward, o ES con
   las reglas trasladadas.

## 6. Forward · inicio

- **2026-11-29, 12:54 (hora local, UTC-4):** las tres estrategias activadas por el operador en NinjaTrader 8, cuenta
  `DEMO10109793`, MNQ, `Quantity` = 5, parámetros por defecto (los de este documento), sin errores en el log.
- **Regla del forward:** no se cambian parámetros ni se apagan o encienden según los resultados. El primer día con
  entradas posibles es el lunes 2026-11-30.
- **Lectura:** se revisa con un número de operaciones fijado de antemano (mínimo 100 por estrategia), no antes.
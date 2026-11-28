# FUT-RISK-5 · Cartera agresiva de cuentas: *Portfolio-Level Aggressive Positive Expectancy*

**Fecha:** 2026-11-28. **Encargo del operador:** ampliar ORPAE y PFIE para adoptar como filosofía económica
central «maximizar los retiros netos efectivamente recibidos a 6, 12 y 24 meses a nivel de cartera, sin
tomar la supervivencia de cada cuenta como objetivo», demostrándolo matemáticamente y sin tocar el camino
crítico de Research B.

**Estado (2026-11-28, «implementar»):** F0-F8 implementados con sus tests (§4, §5); F4b (tabla V(estado)
para resetear una cuenta viva) pendiente. Uso: `lab propecon fleet --program <id> --synthetic-mu 0.13
--profiles all --bankroll 5000` (o `--pool` con días reales cuando haya ventaja). Prueba de concepto: §6.
Todo es **HIPOTÉTICO**: no hay ninguna estrategia validada (`NO EDGE VALIDATED`). Una expectativa positiva
no es una garantía de beneficio. Nada de esto autoriza comprar cuentas ni operar en real.

---

## 0. Resumen

1. **La filosofía es correcta como objetivo y tiene una condición matemática exacta.** Una cartera de
   cuentas que pierde la mayoría es rentable en esperanza **si y solo si** `π·m > c`: probabilidad de que una
   cuenta llegue a cobrar × lo que cobra esa cuenta en media > lo que cuesta cada cuenta (§2.1). El número
   de cuentas perdidas no entra en la condición; entra en la varianza y en el capital.
2. **No es universal: depende del contrato de la firma.** Con el motor real y la misma ventaja hipotética
   (+0,13 R bruta):
   - **Topstep 50K:** el perfil agresivo (1.000 USD por operación, ~91 % de cuentas perdidas) da un EV a 12
     meses de **+4.547 ± 225 USD con 10 cuentas independientes**, frente a +586 ± 48 del conservador (§6).
   - **MFF Rapid 50K:** ocurre lo contrario. El conservador es el mejor (+3.245 ± 100) y el agresivo
     destruye valor (+168 ± 79, ROC 0,08).
   La agresividad óptima la decide la convexidad del contrato (tarifa baja y recurrente frente a pago
   único, tope por retiro, regla de consistencia y escalado). Por eso debe vivir en PFIE, no en un informe.
3. **Diversificar con la misma estrategia no es diversificar.** Copias escalonadas de la misma estrategia
   tienen correlación de resultados ρ = 0,45-0,91 en los perfiles prudentes. El EV no cambia, pero
   P(neto > 0) cae (MFF conservador, N = 10: 0,72 independientes frente a 0,29 escalonadas). En los
   agresivos ρ ≈ 0-0,2, porque el resultado lo deciden los primeros días.
4. **Hallazgo condicionado (verificar antes de creerlo):** en Topstep, **sin ventaja bruta**, el agresivo
   da +43 a +47 USD por cuenta a 12 meses (20.000 caminos, dos semillas, ≈ 7 EE). Es el valor de opción del
   contrato (el trader pierde como mucho la tarifa). Puede estar inflado: el plan de escalado de la
   financiada de Topstep es `sin_datos` y el motor no limita esos contratos. Además, Sin datos sobre si la
   firma restringe o revisa una operativa de «todo o nada». **No se usa para decidir nada hasta verificarlo.**
5. **Las decisiones se toman con la cota inferior de la ventaja y con criterios de valor, no de
   supervivencia** (§2.7): EV_LCB > 0, crecimiento logarítmico > 0 del bankroll (≤ Kelly), retorno sobre
   capital ≥ umbral, P(pérdida total) ≤ ε del perfil y no estar dominada (Pareto).

---

## 1. Auditoría: qué hacen ya ORPAE, PFIE y el motor (sin repetir nada)

| # | Lo que pide el encargo | Ya existe | Falta |
|---|---|---|---|
| 1 | Carteras de N cuentas | `portfolio.simulate_portfolio` (FUT-O5): k proyectos con el presupuesto repartido, correlación 0 o 1 | tesorería COMÚN (los retiros de una cuenta pagan otra), arranques escalonados, correlación intermedia medida, tope de cuentas por firma, varias firmas a la vez |
| 2 | Tasas de pérdida de cuentas | `evals_lost`, `funded_lost` por camino (A6b) | distribución de cuentas perdidas de la cartera; rejilla de tasas como entrada analítica |
| 3 | Probabilidad de payouts | `p_one_payout_received`, `payouts_received` (A6b) | por cuenta-apuesta (π) y nº de cuentas que cobran K ~ binomial/beta-binomial; tiempo hasta el primer retiro |
| 4 | Riesgo por operación y exposición agregada | `policies.SizingPolicy` (fixed, cushion), topes del programa (A10) | exposición AGREGADA de la flota (contratos × riesgo en el mismo día) y peor día de la cartera |
| 5 | Kelly, Kelly fraccionario, Optimal f | `sizing_diag` (O2): diagnóstico POR OPERACIÓN dentro de una cuenta | Kelly EXTERIOR: la cuenta como apuesta sobre el bankroll (cuántas cuentas a la vez) |
| 6 | Adquisición, resets y reemplazos | `fees.py` (A5), recompra automática si hay caja (A6b); Topstep `reset: 49 verified` | reset en lugar de compra; política de reemplazo explícita; **una cuenta = una apuesta (sin recompra)** → hecho hoy (`max_accounts`) |
| 7 | Probabilidad del primer payout | `p_one_payout_received` por horizonte | tiempo hasta el primer retiro (distribución) |
| 8 | Payouts acumulados recibidos | `received`, horizontes 30/90/180/365 (A6b); 182/365/730 en `allocate` | por cartera y por horizonte 6/12/24 m con la tesorería común |
| 9 | Capital necesario y ruina de cartera | `capital_required_p95`, `p_ruin` por proyecto | por cartera con tesorería común; ruina del bankroll (no de una cuenta) |
| 10 | Continuar, reemplazar o detener | escalera de evidencia (`allocate.ladder_step`), regla `select` (EV 12 m con mediana > 0, ruina ≤ 10 %, P(>0) ≥ 60 %) | reglas de reset, reemplazo y parada del programa; la regla `select` actual exige mediana > 0 y P(>0) ≥ 60 %, que **descarta por construcción las carteras agresivas** aunque creen valor |
| — | PFIE | registro, frescura, compatibilidad, ranking ponderado, alertas (P1-P6); `copier` en `firms_futures.yaml`; `max_accounts` en programas (Topstep 5, MFF 5, Lucid Sin datos) | criterio de compatibilidad «cartera multi-cuenta» (máx. cuentas, copiadores entre cuentas propias, prohibición de cobertura entre cuentas, revisión de operativa tipo «todo o nada»); ranking por convexidad del contrato |

**Conclusión de la auditoría:** el motor de UNA cuenta y su Monte Carlo están completos y probados. Lo que
falta es la capa de **cartera** (tesorería común, correlación, exposición agregada, Kelly exterior,
reglas de reemplazo y parada) y un **criterio de decisión** que no confunda perder cuentas con destruir
valor.

---

## 2. Matemática

Notación por cuenta *i* y horizonte *H* (6, 12 o 24 meses):
- `C_i` = coste total de la cuenta: compra + renovaciones + activación + resets (USD, ≥ 0).
- `X_i` = retiros **recibidos** (netos del reparto, ya en la cuenta bancaria) hasta *H* (USD, ≥ 0).
- `Y_i = X_i − C_i` = neto de la cuenta. Cartera de N cuentas: `S_N = Σ Y_i`.
- `π = P(X_i > 0)`, `m = E[X_i | X_i > 0]`, `c = E[C_i]`.

### 2.1 La cuenta como apuesta y la condición de rentabilidad

`E[Y] = E[X] − E[C] = π·m − c`.  Rentable en esperanza ⇔ **`π > π* = c/m`**.

Tasa de pérdida de cuentas `ℓ = 1 − π`. La condición es `ℓ < 1 − c/m`.

**Ejemplo del encargo (10 cuentas, 7 perdidas, 3 cobran).** Neto `= Σ_{3} X − Σ_{10} C`. Con costes
iguales, es ≥ 0 si y solo si la media de lo cobrado por las 3 ≥ (10/3)·c. Con c = 100 USD hacen falta
≥ 333 USD por cuenta que cobra. Que «7 de 10» sea rentable no depende de que se pierdan 7: depende de que
`0,3·m > c`. Si el perfil que pierde 9 de 10 tiene m > 10·c, también lo es, y con más margen.

### 2.2 Cartera de N cuentas: el EV es lineal, el riesgo no

- `E[S_N] = N·(π·m − c)`, **con cualquier correlación**.
- `Var(S_N) = N·σ²·[1 + (N − 1)·ρ]`, con ρ la correlación media entre cuentas.
- Cuentas que cobran: `K ~ Binomial(N, π)` si son independientes. Con correlación, beta-binomial con
  `ρ = 1/(α + β + 1)`: `Var(K) = N·π·(1 − π)·[1 + (N − 1)·ρ]`.
- `P(al menos una cobra) = 1 − (1 − π)^N` (independientes). Con ρ → 1 tiende a π: N copias = 1 apuesta.
- **La misma estrategia en N cuentas no es N apuestas.** El escalonado y las estrategias independientes
  bajan ρ. Cambiar de firma no lo baja si la estrategia es la misma.

### 2.3 Capital y ruina de la cartera

- Capital para N cuentas a la vez: `K_N = Σ C_i` (su P95 es el capital requerido).
- Con reemplazo y bankroll `W` (cuentas independientes, cada una cuesta c): la probabilidad de agotar `W`
  antes de la primera cuenta que cobra es `(1 − π)^⌊W/c⌋`. Para que sea ≤ ε hacen falta
  `n ≥ ln ε / ln(1 − π)` intentos, es decir, **`W ≥ c · ln ε / ln(1 − π)`**.
- Ruina de cartera = agotar el bankroll asignado, NO perder una cuenta.

### 2.4 Kelly exterior: cuántas cuentas a la vez

Cada cuenta es una apuesta de coste c con cuota neta `b = m/c − 1` (aproximación binaria):

- **Kelly de una cuenta:** `f* = π − (1 − π)/b` (fracción del bankroll en ESA apuesta).
- **N cuentas independientes:** se maximiza numéricamente `g(N) = E[ln(1 + S_N / W)]` con los caminos del
  motor. Si alguna pérdida posible supera W, `g = −∞`: ese N está prohibido para ese W.
- **Correladas (ρ → 1):** toda la flota es UNA apuesta. La suma de fracciones ≤ `f*`.
- **Kelly fraccionario** `κ·f*`: conserva `κ(2 − κ)` del crecimiento (límite continuo). Hacia `2·f*` el
  crecimiento esperado llega a 0 (con cuota b = 4 el cruce exacto está en ≈ 2,2·f*): por encima de `f*` no
  se apuesta nunca (κ ≤ 1).
- **Optimal f (Vince):** misma rejilla con el peor resultado por cuenta = −C (la tarifa).
- Dos niveles, que no se mezclan:
  1. **interior** (riesgo por operación dentro de la cuenta: `sizing_diag`, `policies`), que fija π y m;
  2. **exterior** (bankroll → número de cuentas), que fija N.
  La filosofía agresiva sube el interior cuando el contrato lo premia. El exterior lo limita Kelly.

### 2.5 Exposición agregada

`E_agg(t) = Σ_i contratos_i(t) · riesgo_por_contrato`. Con la misma estrategia, todas las cuentas pierden
el mismo día: el peor día de la flota es la suma de los stops. Esa cifra se reporta y se limita por perfil.
Nunca hay cobertura entre cuentas (prohibido por varias firmas y sin valor económico).

### 2.6 Tiempo hasta el primer retiro

`T₁ = min{t : X_i(t) > 0}`. Se reportan `P(T₁ ≤ H)` para H = 6/12/24 m y la mediana de `T₁ | T₁ ≤ 24 m`.

### 2.7 Criterio de decisión (sustituye a «sobrevivir» como objetivo)

Una configuración (programa, perfil interior, N, modo, reemplazo) **se descarta** solo si incumple alguno:

| ID | Criterio | Por qué |
|---|---|---|
| D1 | `EV_H` con la ventaja en su **cota inferior** (μ_LCB) > 0 a 12 y 24 m | crear valor con la ventaja que podemos defender |
| D2 | `g(N) = E[ln(1 + S_N/W)] > 0` y `N·c ≤ κ_perfil·f*·W` | no sobreapostar el bankroll (nunca > 2·Kelly) |
| D3 | `ROC = EV_12 / K_N,P95 ≥ h` (umbral del operador; por defecto 0,25) | compensar el capital inmovilizado |
| D4 | `P(pérdida total de la cartera) ≤ ε_perfil` | tolerancia explícita al peor caso |
| D5 | No dominada: no hay otra con EV ≥, capital ≤, P(pérdida total) ≤ y SD ≤ (alguna estricta) | no elegir peor por costumbre |

**Perder muchas cuentas no descarta nada.** La regla actual `allocate.select` (mediana > 0, P(>0) ≥ 60 %)
queda como la del perfil **conservador**.

### 2.8 Continuar, reemplazar o detener (punto 10)

- **Continuar una cuenta viva:** siempre, mientras `V(estado) > coste de mantenerla` (cuota mensual).
  `V(estado)` = EV restante dado el colchón, lo que falta al objetivo y los días; tabla por Monte Carlo.
- **Reset frente a seguir en evaluación:** resetear si `V(nueva) − c_reset > V(estado actual)`.
- **Reemplazar una cuenta perdida:** si (i) la cota inferior posterior de `π·m − c` > 0, (ii) el bankroll
  cubre el tamaño Kelly del perfil y (iii) hay hueco bajo `max_accounts` de la firma.
- **Detener el programa:** posterior `π ~ Beta(α₀ + éxitos, β₀ + fracasos)`. Se para si
  `P(π < π*) ≥ 0,95`. Con prior uniforme y 0 éxitos, se para tras
  `n = ⌈ln 0,05 / ln(1 − π*)⌉ − 1` fracasos (π* = 0,10 → n = 28). También se para si el bankroll cae por
  debajo del suelo fijado por el operador.
- **Retirar:** política de payout del motor (`max_asap`, `fixed`, `keep_cushion`); la cartera lo hereda.

---

## 3. Perfiles de cartera

| Perfil | Riesgo por operación (interior) | N máx. | κ de Kelly exterior | ε = P(pérdida total) máx. | Reemplazo |
|---|---|---:|---:|---:|---|
| Conservador | 250 USD (12,5 % del MLL de 2.000) | 2 | ¼ | 5 % | solo con μ_LCB ≥ escalera D |
| Moderado | 500 USD (25 %) | 3 | ½ | 15 % | regla §2.8 |
| Agresivo | 1.000 USD (50 %) | 5 | ½ | 40 % | regla §2.8 |
| Muy agresivo | 1.500 USD (75 %) | 10 | ¾ | 70 % | regla §2.8 |
| Extremo experimental | 2.000 USD (100 %: «todo o nada» en una operación) | 10 | 1 (nunca > 1) | 90 % | solo con capital experimental fijo del operador; etiqueta EXPERIMENTAL |

Los N máximos respetan `max_accounts` por firma (Topstep 5, MFF 5): N > 5 exige varias firmas o
programas. Los umbrales son una propuesta para que el operador los fije: **no se ajustan mirando resultados**.

---

## 4. Diseño de software (ampliaciones, sin reconstruir nada)

| ID | Pieza | Ficheros | Depende |
|---|---|---|---|
| **FUT-F0** | Primitiva cuenta = apuesta: `ProjectConfig.max_accounts` y estado `RETIRED` | `project.py`, tests | — **HECHO hoy** |
| FUT-F1 | Estadística de la apuesta: π, m, c, `T₁`, π*, binomial y beta-binomial, `W` mínimo | `prop_economics/betting.py` (nuevo) | F0 |
| FUT-F2 | Flota con tesorería común: N ranuras × caminos, días de mercado compartidos, arranques escalonados, tope por firma, reemplazo y parada, exposición agregada por día | `prop_economics/fleet.py` (nuevo; reutiliza el paso vectorizado de `project.py` sin cambiar su semántica) | F0 |
| FUT-F3 | Kelly exterior y Optimal f sobre `S_N`; `κ`; prohibición > 2·Kelly | `prop_economics/betting.py` | F1, F2 |
| FUT-F4 | Reglas de §2.8: tabla `V(estado)`, reset, reemplazo, parada bayesiana | `prop_economics/stopping.py` (nuevo) | F2 |
| FUT-F5 | Selección D1-D5 con Pareto: `select_portfolio`; `select` actual intacta como regla conservadora | `allocate.py` (función nueva) | F2, F3 |
| FUT-F6 | PFIE: criterio «cartera multi-cuenta» y convexidad del contrato en `compat`/`scoring`; campos `max_accounts`, `copier`, `hedging`, `gambling_review` (Sin datos hasta verificar) | `compat.py`, `scoring.py`, `firms_futures.yaml` | F5 |
| FUT-F7 | Perfiles en `config/prop_economics/portfolio_profiles.yaml`; CLI `lab propecon fleet` con informe 6/12/24 m (lock `cli-py` para la línea de registro) | `cli.py` del paquete, `report.py` | F2-F6 |
| FUT-F8 | ADR-F11 en `03_ARQUITECTURA_FUTURES.md §8` y `04_SPEC_PROP_EV.md §7` (métricas de cartera) | documentos | F5 |

**ADR-F11 (propuesto):** el objetivo económico central de TradingLab en prop firms es maximizar el EV de
los retiros netos recibidos de la CARTERA a 6, 12 y 24 meses, sujeto a D1-D5. La supervivencia de una
cuenta no es objetivo ni restricción. La regla anterior queda como restricción del perfil conservador.

Nada de esto toca `futures/research_b.py`, los datos de futuros ni los scripts de FUT-D2/D3.

---

## 5. Pruebas reproducibles (cifras exactas, datos sintéticos)

| ID | Prueba | Aceptación |
|---|---|---|
| T-F0 | `max_accounts=1`: nunca recompra, estado RETIRED, no cuenta como ruina; `max_accounts` grande = comportamiento por defecto; escalar = vectorizada con `max_accounts=2` | **HECHO** (3 tests nuevos en `test_prop_economics_project.py`, 173 passed) |
| T-F1 | Flota con N = 1 = `simulate_project` camino a camino (neto, tarifas, retiros) | igualdad exacta |
| T-F2 | Flota con N estrategias independientes y tesorería infinita = suma de N proyectos con las mismas semillas | igualdad exacta |
| T-F3 | Pool de días idénticos: N cuentas escalonadas dan el mismo resultado desplazado; ρ = 1 | exacta |
| T-F4 | Tesorería: no se reemplaza si caja < tarifa; capital requerido = máxima salida acumulada en un pool determinista | exacta |
| T-F5 | Kelly binario: π = 0,3, m/c = 5 → b = 4, `f* = 0,125`; el máximo de `g` por MC está en 0,125 ± 0,01 | exacta / ±0,01 |
| T-F6 | Beta-binomial: `Var(K)` del MC frente a `N·π(1−π)[1+(N−1)ρ]` | ±3 EE |
| T-F7 | Parada bayesiana, prior uniforme: π* = 0,10 → para tras 28 fracasos seguidos; π* = 0,05 → 58 | exacta |
| T-F8 | `W` mínimo: π = 0,1, ε = 0,05, c = 100 → `n = 29`, `W = 2.900` | exacta |
| T-F9 | Pareto D5 sobre filas construidas a mano | lista exacta de no dominadas |
| T-F10 | Ejemplo «10 cuentas, 3 cobran»: `S = 3m − 10c`; con c = 100, m = 333,33 → S = 0 | exacta |
| T-F11 | Exposición agregada: 3 cuentas fixed 500 con riesgo por contrato 52,22 → 27 contratos y 1.409,94 USD el mismo día | exacta |

---

## 6. Prueba de concepto con el motor real (`sim/fleet_poc.py`, HIPOTÉTICO)

**Método:**
- Pool sintético de 1 operación/día por MNQ, RR 1,5 y stop de 25 puntos, con las comisiones verificadas
  + 1 tick.
- Cada cuenta, una apuesta (`max_accounts=1`). Cartera = N cuentas compradas el mismo día.
- Modos: `indep` (estrategias independientes) y `stagger` (misma estrategia, arranque cada 10 sesiones).
- 2.000 caminos, semilla 13. Reproducir:
  `python -I docs/futures/risk/sim/fleet_poc.py --paths 2000 --out docs/futures/risk/sim/fleet_poc.json`.
- Supuestos de MFF: tope por retiro ∞ y fracción del saldo 1,0 (Sin datos), como en `04_PERFILES_MOTOR.md`.

### 6.1 Una cuenta como apuesta, 12 meses (media de 10 cuentas × 2.000 caminos)

| Programa | Ventaja bruta | Perfil | π | m (USD) | c (USD) | π* = c/m | EV por cuenta |
|---|---|---|---:|---:|---:|---:|---:|
| Topstep | +0,13 R | conservador | 0,425 | 706 | 242 | 0,342 | +59 |
| Topstep | +0,13 R | moderado | 0,210 | 1.765 | 110 | 0,062 | +261 |
| Topstep | +0,13 R | **agresivo** | 0,086 | 6.422 | 97 | 0,015 | **+455** |
| Topstep | +0,13 R | extremo | 0,036 | 13.539 | 84 | 0,006 | +401 |
| MFF Rapid | +0,13 R | **conservador** | 0,189 | 2.818 | 209 | 0,074 | **+325** |
| MFF Rapid | +0,13 R | agresivo | 0,066 | 3.412 | 209 | 0,061 | +17 |
| Topstep | 0 | conservador | 0,102 | 460 | 168 | 0,366 | −121 |
| Topstep | 0 | agresivo | 0,043 | 3.573 | 84 | 0,023 | +68 (ver §0.4) |
| MFF Rapid | 0 | todos | 0,016-0,064 | — | 209 | — | −79 a −184 |

En Topstep la agresividad sube m mucho más de lo que baja π, y el coste por cuenta baja (las cuentas
agresivas mueren pronto y pagan menos renovaciones). En MFF la tarifa es única (209) y el pago por cuenta no
crece con la agresividad: π cae y nada lo compensa.

### 6.2 Cartera, 12 meses, ventaja +0,13 R

| Programa | Perfil | Modo | N | EV ± EE | Mediana | P(neto > 0) | Cuentas que cobran | % perdidas | P(pérdida total) | Capital P95 | ROC | g(W = 5.000) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Topstep | conservador | indep | 10 | 586 ± 48 | 41 | 0,51 | 4,25 | 57 % | 0,01 | 3.097 | 0,19 | 0,047 |
| Topstep | moderado | indep | 10 | 2.610 ± 91 | 1.204 | 0,71 | 2,10 | 79 % | 0,10 | 1.531 | 1,70 | 0,315 |
| Topstep | **agresivo** | indep | 10 | **4.547 ± 225** | 686 | 0,57 | 0,86 | **91 %** | 0,41 | 1.384 | **3,29** | **0,351** |
| Topstep | agresivo | stagger | 10 | 4.171 ± 255 | 537 | 0,55 | 0,84 | 92 % | 0,44 | 1.384 | 3,01 | 0,305 |
| Topstep | extremo | indep | 10 | 4.008 ± 280 | −639 | 0,30 | 0,36 | 96 % | 0,70 | 1.235 | 3,25 | 0,185 |
| MFF Rapid | **conservador** | indep | 10 | **3.245 ± 100** | 2.319 | 0,72 | 1,89 | 81 % | 0,13 | 2.090 | 1,55 | 0,353 |
| MFF Rapid | conservador | stagger | 10 | 3.679 ± 295 | −2.090 | 0,29 | 1,95 | 80 % | 0,61 | 2.090 | 1,76 | −0,000 |
| MFF Rapid | agresivo | indep | 10 | 168 ± 79 | −2.090 | 0,33 | 0,66 | 93 % | 0,50 | 2.090 | 0,08 | −0,128 |

**Lectura:**
- **Topstep con +0,13 R:** el agresivo pierde el 91 % de las cuentas y es la configuración con más EV y
  más crecimiento del bankroll de 5.000. Cumple la filosofía del encargo, demostrada con el motor, no
  supuesta. El extremo pierde el 96 %, tiene un EV parecido y la mitad de crecimiento logarítmico: lo
  domina el agresivo (D5).
- **MFF:** el agresivo cumple D1 a duras penas (+168 ± 79) y falla D2 (crecimiento < 0) y D3 (ROC 0,08):
  **se descarta por destruir valor, no por perder cuentas.**
- **Correlación:** en MFF conservador, las 10 copias escalonadas de la misma estrategia tienen el mismo EV
  que 10 independientes, pero la mediana pasa de +2.319 a −2.090 y el crecimiento de 0,353 a 0.
- **Kelly exterior:** con W = 2.000, N = 10 conservador en Topstep tiene `g = −∞` (el capital P95 de 3.097
  supera W): ese N está prohibido para ese bankroll.
- **24 meses:** el EV del agresivo en Topstep sube a 4.891 ± 271; los perfiles prudentes casi no cambian
  (las cuentas que cobran lo hacen pronto o no lo hacen).

### 6.4 Flota con tesorería común, reemplazo y Kelly exterior (`lab propecon fleet`, 2026-11-28)

Misma ventaja HIPOTÉTICA (+0,13 R bruta, la MEDIA, no la cota inferior), la misma estrategia en todas las
cuentas, reemplazo en la rejilla de 5 sesiones, 1.000 caminos y perfiles de `portfolio_profiles.yaml`.
Reproducir: `lab propecon fleet --program topstep_50k_combine_xfa --synthetic-mu 0.13 --profiles all
--bankroll 5000 --paths 1000 --assume-processing-days 3` (JSON en `sim/fleet_*_mu013*.json`).

**Lo que enseñó la primera ejecución.** Sin tope, el reemplazo reinvierte todo el bankroll: en Topstep el
agresivo compraba 95 cuentas en 12 meses, P(ruina) = 0,37 y crecimiento −∞. D2 lo rechazó con razón. Desde
entonces la flota aplica el Kelly EXTERIOR en cada lanzamiento: la suma del coste esperado c de las cuentas
activas (misma estrategia = una apuesta) ≤ κ·f*·caja actual.

**Topstep 50K, bankroll 5.000 USD, 12 meses:**

| Perfil | f* | Cuentas compradas | % sin cobrar | EV 12 m ± EE | Mediana | P(> 0) | P(pérdida total) | Capital P95 | ROC | g | D1-D5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| conservador | 0,082 | 0 | — | 0 | 0 | — | — | 0 | — | 0 | Kelly: κ·f*·W = 103 < c = 248 → no cabe ninguna cuenta |
| moderado | 0,145 | 32,4 | 81 % | 7.036 ± 311 | 4.162 | 0,72 | 0,05 | 2.824 | 2,98 | 0,58 | admisible, dominada |
| **agresivo** | 0,075 | 24,8 | **91 %** | **8.764 ± 310** | **6.140** | **0,84** | 0,08 | 2.466 | 3,56 | **0,76** | **elegida** |
| muy agresivo | 0,042 | 28,6 | 95 % | 7.807 ± 374 | 3.439 | 0,62 | 0,29 | 2.310 | 3,44 | 0,50 | admisible, dominada |
| extremo | 0,029 | 27,8 | 97 % | 7.503 ± 410 | 151 | 0,51 | 0,40 | 2.216 | 3,39 | 0,39 | admisible, dominada |

**MFF Rapid 50K:**
- **Con 5.000 USD no cabe ninguna cuenta en ningún perfil.** En el agresivo y los más altos, f* ≈ 0 o
  negativo (la agresividad no paga en este contrato). En el conservador, κ·f*·W = 201 < c = 209.
- **Con 20.000 USD** entran el conservador (EV 12 m +619 ± 117) y el moderado (+996 ± 124). Los dos fallan
  D4: P(pérdida total) 0,63 y 0,21, por encima de su ε. **Ninguno se elige.**

**Lectura:**
1. En Topstep la filosofía del encargo sale demostrada **en el modelo**: el perfil elegido no cobra en el 91 %
   de sus cuentas y es el de más EV, mejor mediana, más P(> 0) y más crecimiento del bankroll.
2. Kelly exterior es lo que lo hace seguro: el mismo perfil sin tope tenía ruina 0,37.
3. El contrato decide. MFF, con la misma ventaja, no admite agresividad y pide más bankroll.
4. **Todo sigue condicionado a §6.3:** escalado de la financiada de Topstep `sin_datos`, supuestos de MFF,
   política de las firmas sobre operativa agresiva, y ventaja sintética (la decisión real exige la cota
   inferior de una ventaja real).

### 6.3 Límites de esta prueba de concepto

- Ventajas sintéticas con 1 operación/día y RR fijo. Una estrategia real tiene otra distribución.
- Sin tesorería común ni reemplazo (eso es F2). Cuentas compradas a la vez (salvo el escalonado).
- **Topstep:** el plan de escalado de la financiada es `sin_datos` y el motor no limita esos contratos. Es
  el supuesto que más favorece al agresivo: **verificarlo es prerrequisito de cualquier decisión.**
- **MFF:** tope por retiro ∞ y fracción del saldo 1,0 son supuestos (Sin datos).
- Sin datos sobre si las firmas revisan o deniegan retiros por operativa «todo o nada» o por riesgo
  excesivo. Es un riesgo de modelo de primer orden para los perfiles muy agresivo y extremo.

---

## 7. Siguiente (sin tocar Research B)

1. **Operador, con navegador:**
   - plan de escalado de Topstep XFA;
   - tope por retiro y fracción del saldo de MFF Rapid;
   - política de cada firma sobre operativa «todo o nada» y revisión de retiros.
   Sin esto, §6 no decide nada.
2. **Operador:** fijar el umbral h de D3, los ε de §3 y el bankroll experimental máximo del perfil extremo.
3. **Implementación** F1 → F2 → F3/F4 → F5 → F6/F7 → F8, cada una con sus tests T-F, `ruff`, `pytest` y
   commit por tarea.
4. Cuando Research B (o A) dé una ventaja con μ_LCB, se sustituye el pool sintético por el real y se
   repite §6. **Hasta entonces no hay decisión de compra posible.**

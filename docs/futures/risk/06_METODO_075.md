# FUT-RISK-6 · Método «0,75 a 1» para pasar evaluaciones, con el motor real (HIPOTÉTICO)

**Fecha:** 2026-11-28. **Origen:** informe del operador «Método para pasar cuentas de fondeo de futuros (riesgo
0,75 a 1)», basado en un vídeo de la comunidad «Fondo de Futuros». **Código:** `sim/metodo_075.py`, 20.000
caminos, semilla 21, JSON en `sim/metodo_075.json`.

**Qué es:** arriesgar todo el drawdown (2.000 USD en una 50K) en una sola operación al día para ganar el
máximo diario que permite la consistencia (consistencia × objetivo). El vídeo usa 1.500 USD (0,75 a 1) y
estima P(aprobar) = 0,57² ≈ 32 %.

**Método:**
- Pool sintético de 1 operación/día. La entrada del método no es pública.
- Unidad: 1 MNQ con stop de 50 puntos (100 USD), coste de cada plataforma + 1 tick por lado.
- Evaluación: 20 MNQ. Fondeada: 20 MNQ (igual) o 5 MNQ (prudente).
- Cada cuenta es una apuesta (`max_accounts=1`).
- Supuestos ya documentados: MFF con tope por retiro ∞ y fracción 1,0; Lucid con tarifa 125 USD (Sin datos).
- **No hay ninguna ventaja validada:** las ventajas son supuestos.

## 1. Las reglas reales no son las del vídeo

| Firma (YAML verificado) | Consistencia en evaluación | R:R de la regla (c × 3.000 / 2.000) | Ganadoras netas necesarias |
|---|---:|---:|---:|
| Topstep 50K | 55 % | 0,825 | 2 |
| MFF Rapid 50K | 50 % | 0,75 | **3** con costes |
| Lucid Flex 50K | **40 %** (el vídeo dice 50 %; la versión al 50 % es la más cara, Sin datos de precio) | 0,60 | 3 |

**El 0,75 literal pide 3 ganadoras, no 2.** Con 20 MNQ, cada ganadora deja 1.500 − 44 = 1.456 USD netos,
y dos dan 2.912 < 3.000. Con costes, la probabilidad teórica pasa de p² a p³.

## 2. Resultados a 12 meses (24 meses casi igual: las cuentas se deciden pronto)

`π` = P(llegar a cobrar algo); `m` = cobro medio de las que cobran; `c` = coste medio por cuenta.

| Firma | R:R | Fondeada | Ventaja bruta (neta) | P(aprobar) sim / teoría | π | m | c | Coste por fondeada | **EV por cuenta 12 m** |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Topstep | 0,825 | 20 MNQ | 0 (−0,022 R) | 0,293 / 0,300 | 0,040 | 4.775 | 93 | 316 | **+99,7 ± 11,1** |
| Topstep | 0,825 | 20 MNQ | −0,05 (−0,072 R) | 0,266 / 0,271 | 0,029 | 3.797 | 89 | 333 | +20,2 ± 6,4 |
| Topstep | 0,825 | 5 MNQ | 0 | 0,293 | 0,177 | 699 | 93 | 316 | +31,0 ± 3,1 |
| Topstep | 0,75 | 20 MNQ | 0 | 0,202 / 0,187 (p³) | 0,030 | 4.705 | 79 | 391 | +60,4 ± 8,7 |
| MFF Rapid | 0,75 | 20 MNQ | 0 | 0,182 | 0,060 | 2.412 | 209 | 1.146 | **−63,3 ± 5,7** |
| MFF Rapid | 0,75 | 20 MNQ | +0,10 | 0,244 | 0,097 | 2.822 | 209 | 856 | +63,5 ± 8,2 |
| Lucid Flex | 0,60 | 20 MNQ | 0 | 0,243 | 0,039 | 3.179 | 125 | 515 | **+0,1 ± 5,4** |
| Lucid Flex | 0,75 | 20 MNQ | 0 | 0,200 | 0,029 | 3.667 | 125 | 624 | −18,8 ± 5,4 |

Tabla completa (3 firmas × 2 R:R × 2 tamaños × 4 ventajas): `sim/metodo_075.json`.

## 3. Lectura

1. **Aprobar no es cobrar.** Con la fondeada a 20 MNQ, aprueba el 20-35 % pero cobra solo el 3-7 %. Con
   5 MNQ cobra el 13-26 %, pero bastante menos dinero. El 32 % del vídeo no dice nada sobre lo que se cobra.
2. **Sin ventaja, el método no crea valor en MFF (−63 USD por cuenta) ni en Lucid (0).** En MFF pide una
   ventaja bruta ≥ ~+0,07 R.
3. **En Topstep sí lo crea en el modelo, incluso con ventaja bruta negativa:** +100 ± 11 USD por cuenta
   sin ventaja y +20 ± 6 con −0,05 R, usando la regla de 0,825 y la fondeada a tamaño completo. Es el mismo
   valor de opción del contrato que encontró `05_CARTERA_AGRESIVA.md §0.4`.
4. **Ese resultado de Topstep está CONDICIONADO** y no se usa para decidir:
   - el plan de escalado de la fondeada es `sin_datos`, y el motor deja operar 20 MNQ desde el primer día.
     Si el escalado real lo limita, desaparece la mayor parte del EV;
   - Sin datos sobre si Topstep revisa o deniega retiros a una operativa de «todo o nada»;
   - pool sintético sin rachas.
5. **El vídeo tenía razón en la estructura y se equivocaba en los números:** costes, consistencia de Lucid
   (40 %, no 50 %), operaciones necesarias y la confusión entre aprobar y cobrar.

## 4. Qué haría falta para usarlo

1. **Operador, con navegador:** el plan de escalado de Topstep XFA (contratos permitidos según el saldo de
   la fondeada) y la política de Topstep sobre la operativa agresiva y la revisión de retiros.
2. Con el escalado real en el YAML, repetir esta simulación. Si el EV sin ventaja sigue siendo positivo, se
   lleva a la flota (`lab propecon fleet`) con el Kelly exterior.
3. **Aun así no sería una estrategia:** es la explotación de un contrato. Depende de reglas que la firma
   puede cambiar o hacer cumplir en cualquier momento, y de no tener ventaja negativa grande.

## 5. Actualización · plan de escalado de la XFA verificado (2026-11-28)

El operador pasó la tabla de Topstep: XFA de 50K con saldo < 1.500 → 2 lots; de 1.500 a 2.000 → 3; > 2.000 → 5 (1 lot =
1 mini = 10 micros; el máximo sube en la sesión siguiente). Ya está en `topstep_50k_combine_xfa.yaml`.

- **No cambia nada con 20 MNQ en la fondeada:** el primer nivel permite exactamente 20 micros. Las cifras de §2 se
  repiten idénticas con el escalado (`sim/metodo_075_escalado.json`).
- Solo afectaría a tamaños por encima de 20 MNQ con saldo < 1.500 (por ejemplo, el perfil «extremo» de risk/05).
- **Sigue abierto:** la política de Topstep sobre prácticas prohibidas y la revisión de retiros (Sin datos) y los días
  de proceso del retiro (supuesto: 3).

**Cuántas cuentas hacen falta (Topstep, regla 0,825, sin ventaja, 12 meses):**

| Fondeada | P(una cuenta cobra) | EV por cuenta | Cuentas para P(al menos una cobra) ≥ 80 % | Coste aproximado |
|---|---:|---:|---:|---:|
| 20 MNQ | 0,040 | +99,7 ± 11,1 | 40 | ≈ 3.700 USD |
| 5 MNQ | 0,177 | +31,0 ± 3,1 | 9 | ≈ 840 USD |

Con poco presupuesto, la versión de 5 MNQ en la fondeada es la que da una probabilidad razonable de cobrar algo; la de
20 MNQ tiene más EV pero es una lotería salvo con muchas cuentas.
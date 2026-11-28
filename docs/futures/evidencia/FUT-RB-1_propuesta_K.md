# FUT-RB-1 · Propuesta de K (Claude, 2026-11-28) · decide el operador

**Base:**
- Conteo sin desenlaces `rb_conteo.md` / `.json`, con los costes de OP-7.
- Auditoría `reports/futures/data/rb_ohlcv_es_gc.md`.
- Regla escrita antes de ver datos (RB_spec §7 y §8): K = pruebas que pasan D-1…D-4 **y** tienen
  n ≥ 2.258 operables.

## 1. Condiciones de los datos

| Condición | ES | GC |
|---|---|---|
| D-1 cobertura ≥ 95 % por año (ventana de cada prueba) | sí (mín. 99,34 %) | sí (mín. 98,52 %) |
| D-2 rolls desde `instrument_id` + `definition` | 66 rolls, ninguno hacia atrás; todos los contratos con `definition` | 81 rolls, ninguno hacia atrás; ídem |
| D-3 festivos y cierres anticipados excluidos | 80 sesiones | 80 sesiones |
| D-4 auditoría y manifiesto con hash | 17 + 17 trozos con el hash OK; parquet `63a005bf…` | 17 + 17 trozos OK; parquet `31908ee2…` |

## 2. Filtros de coste (comprobación)

Con la tarifa de TopstepX y 1 tick por lado, el filtro de 0,25 R excluye:
- en MES, los stops de menos de 2,98 puntos: `2·(0,61 + 1,25) / (s·5) > 0,25`;
- en MGC, los de menos de 1,57 puntos: `2·(0,96 + 1,00) / (s·10) > 0,25`.

Cuadra con el conteo:
- **RB-02** (stop = rango de las 5 primeras velas): excluye el 43-47 % de los eventos, sobre todo en los años
  de poca volatilidad (2010-2013 y 2017).
- **RB-07** (stop = ¼ de la mediana del rango RTH): excluye el 18 %.
- **RB-08** (stop = tamaño del hueco ≥ ¼ de esa mediana): excluye el 1 %.

## 3. n operables frente al mínimo

| Prueba | Operables | ≥ 2.258 | Contaminación (RB_spec §3) |
|---|---:|---|---|
| RB-07-ES | **2.546** | **sí** | parcial |
| RB-08-ES | 1.938 | no | parcial |
| RB-02-ES | 1.707 | no | parcial |
| RB-02-GC | 1.603 | no | limpia (13:30 ET verificada; 8:20 ET por convención, cme_specs_2026-11-28.md) |
| RB-04-GC | 670 | no | limpia (13:30 ET verificada; 8:20 ET por convención, cme_specs_2026-11-28.md) |

## 4. Propuesta

**K = 1: solo RB-07-ES.** El t crítico es Φ⁻¹(1 − 0,05) = **1,645**, unilateral.
- Las otras cuatro no llegan al n mínimo y **no se registran** (RB_spec §0 y §7: «no se registran»).
- No propongo recalcular el n mínimo con el K resultante. Haría depender K de los conteos y abriría
  bifurcaciones: con K = 2, RB-08-ES pasaría por los pelos.
- El placebo de RB-02 no aplica a RB-07.
- La lectura del OOS-2 sigue sellada: solo si RB-07-ES sale candidata, y con otra autorización.

**Antes de registrar**, en el equipo del operador:
1. Traer la rama, para que el registro congele el código final de D3: placebo, estrés y MDE.
2. Sacar las especificaciones de contrato con `--specs-only`: ES con tick de 0,25 y multiplicador 50.

**Registro** (decisión del operador):

    .\.venv\Scripts\python.exe scripts\futures_register.py --family FUT-RB-1 --tests RB-07-ES --counts docs\futures\evidencia\rb_conteo.json --confirm

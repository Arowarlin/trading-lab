# Auditoría de datos · Research B · `ohlcv-1m` de ES y GC (Databento GLBX.MDP3)

Generado el 2026-11-28T17:42:47-05:00 con `scripts/futures_ohlcv_audit.py` (skill `futures-data-audit`). Solo lectura.

- **Proveedor:** Databento, dataset `GLBX.MDP3`, símbolo continuo `<raíz>.v.0` (por volumen).
- **Licencia:** Requiere confirmación del proveedor (uso interno según la cuenta del operador).
- **Zona:** `ts_event` en UTC (inicio de la vela); sesiones y ventanas en America/New_York.

## ES

| Campo | Valor |
|---|---|
| Fichero normalizado | `data/futures/norm/ohlcv-1m/ES.parquet` |
| SHA-256 | `63a005bfcfe027f59aa9b1cfa6b78be7fe21d21bb4a36d4198e24f9205f201f7` |
| Filas | 5761233 |
| Primera / última (UTC) | 2010-06-07T00:00:00+00:00 / 2026-11-26T23:59:00+00:00 |
| Monótono / minutos duplicados | True / 0 |
| Precio <= 0 / volumen <= 0 / OHLC incoherente | 0 / 0 / 0 |
| `instrument_id` distintos | 67 |
| Crudo `ohlcv-1m` | 17 trozos, hash OK 17, distinto 0, fuera del manifiesto 0 |
| Crudo `definition` | 17 trozos, hash OK 17, distinto 0, fuera del manifiesto 0 |
| Rolls | 66 (hacia atrás: 0) |
| ids de RTH sin `definition` | [] |

| Año | Sesiones | Cierres anticipados | Cobertura RTH | Sesiones con RTH completa |
|---|---:|---:|---:|---:|
| 2010 | 149 | 4 | 1.0000 | 145 |
| 2011 | 258 | 7 | 1.0000 | 251 |
| 2012 | 255 | 7 | 0.9983 | 247 |
| 2013 | 252 | 3 | 1.0000 | 249 |
| 2014 | 250 | 7 | 1.0000 | 243 |
| 2015 | 258 | 8 | 1.0000 | 250 |
| 2016 | 258 | 7 | 1.0000 | 251 |
| 2017 | 257 | 8 | 1.0000 | 249 |
| 2018 | 257 | 9 | 1.0000 | 248 |
| 2019 | 258 | 9 | 1.0000 | 249 |
| 2020 | 259 | 8 | 0.9995 | 247 |
| 2021 | 258 | 7 | 1.0000 | 251 |
| 2022 | 258 | 8 | 1.0000 | 250 |
| 2023 | 257 | 9 | 1.0000 | 248 |
| 2024 | 259 | 10 | 1.0000 | 249 |
| 2025 | 257 | 10 | 1.0000 | 247 |
| 2026 | 234 | 7 | 1.0000 | 227 |

<details><summary>Rolls</summary>

| Sesión | De | A | Vence después |
|---|---|---|---|
| 2010-06-14 | ESM0 | ESU0 | True |
| 2010-09-13 | ESU0 | ESZ0 | True |
| 2010-12-13 | ESZ0 | ESH1 | True |
| 2011-03-14 | ESH1 | ESM1 | True |
| 2011-06-13 | ESM1 | ESU1 | True |
| 2011-09-12 | ESU1 | ESZ1 | True |
| 2011-12-12 | ESZ1 | ESH2 | True |
| 2012-03-13 | ESH2 | ESM2 | True |
| 2012-06-11 | ESM2 | ESU2 | True |
| 2012-09-17 | ESU2 | ESZ2 | True |
| 2012-12-17 | ESZ2 | ESH3 | True |
| 2013-03-12 | ESH3 | ESM3 | True |
| 2013-06-17 | ESM3 | ESU3 | True |
| 2013-09-16 | ESU3 | ESZ3 | True |
| 2013-12-16 | ESZ3 | ESH4 | True |
| 2014-03-17 | ESH4 | ESM4 | True |
| 2014-06-16 | ESM4 | ESU4 | True |
| 2014-09-15 | ESU4 | ESZ4 | True |
| 2014-12-15 | ESZ4 | ESH5 | True |
| 2015-03-16 | ESH5 | ESM5 | True |
| 2015-06-15 | ESM5 | ESU5 | True |
| 2015-09-14 | ESU5 | ESZ5 | True |
| 2015-12-14 | ESZ5 | ESH6 | True |
| 2016-03-14 | ESH6 | ESM6 | True |
| 2016-06-13 | ESM6 | ESU6 | True |
| 2016-09-12 | ESU6 | ESZ6 | True |
| 2016-12-13 | ESZ6 | ESH7 | True |
| 2017-03-13 | ESH7 | ESM7 | True |
| 2017-06-12 | ESM7 | ESU7 | True |
| 2017-09-11 | ESU7 | ESZ7 | True |
| 2017-12-11 | ESZ7 | ESH8 | True |
| 2018-03-14 | ESH8 | ESM8 | True |
| 2018-06-13 | ESM8 | ESU8 | True |
| 2018-09-17 | ESU8 | ESZ8 | True |
| 2018-12-17 | ESZ8 | ESH9 | True |
| 2019-03-11 | ESH9 | ESM9 | True |
| 2019-06-17 | ESM9 | ESU9 | True |
| 2019-09-16 | ESU9 | ESZ9 | True |
| 2019-12-16 | ESZ9 | ESH0 | True |
| 2020-03-18 | ESH0 | ESM0 | True |
| 2020-06-17 | ESM0 | ESU0 | True |
| 2020-09-14 | ESU0 | ESZ0 | True |
| 2020-12-14 | ESZ0 | ESH1 | True |
| 2021-03-15 | ESH1 | ESM1 | True |
| 2021-06-14 | ESM1 | ESU1 | True |
| 2021-09-13 | ESU1 | ESZ1 | True |
| 2021-12-13 | ESZ1 | ESH2 | True |
| 2022-03-14 | ESH2 | ESM2 | True |
| 2022-06-15 | ESM2 | ESU2 | True |
| 2022-09-14 | ESU2 | ESZ2 | True |
| 2022-12-14 | ESZ2 | ESH3 | True |
| 2023-03-15 | ESH3 | ESM3 | True |
| 2023-06-14 | ESM3 | ESU3 | True |
| 2023-09-13 | ESU3 | ESZ3 | True |
| 2023-12-13 | ESZ3 | ESH4 | True |
| 2024-03-13 | ESH4 | ESM4 | True |
| 2024-06-19 | ESM4 | ESU4 | True |
| 2024-09-18 | ESU4 | ESZ4 | True |
| 2024-12-18 | ESZ4 | ESH5 | True |
| 2025-03-19 | ESH5 | ESM5 | True |
| 2025-06-18 | ESM5 | ESU5 | True |
| 2025-09-17 | ESU5 | ESZ5 | True |
| 2025-12-17 | ESZ5 | ESH6 | True |
| 2026-03-18 | ESH6 | ESM6 | True |
| 2026-06-17 | ESM6 | ESU6 | True |
| 2026-09-16 | ESU6 | ESZ6 | True |

</details>

## GC

| Campo | Valor |
|---|---|
| Fichero normalizado | `data/futures/norm/ohlcv-1m/GC.parquet` |
| SHA-256 | `31908ee292468934d699bc1b1daf7b30eee053674055964e296ab5f8a72c4434` |
| Filas | 5714139 |
| Primera / última (UTC) | 2010-06-07T00:00:00+00:00 / 2026-11-26T23:58:00+00:00 |
| Monótono / minutos duplicados | True / 0 |
| Precio <= 0 / volumen <= 0 / OHLC incoherente | 0 / 0 / 0 |
| `instrument_id` distintos | 82 |
| Crudo `ohlcv-1m` | 17 trozos, hash OK 17, distinto 0, fuera del manifiesto 0 |
| Crudo `definition` | 17 trozos, hash OK 17, distinto 0, fuera del manifiesto 0 |
| Rolls | 81 (hacia atrás: 0) |
| ids de RTH sin `definition` | [] |

| Año | Sesiones | Cierres anticipados | Cobertura RTH | Sesiones con RTH completa |
|---|---:|---:|---:|---:|
| 2010 | 149 | 4 | 0.9978 | 143 |
| 2011 | 258 | 7 | 0.9981 | 248 |
| 2012 | 256 | 7 | 0.9922 | 243 |
| 2013 | 252 | 2 | 0.9952 | 242 |
| 2014 | 251 | 6 | 0.9949 | 232 |
| 2015 | 258 | 8 | 0.9925 | 243 |
| 2016 | 258 | 7 | 0.9943 | 243 |
| 2017 | 257 | 7 | 0.9909 | 241 |
| 2018 | 258 | 8 | 0.9859 | 240 |
| 2019 | 258 | 8 | 0.9899 | 241 |
| 2020 | 259 | 9 | 0.9895 | 243 |
| 2021 | 258 | 7 | 0.9897 | 243 |
| 2022 | 258 | 8 | 0.9921 | 243 |
| 2023 | 257 | 8 | 0.9900 | 242 |
| 2024 | 259 | 9 | 0.9956 | 245 |
| 2025 | 258 | 9 | 0.9954 | 244 |
| 2026 | 234 | 7 | 0.9956 | 221 |

<details><summary>Rolls</summary>

| Sesión | De | A | Vence después |
|---|---|---|---|
| 2010-08-02 | GCQ0 | GCZ0 | True |
| 2010-12-01 | GCZ0 | GCG1 | True |
| 2011-01-31 | GCG1 | GCJ1 | True |
| 2011-03-31 | GCJ1 | GCM1 | True |
| 2011-05-30 | GCM1 | GCQ1 | True |
| 2011-08-01 | GCQ1 | GCZ1 | True |
| 2011-12-01 | GCZ1 | GCG2 | True |
| 2012-02-01 | GCG2 | GCJ2 | True |
| 2012-04-02 | GCJ2 | GCM2 | True |
| 2012-06-01 | GCM2 | GCQ2 | True |
| 2012-08-01 | GCQ2 | GCZ2 | True |
| 2012-12-03 | GCZ2 | GCG3 | True |
| 2013-02-01 | GCG3 | GCJ3 | True |
| 2013-04-01 | GCJ3 | GCM3 | True |
| 2013-06-03 | GCM3 | GCQ3 | True |
| 2013-08-01 | GCQ3 | GCZ3 | True |
| 2013-12-02 | GCZ3 | GCG4 | True |
| 2014-02-03 | GCG4 | GCJ4 | True |
| 2014-03-31 | GCJ4 | GCM4 | True |
| 2014-06-02 | GCM4 | GCQ4 | True |
| 2014-08-01 | GCQ4 | GCZ4 | True |
| 2014-12-01 | GCZ4 | GCG5 | True |
| 2015-02-02 | GCG5 | GCJ5 | True |
| 2015-04-01 | GCJ5 | GCM5 | True |
| 2015-06-01 | GCM5 | GCQ5 | True |
| 2015-08-03 | GCQ5 | GCZ5 | True |
| 2015-11-30 | GCZ5 | GCG6 | True |
| 2016-02-01 | GCG6 | GCJ6 | True |
| 2016-03-31 | GCJ6 | GCM6 | True |
| 2016-05-30 | GCM6 | GCQ6 | True |
| 2016-08-01 | GCQ6 | GCZ6 | True |
| 2016-12-01 | GCZ6 | GCG7 | True |
| 2017-02-01 | GCG7 | GCJ7 | True |
| 2017-04-03 | GCJ7 | GCM7 | True |
| 2017-06-01 | GCM7 | GCQ7 | True |
| 2017-07-31 | GCQ7 | GCZ7 | True |
| 2017-12-01 | GCZ7 | GCG8 | True |
| 2018-02-01 | GCG8 | GCJ8 | True |
| 2018-03-29 | GCJ8 | GCM8 | True |
| 2018-06-01 | GCM8 | GCQ8 | True |
| 2018-08-01 | GCQ8 | GCZ8 | True |
| 2018-12-03 | GCZ8 | GCG9 | True |
| 2019-02-01 | GCG9 | GCJ9 | True |
| 2019-04-01 | GCJ9 | GCM9 | True |
| 2019-05-31 | GCM9 | GCQ9 | True |
| 2019-08-01 | GCQ9 | GCZ9 | True |
| 2019-11-29 | GCZ9 | GCG0 | True |
| 2020-02-03 | GCG0 | GCJ0 | True |
| 2020-03-30 | GCJ0 | GCM0 | True |
| 2020-05-29 | GCM0 | GCQ0 | True |
| 2020-08-03 | GCQ0 | GCZ0 | True |
| 2020-11-30 | GCZ0 | GCG1 | True |
| 2021-02-01 | GCG1 | GCJ1 | True |
| 2021-03-31 | GCJ1 | GCM1 | True |
| 2021-05-28 | GCM1 | GCQ1 | True |
| 2021-08-02 | GCQ1 | GCZ1 | True |
| 2021-12-01 | GCZ1 | GCG2 | True |
| 2022-01-31 | GCG2 | GCJ2 | True |
| 2022-03-31 | GCJ2 | GCM2 | True |
| 2022-05-30 | GCM2 | GCQ2 | True |
| 2022-08-01 | GCQ2 | GCZ2 | True |
| 2022-12-01 | GCZ2 | GCG3 | True |
| 2023-02-01 | GCG3 | GCJ3 | True |
| 2023-03-31 | GCJ3 | GCM3 | True |
| 2023-06-01 | GCM3 | GCQ3 | True |
| 2023-07-31 | GCQ3 | GCZ3 | True |
| 2023-11-30 | GCZ3 | GCG4 | True |
| 2024-01-31 | GCG4 | GCJ4 | True |
| 2024-03-28 | GCJ4 | GCM4 | True |
| 2024-05-31 | GCM4 | GCQ4 | True |
| 2024-07-31 | GCQ4 | GCZ4 | True |
| 2024-11-29 | GCZ4 | GCG5 | True |
| 2025-01-31 | GCG5 | GCJ5 | True |
| 2025-03-31 | GCJ5 | GCM5 | True |
| 2025-05-30 | GCM5 | GCQ5 | True |
| 2025-07-31 | GCQ5 | GCZ5 | True |
| 2025-11-27 | GCZ5 | GCG6 | True |
| 2026-01-30 | GCG6 | GCJ6 | True |
| 2026-03-30 | GCJ6 | GCM6 | True |
| 2026-05-29 | GCM6 | GCQ6 | True |
| 2026-07-31 | GCQ6 | GCZ6 | True |

</details>


# Tanda «Chart Fanatics» · Conteo sin desenlaces

- Datos: `US100_M1.parquet` sha256 `51ab097106fa72c9…`, 2010-06-07 → 2023-12-31 (OOS-2 sin leer).
- Sesiones válidas (D-1, D-3): 3233.

| Prueba | Cuenta | Largos / cortos | n mínimo | Por año |
|---|---:|---|---:|---|
| FUT-MM-1 (MBB, setups MSS) | 192 | 121 / 71 | 540 | 2010: 12, 2011: 15, 2012: 25, 2013: 18, 2014: 20, 2015: 9, 2016: 14, 2017: 7, 2018: 10, 2019: 12, 2020: 10, 2021: 10, 2022: 18, 2023: 12 |
| FUT-ST-1 (etapas, días en posición) | 1718 | etapa 2: 1555 / etapa 4: 163 (fuera: 1501) | 1400 | |
| FUT-VW-1 (Matías, señales VWAP) | 1142 | 636 / 506 | 1000 | 2010: 22, 2011: 67, 2012: 58, 2013: 62, 2014: 55, 2015: 86, 2016: 72, 2017: 72, 2018: 114, 2019: 122, 2020: 97, 2021: 105, 2022: 104, 2023: 106 |
| FUT-VA-1 (Fabio, subastas fallidas) | 1374 | 659 / 715 | 750 | 2010: 10, 2011: 51, 2012: 19, 2013: 24, 2014: 34, 2015: 63, 2016: 58, 2017: 42, 2018: 102, 2019: 119, 2020: 181, 2021: 190, 2022: 228, 2023: 253 |
| FUT-FP-1 (fair price, señales) | 934 | 517 / 417 | 800 | 2010: 39, 2011: 43, 2012: 35, 2013: 47, 2014: 62, 2015: 48, 2016: 60, 2017: 56, 2018: 82, 2019: 65, 2020: 96, 2021: 84, 2022: 108, 2023: 109 |

Las operaciones serán menos que las señales (una posición a la vez, máximo diario, órdenes límite sin llenar).

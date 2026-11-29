# Tanda «Chart Fanatics» · Lectura IS (única)

- Muestra 2010-06 → 2023-12; OOS-2 sellado. Costes MNQ TopstepX + 1 tick por lado. **Ninguna es una estrategia validada.**
- Bonferroni informativo sobre la tanda de 4: t ≥ 2.2414.

| Familia | n | Media R | t HAC | Acierto | 2 ticks | 4 ticks | 2010-16 / 2017-23 | Largos / cortos (R) | MDE | Veredicto |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| FUT-ST-1 · Etapas de Weinstein (filtro del día) | 1718 | -0.0214 | -1.3329 | 0.5087 | -0.0302 | -0.0479 | -0.0796 / 0.0127 | -0.0223 (1555) / -0.0121 (163) | 0.0429 | **rechazada** |
| FUT-VW-1 · Matías: retroceso al VWAP | 902 | -0.0777 | -2.1018 | 0.2794 | -0.1099 | -0.1742 | -0.1195 / -0.0556 | -0.0591 (503) / -0.1010 (399) | 0.0985 | **sin potencia (n < n mínimo)** |
| FUT-VA-1 · Fabio: subasta fallida → POC | 994 | -0.0867 | -2.0580 | 0.2978 | -0.1337 | -0.2278 | -0.1235 / -0.0765 | -0.1270 (473) / -0.0501 (521) | 0.1003 | **rechazada** |
| FUT-FP-1 · Fair price: vuelta a la apertura | 852 | -0.1047 | -2.5867 | 0.4038 | -0.1466 | -0.2305 | -0.1856 / -0.0611 | -0.0889 (469) / -0.1240 (383) | 0.1011 | **rechazada** |

Detalle informativo:
- FUT-ST-1: t_diff_stage2_vs_rest = -1.5394, stage2_mean_g_atr = -0.0012, rest_mean_g_atr = 0.0328, always_long_mean_g_atr = 0.0164, days_stage2 = 1555, days_stage4 = 163
- FUT-VW-1: signals = 1142, by_exit = {'stop': 622, 'target': 196, 'time': 84}
- FUT-VA-1: signals = 1374, by_exit = {'stop': 614, 'time': 202, 'target': 178}
- FUT-FP-1: signals = 934, by_exit = {'stop': 483, 'target': 306, 'time': 63}

No se repite ninguna con otros parámetros: una variante es otra prueba, con su +1.

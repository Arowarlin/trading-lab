# Especificaciones de contrato del paquete `rb` desde `definition` (RB_spec §5)

Sin red y sin clave: se leen los ficheros `definition` ya descargados (crudo inmutable).

| Raíz | Contratos | Tick | Valor del tick (USD) | Multiplicador |
|---|---:|---|---|---|
| ES | 67 | 0.25 | 0.125 | [0.0, 50.0] |
| GC | 82 | 0.1 | 1.0 | 100.0 |

Esperado (CME, por confirmar aquí): ES tick 0,25 = 12,50 USD, multiplicador 50; GC tick 0,10 = 10,00 USD, multiplicador 100. MES y MGC no vienen en este paquete.

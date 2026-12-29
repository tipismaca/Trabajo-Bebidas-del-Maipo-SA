# Resultados — Entrega 2 (planificación táctica, MIP de 13 semanas)

Generado por `Codigo/CasodeEstudioE2.ipynb` el 2026-12-29 08:16 · revisión de datos `abcc584` · semilla 42.

## Corrida definitiva

Gurobi · refinado desde CBC · semilla 42 · CLP 1,008,966,137 · brecha 0.047 % · verificada sin violaciones.
El plan base de CBC (CLP 1,009,822,947, brecha 0.485 %) es el que usan
las partes A, B1, B3, B4 y B5; la comparación con lote por lote se reporta con ambos planes (B2a y B2c), y el
programa de la semana 12 sale de la corrida definitiva.

Con la corrida definitiva, el MIP cuesta CLP 14,915,591 menos que la política lote por lote (1.5 %); ver `parte_b/B2c_costos_definitiva_vs_lote_por_lote.csv`.

## Carpetas

| Carpeta | Contenido |
|---|---|
| `parte_a/` | Formulación: balance y merma, preparaciones y cota M, capacidad, stock de seguridad, horas extra, lote mínimo, fin de horizonte y pedidos en firme |
| `parte_b/` | B1 solvers · B2 lote por lote (CBC y definitiva) · B3 sensibilidad · B4 cuadro de mando · B5 preparación promedio |
| `parte_c/` | `programa_semana_12.csv`, `preparaciones_semana_12.csv`, `verificacion_semana_12.csv`, `corrida_definitiva.json` (huellas SHA-256), `comparacion_cbc_vs_gurobi.csv`, `registro_corridas.csv`, `configuracion.json` y `logs/` |
| `Figuras/` | Gráficos de la Entrega 2 |

`indice_resultados.csv` lista cada archivo.

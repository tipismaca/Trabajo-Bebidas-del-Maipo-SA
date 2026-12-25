# Resultados — Entrega 2 (Planificación Táctica MILP)
Actualizado automáticamente desde Colab el `2026-12-25 00:52`.
## Estructura de carpetas
- `Parte_A_Formulacion_Base/`: Tablas de balance, merma, cotas $M_{it}$, capacidad de líneas/mezcla, stock de seguridad y condiciones de borde.
- `Parte_B_Solucion_y_Benchmark/`: Comparación de solvers (CBC, HiGHS, Gurobi), plan óptimo y contraste contra Lote por Lote (L4L).
- `Parte_C_Sensibilidad_y_Escenarios/`: Análisis de sensibilidad (capacidad de mezcla $\pm 10\%$, nivel de servicio, penalización por atraso y condición $t=0$).
- `Figuras/`: Gráficos en formato PNG incluidos en el informe.
- `parte_c/`: Programa congelado de la semana 12 (Tabla C1), su verificación, la ficha `corrida_definitiva.json`, el registro de corridas y los logs de los solvers.

## Corrida definitiva

Gurobi · refinado desde CBC · semilla 42 · CLP 1,008,966,137 · brecha 0.047 % · revisión de datos `abcc584`

## Figuras generadas
- `A3_horas_por_semana.png`
- `A4_posicion_neta_ss.png`
- `A7_fin_horizonte.png`
- `A8_pedidos_firme_semana12.png`
- `B2_costo_gestionable.png`
- `B3_sensibilidad_costo.png`

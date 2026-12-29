# Trabajo Bebidas del Maipo S.A.

**Autoras:** Maytte Almuna, Macarena Campos, Darlyn Jerez y Valentina Roa

Repositorio del caso de estudio **Bebidas del Maipo S.A.**, organizado por entregas:

- **Entrega 1:** control estadístico de calidad del llenado y pronóstico de demanda.
- **Entrega 2:** con esos resultados, construye y resuelve un **modelo de planificación táctica de producción (MIP)** para 13 semanas y congela el programa de la semana focal.
- **Entrega 3 (final):** programa la semana 12 y cierra el ciclo plan–programa.

## Cómo reproducir todo (un solo comando)

Requisitos: Python 3.13 y `git`.

```bash
git clone https://github.com/tipismaca/Trabajo-Bebidas-del-Maipo-SA.git
cd Trabajo-Bebidas-del-Maipo-SA
python main.py
```

`main.py` es el punto de entrada único:

- Ejecuta en orden los notebooks de las tres entregas (`Codigo/`): calidad y pronóstico → plan → programa, plan corregido, figuras y verificación.
- La primera vez crea dos entornos virtuales: `.venv` con `requirements.txt` y `.venv_e1` con `requirements-e1.txt`. La Entrega 1 necesita uno propio porque `statsforecast` exige SciPy < 1.16.
- **Encadena y propaga:** cada entrega usa lo que acaba de producir la anterior. Si cambia un dato crudo o un parámetro, el cambio llega hasta el plan corregido y se actualizan las tablas de la Entrega 1, el plan y la ficha de la Entrega 2 (`parte_c`) y todos los resultados de la Entrega 3. Las tablas `parte_a` y `parte_b` de la Entrega 2 se actualizan desde su notebook; si nada cambia, los resultados publicados se reproducen.
- Deja un log por etapa en `logs/` y un resumen de la última corrida en `logs/resumen_cadena.csv`.
- La cadena completa tarda alrededor de 45 minutos.

| Para ejecutar… | Comando |
|---|---|
| Solo la Entrega 3, desde el plan publicado de la Entrega 2 | `python main.py --etapas e3` |
| En Google Colab, sin entornos virtuales | `python main.py --sin-venv` |

Los parámetros de la Entrega 3 (calendarios, costos, malla de ATCS, pedido urgente, solver) se editan en `config/parametros_e3.json`. En todas las etapas se usa semilla 42 y un hilo en los solvers.

## Entregas

| Entrega | Tema | Notebook | Abrir en Colab |
|---|---|---|---|
| 1 | Calidad de llenado (cartas de control, capacidad, merma, sobrellenado) y pronóstico de demanda por SKU | `Codigo/CasodeEstudio.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudio.ipynb) |
| 2 | Plan táctico de producción (MIP) a 13 semanas, comparación con lote por lote, sensibilidad y programa de la semana 12 | `Codigo/CasodeEstudioE2.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudioE2.ipynb) |
| 3 | Programación de la semana 12, reglas de despacho, pedido urgente, brecha de preparaciones y plan corregido | `Codigo/CasodeEstudioE3.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudioE3.ipynb) |

## Estructura del repositorio

```
Trabajo-Bebidas-del-Maipo-SA/
├── main.py                        # Punto de entrada único (todas las entregas)
├── requirements.txt               # Entorno de las Entregas 2 y 3 (versiones fijadas)
├── requirements-e1.txt            # Entorno de la Entrega 1 (versiones fijadas)
├── logs/                          # Registro de cada etapa de la cadena (log completo y resumen_cadena.csv)
├── config/
│   └── parametros_e3.json         # Calendarios, costos y parámetros de la Entrega 3
├── src/                           # Dos ayudantes de main.py para ejecutar notebooks (ejecutar_notebook.py, exportar_e2.py)
├── Codigo/
│   ├── CasodeEstudio.ipynb        # Entrega 1
│   ├── CasodeEstudioE2.ipynb      # Entrega 2
│   └── CasodeEstudioE3.ipynb      # Entrega 3 (todo el código, sección por sección)
├── Datos_crudos/                  # Datos originales del caso (no se modifican)
│   ├── maestro_sku.csv            # 9 SKU, línea, familia, formato, tasas y costos
│   ├── inventario_inicial.csv     # Inventario inicial, nivel de servicio y lote mínimo
│   ├── capacidad_horizonte.csv    # Horas regulares/extra de L1, L2 y mezcla por semana
│   ├── setups_cip.csv             # Horas y costo de limpieza CIP entre familias
│   ├── compromisos_semana_focal.csv  # Pedidos en firme de la semana 12
│   └── demanda_semanal.csv, calidad_llenado.csv, calidad_atributos.csv,
│       especificaciones_calidad.csv, metadatos.json
└── Resultados/
    ├── Entrega_1/
    │   ├── parte_1c/              # Traspaso a la Entrega 2 (insumos del MIP)
    │   └── figuras/, tablas_imagen/ y tablas CSV de las partes A y B
    ├── Entrega_2/
    │   ├── parte_a/               # Formulación: balance, cotas M, capacidad, SS, horas extra, terminal, pedidos
    │   ├── parte_b/               # Solvers, lote por lote, sensibilidad, cuadro de mando y preparación promedio
    │   ├── parte_c/               # Programa congelado de la semana 12, corrida definitiva, registro y logs
    │   ├── Figuras/               # Gráficos de la Entrega 2
    │   └── indice_resultados.csv  # Índice de cada archivo
    └── Entrega_3/
        ├── tablas/                # Turnos, reglas, programa, pedido urgente, brecha, plan corregido, costos
        ├── figuras/               # Figuras del informe y la presentación
        ├── logs/                  # Logs de Gurobi
        ├── traspaso/              # Plan definitivo de la Entrega 2 y plan corregido (JSON)
        └── cifras.json            # Cifras principales y las tres quejas de la gerencia
```

---

## Entrega 3: Secuenciamiento y cierre del ciclo

Todo el código está en `Codigo/CasodeEstudioE3.ipynb`, ordenado como el enunciado:

| Sección | Contenido |
|---|---|
| 0–1 | Configuración, datos, preparaciones (CIP + formato), trabajos, calendario y verificador independiente |
| A0 | Comparación de seis calendarios de turnos, calidad por turno y estado inicial de las líneas |
| A1–A2 | Clasificación α\|β\|γ y modelo exacto (sucesor inmediato, Gurobi) |
| A3 | Reglas de despacho (EDD, WSPT, ATCS, ATCS + inserción, campañas, orden de la Entrega 2) frente al modelo; malla de parámetros de ATCS |
| A4 | Carta Gantt (una fila por actividad) y horario del programa |
| A5 | Pedido urgente del miércoles: reprogramación, costo de la interrupción (envasado y mezcladora) y alternativa con inventario |
| B1–B4 | Brecha de preparación, diagnóstico, corrección del modelo de la Entrega 2 (iterada) y costo de la desconexión |
| B5 | Cuánto de la desconexión se evita solo encadenando el orden de cada semana |
| C | Cifras de las tres quejas de la gerencia y parte recuperable de calidad y merma |
| Final | Figuras para la presentación y verificación de los programas publicados |

Al inicio del notebook, el interruptor `RECALCULAR` elige entre dos modos:

- **Mostrar los resultados publicados** en `Resultados/Entrega_3`. Toma unos segundos.
- **Resolver todo de nuevo con Gurobi.** Toma entre 20 y 30 minutos. `main.py` siempre usa este modo.

Resultados principales (semana 12):

- Programa óptimo: 15 pedidos a tiempo, 11,6 h de preparación y 5,0 h extra, CLP 1,69 MM.
- La Entrega 2 suponía 6,6 h de preparación.
- Con las preparaciones reales, el plan de la Entrega 2 cuesta CLP 11,20 MM más en 13 semanas; CLP 4,49 MM se evitan sin cambiar cantidades, solo encadenando el orden de cada semana.
- El plan corregido presupuesta desde el inicio las horas extra de cada semana. Su menor costo (CLP 0,57 MM) es comparable a la tolerancia del solver.

---

## Entrega 2: Planificación táctica de producción

### Insumos heredados de la Entrega 1

El modelo lee los archivos de `Resultados/Entrega_1/parte_1c/`:

| Archivo | Uso en el MIP |
|---|---|
| `merma_por_linea.csv` | Merma ρ por línea → rendimiento φ = 1 − ρ (cajas vendibles por caja bruta) |
| `sobrellenado_por_formato.csv` | Litros extra por caja → consumo de mezcla y costo de sobrellenado |
| `traspaso_entrega2.csv` | Demanda pronosticada d̂ᵢₜ por SKU y semana (13 semanas) |
| `sigma_error_acumulado_lead_time.csv` | σ del error acumulado de 2 semanas → stock de seguridad |

La integridad de estos insumos se comprueba con su huella SHA-256 al inicio del notebook.

### Contenido del notebook

**Parte A – Formulación**
- **A1** Balance de inventario con atraso (backlog) y merma.
- **A2** Variables binarias de preparación y enlace q ≤ M·y con cota M justificada.
- **A3** Capacidad de envasado en L1 y L2 con CIP entre familias y cambios de formato.
- **A4** Stock de seguridad SS = z(α)·σ, con período de protección de 2 semanas (revisión semanal + 1 semana de jarabe).
- **A5** Horas extra acotadas y con costo.
- **A6** Lote mínimo y capacidad de mezcla con 1 semana de anticipación del jarabe.
- **A7** Restricción de fin de horizonte (stock final exigido).
- **A8** Pedidos en firme de la semana 12.

**Parte B – Resolución y análisis**
- **B1** Resolución con CBC, HiGHS y Gurobi en igualdad de condiciones (1 hilo, semilla 42, límite 900 s, brecha 0,5 %). El plan base es el verificado de menor costo.
- **B2** Comparación con una política de referencia **lote por lote** capacitada, con el plan base y con la corrida definitiva (B2c).
- **B3** Sensibilidad: capacidad de mezcla ±10 %, nivel de servicio ±0,02 y penalidad de atraso ×0,5 y ×2.
- **B4** Cuadro de mando del plan base (costos, servicio, utilización, horas extra y decisión marginal).
- **B5** Variante con tiempo de preparación promedio en lugar de la mejor ruta de limpieza.

**Parte C – Corrida definitiva y programa congelado de la semana 12 (14/12/2026)**
- **Corrida definitiva con Gurobi.** Refina el plan de CBC: arranque desde CBC, brecha 0,05 % y parada por trabajo realizado, para que sea reproducible.
- **Programa congelado.** SKU, línea, cajas brutas y vendibles frente a los compromisos, y horas de CIP y de cambio de formato por línea.
- **Ficha `corrida_definitiva.json`.** Guarda la huella SHA-256 de cada archivo.

### Ejecutar solo la Entrega 2 en Google Colab

1. Abre el notebook con el enlace **Abrir** de la tabla de entregas.
2. Ejecuta *Entorno de ejecución → Ejecutar todas*.
   - La primera celda clona este repositorio en una **revisión fija** (`abcc584…`).
   - Comprueba que los datos no hayan cambiado.
   - Instala las librerías con las versiones exactas.
3. La sensibilidad (B3) resuelve 6 escenarios completos; para omitirla, cambia `EJECUTAR_SENSIBILIDAD = False`.
4. Gurobi funciona con la licencia restringida incluida en `gurobipy`, suficiente para el tamaño de este caso.
5. La última celda sube los resultados a GitHub. Solo es para el equipo y pide un token; fuera de Colab no sube nada.

## Reproducibilidad

| Parámetro | Valor |
|---|---|
| Datos de la Entrega 2 | Con `main.py`: `Datos_crudos/` y el traspaso recién generado. En Colab: revisión fija `abcc58420776bcce18b5bd094cda3b04e877854f` |
| Semilla e hilos | 42 y 1 hilo en todos los solvers |
| Plan base de la Entrega 2 | CBC 2.10.3 (PuLP 2.9.0), límite 900 s, brecha 0,5 % |
| Corrida definitiva de la Entrega 2 | Gurobi 14.0.0, brecha 0,05 %, `WorkLimit` 1800 · CLP 1.008.966.137 |
| Programa de la semana 12 (Entrega 3) | Gurobi 14.0.0, brecha 0 % |
| Plan corregido (Entrega 3) | Gurobi 14.0.0, brecha 0,05 %, iterado hasta que ninguna semana necesita más horas extra de las presupuestadas |
| Python | 3.13 |

Cada corrida de la Entrega 2 queda registrada en `Resultados/Entrega_2/parte_c/registro_corridas.csv` (estado, objetivo, cota, brecha y tiempo), con su log en `parte_c/logs/`. Las corridas de la Entrega 3 dejan su log en `Resultados/Entrega_3/logs/`.

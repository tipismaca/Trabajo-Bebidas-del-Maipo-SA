# Trabajo Bebidas del Maipo S.A.

**Autoras:** Maytte Almuna, Macarena Campos, Darlyn Jerez y Valentina Roa

Repositorio del caso de estudio **Bebidas del Maipo S.A.**, organizado por entregas. La **Entrega 1** cubrió el control estadístico de calidad del llenado y el pronóstico de demanda; la **Entrega 2** usa esos resultados para construir y resolver un **modelo de planificación táctica de producción (MIP)** para un horizonte de 13 semanas, y para congelar el programa de la semana focal; la **Entrega 3** (final) programa la semana 12 y cierra el ciclo plan–programa.

## Cómo reproducir todo (un solo comando)

```bash
python main.py
```

Encadena calidad → pronóstico → plan → programa → plan corregido → figuras → verificación, crea los entornos
(`requirements.txt` y `requirements-e1.txt`) y deja un log por etapa en `logs/`. Tarda cerca de 30 minutos en un equipo de 2 núcleos.
Solo la Entrega 3, desde el plan publicado: `python main.py --etapas e3 figuras verificar`.
Se probó con Python 3.13. Parámetros editables: `config/parametros_e3.json`. Semilla 42, un hilo en los solvers.

**Entrega 3** (`Codigo/CasodeEstudioE3.ipynb`):

| Módulo | Contenido |
|---|---|
| `src/u4_secuencia.py` | Instancia, calendario, modelo exacto y reglas de despacho |
| `src/u4_analisis.py` | Turnos, comparación de reglas y pedido urgente |
| `src/u4_cierre.py` | Brecha, corrección del modelo de la Entrega 2 y costo de la desconexión |
| `src/u4_verificador.py`, `src/verificar_programa.py` | Verificadores independientes del solver |
| `src/u4_figuras.py` | Figuras de la presentación (`Resultados/Entrega_3/figuras/`) |
| `Resultados/Entrega_3/` | Tablas, figuras, logs, planes de traspaso y `cifras.json` |

---

| Entrega | Tema | Notebook | Abrir en Colab |
|---|---|---|---|
| 1 | Calidad de llenado (cartas de control, capacidad, merma, sobrellenado) y pronóstico de demanda por SKU | `Codigo/CasodeEstudio.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudio.ipynb) |
| **2** | **Plan táctico de producción (MIP) a 13 semanas, comparación con lote por lote, sensibilidad y programa de la semana 12** | `Codigo/CasodeEstudioE2.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudioE2.ipynb) |
| 3 | Programación de la semana 12, reglas de despacho, pedido urgente, brecha de preparaciones y plan corregido | `Codigo/CasodeEstudioE3.ipynb` | [Abrir](https://colab.research.google.com/github/tipismaca/Trabajo-Bebidas-del-Maipo-SA/blob/main/Codigo/CasodeEstudioE3.ipynb) |

---

## Estructura del repositorio

```
Trabajo-Bebidas-del-Maipo-SA/
├── Codigo/
│   ├── CasodeEstudio.ipynb        # Entrega 1
│   └── CasodeEstudioE2.ipynb      # Entrega 2
├── Datos_crudos/                  # Datos originales del caso (no se modifican)
│   ├── maestro_sku.csv            # 9 SKU, línea, familia, formato, tasas y costos
│   ├── inventario_inicial.csv     # Inventario inicial, nivel de servicio y lote mínimo
│   ├── capacidad_horizonte.csv    # Horas regulares/extra de L1, L2 y mezcla por semana
│   ├── setups_cip.csv             # Horas y costo de limpieza CIP entre familias
│   ├── compromisos_semana_focal.csv  # Pedidos en firme de la semana 12
│   ├── demanda_semanal.csv, calidad_llenado.csv, calidad_atributos.csv,
│   ├── especificaciones_calidad.csv, metadatos.json
├── Resultados/
│   ├── Entrega_1/
│   │   ├── parte_1c/              # Traspaso a la Entrega 2 (insumos del MIP)
│   │   ├── figuras/, tablas_imagen/  y tablas CSV de las partes A y B
│   └── Entrega_2/
│       ├── parte_a/               # Formulación: balance, cotas M, capacidad, SS, horas extra, terminal, pedidos
│       ├── parte_b/               # Resolución, comparación con lote por lote, sensibilidad y cuadro de mando
│       ├── parte_c/               # Programa congelado de la semana 12
│       ├── registro/              # Logs de CBC, configuracion.json y registro_corridas.csv
│       ├── Figuras/               # Gráficos PNG
│       └── indice_resultados.csv  # Índice de cada archivo y su contenido
├── requirements.txt
└── README.md
```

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
- **B1** Resolución con CBC, HiGHS y Gurobi en igualdad de condiciones (1 hilo, semilla 42, límite 900 s, brecha 0,5 %). Se elige el plan verificado de menor costo.
- **B2** Comparación con una política de referencia **lote por lote** capacitada.
- **B3** Sensibilidad: capacidad de mezcla ±10 %, nivel de servicio ±0,02 y penalidad de atraso ×0,5 y ×2.
- **B4** Cuadro de mando del plan base (costos, servicio, utilización, horas extra y decisión marginal).
- **B5** Variante con tiempo de preparación promedio en lugar de la mejor ruta de limpieza.

**Parte C – Programa congelado de la semana 12 (14/12/2026)**
- SKU, línea, cajas brutas y vendibles frente a los compromisos, y horas de CIP y cambio de formato por línea.

---

## Cómo ejecutar el código

### Opción 1: Google Colab (recomendada)

1. Abre el notebook de la entrega con el enlace **Abrir** de la tabla del inicio.
2. Ejecuta las celdas en orden, de la primera a la última (*Entorno de ejecución → Ejecutar todas*).
3. La primera celda clona este repositorio en una **revisión fija** (`abcc584…`), comprueba que los datos no hayan cambiado e instala las librerías con las versiones exactas. No es necesario subir archivos.
4. Los resultados (tablas, gráficos y cuadro de mando) aparecen bajo cada celda.

> **Notas**
> - La sensibilidad (B3) resuelve 6 escenarios completos. Con el límite de 900 s por escenario puede tardar cerca de 1 hora en el peor caso; en la corrida publicada tomó unos 10 minutos. Para omitirla, cambia `EJECUTAR_SENSIBILIDAD = False`.
> - Gurobi funciona con la licencia restringida incluida en `gurobipy`, suficiente para el tamaño de este caso.
> - **No ejecutes la última celda** (subida a GitHub): es solo para el equipo y requiere un token de acceso.

### Opción 2: Ejecución local (Jupyter, VS Code, etc.)

Requiere Python 3.13 y `git` instalado (el notebook clona el repositorio en la revisión fija).

```bash
git clone https://github.com/tipismaca/Trabajo-Bebidas-del-Maipo-SA.git
cd Trabajo-Bebidas-del-Maipo-SA
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter notebook Codigo/CasodeEstudioE2.ipynb   # requiere: pip install notebook
```

Las versiones de `requirements.txt` son las registradas en `Resultados/Entrega_2/registro/configuracion.json`. La Entrega 1 usa `statsforecast`, que no es compatible con la versión de SciPy de la Entrega 2; si quieres reproducirla localmente, usa un entorno aparte (las instrucciones están al final de `requirements.txt`).

### Reproducibilidad

| Parámetro | Valor |
|---|---|
| Revisión de datos | `abcc58420776bcce18b5bd094cda3b04e877854f` |
| Semilla | 42 |
| Límite de tiempo por corrida | 900 s |
| Brecha objetivo | 0,5 % |
| Hilos | 1 |
| Python / PuLP / CBC | 3.13.18 / 2.9.0 / 2.10.3 |

Cada corrida queda registrada en `Resultados/Entrega_2/registro/registro_corridas.csv` (estado, objetivo, cota, brecha y tiempo), con su log de CBC en la misma carpeta.
a_2/registro/registro_corridas.csv` (estado, objetivo, cota, brecha y tiempo), con su log de CBC en la misma carpeta.

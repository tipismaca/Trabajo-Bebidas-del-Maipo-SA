#!/usr/bin/env python3
"""Punto de entrada único: calidad → pronóstico → plan → programa → plan corregido → figuras → verificación.

    python main.py                     # cadena completa (crea los entornos la primera vez)
    python main.py --etapas e3         # solo la Entrega 3, desde el plan publicado de la Entrega 2
Cada etapa ejecuta el notebook de su entrega (Codigo/) y deja su log en logs/.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import venv
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
TRABAJO, LOGS = RAIZ / "trabajo", RAIZ / "logs"
SALIDA = RAIZ / "Resultados/Entrega_3"
ETAPAS = ("e1", "e2", "e3")


def interprete(nombre, requisitos, propio):
    if propio:
        return sys.executable
    carpeta = RAIZ / nombre
    py = carpeta / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    listo = carpeta / ".listo"
    if not listo.exists():
        print(f"  creando entorno {nombre} ({requisitos})", flush=True)
        venv.create(carpeta, with_pip=True)
        subprocess.run([str(py), "-m", "pip", "install", "-q", "-r", str(RAIZ / requisitos)], check=True)
        listo.touch()
    return str(py)


def correr(etapa, comando, env_extra=None):
    LOGS.mkdir(exist_ok=True)
    log = LOGS / f"{etapa}.log"
    t0 = time.time()
    print(f"▶ {etapa} …", flush=True)
    with log.open("w", encoding="utf-8") as f:
        r = subprocess.run([str(c) for c in comando], cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT,
                           env=dict(os.environ, PYTHONHASHSEED="42", MPLBACKEND="Agg", **(env_extra or {})))
    estado = "ok" if r.returncode == 0 else "FALLÓ"
    print(f"  {etapa}: {estado} en {time.time()-t0:.0f} s · {log.relative_to(RAIZ)}", flush=True)
    if r.returncode:
        print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]))
        sys.exit(r.returncode)


def preparar_copia(destino):
    """Copia local del repositorio (con historial) para los notebooks, sin depender de la red."""
    if not destino.exists() and (RAIZ / ".git").exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", str(RAIZ), str(destino)], check=True)


def revisar_traspaso_e1(carpeta):
    import csv
    for nombre in ("traspaso_entrega2", "merma_por_linea", "sobrellenado_por_formato",
                   "sigma_error_acumulado_lead_time"):
        a = list(csv.reader((carpeta / f"{nombre}.csv").open(encoding="utf-8")))
        b = list(csv.reader((RAIZ / f"Resultados/Entrega_1/parte_1c/{nombre}.csv").open(encoding="utf-8")))
        assert len(a) == len(b), f"{nombre}: distinto número de filas"
        for fa, fb in zip(a, b):
            assert len(fa) == len(fb), f"{nombre}: distinto número de columnas"
            for x, y in zip(fa, fb):
                try:
                    assert abs(float(x) - float(y)) <= 1e-6 * max(1.0, abs(float(y))), f"{nombre}: {x} ≠ {y}"
                except ValueError:
                    assert x == y, f"{nombre}: {x!r} ≠ {y!r}"
        print(f"  traspaso E1→E2 {nombre}.csv: coincide")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--etapas", nargs="+", choices=ETAPAS, default=list(ETAPAS))
    ap.add_argument("--sin-venv", action="store_true", help="usar el intérprete actual (p. ej. Google Colab)")
    args = ap.parse_args()
    py = interprete(".venv", "requirements.txt", args.sin_venv)

    if "e1" in args.etapas:
        py1 = interprete(".venv_e1", "requirements-e1.txt", args.sin_venv)
        preparar_copia(TRABAJO / "e1/Trabajo-Bebidas-del-Maipo-SA")
        correr("etapa1_calidad_pronostico", [py1, "src/ejecutar_notebook.py", "Codigo/CasodeEstudio.ipynb",
                                             TRABAJO / "e1", "--omitir", "21"])
        revisar_traspaso_e1(TRABAJO / "e1/resultados_entrega1/parte_1c")

    plan = SALIDA / "traspaso/plan_e2_definitivo.json"
    if "e2" in args.etapas:
        preparar_copia(TRABAJO / "e2/BdM_datos_abcc5842")
        correr("etapa2_plan", [py, "src/ejecutar_notebook.py", "Codigo/CasodeEstudioE2.ipynb", TRABAJO / "e2",
                               "--omitir", "36", "--anexo", RAIZ / "src/exportar_e2.py"])
        nuevo = json.loads((TRABAJO / "plan_e2_definitivo.json").read_text(encoding="utf-8"))
        publicado = json.loads((RAIZ / "Resultados/Entrega_2/parte_c/corrida_definitiva.json").read_text(encoding="utf-8"))
        print(f"  costo del plan: {nuevo['objetivo']:,.0f} CLP (publicado: {publicado['objetivo_clp']:,.0f})")
        plan.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TRABAJO / "plan_e2_definitivo.json", plan)

    if "e3" in args.etapas:
        # El notebook de la Entrega 3 contiene todo el código: programa, reglas, pedido urgente, plan corregido,
        # cifras, figuras y verificación. Aquí se ejecuta completo recalculando todo (BDM_RECALCULAR=1).
        preparar_copia(TRABAJO / "e2/BdM_datos_abcc5842")
        correr("etapa3_entrega_final", [py, "src/ejecutar_notebook.py", "Codigo/CasodeEstudioE3.ipynb", TRABAJO / "e3"],
               env_extra={"BDM_RAIZ": str(RAIZ), "BDM_RECALCULAR": "1"})
        ejecutado = TRABAJO / "e3/CasodeEstudioE3_ejecutado.ipynb"
        print(f"  notebook ejecutado: {ejecutado.relative_to(RAIZ)} · resultados en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()

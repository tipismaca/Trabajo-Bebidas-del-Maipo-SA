#!/usr/bin/env python3
"""Punto de entrada único: calidad → pronóstico → plan → programa → plan corregido → figuras → verificación.

    python main.py                     # cadena completa (crea los entornos la primera vez)
    python main.py --etapas e3         # solo la Entrega 3, desde el plan publicado de la Entrega 2
Cada etapa ejecuta el notebook de su entrega (Codigo/) con lo que produjo la anterior y deja su log en logs/;
logs/resumen_cadena.csv resume la última corrida. Si cambian los datos crudos o un parámetro, el cambio se
propaga por toda la cadena y se actualizan los archivos publicados en Resultados/.
"""
import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
import venv
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
TRABAJO, LOGS = RAIZ / "trabajo", RAIZ / "logs"
E1, SALIDA = RAIZ / "Resultados/Entrega_1", RAIZ / "Resultados/Entrega_3"
DATOS = TRABAJO / "datos"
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


def anotar(etapa, estado, segundos, detalle=""):
    """Registro de cada etapa: una fila por etapa con su última ejecución."""
    LOGS.mkdir(exist_ok=True)
    ruta, filas = LOGS / "resumen_cadena.csv", {}
    if ruta.exists():
        filas = {f["etapa"]: f for f in csv.DictReader(ruta.open(encoding="utf-8"))}
    filas[etapa] = dict(etapa=etapa, estado=estado, segundos=f"{segundos:.0f}",
                        termino_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"), detalle=detalle)
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["etapa", "estado", "segundos", "termino_utc", "detalle"])
        w.writeheader()
        w.writerows(filas[k] for k in sorted(filas))


def correr(etapa, comando, env_extra=None):
    LOGS.mkdir(exist_ok=True)
    log = LOGS / f"{etapa}.log"
    t0 = time.time()
    print(f"▶ {etapa} …", flush=True)
    with log.open("w", encoding="utf-8") as f:
        r = subprocess.run([str(c) for c in comando], cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT,
                           env=dict(os.environ, PYTHONHASHSEED="42", MPLBACKEND="Agg", **(env_extra or {})))
    seg = time.time() - t0
    print(f"  {etapa}: {'ok' if r.returncode == 0 else 'FALLÓ'} en {seg:.0f} s · {log.relative_to(RAIZ)}", flush=True)
    if r.returncode:
        anotar(etapa, "falló", seg)
        print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-25:]))
        sys.exit(r.returncode)
    return seg


def iguales(nuevo, publicado, tol=1e-6):
    """Compara dos CSV celda a celda, con tolerancia numérica."""
    if not publicado.exists():
        return False
    a, b = (list(csv.reader(p.open(encoding="utf-8"))) for p in (nuevo, publicado))
    if [len(f) for f in a] != [len(f) for f in b]:
        return False
    for x, y in ((x, y) for fa, fb in zip(a, b) for x, y in zip(fa, fb)):
        try:
            if abs(float(x) - float(y)) > tol * max(1.0, abs(float(y))):
                return False
        except ValueError:
            if x != y:
                return False
    return True


def preparar_datos():
    """Carpeta de trabajo que leen las Entregas 1 y 2: datos crudos + traspaso vigente de la Entrega 1."""
    shutil.rmtree(DATOS, ignore_errors=True)
    shutil.copytree(RAIZ / "Datos_crudos", DATOS / "Datos_crudos")
    shutil.copytree(E1 / "parte_1c", DATOS / "Resultados/Entrega_1/parte_1c")


def propagar_e1(salida):
    """Publica lo que cambió en la Entrega 1. Diferencias de redondeo (≤ 1e-6) conservan el archivo publicado."""
    cambios = []
    for nuevo in sorted(salida.rglob("*.csv")):
        if "auditoria" in nuevo.name:            # solo registra tiempos de cómputo, que cambian en cada corrida
            continue
        rel = nuevo.relative_to(salida)
        if not iguales(nuevo, E1 / rel):
            (E1 / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(nuevo, E1 / rel)
            cambios.append(rel.as_posix())
    traspaso = [c for c in cambios if c.startswith("parte_1c/")]
    print(f"  traspaso E1→E2: {'cambió ' + ', '.join(traspaso) if traspaso else 'coincide con el publicado'}")
    return f"{len(cambios)} tablas actualizadas; traspaso {'actualizado' if traspaso else 'sin cambios'}"


def propagar_e2(plan):
    """El plan que acaba de resolver la Entrega 2 pasa a la Entrega 3; si cambió, también su ficha y programa."""
    ficha = RAIZ / "Resultados/Entrega_2/parte_c/corrida_definitiva.json"
    nuevo = json.loads((TRABAJO / "plan_e2_definitivo.json").read_text(encoding="utf-8"))
    publicado = json.loads(ficha.read_text(encoding="utf-8"))["objetivo_clp"]
    igual = abs(nuevo["objetivo"] - publicado) < 1.0
    print(f"  costo del plan: {nuevo['objetivo']:,.0f} CLP (publicado: {publicado:,.0f}) · {'coincide' if igual else 'cambió: se propaga'}")
    if not igual:
        for f in (DATOS / "Resultados/Entrega_2/parte_c").iterdir():
            shutil.copy(f, ficha.parent / f.name)
    plan.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(TRABAJO / "plan_e2_definitivo.json", plan)
    return f"CLP {nuevo['objetivo']:.0f} · {'igual al publicado' if igual else 'plan actualizado'}"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--etapas", nargs="+", choices=ETAPAS, default=list(ETAPAS))
    ap.add_argument("--sin-venv", action="store_true", help="usar el intérprete actual (p. ej. Google Colab)")
    args = ap.parse_args()
    py = interprete(".venv", "requirements.txt", args.sin_venv)

    preparar_datos()
    entorno = {"BDM_DATOS": str(DATOS)}

    if "e1" in args.etapas:
        py1 = interprete(".venv_e1", "requirements-e1.txt", args.sin_venv)
        nombre = "etapa1_calidad_pronostico"
        seg = correr(nombre, [py1, "src/ejecutar_notebook.py", "Codigo/CasodeEstudio.ipynb", TRABAJO / "e1", "--omitir", "21"], entorno)
        anotar(nombre, "ok", seg, propagar_e1(TRABAJO / "e1/resultados_entrega1"))
        preparar_datos()

    if "e2" in args.etapas:
        nombre = "etapa2_plan"
        seg = correr(nombre, [py, "src/ejecutar_notebook.py", "Codigo/CasodeEstudioE2.ipynb", TRABAJO / "e2",
                              "--omitir", "36", "--anexo", RAIZ / "src/exportar_e2.py"], entorno)
        anotar(nombre, "ok", seg, propagar_e2(SALIDA / "traspaso/plan_e2_definitivo.json"))

    if "e3" in args.etapas:
        # El notebook de la Entrega 3 contiene todo el código: programa, reglas, pedido urgente, plan corregido,
        # cifras, figuras y verificación. Aquí se ejecuta completo recalculando todo (BDM_RECALCULAR=1).
        nombre = "etapa3_programa_y_plan_corregido"
        seg = correr(nombre, [py, "src/ejecutar_notebook.py", "Codigo/CasodeEstudioE3.ipynb", TRABAJO / "e3"],
                     dict(entorno, BDM_RAIZ=str(RAIZ), BDM_RECALCULAR="1"))
        q = json.loads((SALIDA / "cifras.json").read_text(encoding="utf-8"))
        anotar(nombre, "ok", seg, f"programa CLP {q['base']['costo_total_clp']:.0f} · plan corregido CLP {q['objetivo_corregido']:.0f}"
                                  f" · desconexión CLP {q['quejas']['desconexion_horizonte_clp']:.0f}")
        ejecutado = TRABAJO / "e3/CasodeEstudioE3_ejecutado.ipynb"
        print(f"  notebook ejecutado: {ejecutado.relative_to(RAIZ)} · resultados en {SALIDA.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()

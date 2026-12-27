"""Ejecuta un notebook de una entrega en una carpeta de trabajo, sin modificar el original.

Solo se omiten las órdenes de Colab (!, %) y las celdas que publican en GitHub.
Uso: python src/ejecutar_notebook.py NOTEBOOK CARPETA [--omitir 21] [--anexo archivo.py]
"""
import argparse
import os
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("notebook")
    ap.add_argument("carpeta")
    ap.add_argument("--omitir", type=int, nargs="*", default=[])
    ap.add_argument("--anexo", help="código que se ejecuta al final para exportar resultados")
    a = ap.parse_args()

    nb = nbformat.read(a.notebook, as_version=4)
    celdas = []
    for n, celda in enumerate(nb.cells):
        if celda.cell_type != "code" or n in a.omitir:
            continue
        lineas = [l for l in celda.source.split("\n") if not l.lstrip().startswith(("!", "%"))]
        celda.source = "\n".join(lineas) or "pass"
        celda.outputs = []
        celdas.append(celda)
    if a.anexo:
        celdas.append(nbformat.v4.new_code_cell(Path(a.anexo).read_text(encoding="utf-8")))
    nb.cells = celdas

    destino = Path(a.carpeta).resolve()
    destino.mkdir(parents=True, exist_ok=True)
    os.environ["MPLBACKEND"] = "module://matplotlib_inline.backend_inline"
    cliente = NotebookClient(nb, timeout=None, kernel_name="python3",
                             resources={"metadata": {"path": str(destino)}})
    try:
        cliente.execute()
    finally:
        nbformat.write(nb, destino / (Path(a.notebook).stem + "_ejecutado.ipynb"))


if __name__ == "__main__":
    sys.exit(main())

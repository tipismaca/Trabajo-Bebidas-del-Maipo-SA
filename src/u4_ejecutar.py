"""Entrega 3: corre las partes A, B y C y deja todas las cifras en Resultados/Entrega_3/."""
import argparse
import json
import shutil
import subprocess
import time
from pathlib import Path

import pandas as pd

from .u4_secuencia import LINEAS, DIAS, Calendario, Datos, resolver_exacto
from .u4_analisis import (analisis_turnos, comparar_estado_inicial, comparar_reglas, programa_optimo,
                          reprogramar_urgente, totales)
from .u4_cierre import cerrar_ciclo, costo_desconexion, diagnostico_brecha, matriz_cip

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "Resultados/Entrega_3"


def segmentos(ops, cal, extra, escenario):
    filas = []
    for o in ops:
        for dia, a, b, es_extra in cal.tramos(o["ini"], o["fin"], extra):
            filas.append(dict(escenario=escenario, linea=o["linea"], tipo=o["tipo"], id=o["id"], sku=o["sku"],
                              dia=dia, dia_nombre=DIAS[dia], hora_ini=a, hora_fin=b, hora_extra=es_extra,
                              ini_trabajo_h=o["ini"], fin_trabajo_h=o["fin"]))
    return filas


def calidad_por_turno(datos):
    a = pd.read_csv(datos.raiz / "Datos_crudos/calidad_atributos.csv")
    g = a.groupby("turno")[["n_defectuosas", "n_inspeccionadas"]].sum()
    defect = 100 * g.n_defectuosas / g.n_inspeccionadas
    l = pd.read_csv(datos.raiz / "Datos_crudos/calidad_llenado.csv")
    l["sobre_mL"] = l.volumen_mL - 1000 * l.formato_L
    sob = l[l.linea == "L2"].groupby("turno").sobre_mL.mean()
    return pd.DataFrame({"defectuosos_pct": defect, "sobrellenado_L2_mL": sob}).reset_index()


def cifras_quejas(datos, plan, horizonte):
    """Un número por cada queja de la gerencia (calidad, pronóstico, capacidad)."""
    e1 = datos.raiz / "Resultados/Entrega_1"
    cand = sorted(e1.rglob("A5_sobrellenado_por_sku.csv"))
    sob = pd.read_csv(cand[0])
    rho = sob["Línea"].map(1 - pd.Series({i: datos.phi[i] for i in datos.maestro.index})
                          .groupby(datos.maestro.linea_envasado).first())
    merma = float((rho.values * sob["Cajas/año proxy ventas"].values
                   * datos.maestro.loc[sob.SKU, "costo_variable_caja_clp"].values).sum())
    sigma = pd.read_csv(e1 / "parte_1c/sigma_error_acumulado_lead_time.csv")
    sigma = sigma[sigma["L"] == 2].set_index("sku").sigma_error_acumulado
    from scipy.stats import norm
    inv = pd.read_csv(datos.raiz / "Datos_crudos/inventario_inicial.csv").set_index("sku")
    reserva = float(sum(norm.ppf(inv.nivel_servicio_objetivo[i]) * sigma[i]
                        * datos.maestro.costo_inventario_caja_semana_clp[i] * 52 for i in sigma.index))
    return dict(sobrellenado_clp_anio=float(sob["Costo anual (CLP)"].sum()), merma_clp_anio=merma,
                stock_seguridad_por_error_pronostico_clp_anio=reserva,
                desconexion_horizonte_clp=float(horizonte.costo_horizonte_clp.iloc[1] - horizonte.costo_horizonte_clp.iloc[0]),
                ahorro_corregir_horizonte_clp=float(horizonte.costo_horizonte_clp.iloc[1] - horizonte.costo_horizonte_clp.iloc[2]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(SALIDA / "traspaso/plan_e2_definitivo.json"))
    ap.add_argument("--trabajo", default=str(RAIZ / "trabajo/e2"), help="carpeta donde corre el modelo de E2")
    ap.add_argument("--calendario", help="fuerza el calendario base de parametros_e3.json")
    args = ap.parse_args(argv)
    t0 = time.time()
    tablas, logs = SALIDA / "tablas", SALIDA / "logs"
    for d in (tablas, logs, SALIDA / "traspaso"):
        d.mkdir(parents=True, exist_ok=True)

    def guardar(df, nombre, indice=False):
        df.to_csv(tablas / f"{nombre}.csv", index=indice, encoding="utf-8")

    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    datos = Datos(RAIZ, plan)
    if args.calendario:
        datos.cfg["calendario_base"] = args.calendario
    clave = datos.cfg["calendario_base"]

    print("A1 · turnos", flush=True)
    turnos, programas = analisis_turnos(datos)
    guardar(turnos, "A_turnos")
    guardar(calidad_por_turno(datos), "A_calidad_por_turno")
    guardar(comparar_estado_inicial(datos, clave), "A_estado_inicial")
    print("A2 · programa exacto (con log)", flush=True)
    base = programa_optimo(datos, clave, log_dir=logs)

    print("A3 · reglas de despacho", flush=True)
    reglas, prog_reglas = comparar_reglas(datos, base)
    guardar(reglas, "A_reglas")
    segs, pedidos = [], []
    for nombre, prog in prog_reglas.items():
        for l in LINEAS:
            e = prog[l]
            if "no_cabe" in e:
                continue
            segs += segmentos(e["ops"], e["cal"], e["extra"], nombre)
            pedidos.append(e["detalle"].assign(escenario=nombre, linea=l))

    print("A4 · pedido urgente", flush=True)
    urg = reprogramar_urgente(datos, base)
    m = urg["mejor"]
    segs += segmentos(m["ops"], m["cal"], m["extra"], "Con pedido urgente")
    pedidos.append(m["detalle"].assign(escenario="Con pedido urgente", linea=m["linea"]))
    guardar(urg["desplazadas"], "A_urgente_desplazadas")
    excedente = sum(t.cajas_brutas for t in base[m["linea"]]["trabajos"]
                    if t.sku == urg["urgente"].sku and not t.es_pedido) * datos.phi[urg["urgente"].sku]
    guardar(pd.DataFrame([dict(urg["costo"], modo=m["modo"], atrasadas=m["kpi"]["atrasadas"],
                               excedente_planificado_cajas=excedente, fallas="; ".join(m["kpi"]["fallas"]))]),
            "A_urgente_costo")
    guardar(pd.DataFrame(segs), "A_programas")
    guardar(pd.concat(pedidos, ignore_index=True), "A_pedidos")
    guardar(pd.DataFrame([dict(linea=l, calendario=clave, estado_inicial=base[l]["estado"],
                               horas_regulares_dia="/".join(f"{v:g}" for v in base[l]["cal"].R.values()),
                               tope_extra_dia="/".join(f"{v:g}" for v in base[l]["cal"].E.values()),
                               **{f"extra_{DIAS[d]}": v for d, v in base[l]["extra"].items()},
                               **{k: v for k, v in base[l]["kpi"].items() if k != "fallas"},
                               fallas="; ".join(base[l]["kpi"]["fallas"]),
                               **{f"solver_{k}": v for k, v in base[l]["solver"].items()}) for l in LINEAS]),
            "A_resumen_optimo")

    print("B1 · brecha", flush=True)
    guardar(diagnostico_brecha(datos, base), "B_brecha")
    guardar(matriz_cip(datos), "B_matriz_cip", indice=True)

    print("B2 · corrección del modelo de la Entrega 2 y re-solución (puede tardar)", flush=True)
    trabajo = Path(args.trabajo)
    trabajo.mkdir(parents=True, exist_ok=True)
    cierre = cerrar_ciclo(datos, plan, base, RAIZ / "Codigo/CasodeEstudioE2.ipynb", trabajo, logs)
    nuevo = cierre["plan"]
    (SALIDA / "traspaso/plan_corregido.json").write_text(json.dumps(nuevo, indent=1), encoding="utf-8")
    guardar(cierre["historia"], "B_iteraciones")
    semana, horizonte = costo_desconexion(datos, plan, base, cierre)
    guardar(semana, "B_costo_semana12")
    guardar(horizonte, "B_costo_horizonte")
    guardar(pd.DataFrame([dict(componente=k, plan_e2_clp=plan["costos"].get(k), plan_corregido_clp=v)
                          for k, v in nuevo["costos"].items()]), "B_costos_modelo")
    guardar(pd.DataFrame([dict(sku=k.split("|")[0], semana=int(k.split("|")[1]), plan_e2=plan["q"][k],
                               plan_corregido=nuevo["q"][k]) for k in plan["q"]]), "B_produccion_plan_vs_corregido")
    guardar(pd.DataFrame([dict(linea=l, semana=t, extra_e2=plan["X"][f"{l}|{t}"], extra_corregido=nuevo["X"][f"{l}|{t}"],
                               reserva_h=cierre["delta"][l, t]) for l in LINEAS for t in range(1, 14)]),
            "B_horas_extra")
    segs = []
    for l in LINEAS:
        e = cierre["programa"][l]
        segs += segmentos(e["ops"], e["cal"], e["extra"], "Plan corregido")
    guardar(pd.DataFrame(segs), "B_programa_corregido")

    print("C · cifras para la recomendación", flush=True)
    cifras = dict(calendario=clave, base=totales(base), corregido=totales(cierre["programa"]),
                  quejas=cifras_quejas(datos, plan, horizonte), objetivo_e2=plan["objetivo"],
                  objetivo_corregido=nuevo["objetivo"], brecha_solver_corregido=nuevo["brecha"],
                  verificador_e2_fallas=nuevo["verificador_e2"])
    (SALIDA / "cifras.json").write_text(json.dumps(cifras, indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"Entrega 3 lista en {time.time()-t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()

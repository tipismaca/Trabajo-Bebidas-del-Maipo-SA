"""Parte B: cierre del ciclo. Lee el modelo de la Entrega 2 desde su propio cuaderno (sin copiarlo),
corrige su capacidad y lo vuelve a resolver."""
import contextlib
import io
import json
import os
from pathlib import Path

import pandas as pd
import pulp

from .u4_secuencia import LINEAS, Calendario, Datos, construir_programa, resolver_exacto
from .u4_analisis import programa_optimo, totales

CELDAS_MODELO = (4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26)


def cargar_modelo_e2(cuaderno, trabajo):
    """Ejecuta las celdas de datos, restricciones, costos y verificador de la Entrega 2."""
    celdas = json.loads(Path(cuaderno).read_text(encoding="utf-8"))["cells"]
    ns, previo = {"__name__": "modelo_e2", "display": lambda *a, **k: None}, os.getcwd()
    os.chdir(trabajo)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            for i in CELDAS_MODELO:
                codigo = "".join(l for l in celdas[i]["source"] if not l.lstrip().startswith(("%", "!")))
                codigo = codigo.replace("from IPython.display import display", "")
                codigo = codigo.replace("from IPython.display import HTML, update_display",
                                        "HTML = str; update_display = lambda *a, **k: None")
                exec(compile(codigo, f"E2[celda {i}]", "exec"), ns)
        ns["RAIZ_ABS"] = str(Path(ns["RAIZ"]).resolve())
    finally:
        os.chdir(previo)
    return ns


# ------------------------------------------------------------------ diagnóstico
def preparacion_supuesta(datos, ruta, linea):
    return sum(datos.s(linea, a, b) for a, b in zip(ruta, ruta[1:]))


def diagnostico_brecha(datos, programa):
    """Descompone la brecha: lo que E2 supuso, el arranque de semana y los cortes por fechas."""
    filas = []
    for l in LINEAS:
        cal, estado, ruta = programa[l]["cal"], programa[l]["estado"], datos.ruta(l, datos.t)
        supuesto = preparacion_supuesta(datos, ruta, l)
        # Misma semana con un solo lote por SKU y sin fechas: aísla el efecto del estado inicial
        lotes = {}
        for t in programa[l]["trabajos"]:
            lotes.setdefault(t.sku, []).append(t)
        unicos = [type(ts[0])(f"LOTE-{s}", s, l, sum(t.cajas_brutas for t in ts), sum(t.horas for t in ts))
                  for s, ts in lotes.items()]
        seq, _, _ = resolver_exacto(datos, l, unicos, cal, estado, objetivo="costo")
        previo, sin_fechas = estado, 0.0
        for t in seq:
            sin_fechas += datos.s(l, previo, t.sku)
            previo = t.sku
        real = programa[l]["kpi"]["horas_prep"]
        filas.append(dict(linea=l, supuesto_e2_h=supuesto, arranque_semana_h=sin_fechas - supuesto,
                          fechas_dentro_de_semana_h=real - sin_fechas, requerido_h=real, brecha_h=real - supuesto))
    return pd.DataFrame(filas)


def matriz_cip(datos):
    fam = ("CIT", "FUN", "NEC")
    return pd.DataFrame([[datos.cip[a, b] for b in fam] for a in fam], index=fam, columns=fam)


# ------------------------------------------------------------------ corrección
def preparacion_entre_semanas(datos, semanas):
    """Cambio omitido al pasar de una semana a la siguiente, según las rutas de E2."""
    delta = {}
    for l in LINEAS:
        for t in semanas:
            previo, ruta = datos.estado_inicial(l, t), datos.ruta(l, t)
            delta[l, t] = datos.s(l, previo, ruta[0]) if ruta and previo else 0.0
    return delta


def resolver_corregido(ns, datos, delta, inicio, etiqueta, registro):
    """Capacidad corregida:  Σ q/r + CIP + formato + δ_lt ≤ H_regular + X."""
    cfg = datos.cfg["correccion_e2"]
    m, V, C = ns["construir_modelo"](con_terminal=True)
    for (l, t), d in delta.items():
        m.constraints[f"cap_env_{l}_{t}"].constant += d
    for var in m.variables():
        if var.name in inicio and inicio[var.name] is not None:
            var.setInitialValue(inicio[var.name])
    solver = pulp.GUROBI(msg=True, warmStart=True, gapRel=cfg["brecha"], timeLimit=cfg["limite_s"],
                         Threads=1, Seed=42, WorkLimit=cfg["trabajo"], LogToConsole=0,
                         LogFile=str(Path(registro) / f"gurobi_{etiqueta}.log"))
    m.solve(solver)
    assert pulp.LpStatus[m.status] == "Optimal" or m.solverModel.SolCount, "plan corregido sin solución"
    objetivo, cota = pulp.value(m.objective), m.solverModel.ObjBound
    fallas = ns["verificar"](V, True, etiqueta, objetivo)
    sol = {n: {k: x.varValue for k, x in V[n].items()} for n in ("q", "I", "B", "E", "X", "XM")}
    rutas = {f"{l}|{t}": list(ns["RUTAS"][l][r]) for (l, r, t), w in V["ruta"].items() if (w.varValue or 0) > 0.5}
    for (l, t), d in delta.items():
        horas = (sum(sol["q"][i, t] / ns["RATE"][i] for i in ns["SKUS"] if ns["LINEA"][i] == l)
                 + preparacion_supuesta(datos, rutas.get(f"{l}|{t}", []), l) + d)
        assert horas <= ns["HREG"][l, t] + sol["X"][l, t] + 0.01, f"capacidad corregida violada en {l} semana {t}"
    plan = {"solver": "Gurobi", "objetivo": objetivo, "cota": cota, "brecha": (objetivo - cota) / objetivo,
            "costos": {k: pulp.value(e) for k, e in C.items()},
            "q": {f"{i}|{t}": v for (i, t), v in sol["q"].items()},
            "I": {f"{i}|{t}": v for (i, t), v in sol["I"].items()},
            "X": {f"{l}|{t}": v for (l, t), v in sol["X"].items()},
            "XM": {str(t): v for t, v in sol["XM"].items()},
            "atraso_cajas": sum(sol["B"].values()), "reserva_cajas": sum(sol["E"].values()),
            "rutas": rutas, "verificador_e2": [str(f) for f in (fallas or [])]}
    return plan, {var.name: var.varValue for var in m.variables()}


def cerrar_ciclo(datos, plan_e2, programa, cuaderno_e2, trabajo, registro):
    """Reserva en las 13 semanas, por línea, la brecha medida en la semana focal; si alguna semana aún
    no es ejecutable, aumenta solo esa reserva y vuelve a resolver."""
    ns = cargar_modelo_e2(cuaderno_e2, trabajo)
    registro = Path(registro).resolve()
    t12 = datos.t
    otras = [t for t in range(1, 14) if t != t12]
    brecha = {l: programa[l]["kpi"]["horas_prep"] - preparacion_supuesta(datos, datos.ruta(l, t12), l) for l in LINEAS}
    reserva = {(l, t): brecha[l] for l in LINEAS for t in range(1, 14)}
    inicio, historia = {}, []
    for it in range(1, datos.cfg["correccion_e2"]["max_iteraciones"] + 1):
        delta = dict(reserva)
        cwd = os.getcwd()
        os.chdir(trabajo)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                plan, inicio = resolver_corregido(ns, datos, delta, inicio, f"plan_corregido_{it}", registro)
        finally:
            os.chdir(cwd)
        nuevos = Datos(datos.raiz, plan)
        prog = programa_optimo(nuevos, programa["L1"]["cal"].clave)
        medida = {l: prog[l]["kpi"]["horas_prep"] - preparacion_supuesta(nuevos, nuevos.ruta(l, t12), l) for l in LINEAS}
        cabe = all(medida[l] <= delta[l, t12] + 0.01 and prog[l]["kpi"]["horas_extra"] <= plan["X"][f"{l}|{t12}"] + 0.05
                   and not prog[l]["kpi"]["fallas"] for l in LINEAS)
        # En las demás semanas la ruta puede haber cambiado: el cambio de arranque real debe caber
        real = preparacion_entre_semanas(nuevos, otras)
        deficit = {}
        for l in LINEAS:
            for t in otras:
                usado = (sum(plan["q"][f"{i}|{t}"] / ns["RATE"][i] for i in ns["SKUS"] if ns["LINEA"][i] == l)
                         + preparacion_supuesta(nuevos, nuevos.ruta(l, t), l) + real[l, t])
                falta = usado - ns["HREG"][l, t] - plan["X"][f"{l}|{t}"]
                if falta > 0.01:
                    deficit[l, t] = falta
        cabe = cabe and not deficit
        t = totales(prog)
        historia.append(dict(iteracion=it, **{f"delta_{l}_h": delta[l, t12] for l in LINEAS},
                             **{f"medida_{l}_h": medida[l] for l in LINEAS},
                             **{f"extra_plan_{l}_h": plan["X"][f"{l}|{t12}"] for l in LINEAS},
                             **{f"extra_programa_{l}_h": prog[l]["kpi"]["horas_extra"] for l in LINEAS},
                             objetivo_clp=plan["objetivo"], brecha_pct=100 * plan["brecha"],
                             atrasadas=t["atrasadas"], semanas_no_ejecutables=len(deficit),
                             converge=cabe))
        print(f"  iteración {it}: " + ", ".join(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v}"
                                              for k, v in historia[-1].items() if k != "objetivo_clp")
              + f" · déficit {{{', '.join(f'{l}-s{t}: {v:.2f}' for (l, t), v in deficit.items())}}}", flush=True)
        if cabe:
            break
        for l in LINEAS:
            reserva[l, t12] = max(reserva[l, t12], medida[l])
        for clave, falta in deficit.items():
            reserva[clave] += falta
    assert cabe, "el plan corregido no quedó ejecutable en las iteraciones permitidas"
    return dict(plan=plan, datos=nuevos, programa=prog, historia=pd.DataFrame(historia), delta=delta)


# ------------------------------------------------------------------ costo de la desconexión
def costo_setups_rutas(datos, plan, delta_semanas):
    """Costo de las preparaciones entre semanas (CIP + formato) que el modelo no cobraba."""
    total = 0.0
    d = Datos(datos.raiz, plan)
    for l in LINEAS:
        for t in delta_semanas:
            previo, ruta = d.estado_inicial(l, t), d.ruta(l, t)
            if ruta and previo:
                total += d.setup(l, previo, ruta[0])[2]
    return total


def costo_desconexion(datos, plan_e2, programa, cierre):
    """Semana 12: lo que E2 presupuestó, lo que cuesta ejecutarlo y lo que cuesta el plan corregido."""
    t = datos.t
    filas = []
    for nombre, plan, d, prog in (("Plan E2 presupuestado", plan_e2, datos, None),
                                  ("Plan E2 ejecutado en planta", plan_e2, datos, programa),
                                  ("Plan corregido ejecutado", cierre["plan"], cierre["datos"], cierre["programa"])):
        if prog is None:
            prep = sum(d.setup(l, a, b)[2] for l in LINEAS for a, b in zip(d.ruta(l, t), d.ruta(l, t)[1:]))
            horas = sum(preparacion_supuesta(d, d.ruta(l, t), l) for l in LINEAS)
            extra = sum(plan["X"][f"{l}|{t}"] for l in LINEAS)
            multa = 0.0
        else:
            k = totales(prog)
            prep, horas, extra, multa = k["costo_prep_clp"], k["horas_prep"], k["horas_extra"], k["multa_clp"]
        tarifa = programa["L1"]["cal"].tarifa
        filas.append(dict(escenario=nombre, horas_preparacion=horas, horas_extra=extra, costo_preparacion_clp=prep,
                          costo_horas_extra_clp=extra * tarifa, multas_clp=multa,
                          total_semana12_clp=prep + extra * tarifa + multa))
    semana = pd.DataFrame(filas)

    horizonte = pd.DataFrame([
        _horizonte("Plan E2 según su modelo", datos, plan_e2, None),
        _horizonte("Plan E2 con las preparaciones reales", datos, plan_e2, programa),
        _horizonte("Plan corregido con las preparaciones reales", cierre["datos"], cierre["plan"], cierre["programa"]),
    ])
    return semana, horizonte


def horas_extra_reales(datos, plan, programa):
    """Horas extra de envasado que exige ejecutar un plan en cada línea y semana.

    Semana focal: las del programa secuenciado. Resto: producción + preparaciones de la ruta + cambio de
    arranque, por sobre las horas regulares."""
    filas = []
    for l in LINEAS:
        for t in range(1, 14):
            if t == datos.t:
                horas = programa[l]["kpi"]["horas_extra"]
            else:
                ruta, previo = datos.ruta(l, t), datos.estado_inicial(l, t)
                uso = sum(datos.lote(i, t) / datos.maestro.tasa_envasado_cajas_h[i]
                          for i in datos.maestro.index[datos.maestro.linea_envasado == l])
                uso += preparacion_supuesta(datos, ruta, l) + (datos.s(l, previo, ruta[0]) if ruta and previo else 0)
                horas = max(0.0, uso - datos.capacidad.loc[t, f"horas_{l}_regular"])
            tope = datos.capacidad.loc[t, f"horas_{l}_extra_max"]
            assert horas <= tope + 0.01, f"{l} semana {t}: el plan no es ejecutable ({horas:.1f} h extra)"
            filas.append(dict(linea=l, semana=t, horas_extra=horas))
    return pd.DataFrame(filas)


def _horizonte(nombre, datos, plan, programa):
    presupuestadas = sum(plan["X"].values())
    if programa is None:
        return dict(escenario=nombre, horas_extra_envasado=presupuestadas, preparaciones_no_vistas_clp=0.0,
                    ajuste_horas_extra_clp=0.0, costo_horizonte_clp=plan["objetivo"])
    tarifa = programa["L1"]["cal"].tarifa
    reales = float(horas_extra_reales(datos, plan, programa).horas_extra.sum())
    # preparaciones que el modelo no cobraba: arranques de semana y lotes partidos de la semana focal
    setups = costo_setups_rutas(datos, plan, [t for t in range(2, 14) if t != datos.t])
    en_modelo = sum(datos.setup(l, a, b)[2] for l in LINEAS
                    for a, b in zip(datos.ruta(l, datos.t), datos.ruta(l, datos.t)[1:]))
    setups += sum(programa[l]["kpi"]["costo_prep_clp"] for l in LINEAS) - en_modelo
    ajuste = (reales - presupuestadas) * tarifa
    return dict(escenario=nombre, horas_extra_envasado=reales, preparaciones_no_vistas_clp=setups,
                ajuste_horas_extra_clp=ajuste, costo_horizonte_clp=plan["objetivo"] + setups + ajuste)

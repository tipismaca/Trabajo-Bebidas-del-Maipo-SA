"""Parte A: turnos, modelo exacto, reglas de despacho y robustez ante el pedido urgente."""
from dataclasses import replace

import pandas as pd

from .u4_secuencia import (LINEAS, REGLAS, Calendario, Trabajo, construir_programa, extra_optimo,
                           hora_decimal, resolver_exacto)
from .u4_verificador import indicadores, verificar_programa


def evaluar(datos, linea, ops, cal, extra, trabajos, estado):
    res, det = indicadores(datos, linea, ops, cal, extra, trabajos, estado)
    res["fallas"] = verificar_programa(datos, linea, ops, cal, extra, estado, trabajos)
    res["horas_noche"] = horas_nocturnas(ops, cal, extra)
    return res, det


def horas_nocturnas(ops, cal, extra):
    total = 0.0
    for o in ops:
        for _, a, b, _ in cal.tramos(o["ini"], o["fin"], extra):
            for k in (0, 24):
                total += max(0.0, min(b, k + 6) - max(a, k)) + max(0.0, min(b, k + 30) - max(a, k + 22))
    return total / 1.0


def programa_optimo(datos, clave=None, log_dir=None, trabajos=None, limpias=False):
    """Programa exacto de ambas líneas para un calendario."""
    res = {}
    for l in LINEAS:
        tr = trabajos[l] if trabajos else datos.trabajos(l)
        cal, estado = Calendario(datos, l, clave), None if limpias else datos.estado_inicial(l)
        seq, extra, info = resolver_exacto(datos, l, tr, cal, estado,
                                           log=(log_dir / f"gurobi_{l}.log") if log_dir else None)
        ops = construir_programa(datos, l, seq, cal, extra, estado)
        kpi, det = evaluar(datos, l, ops, cal, extra, tr, estado)
        res[l] = dict(trabajos=tr, cal=cal, estado=estado, secuencia=seq, extra=extra, ops=ops,
                      kpi=kpi, detalle=det, solver=info)
    return res


def totales(prog):
    claves = ["suma_wT", "multa_clp", "atrasadas", "horas_cip", "horas_formato", "horas_prep", "horas_extra",
              "costo_prep_clp", "costo_extra_clp", "costo_total_clp", "horas_noche"]
    t = {k: sum(prog[l]["kpi"][k] for l in prog) for k in claves}
    ultimo = max(prog, key=lambda l: prog[l]["kpi"]["cmax_h"])
    t["cmax_h"] = prog[ultimo]["kpi"]["cmax_h"]
    t["cmax_reloj"] = prog[ultimo]["kpi"]["cmax_reloj"]
    t["factible"] = all(not prog[l]["kpi"]["fallas"] for l in prog)
    return t


def analisis_turnos(datos):
    filas, programas = [], {}
    for clave, c in datos.cfg["calendarios"].items():
        prog = programa_optimo(datos, clave)
        programas[clave] = prog
        t = totales(prog)
        filas.append(dict(calendario=clave, descripcion=c["nombre"], atrasadas=t["atrasadas"],
                          suma_wT=t["suma_wT"], horas_extra=t["horas_extra"], horas_prep=t["horas_prep"],
                          horas_noche=t["horas_noche"], costo_total_clp=t["costo_total_clp"],
                          termina=t["cmax_reloj"], factible=t["factible"]))
    return pd.DataFrame(filas), programas


def comparar_estado_inicial(datos, clave=None):
    """Caso base (lo último que se envasó en la semana 11) frente al supuesto de líneas limpias de E2."""
    filas = []
    for nombre, limpias in (("Cierre real de la semana 11 (caso base)", False), ("Líneas limpias (supuesto E2)", True)):
        prog = programa_optimo(datos, clave, limpias=limpias)
        for l in LINEAS:
            k = prog[l]["kpi"]
            filas.append(dict(caso=nombre, linea=l, estado_inicial=prog[l]["estado"] or "limpia", atrasadas=k["atrasadas"],
                              horas_prep=k["horas_prep"], horas_extra=k["horas_extra"], costo_total_clp=k["costo_total_clp"]))
    return pd.DataFrame(filas)


def horas_requeridas(datos, linea, secuencia, estado, cal):
    previo, prep, prod = estado, 0.0, 0.0
    for t in secuencia:
        prep += datos.s(linea, previo, t.sku)
        prod += t.horas
        previo = t.sku
    tope = cal.horas_maximas
    return dict(orden=list(secuencia), horas_prep=prep, horas_totales=prep + prod, exceso=max(0.0, prep + prod - tope))


def comparar_reglas(datos, exacto, clave=None):
    filas, programas = [], {}
    for nombre, regla in list(REGLAS.items()) + [("Modelo exacto", None)]:
        prog = {}
        for l in LINEAS:
            e = exacto[l]
            if regla is None:
                prog[l] = e
                continue
            tr, cal, estado = e["trabajos"], e["cal"], e["estado"]
            seq = regla(datos, l, tr, cal, estado)
            extra = extra_optimo(datos, l, seq, cal, estado)
            if extra is None:          # ni con todas las horas extra cabe en la semana
                prog[l] = dict(no_cabe=True, **horas_requeridas(datos, l, seq, estado, cal))
                continue
            ops = construir_programa(datos, l, seq, cal, extra, estado)
            kpi, det = evaluar(datos, l, ops, cal, extra, tr, estado)
            prog[l] = dict(trabajos=tr, cal=cal, estado=estado, secuencia=seq, extra=extra, ops=ops,
                           kpi=kpi, detalle=det)
        programas[nombre] = prog
        if any("no_cabe" in prog[l] for l in LINEAS):
            req = {l: horas_requeridas(datos, l, prog[l]["secuencia"] if "secuencia" in prog[l] else prog[l]["orden"],
                                       exacto[l]["estado"], exacto[l]["cal"]) for l in LINEAS}
            filas.append(dict(regla=nombre, factible=False, horas_prep=sum(r["horas_prep"] for r in req.values()),
                              horas_sobre_capacidad=sum(r["exceso"] for r in req.values()),
                              observaciones="no cabe en la semana ni con todas las horas extra"))
            continue
        t = totales(prog)
        t["factible"] = not any("capacidad" in f or "fuera de tope" in f for l in LINEAS for f in prog[l]["kpi"]["fallas"])
        t["observaciones"] = "; ".join(f for l in LINEAS for f in prog[l]["kpi"]["fallas"])
        filas.append(dict(regla=nombre, **t))
    return pd.DataFrame(filas), programas


# ---------------------------------------------------------------- pedido urgente
def reprogramar_urgente(datos, base):
    u = datos.cfg["pedido_urgente"]
    linea = datos.maestro.loc[u["sku"], "linea_envasado"]
    e = base[linea]
    cal, extra = e["cal"], e["extra"]
    t0 = cal.limite(u["llega_dia"], hora_decimal(u["llega_hora"]), extra)
    tasa = datos.maestro.loc[u["sku"], "tasa_envasado_cajas_h"]
    bruto = u["cajas"] / datos.phi[u["sku"]]
    urgente = Trabajo(u["orden"], u["sku"], linea, bruto, bruto / tasa, u["cliente"], u["cajas"], u["dia"],
                      hora_decimal(u["hora"]), float(u["multa_clp_h"]), u["multa_clp_h"] / 26000)
    por_id = {t.id: t for t in e["trabajos"]}

    congeladas = [o for o in e["ops"] if o["ini"] < t0 - 1e-6]
    ultima = congeladas[-1]
    opciones = []
    for modo in ("terminar el bloque en curso", "interrumpir el bloque en curso"):
        fijas = [dict(o) for o in congeladas]
        piezas = {o["id"]: por_id[o["id"]] for o in fijas if o["tipo"] == "producción"}
        pendientes = [t for t in e["trabajos"] if t.id not in piezas]
        inicio, estado = max(ultima["fin"], t0), ultima["sku"]
        en_curso = ultima["tipo"] == "producción" and ultima["fin"] > t0 + 1e-6
        if modo.startswith("interrumpir"):
            if not en_curso:
                continue
            t = por_id[ultima["id"]]
            hecho = t0 - ultima["ini"]
            f = hecho / t.horas
            parte = replace(t, horas=hecho, cajas_brutas=t.cajas_brutas * f, cajas=t.cajas * f, dia=0, multa=0.0, peso=0.0)
            resto = replace(t, id=t.id + " (resto)", horas=t.horas - hecho, cajas_brutas=t.cajas_brutas * (1 - f),
                            cajas=t.cajas * (1 - f))
            piezas[t.id] = parte
            pendientes.append(resto)
            fijas[-1].update(fin=t0, cajas_brutas=parte.cajas_brutas)
            inicio = t0
        nuevos = pendientes + [urgente]
        fijo = {d: extra[d] for d in range(1, u["llega_dia"])}
        lib = [t0 if t.id == urgente.id else 0.0 for t in nuevos]
        try:
            seq, extra2, _ = resolver_exacto(datos, linea, nuevos, cal, estado, objetivo="costo", inicio=inicio,
                                             extra_fijo=fijo, liberacion=lib)
        except (AssertionError, AttributeError):
            continue
        nuevas_ops = construir_programa(datos, linea, seq, cal, extra2, estado, inicio=inicio)
        ops = fijas + nuevas_ops
        todos = list(piezas.values()) + nuevos
        # si la pieza interrumpida ya traía fecha, el compromiso se controla en el "resto"
        kpi, det = evaluar(datos, linea, ops, cal, extra2, todos, e["estado"])
        opciones.append(dict(modo=modo, ops=ops, extra=extra2, kpi=kpi, detalle=det, trabajos=todos,
                             cal=cal, estado=e["estado"], t0=t0, linea=linea))
    mejor = min(opciones, key=lambda o: (bool(o["kpi"]["fallas"]), o["kpi"]["costo_total_clp"]))

    def terminos(ops, extra):
        res = {}
        for o in ops:
            if o["tipo"] == "producción":
                d, _, h, _ = cal.tramos(o["ini"], o["fin"], extra)[-1]
                res[o["id"].replace(" (resto)", "")] = (d, h, o["sku"])
        return res

    antes, despues = terminos(e["ops"], extra), terminos(mejor["ops"], mejor["extra"])
    det = mejor["detalle"].assign(orden=lambda x: x.orden.str.replace(" (resto)", "", regex=False)).set_index("orden")
    movidas = []
    for o, (d1, h1, sku) in despues.items():
        if o in antes:
            d0, h0, _ = antes[o]
            corr = (d1 - d0) * 24 + h1 - h0
            if abs(corr) > 0.01:
                movidas.append(dict(orden=o, sku=sku, antes_dia=d0, antes_hora=h0, despues_dia=d1, despues_hora=h1,
                                    corrimiento_h=corr, incumple=bool(o in det.index and det.loc[o, "tardanza_h"].max() > 0)))
    k0, k1 = e["kpi"], mejor["kpi"]
    costo = dict(
        horas_prep_adicionales=k1["horas_prep"] - k0["horas_prep"],
        costo_prep_adicional_clp=k1["costo_prep_clp"] - k0["costo_prep_clp"],
        horas_extra_adicionales=k1["horas_extra"] - k0["horas_extra"],
        costo_extra_adicional_clp=k1["costo_extra_clp"] - k0["costo_extra_clp"],
        multa_adicional_clp=k1["multa_clp"] - k0["multa_clp"],
        costo_interrupcion_clp=k1["costo_total_clp"] - k0["costo_total_clp"],
        horas_envasado_urgente=urgente.horas,
    )
    return dict(mejor=mejor, opciones=opciones, costo=costo, desplazadas=pd.DataFrame(movidas), urgente=urgente)

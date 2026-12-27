"""Verificador independiente del solver: recalcula todo desde el programa (lista de operaciones).

No importa gurobipy ni lee variables del modelo.
"""
import pandas as pd

TOL = 1e-4


def verificar_programa(datos, linea, ops, cal, extra, estado, trabajos, inicio=0.0, liberaciones=None):
    fallas, previo, reloj = [], estado, inicio
    ops = sorted(ops, key=lambda o: (o["ini"], o["fin"]))
    # 1. no solapamiento
    for a, b in zip(ops, ops[1:]):
        if b["ini"] < a["fin"] - TOL:
            fallas.append(f"solapamiento {a['id']} / {b['id']}")
    # 2. preparaciones asimétricas entre productos consecutivos
    pendiente = []
    for o in ops:
        if o["tipo"] != "producción":
            pendiente.append(o)
            continue
        cip, fmt, _ = datos.setup(linea, previo, o["sku"])
        hecho = {k: sum(p["fin"] - p["ini"] for p in pendiente if p["tipo"] == k) for k in ("CIP", "formato")}
        if abs(hecho["CIP"] - cip) > TOL or abs(hecho["formato"] - fmt) > TOL:
            fallas.append(f"preparación {previo}>{o['sku']}: requiere CIP {cip} + formato {fmt}, hay {hecho}")
        if pendiente and pendiente[-1]["fin"] > o["ini"] + TOL:
            fallas.append(f"{o['id']} empieza antes de terminar su preparación")
        previo, pendiente = o["sku"], []
    # 3. cada trabajo una vez, con su duración completa
    hechos = {o["id"]: o for o in ops if o["tipo"] == "producción"}
    if sorted(hechos) != sorted(t.id for t in trabajos):
        fallas.append("faltan o sobran trabajos")
    for t in trabajos:
        o = hechos.get(t.id)
        if o and abs((o["fin"] - o["ini"]) - t.horas) > TOL:
            fallas.append(f"{t.id}: duración distinta a su tasa de envasado")
        if o and liberaciones and o["ini"] < liberaciones.get(t.id, 0) - TOL:
            fallas.append(f"{t.id}: comienza antes de su liberación")
    # 4. turnos y capacidad
    for d in cal.dias:
        if extra[d] < -TOL or extra[d] > cal.E[d] + TOL:
            fallas.append(f"día {d}: horas extra fuera de tope")
    disponible = sum(cal.R[d] + extra[d] for d in cal.dias)
    if ops and ops[-1]["fin"] > disponible + TOL:
        fallas.append(f"capacidad: termina en {ops[-1]['fin']:.2f} h de {disponible:.2f} h disponibles")
    # 5. lote mínimo por corrida
    minimos = pd.read_csv(datos.raiz / "Datos_crudos/inventario_inicial.csv").set_index("sku")["lote_minimo_cajas"]
    corrida, anterior = 0.0, estado
    prods = [o for o in ops if o["tipo"] == "producción"]
    for k, o in enumerate(prods):
        corrida = corrida + o["cajas_brutas"] if o["sku"] == anterior else o["cajas_brutas"]
        anterior = o["sku"]
        termina = k + 1 == len(prods) or prods[k + 1]["sku"] != o["sku"]
        continua_de_antes = inicio > 0 or o["sku"] == estado
        if termina and corrida < minimos[o["sku"]] - 0.5 and not continua_de_antes:
            fallas.append(f"{o['sku']}: corrida de {corrida:.0f} cajas bajo el lote mínimo")
    return fallas


def indicadores(datos, linea, ops, cal, extra, trabajos, estado):
    """Σ w_j T_j, C_max, atrasos y costos recalculados desde el programa."""
    por_id = {t.id: t for t in trabajos}
    detalle = []
    for o in ops:
        t = por_id.get(o["id"])
        if not t or not t.es_pedido:
            continue
        lim = cal.limite(t.dia, t.hora, extra)
        tard = max(0.0, o["fin"] - lim)
        dia, _, hora, _ = cal.tramos(o["ini"], o["fin"], extra)[-1]
        reloj = max(0.0, (dia - t.dia) * 24 + hora - t.hora)
        detalle.append(dict(orden=t.id, sku=t.sku, cliente=t.cliente, cajas=t.cajas, peso=t.peso,
                            entrega_dia=t.dia, entrega_hora=t.hora, termina_dia=dia, termina_hora=hora,
                            tardanza_h=tard if tard > TOL else 0.0, atraso_reloj_h=reloj if tard > TOL else 0.0,
                            multa_clp=t.multa * tard if tard > TOL else 0.0,
                            holgura_h=lim - o["fin"]))
    detalle = pd.DataFrame(detalle)
    preps = [o for o in ops if o["tipo"] != "producción"]
    costo_prep = 0.0
    previo = estado
    for o in ops:
        if o["tipo"] == "producción":
            costo_prep += datos.setup(linea, previo, o["sku"])[2]
            previo = o["sku"]
    horas_extra = sum(extra.values())
    fin = max(o["fin"] for o in ops)
    res = dict(
        suma_wT=float((detalle.peso * detalle.tardanza_h).sum()) if len(detalle) else 0.0,
        multa_clp=float(detalle.multa_clp.sum()) if len(detalle) else 0.0,
        atrasadas=int((detalle.tardanza_h > TOL).sum()) if len(detalle) else 0,
        cmax_h=fin,
        horas_cip=sum(o["fin"] - o["ini"] for o in preps if o["tipo"] == "CIP"),
        horas_formato=sum(o["fin"] - o["ini"] for o in preps if o["tipo"] == "formato"),
        horas_extra=horas_extra, costo_prep_clp=costo_prep, costo_extra_clp=horas_extra * cal.tarifa,
    )
    res["horas_prep"] = res["horas_cip"] + res["horas_formato"]
    res["costo_total_clp"] = res["multa_clp"] + res["costo_prep_clp"] + res["costo_extra_clp"]
    d, _, h, _ = cal.tramos(0, fin, extra)[-1]
    res["cmax_reloj"] = f"{['Lun','Mar','Mié','Jue','Vie','Sáb'][d-1]} {int(h % 24):02d}:{int(round((h % 1) * 60)) % 60:02d}"
    return res, detalle

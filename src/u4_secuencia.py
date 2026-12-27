"""Unidad 4 · Secuenciamiento de la semana focal.

Problema por línea:  1 | s_ij, d_j, r_j, calendario | Σ w_j T_j
Dos líneas dedicadas (L1: 0,5 L; L2: 1,5 y 3,0 L) alimentadas por una mezcladora cuyo jarabe
se prepara una semana antes.
"""
from dataclasses import dataclass, replace
from itertools import permutations
import json
import math
from pathlib import Path

import gurobipy as gp
from gurobipy import GRB
import pandas as pd

LINEAS = ("L1", "L2")
DIAS = {1: "Lun", 2: "Mar", 3: "Mié", 4: "Jue", 5: "Vie", 6: "Sáb"}
ORDEN_NATURAL = ("CIT", "FUN", "NEC")


@dataclass(frozen=True)
class Trabajo:
    id: str
    sku: str
    linea: str
    cajas_brutas: float
    horas: float
    cliente: str = "A bodega"
    cajas: float = 0.0          # cajas vendibles comprometidas
    dia: int = 0                # 0 = sin fecha comprometida
    hora: float = 0.0
    multa: float = 0.0          # CLP por hora de atraso (w_j · 26.000)
    peso: float = 0.0

    @property
    def es_pedido(self):
        return self.dia > 0


class Datos:
    def __init__(self, raiz, plan):
        raiz = Path(raiz)
        self.raiz = raiz
        self.cfg = json.loads((raiz / "config/parametros_e3.json").read_text(encoding="utf-8"))
        crudos = raiz / "Datos_crudos"
        self.maestro = pd.read_csv(crudos / "maestro_sku.csv").set_index("sku")
        self.capacidad = pd.read_csv(crudos / "capacidad_horizonte.csv").set_index("t")
        self.compromisos = pd.read_csv(crudos / "compromisos_semana_focal.csv")
        cip = pd.read_csv(crudos / "setups_cip.csv")
        self.cip = {(r.familia_origen, r.familia_destino): float(r.horas_limpieza_cip) for r in cip.itertuples()}
        rho = pd.read_csv(raiz / "Resultados/Entrega_1/parte_1c/merma_por_linea.csv").set_index("linea_envasado")["rho_linea"]
        self.phi = {i: 1 - rho[self.maestro.loc[i, "linea_envasado"]] for i in self.maestro.index}
        self.plan = plan                      # solución definitiva de la Entrega 2
        self.t = self.cfg["semana_focal"]
        self.minimo = pd.read_csv(crudos / "inventario_inicial.csv").set_index("sku")["lote_minimo_cajas"].to_dict()

    # ---------- preparaciones ----------
    def fam(self, sku):
        return self.maestro.loc[sku, "familia"]

    def setup(self, linea, a, b):
        """(horas CIP, horas de formato, costo CLP) al pasar del SKU a al SKU b."""
        if a is None or a == b:
            return 0.0, 0.0, 0.0
        cip = self.cip[self.fam(a), self.fam(b)]
        distinto = self.maestro.loc[a, "formato_L"] != self.maestro.loc[b, "formato_L"]
        fmt = self.cfg["horas_cambio_formato"][linea] if distinto else 0.0
        costo = cip * self.cfg["costo_hora_cip_clp"] + (self.cfg["costo_cambio_formato_clp"] if distinto else 0)
        return cip, fmt, costo

    def s(self, linea, a, b):
        c, f, _ = self.setup(linea, a, b)
        return c + f

    # ---------- plan ----------
    def ruta(self, linea, t):
        return self.plan["rutas"].get(f"{linea}|{t}", [])

    def estado_inicial(self, linea, t=None):
        t = t or self.t
        for u in range(t - 1, 0, -1):
            if self.ruta(linea, u):
                return self.ruta(linea, u)[-1]
        return None

    def lote(self, sku, t=None):
        return self.plan["q"][f"{sku}|{t or self.t}"]

    def trabajos(self, linea):
        """Pedidos en firme (un trabajo cada uno) + excedente de cada SKU hacia bodega."""
        res = []
        for sku in sorted(self.maestro.index[self.maestro.linea_envasado == linea]):
            lote, usado = self.lote(sku), 0.0
            if lote <= 1e-6:
                continue
            tasa = self.maestro.loc[sku, "tasa_envasado_cajas_h"]
            ordenes = self.compromisos[self.compromisos.sku == sku].sort_values(["dia_comprometido", "hora_comprometida"])
            for o in ordenes.itertuples():
                bruto = o.cantidad_comprometida_cajas / self.phi[sku]
                usado += bruto
                res.append(Trabajo(o.orden, sku, linea, bruto, bruto / tasa, o.cliente,
                                   o.cantidad_comprometida_cajas, int(o.dia_comprometido),
                                   hora_decimal(o.hora_comprometida), float(o.multa_atraso_clp_h),
                                   float(o.peso_prioridad)))
            resto = lote - usado
            assert resto > -0.05, f"{sku}: el lote del plan no cubre los pedidos"
            if resto > 0.05:
                res.append(Trabajo(f"STK-{sku}", sku, linea, resto, resto / tasa))
        return res


def hora_decimal(texto):
    h, m = texto.split(":")
    return int(h) + int(m) / 60


class Calendario:
    """Ventanas diarias: R[d] horas regulares y, a continuación, hasta E[d] horas extra.

    Un calendario puede declarar las horas de cada día ("regular" y "extra") o solo el número de días,
    y entonces las horas semanales del archivo se reparten en partes iguales."""

    def __init__(self, datos, linea, clave=None, t=None):
        self.clave = clave or datos.cfg["calendario_base"]
        c = datos.cfg["calendarios"][self.clave]
        fila = datos.capacidad.loc[t or datos.t]
        self.linea, self.inicio = linea, c["inicio"]
        reg, ext = float(fila[f"horas_{linea}_regular"]), float(fila[f"horas_{linea}_extra_max"])
        if "regular" in c:
            r, e = c["regular"][linea], c["extra"][linea]
            assert abs(sum(r) - reg) < 1e-6 and sum(e) <= ext + 1e-6, "el calendario no respeta la capacidad del archivo"
        else:
            n = c["dias"][linea]
            r, e = [reg / n] * n, [ext / n] * n
        self.n = len(r)
        self.dias = range(1, self.n + 1)
        self.R = {d: float(r[d - 1]) for d in self.dias}
        self.E = {d: float(e[d - 1]) for d in self.dias}
        self.tarifa = float(fila["costo_hora_extra_L2_clp"])   # misma tarifa en L1 (supuesto E2)
        assert all(self.R[d] + self.E[d] <= 24 for d in self.dias)

    @property
    def horas_regulares(self):
        return sum(self.R.values())

    @property
    def horas_maximas(self):
        return sum(self.R.values()) + sum(self.E.values())

    def limite(self, dia, hora, extra):
        """Horas de trabajo disponibles antes del instante (día, hora)."""
        antes = sum(self.R[k] + extra[k] for k in range(1, dia))
        h = hora - self.inicio
        if h < 0:
            h += 0 if self.inicio <= 12 else 24
        return antes + min(max(h, 0.0), self.R[dia] + extra[dia])

    def tramos(self, a, b, extra):
        """Convierte el intervalo de trabajo [a, b] en segmentos (día, hora_ini, hora_fin, es_extra)."""
        base, res = 0.0, []
        for d in self.dias:
            for ini, fin, es_extra in ((base, base + self.R[d], False), (base + self.R[d], base + self.R[d] + extra[d], True)):
                x, y = max(a, ini), min(b, fin)
                if y - x > 1e-7:
                    res.append((d, self.inicio + x - base, self.inicio + y - base, es_extra))
            base += self.R[d] + extra[d]
        assert b <= base + 1e-5, "el programa excede la capacidad de la semana"
        return res


# ======================================================================
# Modelo exacto (disyuntivo con sucesor inmediato)
# ======================================================================
def resolver_exacto(datos, linea, trabajos, cal, estado, objetivo="atraso", inicio=0.0,
                    extra_fijo=None, liberacion=None, log=None, lote_minimo=True):
    """objetivo = 'atraso'  : min Σ multa·T, y en segundo nivel costo de preparación + horas extra
       objetivo = 'costo'   : min (multas + preparación + horas extra) en una sola suma."""
    J = list(range(len(trabajos)))
    N0 = -1                                     # nodo de arranque de la línea
    H = cal.horas_maximas
    cfg = datos.cfg["gurobi"]
    with gp.Env(params={"OutputFlag": 0}) as env, gp.Model(f"sec_{linea}", env=env) as m:
        m.Params.Seed, m.Params.Threads, m.Params.TimeLimit = cfg["semilla"], cfg["hilos"], cfg["limite_s"]
        m.Params.MIPGap = 0.0
        if log:
            m.Params.OutputFlag, m.Params.LogToConsole, m.Params.LogFile = 1, 0, str(log)
        arcos = [(i, j) for i in [N0] + J for j in J if i != j]
        x = m.addVars(arcos, vtype=GRB.BINARY, name="x")
        fin = m.addVars(J, vtype=GRB.BINARY, name="ultimo")
        S = m.addVars(J, lb=inicio, ub=H, name="S")
        C = m.addVars(J, lb=inicio, ub=H, name="C")
        T = m.addVars(J, lb=0.0, name="T")
        o = m.addVars(cal.dias, lb=0.0, ub=cal.E, name="extra")
        for d, v in (extra_fijo or {}).items():
            o[d].LB = o[d].UB = v

        m.addConstr(gp.quicksum(x[N0, j] for j in J) == 1)
        m.addConstrs(gp.quicksum(x[i, j] for i in [N0] + J if i != j) == 1 for j in J)
        m.addConstrs(gp.quicksum(x[j, k] for k in J if k != j) + fin[j] == 1 for j in J)
        m.addConstr(fin.sum() == 1)

        sk = [t.sku for t in trabajos]
        s0 = [datos.s(linea, estado, sk[j]) for j in J]
        smax = max([datos.s(linea, a, b) for a in sk for b in sk] + s0)
        M = H + smax
        for j in J:
            m.addConstr(C[j] == S[j] + trabajos[j].horas)
            m.addConstr(S[j] >= inicio + s0[j] - M * (1 - x[N0, j]))
            if liberacion:
                m.addConstr(S[j] >= liberacion[j])
            for i in J:
                if i != j:
                    m.addConstr(S[j] >= C[i] + datos.s(linea, sk[i], sk[j]) - M * (1 - x[i, j]))
        # Pedidos del mismo SKU en orden de entrega (rompe simetrías sin perder el óptimo)
        for i in J:
            for j in J:
                a, b = trabajos[i], trabajos[j]
                if i != j and a.sku == b.sku and a.es_pedido and b.es_pedido and (a.dia, a.hora) < (b.dia, b.hora) and a.multa >= b.multa and a.horas <= b.horas:
                    m.addConstr(C[i] <= S[j])
        # Capacidad semanal: trabajo + preparaciones caben en las horas regulares + extra
        ocupado = (inicio + gp.quicksum(t.horas for t in trabajos)
                   + gp.quicksum((s0[j] if i == N0 else datos.s(linea, sk[i], sk[j])) * x[i, j] for i, j in arcos))
        m.addConstr(ocupado <= gp.quicksum(cal.R[d] + o[d] for d in cal.dias))
        m.addConstrs(C[j] <= ocupado for j in J)
        # Fechas comprometidas expresadas en horas de trabajo disponibles
        for j, t in enumerate(trabajos):
            if not t.es_pedido:
                continue
            h = t.hora - cal.inicio
            if h < 0 and cal.inicio > 12:
                h += 24
            h = max(h, 0.0)
            antes = gp.quicksum(cal.R[d] + o[d] for d in range(1, t.dia))
            m.addConstr(T[j] >= C[j] - antes - h)
            m.addConstr(T[j] >= C[j] - antes - cal.R[t.dia] - o[t.dia])

        # Lote mínimo por corrida: partir una campaña no puede dejar tramos bajo el mínimo
        if lote_minimo:
            U = sum(t.cajas_brutas for t in trabajos)
            R = m.addVars(J, lb=0.0, name="corrida")
            for j in J:
                mismos = [i for i in J if i != j and sk[i] == sk[j]]
                m.addConstr(R[j] <= trabajos[j].cajas_brutas + gp.quicksum(U * x[i, j] for i in mismos))
                for i in mismos:
                    m.addConstr(R[j] <= trabajos[j].cajas_brutas + R[i] + U * (1 - x[i, j]))
                if sk[j] != estado:
                    cierra = fin[j] + gp.quicksum(x[j, k] for k in J if k != j and sk[k] != sk[j])
                    m.addConstr(R[j] >= datos.minimo[sk[j]] * cierra)

        atraso = gp.quicksum(t.multa * T[j] for j, t in enumerate(trabajos))
        costo_prep = gp.quicksum(datos.setup(linea, estado if i == N0 else sk[i], sk[j])[2] * x[i, j] for i, j in arcos)
        costo_extra = cal.tarifa * o.sum()
        desempate = 1e-3 * C.sum()
        if objetivo == "atraso":
            m.setObjective(atraso)
            m.optimize()
            assert m.SolCount, "sin solución factible: el programa no cabe en la semana"
            m.addConstr(atraso <= m.ObjVal + 0.5)
        m.setObjective(costo_prep + costo_extra + desempate + (atraso if objetivo == "costo" else 0))
        m.optimize()
        assert m.SolCount, "sin solución factible"

        secuencia, actual = [], N0
        while len(secuencia) < len(J):
            actual = next(j for j in J if actual != j and x[actual, j].X > 0.5)
            secuencia.append(actual)
        info = dict(estado=m.Status, brecha=m.MIPGap, tiempo_s=m.Runtime,
                    variables=m.NumVars, restricciones=m.NumConstrs)
        return [trabajos[j] for j in secuencia], {d: o[d].X for d in cal.dias}, info


# ======================================================================
# Evaluar una secuencia cualquiera (mismo criterio para reglas y modelo)
# ======================================================================
def extra_optimo(datos, linea, secuencia, cal, estado, inicio=0.0):
    """Para un orden dado, horas extra diarias que minimizan atraso y luego costo (LP)."""
    fines, reloj, previo = [], inicio, estado
    for t in secuencia:
        reloj += datos.s(linea, previo, t.sku) + t.horas
        fines.append(reloj)
        previo = t.sku
    if reloj > cal.horas_maximas + 1e-6:
        return None
    with gp.Env(params={"OutputFlag": 0}) as env, gp.Model(env=env) as m:
        o = m.addVars(cal.dias, ub=cal.E)
        T = m.addVars(len(secuencia))
        m.addConstr(reloj <= gp.quicksum(cal.R[d] + o[d] for d in cal.dias))
        for k, t in enumerate(secuencia):
            if t.es_pedido:
                h = t.hora - cal.inicio
                if h < 0 and cal.inicio > 12:
                    h += 24
                antes = gp.quicksum(cal.R[d] + o[d] for d in range(1, t.dia))
                m.addConstr(T[k] >= fines[k] - antes - max(h, 0))
                m.addConstr(T[k] >= fines[k] - antes - cal.R[t.dia] - o[t.dia])
        atraso = gp.quicksum(t.multa * T[k] for k, t in enumerate(secuencia))
        m.setObjective(atraso)
        m.optimize()
        m.addConstr(atraso <= m.ObjVal + 0.5)
        m.setObjective(o.sum())
        m.optimize()
        return {d: o[d].X for d in cal.dias}


def construir_programa(datos, linea, secuencia, cal, extra, estado, inicio=0.0):
    """Línea de tiempo (preparaciones y producciones) en horas de trabajo."""
    ops, reloj, previo = [], inicio, estado
    for t in secuencia:
        cip, fmt, _ = datos.setup(linea, previo, t.sku)
        for tipo, dur in (("CIP", cip), ("formato", fmt)):
            if dur > 0:
                ops.append(dict(linea=linea, tipo=tipo, id=f"{tipo} {previo}>{t.sku}", sku=t.sku,
                                desde=previo, ini=reloj, fin=reloj + dur))
                reloj += dur
        ops.append(dict(linea=linea, tipo="producción", id=t.id, sku=t.sku, desde=previo, ini=reloj,
                        fin=reloj + t.horas, cajas_brutas=t.cajas_brutas))
        reloj += t.horas
        previo = t.sku
    return ops


# ======================================================================
# Reglas de despacho
# ======================================================================
def _limite_nominal(t, cal):
    if not t.es_pedido:
        return cal.horas_regulares
    return cal.limite(t.dia, t.hora, {d: 0.0 for d in cal.dias})


def regla_edd(datos, linea, trabajos, cal, estado):
    return sorted(trabajos, key=lambda t: (_limite_nominal(t, cal), -t.multa, t.id))


def regla_wspt(datos, linea, trabajos, cal, estado):
    return sorted(trabajos, key=lambda t: (t.horas / t.peso if t.peso else math.inf, t.horas, t.id))


def regla_atcs(datos, linea, trabajos, cal, estado):
    k1, k2 = datos.cfg["reglas"]["atcs_k1"], datos.cfg["reglas"]["atcs_k2"]
    p_med = sum(t.horas for t in trabajos) / len(trabajos)
    todos = [datos.s(linea, a.sku, b.sku) for a in trabajos for b in trabajos if a is not b]
    s_med = sum(todos) / len(todos) or 1.0
    pendientes, seq, reloj, previo = list(trabajos), [], 0.0, estado
    while pendientes:
        def indice(t):
            holgura = max(_limite_nominal(t, cal) - t.horas - reloj, 0.0)
            peso = t.peso if t.es_pedido else 1e-6
            return (peso / t.horas * math.exp(-holgura / (k1 * p_med))
                    * math.exp(-datos.s(linea, previo, t.sku) / (k2 * s_med)))
        j = max(pendientes, key=lambda t: (indice(t), t.id))
        reloj += datos.s(linea, previo, j.sku) + j.horas
        previo = j.sku
        seq.append(j)
        pendientes.remove(j)
    return seq


def regla_campanas(datos, linea, trabajos, cal, estado):
    """Una campaña por familia en el ciclo natural CIT→FUN→NEC; dentro, por formato y fecha."""
    ini = datos.fam(estado) if estado else "NEC"
    k = (ORDEN_NATURAL.index(ini) + 1) % 3
    fams = [ORDEN_NATURAL[(k + n) % 3] for n in range(3)]
    return sorted(trabajos, key=lambda t: (fams.index(datos.fam(t.sku)), t.sku, _limite_nominal(t, cal)))


def orden_e2(datos, linea, trabajos, cal, estado):
    """El programa congelado de la Entrega 2 ejecutado tal cual: un lote completo por SKU."""
    ruta = datos.ruta(linea, datos.t)
    return sorted(trabajos, key=lambda t: (ruta.index(t.sku), _limite_nominal(t, cal)))


def mejora_insercion(datos, linea, secuencia, cal, estado):
    """Búsqueda local por inserción (clase de secuenciamiento), evaluando atraso y preparación."""
    def valor(seq):
        reloj, previo, atraso, prep = 0.0, estado, 0.0, 0.0
        for t in seq:
            prep += datos.setup(linea, previo, t.sku)[2]
            reloj += datos.s(linea, previo, t.sku) + t.horas
            if t.es_pedido:
                atraso += t.multa * max(0.0, reloj - _limite_nominal(t, cal))
            previo = t.sku
        return (round(atraso), prep + cal.tarifa * max(0.0, reloj - cal.horas_regulares))
    mejor, v = list(secuencia), valor(secuencia)
    while True:
        cambio = False
        for i in range(len(mejor)):
            for j in range(len(mejor)):
                if i != j:
                    cand = list(mejor)
                    cand.insert(j, cand.pop(i))
                    vc = valor(cand)
                    if vc < v:
                        mejor, v, cambio = cand, vc, True
        if not cambio:
            return mejor


REGLAS = {
    "EDD": regla_edd,
    "WSPT": regla_wspt,
    "ATCS": regla_atcs,
    "ATCS + inserción": lambda *a: mejora_insercion(a[0], a[1], regla_atcs(*a), a[3], a[4]),
    "Campañas por familia": regla_campanas,
    "Orden congelado E2": orden_e2,
}

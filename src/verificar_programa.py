"""Verificador independiente de los programas publicados.

No importa el solver ni el resto del proyecto: solo lee los CSV de Resultados/Entrega_3 y los datos
crudos. Comprueba solapamientos, preparaciones asimétricas, turnos, horas extra, cantidades del plan
y recalcula Σ w_j T_j desde el programa.
"""
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "Resultados/Entrega_3"
TOL = 1e-3


def verificar(programa, plan, etiqueta, estado_por_linea, urgente=False):
    cfg = json.loads((RAIZ / "config/parametros_e3.json").read_text(encoding="utf-8"))
    d = RAIZ / "Datos_crudos"
    maestro = pd.read_csv(d / "maestro_sku.csv").set_index("sku")
    cip = {(r.familia_origen, r.familia_destino): r.horas_limpieza_cip
           for r in pd.read_csv(d / "setups_cip.csv").itertuples()}
    cap = pd.read_csv(d / "capacidad_horizonte.csv").set_index("t").loc[cfg["semana_focal"]]
    pedidos = pd.read_csv(d / "compromisos_semana_focal.csv")
    cal_cifras = json.loads((SALIDA / "cifras.json").read_text(encoding="utf-8"))["calendario"] \
        if (SALIDA / "cifras.json").exists() else cfg["calendario_base"]
    cal = cfg["calendarios"][cal_cifras]
    rho = pd.read_csv(RAIZ / "Resultados/Entrega_1/parte_1c/merma_por_linea.csv").set_index("linea_envasado").rho_linea
    fallas, suma_wt, fines = [], 0.0, {}
    for linea, g in programa.groupby("linea"):
        if "regular" in cal:
            R, E = cal["regular"][linea], cal["extra"][linea]
        else:
            n = cal["dias"][linea]
            R, E = [cap[f"horas_{linea}_regular"] / n] * n, [cap[f"horas_{linea}_extra_max"] / n] * n
        if sum(R) > cap[f"horas_{linea}_regular"] + TOL or sum(E) > cap[f"horas_{linea}_extra_max"] + TOL:
            fallas.append(f"{linea}: el calendario ofrece más horas que el archivo de capacidad")
        g = g.sort_values(["dia", "hora_ini"]).reset_index(drop=True)
        for dia, x in g.groupby("dia"):
            if x.hora_ini.min() < cal["inicio"] - TOL:
                fallas.append(f"{linea} día {dia}: empieza antes del turno")
            if x.hora_fin.max() > cal["inicio"] + R[dia - 1] + E[dia - 1] + TOL:
                fallas.append(f"{linea} día {dia}: supera horas regulares + extra")
            if (x.hora_ini.iloc[1:].values < x.hora_fin.iloc[:-1].values - TOL).any():
                fallas.append(f"{linea} día {dia}: solapamiento")
        usadas = (g.hora_fin - g.hora_ini).sum()
        if usadas > cap[f"horas_{linea}_regular"] + cap[f"horas_{linea}_extra_max"] + TOL:
            fallas.append(f"{linea}: {usadas:.2f} h superan la capacidad semanal")
        # bloques en orden de ejecución (un bloque puede cruzar varios tramos)
        bloques = g.groupby(["ini_trabajo_h", "fin_trabajo_h", "tipo", "id", "sku"], as_index=False, sort=True).agg(
            horas=("hora_fin", "sum"), h0=("hora_ini", "sum"))
        bloques["horas"] -= bloques.h0
        previo, hecho = estado_por_linea[linea], {"CIP": 0.0, "formato": 0.0}
        for b in bloques.itertuples():
            if b.tipo != "producción":
                hecho[b.tipo] += b.horas
                continue
            need_cip = need_fmt = 0.0
            if previo != b.sku:
                need_cip = cip[maestro.familia[previo], maestro.familia[b.sku]]
                if maestro.formato_L[previo] != maestro.formato_L[b.sku]:
                    need_fmt = cfg["horas_cambio_formato"][linea]
            if abs(hecho["CIP"] - need_cip) > TOL or abs(hecho["formato"] - need_fmt) > TOL:
                fallas.append(f"{linea} {b.id}: preparación {previo}>{b.sku} incorrecta {hecho}")
            previo, hecho = b.sku, {"CIP": 0.0, "formato": 0.0}
        prod = bloques[bloques.tipo == "producción"]
        for sku, x in prod.groupby("sku"):
            cajas = x.horas.sum() * maestro.tasa_envasado_cajas_h[sku]
            esperado = plan["q"][f"{sku}|{cfg['semana_focal']}"]
            if urgente and sku == cfg["pedido_urgente"]["sku"]:
                esperado += cfg["pedido_urgente"]["cajas"] / (1 - rho[linea])
            if abs(cajas - esperado) > 0.5:
                fallas.append(f"{linea} {sku}: programa {cajas:.1f} cajas, plan {esperado:.1f}")
        for b in g.itertuples():
            if b.tipo == "producción":
                ident = str(b.id).replace(" (resto)", "")
                antes = fines.get(ident)
                if antes is None or (b.dia, b.hora_fin) > antes[:2]:
                    fines[ident] = (b.dia, b.hora_fin)
    lista = [(o.orden, o.dia_comprometido, int(o.hora_comprometida[:2]) + int(o.hora_comprometida[3:]) / 60,
              o.peso_prioridad) for o in pedidos.itertuples()]
    if urgente:
        u = cfg["pedido_urgente"]
        lista.append((u["orden"], u["dia"], int(u["hora"][:2]) + int(u["hora"][3:]) / 60, u["multa_clp_h"] / 26000))
    for orden, dia, hora, peso in lista:
        if orden not in fines:
            fallas.append(f"{orden}: no está en el programa")
            continue
        d_fin, h_fin = fines[orden]
        # atraso en horas de reloj: es cero si y solo si el atraso en horas de trabajo es cero
        suma_wt += peso * max(0.0, (d_fin - dia) * 24 + h_fin - hora)
    print(f"[{'OK' if not fallas else 'FALLA'}] {etiqueta}: Σ wT = {suma_wt:.2f} · incumplimientos: {len(fallas)}")
    for f in fallas:
        print("     -", f)
    return fallas, suma_wt


def main():
    plan = json.loads((SALIDA / "traspaso/plan_e2_definitivo.json").read_text(encoding="utf-8"))
    corr = json.loads((SALIDA / "traspaso/plan_corregido.json").read_text(encoding="utf-8"))

    def estado(p):
        sem = json.loads((RAIZ / "config/parametros_e3.json").read_text(encoding="utf-8"))["semana_focal"]
        return {l: next(p["rutas"][f"{l}|{t}"][-1] for t in range(sem - 1, 0, -1) if p["rutas"].get(f"{l}|{t}"))
                for l in ("L1", "L2")}

    progs = pd.read_csv(SALIDA / "tablas/A_programas.csv")
    opt = progs[progs.escenario == "Modelo exacto"]
    urg = progs[progs.escenario == "Con pedido urgente"]
    base_l1 = opt[~opt.linea.isin(urg.linea.unique())]
    total = []
    total += verificar(opt, plan, "Programa óptimo", estado(plan))[0]
    total += verificar(pd.concat([base_l1, urg]), plan, "Programa con pedido urgente", estado(plan), urgente=True)[0]
    total += verificar(pd.read_csv(SALIDA / "tablas/B_programa_corregido.csv"), corr, "Programa del plan corregido", estado(corr))[0]
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())

"""Figuras 16:9 para la presentación. Leen solo las tablas de Resultados/Entrega_3/."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, FancyBboxPatch
from matplotlib.lines import Line2D
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "Resultados/Entrega_3"

TINTA, CORAL, LIMA, ACERO = "#16343C", "#F28B66", "#A9D462", "#7FB0BD"
FONDO, GRIS, ROJO, BLANCO = "#F5F7F4", "#9AA8A6", "#C0392B", "#FFFFFF"
FAMILIA = {"CIT": "#F2C14E", "FUN": "#7FB0BD", "NEC": "#B48EAD"}

plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TINTA, "axes.labelcolor": TINTA,
                     "xtick.color": TINTA, "ytick.color": TINTA, "axes.edgecolor": GRIS,
                     "axes.spines.top": False, "axes.spines.right": False, "figure.facecolor": FONDO,
                     "axes.facecolor": FONDO, "savefig.facecolor": FONDO, "font.size": 12,
                     "svg.fonttype": "none"})


def num(x, d=1):
    return f"{x:,.{d}f}".replace(",", "¤").replace(".", ",").replace("¤", ".")


def mm(x, d=2):
    return f"$ {num(x / 1e6, d)} MM"


def t(nombre, **kw):
    return pd.read_csv(SALIDA / "tablas" / f"{nombre}.csv", **kw)


# Con --sin-titulo se generan las mismas figuras sin encabezado, para pegarlas en láminas o en el informe
SIN_TITULO = False


def lienzo(titulo, subtitulo="", filas=1, cols=1, **kw):
    fig, ax = plt.subplots(filas, cols, figsize=(13.333, 6.4 if SIN_TITULO else 7.5), **kw)
    fig.subplots_adjust(left=.07, right=.97, top=.80, bottom=.11, wspace=.28, hspace=.35)
    if SIN_TITULO:
        return fig, ax
    tit = fig.text(.04, .945, titulo, fontsize=21, fontweight="bold", va="center")
    r = fig.canvas.get_renderer()
    while tit.get_window_extent(r).width > .93 * fig.bbox.width:
        tit.set_fontsize(tit.get_fontsize() - .5)
    fig.text(.04, .885, subtitulo, fontsize=13, color="#4B6268", va="center")
    return fig, ax


def guardar(fig, nombre):
    carpeta = SALIDA / "figuras" / ("sin_titulo" if SIN_TITULO else "")
    carpeta.mkdir(parents=True, exist_ok=True)
    fig.savefig(carpeta / f"{nombre}.png", dpi=200, bbox_inches="tight" if SIN_TITULO else None, pad_inches=.08)
    plt.close(fig)


def _gantt(ax, segs, lineas=("L1", "L2"), inicio=6, fin=18, pedidos=None, etiquetas=True):
    """Un carril por día y línea; eje x = hora del reloj."""
    dias = ["Lun", "Mar", "Mié", "Jue", "Vie"]
    y, ticks = {}, []
    pos = 0
    for d in range(1, 6):
        for l in lineas:
            y[d, l] = pos
            ticks.append((pos, f"{dias[d-1]} · {l}"))
            pos += 1
        pos += .35
    segs = (segs.groupby(["linea", "dia", "tipo", "id", "sku"], as_index=False, sort=False)
            .agg(hora_ini=("hora_ini", "min"), hora_fin=("hora_fin", "max")))
    for r in segs.itertuples():
        yy, ancho = y[r.dia, r.linea], r.hora_fin - r.hora_ini
        if r.tipo == "producción":
            ax.barh(yy, ancho, left=r.hora_ini, height=.82, color=FAMILIA[r.sku[:3]], edgecolor=BLANCO, lw=.8)
            es_bodega = str(r.id).startswith("STK")
            if es_bodega:
                ax.barh(yy, ancho, left=r.hora_ini, height=.82, color="none", edgecolor=BLANCO, hatch="..", lw=0)
            if str(r.id).startswith("URG"):
                ax.barh(yy, ancho, left=r.hora_ini, height=.82, color="none", edgecolor=ROJO, lw=2.6)
            if etiquetas and ancho >= .9:
                nombre = "bodega" if es_bodega else str(r.id).replace(" (resto)", "").replace("OP-", "#").replace("URG-01", "URGENTE")
                txt = f"{r.sku}\n{nombre}" if ancho >= 1.25 else r.sku.replace("-", "\n")
                ax.text(r.hora_ini + ancho / 2, yy, txt, ha="center", va="center", fontsize=7.2, color=TINTA)
        elif r.tipo == "CIP":
            ax.barh(yy, ancho, left=r.hora_ini, height=.82, color=TINTA, edgecolor=CORAL, hatch="////", lw=.8)
        else:
            ax.barh(yy, ancho, left=r.hora_ini, height=.82, color=LIMA, edgecolor=TINTA, hatch="xx", lw=.4)
    if pedidos is not None:
        for (dia, linea, hora), g in pedidos.groupby(["entrega_dia", "linea", "entrega_hora"]):
            yy = y[dia, linea]
            ax.plot([hora] * 2, [yy - .46, yy + .46], color=ROJO, lw=1.6)
            nombres = sorted({o.replace(" (resto)", "").replace("OP-", "#").replace("URG-01", "urgente") for o in g.orden})
            ax.text(hora + .06, yy - .45, "vence " + " ".join(nombres), fontsize=6.8, color=ROJO, va="top")
    for d in range(1, 6):
        for l in lineas:
            ax.axhspan(y[d, l] - .45, y[d, l] + .45, color=BLANCO, zorder=0)
    ax.set_yticks([p for p, _ in ticks], [s for _, s in ticks], fontsize=9)
    ax.set_xlim(inicio, max(fin, segs.hora_fin.max(), (pedidos.entrega_hora.max() + 1.6 if pedidos is not None else 0)) + .3)
    ax.set_xticks(range(inicio, int(ax.get_xlim()[1]) + 1))
    ax.set_xticklabels([f"{h % 24:02d}:00" for h in range(inicio, int(ax.get_xlim()[1]) + 1)], fontsize=9)
    ax.invert_yaxis()
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)


def _leyenda(fig, extra=()):
    h = [Patch(color=c, label=f) for f, c in (("Cítricos", FAMILIA["CIT"]), ("Fruta", FAMILIA["FUN"]), ("Néctar", FAMILIA["NEC"]))]
    h += [Patch(fc=TINTA, ec=CORAL, hatch="////", label="Limpieza CIP"),
          Patch(fc=LIMA, ec=TINTA, hatch="xx", label="Cambio de formato"),
          Line2D([], [], color=ROJO, lw=2, label="Hora comprometida"), *extra]
    fig.legend(handles=h, loc="lower center", ncol=len(h), frameon=False, fontsize=10)


def fig_gantt_optimo():
    seg, ped, res = t("A_programas"), t("A_pedidos"), t("A_resumen_optimo")
    s, p = seg[seg.escenario == "Modelo exacto"], ped[ped.escenario == "Modelo exacto"]
    fig, ax = lienzo(f"Semana 12: los {len(p)} pedidos salen a tiempo, con {num(res.horas_extra.sum())} h extra",
                     f"Programa óptimo · {num(res.horas_cip.sum())} h de limpieza y {num(res.horas_formato.sum())} h de cambio de formato · tramos punteados = producción a bodega")
    fig.subplots_adjust(left=.085, top=.84, bottom=.10)
    _gantt(ax, s, pedidos=p)
    _leyenda(fig)
    guardar(fig, "01_gantt_optimo")


def fig_turnos():
    tu, q = t("A_turnos"), t("A_calidad_por_turno")
    nombres = {"LMX_AB": "Lun–mié\n2 turnos", "A_extendido": "Extendido\n06:00", "Diurno_08": "Diurno\n08:00", "A_con_sabado": "Con\nsábado",
               "Tarde_14": "Tarde\n14:00", "Noche_22": "Noche\n22:00"}
    cfg = json.loads((SALIDA / "cifras.json").read_text(encoding="utf-8"))["calendario"]
    fig, ax = lienzo("Dos turnos de lunes a miércoles: la opción más barata y sin trabajo nocturno",
                     "Mismas horas regulares en todos: L1 40 h y L2 48 h por semana, con dos cuadrillas · seis calendarios, mismo modelo exacto", 1, 3,
                     gridspec_kw={"width_ratios": [2.1, 1, 1]})
    fig.subplots_adjust(top=.76, bottom=.14)
    col = [LIMA if c == cfg else (CORAL if n > 0 else ACERO) for c, n in zip(tu.calendario, tu.horas_noche)]
    x = range(len(tu))
    ax[0].bar(x, tu.costo_total_clp / 1e6, color=col)
    for i, r in enumerate(tu.itertuples()):
        ax[0].text(i, r.costo_total_clp / 1e6, mm(r.costo_total_clp) + f"\n{num(r.horas_extra)} h extra", ha="center", va="bottom", fontsize=8.5)
    ax[0].set_xticks(x, [nombres.get(c, c) for c in tu.calendario], fontsize=9)
    ax[0].set_title("Costo semanal (preparación + extra)", fontsize=12)
    ax[0].set_ylim(0, tu.costo_total_clp.max() / 1e6 * 1.22)
    ax[0].set_yticks([])
    ax[0].spines["left"].set_visible(False)
    for i, r in enumerate(tu.itertuples()):
        ax[0].text(i, .06, f"{num(r.horas_noche, 0)} h\nde noche", ha="center", va="bottom", fontsize=8.5, color=TINTA)
    for a, campo, titulo, fmt in ((ax[1], "defectuosos_pct", "Envases defectuosos por turno", "{} %"),
                                  (ax[2], "sobrellenado_L2_mL", "Sobrellenado medio en L2", "{} mL")):
        v = q[campo]
        a.bar(range(len(q)), v, color=[ACERO, ACERO, CORAL])
        for i, val in enumerate(v):
            a.text(i, val, fmt.format(num(val, 2)), ha="center", va="bottom", fontsize=10, fontweight="bold")
        a.set_xticks(range(len(q)), ["Mañana", "Tarde", "Noche"])
        a.set_title(titulo, fontsize=12)
        a.set_yticks([])
        a.spines["left"].set_visible(False)
        a.set_ylim(0, v.max() * 1.18)
    guardar(fig, "02_turnos")


def fig_reglas():
    r = t("A_reglas")
    r = r.assign(factible=r.factible.astype(str) == "True")
    orden = ["EDD", "WSPT", "Orden congelado E2", "Campañas por familia", "ATCS", "ATCS + inserción", "Modelo exacto"]
    r = r.set_index("regla").loc[orden].reset_index()
    ex = r[r.regla == "Modelo exacto"].iloc[0]
    fig, ax = lienzo("Ninguna regla simple iguala al modelo: o atrasa pedidos, o gasta más, o no cabe",
                     f"Mismo plan, mismo turno · modelo exacto: 0 atrasos, {num(ex.horas_extra)} h extra, {mm(ex.costo_total_clp)}", 1, 3)
    fig.subplots_adjust(left=.19, top=.77, bottom=.07, wspace=.12)
    y = range(len(r))
    nombres = ["Fecha más próxima (EDD)", "Prioridad / duración (WSPT)", "Orden de la Entrega 2", "Campañas por familia",
               "ATCS", "ATCS + mejora", "Modelo exacto"]
    for a, campo, titulo, f in ((ax[0], "horas_prep", "Horas de preparación", lambda v: f"{num(v)} h"),
                                (ax[1], "atrasadas", "Pedidos atrasados", lambda v: num(v, 0)),
                                (ax[2], "costo_total_clp", "Costo semanal (con multas)", mm)):
        vals = r[campo].fillna(0)
        a.barh(y, vals, color=[LIMA if n == "Modelo exacto" else (GRIS if not fa else ACERO) for n, fa in zip(r.regla, r.factible)])
        tope = max(vals.max(), 1)
        for i, (v, fa) in enumerate(zip(r[campo], r.factible)):
            txt = f(v) if pd.notna(v) else "no cabe en la semana"
            a.text((v if pd.notna(v) else 0) + tope * .015, i, txt, va="center", fontsize=10,
                   color=ROJO if pd.isna(v) else TINTA)
        a.set_xlim(0, tope * 1.45)
        a.set_title(titulo, fontsize=12)
        a.set_xticks([])
        a.spines["bottom"].set_visible(False)
        a.invert_yaxis()
    ax[0].set_yticks(y, nombres)
    for a in ax[1:]:
        a.set_yticks([])
    guardar(fig, "03_reglas")


def fig_comparacion_gantt():
    seg, ped, reg = t("A_programas"), t("A_pedidos"), t("A_reglas").set_index("regla")
    e2 = reg.loc["Orden congelado E2"]
    fig, ax = lienzo(f"Ejecutar el orden de la Entrega 2 tal cual atrasa {int(e2.atrasadas)} pedidos; partir campañas lo evita",
                     f"Multas evitadas: {mm(e2.multa_clp)} en la semana · línea L2 (la más cargada)", 2, 1)
    fig.subplots_adjust(left=.085, top=.81, bottom=.09, hspace=.28)
    for a, esc, nom in ((ax[0], "Orden congelado E2", "Orden congelado de la Entrega 2 (un lote por producto)"),
                        (ax[1], "Modelo exacto", "Programa óptimo (lotes partidos según la fecha)")):
        _gantt(a, seg[(seg.escenario == esc) & (seg.linea == "L2")], lineas=("L2",),
               pedidos=ped[(ped.escenario == esc) & (ped.linea == "L2")])
        a.set_title(nom, fontsize=12, loc="left", fontweight="bold")
    _leyenda(fig)
    guardar(fig, "04_orden_e2_vs_optimo")


def fig_urgente():
    seg, ped = t("A_programas"), t("A_pedidos")
    c, mov = t("A_urgente_costo").iloc[0], t("A_urgente_desplazadas")
    fig, ax = lienzo(f"El pedido urgente entra a tiempo y cuesta {mm(c.costo_interrupcion_clp)}: solo horas extra",
                     f"400 cajas CIT-L15, miércoles 09:00 → viernes 14:00 · +{num(c.horas_extra_adicionales)} h extra · "
                     f"{int(c.atrasadas)} pedidos atrasados · +{num(c.horas_prep_adicionales)} h de limpieza", 2, 1)
    fig.subplots_adjust(left=.085, top=.81, bottom=.09, hspace=.28)
    despl = ", ".join(f"{r.sku} a bodega (+{num(r.corrimiento_h)} h)" for r in mov.itertuples() if r.orden.startswith("STK")) or "ninguna"
    for a, esc, nom in ((ax[0], "Modelo exacto", "L2 antes"), (ax[1], "Con pedido urgente", f"L2 reprogramada · se desplaza: {despl}")):
        _gantt(a, seg[(seg.escenario == esc) & (seg.linea == "L2")], lineas=("L2",),
               pedidos=ped[(ped.escenario == esc) & (ped.linea == "L2")])
        a.set_title(nom, fontsize=12, loc="left", fontweight="bold")
    _leyenda(fig, (Patch(fc="none", ec=ROJO, lw=2.5, label="Pedido urgente"),))
    guardar(fig, "05_pedido_urgente")


def fig_brecha():
    b = t("B_brecha")
    tot = b.drop(columns="linea").sum()
    fig, ax = lienzo(f"El plan supuso {num(tot.supuesto_e2_h)} h de preparación; la planta necesita {num(tot.requerido_h)} h",
                     "Dónde nace la brecha: el cambio al empezar la semana y los lotes partidos para cumplir fechas", 1, 3,
                     sharey=True)
    fig.subplots_adjust(top=.77, wspace=.08)
    etiquetas = ["Supuesto\nEntrega 2", "Arranque\nde semana", "Fechas dentro\nde la semana", "Requerido"]
    for a, (nom, r) in zip(ax, [(f"Línea {r.linea}", r) for r in b.itertuples()] + [("Planta", tot)]):
        vals = [r.supuesto_e2_h, r.arranque_semana_h, r.fechas_dentro_de_semana_h]
        base = 0
        for i, (v, col) in enumerate(zip(vals, (ACERO, CORAL, ROJO))):
            a.bar(i, v, bottom=base, color=col, width=.72)
            a.text(i, base + v + .12, ("+" if i else "") + f"{num(v)} h", ha="center", fontweight="bold")
            base += v
        a.bar(3, base, color=TINTA, width=.72)
        a.text(3, base + .12, f"{num(base)} h", ha="center", fontweight="bold")
        a.set_title(nom, fontsize=13)
        a.set_xticks(range(4), etiquetas, fontsize=8.5)
        a.set_yticks([])
        a.spines["left"].set_visible(False)
    guardar(fig, "06_brecha_preparacion")


def fig_matriz():
    m = t("B_matriz_cip", index_col=0)
    fig, ax = lienzo("Limpiar no cuesta lo mismo en ambos sentidos: volver a Cítricos o a Fruta es lo caro",
                     "Horas de limpieza CIP según de qué producto se viene y a cuál se pasa · el ciclo barato es Cítricos → Fruta → Néctar")
    fig.subplots_adjust(left=.30, right=.70, bottom=.08, top=.74)
    ax.imshow(m.values, cmap=matplotlib.colors.LinearSegmentedColormap.from_list("c", [BLANCO, CORAL, ROJO]))
    nom = {"CIT": "Cítricos", "FUN": "Fruta", "NEC": "Néctar"}
    ax.set_xticks(range(3), [nom[c] for c in m.columns], fontsize=14)
    ax.set_yticks(range(3), [nom[c] for c in m.index], fontsize=14)
    ax.xaxis.tick_top()
    ax.set_xlabel("pasa a", fontsize=12)
    ax.set_ylabel("viene de", fontsize=12)
    ax.tick_params(length=0)
    for i in range(3):
        for j in range(3):
            v = m.values[i, j]
            ax.text(j, i, "—" if i == j else f"{num(v)} h", ha="center", va="center", fontsize=20, fontweight="bold",
                    color=BLANCO if v > 2 else TINTA)
    guardar(fig, "07_matriz_cip")


def fig_plan_corregido():
    p, he = t("B_produccion_plan_vs_corregido"), t("B_horas_extra")
    fig, ax = lienzo("Con las preparaciones reales, el plan corregido reparte distinto la producción y las horas extra",
                     "Arriba: cajas brutas de la semana 12 por producto · abajo: horas extra de envasado presupuestadas por semana", 2, 1)
    s = p[p.semana == 12]
    x = range(len(s))
    ax[0].bar([i - .2 for i in x], s.plan_e2, width=.4, color=ACERO, label="Plan Entrega 2")
    ax[0].bar([i + .2 for i in x], s.plan_corregido, width=.4, color=LIMA, label="Plan corregido")
    ax[0].set_xticks(x, s.sku)
    ax[0].legend(frameon=False, ncol=2, loc="upper left")
    ax[0].set_ylim(0, s[["plan_e2", "plan_corregido"]].max().max() * 1.3)
    g = he.groupby("semana")[["extra_e2", "extra_corregido"]].sum()
    ax[1].bar(g.index - .2, g.extra_e2, width=.4, color=ACERO, label=f"Plan Entrega 2 ({num(g.extra_e2.sum())} h)")
    ax[1].bar(g.index + .2, g.extra_corregido, width=.4, color=CORAL, label=f"Plan corregido ({num(g.extra_corregido.sum())} h)")
    ax[1].set_xticks(g.index)
    ax[1].set_xlabel("Semana")
    ax[1].set_ylabel("Horas extra")
    ax[1].legend(frameon=False)
    guardar(fig, "08_plan_corregido")


def fig_desconexion():
    h = t("B_costo_horizonte")
    modelo, real, corr = h.costo_horizonte_clp
    fig, ax = lienzo(f"La desconexión plan–programa costaba {mm(real - modelo)} que el plan no veía",
                     f"13 semanas · corregir el modelo recupera {mm(real - corr)} frente a arreglarlo en la planta",
                     1, 2, gridspec_kw={"width_ratios": [1, 1.15]})
    fig.subplots_adjust(top=.76, bottom=.14)
    nombres = ["Lo que decía\nel plan", "Lo que cuesta\nejecutarlo", "Plan\ncorregido"]
    colores = [GRIS, CORAL, LIMA]
    ax[0].bar(range(3), h.horas_extra_envasado, color=colores, width=.6)
    for i, v in enumerate(h.horas_extra_envasado):
        ax[0].text(i, v, f"{num(v)} h", ha="center", va="bottom", fontweight="bold", fontsize=14)
    ax[0].set_title("Horas extra de envasado necesarias", fontsize=13)
    d = h.costo_horizonte_clp - modelo
    ax[1].bar(range(3), d / 1e6, color=colores, width=.6)
    for i, v in enumerate(d):
        ax[1].text(i, v / 1e6, "base" if i == 0 else "+" + mm(v), ha="center", va="bottom", fontweight="bold", fontsize=14)
    ax[1].set_title("Costo por sobre lo que decía el plan", fontsize=13)
    for a in ax:
        a.set_xticks(range(3), nombres, fontsize=11)
        a.set_yticks([])
        a.spines["left"].set_visible(False)
        a.margins(y=.12)
    guardar(fig, "09_costo_desconexion")


def fig_estado_inicial():
    e = t("A_estado_inicial")
    g = e.groupby("caso", sort=False)[["horas_prep", "horas_extra", "costo_total_clp"]].sum()
    real, limpia = g.iloc[0], g.iloc[1]
    fig, ax = lienzo(f"Partir desde el cierre real de la semana 11 suma {mm(real.costo_total_clp - limpia.costo_total_clp)}",
                     "Semana 12, mismo calendario y modelo · la Entrega 2 suponía que las líneas empiezan limpias", 1, 3)
    fig.subplots_adjust(top=.76, bottom=.13)
    for a, campo, titulo, f in ((ax[0], "horas_prep", "Horas de preparación", lambda v: f"{num(v)} h"),
                                (ax[1], "horas_extra", "Horas extra", lambda v: f"{num(v)} h"),
                                (ax[2], "costo_total_clp", "Costo semanal", mm)):
        a.bar(range(2), g[campo], color=[CORAL, GRIS], width=.6)
        for i, v in enumerate(g[campo]):
            a.text(i, v, f(v), ha="center", va="bottom", fontsize=14, fontweight="bold")
        a.set_title(titulo, fontsize=13)
        a.set_xticks(range(2), ["Cierre real\n(caso base)", "Líneas limpias\n(comparación)"], fontsize=11)
        a.set_yticks([])
        a.spines["left"].set_visible(False)
        a.set_ylim(0, g[campo].max() * 1.18)
    guardar(fig, "11_estado_inicial")


def fig_quejas():
    c = json.loads((SALIDA / "cifras.json").read_text(encoding="utf-8"))["quejas"]
    items = sorted([
        ("Calidad y merma", c["sobrellenado_clp_anio"] + c["merma_clp_anio"], "al año",
         f"Sobrellenado {mm(c['sobrellenado_clp_anio'])}\nProducto defectuoso {mm(c['merma_clp_anio'])}",
         "Centrar la llenadora y\ncontrolar el turno noche"),
        ("Dos planes (pronóstico)", c["stock_seguridad_por_error_pronostico_clp_anio"], "al año",
         "Mantener el stock de seguridad\nque exige el error de pronóstico",
         "Un solo pronóstico oficial\ny medir su error cada mes"),
        ("«No alcanza la capacidad»", c["desconexion_horizonte_clp"], "en 13 semanas",
         "Preparaciones y horas extra\nque el plan no veía",
         "Planificar con las\npreparaciones reales"),
    ], key=lambda x: -x[1])
    fig, ax = lienzo("Las tres quejas tienen precio: actuar en orden de impacto",
                     "Cifras calculadas por el código de las tres entregas · periodos distintos indicados en cada tarjeta")
    ax.axis("off")
    ax.set_position([0, 0, 1, .82])
    ax.set_xlim(0, 3)
    ax.set_ylim(0, 1)
    for i, (tit, v, per, det, acc) in enumerate(items):
        ax.add_patch(FancyBboxPatch((i + .09, .09), .82, .82, boxstyle="round,pad=0,rounding_size=.04", fc=BLANCO, ec=[ROJO, CORAL, LIMA][i], lw=2.5))
        ax.text(i + .5, .83, f"{i+1}. {tit}", ha="center", fontsize=14, fontweight="bold")
        ax.text(i + .5, .66, mm(v, 1), ha="center", fontsize=33, fontweight="bold")
        ax.text(i + .5, .57, per, ha="center", fontsize=12, color="#4B6268")
        ax.text(i + .5, .41, det, ha="center", va="center", fontsize=11.5)
        ax.text(i + .5, .20, acc, ha="center", va="center", fontsize=12.5, fontweight="bold", color="#1F6F78")
    guardar(fig, "10_tres_quejas")


FIGURAS = (fig_gantt_optimo, fig_turnos, fig_reglas, fig_comparacion_gantt, fig_urgente, fig_brecha, fig_matriz,
           fig_plan_corregido, fig_desconexion, fig_quejas, fig_estado_inicial)


def main():
    global SIN_TITULO
    for SIN_TITULO in (False, True):
        for f in FIGURAS:
            f()
    print(f"{len(FIGURAS)} figuras en {SALIDA / 'figuras'}")


if __name__ == "__main__":
    main()

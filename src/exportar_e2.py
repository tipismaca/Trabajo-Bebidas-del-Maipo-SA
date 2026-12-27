# Se ejecuta al final del notebook de la Entrega 2: exporta la corrida definitiva completa
import json
from pathlib import Path
_V = V_def if DEF["escenario"] == "Definitiva Gurobi" else base["vars"]
_sol = DEF["sol"]
_salida = {
    "solver": SOLVER_DEF, "objetivo": DEF["objetivo"], "cota": DEF["cota"], "brecha": DEF["brecha"],
    "costos": DEF.get("costos", {}),
    "q": {f"{i}|{t}": _sol["q"][i, t] for i in SKUS for t in T},
    "I": {f"{i}|{t}": _sol["I"][i, t] for i in SKUS for t in T},
    "X": {f"{l}|{t}": _sol["X"][l, t] for l in LINEAS for t in T},
    "XM": {str(t): _sol["XM"][t] for t in T[:-1]},
    "rutas": {f"{l}|{t}": list(RUTAS[l][r]) for (l, r, t), w in _V["ruta"].items() if (w.varValue or 0) > 0.5},
}
Path("..", "plan_e2_definitivo.json").write_text(json.dumps(_salida, indent=1), encoding="utf-8")

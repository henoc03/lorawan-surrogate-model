"""Guarda la mejor solución de 5 gateways en Los Santos para el visor 3D, sin reentrenar.

Repite lo que hacen las celdas 84 y 91 del cuaderno para Los Santos, pero solo con el sustituto de 12
descriptores: construye las matrices de cobertura con el modelo físico base y con el sustituto ya entrenado
(modelos/*.joblib), corre el algoritmo genético con N = 5 sobre el sustituto y conserva la semilla con mayor
cobertura verificada con el modelo físico. El cuaderno no guardó las posiciones de Los Santos, solo la tabla resumen.
Salida: resultados/crisp/fase5_mapa_solucion_los_santos.csv (mismo formato que fase5_mapa_solucion.csv).
Uso, desde la raíz del repositorio:  python docs/solucion_los_santos.py
"""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lora_sustituto import config as C                                                      # noqa: E402
from lora_sustituto.bullington import construir_X, simular_pares_paralelo                   # noqa: E402
from lora_sustituto.cobertura import Presupuesto, cercanos, cobertura_matriz, matriz, pares_matriz, reticula  # noqa: E402
from lora_sustituto.evolutivo import genetico, vecinos_geograficos                          # noqa: E402
from lora_sustituto.itm import DIST_MIN_M, simular_pares_itm                                # noqa: E402
from lora_sustituto.modelos import elegir_sustituto                                         # noqa: E402
from lora_sustituto.terreno import cargar_zona                                              # noqa: E402

N_GW, SEMILLAS = 5, range(5)
RES = C.RESULTADOS_CRISP
presupuesto = Presupuesto()
sust = elegir_sustituto(pd.read_csv(RES / "fase3_resumen.csv"), pd.read_csv(RES / "fase3_tiempos.csv"), C.UMBRAL_RMSE_DB)
modelo = joblib.load(C.MODELOS / sust["Modelo"])

t0 = time.perf_counter()
z = cargar_zona("los_santos")
f_cand, c_cand = reticula(400)
f_nodo, c_nodo = reticula(200)
p = pares_matriz(f_cand, c_cand, f_nodo, c_nodo, C.H_GW_BASE)
cerca = cercanos(f_cand, c_cand, f_nodo, c_nodo)
sim = simular_pares_paralelo(z.mde, p, procesos=C.PROCESOS)
X = construir_X(p, sim)
lejos = np.flatnonzero(p.dist >= DIST_MIN_M)
p_lejos = SimpleNamespace(**{k: getattr(p, k)[lejos] for k in ("f_gw", "c_gw", "f_nodo", "c_nodo", "dist", "h_gw")})
y_itm, _ = simular_pares_itm(z.mde, p_lejos, procesos=C.PROCESOS)
fisico = sim["perdida_db"].copy(); fisico[lejos] = y_itm          # Bullington bajo 1 km, ITM desde 1 km
pred = sim["perdida_db"].copy()
pred[lejos] = modelo["modelo"].predict(X[lejos][:, [C.COLUMNAS_X.index(c) for c in modelo["columnas"]]])
M_fis = matriz(p, fisico, presupuesto.perdida_max_db, f_cand.size, f_nodo.size, cerca)
M_sus = matriz(p, pred, presupuesto.perdida_max_db, f_cand.size, f_nodo.size, cerca)
print(f"Matrices de Los Santos: {time.perf_counter() - t0:.0f} s")

vec = vecinos_geograficos(f_cand, c_cand)
mejor = None
for s in SEMILLAS:
    sel, apt, _ = genetico(M_sus, N_GW, np.random.default_rng(1000 + s), vecinos=vec)
    ver = cobertura_matriz(M_fis, sel) * 100
    print(f"semilla {s}: predicha {apt * 100:.1f} %, verificada {ver:.1f} %")
    if mejor is None or ver > mejor[1]:
        mejor = (sel, ver)

sel = mejor[0]
cubierto = M_fis[sel].any(0)
salida = RES / "fase5_mapa_solucion_los_santos.csv"
pd.concat([pd.DataFrame({"tipo": "nodo", "fila": f_nodo, "col": c_nodo, "cubierto": cubierto.astype(int)}),
           pd.DataFrame({"tipo": "gateway", "fila": f_cand[sel], "col": c_cand[sel], "cubierto": 1})]
          ).to_csv(salida, index=False)
print(f"{int(cubierto.sum())} de {cubierto.size} nodos con señal ({cubierto.mean() * 100:.1f} %) → {salida}")

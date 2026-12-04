"""Genera los datos del visor 3D (docs/) a partir del MDE y de la solución del mapa de la fase 5.

Salidas en docs/datos/<zona>/ (llano_grande y los_santos):
  mde.bin        elevación en metros (float32, N×N, fila 0 = norte), MDE de 10 m remuestreado a 40 m
  relieve.jpg    textura de relieve sombreado (misma paleta que el mapa del póster)
  solucion.json  nodos (con o sin señal) y gateways, con su elevación
La solución de Los Santos sale de docs/solucion_los_santos.py (el cuaderno solo guardó la de Llano Grande).
Requiere numpy, pandas, matplotlib, rasterio y pillow.  Uso, desde la raíz del repositorio:
    python docs/generar_datos.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import LightSource
from PIL import Image

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from lora_sustituto import config as C          # noqa: E402
from lora_sustituto.figuras import RELIEVE      # noqa: E402

SALIDA = Path(__file__).resolve().parent / "datos"
PASO = 4                                         # 10 m × 4 = 40 m por vértice de la malla 3D

SOLUCIONES = {"llano_grande": "fase5_mapa_solucion.csv", "los_santos": "fase5_mapa_solucion_los_santos.csv"}


def exportar(clave, archivo):
    salida = SALIDA / clave
    zona = C.ZONAS[clave]
    with rasterio.open(zona["mde"]) as src:
        mde = src.read(1).astype(np.float64)
    n = mde.shape[0]

    # Malla: promedio por bloques de PASO × PASO, más la última fila/columna para cerrar el borde
    bloques = mde[: n // PASO * PASO, : n // PASO * PASO].reshape(n // PASO, PASO, n // PASO, PASO).mean(axis=(1, 3))
    salida.mkdir(parents=True, exist_ok=True)
    bloques.astype("<f4").tofile(salida / "mde.bin")

    # Textura: el mismo relieve sombreado del mapa (color por elevación × sombra), a resolución completa
    lo, hi = np.percentile(mde, [1, 99])
    color = RELIEVE(np.clip((mde - lo) / (hi - lo), 0, 1))[..., :3]
    sombra = LightSource(azdeg=315, altdeg=40).hillshade(mde, vert_exag=2.5, dx=C.CELDA, dy=C.CELDA)
    rgb = np.clip(color * (0.55 + 0.6 * sombra[..., None]), 0, 1)
    Image.fromarray((rgb * 255).astype(np.uint8)).resize((2048, 2048), Image.LANCZOS).save(
        salida / "relieve.jpg", quality=88, optimize=True)

    sol = pd.read_csv(C.RESULTADOS_CRISP / archivo)
    elev = lambda f, c: round(float(mde[int(f), int(c)]), 1)
    nodos = sol[sol.tipo == "nodo"]
    gws = sol[sol.tipo == "gateway"]
    datos = {
        "zona": zona["nombre"], "papel": zona["papel"], "lado_km": n * C.CELDA / 1000, "celda_m": C.CELDA, "malla": int(bloques.shape[0]),
        "elev_min": round(float(mde.min()), 1), "elev_max": round(float(mde.max()), 1),
        "nodos": [[int(f), int(c), elev(f, c), int(k)] for f, c, k in nodos[["fila", "col", "cubierto"]].to_numpy()],
        "gateways": [[int(f), int(c), elev(f, c)] for f, c in gws[["fila", "col"]].to_numpy()],
    }
    (salida / "solucion.json").write_text(json.dumps(datos, separators=(",", ":")), encoding="utf-8")
    k = int(nodos.cubierto.sum())
    print(f"{zona['nombre']}: malla {bloques.shape}, elevación {datos['elev_min']}–{datos['elev_max']} m, "
          f"{len(nodos)} nodos ({k} con señal, {k / len(nodos) * 100:.1f} %), {len(gws)} gateways → {salida}")


for clave, archivo in SOLUCIONES.items():
    exportar(clave, archivo)

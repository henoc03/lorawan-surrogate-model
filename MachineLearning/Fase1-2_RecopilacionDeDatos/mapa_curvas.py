"""Mapa de las curvas de nivel IGN 1:5000 descargadas del WFS del SNIT.

Uso:  python mapa_curvas.py [CurvasNivelLlanoGrande.json [vista_curvas.png]]
Sin argumentos usa esos dos nombres, junto a este script.
Requiere: numpy, matplotlib
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import LineCollection

if len(sys.argv) > 3 or sys.argv[1:2] in (["-h"], ["--help"]):
    sys.exit(__doc__)

AQUI = Path(__file__).resolve().parent
entrada = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "CurvasNivelLlanoGrande.json"
salida = Path(sys.argv[2]) if len(sys.argv) > 2 else AQUI / "vista_curvas.svg"
if not entrada.is_file():
    sys.exit(f"No existe el archivo de entrada: {entrada}\n{__doc__}")

# Recuadro de 10 x 10 km de la propuesta, en CRTM05 (EPSG:8908).
# Centro 9,934° N, 83,919° O convertido a CRTM05 = (508882, 1098446).
CX, CY = 508882, 1098446
BOX = (CX - 5000, CY - 5000, CX + 5000, CY + 5000)

with open(entrada, encoding="utf-8") as fh:
    feats = json.load(fh)["features"]

lineas = [np.asarray(f["geometry"]["coordinates"])[:, :2] for f in feats]
cotas = np.array([f["properties"]["elevacion"] for f in feats])
grosor = np.where(cotas % 50 == 0, 0.7, 0.25)  # curvas índice más gruesas

fig, ax = plt.subplots(figsize=(8, 8.4), dpi=300)
lc = LineCollection(lineas, array=cotas, cmap="terrain", linewidths=grosor)
ax.add_collection(lc)

x0, y0, x1, y1 = BOX
ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], color="crimson", lw=1.4,
        label="Recuadro 10 × 10 km (propuesta)")
ax.plot(CX, CY, marker="+", color="crimson", ms=12, mew=2)
ax.annotate("Centro Llano Grande\n9,934° N 83,919° O", (CX, CY), xytext=(8, 8),
            textcoords="offset points", fontsize=8, color="crimson")

ax.autoscale()
ax.set_aspect("equal")
ax.set_xlabel("Este CRTM05 (m)")
ax.set_ylabel("Norte CRTM05 (m)")
ax.ticklabel_format(style="plain", useOffset=False)
ax.tick_params(labelsize=7)
# Eje propio para la barra: así mide lo mismo que el mapa aunque el aspecto sea "equal".
cax = ax.inset_axes([1.02, 0, 0.035, 1])
fig.colorbar(lc, cax=cax).set_label("Elevación (m)")
ax.set_title(f"Curvas de nivel IGN 1:5000 — {len(feats)} tramos", fontsize=11)
ax.legend(loc="lower right", fontsize=8)
fig.savefig(salida, bbox_inches="tight", pad_inches=0.15)
print("Guardado:", salida)

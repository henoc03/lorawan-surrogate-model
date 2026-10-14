"""Modelo Digital de Elevación a partir de las curvas de nivel IGN 1:5000.

Interpola las curvas con una red de triángulos (TIN, interpolación lineal) sobre
el recuadro de 10 x 10 km de la propuesta: 1000 x 1000 celdas de 10 m.

Uso:  python mde_curvas.py [CurvasNivelLlanoGrande.json [mde_llano_grande.tif [vista_mde.png]]]
Sin argumentos usa esos nombres, junto a este script.
Requiere: numpy, matplotlib, pillow
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource
from matplotlib.tri import LinearTriInterpolator, Triangulation
from PIL import Image, TiffImagePlugin

if len(sys.argv) > 4 or sys.argv[1:2] in (["-h"], ["--help"]):
    sys.exit(__doc__)

AQUI = Path(__file__).resolve().parent
entrada = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "CurvasNivelLlanoGrande.json"
salida = Path(sys.argv[2]) if len(sys.argv) > 2 else AQUI / "mde_llano_grande.tif"
vista = Path(sys.argv[3]) if len(sys.argv) > 3 else AQUI / "vista_mde.svg"
""
if not entrada.is_file():
    sys.exit(f"No existe el archivo de entrada: {entrada}\n{__doc__}")

# Recuadro de 10 x 10 km de la propuesta, en CRTM05 (EPSG:8908).
CX, CY = 508882, 1098446
X0, Y0, X1, Y1 = CX - 5000, CY - 5000, CX + 5000, CY + 5000
N = 1000                 # celdas por lado
CELDA = (X1 - X0) / N    # 10 m
EPSG = 8908
NODATA = -9999.0
PASO = 10.0              # separación máxima entre vértices de una curva (m)

with open(entrada, encoding="utf-8") as fh:
    feats = json.load(fh)["features"]

# Puntos de apoyo: los vértices de las curvas, densificando los tramos largos
# para que los triángulos no crucen de una curva a otra saltándose la intermedia.
xs, ys, zs = [], [], []
for f in feats:
    xy = np.asarray(f["geometry"]["coordinates"], dtype=float)[:, :2]
    d = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
    t = np.union1d(d, np.arange(0.0, d[-1], PASO))
    xs.append(np.interp(t, d, xy[:, 0]))
    ys.append(np.interp(t, d, xy[:, 1]))
    zs.append(np.full(t.size, f["properties"]["elevacion"], dtype=float))
x, y, z = np.concatenate(xs), np.concatenate(ys), np.concatenate(zs)

# Solo hacen falta los puntos del recuadro y un margen alrededor.
MARGEN = 500
dentro = (x > X0 - MARGEN) & (x < X1 + MARGEN) & (y > Y0 - MARGEN) & (y < Y1 + MARGEN)
x, y, z = x[dentro], y[dentro], z[dentro]

# La triangulación no admite puntos repetidos (redondeo al centímetro).
_, unicos = np.unique(np.round(np.column_stack([x, y]), 2), axis=0, return_index=True)
x, y, z = x[unicos], y[unicos], z[unicos]
print(f"Puntos de apoyo: {x.size}")

# Coordenadas relativas al centro: más estables numéricamente al triangular.
tin = Triangulation(x - CX, y - CY)
interp = LinearTriInterpolator(tin, z)

# Centros de celda; la fila 0 es la del norte.
gx = X0 + CELDA * (np.arange(N) + 0.5)
gy = Y1 - CELDA * (np.arange(N) + 0.5)
GX, GY = np.meshgrid(gx, gy)
mde = interp(GX - CX, GY - CY)
vacias = int(np.ma.count_masked(mde))
print(f"MDE {N} x {N} celdas de {CELDA:g} m: "
      f"{mde.min():.1f} a {mde.max():.1f} m, {vacias} celdas sin dato")

# GeoTIFF float32 de una banda; las etiquetas de georreferencia se escriben a mano.
ifd = TiffImagePlugin.ImageFileDirectory_v2()
ifd[33550] = (CELDA, CELDA, 0.0)                    # ModelPixelScale
ifd.tagtype[33550] = 12
ifd[33922] = (0.0, 0.0, 0.0, float(X0), float(Y1), 0.0)  # ModelTiepoint: esquina NO
ifd.tagtype[33922] = 12
ifd[34735] = (1, 1, 0, 3,                           # GeoKeyDirectory
              1024, 0, 1, 1,                        # GTModelType = proyectado
              1025, 0, 1, 1,                        # GTRasterType = PixelIsArea
              3072, 0, 1, EPSG)                     # ProjectedCSType
ifd.tagtype[34735] = 3
ifd[42113] = f"{NODATA:g}"                          # GDAL_NODATA
ifd.tagtype[42113] = 2
Image.fromarray(mde.filled(NODATA).astype(np.float32)).save(
    salida, format="TIFF", tiffinfo=ifd, compression="tiff_deflate")
print("Guardado:", salida)

# Vista sombreada para revisar el resultado.
fig, ax = plt.subplots(figsize=(8, 8.4), dpi=300)
extent = (X0, X1, Y0, Y1)
sombra = LightSource(azdeg=315, altdeg=45).hillshade(
    mde.filled(np.nan), vert_exag=1.5, dx=CELDA, dy=CELDA)
im = ax.imshow(mde, cmap="terrain", extent=extent)
ax.imshow(sombra, cmap="gray", extent=extent, alpha=0.4)
ax.plot(CX, CY, marker="+", color="crimson", ms=12, mew=2)
ax.set_xlabel("Este CRTM05 (m)")
ax.set_ylabel("Norte CRTM05 (m)")
ax.ticklabel_format(style="plain", useOffset=False)
ax.tick_params(labelsize=7)
cax = ax.inset_axes([1.02, 0, 0.035, 1])
fig.colorbar(im, cax=cax).set_label("Elevación (m)")
ax.set_title(f"MDE Llano Grande — {N} × {N} celdas de {CELDA:g} m", fontsize=11)
fig.savefig(vista, bbox_inches="tight", pad_inches=0.15)
print("Guardado:", vista)

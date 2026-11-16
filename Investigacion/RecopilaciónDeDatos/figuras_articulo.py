#!/usr/bin/env python3
"""Genera las figuras del artículo (tex/main.tex) en tex/images/ a partir de los datos de esta carpeta.

Las figuras de generar_datos.py llevan el título «Figura N.» del cuaderno incrustado; las del artículo no, porque
el pie lo pone LaTeX. Se dimensionan al ancho de columna IEEE (3,5 pulgadas) o de página (7,16 pulgadas) y usan
una tipografía parecida a Times. Requiere haber ejecutado generar_datos.py, verificar_ubicacion.py, escenarios_optimizacion.py y
etiquetas_itm.py. Uso:
    .venv/bin/python RecopilaciónDeDatos/figuras_articulo.py
"""
import shutil
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LightSource, LinearSegmentedColormap
from scipy.ndimage import uniform_filter

AQUI = Path(__file__).resolve().parent
IMAGENES = AQUI.parent / "tex" / "images"
IMAGENES.mkdir(parents=True, exist_ok=True)
CELDA = 10.0
COLUMNA = 3.5   # pulgadas

AZUL, NARANJA, TINTA2 = "#2a78d6", "#eb6834", "#52514e"
SECUENCIAL = LinearSegmentedColormap.from_list("azules", ["#cde2fb", "#5598e7", "#0d366b"])
mpl.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "legend.frameon": False, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#8c8b85",
    "axes.formatter.use_locale": False, "axes.formatter.useoffset": False,
})


def leer(ruta):
    with rasterio.open(ruta) as src:
        return src.read(1).astype(float), src.bounds


def pendiente_grados(a):
    dy, dx = np.gradient(a, CELDA)
    return np.degrees(np.arctan(np.hypot(dx, dy)))


def guardar(fig, nombre):
    r = IMAGENES / nombre
    fig.savefig(r, dpi=300)
    plt.close(fig)
    print(f"  → {r.relative_to(AQUI.parent)}")


# ── Área de estudio: la figura de verificar_ubicacion.py ya está pensada para el artículo ──────────
shutil.copy(AQUI / "01_curvas_nivel" / "figuras" / "verificacion_ubicacion.png", IMAGENES / "area_estudio.png")
print("  → tex/images/area_estudio.png")

# ── Zona de búsqueda y dispositivos: la figura de escenarios_optimizacion.py (Fase 2) ──────────────
shutil.copy(AQUI / "09_escenarios_optimizacion" / "figuras" / "zona_busqueda.png", IMAGENES / "zona_busqueda.png")
print("  → tex/images/zona_busqueda.png")

# ── Etiquetas con el ITM: la figura de etiquetas_itm.py (Fase 3) ───────────────────────────────────
shutil.copy(AQUI / "10_etiquetas_itm_v2" / "figuras" / "etiquetas_itm.png", IMAGENES / "etiquetas_itm.png")
print("  → tex/images/etiquetas_itm.png")

# ── MDE de Llano Grande con relieve sombreado ─────────────────────────────────────────────────────
mde, b = leer(AQUI / "02_mde" / "datos" / "mde_llano_grande.tif")
extension = (0, (b.right - b.left) / 1000, 0, (b.top - b.bottom) / 1000)   # km desde la esquina SO
sombra = LightSource(azdeg=315, altdeg=45).hillshade(mde, vert_exag=1.5, dx=CELDA, dy=CELDA)
fig, ax = plt.subplots(figsize=(COLUMNA, 3.0), constrained_layout=True)
im = ax.imshow(mde, cmap=SECUENCIAL, extent=extension)
ax.imshow(sombra, cmap="gray", extent=extension, alpha=0.35)
ax.set_xlabel("Este (km)"); ax.set_ylabel("Norte (km)")
ax.set_xticks(range(0, 11, 2)); ax.set_yticks(range(0, 11, 2))
fig.colorbar(im, ax=ax, shrink=0.9, pad=0.02, aspect=25).set_label("Elevación (m)")
guardar(fig, "mde_llano_grande.png")

# ── Escalonamiento: TIN lineal frente a Clough–Tocher ─────────────────────────────────────────────
tin, _ = leer(AQUI / "02_mde" / "datos" / "candidatos" / "llano_grande_tin_lineal.tif")
ct, _ = leer(AQUI / "02_mde" / "datos" / "candidatos" / "llano_grande_clough_tocher.tif")
N = tin.shape[0]
fig = plt.figure(figsize=(COLUMNA, 3.55))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.45], hspace=0.42, wspace=0.06, left=0.13, right=0.98, top=0.93, bottom=0.03)
ax = fig.add_subplot(gs[0, :])
bordes = np.arange(11)
ancho = 0.38
for i, (nombre, a, color) in enumerate((("TIN lineal", tin, NARANJA), ("Clough–Tocher", ct, AZUL))):
    h = np.histogram(a % 10, bins=bordes)[0] / a.size * 100
    ax.bar(bordes[:-1] + 0.5 + (i - 0.5) * ancho, h, width=ancho - 0.04, color=color, label=nombre)
ax.axhline(10, color=TINTA2, lw=0.8, ls="--")
ax.annotate("reparto uniforme (10 %)", (5, 10), xytext=(0, 2), textcoords="offset points", ha="center", fontsize=6.5, color=TINTA2)
ax.set_xticks(bordes); ax.set_xlim(0, 10)
ax.set_xlabel(r"Posición entre dos curvas consecutivas, $z$ mod 10 (m)")
ax.set_ylabel("Celdas (%)"); ax.legend(loc="upper center", ncols=2, bbox_to_anchor=(0.5, 1.2))
ax.set_title("a)", x=-0.12, y=1.02)

# Ventana de 2 × 2 km con más celdas planas en el TIN: donde el escalonamiento se nota más.
f0, c0 = np.unravel_index(np.argmax(uniform_filter((pendiente_grados(tin) < 0.01).astype(float), 200)), tin.shape)
f0, c0 = np.clip(f0 - 100, 0, N - 200), np.clip(c0 - 100, 0, N - 200)
luz = LightSource(azdeg=315, altdeg=35)
for j, (nombre, a, letra) in enumerate((("TIN lineal", tin, "b)"), ("Clough–Tocher", ct, "c)"))):
    axz = fig.add_subplot(gs[1, j])
    axz.imshow(luz.hillshade(a[f0:f0 + 200, c0:c0 + 200], vert_exag=2, dx=CELDA, dy=CELDA), cmap="gray")
    axz.set_title(f"{letra} {nombre}", fontsize=7.5)
    axz.set_xticks([]); axz.set_yticks([])
    for s in axz.spines.values():
        s.set_visible(False)
guardar(fig, "interpoladores.png")

"""Mapa de cobertura (tarea 6.4): relieve de Ω, sensores cubiertos y sin cubrir según ITM, la ubicación elegida por
cada método y las candidatas manuales."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource

from . import config as C
from .cobertura import cobertura_sensores

MARCAS = {"Exhaustiva ITM (malla 100 m)": ("s", "#0b0b0b"), "Exhaustiva sustituto (malla 100 m)": ("D", "#6250d6"),
          "GA + sustituto": ("^", "#2a78d6"), "PSO + sustituto": ("v", "#1baf7a"), "Selección manual": ("P", "#eb6834")}


def mapa_cobertura(ax, exp, soluciones, sf, mseg, metodo_cobertura="GA + sustituto", margen_m=250.0, titulo=None):
    z = exp.z
    m = int(margen_m / C.CELDA)
    f0, f1 = max(z.f0 - m, 0), min(z.f0 + z.n + m, z.mde.filas)
    c0, c1 = max(z.c0 - m, 0), min(z.c0 + z.n + m, z.mde.cols)
    bloque = z.mde.z[f0:f1, c0:c1]
    ext = (z.mde.x0 + c0 * C.CELDA, z.mde.x0 + c1 * C.CELDA, z.mde.y1 - f1 * C.CELDA, z.mde.y1 - f0 * C.CELDA)
    km = lambda v, o: (np.asarray(v) - o) / 1000
    ext_km = (km(ext[0], z.x0), km(ext[1], z.x0), km(ext[2], z.y0), km(ext[3], z.y0))
    ax.imshow(LightSource(azdeg=315, altdeg=45).hillshade(bloque, vert_exag=1.5, dx=C.CELDA, dy=C.CELDA),
              cmap="gray", extent=ext_km, alpha=0.9)
    im = ax.imshow(bloque, cmap="terrain", extent=ext_km, alpha=0.35)
    ax.plot([0, 4.5, 4.5, 0, 0], [0, 0, 4.5, 4.5, 0], color="#eda100", lw=1.8, label="Zona de búsqueda Ω")
    # Límites de los cuadrantes del campo de entrenamiento que crucen Ω
    cx, cy = (C.CAMPO_ENTRENAMIENTO[0] + C.CAMPO_ENTRENAMIENTO[2]) / 2, (C.CAMPO_ENTRENAMIENTO[1] + C.CAMPO_ENTRENAMIENTO[3]) / 2
    if z.x0 < cx < z.x1:
        ax.axvline(km(cx, z.x0), color="white", ls=":", lw=1)
    if z.y0 < cy < z.y1:
        ax.axhline(km(cy, z.y0), color="white", ls=":", lw=1)
    # Sensores según ITM con la ubicación del método elegido
    (fg, cg), _ = soluciones[metodo_cobertura]
    cob, _ = cobertura_sensores(exp.ev_itm.perdidas([fg], [cg])[0], sf, mseg)
    margen = C.balance_db() - exp.ev_itm.perdidas([fg], [cg])[0] - C.SENSIBILIDAD_DBM[sf]
    ok = margen >= mseg
    sx, sy = km(z.sensor_x, z.x0), km(z.sensor_y, z.y0)
    ax.scatter(sx[ok], sy[ok], s=14, color="#2a78d6", edgecolor="white", lw=0.4, label="Sensor cubierto")
    ax.scatter(sx[~ok], sy[~ok], s=14, color="#eb6834", edgecolor="white", lw=0.4, label="Sensor sin cobertura")
    # Candidatas manuales
    for nombre, (f, c) in exp.manuales.items():
        x, y = z.mde.xy(f, c)
        ax.scatter(km(x, z.x0), km(y, z.y0), marker="o", s=30, facecolor="none", edgecolor="#eb6834", lw=1.2)
    ax.scatter([], [], marker="o", s=30, facecolor="none", edgecolor="#eb6834", label="Candidatas manuales")
    for metodo, ((f, c), _) in soluciones.items():
        mk, col = MARCAS.get(metodo, ("*", "k"))
        x, y = z.mde.xy(f, c)
        ax.scatter(km(x, z.x0), km(y, z.y0), marker=mk, s=110, color=col, edgecolor="white", lw=1.2, zorder=5, label=metodo)
    ax.set_xlim(ext_km[0], ext_km[1]); ax.set_ylim(ext_km[2], ext_km[3]); ax.set_aspect("equal")
    ax.set_xlabel("Este desde la esquina SO de Ω (km)"); ax.set_ylabel("Norte (km)")
    ax.set_title(titulo or f"SF{sf}, Mseg = {mseg:g} dB: cobertura ITM con la ubicación de {metodo_cobertura} = {cob * 100:.1f} %",
                 fontweight="normal", fontsize=9)
    return im

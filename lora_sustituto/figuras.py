"""Mapa de cobertura (tarea 6.4): relieve de Ω, sensores cubiertos y sin cubrir según el modelo físico base, la
ubicación elegida por cada método y las candidatas manuales."""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LightSource, LinearSegmentedColormap

from . import config as C

MARCAS = {"Exhaustiva física (malla 100 m)": ("s", "#0b0b0b"), "Exhaustiva sustituto (malla 100 m)": ("D", "#6250d6"),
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
    lado = (z.x1 - z.x0) / 1000
    ax.plot([0, lado, lado, 0, 0], [0, 0, lado, lado, 0], color="#eda100", lw=1.8, label="Zona de búsqueda Ω")
    # Límites de los cuadrantes del campo de entrenamiento que crucen Ω
    cx, cy = (C.CAMPO_ENTRENAMIENTO[0] + C.CAMPO_ENTRENAMIENTO[2]) / 2, (C.CAMPO_ENTRENAMIENTO[1] + C.CAMPO_ENTRENAMIENTO[3]) / 2
    if z.x0 < cx < z.x1:
        ax.axvline(km(cx, z.x0), color="white", ls=":", lw=1)
    if z.y0 < cy < z.y1:
        ax.axhline(km(cy, z.y0), color="white", ls=":", lw=1)
    # Sensores según el modelo físico con la ubicación del método elegido
    (fg, cg), _ = soluciones[metodo_cobertura]
    ok = C.balance_db() - exp.ev_fis.perdidas([fg], [cg])[0] - C.SENSIBILIDAD_DBM[sf] >= mseg   # regla de cobertura_sensores
    cob = ok.mean()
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
    ax.set_title(titulo or f"SF{sf}, Mseg = {mseg:g} dB: cobertura física con la ubicación de {metodo_cobertura} = {cob * 100:.1f} %",
                 fontweight="normal", fontsize=9)
    return im


# ── Mapa de la solución de despliegue (fase 5, figura 19 del cuaderno CRISP y póster) ─────────────
# Paleta del póster (YlGnBu). Con señal: verde azulado claro y pequeño; sin señal: azul oscuro, más grande y con borde
# blanco; gateways: triángulos amarillo claro con borde oscuro. Se distinguen por luminosidad y tamaño, no por tono
# rojo–verde, así que se leen igual con daltonismo.
CON_SENAL, SIN_SENAL, GATEWAY, TINTA_MAPA = "#41b6c4", "#225ea8", "#ffffcc", "#0f2236"
RELIEVE = LinearSegmentedColormap.from_list("relieve", ["#d6d3cc", "#9a958b", "#56524b"])   # gris cálido neutro


def mapa_solucion(ax, mde, f_nodo, c_nodo, cubierto, f_gw, c_gw, leyenda=True, texto=9):
    """Relieve sombreado de la zona (norte arriba, ejes en km), nodos con señal en verde azulado, sin señal en
    azul oscuro y los gateways como triángulos amarillos. `mde` es la matriz N × N de elevación (fila 0 = norte), como en cargar_zona."""
    cubierto = np.asarray(cubierto, dtype=bool)
    lado = mde.shape[0] * C.CELDA / 1000
    km_x = lambda c: (np.asarray(c) + 0.5) * C.CELDA / 1000
    km_y = lambda f: lado - (np.asarray(f) + 0.5) * C.CELDA / 1000
    # Color por elevación modulado por el sombreado: el relieve se lee sin saturar a blanco ni a negro
    lo, hi = np.percentile(mde, [1, 99])
    color = RELIEVE(np.clip((mde - lo) / (hi - lo), 0, 1))[..., :3]
    sombra = LightSource(azdeg=315, altdeg=40).hillshade(mde, vert_exag=2.5, dx=C.CELDA, dy=C.CELDA)
    rgb = np.clip(color * (0.45 + 0.75 * sombra[..., None]), 0, 1)
    ax.imshow(rgb, extent=(0, lado, 0, lado), interpolation="lanczos", zorder=0)
    ax.scatter(km_x(c_nodo[cubierto]), km_y(f_nodo[cubierto]), s=texto * 1.1, color=CON_SENAL, alpha=0.95,
               edgecolors="white", linewidths=texto * 0.02, zorder=2)
    ax.scatter(km_x(c_nodo[~cubierto]), km_y(f_nodo[~cubierto]), s=texto * 2.2, color=SIN_SENAL,
               edgecolors="white", linewidths=texto * 0.05, zorder=3)
    ax.scatter(km_x(c_gw), km_y(f_gw), marker="^", s=texto * 32, color=GATEWAY, edgecolors=TINTA_MAPA,
               linewidths=texto * 0.2, zorder=5, clip_on=False)
    # Ejes en km, discretos
    ax.set_xlim(0, lado); ax.set_ylim(0, lado); ax.set_aspect("equal")
    marcas = np.arange(0, lado + 0.1, 2)
    ax.set_xticks(marcas); ax.set_yticks(marcas)
    ax.tick_params(labelsize=texto, length=texto * 0.35, width=0.6, colors="#4b5b6c", pad=texto * 0.3)
    for s in ax.spines.values():
        s.set_visible(True); s.set_color("#c9d3de"); s.set_linewidth(0.8)
    ax.set_xlabel("Este (km)", fontsize=texto, color="#4b5b6c")
    ax.set_ylabel("Norte (km)", fontsize=texto, color="#4b5b6c")
    # Norte
    ax.add_patch(plt.Rectangle((0.915, 0.835), 0.07, 0.15, transform=ax.transAxes, fc="white", ec="#c9d3de",
                               lw=0.6, alpha=0.92, zorder=6))
    ax.annotate("", xy=(0.95, 0.97), xytext=(0.95, 0.885), xycoords="axes fraction",
                arrowprops=dict(arrowstyle="-|>,head_width=0.35,head_length=0.7", color=TINTA_MAPA, lw=texto * 0.15),
                zorder=7)
    ax.text(0.95, 0.858, "N", transform=ax.transAxes, ha="center", va="center", fontsize=texto,
            fontweight="bold", color=TINTA_MAPA, zorder=7)
    if leyenda:
        n, k = cubierto.size, int(cubierto.sum())
        h = [plt.Line2D([], [], ls="", marker="o", ms=texto * 0.6, mfc=CON_SENAL, mec="none",
                        label=f"Nodo con señal: {k} ({k / n * 100:.1f} %)".replace(".", ",")),
             plt.Line2D([], [], ls="", marker="o", ms=texto * 0.85, mfc=SIN_SENAL, mec="white",
                        label=f"Nodo sin señal: {n - k} ({(n - k) / n * 100:.1f} %)".replace(".", ",")),
             plt.Line2D([], [], ls="", marker="^", ms=texto * 1.3, mfc=GATEWAY, mec=TINTA_MAPA,
                        label=f"Gateway ({len(np.atleast_1d(f_gw))})")]
        ax.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=3, frameon=False,
                  fontsize=texto, handletextpad=0.3, columnspacing=1.4)
    return ax

#!/usr/bin/env python3
"""Genera todos los datos, tablas y figuras de RecopilacionDatos_LlanoGrande.ipynb y los guarda ordenados.

Es el mismo flujo del cuaderno (misma semilla y mismo orden de sorteos), pero sin Jupyter y con las alturas de antena
del artículo (gateway de 4 a 30 m, nodo a 1 m; el cuaderno usa 6 a 30 m y 1,5 m): cada figura se guarda como PNG, cada tabla como CSV y cada dato intermedio o final en su formato
(GeoTIFF, GeoPackage, NPZ, CSV). Todo queda dentro de la carpeta de este script, una subcarpeta por etapa:

    00_entorno/        versiones y parámetros
    01_curvas_nivel/   validación y limpieza de las curvas IGN 1:5000          (sección 2.2)
    02_mde/            interpoladores candidatos y MDE elegido                  (sección 2.3)
    03_terreno/        pendiente, orientación, TPI, distancia a curva, variograma (sección 2.4)
    04_particion/      cuadrantes de Llano Grande                               (sección 2.5)
    05_muestreo/       emplazamientos candidatos y pares gateway–nodo           (sección 2.6)
    06_simulador/      pruebas, rendimiento y perfiles de ejemplo               (sección 2.7)
    07_conjuntos/      conjuntos X, y finales                                   (sección 2.8)
    08_resultados/     etiqueta, comparación de zonas, línea base, curva de aprendizaje (sección 3)

Dentro de cada etapa: figuras/, tablas/ y datos/. Al final se escribe README.md con el inventario de
archivos y registro_ejecucion.txt con todo lo que se imprimió.

Uso, desde la carpeta del proyecto:
    .venv/bin/python RecopilaciónDeDatos/generar_datos.py
"""
import hashlib
import json
import platform
import sys
import time
import tracemalloc
import urllib.request
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import matplotlib as mpl

mpl.use("Agg")   # sin ventanas: las figuras solo se guardan

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
import scipy
import shapely
import sklearn
from matplotlib.collections import LineCollection
from matplotlib.colors import LightSource, LinearSegmentedColormap, ListedColormap
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.interpolate import CloughTocher2DInterpolator, LinearNDInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, uniform_filter
from scipy.spatial import Delaunay
from scipy.spatial.distance import pdist
from scipy.stats import ks_2samp, skew, spearmanr
from sklearn.ensemble import HistGradientBoostingRegressor

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# Salidas: rutas, registro e inventario
# ═════════════════════════════════════════════════════════════════════════════════════════════════

AQUI = Path(__file__).resolve().parent     # carpeta de salida (la de este script)
# Carpeta donde están las curvas de origen. Tras separar el repositorio en MachineLearning/ e Investigacion/,
# las curvas viven con el cuaderno de las fases 1-2 de Aprendizaje Automático.
RAIZ = AQUI.parents[1] / "MachineLearning" / "Fase1-2_RecopilacionDeDatos"

ETAPAS = {
    "00_entorno": "Versiones de software y parámetros con los que se generó todo.",
    "01_curvas_nivel": "Validación y limpieza de las curvas de nivel IGN 1:5000 (sección 2.2).",
    "02_mde": "Construcción del modelo digital de elevación: candidatos, criterio de elección y MDE final (sección 2.3).",
    "03_terreno": "Análisis exploratorio del terreno: variables derivadas por celda y autocorrelación espacial (sección 2.4).",
    "04_particion": "Partición de Llano Grande en cuatro cuadrantes para validación cruzada espacial (sección 2.5).",
    "05_muestreo": "Emplazamientos candidatos (gateways) y pares gateway–nodo, con su representatividad (sección 2.6).",
    "06_simulador": "Simulador de propagación (espacio libre + Bullington): pruebas, rendimiento y perfiles de ejemplo (sección 2.7).",
    "07_conjuntos": "Conjuntos de datos finales X, y por zona, listos para la fase de modelado (sección 2.8).",
    "08_resultados": "Discusión de resultados: variable objetivo, comparación entre zonas, línea base y suficiencia de datos (sección 3).",
}
INVENTARIO = []   # (ruta, descripción) de cada archivo generado, para el README


class _Tee:
    # Copia todo lo que se imprime a la consola y al registro.
    def __init__(self, *flujos):
        self.flujos = flujos

    def write(self, s):
        for f in self.flujos:
            f.write(s)

    def flush(self):
        for f in self.flujos:
            f.flush()


REGISTRO = open(AQUI / "registro_ejecucion.txt", "w", encoding="utf-8")
sys.stdout = _Tee(sys.__stdout__, REGISTRO)


def titulo(texto):
    print(f"\n{'═' * 100}\n{texto}\n{'═' * 100}")


def ruta(etapa, tipo, nombre):
    r = AQUI / etapa / tipo / nombre     # el nombre puede llevar subcarpeta, p. ej. "llano_grande/tpi_m.tif"
    r.parent.mkdir(parents=True, exist_ok=True)
    return r


def registrar(r, desc):
    INVENTARIO.append((r, desc))
    print(f"  → {r.relative_to(AQUI)}")


def guardar_figura(fig, etapa, nombre, desc):
    r = ruta(etapa, "figuras", nombre + ".png")
    fig.savefig(r, dpi=200, bbox_inches="tight")
    plt.close(fig)
    registrar(r, desc)


def guardar_tabla(df, etapa, nombre, desc, index=True):
    print(df.to_string())
    r = ruta(etapa, "tablas", nombre + ".csv")
    df.to_csv(r, index=index, float_format="%.4f", encoding="utf-8")
    registrar(r, desc)


def guardar_raster(a, z, etapa, nombre, desc, dtype="float32", nodata=None):
    r = ruta(etapa, "datos", nombre + ".tif")
    with rasterio.open(r, "w", driver="GTiff", height=N, width=N, count=1, dtype=dtype, crs=f"EPSG:{EPSG}",
                       transform=z.transformacion, nodata=nodata, compress="deflate") as dst:
        dst.write(a.astype(dtype), 1)
    registrar(r, desc)
    return r


T_INICIO = time.perf_counter()
print(f"Ejecución del {datetime.now():%Y-%m-%d %H:%M:%S}. Salida en {AQUI}")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.1 Recursos, parámetros y estilo
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.1 Recursos")

SEMILLA = 42
EPSG = 8908               # CRTM05
N = 1000                  # celdas por lado
CELDA = 10.0              # m
LADO = N * CELDA          # 10 km

# Las dos zonas de estudio: recuadros de 10 x 10 km definidos por su centro en CRTM05.
ZONAS = {
    "llano_grande": SimpleNamespace(nombre="Llano Grande", papel="desarrollo", centro=(508882, 1098446),
                                    archivo=RAIZ / "CurvasNivelLlanoGrande.json"),
    "los_santos": SimpleNamespace(nombre="Los Santos norte", papel="prueba externa", centro=(505750, 1076550),
                                  archivo=RAIZ / "datos" / "crudos" / "CurvasNivelLosSantos.json"),
}
for z in ZONAS.values():
    cx, cy = z.centro
    z.x0, z.y0, z.x1, z.y1 = cx - LADO / 2, cy - LADO / 2, cx + LADO / 2, cy + LADO / 2
    z.extent = (z.x0, z.x1, z.y0, z.y1)
    z.transformacion = from_origin(z.x0, z.y1, CELDA, CELDA)
    # Centros de celda; la fila 0 es la del norte.
    z.GX, z.GY = np.meshgrid(z.x0 + CELDA * (np.arange(N) + 0.5), z.y1 - CELDA * (np.arange(N) + 0.5))
LG, LS = ZONAS["llano_grande"], ZONAS["los_santos"]

# Estilo común de las figuras.
TINTA, TINTA2, REJILLA = "#0b0b0b", "#52514e", "#e1e0d9"
AZUL, NARANJA, AQUA, VIOLETA, AMARILLO = "#2a78d6", "#eb6834", "#1baf7a", "#6250d6", "#eda100"
COLOR_ZONA = {"llano_grande": AZUL, "los_santos": NARANJA}
SECUENCIAL = LinearSegmentedColormap.from_list("azules", ["#cde2fb", "#5598e7", "#0d366b"])
DIVERGENTE = LinearSegmentedColormap.from_list("div", ["#eb6834", "#f0efec", "#2a78d6"])
mpl.rcParams.update({
    "figure.dpi": 110, "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c3c2b7",
    "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
    "legend.frameon": False, "grid.color": REJILLA, "grid.linewidth": 0.6, "lines.linewidth": 2,
})
pd.options.display.float_format = "{:,.2f}".format
pd.options.display.width = 200


def sin_ejes(ax):
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


MODULOS = (np, scipy, pd, gpd, shapely, rasterio, mpl, sklearn)
versiones = pd.DataFrame({"versión": {"python": platform.python_version(), "máquina": platform.machine(),
                                      **{m.__name__: m.__version__ for m in MODULOS}}})
guardar_tabla(versiones, "00_entorno", "versiones", "Versión de Python y de cada biblioteca usada.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.2 Adquisición y validación de las curvas de nivel
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.2 Adquisición y validación de las curvas de nivel")

WFS = ("https://geos.snitcr.go.cr/be/IGN_5/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=curvas_5000"
       "&outputFormat=application/json&srsName=urn:ogc:def:crs:EPSG::{epsg}&bbox={x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f},urn:ogc:def:crs:EPSG::{epsg}")


def descargar_curvas(z, margen=500):
    # Descarga las curvas que tocan el recuadro de la zona (más un margen) si el archivo no existe.
    if z.archivo.is_file():
        return "archivo local"
    z.archivo.parent.mkdir(parents=True, exist_ok=True)
    url = WFS.format(epsg=EPSG, x0=z.x0 - margen, y0=z.y0 - margen, x1=z.x1 + margen, y1=z.y1 + margen)
    urllib.request.urlretrieve(url, z.archivo)
    return "descargado ahora"


for z in ZONAS.values():
    print(f"{z.nombre}: {descargar_curvas(z)}, {z.archivo.stat().st_size / 1e6:.0f} MB ({z.archivo})")

LONG_MIN = 1.0   # m; por debajo de esto un tramo no describe relieve a escala 1:5000
MARGEN = 400     # m de datos alrededor del recuadro, para que el borde no quede sin apoyo


def cargar_y_limpiar(z):
    # Valida las curvas de una zona, elimina tramos degenerados y recorta al recuadro más un margen.
    curvas = gpd.read_file(z.archivo)
    assert curvas.crs.to_epsg() == EPSG, "El sistema de referencia no es CRTM05"
    assert (curvas.geom_type == "LineString").all(), "Hay geometrías que no son líneas"
    assert curvas.geometry.is_valid.all() and not curvas.geometry.is_empty.any()
    assert curvas["elevacion"].notna().all(), "Hay curvas sin cota"
    assert curvas["id"].is_unique, "Hay identificadores repetidos"
    cotas = np.sort(curvas["elevacion"].unique())
    assert set(np.diff(cotas)) == {10}, "La equidistancia entre curvas no es constante"
    # Coherencia entre capa y cota: las curvas índice (A02) son exactamente las múltiplos de 50 m.
    assert ((curvas["layer"] == "A02") == (curvas["elevacion"] % 50 == 0)).all()
    bx0, by0, bx1, by1 = curvas.total_bounds
    holgura = min(z.x0 - bx0, z.y0 - by0, bx1 - z.x1, by1 - z.y1)
    assert holgura > MARGEN, "Las curvas no cubren el recuadro con el margen requerido"

    longitud = curvas.length
    degenerados = longitud < LONG_MIN
    duplicados = curvas.geometry.normalize().duplicated() & ~degenerados
    limpias = curvas[~degenerados & ~duplicados]
    caja = shapely.box(z.x0 - MARGEN, z.y0 - MARGEN, z.x1 + MARGEN, z.y1 + MARGEN)
    limpias = gpd.clip(limpias, caja).explode(index_parts=False)
    limpias = limpias[limpias.geom_type == "LineString"].reset_index(drop=True)
    z.curvas = limpias
    return {
        "Tramos descargados": len(curvas),
        "Cota mínima (m)": cotas[0], "Cota máxima (m)": cotas[-1],
        "Curvas índice (A02)": int((curvas["layer"] == "A02").sum()),
        "Longitud descargada (km)": longitud.sum() / 1000,
        "Holgura mínima fuera del recuadro (m)": holgura,
        "Tramos de menos de 1 m": int(degenerados.sum()),
        "  de ellos, de menos de 1 cm": int((longitud < 0.01).sum()),
        "  longitud que suman (m)": longitud[degenerados].sum(),
        "Geometrías duplicadas": int(duplicados.sum()),
        "Tramos tras limpiar y recortar": len(limpias),
        "Longitud tras limpiar y recortar (km)": limpias.length.sum() / 1000,
    }


guardar_tabla(pd.DataFrame({z.nombre: cargar_y_limpiar(z) for z in ZONAS.values()}), "01_curvas_nivel",
              "validacion_curvas", "Resultado de la validación y la limpieza de las curvas de cada zona.")
for clave, z in ZONAS.items():
    r = ruta("01_curvas_nivel", "datos", f"curvas_limpias_{clave}.gpkg")
    z.curvas.to_file(r, driver="GPKG")
    registrar(r, f"Curvas de nivel de {z.nombre} tras limpiar y recortar al recuadro + {MARGEN} m (abrir en QGIS).")

fig, axs = plt.subplots(1, 2, figsize=(11, 5.4), constrained_layout=True)
vmin = min(z.curvas["elevacion"].min() for z in ZONAS.values())
vmax = max(z.curvas["elevacion"].max() for z in ZONAS.values())
for ax, z in zip(axs, ZONAS.values()):
    cotas_l = z.curvas["elevacion"].to_numpy()
    lc = LineCollection([np.asarray(g.coords) for g in z.curvas.geometry], array=cotas_l, cmap=SECUENCIAL,
                        linewidths=np.where(cotas_l % 50 == 0, 0.6, 0.2))  # curvas índice más gruesas
    lc.set_clim(vmin, vmax)
    ax.add_collection(lc)
    ax.plot([z.x0, z.x1, z.x1, z.x0, z.x0], [z.y0, z.y0, z.y1, z.y1, z.y0], color=TINTA, lw=1.2)
    ax.autoscale(); ax.set_aspect("equal"); ax.ticklabel_format(style="plain", useOffset=False)
    ax.tick_params(labelsize=7); ax.set_xlabel("Este CRTM05 (m)")
    ax.set_title(f"{z.nombre} ({z.papel}): {len(z.curvas):,} tramos", fontweight="normal")
axs[0].set_ylabel("Norte CRTM05 (m)")
fig.colorbar(lc, ax=axs, shrink=0.8, pad=0.01).set_label("Elevación (m)")
fig.suptitle("Figura 1. Curvas de nivel IGN 1:5000 de las dos zonas tras la limpieza (recuadro de estudio en negro)",
             x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "01_curvas_nivel", "fig01_curvas_nivel", "Figura 1: curvas de nivel de las dos zonas tras la limpieza.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.3 Construcción del modelo digital de elevación
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.3 Construcción del modelo digital de elevación")

PASO = 10.0   # separación máxima entre vértices de una curva (m)


def puntos_de_apoyo(tramos):
    # Vértices densificados de las curvas, sin repetidos: (xy, z).
    geom = shapely.segmentize(tramos.geometry.values, PASO)
    xy, i = shapely.get_coordinates(geom, return_index=True)
    cota = tramos["elevacion"].to_numpy(float)[i]
    _, unicos = np.unique(np.round(xy, 2), axis=0, return_index=True)
    return xy[unicos], cota[unicos]


def interpolar(z, xy, cota):
    # Los cuatro MDE candidatos de una zona sobre una misma triangulación.
    tri = Delaunay(xy - z.centro)
    gx, gy = z.GX - z.centro[0], z.GY - z.centro[1]
    tin = LinearNDInterpolator(tri, cota)(gx, gy)
    ct = CloughTocher2DInterpolator(tri, cota)(gx, gy)
    ct = np.clip(ct, tin - 10, tin + 10)
    return {
        "TIN lineal": tin,
        "Clough–Tocher": ct,
        "TIN + gaussiano": gaussian_filter(tin, 1, mode="nearest"),
        "Clough–Tocher + gaussiano": gaussian_filter(ct, 1, mode="nearest"),
    }


t0 = time.perf_counter()
for z in ZONAS.values():
    z.candidatos = interpolar(z, *puntos_de_apoyo(z.curvas))
    assert all(not np.isnan(a).any() for a in z.candidatos.values()), f"Hay celdas sin dato en {z.nombre}"
print(f"Interpolación de los cuatro candidatos en las dos zonas: {time.perf_counter() - t0:.1f} s")


def pendiente_grados(a):
    dy, dx = np.gradient(a, CELDA)
    return np.degrees(np.arctan(np.hypot(dx, dy)))


def indicadores(a):
    h = np.histogram(a % 10, bins=10, range=(0, 10))[0] / a.size * 100
    return {
        "En cota de curva (%)": (np.abs(a - np.round(a / 10) * 10) < 0.05).mean() * 100,
        "Celdas planas (%)": (pendiente_grados(a) < 0.01).mean() * 100,
        "Décimo más lleno de z mod 10 (%)": h.max(),
    }


rng = np.random.default_rng(SEMILLA)
errores = {k: [] for k in LG.candidatos}
for rep in range(3):
    retenida = rng.random(len(LG.curvas)) < 0.10
    xy_r, z_r = puntos_de_apoyo(LG.curvas[retenida])
    dentro = (xy_r[:, 0] > LG.x0 + 20) & (xy_r[:, 0] < LG.x1 - 20) & (xy_r[:, 1] > LG.y0 + 20) & (xy_r[:, 1] < LG.y1 - 20)
    xy_r, z_r = xy_r[dentro], z_r[dentro]
    parcial = interpolar(LG, *puntos_de_apoyo(LG.curvas[~retenida]))
    col = (xy_r[:, 0] - LG.x0) / CELDA - 0.5
    fil = (LG.y1 - xy_r[:, 1]) / CELDA - 0.5
    for k, a in parcial.items():
        e = map_coordinates(a, [fil, col], order=1, mode="nearest") - z_r
        errores[k].append([np.sqrt(np.mean(e ** 2)), e.mean(), np.percentile(np.abs(e), 95)])

comparacion = pd.DataFrame({k: indicadores(a) for k, a in LG.candidatos.items()}).T
for k, v in errores.items():
    v = np.array(v)
    comparacion.loc[k, "RMSE en curvas retenidas (m)"] = v[:, 0].mean()
    comparacion.loc[k, "± entre repeticiones"] = v[:, 0].std()
    comparacion.loc[k, "Sesgo (m)"] = v[:, 1].mean()
    comparacion.loc[k, "Error p95 (m)"] = v[:, 2].mean()
guardar_tabla(comparacion, "02_mde", "comparacion_interpoladores",
              "Indicadores de artefacto y error en curvas retenidas de los cuatro interpoladores (Llano Grande).")

# Decisión del estudio: el MDE se construye con Clough–Tocher (declarado en tex/main.tex, Fase 1).
# Las comprobaciones confirman que sigue siendo el de menor error y que reduce el escalonamiento del TIN.
ELEGIDO = "Clough–Tocher"
tin, mde_lg = LG.candidatos["TIN lineal"], LG.candidatos[ELEGIDO]
print("Interpolador del estudio:", ELEGIDO)
assert comparacion["RMSE en curvas retenidas (m)"].idxmin() == ELEGIDO, "Clough–Tocher ya no es el de menor error"
assert comparacion.loc[ELEGIDO, "En cota de curva (%)"] < comparacion.loc["TIN lineal", "En cota de curva (%)"]

anterior = RAIZ / "mde_llano_grande.tif"
if anterior.is_file():
    with rasterio.open(anterior) as src:
        dif = np.abs(src.read(1) - tin)
        print(f"TIN lineal de este cuaderno frente al MDE anterior: diferencia media {dif.mean():.3f} m, "
              f"máxima {dif.max():.1f} m, {(dif > 0.5).mean() * 100:.2f} % de las celdas difieren más de 0,5 m")

fig = plt.figure(figsize=(8.6, 7.2))
gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.9], hspace=0.3, wspace=0.05)
ax = fig.add_subplot(gs[0, :])
bordes = np.arange(11)
ancho = 0.38
for i, (nombre, a, color) in enumerate((("TIN lineal", tin, NARANJA), (ELEGIDO, mde_lg, AZUL))):
    h = np.histogram(a % 10, bins=bordes)[0] / a.size * 100
    ax.bar(bordes[:-1] + 0.5 + (i - 0.5) * ancho, h, width=ancho - 0.04, color=color, label=nombre)
ax.axhline(10, color=TINTA2, lw=1, ls="--")
ax.annotate("reparto uniforme esperado (10 %)", (5, 10), xytext=(0, 4), textcoords="offset points",
            ha="center", fontsize=8, color=TINTA2)
ax.set_xticks(bordes); ax.set_xlim(0, 10)
ax.set_xlabel("Posición de la celda entre dos curvas consecutivas: z mod 10 (m)")
ax.set_ylabel("Celdas (%)"); ax.legend(loc="upper right", ncols=2)
ax.set_title("Figura 2. Escalonamiento del MDE de Llano Grande antes y después de cambiar el interpolador")

f0, c0 = np.unravel_index(np.argmax(uniform_filter((pendiente_grados(tin) < 0.01).astype(float), 200)), tin.shape)
f0, c0 = np.clip(f0 - 100, 0, N - 200), np.clip(c0 - 100, 0, N - 200)
luz = LightSource(azdeg=315, altdeg=35)
for j, (nombre, a) in enumerate((("TIN lineal", tin), (ELEGIDO, mde_lg))):
    axz = fig.add_subplot(gs[1, j])
    axz.imshow(luz.hillshade(a[f0:f0 + 200, c0:c0 + 200], vert_exag=2, dx=CELDA, dy=CELDA), cmap="gray")
    axz.set_title(f"{nombre}: relieve sombreado, ventana de 2 × 2 km", fontweight="normal", fontsize=9)
    sin_ejes(axz)
guardar_figura(fig, "02_mde", "fig02_escalonamiento_mde",
               "Figura 2: histograma de z mod 10 y relieve sombreado, TIN lineal frente al interpolador elegido.")

# Los cuatro candidatos de Llano Grande, por si se quieren comparar en un SIG.
for k, a in LG.candidatos.items():
    nombre = k.lower().replace("–", "_").replace(" + ", "_").replace(" ", "_")
    guardar_raster(a, LG, "02_mde", f"candidatos/llano_grande_{nombre}", f"MDE candidato «{k}» de Llano Grande.")

filas_mde = {}
for clave, z in ZONAS.items():
    mde = z.candidatos[ELEGIDO]
    r = guardar_raster(mde, z, "02_mde", f"mde_{clave}",
                       f"MDE final de {z.nombre} ({ELEGIDO}), 1000 × 1000 celdas de 10 m, EPSG:{EPSG}.", nodata=-9999.0)
    with rasterio.open(r) as src:
        assert src.crs.to_epsg() == EPSG and src.shape == (N, N) and src.res == (CELDA, CELDA)
        assert src.bounds == (z.x0, z.y0, z.x1, z.y1)
        leido = src.read(1)
        assert not (leido == src.nodata).any() and np.allclose(leido, mde, atol=1e-3)
    z.mde = leido.astype(np.float64)   # en adelante se trabaja con lo que quedó en disco
    filas_mde[z.nombre] = {"Archivo": r.name, "Tamaño (MB)": r.stat().st_size / 1e6,
                           **indicadores(z.candidatos["TIN lineal"]), **{f"{k} → {ELEGIDO}": v for k, v in indicadores(mde).items()}}
    del z.candidatos
guardar_tabla(pd.DataFrame(filas_mde), "02_mde", "mde_guardados",
              "Indicadores de artefacto del TIN lineal frente al MDE final en cada zona.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.4 Análisis exploratorio del terreno
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.4 Análisis exploratorio del terreno")


def describir(a):
    return [a.min(), np.percentile(a, 5), np.median(a), a.mean(), np.percentile(a, 95), a.max()]


resumen_terreno = {}
for clave, z in ZONAS.items():
    z.pend = pendiente_grados(z.mde)
    dy, dx = np.gradient(z.mde, CELDA)                     # dy positivo hacia el sur (la fila 0 es el norte)
    z.orient = np.degrees(np.arctan2(-dx, dy)) % 360       # rumbo hacia el que mira la ladera
    z.tpi = z.mde - uniform_filter(z.mde, 31, mode="nearest")
    sobre_curva = rasterize(((g, 1) for g in z.curvas.geometry), out_shape=(N, N), transform=z.transformacion,
                            fill=0, all_touched=True, dtype="uint8")
    z.dist_curva = distance_transform_edt(sobre_curva == 0) * CELDA
    z.sombra = LightSource(azdeg=315, altdeg=45).hillshade(z.mde, vert_exag=1.5, dx=CELDA, dy=CELDA)
    for nombre, a in (("Elevación (m)", z.mde), ("Pendiente (°)", z.pend), ("TPI (m)", z.tpi), ("Distancia a curva (m)", z.dist_curva)):
        resumen_terreno[(nombre, z.nombre)] = describir(a)
    print(f"{z.nombre}: celdas a más de 50 m de cualquier curva {(z.dist_curva > 50).mean() * 100:.2f} %, "
          f"con pendiente menor de 2° {(z.pend < 2).mean() * 100:.2f} %, "
          f"laderas que miran al S o SO {np.isin(((z.orient + 22.5) // 45).astype(int) % 8, (4, 5)).mean() * 100:.0f} %")
    for attr, nombre, desc in (("pend", "pendiente_grados", "Pendiente en grados"),
                               ("orient", "orientacion_grados", "Orientación de la ladera (rumbo, 0 = norte, en grados)"),
                               ("tpi", "tpi_m", "Índice de posición topográfica, entorno de 310 × 310 m"),
                               ("dist_curva", "distancia_curva_m", "Distancia a la curva de nivel más cercana en m"),
                               ("sombra", "relieve_sombreado", "Relieve sombreado (0–1), iluminación de Horn desde el NO")):
        guardar_raster(getattr(z, attr), z, "03_terreno", f"{clave}/{nombre}", f"{desc}, {z.nombre}.")
guardar_tabla(pd.DataFrame(resumen_terreno, index=["mínimo", "p5", "mediana", "media", "p95", "máximo"]).T,
              "03_terreno", "resumen_terreno", "Estadísticos de elevación, pendiente, TPI y distancia a curva por zona.")

fig, axs = plt.subplots(2, 4, figsize=(13, 6.6), constrained_layout=True)
escalas = [("Elevación (m)", "mde", SECUENCIAL, dict(vmin=min(z.mde.min() for z in ZONAS.values()), vmax=max(z.mde.max() for z in ZONAS.values()))),
           ("Pendiente (°)", "pend", SECUENCIAL, dict(vmin=0, vmax=55)),
           ("Posición topográfica, TPI (m)", "tpi", DIVERGENTE, dict(vmin=-40, vmax=40)),
           ("Distancia a la curva más cercana (m)", "dist_curva", SECUENCIAL, dict(vmin=0, vmax=60))]
for i, z in enumerate(ZONAS.values()):
    for j, (tit, attr, cmap, kw) in enumerate(escalas):
        ax = axs[i, j]
        im = ax.imshow(getattr(z, attr), cmap=cmap, extent=z.extent, **kw)
        if attr == "mde":
            ax.imshow(z.sombra, cmap="gray", extent=z.extent, alpha=0.35)
        sin_ejes(ax)
        if i == 0:
            ax.set_title(tit, fontweight="normal")
        if j == 0:
            ax.set_ylabel(z.nombre, fontsize=10, color=TINTA)
        if i == 1:
            fig.colorbar(im, ax=axs[:, j], orientation="horizontal", shrink=0.85, pad=0.02, aspect=30)
fig.suptitle("Figura 3. Morfología de las dos zonas con las mismas escalas (10 × 10 km, norte arriba)", x=0.01, ha="left",
             fontsize=10, fontweight="bold")
guardar_figura(fig, "03_terreno", "fig03_morfologia", "Figura 3: mapas de elevación, pendiente, TPI y distancia a curva.")

fig, axs = plt.subplots(1, 4, figsize=(13, 2.9), constrained_layout=True)
rumbos = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
for k, (clave, z) in enumerate(ZONAS.items()):
    kw = dict(histtype="step", color=COLOR_ZONA[clave], lw=1.6, density=True, label=z.nombre)
    axs[0].hist(z.mde.ravel(), bins=60, **kw)
    axs[1].hist(z.pend.ravel(), bins=60, range=(0, 60), **kw)
    axs[2].hist(z.tpi.ravel(), bins=60, range=(-60, 60), **kw)
    sector = ((z.orient + 22.5) // 45).astype(int) % 8
    axs[3].bar(np.arange(8) + (k - 0.5) * 0.4, np.bincount(sector.ravel(), minlength=8) / sector.size * 100,
               width=0.36, color=COLOR_ZONA[clave])
for ax, etiqueta in zip(axs, ("Elevación (m)", "Pendiente (°)", "TPI (m)", "Orientación de la ladera")):
    ax.set_xlabel(etiqueta)
for ax in axs[:3]:
    ax.set_yticks([])
axs[3].set_xticks(np.arange(8), rumbos); axs[3].set_ylabel("Celdas (%)"); axs[3].grid(axis="y"); axs[3].set_axisbelow(True)
axs[0].legend(loc="upper right")
fig.suptitle("Figura 4. Distribución de las variables del terreno en las dos zonas", x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "03_terreno", "fig04_distribuciones_terreno", "Figura 4: histogramas de las variables del terreno en las dos zonas.")

# Autocorrelación espacial.
rng = np.random.default_rng(SEMILLA)
muestra = rng.choice(N * N, 6000, replace=False)
fm, cm_ = np.divmod(muestra, N)
P = np.column_stack([cm_, fm]) * CELDA
h = pdist(P)
A = np.column_stack([P, np.ones(len(P))])
z_m = LG.mde[fm, cm_]
residuo = z_m - A @ np.linalg.lstsq(A, z_m, rcond=None)[0]
print(f"La tendencia regional (un plano) explica el {100 * (1 - residuo.var() / z_m.var()):.0f} % de la varianza de la elevación")

lags = np.arange(0, 5001, 100)
centro = (lags[:-1] + lags[1:]) / 2
k = np.digitize(h, lags) - 1
variograma, alcance = {}, {}
for nombre, v in (("Elevación sin tendencia", residuo), ("Pendiente", LG.pend[fm, cm_]), ("TPI", LG.tpi[fm, cm_])):
    g = pdist(v[:, None], "sqeuclidean") / 2
    gamma = np.array([g[k == i].mean() for i in range(centro.size)]) / v.var()
    variograma[nombre] = gamma
    for nivel in (0.80, 0.95):
        alcance[(nombre, nivel)] = centro[np.argmax(gamma >= nivel)] if (gamma >= nivel).any() else np.nan

fig, ax = plt.subplots(figsize=(7.5, 3.6))
for (nombre, gamma), color in zip(variograma.items(), (AZUL, NARANJA, AQUA)):
    ax.plot(centro, gamma, color=color, label=nombre)
ax.axhline(1, color=TINTA2, lw=1, ls="--")
ax.set_xlim(0, 5000); ax.set_ylim(0, 1.15); ax.grid(axis="y"); ax.set_axisbelow(True)
ax.set_xlabel("Distancia entre puntos, h (m)"); ax.set_ylabel("Semivarianza / varianza")
ax.legend(loc="lower right", bbox_to_anchor=(1, 0.08))
ax.set_title("Figura 5. Semivariograma normalizado de tres variables del terreno (Llano Grande)")
guardar_figura(fig, "03_terreno", "fig05_semivariograma", "Figura 5: semivariograma normalizado de tres variables (Llano Grande).")
guardar_tabla(pd.DataFrame(variograma, index=pd.Index(centro, name="distancia_m")), "03_terreno", "semivariograma",
              "Semivarianza normalizada por distancia (los puntos de la figura 5).")
guardar_tabla(pd.Series(alcance).unstack().rename(columns=lambda n: f"Distancia a la que alcanza el {n:.0%} de la varianza (m)"),
              "03_terreno", "alcance_semivariograma", "Distancia a la que cada variable alcanza el 80 % y el 95 % de su varianza.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.5 Partición: cuadrantes rotados y una zona externa
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.5 Partición: cuadrantes rotados y una zona externa")

NOMBRE_CUADRANTE = ["NO", "NE", "SO", "SE"]
fila_c, col_c = np.indices((N, N))
LG.grupo = (fila_c >= N // 2) * 2 + (col_c >= N // 2)     # pliegue 0..3 = cuadrante
LS.grupo = np.zeros((N, N), dtype=int)                    # la zona externa no se subdivide
guardar_raster(LG.grupo, LG, "04_particion", "cuadrantes_llano_grande",
               "Pliegue de cada celda de Llano Grande: 0 = NO, 1 = NE, 2 = SO, 3 = SE.", dtype="uint8")

fig, ax = plt.subplots(figsize=(5.2, 5.0))
ax.imshow(LG.grupo, cmap=ListedColormap([AZUL, AQUA, AMARILLO, VIOLETA]), extent=LG.extent, alpha=0.55)
ax.imshow(LG.sombra, cmap="gray", extent=LG.extent, alpha=0.35)
ax.axvline(LG.centro[0], color="white", lw=2.5); ax.axhline(LG.centro[1], color="white", lw=2.5)
for q in range(4):
    m = LG.grupo == q
    ax.text(LG.x0 + (q % 2 + 0.5) * LADO / 2, LG.y1 - (q // 2 + 0.5) * LADO / 2,
            f"Pliegue {q} ({NOMBRE_CUADRANTE[q]})\n{LG.mde[m].mean():.0f} m\npendiente {LG.pend[m].mean():.1f}°",
            ha="center", va="center", fontsize=8.5, color=TINTA, bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=3))
sin_ejes(ax)
ax.set_title("Figura 6. Los cuatro cuadrantes de Llano Grande\n(elevación y pendiente medias de cada uno)")
guardar_figura(fig, "04_particion", "fig06_cuadrantes", "Figura 6: los cuatro cuadrantes (pliegues) de Llano Grande.")

guardar_tabla(pd.DataFrame({**{f"Llano Grande, pliegue {q} ({NOMBRE_CUADRANTE[q]})": {
                                   "Área (km²)": (LG.grupo == q).sum() * CELDA ** 2 / 1e6,
                                   "Elevación media (m)": LG.mde[LG.grupo == q].mean(),
                                   "Pendiente media (°)": LG.pend[LG.grupo == q].mean(),
                                   "TPI, desviación estándar (m)": LG.tpi[LG.grupo == q].std()} for q in range(4)},
                             "Los Santos norte (prueba externa)": {"Área (km²)": LADO ** 2 / 1e6, "Elevación media (m)": LS.mde.mean(),
                                                                   "Pendiente media (°)": LS.pend.mean(), "TPI, desviación estándar (m)": LS.tpi.std()}}).T,
              "04_particion", "cuadrantes", "Área, elevación, pendiente y TPI de cada pliegue y de la zona externa.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.6 Diseño del muestreo de pares gateway–nodo
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.6 Diseño del muestreo de pares gateway–nodo")

NODOS_POR_GATEWAY = 200
N_GATEWAYS = {"llano_grande": 3000, "los_santos": 1000}
TRAMOS_DIST = np.array([100, 250, 500, 1000, 2000, 3000, 4000, 5000, 7000.0])
# Alturas de antena de la Tabla III del artículo (tarea 2.1): gateway con 4 m como valor base y nodo a 1 m.
# El cuaderno usaba gateway de 6 a 30 m y nodo a 1,5 m, por eso desde aquí las huellas SHA-256 difieren de las suyas.
ALTURAS_GW = np.array([4.0, 6, 12, 18, 24, 30])
H_NODO = 1.0


def tercil(a):
    return np.digitize(a, np.quantile(a, [1 / 3, 2 / 3]))


def muestrear_pares(z, n_gateways, rng):
    # Gateways estratificados por terreno; nodos del mismo grupo estratificados por distancia.
    estrato = (tercil(z.mde) * 9 + tercil(z.pend) * 3 + tercil(z.tpi)).ravel()
    z.estrato = estrato
    cuota = np.maximum(5, np.round(n_gateways * np.bincount(estrato, minlength=27) / estrato.size)).astype(int)
    z.gateways = np.concatenate([rng.choice(np.flatnonzero(estrato == s), cuota[s], replace=False) for s in range(27)])
    celdas_grupo = [np.flatnonzero(z.grupo.ravel() == g) for g in range(z.grupo.max() + 1)]
    par_gw, par_nodo = [], []
    for g in z.gateways:
        fg, cg = divmod(g, N)
        candidatas = celdas_grupo[z.grupo[fg, cg]]
        d = np.hypot(candidatas // N - fg, candidatas % N - cg) * CELDA
        tramo = np.digitize(d, TRAMOS_DIST) - 1
        presentes = np.unique(tramo[(tramo >= 0) & (tramo < TRAMOS_DIST.size - 1)])
        por_tramo = NODOS_POR_GATEWAY // presentes.size
        for b in presentes:
            opciones = candidatas[tramo == b]
            elegidas = rng.choice(opciones, min(por_tramo, opciones.size), replace=False)
            par_nodo.append(elegidas); par_gw.append(np.full(elegidas.size, g))
    p = SimpleNamespace(gw=np.concatenate(par_gw), nodo=np.concatenate(par_nodo))
    p.h_gw = rng.choice(ALTURAS_GW, p.gw.size)
    p.f_gw, p.c_gw = np.divmod(p.gw, N)
    p.f_nodo, p.c_nodo = np.divmod(p.nodo, N)
    p.dist = np.hypot(p.f_nodo - p.f_gw, p.c_nodo - p.c_gw) * CELDA
    p.grupo = z.grupo[p.f_gw, p.c_gw]
    assert (p.grupo == z.grupo[p.f_nodo, p.c_nodo]).all(), "Hay pares que cruzan de un cuadrante a otro"
    z.pares = p


rng = np.random.default_rng(SEMILLA)
t0 = time.perf_counter()
for clave, z in ZONAS.items():
    muestrear_pares(z, N_GATEWAYS[clave], rng)
    print(f"{z.nombre}: {z.gateways.size:,} gateways, {z.pares.gw.size:,} pares")
print(f"Muestreo: {time.perf_counter() - t0:.1f} s")

for clave, z in ZONAS.items():
    f, c = np.divmod(z.gateways, N)
    gws = pd.DataFrame({"celda": z.gateways, "fila": f, "columna": c,
                        "x_crtm05": z.x0 + CELDA * (c + 0.5), "y_crtm05": z.y1 - CELDA * (f + 0.5),
                        "elevacion_m": z.mde[f, c], "pendiente_grados": z.pend[f, c], "tpi_m": z.tpi[f, c],
                        "estrato": z.estrato[z.gateways], "pliegue": z.grupo[f, c] if z.papel == "desarrollo" else -1,
                        "n_pares": np.bincount(z.pares.gw, minlength=N * N)[z.gateways]})
    r = ruta("05_muestreo", "datos", f"gateways_{clave}.csv")
    gws.to_csv(r, index=False, float_format="%.3f")
    registrar(r, f"Emplazamientos candidatos de {z.nombre}: celda, coordenadas CRTM05, terreno, estrato y pares que generó.")

fig, axs = plt.subplots(1, 4, figsize=(12, 3.1), constrained_layout=True)
for ax, (nombre, attr) in zip(axs, (("Elevación (m)", "mde"), ("Pendiente (°)", "pend"), ("TPI (m)", "tpi"))):
    todo = getattr(LG, attr).ravel()
    rango = np.percentile(todo, [0.5, 99.5])
    ax.hist(todo, bins=30, range=rango, density=True, color=REJILLA, label="Todo el terreno")
    ax.hist(todo[LG.gateways], bins=30, range=rango, density=True, histtype="step", color=AZUL, lw=1.6, label="Gateways muestreados")
    ax.set_xlabel(nombre); ax.set_yticks([])
axs[0].legend(loc="upper left", bbox_to_anchor=(0, -0.28), ncols=2)
etiquetas_grupo = [(LG, q, f"Llano Grande, pliegue {q}", c) for q, c in enumerate((AZUL, AQUA, AMARILLO, VIOLETA))] + [(LS, 0, "Los Santos norte", NARANJA)]
for z, g, etiqueta, color in etiquetas_grupo:
    d = z.pares.dist[z.pares.grupo == g]
    axs[3].hist(d / 1000, bins=TRAMOS_DIST / 1000, histtype="step", color=color, lw=1.4, label=etiqueta,
                weights=np.full(d.size, 100 / d.size))
axs[3].set_xlabel("Distancia gateway–nodo (km)"); axs[3].set_ylabel("Pares del grupo (%)")
axs[3].set_ylim(0, 16); axs[3].legend(loc="lower left", fontsize=7)
fig.suptitle("Figura 7. Representatividad del muestreo: gateways frente al terreno (Llano Grande) y distancias por grupo",
             x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "05_muestreo", "fig07_representatividad", "Figura 7: gateways frente al terreno y distancias por grupo.")

ks = pd.DataFrame({z.nombre: {nombre: ks_2samp(getattr(z, attr).ravel()[z.gateways], getattr(z, attr).ravel()[muestra]).statistic
                              for nombre, attr in (("Elevación", "mde"), ("Pendiente", "pend"), ("TPI", "tpi"))} for z in ZONAS.values()})
print("Estadístico KS de los gateways frente al terreno de su zona:")
guardar_tabla(ks, "05_muestreo", "ks_gateways_vs_terreno", "Estadístico de Kolmogórov–Smirnov de los gateways frente al terreno.")
guardar_tabla(pd.DataFrame({etiqueta: {"Gateways": (z.grupo.ravel()[z.gateways] == g).sum(),
                                       "Pares": (z.pares.grupo == g).sum(),
                                       "Distancia mediana (m)": np.median(z.pares.dist[z.pares.grupo == g]),
                                       "Distancia máxima (m)": z.pares.dist[z.pares.grupo == g].max()}
                            for z, g, etiqueta, _ in etiquetas_grupo}).T,
              "05_muestreo", "pares_por_grupo", "Gateways, pares y distancias de cada pliegue y de la zona externa.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.7 Descriptores del trayecto y etiquetas por simulación
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.7 Descriptores del trayecto y etiquetas por simulación")

F_HZ = 915e6
LAMBDA = 299_792_458.0 / F_HZ
R_EFECTIVO = 4 / 3 * 6_371_000.0     # radio terrestre efectivo (m)
K_PERFIL = 1024                      # muestras por perfil
U = np.linspace(0, 1, K_PERFIL)


def J(nu):
    # Pérdida por difracción en un filo de cuchillo (UIT-R P.526), en dB.
    nu = np.asarray(nu, dtype=float)
    return np.where(nu > -0.78, 6.9 + 20 * np.log10(np.sqrt((nu - 0.1) ** 2 + 1) + nu - 0.1), 0.0)


def simular(perfil, d, z_tx, z_rx):
    # perfil: (n, K) cotas del terreno de gateway a nodo; d: (n,) distancia horizontal en m;
    # z_tx, z_rx: (n,) cota absoluta de cada antena. Devuelve descriptores y pérdidas en dB.
    u = U[1:-1]
    d1 = d[:, None] * u
    d2 = d[:, None] - d1
    h = perfil[:, 1:-1] + d1 * d2 / (2 * R_EFECTIVO)          # terreno + curvatura terrestre
    recta = z_tx[:, None] + (z_rx - z_tx)[:, None] * u
    despeje = recta - h
    r1 = np.sqrt(LAMBDA * d1 * d2 / d[:, None])               # radio de la primera zona de Fresnel
    nu = -np.sqrt(2) * despeje / r1

    # Bullington: pendientes de horizonte desde cada antena y filo equivalente en su intersección.
    s_tx = ((h - z_tx[:, None]) / d1).max(1)
    s_rx = ((h - z_rx[:, None]) / d2).max(1)
    los = s_tx < (z_rx - z_tx) / d
    with np.errstate(invalid="ignore", divide="ignore"):
        d_eq = (z_rx - z_tx + s_rx * d) / (s_tx + s_rx)
        nu_eq = (z_tx + s_tx * d_eq - (z_tx * (d - d_eq) + z_rx * d_eq) / d) * np.sqrt(2 * d / (LAMBDA * d_eq * (d - d_eq)))
    nu_max = nu.max(1)
    l_filo = J(np.where(los | ~np.isfinite(nu_eq), nu_max, nu_eq))
    l_dif = l_filo + (1 - np.exp(-l_filo / 6)) * (10 + 0.02 * d / 1000)
    l_libre = 20 * np.log10(4 * np.pi * np.hypot(d, z_rx - z_tx) / LAMBDA)

    j = nu.argmax(1)
    filas = np.arange(d.size)
    obstruido = despeje < 0
    cuerda = perfil[:, [0]] + (perfil[:, [-1]] - perfil[:, [0]]) * U
    return {
        "los": los.astype(np.int8),
        "despeje_fresnel_min": (despeje / r1).min(1),
        "h_obst_dom_m": -despeje[filas, j],
        "pos_obst_dom": u[j],
        "n_obstrucciones": (obstruido[:, 1:] & ~obstruido[:, :-1]).sum(1) + obstruido[:, 0],
        "frac_obstruida": obstruido.mean(1),
        "rugosidad_m": (perfil - cuerda).std(1),
        "perdida_libre_db": l_libre,
        "perdida_filo_db": l_filo,
        "perdida_difraccion_db": l_dif,
        "perdida_db": l_libre + l_dif,
    }


# Pruebas del simulador contra casos con solución conocida.
pruebas = []
d_p = np.array([5000.0])
z_tx_p, z_rx_p = np.array([60.0]), np.array([40.0])

plano = simular(np.zeros((1, K_PERFIL)), d_p, z_tx_p, z_rx_p)
teorica = 20 * np.log10(4 * np.pi * np.hypot(5000, 20) / LAMBDA)
assert plano["los"][0] == 1 and plano["perdida_difraccion_db"][0] == 0
assert np.isclose(plano["perdida_db"][0], teorica)
pruebas.append({"Caso": "Terreno plano a 5 km", "Simulador (dB)": plano["perdida_db"][0], "Esperado (dB)": teorica, "Pasa": True})

medio = K_PERFIL // 2
d1_p = 5000 * U[medio]; d2_p = 5000 - d1_p
recta_p = z_tx_p[0] + (z_rx_p[0] - z_tx_p[0]) * U[medio]
for nu_obj in (-1.0, 0.0, 0.5, 1.0, 2.0):
    perfil_p = np.zeros((1, K_PERFIL))
    perfil_p[0, medio] = recta_p + nu_obj / np.sqrt(2 * 5000 / (LAMBDA * d1_p * d2_p)) - d1_p * d2_p / (2 * R_EFECTIVO)
    r = simular(perfil_p, d_p, z_tx_p, z_rx_p)
    assert np.isclose(r["perdida_filo_db"][0], J(nu_obj), atol=0.01), nu_obj
    assert r["los"][0] == (nu_obj < 0)
    pruebas.append({"Caso": f"Filo único con ν = {nu_obj:+.1f}", "Simulador (dB)": r["perdida_filo_db"][0],
                    "Esperado (dB)": float(J(nu_obj)), "Pasa": True})
print("Todas las pruebas del simulador pasan.")
guardar_tabla(pd.DataFrame(pruebas), "06_simulador", "pruebas_simulador",
              "Pruebas del simulador contra espacio libre y J(ν) de UIT-R P.526.", index=False)

# Generación de las etiquetas por lotes.
LOTE = 10_000
tiempo_perfiles = [0.0]


def simular_lote(z, s):
    p = z.pares
    filas = p.f_gw[s, None] + (p.f_nodo[s] - p.f_gw[s])[:, None] * U
    cols = p.c_gw[s, None] + (p.c_nodo[s] - p.c_gw[s])[:, None] * U
    t = time.perf_counter()
    perfil = map_coordinates(z.mde, [filas, cols], order=1, mode="nearest")
    tiempo_perfiles[0] += time.perf_counter() - t
    return simular(perfil, p.dist[s], p.z_gw[s] + p.h_gw[s], p.z_nodo[s] + H_NODO)


for z in ZONAS.values():
    z.pares.z_gw, z.pares.z_nodo = z.mde[z.pares.f_gw, z.pares.c_gw], z.mde[z.pares.f_nodo, z.pares.c_nodo]

tracemalloc.start()
simular_lote(LG, slice(0, LOTE))
pico_mb = tracemalloc.get_traced_memory()[1] / 1e6
tracemalloc.stop()

tiempo_perfiles[0] = 0.0
t0 = time.perf_counter()
for z in ZONAS.values():
    lotes = [simular_lote(z, slice(i, i + LOTE)) for i in range(0, z.pares.gw.size, LOTE)]
    z.sim = {k: np.concatenate([l[k] for l in lotes]) for k in lotes[0]}
    assert all(np.isfinite(v).all() for v in z.sim.values()), "El simulador produjo valores no finitos"
segundos = time.perf_counter() - t0
n_total = sum(z.pares.gw.size for z in ZONAS.values())
us_par = segundos / n_total * 1e6

print(f"Pico de memoria de un lote de {LOTE:,} pares: {pico_mb:,.0f} MB")
print(f"Tiempo de simulación de {n_total:,} pares: {segundos:.1f} s, {us_par:.0f} µs por par "
      f"({tiempo_perfiles[0] / segundos * 100:.0f} % en extraer los perfiles del MDE)")
print(f"Proyección para 5 millones de pares: {us_par * 5e6 / 1e6 / 60:.1f} minutos en este mismo equipo")
guardar_tabla(pd.DataFrame({"valor": {"Pares simulados": n_total, "Tamaño de lote": LOTE,
                                      "Pico de memoria de un lote (MB)": pico_mb, "Tiempo total (s)": segundos,
                                      "Tiempo por par (µs)": us_par,
                                      "Fracción en extraer perfiles (%)": tiempo_perfiles[0] / segundos * 100,
                                      "Proyección para 5 millones de pares (min)": us_par * 5e6 / 1e6 / 60,
                                      "Equipo": f"{platform.machine()}, {platform.system()}"}}),
              "06_simulador", "rendimiento", "Memoria y tiempo del etiquetado en el equipo donde se ejecutó (varía entre equipos).")

# Un enlace despejado y uno obstruido de Llano Grande, a distancias parecidas, para ver qué mide cada descriptor.
p, s = LG.pares, LG.sim
candidatos_fig = np.flatnonzero((p.dist > 2500) & (p.dist < 3500))
i_los = candidatos_fig[np.argmax(s["despeje_fresnel_min"][candidatos_fig] > 1.0)]
i_nlos = candidatos_fig[np.argmin(np.abs(s["perdida_difraccion_db"][candidatos_fig] - np.median(s["perdida_difraccion_db"][s["los"] == 0])))]

fig, axs = plt.subplots(1, 2, figsize=(10.5, 3.3), constrained_layout=True)
perfiles_ejemplo = []
for ax, i, tit in zip(axs, (i_los, i_nlos), ("Con línea de vista", "Sin línea de vista")):
    x = p.dist[i] * U
    perfil = map_coordinates(LG.mde, [p.f_gw[i] + (p.f_nodo[i] - p.f_gw[i]) * U, p.c_gw[i] + (p.c_nodo[i] - p.c_gw[i]) * U], order=1)
    z_a, z_b = p.z_gw[i] + p.h_gw[i], p.z_nodo[i] + H_NODO
    recta = z_a + (z_b - z_a) * U
    r1 = np.sqrt(LAMBDA * x * (p.dist[i] - x) / p.dist[i])
    perfiles_ejemplo.append(pd.DataFrame({"caso": tit, "indice_par": i, "distancia_m": x, "terreno_m": perfil,
                                          "recta_antenas_m": recta, "fresnel_inferior_m": recta - r1, "fresnel_superior_m": recta + r1}))
    ax.fill_between(x / 1000, perfil.min() - 15, perfil, color=REJILLA, label="Terreno")
    ax.fill_between(x / 1000, recta - r1, recta + r1, color=AZUL, alpha=0.25, lw=0, label="Primera zona de Fresnel")
    ax.plot(x / 1000, recta, color=AZUL, lw=1.5, label="Recta entre antenas")
    ax.plot([0, p.dist[i] / 1000], [z_a, z_b], "o", color=TINTA, ms=4)
    ax.set_ylim(perfil.min() - 15, max(perfil.max(), z_a, z_b) + 25); ax.set_xlim(0, p.dist[i] / 1000)
    ax.set_xlabel("Distancia desde el gateway (km)"); ax.set_ylabel("Cota (m)")
    ax.set_title(f"{tit}: {s['perdida_db'][i]:.0f} dB\n"
                 f"despeje de Fresnel mínimo {s['despeje_fresnel_min'][i]:+.1f}, "
                 f"difracción {s['perdida_difraccion_db'][i]:.0f} dB", fontweight="normal")
axs[1].legend(loc="lower left")
fig.suptitle("Figura 8. Dos perfiles de ejemplo con sus descriptores", x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "06_simulador", "fig08_perfiles_ejemplo", "Figura 8: un perfil con línea de vista y otro sin ella.")
r = ruta("06_simulador", "datos", "perfiles_ejemplo.csv")
pd.concat(perfiles_ejemplo).to_csv(r, index=False, float_format="%.3f")
registrar(r, "Los 1024 puntos de los dos perfiles de la figura 8: terreno, recta entre antenas y primera zona de Fresnel.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 2.8 Conjuntos de datos resultantes
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("2.8 Conjuntos de datos resultantes")

COLUMNAS_X = ["dist_m", "desnivel_m", "h_ant_gw_m", "los", "despeje_fresnel_min", "h_obst_dom_m",
              "pos_obst_dom", "n_obstrucciones", "frac_obstruida", "rugosidad_m"]

guardado = {}
for clave, z in ZONAS.items():
    p, s = z.pares, z.sim
    pliegue = p.grupo if z.papel == "desarrollo" else np.full(p.gw.size, -1)
    z.datos = pd.DataFrame({"dist_m": p.dist, "desnivel_m": p.z_nodo - p.z_gw, "h_ant_gw_m": p.h_gw,
                            **{k: s[k] for k in COLUMNAS_X[3:]},
                            "perdida_libre_db": s["perdida_libre_db"], "perdida_difraccion_db": s["perdida_difraccion_db"],
                            "perdida_db": s["perdida_db"],
                            "celda_gw": p.gw, "celda_nodo": p.nodo, "elev_gw_m": p.z_gw, "elev_nodo_m": p.z_nodo,
                            "pliegue": pliegue})
    assert not z.datos.isna().any().any()
    assert not z.datos.duplicated(["celda_gw", "celda_nodo"]).any(), "Hay pares repetidos"
    z.X = z.datos[COLUMNAS_X].to_numpy(np.float32)
    z.y = z.datos["perdida_db"].to_numpy(np.float32)

    r = ruta("07_conjuntos", "datos", f"pares_{clave}.npz")
    np.savez_compressed(r, X=z.X, y=z.y, columnas=np.array(COLUMNAS_X),
                        pliegue=pliegue.astype(np.int8), celda_gw=p.gw.astype(np.int32), celda_nodo=p.nodo.astype(np.int32),
                        elev_gw_m=p.z_gw.astype(np.float32), elev_nodo_m=p.z_nodo.astype(np.float32))
    registrar(r, f"Conjunto de {z.nombre} para el modelado: X, y, columnas, pliegue y metadatos de cada par (np.load).")
    tam_npz = r.stat().st_size / 1e6

    r = ruta("07_conjuntos", "datos", f"pares_{clave}_completo.csv.gz")
    z.datos.to_csv(r, index=False, float_format="%.4f", compression="gzip")
    registrar(r, f"Los {len(z.datos):,} pares de {z.nombre} con todas las columnas, en CSV comprimido (pd.read_csv lo abre directo).")

    r = ruta("07_conjuntos", "datos", f"pares_{clave}_muestra.csv")
    z.datos.sample(1000, random_state=SEMILLA).sort_index().to_csv(r, index=False, float_format="%.3f")
    registrar(r, f"Mil pares de {z.nombre} al azar, para inspeccionar a mano o en Excel.")

    huella = hashlib.sha256(z.X.tobytes() + z.y.tobytes() + pliegue.astype(np.int8).tobytes()).hexdigest()
    r = ruta("07_conjuntos", "datos", f"pares_{clave}.json")
    r.write_text(json.dumps({
        "zona": z.nombre, "papel": z.papel, "semilla": SEMILLA, "epsg": EPSG, "recuadro": [z.x0, z.y0, z.x1, z.y1],
        "celda_m": CELDA, "interpolador_mde": ELEGIDO, "n_gateways": int(z.gateways.size), "n_pares": int(len(z.datos)),
        "tramos_distancia_m": TRAMOS_DIST.tolist(), "alturas_gateway_m": ALTURAS_GW.tolist(), "altura_nodo_m": H_NODO,
        "frecuencia_hz": F_HZ, "muestras_perfil": K_PERFIL, "sha256": huella,
        "versiones": {m.__name__: m.__version__ for m in (np, scipy, pd, gpd, shapely, rasterio)},
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    registrar(r, f"Metadatos del conjunto de {z.nombre}: semilla, parámetros, versiones y huella SHA-256.")

    guardado[z.nombre] = {"Papel": z.papel, "Pares": len(z.datos), "Columnas de X": z.X.shape[1],
                          "Tamaño del .npz (MB)": round(tam_npz, 1), "SHA-256": huella}
    print(f"{z.nombre}: SHA-256 {huella}")
guardar_tabla(pd.DataFrame(guardado), "07_conjuntos", "resumen_conjuntos", "Pares, columnas, tamaño y huella SHA-256 de cada conjunto.")
for clave, z in ZONAS.items():
    guardar_tabla(z.datos[COLUMNAS_X + ["perdida_db"]].describe().T[["min", "25%", "50%", "75%", "max", "mean", "std"]],
                  "07_conjuntos", f"estadisticas_descriptores_{clave}", f"Estadísticos de cada descriptor y de la etiqueta en {z.nombre}.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# 3. Discusión de resultados
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("3. Discusión de resultados: la variable objetivo")

d_lg = LG.datos
es_los = d_lg["los"].to_numpy() == 1
perdida = d_lg["perdida_db"].to_numpy()
dist = d_lg["dist_m"].to_numpy()
pliegue_lg = d_lg["pliegue"].to_numpy()

fig, axs = plt.subplots(1, 3, figsize=(11.5, 3.4), constrained_layout=True)
bins = np.arange(65, 191, 2.5)
axs[0].hist(perdida[~es_los], bins=bins, color=AMARILLO, label="Sin línea de vista")
axs[0].hist(perdida[es_los], bins=bins, color=VIOLETA, alpha=0.85, label="Con línea de vista")
axs[0].set_xlabel("Pérdida de propagación (dB)"); axs[0].set_ylabel("Pares"); axs[0].legend(loc="upper left")
axs[0].set_title("a) Distribución de la etiqueta", fontweight="normal")

hb = axs[1].hexbin(dist / 1000, perdida, gridsize=45, cmap=SECUENCIAL, mincnt=1, bins="log", linewidths=0)
dd = np.linspace(100, 7000, 200)
axs[1].plot(dd / 1000, 20 * np.log10(4 * np.pi * dd / LAMBDA), color=TINTA, lw=1.2, ls="--")
axs[1].annotate("espacio libre", (5, 20 * np.log10(4 * np.pi * 5000 / LAMBDA)), xytext=(0, -12),
                textcoords="offset points", fontsize=8, color=TINTA)
axs[1].set_xlabel("Distancia (km)"); axs[1].set_ylabel("Pérdida (dB)")
axs[1].set_title("b) Pérdida frente a distancia", fontweight="normal")
fig.colorbar(hb, ax=axs[1], pad=0.02).set_label("Pares por celda")

hb2 = axs[2].hexbin(d_lg["despeje_fresnel_min"], d_lg["perdida_difraccion_db"], gridsize=45, cmap=SECUENCIAL, mincnt=1, bins="log", linewidths=0)
axs[2].set_xlabel("Despeje de Fresnel mínimo"); axs[2].set_ylabel("Pérdida por difracción (dB)")
axs[2].set_title("c) Difracción frente a despeje", fontweight="normal")
fig.colorbar(hb2, ax=axs[2], pad=0.02).set_label("Pares por celda")
fig.suptitle("Figura 9. La variable objetivo en Llano Grande", x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "08_resultados", "fig09_variable_objetivo", "Figura 9: distribución de la pérdida, pérdida frente a distancia y difracción frente a despeje.")

print(f"Pares con línea de vista: {es_los.mean() * 100:.1f} %   Asimetría de la etiqueta: {skew(perdida):+.2f}")
print(f"Pares con despeje de Fresnel mayor de 0,6: {(d_lg['despeje_fresnel_min'] > 0.6).mean() * 100:.1f} %")
print("Percentiles de la pérdida (dB):", {q: round(float(np.percentile(perdida, q)), 1) for q in (5, 25, 50, 75, 95)},
      f"  Pares por encima de 150 dB: {(perdida > 150).mean() * 100:.1f} %")
print("Mediana con y sin línea de vista (dB):", round(float(np.median(perdida[es_los])), 1), round(float(np.median(perdida[~es_los])), 1))
tramo_par = np.digitize(dist, TRAMOS_DIST) - 1
guardar_tabla(pd.DataFrame({"Pares": np.bincount(tramo_par),
                            "Con línea de vista (%)": [es_los[tramo_par == t].mean() * 100 for t in range(TRAMOS_DIST.size - 1)],
                            "Pérdida mediana (dB)": [np.median(perdida[tramo_par == t]) for t in range(TRAMOS_DIST.size - 1)],
                            "Difracción mediana (dB)": [d_lg["perdida_difraccion_db"][tramo_par == t].median() for t in range(TRAMOS_DIST.size - 1)]},
                           index=[f"{a:,.0f}–{b:,.0f} m" for a, b in zip(TRAMOS_DIST[:-1], TRAMOS_DIST[1:])]),
              "08_resultados", "perdida_por_tramo_distancia", "Línea de vista, pérdida y difracción medianas por tramo de distancia (Llano Grande).")

titulo("3. Discusión de resultados: comparación entre zonas")
d_ls = LS.datos
comparacion_zonas = pd.DataFrame({c: {"Llano Grande, mediana": d_lg[c].median(), "Los Santos norte, mediana": d_ls[c].median(),
                                      "KS entre zonas": ks_2samp(d_lg[c], d_ls[c]).statistic}
                                  for c in COLUMNAS_X + ["perdida_difraccion_db", "perdida_db"]}).T

fig, axs = plt.subplots(1, 4, figsize=(12.5, 2.9), constrained_layout=True)
for ax, (c, etiqueta, rango) in zip(axs, (("perdida_db", "Pérdida (dB)", (65, 190)), ("despeje_fresnel_min", "Despeje de Fresnel mínimo", (-25, 5)),
                                           ("h_obst_dom_m", "Altura del obstáculo dominante (m)", (-50, 300)), ("rugosidad_m", "Rugosidad del perfil (m)", (0, 120)))):
    for clave, z in ZONAS.items():
        ax.hist(z.datos[c], bins=50, range=rango, density=True, histtype="step", lw=1.6, color=COLOR_ZONA[clave], label=z.nombre)
    ax.set_xlabel(etiqueta); ax.set_yticks([])
axs[0].legend(loc="upper left")
fig.suptitle("Figura 10. Descriptores y etiqueta en las dos zonas", x=0.01, ha="left", fontsize=10, fontweight="bold")
guardar_figura(fig, "08_resultados", "fig10_comparacion_zonas", "Figura 10: distribución de la etiqueta y tres descriptores en las dos zonas.")

for z in ZONAS.values():
    print(f"{z.nombre}: {len(z.datos):,} pares, {z.datos['los'].mean() * 100:.1f} % con línea de vista, "
          f"pérdida mediana {z.datos['perdida_db'].median():.1f} dB, asimetría {skew(z.datos['perdida_db']):+.2f}")
guardar_tabla(comparacion_zonas, "08_resultados", "comparacion_zonas", "Mediana de cada descriptor en las dos zonas y estadístico KS entre ellas.")

titulo("3. Discusión de resultados: línea base log-distancia")


def ajustar_logdist(d, y):
    return np.linalg.lstsq(np.column_stack([np.ones(d.size), np.log10(d)]), y, rcond=None)[0]


def rmse(pred, y, m=slice(None)):
    return float(np.sqrt(np.mean((pred[m] - y[m]) ** 2)))


filas = {}
for q in range(4):
    val = pliegue_lg == q
    coef = ajustar_logdist(dist[~val], perdida[~val])
    pred = coef[0] + coef[1] * np.log10(dist)
    filas[f"Llano Grande, validación en el pliegue {q} ({NOMBRE_CUADRANTE[q]})"] = {
        "Pares evaluados": val.sum(), "Con línea de vista (%)": es_los[val].mean() * 100, "Exponente n": coef[1] / 10,
        "RMSE (dB)": rmse(pred, perdida, val), "RMSE con línea de vista (dB)": rmse(pred, perdida, val & es_los),
        "RMSE sin línea de vista (dB)": rmse(pred, perdida, val & ~es_los)}
coef = ajustar_logdist(dist, perdida)
y_ls, los_ls = d_ls["perdida_db"].to_numpy(), d_ls["los"].to_numpy() == 1
pred_ls = coef[0] + coef[1] * np.log10(d_ls["dist_m"].to_numpy())
filas["Los Santos norte, ajustando con todo Llano Grande"] = {
    "Pares evaluados": len(d_ls), "Con línea de vista (%)": los_ls.mean() * 100, "Exponente n": coef[1] / 10,
    "RMSE (dB)": rmse(pred_ls, y_ls), "RMSE con línea de vista (dB)": rmse(pred_ls, y_ls, los_ls),
    "RMSE sin línea de vista (dB)": rmse(pred_ls, y_ls, ~los_ls)}
base = pd.DataFrame(filas).T
print(f"Línea base en validación cruzada por cuadrantes: RMSE {base['RMSE (dB)'][:4].mean():.1f} ± {base['RMSE (dB)'][:4].std(ddof=0):.1f} dB")
guardar_tabla(base, "08_resultados", "linea_base_logdistancia", "Error de la línea base log-distancia por pliegue y en la zona externa.")

titulo("3. Discusión de resultados: suficiencia de datos (curva de aprendizaje)")
X_lg, gw_lg = LG.X, d_lg["celda_gw"].to_numpy()


def ajustar_hgb(X, y):
    return HistGradientBoostingRegressor(max_iter=300, random_state=SEMILLA).fit(X, y)


# Validación cruzada completa por cuadrantes, con todos los descriptores y solo con los tres baratos.
cv = {"Todos los descriptores": [], "Solo distancia, desnivel y altura": []}
t0 = time.perf_counter()
for q in range(4):
    val = pliegue_lg == q
    m = ajustar_hgb(X_lg[~val], perdida[~val])
    cv["Todos los descriptores"].append([rmse(m.predict(X_lg[~val]), perdida[~val]), rmse(m.predict(X_lg[val]), perdida[val])])
    m3 = ajustar_hgb(X_lg[~val][:, :3], perdida[~val])
    cv["Solo distancia, desnivel y altura"].append([rmse(m3.predict(X_lg[~val][:, :3]), perdida[~val]), rmse(m3.predict(X_lg[val][:, :3]), perdida[val])])
t_cv = time.perf_counter() - t0
tabla_cv = pd.DataFrame({k: {"RMSE entrenamiento (dB)": np.mean(v, 0)[0], "RMSE validación (dB)": np.mean(v, 0)[1],
                             "± entre pliegues (dB)": np.std(v, 0)[1], "Peor pliegue (dB)": np.max(v, 0)[1]} for k, v in cv.items()}).T
print(f"Ocho ajustes (4 pliegues × 2 variantes) sobre ~{(pliegue_lg != 0).sum():,} pares cada uno: {t_cv:.0f} s")

# Curva de aprendizaje con el pliegue 0 como validación.
rng = np.random.default_rng(SEMILLA)
val = pliegue_lg == 0
idx_ent = np.flatnonzero(~val)
gws_ent = np.unique(gw_lg[idx_ent])
curva = []
for n_gw in (10, 30, 100, 300, 1000, gws_ent.size):
    sel = idx_ent[np.isin(gw_lg[idx_ent], rng.choice(gws_ent, n_gw, replace=False))]
    m = ajustar_hgb(X_lg[sel], perdida[sel])
    curva.append(("Menos gateways, todos sus pares", n_gw, sel.size, rmse(m.predict(X_lg[val]), perdida[val])))
    sel2 = rng.choice(idx_ent, sel.size, replace=False)
    m = ajustar_hgb(X_lg[sel2], perdida[sel2])
    curva.append(("Todos los gateways, menos pares", np.unique(gw_lg[sel2]).size, sel2.size, rmse(m.predict(X_lg[val]), perdida[val])))
curva = pd.DataFrame(curva, columns=["Serie", "Gateways", "Pares", "RMSE validación (dB)"])

fig, ax = plt.subplots(figsize=(7.2, 3.6))
for (serie, g), color in zip(curva.groupby("Serie", sort=False), (NARANJA, AZUL)):
    ax.plot(g["Pares"], g["RMSE validación (dB)"], "o-", color=color, ms=5, label=serie)
ax.axhline(base["RMSE (dB)"].iloc[0], color=TINTA2, lw=1, ls="--")
ax.annotate("línea base log-distancia en el mismo pliegue", (curva["Pares"].min(), base["RMSE (dB)"].iloc[0]), xytext=(0, -11),
            textcoords="offset points", fontsize=8, color=TINTA2)
ax.set_xscale("log"); ax.set_ylim(0, base["RMSE (dB)"].iloc[0] * 1.12); ax.grid(axis="y"); ax.set_axisbelow(True)
ax.set_xlabel("Pares de entrenamiento (escala logarítmica)"); ax.set_ylabel("RMSE en el cuadrante no visto (dB)")
ax.legend(loc="center right")
ax.set_title("Figura 11. Curva de aprendizaje (validación en el pliegue 0)")
guardar_figura(fig, "08_resultados", "fig11_curva_aprendizaje", "Figura 11: RMSE en el cuadrante no visto según el tamaño del entrenamiento.")
guardar_tabla(curva, "08_resultados", "curva_aprendizaje", "Puntos de la curva de aprendizaje de la figura 11.", index=False)
guardar_tabla(tabla_cv, "08_resultados", "validacion_cruzada_hgb",
              "RMSE de un HistGradientBoosting sin ajustar en validación cruzada por cuadrantes.")

titulo("3. Discusión de resultados: asociación de cada descriptor con la etiqueta")
rho = pd.DataFrame({z.nombre: {c: spearmanr(z.datos[c], z.datos["perdida_db"]).statistic for c in COLUMNAS_X} for z in ZONAS.values()})
rho = rho.sort_values("Llano Grande")
fig, ax = plt.subplots(figsize=(7, 3.8))
y_pos = np.arange(len(rho))
for k, (clave, z) in enumerate(ZONAS.items()):
    ax.barh(y_pos + (0.5 - k) * 0.38, rho[z.nombre], height=0.34, color=COLOR_ZONA[clave], label=z.nombre)
ax.axvline(0, color="#c3c2b7", lw=1)
ax.set_yticks(y_pos, rho.index); ax.tick_params(axis="y", length=0)
ax.set_xlim(-1, 1); ax.set_xlabel("Correlación de Spearman con la pérdida"); ax.grid(axis="x"); ax.set_axisbelow(True)
ax.legend(loc="lower right")
ax.set_title("Figura 12. Asociación de cada descriptor con la etiqueta en las dos zonas")
guardar_figura(fig, "08_resultados", "fig12_correlacion_descriptores", "Figura 12: correlación de Spearman de cada descriptor con la pérdida.")
guardar_tabla(rho, "08_resultados", "correlacion_spearman", "Correlación de Spearman de cada descriptor con la pérdida, por zona.")

# ═════════════════════════════════════════════════════════════════════════════════════════════════
# Parámetros e inventario
# ═════════════════════════════════════════════════════════════════════════════════════════════════
titulo("Parámetros e inventario")

r = AQUI / "00_entorno" / "parametros.json"
r.write_text(json.dumps({
    "semilla": SEMILLA, "epsg": EPSG, "celdas_por_lado": N, "celda_m": CELDA,
    "zonas": {clave: {"nombre": z.nombre, "papel": z.papel, "centro_crtm05": list(z.centro),
                      "recuadro_crtm05": [z.x0, z.y0, z.x1, z.y1], "curvas_origen": str(z.archivo.relative_to(RAIZ))}
              for clave, z in ZONAS.items()},
    "curvas": {"longitud_minima_tramo_m": LONG_MIN, "margen_recorte_m": MARGEN, "densificacion_m": PASO},
    "mde": {"interpolador_elegido": ELEGIDO},
    "muestreo": {"gateways": N_GATEWAYS, "nodos_por_gateway": NODOS_POR_GATEWAY, "tramos_distancia_m": TRAMOS_DIST.tolist(),
                 "alturas_gateway_m": ALTURAS_GW.tolist(), "altura_nodo_m": H_NODO},
    "simulador": {"frecuencia_hz": F_HZ, "radio_terrestre_efectivo_m": R_EFECTIVO, "muestras_perfil": K_PERFIL, "lote": LOTE},
    "columnas_X": COLUMNAS_X,
}, indent=2, ensure_ascii=False), encoding="utf-8")
registrar(r, "Todos los parámetros de la ejecución: zonas, limpieza, MDE, muestreo y simulador.")
INVENTARIO.append((AQUI / "registro_ejecucion.txt", "Todo lo que imprimió la ejecución, incluidas las tablas en texto."))

minutos = (time.perf_counter() - T_INICIO) / 60
lineas = [
    "# Recopilación de datos: Llano Grande y Los Santos norte", "",
    "**Continuación de la fase 3:** usar `10_etiquetas_itm_v2/datos/pares_itm_llano_grande.npz` "
    "para el modelado definitivo. `07_conjuntos/` contiene etiquetas Bullington y `10_etiquetas_itm/` "
    "conserva la primera versión mixta. Ver resultados, límites y comandos con uv en [FASE3.md](../FASE3.md).", "",
    "Todo lo que produce el cuaderno `RecopilacionDatos_LlanoGrande.ipynb`, ordenado por etapa. "
    "Esta carpeta se genera completa con:", "",
    "```bash", ".venv/bin/python RecopilaciónDeDatos/generar_datos.py", "```", "",
    f"Última ejecución: {datetime.now():%Y-%m-%d %H:%M} ({minutos:.1f} min). Semilla {SEMILLA}. "
    "Con la misma semilla, dos ejecuciones dan las mismas huellas SHA-256 (`07_conjuntos/datos/pares_*.json`). No coinciden con "
    "las del cuaderno porque aquí las alturas de antena son las del artículo: gateway en {4, 6, 12, 18, 24, 30} m y nodo a 1 m.", "",
    "Cada etapa tiene `figuras/` (PNG a 200 ppp), `tablas/` (CSV en UTF-8) y `datos/` (GeoTIFF en EPSG:8908 que se abren en QGIS, "
    "GeoPackage, NPZ de NumPy y CSV).", "",
    "## Cómo cargar los conjuntos para el modelado", "",
    "```python", "import numpy as np, pandas as pd",
    "d = np.load(\"RecopilaciónDeDatos/07_conjuntos/datos/pares_llano_grande.npz\")",
    "X, y, pliegue = d[\"X\"], d[\"y\"], d[\"pliegue\"]          # pliegue 0..3 = cuadrante; -1 = zona externa",
    "tabla = pd.read_csv(\"RecopilaciónDeDatos/07_conjuntos/datos/pares_llano_grande_completo.csv.gz\")", "```", "",
    "## Contenido", "",
]
for etapa, desc in ETAPAS.items():
    lineas += [f"### {etapa}", "", desc, "", "| Archivo | Tamaño | Contenido |", "|---|---|---|"]
    for r, d in INVENTARIO:
        rel = r.relative_to(AQUI)
        if rel.parts[0] == etapa:
            b = r.stat().st_size
            lineas.append(f"| [{rel.as_posix()}]({rel.as_posix()}) | {b / 1e6:.1f} MB | {d} |" if b >= 1e5 else
                          f"| [{rel.as_posix()}]({rel.as_posix()}) | {b / 1e3:.1f} kB | {d} |")
    lineas.append("")
lineas += ["### Raíz", "", "| Archivo | Contenido |", "|---|---|",
           "| [generar_datos.py](generar_datos.py) | El script que genera todo esto. |",
           "| [verificar_ubicacion.py](verificar_ubicacion.py) | Verifica con OpenStreetMap e imagen satelital que el recuadro es Llano Grande; escribe en `01_curvas_nivel/`. Requiere internet. |",
           "| [escenarios_optimizacion.py](escenarios_optimizacion.py) | Zona de búsqueda Ω y malla de 324 dispositivos (Fase 2); escribe en `09_escenarios_optimizacion/`. |",
           "| [etiquetas_itm.py](etiquetas_itm.py) | Etiqueta 100 000 pares con ITM corregido (≥ 1 km) y Bullington; escribe en `10_etiquetas_itm_v2/`. |",
           "| [verificar_itm_splat.py](verificar_itm_splat.py) | Contraste con el núcleo ITM original de SPLAT! sobre perfiles idénticos. |",
           "| [evaluar_tamano_itm.py](evaluar_tamano_itm.py) | Curva piloto con etiquetas corregidas, cuatro cuadrantes y tres semillas. |",
           "| [figuras_articulo.py](figuras_articulo.py) | Genera las figuras del artículo en `../tex/images/`. |",
           "| [registro_ejecucion.txt](registro_ejecucion.txt) | Todo lo que imprimió la ejecución, incluidas las tablas en texto. |", ""]
(AQUI / "README.md").write_text("\n".join(lineas), encoding="utf-8")
print(f"  → README.md")
print(f"\nListo en {minutos:.1f} min: {len(INVENTARIO)} archivos en {AQUI}")
REGISTRO.close()
sys.stdout = sys.__stdout__

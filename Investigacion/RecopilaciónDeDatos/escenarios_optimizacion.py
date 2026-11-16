#!/usr/bin/env python3
"""Define los escenarios de la optimización (Fase 2 del artículo, tareas 2.3 y 2.4).

- Tarea 2.3. Zona de búsqueda del gateway, Ω: un recuadro de LADO_ZONA × LADO_ZONA m centrado en el Living Lab. Su
  diagonal no debe superar la distancia máxima de los pares de entrenamiento, para que el sustituto no extrapole.
- Tarea 2.4. Dispositivos finales que hay que cubrir: una malla regular, un punto cada PASO_SENSORES m dentro de Ω,
  a la altura de nodo del conjunto de entrenamiento.

Las coordenadas del Living Lab todavía no se conocen: mientras tanto se usa el centro del recuadro de estudio
(PROVISIONAL = True). Para cambiarlo basta con editar LIVING_LAB y volver a ejecutar este script y figuras_articulo.py.

Requiere haber ejecutado generar_datos.py (MDE y rásteres del terreno). La figura usa las teselas satelitales que
guardó verificar_ubicacion.py y descarga las que falten. Todo se guarda en 09_escenarios_optimizacion/. Uso:
    .venv/bin/python RecopilaciónDeDatos/escenarios_optimizacion.py
"""
import io
import json
import math
import urllib.request
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
import shapely
from pyproj import Transformer

AQUI = Path(__file__).resolve().parent
ETAPA = AQUI / "09_escenarios_optimizacion"
EPSG = 8908
CELDA = 10.0

# ── Parámetros de la Fase 2 ──────────────────────────────────────────────────────────────────────
LIVING_LAB = (508882.0, 1098446.0)   # CRTM05 (m). PROVISIONAL: centro del recuadro de estudio
PROVISIONAL = True
LADO_ZONA = 4500.0                   # m, lado de la zona de búsqueda Ω
PASO_SENSORES = 250.0                # m, separación de la malla de dispositivos
PASO_MALLA_REFERENCIA = 100.0        # m, malla de candidatas de la evaluación exhaustiva (tarea 6.2)

parametros = json.loads((AQUI / "00_entorno" / "parametros.json").read_text(encoding="utf-8"))
H_NODO = parametros["muestreo"]["altura_nodo_m"]
D_MIN_ENT, D_MAX_ENT = parametros["muestreo"]["tramos_distancia_m"][0], parametros["muestreo"]["tramos_distancia_m"][-1]
a_wgs84 = Transformer.from_crs(EPSG, 4326, always_xy=True)
a_merc = Transformer.from_crs(EPSG, 3857, always_xy=True)


def ruta(tipo, nombre):
    r = ETAPA / tipo / nombre
    r.parent.mkdir(parents=True, exist_ok=True)
    return r


def leer(nombre):
    with rasterio.open(AQUI / nombre) as src:
        return src.read(1).astype(float), src.transform, src.bounds


mde, trans, b = leer("02_mde/datos/mde_llano_grande.tif")
pend, _, _ = leer("03_terreno/datos/llano_grande/pendiente_grados.tif")
tpi, _, _ = leer("03_terreno/datos/llano_grande/tpi_m.tif")
cuadrante, _, _ = leer("04_particion/datos/cuadrantes_llano_grande.tif")

# ── Tarea 2.3: zona de búsqueda Ω ────────────────────────────────────────────────────────────────
cx, cy = LIVING_LAB
lon_c, lat_c = a_wgs84.transform(cx, cy)
zx0, zy0, zx1, zy1 = cx - LADO_ZONA / 2, cy - LADO_ZONA / 2, cx + LADO_ZONA / 2, cy + LADO_ZONA / 2
diagonal = math.hypot(LADO_ZONA, LADO_ZONA)
assert b.left <= zx0 and zx1 <= b.right and b.bottom <= zy0 and zy1 <= b.top, "La zona de búsqueda se sale del MDE"
assert diagonal <= D_MAX_ENT, f"La diagonal de Ω ({diagonal:.0f} m) supera la distancia máxima de entrenamiento ({D_MAX_ENT:.0f} m)"

# Celdas del MDE cuyo centro cae en Ω: son las ubicaciones posibles del gateway.
f0, c0 = rasterio.transform.rowcol(trans, zx0 + CELDA / 2, zy1 - CELDA / 2)
n_lado = int(round(LADO_ZONA / CELDA))
filas_omega, cols_omega = slice(f0, f0 + n_lado), slice(c0, c0 + n_lado)
n_candidatas = n_lado * n_lado

# ── Tarea 2.4: malla de dispositivos finales ─────────────────────────────────────────────────────
n_sens = int(round(LADO_ZONA / PASO_SENSORES))
offs = PASO_SENSORES * (np.arange(n_sens) + 0.5)
SX, SY = np.meshgrid(zx0 + offs, zy1 - offs)                     # de norte a sur y de oeste a este
sx, sy = SX.ravel(), SY.ravel()
f_s, c_s = rasterio.transform.rowcol(trans, sx, sy)
f_s, c_s = np.asarray(f_s), np.asarray(c_s)
lon, lat = a_wgs84.transform(sx, sy)
sensores = pd.DataFrame({
    "id": np.arange(sx.size), "x_crtm05": sx, "y_crtm05": sy, "latitud": lat, "longitud": lon,
    "fila": f_s, "columna": c_s, "celda": f_s * mde.shape[1] + c_s,
    "elevacion_m": mde[f_s, c_s], "altura_antena_m": H_NODO, "pendiente_grados": pend[f_s, c_s], "tpi_m": tpi[f_s, c_s],
    "cuadrante": cuadrante[f_s, c_s].astype(int),
})

# Distancias gateway–sensor que aparecerán en la optimización, medidas sobre la malla de candidatas de 100 m.
offs_ref = PASO_MALLA_REFERENCIA * (np.arange(int(round(LADO_ZONA / PASO_MALLA_REFERENCIA))) + 0.5)
GX, GY = np.meshgrid(zx0 + offs_ref, zy1 - offs_ref)
dist = np.hypot(GX.ravel()[:, None] - sx[None, :], GY.ravel()[:, None] - sy[None, :])
assert dist.max() <= D_MAX_ENT

# ── Salidas ──────────────────────────────────────────────────────────────────────────────────────
r = ruta("datos", "sensores.csv")
sensores.to_csv(r, index=False, float_format="%.6f")
gpd.GeoDataFrame(sensores, geometry=gpd.points_from_xy(sx, sy), crs=EPSG).to_file(ruta("datos", "sensores.gpkg"), driver="GPKG")
zona = gpd.GeoDataFrame({"nombre": ["Zona de búsqueda Ω", "Living Lab" + (" (provisional)" if PROVISIONAL else "")]},
                        geometry=[shapely.box(zx0, zy0, zx1, zy1), shapely.Point(cx, cy)], crs=EPSG)
zona.to_file(ruta("datos", "zona_busqueda.gpkg"), driver="GPKG")
esquinas = {k: [round(v, 6) for v in a_wgs84.transform(x, y)][::-1]
            for k, (x, y) in {"SO": (zx0, zy0), "NO": (zx0, zy1), "NE": (zx1, zy1), "SE": (zx1, zy0)}.items()}
ruta("datos", "zona_busqueda.json").write_text(json.dumps({
    "living_lab_crtm05": list(LIVING_LAB), "living_lab_lat_lon": [lat_c, lon_c],
    "living_lab_provisional": PROVISIONAL,
    "nota": "Centro provisional: el del recuadro de estudio, hasta conocer las coordenadas del Living Lab." if PROVISIONAL else "",
    "lado_m": LADO_ZONA, "recuadro_crtm05": [zx0, zy0, zx1, zy1], "esquinas_lat_lon": esquinas, "epsg": EPSG,
    "celdas_mde": {"fila_inicial": int(f0), "columna_inicial": int(c0), "celdas_por_lado": n_lado, "total": n_candidatas},
    "sensores": {"paso_m": PASO_SENSORES, "por_lado": n_sens, "total": int(sx.size), "altura_antena_m": H_NODO},
    "malla_referencia_tarea_6_2": {"paso_m": PASO_MALLA_REFERENCIA, "candidatas": int(GX.size), "pares": int(dist.size)},
}, indent=2, ensure_ascii=False), encoding="utf-8")

resumen = pd.DataFrame({"valor": {
    "Centro de Ω (Living Lab)": f"{lat_c:.4f}° N, {-lon_c:.4f}° O"
                                + (" (provisional)" if PROVISIONAL else ""),
    "Lado de Ω (km)": LADO_ZONA / 1000, "Área de Ω (km²)": (LADO_ZONA / 1000) ** 2,
    "Diagonal de Ω (km)": diagonal / 1000, "Distancia máxima de entrenamiento (km)": D_MAX_ENT / 1000,
    "Ubicaciones posibles del gateway (celdas de 10 m)": n_candidatas,
    "Dispositivos (malla cada 250 m)": sx.size, "Altura de antena del dispositivo (m)": H_NODO,
    "Elevación de los dispositivos, mín.–máx. (m)": f"{sensores.elevacion_m.min():.0f}–{sensores.elevacion_m.max():.0f}",
    "Pendiente mediana en los dispositivos (°)": sensores.pendiente_grados.median(),
    "Candidatas de la malla de referencia (cada 100 m)": GX.size,
    "Pares de la malla de referencia": dist.size,
    "Distancia gateway–dispositivo: mediana (km)": np.median(dist) / 1000,
    "Distancia gateway–dispositivo: máxima (km)": dist.max() / 1000,
    f"Pares a menos de {D_MIN_ENT:.0f} m, fuera del rango de entrenamiento (%)": (dist < D_MIN_ENT).mean() * 100,
}})
resumen.to_csv(ruta("tablas", "resumen_escenarios.csv"), float_format="%.4f", encoding="utf-8")
sensores.groupby("cuadrante").size().rename("dispositivos").to_csv(ruta("tablas", "sensores_por_cuadrante.csv"))
print(resumen.to_string())

# ── Figura: Ω y los dispositivos sobre imagen satelital ──────────────────────────────────────────
R_MERC, ZOOM = 20037508.342789244, 14
TESELAS = AQUI / "01_curvas_nivel" / "datos" / "teselas" / "esri"
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def mosaico(x0, y0, x1, y1, z=ZOOM):
    tam = 2 * R_MERC / 2 ** z
    tx0, tx1 = int((x0 + R_MERC) // tam), int((x1 + R_MERC) // tam)
    ty0, ty1 = int((R_MERC - y1) // tam), int((R_MERC - y0) // tam)
    filas = []
    for ty in range(ty0, ty1 + 1):
        fila = []
        for tx in range(tx0, tx1 + 1):
            archivo = TESELAS / f"{z}_{tx}_{ty}.png"
            if not archivo.is_file():
                archivo.parent.mkdir(parents=True, exist_ok=True)
                pedido = urllib.request.Request(URL.format(z=z, x=tx, y=ty), headers={"User-Agent": "LoRa-ML-Model-UCR/1.0"})
                archivo.write_bytes(urllib.request.urlopen(pedido, timeout=30).read())
            fila.append(plt.imread(io.BytesIO(archivo.read_bytes()), format="jpg")[..., :3])
        filas.append(np.concatenate(fila, axis=1))
    return np.concatenate(filas, axis=0), (-R_MERC + tx0 * tam, -R_MERC + (tx1 + 1) * tam, R_MERC - (ty1 + 1) * tam, R_MERC - ty0 * tam)


mpl.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
                     "font.size": 8, "legend.fontsize": 7})
caja = lambda x0, y0, x1, y1: np.array([a_merc.transform(x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))])
estudio, omega = caja(b.left, b.bottom, b.right, b.top), caja(zx0, zy0, zx1, zy1)
mx0, my0 = estudio[:, 0].min(), estudio[:, 1].min()
mx1, my1 = estudio[:, 0].max(), estudio[:, 1].max()
imagen, ext = mosaico(mx0, my0, mx1, my1)

fig, ax = plt.subplots(figsize=(3.5, 3.45), constrained_layout=True)
ax.imshow(imagen, extent=ext, interpolation="lanczos")
ax.set_xlim(mx0, mx1); ax.set_ylim(my0, my1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
mxc, myc = a_merc.transform(cx, cy)
ax.plot(*a_merc.transform([b.left, b.right], [cy, cy]), color="white", lw=0.6, ls=":", alpha=0.8)
ax.plot(*a_merc.transform([cx, cx], [b.bottom, b.top]), color="white", lw=0.6, ls=":", alpha=0.8, label="Límite de los cuadrantes")
ax.plot(omega[:, 0], omega[:, 1], color="#ffd23f", lw=1.4, label=f"Zona de búsqueda Ω ({LADO_ZONA / 1000:.1f} × {LADO_ZONA / 1000:.1f} km)".replace(".", ","))
smx, smy = a_merc.transform(sx, sy)
ax.plot(smx, smy, "o", ms=1.6, mfc="#3ddc97", mec="none", label=f"Dispositivos ({sx.size}, cada {PASO_SENSORES:.0f} m)")
ax.plot(mxc, myc, "*", ms=9, mfc="#ff4d4d", mec="white", mew=0.6, label="Living Lab" + (" (provisional)" if PROVISIONAL else ""))
ax.legend(loc="lower left", framealpha=0.85, facecolor="white", edgecolor="none", borderpad=0.4, handlelength=1.5)
ax.text(0.99, 0.99, "Imagen: Esri, Maxar, Earthstar Geographics", transform=ax.transAxes, ha="right", va="top", fontsize=5.5,
        bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.2))
r = ruta("figuras", "zona_busqueda.png")
fig.savefig(r, dpi=300)
plt.close(fig)
print(f"Figura: {r.relative_to(AQUI)}")

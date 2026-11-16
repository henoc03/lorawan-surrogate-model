#!/usr/bin/env python3
"""Verifica que el recuadro de estudio y su MDE corresponden a Llano Grande de Cartago (tarea 1.3).

Hace tres comprobaciones independientes del cuaderno:

1. Geocodifica con OpenStreetMap (Nominatim) Llano Grande, Tierra Blanca y el volcán Irazú, y comprueba que los
   dos primeros caen dentro del recuadro y que el Irazú queda fuera, al noreste.
2. Ajusta un plano al MDE y comprueba que la ladera regional sube hacia el Irazú, como corresponde a su falda sur.
3. Dibuja el recuadro sobre el mapa de OpenStreetMap (con nombres de lugares) y las curvas de nivel sobre
   fotografía satelital de Esri, para revisarlo a ojo.

Requiere internet y haber ejecutado antes MachinelearningCRISP.ipynb (que escribe el MDE en datos/procesados/).
Las teselas descargadas y las salidas se guardan en resultados/verificacion_ubicacion/. Uso, desde la raíz:
    python verificacion/verificar_ubicacion.py
"""
import io
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")

import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.collections import LineCollection
from matplotlib.colors import LinearSegmentedColormap
from pyproj import Transformer

AQUI = Path(__file__).resolve().parents[1]                 # raíz del repositorio
ETAPA = AQUI / "resultados" / "verificacion_ubicacion"
TESELAS = ETAPA / "teselas"
AGENTE = "LoRa-ML-Model-UCR/1.0 (investigacion academica, Universidad de Costa Rica)"

EPSG = 8908
CENTRO = (508882, 1098446)        # centro del recuadro de Llano Grande en CRTM05, el mismo del cuaderno
LADO = 10_000.0
X0, Y0, X1, Y1 = CENTRO[0] - LADO / 2, CENTRO[1] - LADO / 2, CENTRO[0] + LADO / 2, CENTRO[1] + LADO / 2
LUGARES = {   # nombre en la figura: consulta a Nominatim
    "Llano Grande": "Llano Grande, Cartago, 30110, Costa Rica",
    "Tierra Blanca": "Tierra Blanca, Cartago, 30108, Costa Rica",
    "Volcán Irazú": "Volcán Irazú, Oreamuno, Cartago, Costa Rica",
}
FUENTES = {
    "osm": ("https://tile.openstreetmap.org/{z}/{x}/{y}.png", "© colaboradores de OpenStreetMap"),
    "esri": ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
             "Imagen: Esri, Maxar, Earthstar Geographics"),
}
ZOOM = 14
R_MERC = 20037508.342789244

a_wgs84 = Transformer.from_crs(EPSG, 4326, always_xy=True)
de_wgs84 = Transformer.from_crs(4326, EPSG, always_xy=True)
a_merc = Transformer.from_crs(EPSG, 3857, always_xy=True)


def pedir(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENTE}), timeout=30) as r:
        return r.read()


def geocodificar(consulta):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode({"q": consulta, "format": "json", "limit": 1})
    r = json.loads(pedir(url))
    time.sleep(1.1)   # política de uso de Nominatim: como máximo una consulta por segundo
    assert r, f"Nominatim no encontró «{consulta}»"
    return float(r[0]["lat"]), float(r[0]["lon"]), r[0]["display_name"]


def mosaico(fuente, x0, y0, x1, y1, z=ZOOM):
    # Une las teselas que cubren un recuadro en Web Mercator (EPSG:3857). Devuelve la imagen y su extensión.
    plantilla = FUENTES[fuente][0]
    n, tam = 2 ** z, 2 * R_MERC / 2 ** z
    tx0, tx1 = int((x0 + R_MERC) // tam), int((x1 + R_MERC) // tam)
    ty0, ty1 = int((R_MERC - y1) // tam), int((R_MERC - y0) // tam)
    filas = []
    for ty in range(ty0, ty1 + 1):
        fila = []
        for tx in range(tx0, tx1 + 1):
            archivo = TESELAS / fuente / f"{z}_{tx}_{ty}.png"
            if not archivo.is_file():
                archivo.parent.mkdir(parents=True, exist_ok=True)
                archivo.write_bytes(pedir(plantilla.format(z=z, x=tx % n, y=ty)))
            fila.append(plt.imread(io.BytesIO(archivo.read_bytes()), format="png" if fuente == "osm" else "jpg")[..., :3])
        filas.append(np.concatenate(fila, axis=1))
    imagen = np.concatenate(filas, axis=0)
    if imagen.dtype != np.uint8:
        imagen = (imagen * 255).astype(np.uint8) if imagen.max() <= 1 else imagen.astype(np.uint8)
    extension = (-R_MERC + tx0 * tam, -R_MERC + (tx1 + 1) * tam, R_MERC - (ty1 + 1) * tam, R_MERC - ty0 * tam)
    return imagen, extension


def rumbo(dx, dy):
    return math.degrees(math.atan2(dx, dy)) % 360


# ── 1. Lugares de referencia ─────────────────────────────────────────────────────────────────────
with rasterio.open(AQUI / "datos" / "procesados" / "mde_llano_grande.tif") as src:
    mde, trans = src.read(1).astype(float), src.transform
    assert src.crs.to_epsg() == EPSG and tuple(src.bounds) == (X0, Y0, X1, Y1), "El MDE no es el recuadro esperado"

filas, puntos = [], {}
for nombre, consulta in LUGARES.items():
    lat, lon, completo = geocodificar(consulta)
    x, y = de_wgs84.transform(lon, lat)
    dentro = X0 <= x <= X1 and Y0 <= y <= Y1
    puntos[nombre] = (x, y)
    f, c = rasterio.transform.rowcol(trans, x, y)
    filas.append({"Lugar": nombre, "Resultado de Nominatim": completo, "Latitud": lat, "Longitud": lon,
                  "Este CRTM05 (m)": x, "Norte CRTM05 (m)": y, "Dentro del recuadro": "sí" if dentro else "no",
                  "Distancia al centro (km)": math.hypot(x - CENTRO[0], y - CENTRO[1]) / 1000,
                  "Rumbo desde el centro (°)": rumbo(x - CENTRO[0], y - CENTRO[1]),
                  "Elevación en el MDE (m)": mde[f, c] if dentro else np.nan})
assert filas[0]["Dentro del recuadro"] == "sí" and filas[1]["Dentro del recuadro"] == "sí", "Llano Grande o Tierra Blanca quedan fuera"
assert filas[2]["Dentro del recuadro"] == "no", "El cráter del Irazú no debería estar dentro del recuadro"

# ── 2. Dirección de la ladera regional ───────────────────────────────────────────────────────────
N = mde.shape[0]
gx, gy = np.meshgrid(np.arange(N) * 10.0, -np.arange(N) * 10.0)
a, b, _ = np.linalg.lstsq(np.column_stack([gx.ravel(), gy.ravel(), np.ones(N * N)]), mde.ravel(), rcond=None)[0]
rumbo_ladera = rumbo(a, b)
rumbo_irazu = filas[2]["Rumbo desde el centro (°)"]
diferencia = abs((rumbo_ladera - rumbo_irazu + 180) % 360 - 180)
print(f"La ladera regional sube con rumbo {rumbo_ladera:.0f}° ({math.hypot(a, b) * 100:.1f} % de pendiente media); "
      f"el Irazú está a {rumbo_irazu:.0f}° del centro: diferencia de {diferencia:.0f}°")
assert diferencia < 45, "La ladera regional no sube hacia el Irazú"
filas.append({"Lugar": "Ladera regional (plano ajustado al MDE)", "Rumbo desde el centro (°)": rumbo_ladera,
              "Resultado de Nominatim": f"sube hacia el rumbo {rumbo_ladera:.0f}°, a {diferencia:.0f}° del rumbo al Irazú"})

tabla = pd.DataFrame(filas)
ETAPA.mkdir(parents=True, exist_ok=True)
tabla.to_csv(ETAPA / "verificacion_ubicacion.csv", index=False, float_format="%.4f", encoding="utf-8")
print(tabla.drop(columns="Resultado de Nominatim").to_string(index=False))

# ── 3. Figura ────────────────────────────────────────────────────────────────────────────────────
mpl.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
                     "font.size": 8, "axes.titlesize": 8.5, "axes.titlelocation": "left"})
MARGEN = 1200.0
caja = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1), (X0, Y0)]
caja_m = np.array([a_merc.transform(*p) for p in caja])
mx0, my0 = a_merc.transform(X0 - MARGEN, Y0 - MARGEN)
mx1, my1 = a_merc.transform(X1 + MARGEN, Y1 + MARGEN)
curvas = gpd.read_file(AQUI / "datos" / "crudos" / "CurvasNivelLlanoGrande.json")
curvas = curvas[curvas.length >= 1.0].clip((X0 - 400, Y0 - 400, X1 + 400, Y1 + 400)).explode(index_parts=False)
curvas = curvas[curvas.geom_type == "LineString"].to_crs(3857)    # la misma limpieza del cuaderno (tramos ≥ 1 m)
cotas = curvas["elevacion"].to_numpy()

fig, axs = plt.subplots(1, 2, figsize=(7.16, 3.75), constrained_layout=True)
for ax, fuente in zip(axs, ("osm", "esri")):
    imagen, ext = mosaico(fuente, mx0, my0, mx1, my1)
    ax.imshow(imagen, extent=ext, interpolation="lanczos")
    ax.set_xlim(mx0, mx1); ax.set_ylim(my0, my1); ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.text(0.99, 0.01, FUENTES[fuente][1], transform=ax.transAxes, ha="right", va="bottom", fontsize=5.5,
            bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=1.2))

ax = axs[0]
ax.plot(caja_m[:, 0], caja_m[:, 1], color="#c0392b", lw=1.6)
for nombre, (x, y) in puntos.items():
    xm, ym = a_merc.transform(x, y)
    if X0 <= x <= X1 and Y0 <= y <= Y1:
        ax.plot(xm, ym, "o", ms=5, mfc="#c0392b", mec="white", mew=0.8)
        ax.annotate(nombre, (xm, ym), xytext=(5, -9), textcoords="offset points", fontsize=7, fontweight="bold",
                    color="#c0392b", bbox=dict(facecolor="white", alpha=0.8, edgecolor="none", pad=1))
    else:   # fuera del mapa: una flecha que apunta hacia él desde la esquina más cercana
        xa, ya = min(max(xm, mx0), mx1), min(max(ym, my0), my1)
        km = math.hypot(x - CENTRO[0], y - CENTRO[1]) / 1000
        ax.annotate(f"{nombre}\n({km:.1f} km del centro)".replace(".", ","), xy=(xa, ya), xytext=(-55, -30), textcoords="offset points",
                    fontsize=6.5, ha="center", color="#c0392b", arrowprops=dict(arrowstyle="-|>", color="#c0392b", lw=1),
                    bbox=dict(facecolor="white", alpha=0.85, edgecolor="none", pad=1))
ax.set_title("a) Recuadro de estudio sobre OpenStreetMap")

ax = axs[1]
cmap = LinearSegmentedColormap.from_list("cotas", ["#fff3b0", "#ff9f1c", "#e71d36"])
indice = cotas % 50 == 0   # solo las curvas índice, cada 50 m, para que se vea la imagen debajo
segmentos = [np.asarray(g.coords) for g in curvas.geometry[indice]]
lc = LineCollection(segmentos, array=cotas[indice], cmap=cmap, linewidths=0.5, alpha=0.95)
ax.add_collection(lc)
ax.plot(caja_m[:, 0], caja_m[:, 1], color="white", lw=1.4)
ax.set_title("b) Curvas índice IGN 1:5000 (cada 50 m) sobre imagen satelital")
fig.colorbar(lc, ax=ax, shrink=0.75, pad=0.01, aspect=25).set_label("Elevación de la curva (m)")

# Barra de escala de 2 km (en Web Mercator las distancias se estiran por 1/cos(lat)).
lat_c = a_wgs84.transform(*CENTRO)[1]
dos_km = 2000 / math.cos(math.radians(lat_c))
for ax in axs:
    xb, yb = mx0 + 0.05 * (mx1 - mx0), my0 + 0.03 * (my1 - my0)
    ax.plot([xb, xb + dos_km], [yb, yb], color="black", lw=3, solid_capstyle="butt")
    ax.plot([xb, xb + dos_km / 2], [yb, yb], color="white", lw=1.6, solid_capstyle="butt")
    ax.text(xb + dos_km / 2, yb + 0.02 * (my1 - my0), "2 km", ha="center", fontsize=7,
            bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=0.8))
    ax.annotate("N", xy=(0.05, 0.97), xytext=(0.05, 0.87), xycoords="axes fraction", ha="center", fontsize=8, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2),
                bbox=dict(facecolor="white", alpha=0.75, edgecolor="none", pad=0.8))

salida = ETAPA / "verificacion_ubicacion.png"
fig.savefig(salida, dpi=300)
plt.close(fig)
print(f"Figura: {salida.relative_to(AQUI)}")
print("Verificación de ubicación superada.")

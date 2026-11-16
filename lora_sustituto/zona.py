"""Zona de búsqueda Ω de 4,5 × 4,5 km en cualquier coordenada, sobre cualquier MDE.

El modelo se entrenó en el recuadro de Llano Grande (10 × 10 km), pero Ω puede centrarse en cualquier punto,
dentro o fuera de ese campo, siempre que haya un MDE que la cubra. Un MDE que no esté en CRTM05 con celdas de
10 m se reproyecta a esa grilla, que es la resolución con la que se entrenó el sustituto.

Ω y sus sensores se construyen igual que en el script `escenarios_optimizacion.py` de la investigación (historial de git): 450 × 450 celdas
candidatas de 10 m y una malla de 18 × 18 sensores, uno cada 250 m, a 125 m del borde, cada uno en el centro de
una celda del MDE.
"""
from types import SimpleNamespace

import numpy as np
import rasterio
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform as transformar_puntos

from . import config as C


class Mde:
    """MDE en CRTM05 con celdas de 10 m. `fila` y `col` son índices de celda; el centro de (0, 0) está en
    (x0 + 5 m, y1 − 5 m)."""

    def __init__(self, ruta, nombre=None):
        self.ruta, self.nombre = str(ruta), nombre or str(ruta)
        with rasterio.open(ruta) as src:
            destino = f"EPSG:{C.EPSG}"
            ya_valido = src.crs is not None and src.crs.to_epsg() == C.EPSG and \
                abs(src.res[0] - C.CELDA) < 1e-6 and abs(src.res[1] - C.CELDA) < 1e-6
            if ya_valido:
                datos = src.read(1).astype(np.float64)
                self.transform = src.transform
                nodata = src.nodata
            else:
                t, w, h = calculate_default_transform(src.crs, destino, src.width, src.height, *src.bounds,
                                                      resolution=C.CELDA)
                datos = np.full((h, w), np.nan)
                reproject(rasterio.band(src, 1), datos, dst_transform=t, dst_crs=destino,
                          resampling=Resampling.bilinear, dst_nodata=np.nan)
                self.transform, nodata = t, None
            if nodata is not None:
                datos[datos == nodata] = np.nan
        self.reproyectado = not ya_valido
        self.z = datos
        self.x0, self.y1 = self.transform.c, self.transform.f
        self.filas, self.cols = datos.shape
        self.x1, self.y0 = self.x0 + self.cols * C.CELDA, self.y1 - self.filas * C.CELDA

    def celda(self, x, y):
        """Índices (fila, col) de la celda que contiene el punto (x, y) en CRTM05."""
        return int(np.floor((self.y1 - y) / C.CELDA)), int(np.floor((x - self.x0) / C.CELDA))

    def xy(self, fila, col):
        """Coordenadas CRTM05 del centro de la celda."""
        return self.x0 + (np.asarray(col) + 0.5) * C.CELDA, self.y1 - (np.asarray(fila) + 0.5) * C.CELDA


def a_lat_lon(x, y):
    lon, lat = transformar_puntos(f"EPSG:{C.EPSG}", "EPSG:4326", np.atleast_1d(x), np.atleast_1d(y))
    return np.asarray(lat), np.asarray(lon)


def desde_lat_lon(lat, lon):
    x, y = transformar_puntos("EPSG:4326", f"EPSG:{C.EPSG}", [lon], [lat])
    return float(x[0]), float(y[0])


def relacion_con_entrenamiento(x0, y0, x1, y1):
    """Fracción de Ω que cae dentro del campo de entrenamiento (recuadro de Llano Grande)."""
    a0, b0, a1, b1 = C.CAMPO_ENTRENAMIENTO
    ancho = max(0.0, min(x1, a1) - max(x0, a0)); alto = max(0.0, min(y1, b1) - max(y0, b0))
    frac = ancho * alto / ((x1 - x0) * (y1 - y0))
    return frac, ("dentro del campo de entrenamiento" if frac > 0.999 else
                  "fuera del campo de entrenamiento" if frac < 0.001 else
                  f"parcialmente dentro del campo de entrenamiento ({frac:.0%})")


def zona(mde, centro=None, lat_lon=None, lado=C.LADO_OMEGA, paso_sensores=C.PASO_SENSORES):
    """Construye Ω centrada en `centro` (x, y en CRTM05) o en `lat_lon` (lat, lon). Devuelve un objeto con:
    celdas candidatas (f0, c0, n), sensores (fila, col, x, y, cota), bordes y su relación con el entrenamiento."""
    if centro is None:
        centro = desde_lat_lon(*lat_lon) if lat_lon is not None else C.LIVING_LAB
    cx, cy = centro
    n = int(round(lado / C.CELDA))
    x0, y1 = cx - lado / 2, cy + lado / 2
    f0, c0 = int(round((mde.y1 - y1) / C.CELDA)), int(round((x0 - mde.x0) / C.CELDA))
    if f0 < 0 or c0 < 0 or f0 + n > mde.filas or c0 + n > mde.cols:
        raise ValueError(f"Ω de {lado / 1000:g} km centrada en ({cx:.0f}, {cy:.0f}) no cabe en el MDE "
                         f"{mde.nombre} [{mde.x0:.0f}, {mde.y0:.0f}, {mde.x1:.0f}, {mde.y1:.0f}]")
    if np.isnan(mde.z[f0:f0 + n, c0:c0 + n]).any():
        raise ValueError("El MDE tiene celdas sin dato dentro de Ω")
    # Recuadro exacto sobre la grilla del MDE (puede desplazarse < 5 m del centro pedido)
    x0, y1 = mde.x0 + c0 * C.CELDA, mde.y1 - f0 * C.CELDA
    x1, y0 = x0 + lado, y1 - lado
    m = int(round(lado / paso_sensores)); borde = paso_sensores / 2
    xs = x0 + borde + paso_sensores * np.arange(m)
    ys = y1 - borde - paso_sensores * np.arange(m)
    gx, gy = np.meshgrid(xs, ys)
    sx, sy = gx.ravel(), gy.ravel()
    sf = np.floor((mde.y1 - sy) / C.CELDA).astype(int); sc = np.floor((sx - mde.x0) / C.CELDA).astype(int)
    frac, relacion = relacion_con_entrenamiento(x0, y0, x1, y1)
    return SimpleNamespace(mde=mde, centro=(x0 + lado / 2, y0 + lado / 2), x0=x0, y0=y0, x1=x1, y1=y1,
                           f0=f0, c0=c0, n=n, sensor_f=sf, sensor_c=sc, sensor_x=sx, sensor_y=sy,
                           sensor_z=mde.z[sf, sc], fraccion_entrenamiento=frac, relacion=relacion)


def celdas_malla(z, paso_m):
    """Celdas candidatas de una malla regular dentro de Ω (centros a paso/2 del borde): (fila, col)."""
    paso = int(round(paso_m / C.CELDA))
    v = np.arange(paso // 2, z.n, paso)
    f, c = np.meshgrid(z.f0 + v, z.c0 + v, indexing="ij")
    return f.ravel(), c.ravel()

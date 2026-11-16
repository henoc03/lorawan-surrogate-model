"""Carga de los MDE ya validados y variables del terreno (cuaderno, celdas 12, 15, 17 y 22)."""
from types import SimpleNamespace

import numpy as np
import rasterio
from scipy.ndimage import map_coordinates, uniform_filter, zoom

from .config import CELDA, EPSG, LADO, N, U, ZONAS


def pendiente_grados(a, celda=CELDA):
    dy, dx = np.gradient(a, celda)
    return np.degrees(np.arctan(np.hypot(dx, dy)))


def cargar_zona(clave):
    """Devuelve la zona con su MDE leído de disco (float64, como en el cuaderno), pendiente, TPI y grupos."""
    cfg = ZONAS[clave]
    z = SimpleNamespace(clave=clave, **cfg)
    cx, cy = z.centro
    z.x0, z.y0, z.x1, z.y1 = cx - LADO / 2, cy - LADO / 2, cx + LADO / 2, cy + LADO / 2
    with rasterio.open(z.mde) as src:
        assert src.crs.to_epsg() == EPSG and src.shape == (N, N) and src.res == (CELDA, CELDA)
        z.mde = src.read(1).astype(np.float64)
    z.pend = pendiente_grados(z.mde)
    z.tpi = z.mde - uniform_filter(z.mde, 31, mode="nearest")
    if z.papel == "desarrollo":
        fila_c, col_c = np.indices((N, N))
        z.grupo = (fila_c >= N // 2) * 2 + (col_c >= N // 2)     # pliegue 0..3 = cuadrante
    else:
        z.grupo = np.zeros((N, N), dtype=int)                    # la zona externa no se subdivide
    return z


def perfiles(mde, f_a, c_a, f_b, c_b, u=U):
    """Perfiles del terreno de (f_a, c_a) a (f_b, c_b), en índices de celda, con interpolación bilineal."""
    filas = f_a[:, None] + (f_b - f_a)[:, None] * u
    cols = c_a[:, None] + (c_b - c_a)[:, None] * u
    return map_coordinates(mde, [filas, cols], order=1, mode="nearest")


def degradar_mde(mde, factor=3):
    """Simula un MDE de menor resolución (p. ej. 30 m con factor 3): promedia bloques y vuelve a la grilla de 10 m
    por interpolación bilineal, para poder reutilizar los mismos pares y celdas."""
    n = mde.shape[0] // factor * factor
    grueso = mde[:n, :n].reshape(n // factor, factor, n // factor, factor).mean((1, 3))
    fino = zoom(grueso, factor, order=1, mode="nearest", grid_mode=True)
    salida = mde.copy()
    salida[:n, :n] = fino
    return salida

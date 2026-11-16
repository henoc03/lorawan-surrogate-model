"""Longley-Rice (ITM) punto a punto con itmlogic, paralelizado, igual que las etiquetas v2 de la investigación.

Sigue al script `etiquetas_itm.py` de la investigación (en el historial de git, commit be72756):
- `qlrpfl` corregido y altitud media interior del perfil (`itm_compatible.py`), verificados contra SPLAT! 1.4.2;
- N0 = 365 unidades N: promedio de los mapas de febrero (360) y agosto (370) de la Rec. UIT-R P.453-14 sobre
  Costa Rica;
- suelo promedio (εr = 15, σ = 0,005 S/m), polarización vertical, clima ecuatorial, mediana en tiempo,
  ubicaciones y situaciones;
- perfil con un punto cada 10 m como máximo, por interpolación bilineal.

ITM solo es válido desde 1 km. `etiqueta_mixta` reproduce la etiqueta de la investigación: ITM desde 1 km y
Bullington por debajo. Para cada par se devuelve también el código de aviso `kwx` de ITM (-1 si se usó Bullington).
"""
import math
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import map_coordinates

from .config import CELDA, F_HZ, H_NODO

N0 = 365.0                 # UIT-R P.453-14, figuras 1 y 2: (360 + 370) / 2
EPS_SUELO, SIGMA_SUELO = 15.0, 0.005
POLARIZACION = 1           # vertical
KLIM = 1                   # ecuatorial
DIST_MIN_M = 1000.0        # límite inferior de validez de ITM

_MDE = None                # MDE del proceso trabajador


def itm_p2p(perfil, paso, h_tx, h_rx, fmhz=F_HZ / 1e6, n0=N0):
    """Pérdida básica (dB) mediana y código de aviso, con el adaptador compatible con SPLAT!."""
    from itmlogic.preparatory_subroutines.qlrps import qlrps
    from itmlogic.statistics.avar import avar

    from .itm_compatible import altitud_media_interior, qlrpfl
    prop = {}
    zsys = altitud_media_interior(perfil)
    prop["wn"], prop["gme"], prop["ens"], prop["zgnd"] = qlrps(fmhz, zsys, n0, POLARIZACION, EPS_SUELO, SIGMA_SUELO)
    prop["hg"] = [h_tx, h_rx]
    prop["klimx"] = 0; prop["mdvarx"] = 12; prop["lvar"] = 5; prop["klim"] = KLIM; prop["mdvar"] = 12
    prop["kwx"] = 0
    prop["pfl"] = [len(perfil) - 1, paso] + list(perfil)
    prop = qlrpfl(prop)
    libre = 32.45 + 20 * math.log10(fmhz) + 20 * math.log10(prop["dist"] / 1000)
    exceso, prop = avar(0.0, 0.0, 0.0, prop)
    return libre + exceso, prop["kwx"]


def _iniciar(mde):
    global _MDE
    _MDE = mde


def _trabajar(args):
    f_gw, c_gw, f_nodo, c_nodo, dist, h_gw, h_nodo, n0 = args
    perdida = np.empty(dist.size); kwx = np.empty(dist.size, np.int8)
    for i in range(dist.size):
        d = float(dist[i])
        k = max(int(d // CELDA), 2) + 1           # un punto cada 10 m como máximo
        u = np.linspace(0, 1, k)
        perfil = map_coordinates(_MDE, [f_gw[i] + (f_nodo[i] - f_gw[i]) * u, c_gw[i] + (c_nodo[i] - c_gw[i]) * u],
                                 order=1, mode="nearest")
        perdida[i], kwx[i] = itm_p2p(perfil, d / (k - 1), float(h_gw[i]), float(h_nodo), n0=n0)
    return perdida, kwx


def simular_pares_itm(mde, p, procesos=6, trozo=1000, n0=N0, h_nodo=H_NODO):
    """Pérdida ITM de todos los pares `p` (f_gw, c_gw, f_nodo, c_nodo, dist, h_gw). Devuelve (perdida_db, kwx)."""
    procesos = max(1, min(procesos, os.cpu_count() or 1))
    tareas = [(p.f_gw[s], p.c_gw[s], p.f_nodo[s], p.c_nodo[s], np.asarray(p.dist[s], np.float64),
               np.asarray(p.h_gw[s], np.float64), h_nodo, n0)
              for s in (slice(i, i + trozo) for i in range(0, p.dist.size, trozo))]
    if not tareas:
        return np.empty(0), np.empty(0, np.int8)
    if procesos == 1:
        _iniciar(mde)
        res = [_trabajar(t) for t in tareas]
    else:
        with ProcessPoolExecutor(procesos, initializer=_iniciar, initargs=(mde,)) as ex:
            res = list(ex.map(_trabajar, tareas))
    return np.concatenate([r[0] for r in res]), np.concatenate([r[1] for r in res])


def etiqueta_mixta(mde, p, perdida_bullington, procesos=6, n0=N0, h_nodo=H_NODO):
    """Etiqueta de la investigación: ITM si la distancia es de 1 km o más; si no, la pérdida de Bullington dada.
    Devuelve (perdida_db, kwx), con kwx = -1 en los pares calculados con Bullington."""
    perdida = np.asarray(perdida_bullington, np.float64).copy()
    kwx = np.full(perdida.size, -1, np.int8)
    lejos = np.flatnonzero(np.asarray(p.dist) >= DIST_MIN_M)
    if lejos.size:
        from types import SimpleNamespace
        q = SimpleNamespace(**{k: np.asarray(getattr(p, k))[lejos] for k in ("f_gw", "c_gw", "f_nodo", "c_nodo", "dist", "h_gw")})
        perdida[lejos], kwx[lejos] = simular_pares_itm(mde, q, procesos=procesos, n0=n0, h_nodo=h_nodo)
    return perdida, kwx

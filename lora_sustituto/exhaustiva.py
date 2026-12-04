"""Búsqueda exhaustiva (fuerza bruta) en una malla de candidatas, y selección manual (tareas 6.1 y 6.2).

La exhaustiva evalúa cada candidata de la malla con un evaluador y elige la de mayor aptitud. Con el modelo físico base da la mejor
respuesta posible en esa malla (g*_malla), que es la referencia de la brecha Δ. La misma malla evaluada con el
sustituto separa el error del modelo del error del optimizador.
"""
import time
from types import SimpleNamespace

import numpy as np
from scipy.ndimage import maximum_filter

from . import config as C
from .cobertura import aptitud, cobertura_sensores
from .zona import celdas_malla


def exhaustiva(ev, paso_m=C.PASO_MALLA_EXHAUSTIVA):
    """Calcula (o toma de la caché) las pérdidas de todas las candidatas de la malla. Devuelve la malla y las
    pérdidas; `mejor_de` elige la mejor candidata para un escenario."""
    f, c = celdas_malla(ev.z, paso_m)
    enlaces0, seg0 = ev.enlaces, ev.segundos
    t0 = time.perf_counter()
    L = ev.perdidas(f, c)
    return SimpleNamespace(fila=f, col=c, perdidas=L, paso_m=paso_m, segundos=time.perf_counter() - t0,
                           enlaces=ev.enlaces - enlaces0, segundos_evaluador=ev.segundos - seg0)


def mejor_de(malla, sf, mseg):
    cob, mmin = cobertura_sensores(malla.perdidas, sf, mseg)
    i = int(np.argmax(aptitud(cob, mmin)))
    return SimpleNamespace(fila=int(malla.fila[i]), col=int(malla.col[i]), cobertura=float(cob[i]), mmin=float(mmin[i]))


def candidatas_manuales(z, living_lab=None, ev_visibilidad=None, n_picos=30, sep_m=1000.0):
    """Cinco candidatas como las elegiría una persona (tarea 6.1): el punto más alto de Ω, el centro, el Living Lab y
    dos cumbres visibles. Una cumbre es un máximo local en un entorno de 500 m; entre las `n_picos` más altas se
    eligen las dos con más sensores en línea de vista, separadas al menos `sep_m` entre sí y del punto más alto."""
    mde = z.mde
    bloque = mde.z[z.f0:z.f0 + z.n, z.c0:z.c0 + z.n]
    alto = np.unravel_index(np.argmax(bloque), bloque.shape)
    cand = {"Punto más alto de Ω": (z.f0 + alto[0], z.c0 + alto[1]),
            "Centro de Ω": (z.f0 + z.n // 2, z.c0 + z.n // 2)}
    if living_lab is not None:
        cand["Living Lab"] = mde.celda(*living_lab)
    else:
        cand["Living Lab"] = cand["Centro de Ω"]
    # Cumbres: máximos locales en ventanas de 51 × 51 celdas (unos 500 m)
    picos = np.argwhere((bloque == maximum_filter(bloque, size=51, mode="nearest")))
    picos = picos[np.argsort(-bloque[picos[:, 0], picos[:, 1]])][:n_picos] + [z.f0, z.c0]
    if ev_visibilidad is not None and len(picos):
        from lora_sustituto.bullington import simular_pares
        p = ev_visibilidad._pares(picos[:, 0], picos[:, 1])
        sim = simular_pares(mde.z, p, lote=2500, h_nodo=C.H_SENSOR)
        visibles = sim["los"].reshape(len(picos), -1).sum(1)
    else:
        visibles = np.zeros(len(picos))
    elegidas = []
    for i in np.argsort(-visibles, kind="stable"):
        f, c = picos[i]
        lejos = all(np.hypot(f - a, c - b) * C.CELDA >= sep_m for a, b in [cand["Punto más alto de Ω"], *elegidas])
        if lejos:
            elegidas.append((int(f), int(c)))
        if len(elegidas) == 2:
            break
    for k, (f, c) in enumerate(elegidas, 1):
        cand[f"Cumbre visible {k}"] = (f, c)
    return cand

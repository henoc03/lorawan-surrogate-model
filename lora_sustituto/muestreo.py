"""Muestreo de pares gateway-nodo. Única copia: el cuaderno CRISP lo importa de aquí (sección 2.6)."""
from types import SimpleNamespace

import numpy as np

from .config import ALTURAS_GW, CELDA, N, NODOS_POR_GATEWAY, TRAMOS_DIST


def tercil(a):
    return np.digitize(a, np.quantile(a, [1 / 3, 2 / 3]))


def muestrear_pares(z, n_gateways, rng):
    # Gateways estratificados por terreno; nodos del mismo grupo estratificados por distancia.
    estrato = (tercil(z.mde) * 9 + tercil(z.pend) * 3 + tercil(z.tpi)).ravel()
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


def pares_desde_celdas(celda_gw, celda_nodo, h_gw):
    """Reconstruye un objeto de pares a partir de las celdas guardadas en los .npz (para re-etiquetar)."""
    p = SimpleNamespace(gw=np.asarray(celda_gw, np.int64), nodo=np.asarray(celda_nodo, np.int64),
                        h_gw=np.asarray(h_gw, np.float64))
    p.f_gw, p.c_gw = np.divmod(p.gw, N)
    p.f_nodo, p.c_nodo = np.divmod(p.nodo, N)
    p.dist = np.hypot(p.f_nodo - p.f_gw, p.c_nodo - p.c_gw) * CELDA
    return p

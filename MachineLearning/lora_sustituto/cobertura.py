"""Presupuesto de enlace y matrices de cobertura candidato × nodo (fase 5)."""
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from .config import CELDA, N

# Sensibilidad del SX1276 con ancho de banda de 125 kHz (hoja de datos de Semtech, tabla de sensibilidad).
SENSIBILIDAD_DBM = {7: -123.0, 8: -126.0, 9: -129.0, 10: -132.0, 11: -134.5, 12: -137.0}


@dataclass
class Presupuesto:
    """Enlace de subida nodo → gateway, que es el que limita en LoRaWAN."""
    p_tx_dbm: float = 20.0        # potencia del nodo
    g_tx_dbi: float = 2.0         # antena del nodo
    g_rx_dbi: float = 5.0         # antena del gateway
    perdidas_db: float = 1.0      # cables y conectores
    sf: int = 10                  # SF10 a 125 kHz: el mayor alcance de subida permitido en el plan US915
    margen_db: float = 10.0       # margen de desvanecimiento

    @property
    def sensibilidad_dbm(self):
        return SENSIBILIDAD_DBM[self.sf]

    @property
    def perdida_max_db(self):
        """Pérdida de trayecto máxima con la que el enlace es viable."""
        return (self.p_tx_dbm + self.g_tx_dbi + self.g_rx_dbi - self.perdidas_db
                - self.sensibilidad_dbm - self.margen_db)


def reticula(paso_m, margen_m=0.0):
    """Índices de celda (fila, col) de una retícula regular con separación `paso_m` dentro del recuadro."""
    paso, m = int(round(paso_m / CELDA)), int(round(margen_m / CELDA))
    v = np.arange(m + paso // 2, N - m, paso)
    f, c = np.meshgrid(v, v, indexing="ij")
    return f.ravel(), c.ravel()


def pares_matriz(f_cand, c_cand, f_nodo, c_nodo, h_gw, d_min=100.0, d_max=7000.0):
    """Todos los pares candidato × nodo dentro del dominio de distancias del entrenamiento.
    Los pares fuera de [d_min, d_max] no se evalúan; los de más de d_max se consideran sin cobertura."""
    i, j = np.meshgrid(np.arange(f_cand.size), np.arange(f_nodo.size), indexing="ij")
    i, j = i.ravel(), j.ravel()
    dist = np.hypot(f_nodo[j] - f_cand[i], c_nodo[j] - c_cand[i]) * CELDA
    m = (dist >= d_min) & (dist <= d_max)
    i, j = i[m], j[m]
    p = SimpleNamespace(i=i, j=j, f_gw=f_cand[i], c_gw=c_cand[i], f_nodo=f_nodo[j], c_nodo=c_nodo[j],
                        dist=dist[m], h_gw=np.full(i.size, float(h_gw)))
    p.gw = p.f_gw * N + p.c_gw
    return p


def matriz(p, perdida_db, perdida_max_db, n_cand, n_nodos, cubre_cercanos=None):
    """Matriz booleana candidato × nodo: True si la pérdida del par no supera la máxima del presupuesto.
    `cubre_cercanos` (opcional): nodos a menos de d_min de un candidato, que se consideran cubiertos."""
    M = np.zeros((n_cand, n_nodos), bool)
    M[p.i, p.j] = perdida_db <= perdida_max_db
    if cubre_cercanos is not None:
        M |= cubre_cercanos
    return M


def cercanos(f_cand, c_cand, f_nodo, c_nodo, d_min=100.0):
    d = np.hypot(f_nodo[None, :] - f_cand[:, None], c_nodo[None, :] - c_cand[:, None]) * CELDA
    return d < d_min


def cobertura(M, seleccion):
    """Fracción de nodos cubiertos por al menos uno de los candidatos seleccionados."""
    return float(M[np.asarray(seleccion)].any(0).mean())

"""Presupuesto de enlace y cobertura.

Dos usos, con el mismo presupuesto (Tabla III del artículo):
- N gateways (fase 5 de CRISP): matrices booleanas candidato × nodo y `cobertura_matriz`.
- Un gateway en Ω (investigación): `Evaluador` calcula la pérdida desde una celda hacia los sensores, con el modelo
  físico base (ITM desde 1 km y Bullington UIT-R P.526 por debajo) o con el sustituto, que solo reemplaza la parte
  de ITM; `cobertura_sensores` da C(g) y Mmín(g). La pérdida no depende de SF ni de Mseg, así que el evaluador guarda
  una caché por celda y cuenta los enlaces que calcula y el tiempo que tarda: es el costo de cada método.
"""
import time
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

from . import config as C
from .bullington import construir_X, simular_pares, simular_pares_paralelo
from .itm import DIST_MIN_M, etiqueta_mixta


@dataclass
class Presupuesto:
    """Enlace de subida sensor → gateway, que es el que limita en LoRaWAN. Valores por defecto: Tabla III."""
    p_tx_dbm: float = C.P_TX_DBM
    g_tx_dbi: float = C.G_TX_DBI
    g_rx_dbi: float = C.G_RX_DBI
    perdidas_db: float = C.L_CABLES_DB
    sf: int = 12
    margen_db: float = 5.0          # Mseg

    @property
    def sensibilidad_dbm(self):
        return C.SENSIBILIDAD_DBM[self.sf]

    @property
    def perdida_max_db(self):
        """Pérdida de trayecto máxima con la que el enlace es viable."""
        return (self.p_tx_dbm + self.g_tx_dbi + self.g_rx_dbi - self.perdidas_db
                - self.sensibilidad_dbm - self.margen_db)


# ── N gateways: matrices candidato × nodo ─────────────────────────────────────────────────────────
def reticula(paso_m, margen_m=0.0):
    """Índices de celda (fila, col) de una retícula regular con separación `paso_m` dentro del recuadro."""
    paso, m = int(round(paso_m / C.CELDA)), int(round(margen_m / C.CELDA))
    v = np.arange(m + paso // 2, C.N - m, paso)
    f, c = np.meshgrid(v, v, indexing="ij")
    return f.ravel(), c.ravel()


def pares_matriz(f_cand, c_cand, f_nodo, c_nodo, h_gw, d_min=100.0, d_max=7000.0):
    """Todos los pares candidato × nodo dentro del dominio de distancias del entrenamiento.
    Los pares fuera de [d_min, d_max] no se evalúan; los de más de d_max se consideran sin cobertura."""
    i, j = np.meshgrid(np.arange(f_cand.size), np.arange(f_nodo.size), indexing="ij")
    i, j = i.ravel(), j.ravel()
    dist = np.hypot(f_nodo[j] - f_cand[i], c_nodo[j] - c_cand[i]) * C.CELDA
    m = (dist >= d_min) & (dist <= d_max)
    i, j = i[m], j[m]
    p = SimpleNamespace(i=i, j=j, f_gw=f_cand[i], c_gw=c_cand[i], f_nodo=f_nodo[j], c_nodo=c_nodo[j],
                        dist=dist[m], h_gw=np.full(i.size, float(h_gw)))
    p.gw = p.f_gw * C.N + p.c_gw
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
    d = np.hypot(f_nodo[None, :] - f_cand[:, None], c_nodo[None, :] - c_cand[:, None]) * C.CELDA
    return d < d_min


def cobertura_matriz(M, seleccion):
    """Fracción de nodos cubiertos por al menos uno de los candidatos seleccionados."""
    return float(M[np.asarray(seleccion)].any(0).mean())


# ── Un gateway en Ω: pérdida hacia los sensores, C(g) y Mmín(g) ───────────────────────────────────
def cobertura_sensores(perdidas, sf, mseg):
    """C(g) = fracción de sensores con margen ≥ Mseg; Mmín(g) = margen del peor sensor (dB).
    `perdidas` puede ser (n_sensores,) o (n_candidatas, n_sensores)."""
    margen = C.balance_db() - np.asarray(perdidas) - C.SENSIBILIDAD_DBM[sf]
    return (margen >= mseg).mean(-1), margen.min(-1)


def aptitud(cob, mmin):
    """Escalar lexicográfico: C(g) manda; Mmín solo desempata (su aporte máximo es 4e-4 < 1/324)."""
    return cob + (np.clip(mmin, -200, 200) + 200) / 1e6


class Evaluador:
    def __init__(self, z, metodo, modelo=None, h_gw=C.H_GW_BASE, procesos=C.PROCESOS):
        assert metodo in ("fisico", "sustituto")
        if metodo == "sustituto" and modelo is None:
            raise ValueError("El método 'sustituto' necesita un modelo entrenado")
        self.z, self.metodo, self.modelo, self.h_gw, self.procesos = z, metodo, modelo, float(h_gw), procesos
        self.cache = {}
        self.enlaces = 0          # enlaces calculados (sin contar los que vinieron de la caché)
        self.segundos = 0.0       # tiempo de pared dentro del evaluador

    def _pares(self, f, c):
        z = self.z
        ns = z.sensor_f.size
        p = SimpleNamespace(f_gw=np.repeat(f, ns).astype(np.int64), c_gw=np.repeat(c, ns).astype(np.int64),
                            f_nodo=np.tile(z.sensor_f, f.size).astype(np.int64),
                            c_nodo=np.tile(z.sensor_c, f.size).astype(np.int64))
        p.dist = np.hypot(p.f_nodo - p.f_gw, p.c_nodo - p.c_gw) * C.CELDA
        p.h_gw = np.full(p.dist.size, self.h_gw)
        p.gw = p.f_gw * z.mde.cols + p.c_gw
        return p

    def _calcular(self, f, c):
        z, mde = self.z, self.z.mde.z
        p = self._pares(f, c)
        perdida = np.empty(p.dist.size)
        # Sensor en la misma celda que el gateway (distancia 0): solo espacio libre por el desnivel de antenas.
        cero = p.dist < 1.0
        if cero.any():
            dz = np.abs(self.h_gw - C.H_SENSOR) + 0 * p.dist[cero]
            perdida[cero] = 20 * np.log10(4 * np.pi * np.maximum(dz, 1.0) / C.LAMBDA)
        r = np.flatnonzero(~cero)
        if r.size:
            q = SimpleNamespace(**{k: getattr(p, k)[r] for k in ("f_gw", "c_gw", "f_nodo", "c_nodo", "dist", "h_gw", "gw")})
            if q.dist.size > 50_000:      # lotes grandes (búsqueda exhaustiva): descriptores en paralelo
                sim = simular_pares_paralelo(mde, q, procesos=self.procesos, h_nodo=C.H_SENSOR)
            else:
                sim = simular_pares(mde, q, lote=2500, h_nodo=C.H_SENSOR)
            if self.metodo == "fisico":
                perdida[r], _ = etiqueta_mixta(mde, q, sim["perdida_db"], procesos=self.procesos, h_nodo=C.H_SENSOR)
            else:
                # Bajo 1 km el modelo físico base es Bullington, ya calculado junto con los descriptores: el sustituto solo
                # reemplaza a ITM.
                perdida[r] = sim["perdida_db"]
                lejos = q.dist >= DIST_MIN_M
                if lejos.any():
                    perdida[r[lejos]] = self.modelo.predict(construir_X(q, sim)[lejos])
        return perdida.reshape(f.size, z.sensor_f.size)

    def perdidas(self, f, c):
        """Matriz (n_celdas, n_sensores) de pérdidas, usando la caché por celda."""
        f, c = np.atleast_1d(np.asarray(f, int)), np.atleast_1d(np.asarray(c, int))
        claves = f * self.z.mde.cols + c
        unicas = list(dict.fromkeys(claves.tolist()))
        faltan = [k for k in unicas if k not in self.cache]
        if faltan:
            t0 = time.perf_counter()
            ff, cc = np.divmod(np.array(faltan), self.z.mde.cols)
            L = self._calcular(ff, cc)
            for k, fila in zip(faltan, L):
                self.cache[k] = fila
            self.enlaces += L.size
            self.segundos += time.perf_counter() - t0
        return np.stack([self.cache[k] for k in claves.tolist()])

    def evaluar(self, f, c, sf, mseg):
        """(C, Mmín) de cada celda para un escenario."""
        return cobertura_sensores(self.perdidas(f, c), sf, mseg)

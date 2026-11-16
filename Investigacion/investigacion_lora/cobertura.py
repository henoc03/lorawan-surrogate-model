"""Pérdida de trayecto desde una ubicación de gateway hacia los sensores de Ω, cobertura C(g) y margen mínimo.

Dos formas de obtener la pérdida, sobre los mismos pares:
- "itm": el modelo físico, con la misma etiqueta de la investigación (ITM desde 1 km, Bullington por debajo);
- "sustituto": descriptores del perfil (código de Bullington) más la predicción del modelo entrenado.

La pérdida no depende de SF ni de Mseg, así que cada evaluador guarda una caché por celda: los seis escenarios
reutilizan lo ya calculado. Cada evaluador cuenta los enlaces que calculó y el tiempo que tardó: es el costo.
"""
import time
from types import SimpleNamespace

import numpy as np

from . import config as C
from lora_sustituto.bullington import construir_X, simular_pares, simular_pares_paralelo
from lora_sustituto.config import LAMBDA
from lora_sustituto.itm import etiqueta_mixta


def cobertura(perdidas, sf, mseg):
    """C(g) = fracción de sensores con margen ≥ Mseg; Mmín(g) = margen del peor sensor (dB).
    `perdidas` puede ser (n_sensores,) o (n_candidatas, n_sensores)."""
    margen = C.balance_db() - np.asarray(perdidas) - C.SENSIBILIDAD_DBM[sf]
    return (margen >= mseg).mean(-1), margen.min(-1)


def aptitud(cob, mmin):
    """Escalar lexicográfico: C(g) manda; Mmín solo desempata (su aporte máximo es 4e-4 < 1/324)."""
    return cob + (np.clip(mmin, -200, 200) + 200) / 1e6


class Evaluador:
    def __init__(self, z, metodo, modelo=None, h_gw=C.H_GW_BASE, procesos=C.PROCESOS):
        assert metodo in ("itm", "sustituto")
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
            perdida[cero] = 20 * np.log10(4 * np.pi * np.maximum(dz, 1.0) / LAMBDA)
        r = np.flatnonzero(~cero)
        if r.size:
            q = SimpleNamespace(**{k: getattr(p, k)[r] for k in ("f_gw", "c_gw", "f_nodo", "c_nodo", "dist", "h_gw", "gw")})
            if q.dist.size > 50_000:      # lotes grandes (búsqueda exhaustiva): descriptores en paralelo
                sim = simular_pares_paralelo(mde, q, procesos=self.procesos, h_nodo=C.H_SENSOR)
            else:
                sim = simular_pares(mde, q, lote=2500, h_nodo=C.H_SENSOR)
            if self.metodo == "itm":
                perdida[r], _ = etiqueta_mixta(mde, q, sim["perdida_db"], procesos=self.procesos, h_nodo=C.H_SENSOR)
            else:
                perdida[r] = self.modelo.predict(construir_X(q, sim))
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
        return cobertura(self.perdidas(f, c), sf, mseg)

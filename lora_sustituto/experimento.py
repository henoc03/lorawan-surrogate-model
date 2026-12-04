"""Procedimiento completo de las fases 5 y 6 para una zona Ω (lo usan el cuaderno de resultados y el producto final).

Métodos comparados, todos confirmados con el modelo físico base (ITM desde 1 km y Bullington UIT-R P.526 por
debajo), que es el árbitro:
- Selección manual: cinco candidatas (tarea 6.1), evaluadas con el modelo físico; se queda la mejor.
- Exhaustiva física: todas las candidatas de la malla de 100 m con el modelo físico (tarea 6.2). Da g*_malla, la
  referencia de Δ.
- Exhaustiva con el sustituto: la misma malla, evaluada con el sustituto y confirmada con el modelo físico. Separa el
  error del modelo (sustituto frente al modelo físico en la misma malla) del error del optimizador.
- GA y PSO con el sustituto (tareas 5.2 a 5.4), varias semillas; la mejor ubicación de cada corrida se confirma
  con el modelo físico (tarea 5.5).

Tres ejes de comparación:
- Optimización: C(g) confirmada con el modelo físico, Mmín y Δ = C(g*_malla) − C(g), en puntos porcentuales.
- Costo: enlaces calculados con cada modelo y segundos de CPU equivalentes en un núcleo (enlaces × tiempo por
  enlace medido en la sección 3.3 de CRISP).
- Tiempo: tiempo de pared medido en este equipo.
"""
import time

import numpy as np
import pandas as pd

from . import config as C
from .cobertura import Evaluador, aptitud, cobertura_sensores
from .exhaustiva import candidatas_manuales, exhaustiva, mejor_de
from .ubicacion import enjambre, genetico


class Experimento:
    def __init__(self, z, paquete, procesos=C.PROCESOS, living_lab=None):
        self.z, self.paquete = z, paquete
        self.t_fis, self.t_sus = paquete["tiempo_fisico_par_s"], paquete["tiempo_par_s"]
        self.ev_fis = Evaluador(z, "fisico", procesos=procesos)
        self.ev_sus = Evaluador(z, "sustituto", paquete["modelo"], procesos=procesos)
        self.living_lab = living_lab
        self.n_sensores = z.sensor_f.size

    # ── referencias ──────────────────────────────────────────────────────────────────────────────
    def preparar(self, con_exhaustiva=True):
        t0 = time.perf_counter()
        self.malla_fis = exhaustiva(self.ev_fis) if con_exhaustiva else None
        self.malla_sus = exhaustiva(self.ev_sus)
        self.manuales = candidatas_manuales(self.z, self.living_lab, self.ev_sus)
        f = np.array([v[0] for v in self.manuales.values()]); c = np.array([v[1] for v in self.manuales.values()])
        self.L_manuales = self.ev_fis.perdidas(f, c)
        # Costo de la selección manual como si se hiciera sola (sin la caché de la exhaustiva): cada candidata
        # distinta se evalúa con el modelo físico en un núcleo.
        enl = len(set(zip(f.tolist(), c.tolist()))) * self.n_sensores
        self.costo_manual = (enl, enl * self.t_fis)
        self.t_preparar = time.perf_counter() - t0
        return self

    def confirmar(self, fila, col, sf, mseg):
        cob, mmin = self.ev_fis.evaluar([fila], [col], sf, mseg)
        return float(cob[0]), float(mmin[0])

    # ── un escenario ─────────────────────────────────────────────────────────────────────────────
    def escenario(self, sf, mseg, semillas=range(10), algoritmos=("GA", "PSO")):
        filas, soluciones = [], {}
        ref = mejor_de(self.malla_fis, sf, mseg) if self.malla_fis is not None else None
        c_ref = ref.cobertura if ref is not None else np.nan

        def fila(metodo, c_pred, c_fis, mmin, enl_fis, enl_sus, pared, celda, semilla=None):
            return {"SF": sf, "Mseg (dB)": mseg, "Método": metodo, "Semilla": semilla,
                    "C predicha (%)": c_pred * 100 if c_pred is not None else np.nan, "C confirmada (%)": c_fis * 100,
                    "Mmín confirmado (dB)": mmin, "Δ (pp)": (c_ref - c_fis) * 100,
                    "Enlaces físicos": enl_fis, "Enlaces sustituto": enl_sus,
                    "CPU 1 núcleo (s)": enl_fis * self.t_fis + enl_sus * self.t_sus, "Tiempo de pared (s)": pared,
                    "fila": celda[0], "col": celda[1]}

        # Selección manual: la mejor de las cinco según el modelo físico
        cob, mmin = cobertura_sensores(self.L_manuales, sf, mseg)
        i = int(np.argmax(aptitud(cob, mmin)))
        nombre = list(self.manuales)[i]
        filas.append(fila("Selección manual", None, cob[i], mmin[i], *self.costo_manual[:1], 0,
                          self.costo_manual[1], self.manuales[nombre]))
        soluciones["Selección manual"] = (self.manuales[nombre], nombre)

        # Exhaustiva física (malla de 100 m)
        if ref is not None:
            filas.append(fila("Exhaustiva física (malla 100 m)", None, ref.cobertura, ref.mmin, self.malla_fis.enlaces, 0,
                              self.malla_fis.segundos, (ref.fila, ref.col)))
            soluciones["Exhaustiva física (malla 100 m)"] = ((ref.fila, ref.col), None)

        # Exhaustiva con el sustituto en la misma malla, confirmada con el modelo físico
        s = mejor_de(self.malla_sus, sf, mseg)
        c_fis, m_fis = self.confirmar(s.fila, s.col, sf, mseg)
        filas.append(fila("Exhaustiva sustituto (malla 100 m)", s.cobertura, c_fis, m_fis, self.n_sensores,
                          self.malla_sus.enlaces, self.malla_sus.segundos + self.n_sensores * self.t_fis, (s.fila, s.col)))
        soluciones["Exhaustiva sustituto (malla 100 m)"] = ((s.fila, s.col), None)

        # GA y PSO con el sustituto
        por_enlace = self.ev_sus.segundos / max(self.ev_sus.enlaces, 1)
        for alg in algoritmos:
            buscar = genetico if alg == "GA" else enjambre
            mejor = None
            for sem in semillas:
                t0 = time.perf_counter()
                r = buscar(self.ev_sus, sf, mseg, np.random.default_rng(1000 * sf + int(mseg) * 10 + sem))
                pared_busqueda = time.perf_counter() - t0
                c_fis, m_fis = self.confirmar(r.fila, r.col, sf, mseg)
                enl_sus = r.celdas_visitadas * self.n_sensores
                # Tiempo de pared «en frío»: la caché compartida entre corridas abarata las siguientes, así que el
                # tiempo de cada corrida sola se estima con las celdas que visitó y el costo medido por enlace.
                pared = max(pared_busqueda, enl_sus * por_enlace) + self.n_sensores * self.t_fis
                filas.append(fila(f"{alg} + sustituto", r.cobertura, c_fis, m_fis, self.n_sensores, enl_sus, pared,
                                  (r.fila, r.col), sem))
                if mejor is None or c_fis > mejor[1]:
                    mejor = ((r.fila, r.col), c_fis)
            soluciones[f"{alg} + sustituto"] = (mejor[0], None)
        return pd.DataFrame(filas), soluciones

    def ejecutar(self, escenarios, semillas=range(10), algoritmos=("GA", "PSO")):
        partes, sols = [], {}
        for sf, mseg in escenarios:
            df, s = self.escenario(sf, mseg, semillas, algoritmos)
            partes.append(df); sols[(sf, mseg)] = s
        return pd.concat(partes, ignore_index=True), sols

    def proyeccion_fuerza_bruta(self):
        """Costo de evaluar las 202 500 celdas de Ω con cada modelo, en un núcleo."""
        enlaces = self.z.n ** 2 * self.n_sensores
        return {"Enlaces": enlaces, "Modelo físico, horas de CPU": enlaces * self.t_fis / 3600,
                "Sustituto, horas de CPU": enlaces * self.t_sus / 3600}


def resumen(df):
    """Media ± desviación por escenario y método (las corridas de GA/PSO se promedian sobre las semillas)."""
    g = df.groupby(["SF", "Mseg (dB)", "Método"], sort=False)
    r = g[["C predicha (%)", "C confirmada (%)", "Mmín confirmado (dB)", "Δ (pp)", "Enlaces físicos", "Enlaces sustituto",
           "CPU 1 núcleo (s)", "Tiempo de pared (s)"]].mean()
    r["± C confirmada (pp)"] = g["C confirmada (%)"].std(ddof=0).fillna(0)
    r["Corridas"] = g.size()
    return r


def lat_lon_de(z, fila, col):
    from .zona import a_lat_lon
    x, y = z.mde.xy(fila, col)
    lat, lon = a_lat_lon(x, y)
    return float(x), float(y), float(lat[0]), float(lon[0]), float(z.mde.z[fila, col])

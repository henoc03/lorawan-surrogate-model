"""Algoritmo genético y optimización por enjambre de partículas para ubicar un gateway en Ω (fase 5).

Cada solución es una celda (fila, col) de Ω. La aptitud es C(g), con Mmín(g) como desempate (cobertura.aptitud).
Las dos búsquedas llaman a un `Evaluador`: con el sustituto durante la búsqueda; la mejor solución se confirma
después con el modelo físico base. Cada corrida devuelve cuántas celdas distintas visitó, para estimar su costo como si la caché
del evaluador estuviera vacía (cada corrida «sola»).
"""
from types import SimpleNamespace

import numpy as np

from .cobertura import aptitud


def _evaluar(ev, f, c, sf, mseg, visitadas):
    visitadas.update((f * ev.z.mde.cols + c).tolist())
    cob, mmin = ev.evaluar(f, c, sf, mseg)
    return cob, mmin, aptitud(cob, mmin)


def genetico(ev, sf, mseg, rng, poblacion=40, generaciones=50, torneo=3, elite=2, p_mut=0.3):
    """GA sobre celdas: cruce por mezcla aritmética de las coordenadas de dos padres y mutación gaussiana cuyo
    paso se reduce con las generaciones (de 15 % a 1 % del lado de Ω)."""
    z = ev.z
    lo = np.array([z.f0, z.c0]); hi = lo + z.n - 1
    pob = rng.integers(lo, hi + 1, size=(poblacion, 2))
    visitadas = set()
    cob, mmin, apt = _evaluar(ev, pob[:, 0], pob[:, 1], sf, mseg, visitadas)
    historia = [apt.max()]
    for g in range(generaciones):
        sigma = z.n * (0.15 - 0.14 * g / max(generaciones - 1, 1))
        orden = np.argsort(-apt)
        hijos = [pob[i] for i in orden[:elite]]
        while len(hijos) < poblacion:
            padres = []
            for _ in range(2):
                rivales = rng.choice(poblacion, torneo, replace=False)
                padres.append(pob[rivales[np.argmax(apt[rivales])]])
            a = rng.random()
            hijo = a * padres[0] + (1 - a) * padres[1]
            if rng.random() < p_mut:
                hijo = hijo + rng.normal(0, sigma, 2)
            hijos.append(np.clip(np.rint(hijo), lo, hi).astype(int))
        pob = np.array(hijos)
        cob, mmin, apt = _evaluar(ev, pob[:, 0], pob[:, 1], sf, mseg, visitadas)
        historia.append(apt.max())
    i = int(np.argmax(apt))
    return SimpleNamespace(fila=int(pob[i, 0]), col=int(pob[i, 1]), cobertura=float(cob[i]), mmin=float(mmin[i]),
                           historia=np.array(historia), celdas_visitadas=len(visitadas))


def enjambre(ev, sf, mseg, rng, particulas=30, iteraciones=50, w=0.72, c1=1.49, c2=1.49):
    """PSO sobre la posición continua (fila, col) de Ω, redondeada a la celda más cercana para evaluarla."""
    z = ev.z
    lo = np.array([z.f0, z.c0], float); hi = lo + z.n - 1
    vmax = 0.2 * z.n
    x = rng.uniform(lo, hi, size=(particulas, 2))
    v = rng.uniform(-vmax, vmax, size=(particulas, 2)) * 0.5
    visitadas = set()
    celdas = np.rint(x).astype(int)
    cob, mmin, apt = _evaluar(ev, celdas[:, 0], celdas[:, 1], sf, mseg, visitadas)
    p_mejor, a_mejor, cm, mm = celdas.copy(), apt.copy(), cob.copy(), mmin.copy()
    historia = [a_mejor.max()]
    for _ in range(iteraciones):
        g = p_mejor[np.argmax(a_mejor)]
        r1, r2 = rng.random((particulas, 2)), rng.random((particulas, 2))
        v = np.clip(w * v + c1 * r1 * (p_mejor - x) + c2 * r2 * (g - x), -vmax, vmax)
        x = np.clip(x + v, lo, hi)
        celdas = np.rint(x).astype(int)
        cob, mmin, apt = _evaluar(ev, celdas[:, 0], celdas[:, 1], sf, mseg, visitadas)
        mejora = apt > a_mejor
        p_mejor[mejora], a_mejor[mejora], cm[mejora], mm[mejora] = celdas[mejora], apt[mejora], cob[mejora], mmin[mejora]
        historia.append(a_mejor.max())
    i = int(np.argmax(a_mejor))
    return SimpleNamespace(fila=int(p_mejor[i, 0]), col=int(p_mejor[i, 1]), cobertura=float(cm[i]), mmin=float(mm[i]),
                           historia=np.array(historia), celdas_visitadas=len(visitadas))

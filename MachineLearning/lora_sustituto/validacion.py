"""Métricas y validación cruzada por cuadrantes (protocolo del cuaderno, §2.5) con búsqueda aleatoria."""
import json
import time

import numpy as np
from sklearn.metrics import r2_score


def rmse(pred, y, m=slice(None)):
    return float(np.sqrt(np.mean((pred[m] - y[m]) ** 2)))


def metricas(pred, y, los):
    """RMSE global, R², RMSE con y sin línea de vista y sesgo medio (predicho - real)."""
    los = np.asarray(los, bool)
    return {"rmse": rmse(pred, y), "r2": float(r2_score(y, pred)), "rmse_los": rmse(pred, y, los),
            "rmse_nlos": rmse(pred, y, ~los), "sesgo": float(np.mean(pred - y))}


def cv_cuadrantes(hacer, c, X, y, pliegue, los, submuestra=None, rng=None):
    """Entrena con tres cuadrantes y valida en el cuarto, cuatro veces.
    `submuestra` limita el número de pares de entrenamiento por pliegue (para abaratar la búsqueda)."""
    res, t_fit = [], 0.0
    for q in range(4):
        tr, va = np.flatnonzero(pliegue != q), pliegue == q
        if submuestra is not None and tr.size > submuestra:
            tr = np.sort(rng.choice(tr, submuestra, replace=False))
        t0 = time.perf_counter()
        m = hacer(c).fit(X[tr], y[tr])
        t_fit += time.perf_counter() - t0
        res.append(metricas(m.predict(X[va]), y[va], los[va]))
    salida = {k: float(np.mean([r[k] for r in res])) for k in res[0]}
    salida["rmse_std"] = float(np.std([r["rmse"] for r in res]))
    salida["rmse_peor"] = float(np.max([r["rmse"] for r in res]))
    salida["s_por_ajuste"] = t_fit / 4
    return salida


def busqueda_aleatoria(familia, X, y, pliegue, los, rng, submuestra=None, n_conf=None):
    """Búsqueda aleatoria para una familia de `modelos.FAMILIAS`. Devuelve la lista de resultados ordenada
    por RMSE medio de validación; la selección usa solo los cuadrantes de la zona de desarrollo."""
    filas = []
    for _ in range(n_conf or familia["n_conf"]):
        c = familia["muestra"](rng)
        r = cv_cuadrantes(familia["hacer"], c, X, y, pliegue, los, submuestra, rng)
        filas.append({**r, "hiperparametros": json.dumps(c)})
    return sorted(filas, key=lambda f: f["rmse"])

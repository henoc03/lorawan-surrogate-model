"""Métricas y validación cruzada por cuadrantes (protocolo de la fase 2, §2.5) con búsqueda de hiperparámetros."""
import json
import time

import numpy as np
from sklearn.metrics import r2_score


def rmse(pred, y, m=slice(None)):
    e = np.asarray(pred)[m] - np.asarray(y)[m]
    return float(np.sqrt(np.mean(e ** 2))) if np.size(e) else float("nan")


def mae(pred, y, m=slice(None)):
    e = np.asarray(pred)[m] - np.asarray(y)[m]
    return float(np.mean(np.abs(e))) if np.size(e) else float("nan")


def metricas(pred, y, los, grupos=None):
    """RMSE y MAE globales, R², RMSE con y sin línea de vista y sesgo medio (predicho − real).
    `grupos` (opcional): {nombre: máscara booleana} para reportar RMSE y MAE por grupo."""
    los = np.asarray(los, bool)
    salida = {"rmse": rmse(pred, y), "mae": mae(pred, y), "r2": float(r2_score(y, pred)),
              "rmse_los": rmse(pred, y, los), "rmse_nlos": rmse(pred, y, ~los), "sesgo": float(np.mean(pred - y))}
    for nombre, m in (grupos or {}).items():
        salida[f"rmse {nombre}"] = rmse(pred, y, m)
        salida[f"mae {nombre}"] = mae(pred, y, m)
    return salida


def cv_cuadrantes(hacer, c, X, y, pliegue, los, submuestra=None, rng=None, grupos=None):
    """Entrena con tres cuadrantes y valida en el cuarto, cuatro veces.
    `submuestra` limita el número de pares de entrenamiento por pliegue (para abaratar la búsqueda);
    `grupos` es un diccionario de máscaras sobre todos los pares, para métricas por grupo."""
    res, t_fit = [], 0.0
    for q in range(4):
        tr, va = np.flatnonzero(pliegue != q), pliegue == q
        if submuestra is not None and tr.size > submuestra:
            tr = np.sort(rng.choice(tr, submuestra, replace=False))
        t0 = time.perf_counter()
        m = hacer(c).fit(X[tr], y[tr])
        t_fit += time.perf_counter() - t0
        g = {k: v[va] for k, v in (grupos or {}).items()}
        res.append(metricas(m.predict(X[va]), y[va], los[va], g))
    salida = {k: float(np.nanmean([r[k] for r in res])) for k in res[0]}
    salida["rmse_std"] = float(np.std([r["rmse"] for r in res]))
    salida["rmse_peor"] = float(np.max([r["rmse"] for r in res]))
    salida["s_por_ajuste"] = t_fit / 4
    return salida


def busqueda_aleatoria(familia, X, y, pliegue, los, rng, submuestra=None, n_conf=None, grupos=None):
    """Búsqueda de hiperparámetros para una familia de `modelos.FAMILIAS`: recorre su `rejilla` si la tiene o
    sortea `n_conf` configuraciones. Devuelve los resultados ordenados por RMSE medio de validación; la selección
    usa solo los cuadrantes de la zona de desarrollo."""
    if "rejilla" in familia:
        configs = familia["rejilla"] if n_conf is None else familia["rejilla"][:n_conf]
    else:
        configs = [familia["muestra"](rng) for _ in range(n_conf or familia["n_conf"])]
    filas = []
    for c in configs:
        r = cv_cuadrantes(familia["hacer"], c, X, y, pliegue, los, submuestra, rng, grupos)
        filas.append({**r, "hiperparametros": json.dumps(c)})
    return sorted(filas, key=lambda f: f["rmse"])

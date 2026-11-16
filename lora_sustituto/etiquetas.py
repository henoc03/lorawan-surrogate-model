"""Etiqueta mixta del artículo y subconjunto de modelado (fase 2, sección 2.9 del cuaderno CRISP).

Reproduce el procedimiento de `etiquetas_itm.py` de la investigación (versión 2, verificada contra SPLAT!):
1. La tabla de pares se lleva a la misma precisión con la que se guardó entonces (CSV con 4 decimales: 0,1 mm en la
   distancia, 0,0001 dB en la pérdida). Físicamente es irrelevante, pero ITM es sensible a cambios de menos de un
   milímetro en la distancia y así el conjunto resultante coincide bit a bit con el del artículo.
2. Sorteo estratificado proporcional de 100 000 pares: estrato de terreno del gateway (27) × tramo de distancia (8),
   cuotas por mayores restos, semilla 42.
3. Etiqueta mixta: ITM (adaptador compatible con SPLAT!, N0 = 365) si la distancia es de 1 km o más; Bullington si no.
"""
import hashlib
import io
from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import config as C
from .itm import DIST_MIN_M, etiqueta_mixta


def tabla_redondeada(datos):
    """La tabla de pares tal como queda al guardarla en CSV con 4 decimales y volver a leerla."""
    buf = io.StringIO()
    datos.to_csv(buf, index=False, float_format="%.4f")
    buf.seek(0)
    return pd.read_csv(buf)


def sorteo_estratificado(todo, estrato_celda, n=C.N_PARES_MODELADO, semilla=C.SEMILLA):
    """Elige `n` pares conservando la proporción de cada estrato del gateway × tramo de distancia."""
    todo = todo.copy()
    todo["estrato_gw"] = np.asarray(estrato_celda)[todo["celda_gw"].to_numpy()]
    todo["tramo"] = np.digitize(todo["dist_m"], C.TRAMOS_DIST) - 1
    estrato = todo["estrato_gw"] * 8 + todo["tramo"]
    tamanos = estrato.value_counts().sort_index()
    cuota = n * tamanos / tamanos.sum()
    k = np.floor(cuota).astype(int)
    faltan = n - k.sum()
    k[(cuota - k).sort_values(ascending=False).index[:faltan]] += 1          # mayores restos
    rng = np.random.default_rng(semilla)
    est = estrato.to_numpy()
    elegidos = np.sort(np.concatenate([rng.choice(np.flatnonzero(est == s), k[s], replace=False) for s in k.index]))
    d = todo.iloc[elegidos].reset_index().rename(columns={"index": "indice_original"})
    assert len(d) == n and d["indice_original"].is_unique
    return d


def etiquetar_mixta(d, mde, procesos=C.PROCESOS):
    """Agrega a la tabla la etiqueta mixta: `perdida_db` pasa a ser ITM (≥ 1 km) o Bullington (< 1 km);
    se conservan `perdida_bullington_db`, `modelo_itm` (1 si se usó ITM) y `kwx` (−1 en los pares de Bullington)."""
    d = d.copy()
    f_gw, c_gw = np.divmod(d["celda_gw"].to_numpy(), C.N)
    f_nodo, c_nodo = np.divmod(d["celda_nodo"].to_numpy(), C.N)
    p = SimpleNamespace(f_gw=f_gw, c_gw=c_gw, f_nodo=f_nodo, c_nodo=c_nodo,
                        dist=d["dist_m"].to_numpy(np.float64), h_gw=d["h_ant_gw_m"].to_numpy(np.float64))
    perdida, kwx = etiqueta_mixta(mde, p, d["perdida_db"].to_numpy(np.float64), procesos=procesos)
    d["perdida_bullington_db"] = d["perdida_db"]
    d["modelo_itm"] = (d["dist_m"].to_numpy() >= DIST_MIN_M).astype(np.int8)
    d["perdida_db"] = perdida
    d["kwx"] = kwx
    return d


def guardar(d, ruta, extra=None):
    """Guarda X, y (etiqueta mixta), y_bullington, pliegue, modelo_itm, kwx y celdas; devuelve la huella SHA-256,
    calculada igual que en la versión 2 de la investigación (X + y + pliegue + indicador ITM)."""
    X = d[C.COLUMNAS_X].to_numpy(np.float32)
    y = d["perdida_db"].to_numpy(np.float32)
    pliegue = d["pliegue"].to_numpy(np.int8)
    modelo = d["modelo_itm"].to_numpy(np.int8)
    campos = dict(X=X, y=y, columnas=np.array(C.COLUMNAS_X), pliegue=pliegue, modelo_itm=modelo,
                  kwx=d["kwx"].to_numpy(np.int8), y_bullington=d["perdida_bullington_db"].to_numpy(np.float32),
                  celda_gw=d["celda_gw"].to_numpy(np.int32), celda_nodo=d["celda_nodo"].to_numpy(np.int32))
    if "indice_original" in d:
        campos["indice_original"] = d["indice_original"].to_numpy(np.int32)
    campos.update(extra or {})
    np.savez_compressed(ruta, **campos)
    return hashlib.sha256(X.tobytes() + y.tobytes() + pliegue.tobytes() + modelo.tobytes()).hexdigest()

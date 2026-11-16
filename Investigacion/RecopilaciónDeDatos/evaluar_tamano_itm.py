#!/usr/bin/env python3
"""Curva piloto de suficiencia de datos ITM/Bullington; no selecciona el modelo final.

Cuatro cuadrantes, tres semillas y subconjuntos anidados proporcionales por
terreno × distancia. No guarda un modelo de producción ni ajusta hiperparámetros.
"""
import hashlib
import json
import platform
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits

AQUI = Path(__file__).resolve().parent
SEMILLAS = (42, 43, 44)
TAMANOS = (2000, 5000, 10000, 20000, 40000)
UMBRAL_MEJORA_DB = 0.1  # Criterio exploratorio, no un umbral universal de suficiencia.


def orden_proporcional(indices, estratos, semilla):
    """Intercala colas aleatorias de estratos; cada prefijo conserva proporciones."""
    rng = np.random.default_rng(semilla)
    grupos, prioridades = [], []
    for estrato in np.unique(estratos[indices]):
        g = rng.permutation(indices[estratos[indices] == estrato])
        grupos.append(g)
        prioridades.append((np.arange(len(g)) + 0.5) / len(g))
    orden = np.argsort(np.concatenate(prioridades), kind="stable")
    return np.concatenate(grupos)[orden]


def metricas(y, pred):
    e = pred - y
    return {"rmse_db": float(np.sqrt(np.mean(e*e))), "mae_db": float(np.mean(np.abs(e)))}


def crear_figura(resumen):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6.2, 3.8), layout="constrained")
    x = (resumen.n_min.to_numpy() + resumen.n_max.to_numpy()) / 2
    ax.errorbar(x, resumen.rmse_media_db, yerr=resumen.rmse_desv_db,
                marker="o", capsize=3, color="#235a97")
    ax.set(xlabel="Pares de entrenamiento por ajuste", ylabel="RMSE de validación (dB)",
           title="Curva piloto con etiquetas ITM/Bullington corregidas", xscale="log")
    ax.set_xticks(x, ["2.000", "5.000", "10.000", "20.000", "40.000", "≈75.000"])
    ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
    ax.grid(alpha=0.2)
    fig.text(0.5, -0.015, "Media y desviación entre 4 cuadrantes × 3 semillas; evaluaciones dependientes.",
             ha="center", fontsize=8)
    destino = AQUI / "11_validacion_fase3/figuras/curva_aprendizaje_itm.png"
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    inicio = time.perf_counter()
    etapa = AQUI / "11_validacion_fase3"
    tablas, datos = etapa / "tablas", etapa / "datos"
    tablas.mkdir(parents=True, exist_ok=True)
    datos.mkdir(parents=True, exist_ok=True)
    fuente = AQUI / "10_etiquetas_itm_v2/datos/pares_itm_llano_grande.npz"
    d = np.load(fuente)
    csv = pd.read_csv(fuente.with_name("pares_itm_llano_grande.csv.gz"))
    X, y, pliegue = d["X"], d["y"], d["pliegue"]
    assert len(csv) == len(y) and np.array_equal(csv.indice_original, d["indice_original"])
    estratos = (csv.estrato_gw * 8 + csv.tramo).to_numpy()
    parametros = {"modelo": "HistGradientBoostingRegressor", "max_iter": 300,
                  "learning_rate": 0.1, "max_leaf_nodes": 31, "early_stopping": False,
                  "semillas": list(SEMILLAS), "tamanos": [*TAMANOS, "maximo"],
                  "validacion": "4 cuadrantes; subconjuntos anidados por terreno × distancia",
                  "umbral_exploratorio_mejora_db": UMBRAL_MEJORA_DB,
                  "sha256_npz": hashlib.sha256(fuente.read_bytes()).hexdigest(),
                  "python": platform.python_version(),
                  "versiones": {p: version(p) for p in ("numpy", "pandas", "scikit-learn", "scipy")}}
    (datos / "parametros_curva_itm.json").write_text(
        json.dumps(parametros, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    resultados, detalle = [], []
    with threadpool_limits(limits=1):
        for q in range(4):
            train, val = np.flatnonzero(pliegue != q), np.flatnonzero(pliegue == q)
            for semilla in SEMILLAS:
                orden = orden_proporcional(train, estratos, semilla)
                assert not np.intersect1d(d["celda_gw"][train], d["celda_gw"][val]).size
                for nombre, n in [(str(t), t) for t in TAMANOS] + [("maximo", len(train))]:
                    seleccion = orden[:n]
                    t0 = time.perf_counter()
                    modelo = HistGradientBoostingRegressor(
                        max_iter=300, learning_rate=0.1, max_leaf_nodes=31,
                        early_stopping=False, random_state=semilla,
                    ).fit(X[seleccion], y[seleccion])
                    pred = modelo.predict(X[val])
                    fila = {"pliegue": q, "semilla": semilla, "tamano": nombre,
                            "pares_entrenamiento": len(seleccion), "pares_validacion": len(val),
                            "gateways_entrenamiento": len(np.unique(d["celda_gw"][seleccion])),
                            **metricas(y[val], pred), "tiempo_s": time.perf_counter()-t0}
                    resultados.append(fila)
                    for grupo, mascara in [("bullington", d["modelo_itm"][val] == 0),
                                           ("itm_sin_aviso", d["kwx"][val] == 0),
                                           ("itm_aviso3", d["kwx"][val] == 3)]:
                        if mascara.any():
                            detalle.append({"pliegue": q, "semilla": semilla, "tamano": nombre,
                                            "grupo": grupo, "n": int(mascara.sum()),
                                            **metricas(y[val][mascara], pred[mascara])})
                    pd.DataFrame(resultados).to_csv(tablas / "curva_aprendizaje_itm.csv", index=False)
                    print(f"cuadrante={q} semilla={semilla} n={n} RMSE={fila['rmse_db']:.3f}", flush=True)
    pd.DataFrame(detalle).to_csv(tablas / "curva_aprendizaje_itm_por_modelo.csv", index=False)
    resultado = pd.DataFrame(resultados)
    resumen = resultado.groupby("tamano", sort=False).agg(
        rmse_media_db=("rmse_db", "mean"), rmse_desv_db=("rmse_db", "std"),
        mae_media_db=("mae_db", "mean"), n_min=("pares_entrenamiento", "min"),
        n_max=("pares_entrenamiento", "max"), gateways_media=("gateways_entrenamiento", "mean"),
    )
    resumen.to_csv(tablas / "resumen_curva_itm.csv")
    crear_figura(resumen)
    mejora = float(resumen.loc["40000", "rmse_media_db"]-resumen.loc["maximo", "rmse_media_db"])
    conclusion = {"mejora_40000_a_maximo_db": mejora,
                  "mejora_menor_que_umbral": mejora < UMBRAL_MEJORA_DB,
                  "nota": "No evalúa un conjunto mayor de 100000 ni prueba suficiencia universal; 12 evaluaciones por tamaño comparten datos y no son independientes.",
                  "tiempo_total_s": time.perf_counter()-inicio}
    (datos / "conclusion_curva_itm.json").write_text(
        json.dumps(conclusion, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(resumen.to_string())
    print(json.dumps(conclusion, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

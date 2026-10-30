#!/usr/bin/env python3
"""Etiqueta con Longley-Rice (ITM) el conjunto de datos del modelo sustituto (Fase 3 del artículo).

- Tareas 3.1 y 3.2. La pérdida de cada par se calcula con el ITM en modo punto a punto (biblioteca itmlogic) cuando
  el enlace mide 1 km o más, y con el método de Bullington de generar_datos.py cuando mide menos, porque el ITM no es
  válido por debajo de 1 km.
- Tarea 3.3. Refractividad N0 de la Recomendación UIT-R P.453-14: la recomendación indica que, sin datos locales,
  Ns se obtiene de los mapas de N0 a nivel del mar de sus figuras 1 (febrero) y 2 (agosto) con la ecuación (12).
  Sobre Costa Rica (10° N, 84° O) esos mapas dan unas 360 y 370 unidades N; se usa el promedio, 365. Los mapas se
  trazaron con una escala de altura de 9,5 km, prácticamente la misma que usa el ITM para pasar de N0 a Ns (9,46 km).
- Tarea 3.5. Se etiquetan N_PARES pares de Llano Grande, sorteados entre los 595 244 del conjunto preliminar por
  muestreo estratificado proporcional: estrato de terreno del gateway (27) × tramo de distancia (8).
- Tarea 3.6. Se mide el tiempo por par del ITM en un solo núcleo, aunque el cálculo se reparta entre varios.

Cada par guarda el código de aviso del ITM (kwx) y qué condición lo disparó, para no ocultar los pares en los que el
modelo opera fuera de su rango recomendado. La versión 2 usa un adaptador local
verificado contra el núcleo ITM de SPLAT!; conserva el conjunto original.

Requiere haber ejecutado generar_datos.py. Todo se guarda en 10_etiquetas_itm_v2/. Uso:
    uv run --python .venv/bin/python RecopilaciónDeDatos/etiquetas_itm.py
"""
import argparse
import hashlib
import json
import math
import os
import platform
import time
from multiprocessing import Pool
from pathlib import Path

import itmlogic
import numpy as np
import pandas as pd
import rasterio
from itmlogic.preparatory_subroutines.qlrpfl import qlrpfl
from itmlogic.preparatory_subroutines.qlrps import qlrps
from itmlogic.statistics.avar import avar
from scipy.ndimage import map_coordinates
from itm_compatible import altitud_media_interior, qlrpfl as qlrpfl_compatible

AQUI = Path(__file__).resolve().parent
ETAPA = AQUI / "10_etiquetas_itm_v2"

# ── Parámetros de la Fase 3 (Tabla III del artículo) ──────────────────────────────────────────────
SEMILLA = 42
N_PARES = 100_000            # Presupuesto inicial; evaluar_tamano_itm.py estudia su suficiencia
D_MIN_ITM = 1000.0           # m; por debajo, Bullington
F_MHZ = 915.0
N0_FEBRERO, N0_AGOSTO = 360.0, 370.0     # UIT-R P.453-14, figuras 1 y 2, leídas sobre Costa Rica
N0 = (N0_FEBRERO + N0_AGOSTO) / 2        # 365 unidades N
EPS_R, SIGMA = 15.0, 0.005   # suelo promedio
POLARIZACION = 1             # vertical
CLIMA = 1                    # ecuatorial
CELDA = 10.0
N_CELDAS = 1000
CODIGOS_KWX = {0: "sin aviso", 1: "parámetros cerca del límite", 2: "valores sustituidos por defecto",
               3: "combinación de parámetros fuera de rango", 4: "parámetros fuera de rango"}

parametros = json.loads((AQUI / "00_entorno" / "parametros.json").read_text(encoding="utf-8"))
H_NODO = parametros["muestreo"]["altura_nodo_m"]
TRAMOS = np.array(parametros["muestreo"]["tramos_distancia_m"])
COLUMNAS_X = parametros["columnas_X"]
with rasterio.open(AQUI / "02_mde" / "datos" / "mde_llano_grande.tif") as src:
    MDE = src.read(1).astype(float)


def ruta(tipo, nombre):
    r = ETAPA / tipo / nombre
    r.parent.mkdir(parents=True, exist_ok=True)
    return r


def itm_p2p(perfil, paso, h_tx, h_rx, n0=N0, compatibilidad_splat=True):
    # Pérdida mediana del ITM punto a punto (50 % de tiempo, ubicaciones y situaciones), en dB, y el estado interno.
    prop = {}
    zsys = altitud_media_interior(perfil) if compatibilidad_splat else float(np.mean(perfil))
    prop["wn"], prop["gme"], prop["ens"], prop["zgnd"] = qlrps(F_MHZ, zsys, n0, POLARIZACION, EPS_R, SIGMA)
    prop["hg"] = [h_tx, h_rx]
    prop["klimx"] = 0; prop["mdvarx"] = 12; prop["lvar"] = 5; prop["klim"] = CLIMA; prop["mdvar"] = 12
    prop["kwx"] = 0
    prop["pfl"] = [len(perfil) - 1, paso] + list(perfil)
    prop = qlrpfl_compatible(prop) if compatibilidad_splat else qlrpfl(prop)
    libre = 32.45 + 20 * math.log10(F_MHZ) + 20 * math.log10(prop["dist"] / 1000)
    exceso, prop = avar(0.0, 0.0, 0.0, prop)
    return libre + exceso, prop


def perfil_par(fg, cg, fn, cn, dist):
    # Un punto cada 10 m como máximo, con interpolación bilineal sobre el MDE.
    k = max(int(dist // CELDA), 2) + 1
    u = np.linspace(0, 1, k)
    return map_coordinates(MDE, [fg + (fn - fg) * u, cg + (cn - cg) * u], order=1, mode="nearest"), dist / (k - 1)


def etiquetar(fila):
    fg, cg, fn, cn, dist, h_gw = fila
    t0 = time.perf_counter()
    perfil, paso = perfil_par(fg, cg, fn, cn, dist)
    perdida, p = itm_p2p(perfil, paso, float(h_gw), H_NODO)
    t = time.perf_counter() - t0
    # Condiciones que llevan al aviso 3 en lrprop.py de itmlogic (mismas que el ITM original).
    angulo = max(abs(p["the"][0]), abs(p["the"][1])) > 0.2
    horizonte = p["dl"][0] < 0.1 * p["dls"][0] or p["dl"][1] < 0.1 * p["dls"][1]
    desnivel = p["dist"] < p["dmin"]
    return (perdida, p["kwx"], p["ens"], math.degrees(max(abs(p["the"][0]), abs(p["the"][1]))),
            angulo, horizonte, desnivel, t)


def main():
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--procesos", type=int, default=min(12, os.cpu_count() or 1))
    args = parser.parse_args()
    if args.procesos < 1:
        parser.error("--procesos debe ser positivo")
    t_inicio = time.perf_counter()
    print(f"itmlogic {getattr(itmlogic, '__version__', '1.2')}, N0 = {N0:.0f} (UIT-R P.453-14, figs. 1 y 2)")

    # ── 3.3 Refractividad ─────────────────────────────────────────────────────────────────────────
    cotas = np.percentile(MDE, [0, 50, 100])
    refr = pd.DataFrame({"Elevación (m)": cotas,
                         "Ns con h0 = 9,5 km (P.453, ec. 12)": N0 * np.exp(-cotas / 9500),
                         "Ns que usa el ITM (h0 = 9,46 km)": N0 * np.exp(-cotas / 9460),
                         "Ns con N0 = 301 (valor anterior)": 301 * np.exp(-cotas / 9460)},
                        index=["mínima del MDE", "mediana del MDE", "máxima del MDE"])
    refr.to_csv(ruta("tablas", "refractividad_p453.csv"), float_format="%.1f", encoding="utf-8")
    print(refr.round(1).to_string())
    assert ((refr["Ns que usa el ITM (h0 = 9,46 km)"] >= 250) & (refr["Ns que usa el ITM (h0 = 9,46 km)"] <= 400)).all()

    # ── 3.5 Muestreo estratificado de los pares ───────────────────────────────────────────────────
    todo = pd.read_csv(AQUI / "07_conjuntos" / "datos" / "pares_llano_grande_completo.csv.gz")
    gws = pd.read_csv(AQUI / "05_muestreo" / "datos" / "gateways_llano_grande.csv").set_index("celda")
    todo["estrato_gw"] = gws.loc[todo["celda_gw"], "estrato"].to_numpy()
    todo["tramo"] = np.digitize(todo["dist_m"], TRAMOS) - 1
    estrato = todo["estrato_gw"] * 8 + todo["tramo"]
    tamanos = estrato.value_counts().sort_index()
    cuota = N_PARES * tamanos / tamanos.sum()
    n = np.floor(cuota).astype(int)
    faltan = N_PARES - n.sum()
    n[(cuota - n).sort_values(ascending=False).index[:faltan]] += 1   # mayores restos
    rng = np.random.default_rng(SEMILLA)
    elegidos = np.sort(np.concatenate([rng.choice(np.flatnonzero(estrato.to_numpy() == s), n[s], replace=False) for s in n.index]))
    d = todo.iloc[elegidos].reset_index().rename(columns={"index": "indice_original"})
    assert len(d) == N_PARES and d["indice_original"].is_unique
    print(f"Pares elegidos: {len(d):,} de {len(todo):,} ({len(n)} estratos de terreno × distancia)")

    # ── 3.1 y 3.2 Etiquetas ───────────────────────────────────────────────────────────────────────
    d["perdida_bullington_db"] = d["perdida_db"]
    usa_itm = (d["dist_m"] >= D_MIN_ITM).to_numpy()
    fg, cg = np.divmod(d["celda_gw"].to_numpy(), N_CELDAS)
    fn, cn = np.divmod(d["celda_nodo"].to_numpy(), N_CELDAS)
    tareas = list(zip(fg[usa_itm], cg[usa_itm], fn[usa_itm], cn[usa_itm], d["dist_m"].to_numpy(np.float64)[usa_itm],
                      d["h_ant_gw_m"].to_numpy(np.float64)[usa_itm]))
    nucleos = args.procesos
    print(f"ITM en {len(tareas):,} pares de 1 km o más, repartidos en {nucleos} procesos…")
    t0 = time.perf_counter()
    with Pool(nucleos) as pool:
        res = pool.map(etiquetar, tareas, chunksize=200)
    t_pared = time.perf_counter() - t0
    res = np.array(res, dtype=float)
    assert np.isfinite(res[:, 0]).all(), "El ITM produjo pérdidas no finitas"

    d["modelo"] = np.where(usa_itm, "itm", "bullington")
    d["perdida_itm_db"] = np.nan
    d.loc[usa_itm, "perdida_itm_db"] = res[:, 0]
    d["perdida_db"] = np.where(usa_itm, d["perdida_itm_db"], d["perdida_bullington_db"])
    for j, col in enumerate(("kwx", "ens", "angulo_horizonte_max_grados", "aviso_angulo", "aviso_horizonte", "aviso_desnivel"), start=1):
        d[col] = np.nan
        d.loc[usa_itm, col] = res[:, j]
    d["kwx"] = d["kwx"].fillna(-1).astype(int)          # −1: par etiquetado con Bullington
    for col in ("aviso_angulo", "aviso_horizonte", "aviso_desnivel"):
        d[col] = d[col].fillna(0).astype(bool)
    # Tiempo en un solo núcleo: 1000 pares en secuencia, sin otros procesos compitiendo (los procesos del Pool
    # comparten núcleos físicos y miden de más). Entradas en float64: en float32 el ITM cambia hasta varios dB.
    banco = np.random.default_rng(SEMILLA).choice(len(tareas), 1000, replace=False)
    t0 = time.perf_counter()
    for i in banco:
        etiquetar(tareas[i])
    ms_par = (time.perf_counter() - t0) / banco.size * 1e3
    ms_par_pool = res[:, 7].mean() * 1e3
    # ── Guardado ──────────────────────────────────────────────────────────────────────────────────
    X = d[COLUMNAS_X].to_numpy(np.float32)
    y = d["perdida_db"].to_numpy(np.float32)
    pliegue = d["pliegue"].to_numpy(np.int8)
    modelo = usa_itm.astype(np.int8)
    np.savez_compressed(ruta("datos", "pares_itm_llano_grande.npz"), X=X, y=y, columnas=np.array(COLUMNAS_X),
                        pliegue=pliegue, modelo_itm=modelo, kwx=d["kwx"].to_numpy(np.int8),
                        y_bullington=d["perdida_bullington_db"].to_numpy(np.float32),
                        celda_gw=d["celda_gw"].to_numpy(np.int32), celda_nodo=d["celda_nodo"].to_numpy(np.int32),
                        indice_original=d["indice_original"].to_numpy(np.int32))
    columnas_csv = (["indice_original"] + COLUMNAS_X + ["perdida_db", "modelo", "perdida_itm_db", "perdida_bullington_db",
                    "kwx", "aviso_angulo", "aviso_horizonte", "aviso_desnivel", "angulo_horizonte_max_grados", "ens",
                    "estrato_gw", "tramo", "pliegue", "celda_gw", "celda_nodo", "elev_gw_m", "elev_nodo_m"])
    d[columnas_csv].to_csv(ruta("datos", "pares_itm_llano_grande.csv.gz"), index=False, float_format="%.4f", compression="gzip")
    d[columnas_csv].sample(1000, random_state=SEMILLA).sort_index().to_csv(
        ruta("datos", "pares_itm_llano_grande_muestra.csv"), index=False, float_format="%.3f")
    huella = hashlib.sha256(X.tobytes() + y.tobytes() + pliegue.tobytes() + modelo.tobytes()).hexdigest()
    ruta("datos", "pares_itm_llano_grande.json").write_text(json.dumps({
        "zona": "Llano Grande", "semilla": SEMILLA, "n_pares": N_PARES, "muestreo": "estratificado proporcional, estrato del gateway × tramo de distancia",
        "modelo": f"ITM punto a punto (itmlogic) si d >= {D_MIN_ITM:.0f} m; Bullington (UIT-R P.526) si no",
        "frecuencia_mhz": F_MHZ, "n0": N0, "n0_fuente": "UIT-R P.453-14, figuras 1 (febrero, 360) y 2 (agosto, 370), promedio",
        "epsilon_r": EPS_R, "sigma_s_m": SIGMA, "polarizacion": "vertical", "clima": "ecuatorial",
        "variabilidad": "mediana: 50 % de tiempo, ubicaciones y situaciones", "altura_nodo_m": H_NODO,
        "perfil": "un punto cada 10 m como máximo, interpolación bilineal", "sha256": huella,
        "version_etiquetas": 2,
        "compatibilidad_splat": "índice receptor en qlrpfl y media interior del perfil como SPLAT! 1.4.2",
        "verificacion": "11_validacion_fase3/; contraste del núcleo ITM, no validación de campo",
        "justificacion_tamano": "presupuesto inicial; curva piloto propia en 11_validacion_fase3/ y FASE3.md",
        "pendiente": ["validez física de enlaces con aviso 3"],
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    # ── Tablas ────────────────────────────────────────────────────────────────────────────────────
    itm = d[usa_itm]
    con_aviso3 = itm["kwx"] >= 3
    resumen = pd.DataFrame({"valor": {
        "Pares etiquetados": len(d), "con ITM (d ≥ 1 km)": int(usa_itm.sum()), "con Bullington (d < 1 km)": int((~usa_itm).sum()),
        "Pares con línea de vista (%)": d["los"].mean() * 100,
        "Pérdida mediana (dB)": d["perdida_db"].median(),
        "Pérdida p5 / p95 (dB)": f"{d['perdida_db'].quantile(0.05):.1f} / {d['perdida_db'].quantile(0.95):.1f}",
        "ITM menos Bullington, mediana en d ≥ 1 km (dB)": (itm["perdida_itm_db"] - itm["perdida_bullington_db"]).median(),
        "Pares ITM con aviso kwx ≥ 3 (%)": con_aviso3.mean() * 100,
        "Tiempo ITM por par, un núcleo, 1000 pares en secuencia (ms)": ms_par,
        f"Tiempo ITM por par dentro de los {nucleos} procesos (ms)": ms_par_pool,
        f"Tiempo de pared del ITM con {nucleos} procesos (s)": t_pared,
        "Equipo": f"{platform.machine()}, {platform.system()}, {os.cpu_count()} núcleos lógicos; {nucleos} procesos",
    }})
    resumen.to_csv(ruta("tablas", "resumen_etiquetas.csv"), float_format="%.4f", encoding="utf-8")
    print(resumen.to_string())

    etiquetas = [f"{a:,.0f}–{b:,.0f} m" for a, b in zip(TRAMOS[:-1], TRAMOS[1:])]
    por_tramo = pd.DataFrame({
        "Pares": d.groupby("tramo").size(),
        "Modelo": d.groupby("tramo")["modelo"].first(),
        "Con línea de vista (%)": d.groupby("tramo")["los"].mean() * 100,
        "Pérdida mediana (dB)": d.groupby("tramo")["perdida_db"].median(),
        "Bullington, mediana (dB)": d.groupby("tramo")["perdida_bullington_db"].median(),
        "Avisos kwx ≥ 3 (%)": itm.groupby("tramo")["kwx"].apply(lambda k: (k >= 3).mean() * 100),
    }).rename(index=dict(enumerate(etiquetas)))
    por_tramo.to_csv(ruta("tablas", "perdida_por_tramo.csv"), float_format="%.2f", encoding="utf-8")
    print(por_tramo.round(1).to_string())

    avisos = pd.DataFrame({
        "Pares": itm["kwx"].value_counts().sort_index(),
        "Significado": pd.Series(CODIGOS_KWX)}).dropna().assign(**{"Pares (%)": lambda t: t["Pares"] / len(itm) * 100})
    avisos.index.name = "kwx"
    condiciones = pd.Series({
        "Ángulo de horizonte mayor de 0,2 rad (11,5°) en algún extremo": itm["aviso_angulo"].mean() * 100,
        "Horizonte a menos del 10 % del de terreno liso en algún extremo": itm["aviso_horizonte"].mean() * 100,
        "Distancia menor que el desnivel efectivo / 0,2": itm["aviso_desnivel"].mean() * 100,
    }, name="Pares ITM que la cumplen (%)")
    avisos.to_csv(ruta("tablas", "avisos_itm.csv"), float_format="%.2f", encoding="utf-8")
    condiciones.to_csv(ruta("tablas", "condiciones_aviso3.csv"), float_format="%.2f", encoding="utf-8")
    print(avisos.round(1).to_string()); print(condiciones.round(1).to_string())

    # Sensibilidad a N0: los mismos 300 pares ITM con 355, 365 y 375 unidades N.
    muestra = np.random.default_rng(SEMILLA).choice(len(tareas), 300, replace=False)
    sens = {}
    for n0 in (N0 - 10, N0, N0 + 10):
        sens[n0] = np.array([itm_p2p(*perfil_par(*tareas[i][:5]), float(tareas[i][5]), H_NODO, n0)[0] for i in muestra])
    sensibilidad = pd.DataFrame({f"N0 = {n0:.0f}": {"Diferencia mediana frente a N0 = 365 (dB)": np.median(v - sens[N0]),
                                                    "Diferencia absoluta p95 (dB)": np.percentile(np.abs(v - sens[N0]), 95)}
                                 for n0, v in sens.items() if n0 != N0})
    sensibilidad.to_csv(ruta("tablas", "sensibilidad_n0.csv"), float_format="%.3f", encoding="utf-8")
    print(sensibilidad.round(2).to_string())

    # ── Figura ────────────────────────────────────────────────────────────────────────────────────
    mpl.rcParams.update({"font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
                         "font.size": 8, "legend.fontsize": 7, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.titlelocation": "left", "axes.titlesize": 8})
    bordes = np.concatenate([np.geomspace(100, 1000, 12), np.geomspace(1000, 7000, 10)[1:]])   # 1 km es un borde
    centro = np.sqrt(bordes[:-1] * bordes[1:])
    k = np.digitize(d["dist_m"], bordes) - 1
    fig, axs = plt.subplots(2, 1, figsize=(3.5, 4.4), constrained_layout=True, height_ratios=[1.25, 1])
    ax = axs[0]
    for col, color, nombre in (("perdida_db", "#2a78d6", "Etiqueta (ITM desde 1 km)"), ("perdida_bullington_db", "#eb6834", "Bullington")):
        q = np.array([np.percentile(d[col][k == i], [25, 50, 75]) if (k == i).any() else [np.nan] * 3 for i in range(centro.size)])
        ax.fill_between(centro / 1000, q[:, 0], q[:, 2], color=color, alpha=0.18, lw=0)
        ax.plot(centro / 1000, q[:, 1], color=color, lw=1.6, label=nombre)
    dd = np.geomspace(100, 7000, 100)
    ax.plot(dd / 1000, 20 * np.log10(dd / 1000) + 20 * np.log10(F_MHZ) + 32.44, color="#52514e", lw=0.9, ls="--", label="Espacio libre")
    ax.axvline(1, color="#52514e", lw=0.7, ls=":")
    ax.text(1.05, 183, "1 km: Bullington → ITM", fontsize=6.5, color="#52514e", va="top")
    ax.set_xscale("log"); ax.set_xlim(0.1, 7); ax.set_ylim(60, 190)
    ax.set_xticks([0.1, 0.25, 0.5, 1, 2, 4, 7], ["0,1", "0,25", "0,5", "1", "2", "4", "7"])
    ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
    ax.set_xlabel("Distancia gateway–dispositivo (km)"); ax.set_ylabel("Pérdida de trayecto (dB)")
    ax.legend(loc="lower right", bbox_to_anchor=(1, 0.02)); ax.set_title("a) Mediana y rango intercuartílico")
    ax = axs[1]
    ax.hexbin(itm["perdida_bullington_db"], itm["perdida_itm_db"], gridsize=40, cmap="Blues", mincnt=1, bins="log", linewidths=0)
    lim = [100, 200]
    ax.plot(lim, lim, color="#52514e", lw=0.8, ls="--")
    ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")
    ax.set_xlabel("Bullington (dB)"); ax.set_ylabel("ITM (dB)")
    ax.set_title("b) Pares de 1 km o más")
    fig.savefig(ruta("figuras", "etiquetas_itm.png"), dpi=300)
    plt.close(fig)
    print(f"Listo en {(time.perf_counter() - t_inicio) / 60:.1f} min. SHA-256 {huella}")


if __name__ == "__main__":
    main()

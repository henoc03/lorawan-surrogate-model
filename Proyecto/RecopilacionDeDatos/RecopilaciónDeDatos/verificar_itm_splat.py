#!/usr/bin/env python3
"""Contrasta itmlogic con el núcleo ITM original de SPLAT! sobre perfiles idénticos.

No ejecuta la interfaz geográfica de SPLAT! ni valida contra mediciones de campo.
Requiere el itwom3.0.cpp de https://www.qsl.net/kd2bd/splat-1.4.2.tar.bz2.
Uso: uv run --no-project --python .venv/bin/python RecopilaciónDeDatos/verificar_itm_splat.py \
    --fuente-splat /ruta/splat-1.4.2/itwom3.0.cpp
"""
import argparse
import hashlib
import json
import platform
import subprocess
import tempfile
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

import etiquetas_itm as itm

AQUI = Path(__file__).resolve().parent
SHA_FUENTE = "7ba804bc69ce72e3cbd393d8ca4d0b3f93b4181acdfe0851a1c4704fbd003769"


def seleccionar(etiquetas, semilla, por_grupo=2):
    """Muestra por tramo y código de aviso, sin selección por error."""
    rng = np.random.default_rng(semilla)
    seleccion = []
    for a, b in zip([1000, 2000, 3000, 4000, 5000], [2000, 3000, 4000, 5000, 7001]):
        for kwx in (0, 3):
            candidatos = etiquetas.index[
                etiquetas.dist_m.ge(a) & etiquetas.dist_m.lt(b) & etiquetas.kwx.eq(kwx)
            ].to_numpy()
            if len(candidatos) < por_grupo:
                raise ValueError(f"Faltan enlaces para tramo {a}-{b}, kwx={kwx}")
            seleccion.extend(rng.choice(candidatos, por_grupo, replace=False).tolist())
    return etiquetas.loc[seleccion].copy()


def auditar_versiones(destino):
    """Comprueba integridad de v2 y cuantifica cambios sobre todos los pares."""
    a = np.load(AQUI / "10_etiquetas_itm/datos/pares_itm_llano_grande.npz")
    b = np.load(AQUI / "10_etiquetas_itm_v2/datos/pares_itm_llano_grande.npz")
    for clave in ("X", "pliegue", "celda_gw", "celda_nodo", "indice_original", "y_bullington", "modelo_itm"):
        if not np.array_equal(a[clave], b[clave]):
            raise ValueError(f"La versión 2 alteró {clave}, que debía conservarse")
    meta = json.loads((AQUI / "10_etiquetas_itm_v2/datos/pares_itm_llano_grande.json").read_text())
    huella = hashlib.sha256(b["X"].tobytes() + b["y"].tobytes()
                            + b["pliegue"].tobytes() + b["modelo_itm"].tobytes()).hexdigest()
    if huella != meta["sha256"] or not np.isfinite(b["y"]).all():
        raise ValueError("La integridad de las etiquetas v2 no es correcta")
    for clave in ("celda_gw", "celda_nodo"):
        cuadrante = (b[clave]//1000 >= 500)*2 + (b[clave]%1000 >= 500)
        if not np.array_equal(cuadrante, b["pliegue"]):
            raise ValueError(f"Extremos fuera de su cuadrante: {clave}")
    mascara = b["modelo_itm"] == 1
    delta = (b["y"][mascara] - a["y"][mascara]).astype(float)
    bullington_identico = np.array_equal(a["y"][~mascara], b["y"][~mascara])
    if not bullington_identico:
        raise ValueError("La corrección ITM alteró enlaces Bullington")
    auditoria = {"n_total": len(b["y"]), "n_itm": int(mascara.sum()),
                 "descriptores_y_muestreo_conservados": True, "bullington_identico": True,
                 "sha256_v2_correcto": True, "extremos_en_su_cuadrante": True,
                 "delta_itm_mae_db": float(np.abs(delta).mean()),
                 "delta_itm_abs_max_db": float(np.abs(delta).max()),
                 "delta_itm_abs_p95_db": float(np.percentile(np.abs(delta), 95)),
                 "cambios_mayores_0_1_db": int((np.abs(delta) > 0.1).sum()),
                 "cambios_mayores_1_db": int((np.abs(delta) > 1).sum()),
                 "avisos_cambiados": int((a["kwx"] != b["kwx"]).sum()),
                 "avisos_kwx3_v2": int((b["kwx"] == 3).sum())}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(auditoria, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fuente-splat", required=True, type=Path)
    parser.add_argument("--salida", type=Path, default=AQUI / "11_validacion_fase3/corregida_20")
    parser.add_argument("--datos-etiquetas", type=Path,
                        default=AQUI / "10_etiquetas_itm_v2/datos/pares_itm_llano_grande.csv.gz")
    parser.add_argument("--tolerancia-db", type=float, default=0.1)
    parser.add_argument("--por-grupo", type=int, default=2)
    parser.add_argument("--version", choices=["original", "corregida"], default="corregida")
    args = parser.parse_args()
    fuente = args.fuente_splat.resolve()
    sha = hashlib.sha256(fuente.read_bytes()).hexdigest()
    if sha != SHA_FUENTE:
        raise ValueError("La fuente no coincide con itwom3.0.cpp de SPLAT! 1.4.2")
    tabla = pd.read_csv(args.datos_etiquetas)
    if args.por_grupo < 1 or args.tolerancia_db <= 0:
        parser.error("--por-grupo y --tolerancia-db deben ser positivos")
    muestra = seleccionar(tabla, itm.SEMILLA, args.por_grupo)
    # Recuperar entradas previas al redondeo del CSV de etiquetas. Fueron las que
    # leyó etiquetas_itm.py al generar el conjunto original.
    originales = pd.read_csv(AQUI / "07_conjuntos/datos/pares_llano_grande_completo.csv.gz")
    entradas, filas, perfiles, pasos = [], [], [], []
    for _, fila in muestra.iterrows():
        original = originales.iloc[int(fila.indice_original)]
        fg, cg = divmod(int(original.celda_gw), itm.N_CELDAS)
        fn, cn = divmod(int(original.celda_nodo), itm.N_CELDAS)
        dist, altura = float(original.dist_m), float(original.h_ant_gw_m)
        perfil, paso = itm.perfil_par(fg, cg, fn, cn, dist)
        perdida, estado = itm.itm_p2p(perfil, paso, altura, itm.H_NODO,
                                    compatibilidad_splat=args.version == "corregida")
        cabecera = [len(perfil)-1, paso, altura, itm.H_NODO, itm.EPS_R, itm.SIGMA,
                    itm.N0, itm.F_MHZ, itm.CLIMA, itm.POLARIZACION]
        entradas.append(" ".join(format(float(x), ".17g") for x in [*cabecera, *perfil]))
        perfiles.append(perfil)
        pasos.append(paso)
        filas.append({"indice_original": int(fila.indice_original), "dist_m": dist,
                      "h_ant_gw_m": altura, "pliegue": int(fila.pliegue),
                      "los": int(fila.los), "kwx_guardado": int(fila.kwx),
                      "perdida_guardada_db": fila.perdida_db,
                      "itmlogic_db": perdida, "kwx_itmlogic": estado["kwx"]})
    with tempfile.TemporaryDirectory(prefix="lora-splat-") as temporal:
        ejecutable = Path(temporal) / "splat_itm"
        compilacion = ["c++", "-O2", "-std=c++11", str(AQUI / "splat_itm_driver.cpp"),
                       str(fuente), "-o", str(ejecutable)]
        subprocess.run(compilacion, check=True, capture_output=True, text=True)
        salida = subprocess.run([str(ejecutable)], input="\n".join(entradas)+"\n",
                                check=True, capture_output=True, text=True).stdout.splitlines()
    if len(salida) != len(filas):
        raise RuntimeError("El núcleo de SPLAT! no devolvió todos los enlaces")
    for fila, linea in zip(filas, salida):
        perdida, aviso = linea.split()
        fila.update(splat_itm_db=float(perdida), kwx_splat=int(aviso))
        fila["diferencia_db"] = fila["itmlogic_db"] - fila["splat_itm_db"]
        fila["error_reproduccion_db"] = fila["itmlogic_db"] - fila["perdida_guardada_db"]
    resultado = pd.DataFrame(filas)
    tablas, datos = args.salida / "tablas", args.salida / "datos"
    tablas.mkdir(parents=True, exist_ok=True)
    datos.mkdir(parents=True, exist_ok=True)
    resultado.to_csv(tablas / "comparacion_splat_itm.csv", index=False, float_format="%.9f")
    np.savez_compressed(datos / "perfiles_verificacion.npz",
                        **{f"perfil_{i}": p for i, p in enumerate(perfiles)}, pasos=pasos)
    diferencia = resultado.diferencia_db.to_numpy()
    resumen = {
        "alcance": "núcleo point_to_point_ITM de SPLAT! 1.4.2, no interfaz geográfica ni validación de campo",
        "fuente_url": "https://www.qsl.net/kd2bd/splat-1.4.2.tar.bz2",
        "sha256_itwom3.0_cpp": sha,
        "sha256_adaptador": hashlib.sha256((AQUI / "itm_compatible.py").read_bytes()).hexdigest(),
        "parametros": {"frecuencia_mhz": itm.F_MHZ, "N0": itm.N0, "epsilon_r": itm.EPS_R,
                       "sigma": itm.SIGMA, "clima": itm.CLIMA, "polarizacion": itm.POLARIZACION,
                       "h_nodo_m": itm.H_NODO, "porcentajes": "50/50/50"},
        "sha256_etiquetas_csv_gz": hashlib.sha256(args.datos_etiquetas.read_bytes()).hexdigest(),
        "sha256_mde": hashlib.sha256((AQUI / "02_mde/datos/mde_llano_grande.tif").read_bytes()).hexdigest(),
        "seleccion": f"{args.por_grupo} por cada tramo [1,2,3,4,5,7] km × kwx 0/3; semilla 42",
        "version_itmlogic": args.version,
        "n": len(resultado), "tolerancia_numerica_db": args.tolerancia_db,
        "mae_db": float(np.mean(np.abs(diferencia))),
        "max_abs_db": float(np.max(np.abs(diferencia))),
        "avisos_coinciden": int(resultado.kwx_itmlogic.eq(resultado.kwx_splat).sum()),
        "max_error_reproduccion_db": float(resultado.error_reproduccion_db.abs().max()),
        "pasa": bool(np.all(np.abs(diferencia) <= args.tolerancia_db)
                     and resultado.kwx_itmlogic.eq(resultado.kwx_splat).all()
                     and resultado.kwx_itmlogic.eq(resultado.kwx_guardado).all()
                     and resultado.error_reproduccion_db.abs().max() <= 0.001),
        "python": platform.python_version(),
        "versiones": {p: version(p) for p in ("numpy", "scipy", "pandas", "rasterio", "itmlogic")},
    }
    (datos / "resumen_verificacion.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    if args.version == "corregida":
        auditar_versiones(AQUI / "11_validacion_fase3/datos/auditoria_v1_v2.json")
    print(resultado.head(20).to_string(index=False))
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    if not resumen["pasa"]:
        raise SystemExit("No hay concordancia numérica: revisar antes de cerrar la tarea 3.4.")


if __name__ == "__main__":
    main()

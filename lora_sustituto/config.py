"""Constantes del proyecto: una sola fuente para los dos cuadernos (MachinelearningCRISP e InvestigacionAplicado).

Los parámetros de radio y de antenas son los de la Tabla III del artículo (documentos/LoRA.pdf): gateway entre 4 y
30 m (4 m como valor base), sensor a 1 m, 915 MHz, 14 dBm, 2 dBi en cada antena y 0 dB de pérdidas en cables."""
import os
from pathlib import Path

import numpy as np

# ── Rutas (todo relativo a la raíz del repositorio) ───────────────────────────────────────────────
RAIZ = Path(__file__).resolve().parents[1]
CRUDOS = RAIZ / "datos" / "crudos"
DATOS = RAIZ / "datos" / "procesados"
# Con LORA_RAPIDO=1 (prueba rápida de que el cuaderno CRISP corre), los modelos y resultados de calidad reducida
# van a rapido/, ignorada por git, para no sobrescribir los entregados. Los datos no cambian: son idénticos.
# Con LORA_CLUSTER=1 (ejecutar_cluster.sh), la búsqueda de la fase 3 es más amplia y sus salidas van a cluster/,
# para compararlas con las entregadas sin reemplazarlas.
CLUSTER = os.environ.get("LORA_CLUSTER") == "1"
_SALIDAS = RAIZ / "rapido" if os.environ.get("LORA_RAPIDO") == "1" else RAIZ / "cluster" if CLUSTER else RAIZ
MODELOS = _SALIDAS / "modelos"
RESULTADOS = _SALIDAS / "resultados"
RESULTADOS_CRISP = RESULTADOS / "crisp"
RESULTADOS_INVESTIGACION = RESULTADOS / "investigacion"
IMAGENES_ARTICULO = _SALIDAS / "articulo" / "images"

SEMILLA = 42
# Procesos paralelos como máximo: 6 en el equipo de 16 GB de RAM; en el clúster lo fija ejecutar_cluster.sh.
PROCESOS = int(os.environ.get("LORA_PROCESOS", 6))

# ── Grilla y zonas ────────────────────────────────────────────────────────────────────────────────
EPSG = 8908               # CRTM05
N = 1000                  # celdas por lado
CELDA = 10.0              # m
LADO = N * CELDA          # 10 km
MDE_LLANO_GRANDE = DATOS / "mde_llano_grande.tif"
MDE_LOS_SANTOS = DATOS / "mde_los_santos.tif"
ZONAS = {
    "llano_grande": dict(nombre="Llano Grande", papel="desarrollo", centro=(508882, 1098446), mde=MDE_LLANO_GRANDE),
    "los_santos": dict(nombre="Los Santos norte", papel="prueba externa", centro=(505750, 1076550), mde=MDE_LOS_SANTOS),
}
NOMBRE_CUADRANTE = ["NO", "NE", "SO", "SE"]
CAMPO_ENTRENAMIENTO = (503882.0, 1093446.0, 513882.0, 1103446.0)   # recuadro de Llano Grande (x0, y0, x1, y1)

# ── Muestreo de pares ─────────────────────────────────────────────────────────────────────────────
NODOS_POR_GATEWAY = 200
N_GATEWAYS = {"llano_grande": 3000, "los_santos": 1000}
TRAMOS_DIST = np.array([100, 250, 500, 1000, 2000, 3000, 4000, 5000, 7000.0])
ALTURAS_GW = np.array([4.0, 6, 12, 18, 24, 30])     # Tabla III: 4 m como valor base
H_NODO = 1.0                                         # Tabla III: sensor a 1 m
N_PARES_MODELADO = 100_000                           # subconjunto estratificado etiquetado con ITM (artículo, IV-D)

# ── Radio y perfil ────────────────────────────────────────────────────────────────────────────────
F_HZ = 915e6
LAMBDA = 299_792_458.0 / F_HZ
R_EFECTIVO = 4 / 3 * 6_371_000.0     # radio terrestre efectivo (m)
K_PERFIL = 1024                      # muestras por perfil
U = np.linspace(0, 1, K_PERFIL)
LOTE = 10_000

# ── Descriptores ──────────────────────────────────────────────────────────────────────────────────
COLUMNAS_X = ["dist_m", "desnivel_m", "h_ant_gw_m", "los", "despeje_fresnel_min", "h_obst_dom_m",
              "pos_obst_dom", "n_obstrucciones", "frac_obstruida", "rugosidad_m"]
COLUMNAS_BARATAS = COLUMNAS_X[:3]    # no requieren extraer el perfil del terreno

# ── Presupuesto de enlace (Tabla III) ─────────────────────────────────────────────────────────────
P_TX_DBM, G_TX_DBI, G_RX_DBI, L_CABLES_DB = 14.0, 2.0, 2.0, 0.0
SENSIBILIDAD_DBM = {7: -123.0, 8: -126.0, 9: -129.0, 10: -132.0, 11: -133.0, 12: -136.0}   # Tabla I (fabricante)
SF_ESCENARIOS = (7, 12)
MSEG_ESCENARIOS = (0.0, 5.0, 10.0)


def balance_db():
    """Potencia del nodo más ganancias menos pérdidas: 18 dB con la Tabla III."""
    return P_TX_DBM + G_TX_DBI + G_RX_DBI - L_CABLES_DB


def perdida_max_db(sf, mseg):
    """L_máx = 18 − S_SF − Mseg."""
    return balance_db() - SENSIBILIDAD_DBM[sf] - mseg


# ── Zona de búsqueda Ω de la investigación (IV-A y IV-C) ──────────────────────────────────────────
LIVING_LAB = (508882.0, 1098446.0)   # provisional: centro del recuadro de Llano Grande
CENTRO_LOS_SANTOS = (505750.0, 1076550.0)
LADO_OMEGA = 4500.0
PASO_SENSORES = 250.0
H_SENSOR = H_NODO
H_GW_BASE = 4.0
PASO_MALLA_EXHAUSTIVA = 100.0

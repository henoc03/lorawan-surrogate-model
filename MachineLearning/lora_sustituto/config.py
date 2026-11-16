"""Constantes del proyecto, extraídas sin cambios del cuaderno de las fases 1-2
(RecopilacionDeDatos/RecopilacionDatos_LlanoGrande.ipynb, celdas 3, 24, 28 y 35)."""
from pathlib import Path

import numpy as np

# Rutas
RAIZ = Path(__file__).resolve().parents[1]                     # .../MachineLearning
DATOS = RAIZ / "Fase1-2_RecopilacionDeDatos" / "datos" / "procesados"
MODELOS = RAIZ / "modelos"

SEMILLA = 42

# Grilla y zonas (celda 3)
EPSG = 8908               # CRTM05
N = 1000                  # celdas por lado
CELDA = 10.0              # m
LADO = N * CELDA          # 10 km
ZONAS = {
    "llano_grande": dict(nombre="Llano Grande", papel="desarrollo", centro=(508882, 1098446),
                         mde=DATOS / "mde_llano_grande_v2.tif"),
    "los_santos": dict(nombre="Los Santos norte", papel="prueba externa", centro=(505750, 1076550),
                       mde=DATOS / "mde_los_santos.tif"),
}
NOMBRE_CUADRANTE = ["NO", "NE", "SO", "SE"]

# Muestreo de pares (celda 24)
NODOS_POR_GATEWAY = 200
N_GATEWAYS = {"llano_grande": 3000, "los_santos": 1000}
TRAMOS_DIST = np.array([100, 250, 500, 1000, 2000, 3000, 4000, 5000, 7000.0])
ALTURAS_GW = np.array([6.0, 12, 18, 24, 30])
H_NODO = 1.5

# Radio y perfil (celda 28)
F_HZ = 915e6
LAMBDA = 299_792_458.0 / F_HZ
R_EFECTIVO = 4 / 3 * 6_371_000.0     # radio terrestre efectivo (m)
K_PERFIL = 1024                      # muestras por perfil
U = np.linspace(0, 1, K_PERFIL)
LOTE = 10_000

# Descriptores (celda 35)
COLUMNAS_X = ["dist_m", "desnivel_m", "h_ant_gw_m", "los", "despeje_fresnel_min", "h_obst_dom_m",
              "pos_obst_dom", "n_obstrucciones", "frac_obstruida", "rugosidad_m"]
COLUMNAS_BARATAS = COLUMNAS_X[:3]    # no requieren extraer el perfil del terreno

"""Parámetros de la investigación (Tabla III de LoRA.pdf) y rutas. La física se importa del módulo compartido
MachineLearning/lora_sustituto (decisión del equipo: un solo código de propagación para los dos cursos)."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]                         # .../Investigacion
REPO = RAIZ.parent
sys.path.insert(0, str(REPO / "MachineLearning"))                   # para `import lora_sustituto`

DATOS = RAIZ / "RecopilaciónDeDatos"
MDE_LLANO_GRANDE = DATOS / "02_mde" / "datos" / "mde_llano_grande.tif"
MDE_LOS_SANTOS = DATOS / "02_mde" / "datos" / "mde_los_santos.tif"
ZONA_JSON = DATOS / "09_escenarios_optimizacion" / "datos" / "zona_busqueda.json"
SENSORES_CSV = DATOS / "09_escenarios_optimizacion" / "datos" / "sensores.csv"
ETIQUETAS_V2 = DATOS / "10_etiquetas_itm_v2" / "datos" / "pares_itm_llano_grande.npz"
MODELOS = RAIZ / "modelos"
RESULTADOS = RAIZ / "resultados"
IMAGENES_ARTICULO = RAIZ / "tex" / "images"

SEMILLA = 42
EPSG = 8908                          # CRTM05
CELDA = 10.0                         # m

# Campo de entrenamiento: recuadro de Llano Grande de 10 × 10 km (cuadrantes de 5 km para la validación).
CAMPO_ENTRENAMIENTO = (503882.0, 1093446.0, 513882.0, 1103446.0)
LIVING_LAB = (508882.0, 1098446.0)   # provisional: centro del recuadro (zona_busqueda.json)
CENTRO_LOS_SANTOS = (505750.0, 1076550.0)

# Zona de búsqueda Ω y sensores (IV-A y IV-C)
LADO_OMEGA = 4500.0
PASO_SENSORES = 250.0
H_SENSOR = 1.0
H_GW_BASE = 4.0
ALTURAS_GW = (4.0, 6.0, 12.0, 18.0, 24.0, 30.0)

# Presupuesto de enlace (Tabla III): 14 dBm + 2 dBi + 2 dBi − 0 dB = 18 dB
P_TX_DBM, G_TX_DBI, G_RX_DBI, L_CABLES_DB = 14.0, 2.0, 2.0, 0.0
SENSIBILIDAD_DBM = {7: -123.0, 8: -126.0, 9: -129.0, 10: -132.0, 11: -133.0, 12: -136.0}   # Tabla I (fabricante)
SF_ESCENARIOS = (7, 12)
MSEG_ESCENARIOS = (0.0, 5.0, 10.0)

# Malla de referencia de la búsqueda exhaustiva (tarea 6.2)
PASO_MALLA_EXHAUSTIVA = 100.0

PROCESOS = 6                         # límite de procesos paralelos (memoria de 16 GB)


def balance_db():
    return P_TX_DBM + G_TX_DBI + G_RX_DBI - L_CABLES_DB


def perdida_max_db(sf, mseg):
    """L_máx = 18 − S_SF − Mseg."""
    return balance_db() - SENSIBILIDAD_DBM[sf] - mseg

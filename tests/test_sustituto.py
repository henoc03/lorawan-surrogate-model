"""Regla de elección del sustituto. Correr con `python tests/test_sustituto.py` (o con pytest)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lora_sustituto.modelos import elegir_sustituto


def test_elegir_sustituto():
    resumen = pd.DataFrame({"Descriptores": ["12 completos"] * 4 + ["3 baratos"],
                            "Familia": ["HGB", "Red neuronal", "Random Forest", "Log-distancia", "HGB"],
                            "RMSE CV (dB)": [2.7, 2.8, 2.6, 20.0, 19.9],
                            "Modelo": ["base_12_hgb.joblib", "base_12_red_neuronal.joblib", "(no guardado: 70 MB)",
                                       "base_12_log-distancia.joblib", "base_3_hgb.joblib"]})
    tiempos = pd.DataFrame({"Método": ["HGB", "Red neuronal", "Random Forest", "Log-distancia", "HGB"],
                            "Descriptores": ["12 completos"] * 4 + ["3 baratos"],
                            "µs por par": [134.0, 99.0, 50.0, 0.04, 6.0]})
    # El más rápido de los que cumplen y están guardados (el Random Forest no se guardó).
    assert elegir_sustituto(resumen, tiempos, 3.0)["Familia"] == "Red neuronal"
    # Si ninguno cumple, el de menor RMSE entre los guardados de 12 descriptores.
    assert elegir_sustituto(resumen, tiempos, 2.0)["Familia"] == "HGB"


if __name__ == "__main__":
    test_elegir_sustituto()
    print("ok")

"""Grilla de Ω y Evaluador sobre el MDE de Llano Grande. Correr con `python tests/test_zona.py` (o con pytest)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lora_sustituto import config as C
from lora_sustituto.cobertura import Evaluador
from lora_sustituto.itm import DIST_MIN_M
from lora_sustituto.zona import Mde, zona


def test_zona_y_evaluador():
    mde = Mde(C.MDE_LLANO_GRANDE)
    z = zona(mde, centro=C.LIVING_LAB)
    # Ω empieza en una celda del MDE y cada sensor está dentro de Ω, en el centro de su celda.
    assert np.allclose(mde.xy(z.f0, z.c0), (z.x0 + C.CELDA / 2, z.y1 - C.CELDA / 2))
    assert ((z.sensor_f >= z.f0) & (z.sensor_f < z.f0 + z.n) & (z.sensor_c >= z.c0) & (z.sensor_c < z.c0 + z.n)).all()
    assert np.allclose(np.column_stack(mde.xy(z.sensor_f, z.sensor_c)), np.column_stack([z.sensor_x, z.sensor_y]))

    # Bajo 1 km el sustituto no se usa: esos enlaces llevan el modelo físico base (Bullington) aunque el modelo prediga
    # otra cosa. El gateway queda a 50 m de un sensor.
    f, c = z.sensor_f[0] + 5, z.sensor_c[0]
    ev = Evaluador(z, "sustituto", SimpleNamespace(predict=lambda X: np.full(len(X), 999.0)))
    L = ev.perdidas(f, c)[0]
    cerca = np.hypot(z.sensor_f - f, z.sensor_c - c) * C.CELDA < DIST_MIN_M
    assert cerca.any() and (~cerca).any() and L[cerca].max() < 200 and (L[~cerca] == 999).all()

    # La caché devuelve lo mismo sin recalcular.
    enlaces = ev.enlaces
    assert np.array_equal(ev.perdidas([f, f], [c, c])[1], L) and ev.enlaces == enlaces


if __name__ == "__main__":
    test_zona_y_evaluador()
    print("ok")

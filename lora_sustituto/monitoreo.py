"""Detección de entradas fuera de distribución y auditoría por re-simulación (fase 6, propuesta §4.6)."""
import numpy as np


class DetectorOOD:
    """Marca un par como fuera de distribución si su distancia de Mahalanobis a los descriptores de entrenamiento
    supera el percentil `q` de la de entrenamiento, o si algún descriptor cae fuera del rango [p0,5, p99,5]."""

    def __init__(self, q=99.0):
        self.q = q

    def fit(self, X):
        X = np.asarray(X, np.float64)
        self.mu = X.mean(0)
        self.inv = np.linalg.pinv(np.cov(X, rowvar=False))
        self.umbral = np.percentile(self._d2(X), self.q)
        self.lo, self.hi = np.percentile(X, [0.5, 99.5], axis=0)
        return self

    def _d2(self, X):
        D = np.asarray(X, np.float64) - self.mu
        return np.einsum("ij,jk,ik->i", D, self.inv, D)

    def puntuar(self, X):
        """Devuelve (marcado por Mahalanobis, marcado por rango, fracción de descriptores fuera de rango)."""
        X = np.asarray(X, np.float64)
        fuera = (X < self.lo) | (X > self.hi)
        return self._d2(X) > self.umbral, fuera.any(1), fuera.mean(0)


def auditar(modelo, X, y_simulador, umbral_rmse_db, rng, n=2000):
    """Toma una muestra de pares, compara la predicción con el simulador y dice si el error sigue en el umbral."""
    idx = rng.choice(len(X), min(n, len(X)), replace=False)
    err = modelo.predict(X[idx]) - y_simulador[idx]
    rmse = float(np.sqrt(np.mean(err ** 2)))
    return {"pares auditados": idx.size, "RMSE (dB)": rmse, "Sesgo (dB)": float(err.mean()),
            "Dentro del umbral": rmse <= umbral_rmse_db}

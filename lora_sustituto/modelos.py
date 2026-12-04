"""Las cuatro familias comparadas (propuesta, objetivo específico 3) y sus espacios de búsqueda aleatoria.

Toda transformación (escalado, polinomio) vive dentro del modelo y se ajusta solo con los datos de `fit`, de modo
que en la validación por cuadrantes nunca ve el cuadrante de validación (decisión del cuaderno, §2.8)."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

from .config import PROCESOS, SEMILLA


def _loguni(rng, a, b):
    return float(np.exp(rng.uniform(np.log(a), np.log(b))))


class LogDist:
    """Línea base log-distancia: y = a + b·log10(d). Usa solo la primera columna (dist_m)."""

    def __init__(self, c=None):
        self.c = c

    def fit(self, X, y):
        A = np.column_stack([np.ones(len(X)), np.log10(X[:, 0])])
        self.coef_ = np.linalg.lstsq(A, y, rcond=None)[0]
        return self

    def predict(self, X):
        return self.coef_[0] + self.coef_[1] * np.log10(X[:, 0])


def hacer_ridge(c):
    return make_pipeline(StandardScaler(), PolynomialFeatures(c["grado"]), StandardScaler(), Ridge(alpha=c["alpha"]))


def hacer_hgb(c):
    # Parada temprana con un 10 % interno del entrenamiento: nunca toca el cuadrante de validación.
    return HistGradientBoostingRegressor(random_state=SEMILLA, early_stopping=True, validation_fraction=0.1,
                                         n_iter_no_change=30, **c)


class MLPTorch:
    """Perceptrón multicapa en PyTorch (GPU si hay CUDA). Escala X e y con los datos de `fit`."""

    def __init__(self, c):
        self.c = c

    def _red(self, n_in):
        import torch
        capas, ent = [], n_in
        for _ in range(self.c["capas"]):
            capas += [torch.nn.Linear(ent, self.c["ancho"]), torch.nn.SiLU()]; ent = self.c["ancho"]
        return torch.nn.Sequential(*capas, torch.nn.Linear(ent, 1))

    def fit(self, X, y):
        import torch
        torch.manual_seed(SEMILLA)
        c = self.c
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.sc = StandardScaler().fit(X)
        self.mu, self.sd = float(np.mean(y)), float(np.std(y))
        Xt = torch.tensor(self.sc.transform(X), dtype=torch.float32, device=self.dev)
        yt = torch.tensor((np.asarray(y) - self.mu) / self.sd, dtype=torch.float32, device=self.dev)[:, None]
        self.n_in = X.shape[1]
        self.net = self._red(self.n_in).to(self.dev)
        opt = torch.optim.AdamW(self.net.parameters(), lr=c["lr"], weight_decay=c["weight_decay"],
                                fused=self.dev == "cuda")
        por_epoca = (len(Xt) + c["lote"] - 1) // c["lote"]
        sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=c["lr"], total_steps=c["epocas"] * por_epoca)
        self.net.train()
        for _ in range(c["epocas"]):
            perm = torch.randperm(len(Xt), device=self.dev)
            for k in range(0, len(Xt), c["lote"]):
                b = perm[k:k + c["lote"]]
                loss = torch.nn.functional.mse_loss(self.net(Xt[b]), yt[b])
                opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sch.step()
        return self

    def predict(self, X):
        import torch
        self.net.eval()
        with torch.no_grad():
            Xt = torch.tensor(self.sc.transform(X), dtype=torch.float32, device=self.dev)
            return np.concatenate([self.net(Xt[k:k + 65536]).cpu().numpy().ravel()
                                   for k in range(0, len(Xt), 65536)]) * self.sd + self.mu

    # Para guardar con joblib: los pesos viajan en CPU y se reconstruye la red al cargar.
    def __getstate__(self):
        estado = {k: v for k, v in self.__dict__.items() if k not in ("net", "dev")}
        if "net" in self.__dict__:
            estado["pesos"] = {k: v.detach().cpu() for k, v in self.net.state_dict().items()}
        return estado

    def __setstate__(self, estado):
        import torch
        pesos = estado.pop("pesos", None)
        self.__dict__.update(estado)
        if pesos is not None:
            self.dev = "cuda" if torch.cuda.is_available() else "cpu"
            self.net = self._red(self.n_in)
            self.net.load_state_dict(pesos)
            self.net.to(self.dev)


def hacer_knn(c):
    """k vecinos más cercanos, la línea base del artículo; el escalado es parte del modelo."""
    return make_pipeline(StandardScaler(), KNeighborsRegressor(c["k"], weights="distance", n_jobs=PROCESOS))


def hacer_rf(c):
    return RandomForestRegressor(150, min_samples_leaf=c["hoja_min"], max_features=c["max_features"],
                                 n_jobs=PROCESOS, random_state=SEMILLA)


def elegir_sustituto(resumen, tiempos, umbral_db):
    """El sustituto de las fases 4 a 6 y de la investigación: entre los modelos guardados de 12 descriptores con RMSE por
    cuadrantes ≤ `umbral_db`, el más rápido (µs por par en un núcleo); si ninguno cumple, el de menor RMSE.
    `resumen` y `tiempos` son las tablas `fase3_resumen.csv` y `fase3_tiempos.csv`."""
    t = resumen.merge(tiempos, left_on=["Descriptores", "Familia"], right_on=["Descriptores", "Método"])
    t = t[(t["Descriptores"] == "12 completos") & t["Modelo"].str.endswith(".joblib")]
    ok = t[t["RMSE CV (dB)"] <= umbral_db]
    return (ok.sort_values("µs por par") if len(ok) else t.sort_values("RMSE CV (dB)")).iloc[0]


# Cada familia se busca por muestreo aleatorio (`muestra`, `n_conf` configuraciones) o, si su espacio es una
# rejilla pequeña, recorriendo todas sus configuraciones (`rejilla`).
FAMILIAS = {
    "Log-distancia": dict(
        hacer=LogDist, muestra=lambda rng: {}, n_conf=1),
    "Ridge polinómica": dict(
        hacer=hacer_ridge, n_conf=8,
        muestra=lambda rng: {"grado": int(rng.choice([1, 2, 3])), "alpha": _loguni(rng, 1e-2, 1e3)}),
    "k-NN": dict(
        hacer=hacer_knn, rejilla=[{"k": k} for k in (5, 10, 20, 40)]),
    "Random Forest": dict(
        hacer=hacer_rf, rejilla=[{"hoja_min": h, "max_features": mf} for h in (5, 20) for mf in (0.5, 1.0)]),
    "HGB": dict(
        hacer=hacer_hgb, n_conf=12,
        muestra=lambda rng: {"learning_rate": _loguni(rng, 0.02, 0.3), "max_leaf_nodes": int(rng.integers(15, 256)),
                             "min_samples_leaf": int(round(_loguni(rng, 5, 500))),
                             "l2_regularization": _loguni(rng, 1e-4, 10.0),
                             "max_features": float(rng.uniform(0.5, 1.0)), "max_iter": 1500}),
    "Red neuronal": dict(
        hacer=MLPTorch, n_conf=10,
        muestra=lambda rng: {"capas": int(rng.integers(2, 6)), "ancho": int(rng.choice([64, 128, 256, 512])),
                             "lr": _loguni(rng, 3e-4, 5e-3), "weight_decay": _loguni(rng, 1e-6, 1e-3),
                             "lote": int(rng.choice([2048, 4096, 8192])), "epocas": int(rng.choice([20, 40, 60]))}),
}

"""Simulador físico (espacio libre + difracción de Bullington, UIT-R P.526) y descriptores del trayecto.
Única copia de `J` y `simular`: el cuaderno CRISP los importa de aquí (sección 2.7)."""
import numpy as np

from .config import COLUMNAS_X, H_NODO, LAMBDA, LOTE, PROCESOS, R_EFECTIVO, U
from .terreno import perfiles


def J(nu):
    # Pérdida por difracción en un filo de cuchillo (UIT-R P.526), en dB.
    nu = np.asarray(nu, dtype=float)
    return np.where(nu > -0.78, 6.9 + 20 * np.log10(np.sqrt((nu - 0.1) ** 2 + 1) + nu - 0.1), 0.0)


def simular(perfil, d, z_tx, z_rx):
    # perfil: (n, K) cotas del terreno de gateway a nodo; d: (n,) distancia horizontal en m;
    # z_tx, z_rx: (n,) cota absoluta de cada antena. Devuelve descriptores y pérdidas en dB.
    u = U[1:-1]
    d1 = d[:, None] * u
    d2 = d[:, None] - d1
    h = perfil[:, 1:-1] + d1 * d2 / (2 * R_EFECTIVO)          # terreno + curvatura terrestre
    recta = z_tx[:, None] + (z_rx - z_tx)[:, None] * u
    despeje = recta - h
    r1 = np.sqrt(LAMBDA * d1 * d2 / d[:, None])               # radio de la primera zona de Fresnel
    nu = -np.sqrt(2) * despeje / r1

    # Bullington: pendientes de horizonte desde cada antena y filo equivalente en su intersección.
    s_tx = ((h - z_tx[:, None]) / d1).max(1)
    s_rx = ((h - z_rx[:, None]) / d2).max(1)
    los = s_tx < (z_rx - z_tx) / d
    with np.errstate(invalid="ignore", divide="ignore"):
        d_eq = (z_rx - z_tx + s_rx * d) / (s_tx + s_rx)
        nu_eq = (z_tx + s_tx * d_eq - (z_tx * (d - d_eq) + z_rx * d_eq) / d) * np.sqrt(2 * d / (LAMBDA * d_eq * (d - d_eq)))
    nu_max = nu.max(1)
    l_filo = J(np.where(los | ~np.isfinite(nu_eq), nu_max, nu_eq))
    l_dif = l_filo + (1 - np.exp(-l_filo / 6)) * (10 + 0.02 * d / 1000)
    l_libre = 20 * np.log10(4 * np.pi * np.hypot(d, z_rx - z_tx) / LAMBDA)

    j = nu.argmax(1)
    filas = np.arange(d.size)
    obstruido = despeje < 0
    cuerda = perfil[:, [0]] + (perfil[:, [-1]] - perfil[:, [0]]) * U
    return {
        "los": los.astype(np.int8),
        "despeje_fresnel_min": (despeje / r1).min(1),
        "h_obst_dom_m": -despeje[filas, j],
        "pos_obst_dom": u[j],
        "n_obstrucciones": (obstruido[:, 1:] & ~obstruido[:, :-1]).sum(1) + obstruido[:, 0],
        "frac_obstruida": obstruido.mean(1),
        "rugosidad_m": (perfil - cuerda).std(1),
        # Pendientes de horizonte de cada antena (las de Bullington): con etiqueta ITM bajan el RMSE de HGB de 3,18 a 2,73 dB.
        "angulo_hzn_gw": s_tx,
        "angulo_hzn_nodo": s_rx,
        "perdida_libre_db": l_libre,
        "perdida_filo_db": l_filo,
        "perdida_difraccion_db": l_dif,
        "perdida_db": l_libre + l_dif,
    }


def simular_pares(mde, p, lote=LOTE, h_nodo=H_NODO):
    """Simula todos los pares `p` (objeto con f_gw, c_gw, f_nodo, c_nodo, h_gw, dist) sobre `mde`, por lotes.
    Añade a `p` las cotas z_gw y z_nodo y devuelve el diccionario de salidas de `simular` concatenado."""
    p.z_gw, p.z_nodo = mde[p.f_gw, p.c_gw], mde[p.f_nodo, p.c_nodo]
    lotes = []
    for i in range(0, p.gw.size, lote):
        s = slice(i, i + lote)
        perfil = perfiles(mde, p.f_gw[s], p.c_gw[s], p.f_nodo[s], p.c_nodo[s])
        lotes.append(simular(perfil, p.dist[s], p.z_gw[s] + p.h_gw[s], p.z_nodo[s] + h_nodo))
    sim = {k: np.concatenate([l[k] for l in lotes]) for k in lotes[0]}
    assert all(np.isfinite(v).all() for v in sim.values()), "El simulador produjo valores no finitos"
    return sim


_MDE = None


def _iniciar(mde):
    global _MDE
    _MDE = mde


def _trabajar(args):
    from types import SimpleNamespace
    f_gw, c_gw, f_nodo, c_nodo, dist, h_gw, h_nodo = args
    p = SimpleNamespace(gw=f_gw, f_gw=f_gw, c_gw=c_gw, f_nodo=f_nodo, c_nodo=c_nodo, dist=dist, h_gw=h_gw)
    sim = simular_pares(_MDE, p, lote=2500, h_nodo=h_nodo)   # ~250 MB por proceso; con 10 000 serían ~1 GB cada uno
    return {**sim, "z_gw": p.z_gw, "z_nodo": p.z_nodo}


def simular_pares_paralelo(mde, p, procesos=PROCESOS, trozo=20_000, h_nodo=H_NODO):
    """Igual que `simular_pares`, repartido en procesos (para matrices de cobertura de millones de pares).
    Añade z_gw y z_nodo a `p` y devuelve el diccionario de salidas."""
    from concurrent.futures import ProcessPoolExecutor
    tareas = [(p.f_gw[s], p.c_gw[s], p.f_nodo[s], p.c_nodo[s], p.dist[s], p.h_gw[s], h_nodo)
              for s in (slice(i, i + trozo) for i in range(0, p.dist.size, trozo))]
    with ProcessPoolExecutor(procesos, initializer=_iniciar, initargs=(mde,)) as ex:
        res = list(ex.map(_trabajar, tareas))
    sim = {k: np.concatenate([r[k] for r in res]) for k in res[0]}
    p.z_gw, p.z_nodo = sim.pop("z_gw"), sim.pop("z_nodo")
    return sim


def construir_X(p, sim):
    """Matriz de descriptores en el orden de COLUMNAS_X (float32, igual que el cuaderno)."""
    cols = {"dist_m": p.dist, "desnivel_m": p.z_nodo - p.z_gw, "h_ant_gw_m": p.h_gw,
            **{k: sim[k] for k in COLUMNAS_X[3:]}}
    return np.column_stack([np.asarray(cols[c], np.float64) for c in COLUMNAS_X]).astype(np.float32)

"""Algoritmo genético para ubicar N gateways y líneas base de comparación (fase 5).

La aptitud de una solución es la fracción de nodos cubiertos según una matriz booleana candidato × nodo
(`cobertura.matriz`). El modelo sustituto entra al construir esa matriz; el algoritmo solo la consulta."""
import numpy as np
from sklearn.cluster import KMeans


def _aptitud(M, poblacion):
    return M[poblacion].any(1).mean(1)          # (P, N, nodos) -> (P,)


def genetico(M, n_gw, rng, poblacion=60, generaciones=150, p_mut=0.2, torneo=3, elite=2, vecinos=None):
    """Devuelve (mejor selección, su aptitud, historia de la mejor aptitud por generación).

    - Genoma: `n_gw` índices distintos de candidatos.
    - Cruce: se toma `n_gw` índices al azar de la unión de los dos padres.
    - Mutación: cada gen se cambia con probabilidad `p_mut` por un vecino geográfico del candidato
      (si se da `vecinos`, matriz candidato × k) o por un candidato al azar.
    """
    n_cand = M.shape[0]
    pob = np.array([rng.choice(n_cand, n_gw, replace=False) for _ in range(poblacion)])
    apt = _aptitud(M, pob)
    historia = [apt.max()]
    for _ in range(generaciones):
        orden = np.argsort(-apt)
        nueva = [pob[i].copy() for i in orden[:elite]]
        while len(nueva) < poblacion:
            padres = []
            for _ in range(2):
                rivales = rng.choice(poblacion, torneo, replace=False)
                padres.append(pob[rivales[np.argmax(apt[rivales])]])
            union = np.union1d(*padres)
            hijo = rng.choice(union, n_gw, replace=False) if union.size >= n_gw else \
                np.concatenate([union, rng.choice(np.setdiff1d(np.arange(n_cand), union), n_gw - union.size, replace=False)])
            for g in np.flatnonzero(rng.random(n_gw) < p_mut):
                nuevo = rng.choice(vecinos[hijo[g]]) if vecinos is not None and rng.random() < 0.7 else rng.integers(n_cand)
                if nuevo not in hijo:
                    hijo[g] = nuevo
            nueva.append(hijo)
        pob = np.array(nueva)
        apt = _aptitud(M, pob)
        historia.append(apt.max())
    mejor = pob[int(np.argmax(apt))].copy()
    if vecinos is not None:
        mejor = refinar(M, mejor, vecinos)
    apt_final = float(M[mejor].any(0).mean())
    historia.append(apt_final)
    return np.sort(mejor), apt_final, np.array(historia)


def refinar(M, sel, vecinos):
    """Búsqueda local al final del genético: cambia cada gateway por un vecino geográfico mientras mejore."""
    sel = sel.copy()
    actual = M[sel].any(0).mean()
    mejoro = True
    while mejoro:
        mejoro = False
        for g in range(sel.size):
            resto = M[np.delete(sel, g)].any(0)
            for v in vecinos[sel[g]]:
                if v in sel:
                    continue
                a = (resto | M[v]).mean()
                if a > actual:
                    sel[g], actual, mejoro = v, a, True
                    resto = M[np.delete(sel, g)].any(0)
    return sel


def vecinos_geograficos(f_cand, c_cand, k=8):
    d = np.hypot(f_cand[:, None] - f_cand[None, :], c_cand[:, None] - c_cand[None, :])
    return np.argsort(d, 1)[:, 1:k + 1]


def _mas_cercano(f_cand, c_cand, f, c):
    return int(np.argmin(np.hypot(f_cand - f, c_cand - c)))


def reticula_regular(f_cand, c_cand, n_gw, lado):
    """N puntos repartidos en una retícula lo más cuadrada posible, cada uno llevado al candidato más cercano."""
    ny = int(np.floor(np.sqrt(n_gw))); nx = int(np.ceil(n_gw / ny))
    pts = [((iy + 0.5) * lado / ny, (ix + 0.5) * lado / nx) for iy in range(ny) for ix in range(nx)][:n_gw]
    return np.unique([_mas_cercano(f_cand, c_cand, f, c) for f, c in pts])


def kmeans_nodos(f_cand, c_cand, f_nodo, c_nodo, n_gw, semilla):
    """Agrupamiento de los nodos (Correia et al.): un gateway en el candidato más cercano a cada centroide."""
    km = KMeans(n_gw, n_init=10, random_state=semilla).fit(np.column_stack([f_nodo, c_nodo]))
    return np.unique([_mas_cercano(f_cand, c_cand, f, c) for f, c in km.cluster_centers_])


def cumbres(f_cand, c_cand, elev_cand, n_gw, sep_celdas):
    """Heurística manual: los candidatos más altos, con una separación mínima entre ellos."""
    elegidos = []
    for i in np.argsort(-elev_cand):
        if all(np.hypot(f_cand[i] - f_cand[j], c_cand[i] - c_cand[j]) >= sep_celdas for j in elegidos):
            elegidos.append(i)
        if len(elegidos) == n_gw:
            break
    return np.array(elegidos)


def voraz(M, n_gw):
    """Cobertura máxima voraz: en cada paso añade el candidato que más nodos nuevos cubre (referencia)."""
    cubiertos = np.zeros(M.shape[1], bool); sel = []
    for _ in range(n_gw):
        ganancia = (M & ~cubiertos).sum(1)
        i = int(np.argmax(ganancia)); sel.append(i); cubiertos |= M[i]
    return np.array(sel)

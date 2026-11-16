# Prueba de tiempo y validez de Longley-Rice (ITM) con itmlogic sobre los pares del cuaderno de Henoc.
# Uso: python prueba_itm.py <carpeta datos/procesados> <numero de pares>
# Requiere: pip install itmlogic rasterio scipy numpy
# Parametros ITM usados aqui: N0 = 301 (valor de referencia, CAMBIAR por el de UIT-R P.453), suelo promedio (eps 15, sigma 0.005),
# polarizacion vertical, clima ecuatorial (klim=1), mediana en tiempo/ubicacion/situacion.
import sys, time, math
import numpy as np, rasterio
from scipy.ndimage import map_coordinates
from itmlogic.preparatory_subroutines.qlrps import qlrps
from itmlogic.preparatory_subroutines.qlrpfl import qlrpfl
from itmlogic.statistics.avar import avar

datos = sys.argv[1]
mde = rasterio.open(f"{datos}/mde_llano_grande_v2.tif").read(1).astype(float)
d = np.load(f"{datos}/pares_llano_grande.npz")
N = 1000; CELDA = 10.0
cols = list(d["columnas"])
X, y = d["X"], d["y"]
rng = np.random.default_rng(0)
idx = rng.choice(len(y), int(sys.argv[2]), replace=False)

def itm_p2p(perfil, paso, h_tx, h_rx, fmhz=915.0):
    prop = {}
    zsys = float(np.mean(perfil))
    prop["wn"], prop["gme"], prop["ens"], prop["zgnd"] = qlrps(fmhz, zsys, 301.0, 1, 15.0, 0.005)
    prop["hg"] = [h_tx, h_rx]
    prop["klimx"] = 0; prop["mdvarx"] = 12; prop["lvar"] = 5; prop["klim"] = 1; prop["mdvar"] = 12
    prop["kwx"] = 0
    npts = len(perfil) - 1
    prop["pfl"] = [npts, paso] + list(perfil)
    prop = qlrpfl(prop)
    fs = 32.45 + 20 * math.log10(fmhz) + 20 * math.log10(prop["dist"] / 1000)
    a, prop = avar(0.0, 0.0, 0.0, prop)   # mediana en tiempo, ubicación y situación
    return fs + a, prop["kwx"]

h_gw = X[:, cols.index("h_ant_gw_m")]
dist = X[:, cols.index("dist_m")]
cgw, cnodo = d["celda_gw"], d["celda_nodo"]
res, avisos = [], []
t0 = time.perf_counter()
for i in idx:
    fg, cg = divmod(int(cgw[i]), N); fn, cn = divmod(int(cnodo[i]), N)
    k = max(int(dist[i] // CELDA), 2) + 1           # un punto cada ~10 m
    u = np.linspace(0, 1, k)
    perfil = map_coordinates(mde, [fg + (fn - fg) * u, cg + (cn - cg) * u], order=1)
    l, kw = itm_p2p(perfil, dist[i] / (k - 1), float(h_gw[i]), 1.5)
    res.append(l); avisos.append(kw)
t = time.perf_counter() - t0
res = np.array(res); yb = y[idx]
print(f"ITM (itmlogic) en {len(idx)} pares: {t:.2f} s -> {t/len(idx)*1e3:.2f} ms por par")
print(f"Bullington del cuaderno: 34 us por par -> ITM es ~{t/len(idx)/34e-6:,.0f} veces mas lento")
print(f"Perdida ITM: mediana {np.median(res):.1f} dB | Bullington: mediana {np.median(yb):.1f} dB")
print(f"Diferencia ITM - Bullington: media {np.mean(res-yb):+.1f} dB, RMSE {np.sqrt(np.mean((res-yb)**2)):.1f} dB")
print("Codigos de aviso ITM (kwx):", dict(zip(*np.unique(avisos, return_counts=True))))
avisos = np.array(avisos); dd = dist[idx]
zg = d["elev_gw_m"][idx]
print("kwx=4 con distancia < 1 km:", int(((avisos==4)&(dd<1000)).sum()), "| kwx=4 con distancia >= 1 km:", int(((avisos==4)&(dd>=1000)).sum()))
print("ens a 2000 m:", 301*math.exp(-2000/9460), "-> limite inferior ITM 250")

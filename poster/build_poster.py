"""Construye poster/poster.html (A0 vertical) a partir de las tablas de resultados/.

Todas las gráficas se dibujan como SVG con la misma paleta y tipografía:
  azul    = sustituto con los 12 descriptores del perfil (red neuronal)
  turquesa = modelos sin perfil (3 descriptores)
  gris    = líneas base geométricas / log-distancia
  tinta   = modelo físico base (ITM + Bullington)
Solo usa la biblioteca estándar de Python.  Uso:  python3 poster/build_poster.py
"""
import base64
import csv
from html import escape
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
RES = RAIZ / "resultados" / "crisp"
OUT = Path(__file__).resolve().parent

INK, INK2, RULE, GRID = "#0f2236", "#4b5b6c", "#c9d3de", "#e3e9ef"
# Paleta YlGnBu: #ffffcc, #a1dab4, #41b6c4, #225ea8 (más neutros para texto, rejilla y líneas base)
BLUE, BLUE_L, TEAL, GREY, GREY_L = "#225ea8", "#a1dab4", "#41b6c4", "#8d99a6", "#c4ccd4"
CREAM = "#ffffcc"
HALO = 'stroke="white" stroke-width="7" stroke-linejoin="round" paint-order="stroke"'
FONT = "'Source Sans 3', 'Inter', Arial, sans-serif"
MONO = "'IBM Plex Mono', 'JetBrains Mono', monospace"


def leer(nombre):
    with open(RES / nombre, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fmt(x, nd=1):
    return f"{x:.{nd}f}".replace(".", ",")


def b64(ruta):
    return "data:image/png;base64," + base64.b64encode(Path(ruta).read_bytes()).decode()


# ------------------------------------------------------------------ utilidades SVG
class Lienzo:
    def __init__(self, w, h, m=(30, 30, 60, 80)):  # márgenes: arriba, derecha, abajo, izquierda
        self.w, self.h = w, h
        self.t, self.r, self.b, self.l = m
        self.el = []

    @property
    def x0(self): return self.l
    @property
    def x1(self): return self.w - self.r
    @property
    def y0(self): return self.h - self.b
    @property
    def y1(self): return self.t

    def sx(self, v, lo, hi): return self.x0 + (v - lo) / (hi - lo) * (self.x1 - self.x0)
    def sy(self, v, lo, hi): return self.y0 - (v - lo) / (hi - lo) * (self.y0 - self.y1)

    def add(self, s): self.el.append(s)

    def text(self, x, y, s, size=26, fill=INK2, anchor="start", weight=400, family=FONT, extra=""):
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
                 f'font-weight="{weight}" font-family="{family}" {extra}>{escape(str(s))}</text>')

    def line(self, x1, y1, x2, y2, stroke=GRID, w=1.5, dash=None, cap="butt"):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" '
                 f'stroke-width="{w}" stroke-linecap="{cap}"{d}/>')

    def poly(self, pts, stroke, w=4, dash=None, fill="none"):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" '
                 f'stroke-linejoin="round" stroke-linecap="round"{d}/>')

    def circle(self, x, y, r, fill, stroke="none", w=0):
        self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{w}"/>')

    def rect(self, x, y, w, h, fill, rx=0, op=1):
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{max(h, 0):.1f}" '
                 f'fill="{fill}" rx="{rx}" fill-opacity="{op}"/>')

    def svg(self, label):
        return (f'<svg viewBox="0 0 {self.w} {self.h}" width="100%" role="img" aria-label="{escape(label)}" '
                f'xmlns="http://www.w3.org/2000/svg">' + "".join(self.el) + "</svg>")


# ------------------------------------------------------------------ figura principal: cobertura vs N
def fig_cobertura():
    filas = leer("fase5_cobertura_llano_grande.csv")
    N = [int(f["N"]) for f in filas]
    col = lambda k: [float(f[k]) for f in filas]
    c = Lienzo(926, 535, m=(140, 24, 88, 96))
    lo, hi = 0, 100
    for v in range(0, 101, 20):
        y = c.sy(v, lo, hi)
        c.line(c.x0, y, c.x1, y, GRID, 1.5)
        c.text(c.x0 - 14, y + 9, f"{v} %", 24, INK2, "end", family=MONO)
    for n in N:
        x = c.sx(n, 0.6, 10.4)
        c.text(x, c.y0 + 36, n, 26, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 14, "Número de gateways instalados", 28, INK2, "middle", 600)
    for u in (80, 90):
        y = c.sy(u, lo, hi)
        c.line(c.x0, y, c.x1, y, "#b8c4d0", 2, "4 8")
    pt = lambda ys: [(c.sx(n, 0.6, 10.4), c.sy(v, lo, hi)) for n, v in zip(N, ys)]
    for k in ("Cumbres", "Retícula regular", "k-means de los nodos"):
        c.poly(pt(col(k)), GREY_L, 4)
    c.poly(pt(col("Genético + sustituto (3)")), TEAL, 5)
    c.poly(pt(col("Genético sobre el modelo físico base (cota)")), INK, 3.5, "14 10")
    c.poly(pt(col("Genético + sustituto (12)")), BLUE, 8)
    for x, y in pt(col("Genético + sustituto (12)")):
        c.circle(x, y, 8, BLUE, "white", 3)
    # leyenda arriba, dos filas
    ley = [("Sustituto, 12 descriptores", BLUE, 8, None, 700), ("Óptimo (modelo físico)", INK, 3.5, "14 10", 600),
           ("Sin perfil, 3 descriptores", TEAL, 5, None, 700), ("Reglas geométricas", GREY_L, 4, None, 600)]
    for i, (s, colr, w, dash, wgt) in enumerate(ley):
        x = 20 + (i % 2) * 450
        y = 40 + (i // 2) * 48
        c.line(x, y - 8, x + 50, y - 8, colr, w, dash)
        c.text(x + 64, y, s, 26, GREY if colr == GREY_L else colr, "start", wgt)
    # anotaciones
    for n, txt in ((4, "4 → 80,9 %"), (8, "8 → 91,9 %")):
        x, y = c.sx(n, 0.6, 10.4), c.sy(col("Genético + sustituto (12)")[n - 1], lo, hi)
        c.line(x, y + 12, x, y + 100, INK, 2)
        c.text(x + 8, y + 94, txt, 26, INK, "start", 700, extra=HALO)
    return c.svg("Cobertura verificada frente al número de gateways en Llano Grande")


# ------------------------------------------------------------------ familias: 12 vs 3 descriptores
def fig_familias():
    filas = leer("fase3_resumen.csv")
    d = {(f["Descriptores"], f["Familia"]): (float(f["RMSE CV (dB)"]), float(f["± entre cuadrantes"])) for f in filas}
    fams = ["Red neuronal", "HGB", "Random Forest", "Ridge polinómica", "k-NN", "Log-distancia"]
    c = Lienzo(926, 430, m=(56, 30, 76, 250))
    lo, hi = 0, 22
    paso = (c.y0 - c.y1) / len(fams)
    for v in (0, 5, 10, 15, 20):
        x = c.sx(v, lo, hi)
        c.line(x, c.y1 - 10, x, c.y0, GRID, 1.5)
        c.text(x, c.y0 + 38, v, 26, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 14, "RMSE por cuadrante frente al modelo físico (dB)", 28, INK2, "middle", 600)
    xu = c.sx(3, lo, hi)
    c.line(xu, c.y1 - 10, xu, c.y0, INK, 2.5, "8 6")
    c.text(xu + 10, c.y0 - 14, "criterio 3 dB", 24, INK, "start", 700)
    for i, f in enumerate(fams):
        y = c.y1 + paso * (i + 0.5)
        c.text(c.x0 - 20, y + 9, f, 28, INK, "end", 600 if i == 0 else 400)
        a = d[("12 completos", f)][0]
        b = d[("3 baratos", f)][0]
        if f == "Log-distancia":
            c.circle(c.sx(a, lo, hi), y, 12, GREY)
            c.text(c.sx(a, lo, hi) - 22, y + 9, fmt(a), 24, INK2, "end", family=MONO)
            continue
        c.line(c.sx(a, lo, hi), y, c.sx(b, lo, hi), y, GRID, 6, cap="round")
        sd = d[("12 completos", f)][1]
        c.line(c.sx(a - sd, lo, hi), y, c.sx(a + sd, lo, hi), y, BLUE, 3)
        c.circle(c.sx(b, lo, hi), y, 12, TEAL)
        c.circle(c.sx(a, lo, hi), y, 13, BLUE, "white", 3)
        c.text(c.sx(9.6, lo, hi), y + 9, fmt(a, 2), 26, BLUE, "start", 700 if i == 0 else 400, MONO, HALO)
    # leyenda
    c.circle(c.x0 + 10, 22, 11, BLUE); c.text(c.x0 + 30, 31, "12 descriptores del perfil", 26, INK, weight=600)
    c.circle(c.x0 + 370, 22, 11, TEAL); c.text(c.x0 + 390, 31, "3 sin perfil", 26, INK, weight=600)
    return c.svg("RMSE de seis familias de modelos con 12 y con 3 descriptores")


# ------------------------------------------------------------------ prueba externa
def fig_externa():
    filas = [f for f in leer("fase4_prueba_externa.csv") if f["Descriptores"] == "12 completos"]
    d = {f["Familia"]: (float(f["RMSE CV fase 3 (dB)"]), float(f["RMSE Los Santos (dB)"])) for f in filas}
    fams = ["Red neuronal", "HGB", "k-NN", "Ridge polinómica"]
    c = Lienzo(926, 360, m=(60, 40, 80, 250))
    lo, hi = 0, 8
    paso = (c.y0 - c.y1) / len(fams)
    for v in range(0, 9, 2):
        x = c.sx(v, lo, hi)
        c.line(x, c.y1 - 10, x, c.y0, GRID, 1.5)
        c.text(x, c.y0 + 38, v, 26, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 14, "RMSE (dB)", 28, INK2, "middle", 600)
    xu = c.sx(3, lo, hi)
    c.line(xu, c.y1 - 6, xu, c.y0, INK, 2.5, "8 6")
    for i, f in enumerate(fams):
        y = c.y1 + paso * (i + 0.5)
        a, b = d[f]
        c.text(c.x0 - 20, y + 9, f, 28, INK, "end", 600 if i == 0 else 400)
        c.line(c.sx(a, lo, hi), y, c.sx(b, lo, hi), y, BLUE_L, 6, cap="round")
        c.circle(c.sx(a, lo, hi), y, 11, "white", BLUE, 4)
        c.circle(c.sx(b, lo, hi), y, 12, BLUE)
        xt = c.sx(max(a, b), lo, hi) + 22
        c.text(xt, y + 9, f"{fmt(a, 2)} → {fmt(b, 2)}", 24, INK, "start", 700 if i == 0 else 400, MONO, HALO)
    c.circle(c.x0 + 10, 22, 10, "white", BLUE, 4); c.text(c.x0 + 30, 31, "Llano Grande (cuadrantes)", 26, INK, weight=600)
    c.circle(c.x0 + 370, 22, 11, BLUE); c.text(c.x0 + 390, 31, "Los Santos (no visto)", 26, INK, weight=600)
    return c.svg("RMSE en validación por cuadrantes y en la zona externa")


# ------------------------------------------------------------------ caída al verificar (Los Santos)
def fig_caida():
    filas = leer("fase5_cobertura_los_santos.csv")
    N = [int(f["N"]) for f in filas]
    a = [float(f["Caída sustituto (12) (pp)"]) for f in filas]
    b = [float(f["Caída sustituto (3) (pp)"]) for f in filas]
    c = Lienzo(926, 440, m=(40, 40, 84, 110))
    lo, hi = -5, 35
    for v in (0, 10, 20, 30):
        y = c.sy(v, lo, hi)
        c.line(c.x0, y, c.x1, y, GRID, 1.5)
        c.text(c.x0 - 16, y + 9, f"{v}", 26, INK2, "end", family=MONO)
    c.rect(c.x0, c.sy(2, lo, hi), c.x1 - c.x0, c.sy(-2, lo, hi) - c.sy(2, lo, hi), BLUE_L, op=0.35)
    c.text(c.x1 - 6, c.sy(2, lo, hi) - 10, "tolerancia ±2 pp", 22, INK2, "end", 600)
    for n in N:
        c.text(c.sx(n, 0.6, 10.4), c.y0 + 38, n, 26, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 14, "Número de gateways", 28, INK2, "middle", 600)
    c.add(f'<text transform="translate(30 {(c.y0 + c.y1) / 2:.0f}) rotate(-90)" font-size="26" fill="{INK2}" '
          f'text-anchor="middle" font-weight="600" font-family="{FONT}">Predicha − verificada (pp)</text>')
    pt = lambda ys: [(c.sx(n, 0.6, 10.4), c.sy(v, lo, hi)) for n, v in zip(N, ys)]
    c.poly(pt(b), TEAL, 6)
    c.poly(pt(a), BLUE, 7)
    for x, y in pt(a):
        c.circle(x, y, 7, BLUE, "white", 2)
    lx = c.x0 + 20
    c.line(lx, c.sy(31, lo, hi), lx + 44, c.sy(31, lo, hi), TEAL, 6, cap="round")
    c.text(lx + 58, c.sy(31, lo, hi) + 9, "3 descriptores: hasta 33,6 pp", 26, TEAL, "start", 700, extra=HALO)
    c.line(lx, c.sy(24, lo, hi), lx + 44, c.sy(24, lo, hi), BLUE, 7, cap="round")
    c.text(lx + 58, c.sy(24, lo, hi) + 9, "12 descriptores: entre −0,5 y +0,3 pp", 26, BLUE, "start", 700, extra=HALO)
    return c.svg("Cobertura predicha menos verificada en Los Santos norte")


# ------------------------------------------------------------------ tiempo por enlace
def fig_tiempo():
    t = {(f["Método"], f["Descriptores"]): float(f["µs por par"]) for f in leer("fase3_tiempos.csv")}
    perfil = t[("Perfil + descriptores (= Bullington)", "—")]
    itm = t[("Modelo físico base (ITM, ≥ 1 km)", "—")]
    nn, hgb = t[("Red neuronal", "12 completos")], t[("HGB", "12 completos")]
    filas = [("ITM (modelo físico)", [(itm, INK)], fmt(itm, 0)),
             ("Red neuronal (12)", [(perfil, BLUE_L), (nn - perfil, BLUE)], fmt(nn, 0)),
             ("HGB (12)", [(perfil, BLUE_L), (hgb - perfil, TEAL)], fmt(hgb, 0))]
    c = Lienzo(926, 330, m=(60, 90, 70, 250))
    lo, hi = 0, 450
    paso = (c.y0 - c.y1) / len(filas)
    for v in (0, 100, 200, 300, 400):
        x = c.sx(v, lo, hi)
        c.line(x, c.y1 - 6, x, c.y0, GRID, 1.5)
        c.text(x, c.y0 + 36, v, 24, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 6, "µs por enlace, un núcleo de CPU", 26, INK2, "middle", 600)
    for i, (nom, partes, tot) in enumerate(filas):
        y = c.y1 + paso * i + 10
        h = paso - 20
        c.text(c.x0 - 20, y + h / 2 + 9, nom, 28, INK, "end", 600 if i == 1 else 400)
        x = c.x0
        for v, colr in partes:
            w = c.sx(v, lo, hi) - c.x0
            c.rect(x, y, w, h, colr)
            x += w
        c.text(x + 12, y + h / 2 + 9, tot, 26, INK, "start", 700, MONO)
    c.rect(c.x0, 8, 26, 26, BLUE_L); c.text(c.x0 + 36, 30, "extraer perfil y descriptores (89 µs)", 24, INK)
    c.rect(c.x0 + 450, 8, 26, 26, BLUE); c.text(c.x0 + 486, 30, "predecir", 24, INK)
    return c.svg("Tiempo por enlace del ITM y de los sustitutos")


# ------------------------------------------------------------------ auditoría de monitoreo
def fig_auditoria():
    filas = leer("fase6_auditorias.csv")
    nombres = {"Llano Grande (entrenamiento)": "Llano Grande (entrenamiento)",
               "Los Santos, MDE original": "Los Santos, MDE original",
               "Los Santos, MDE de 30 m": "MDE de 30 m",
               "Los Santos, ruido σ = 5 m": "Ruido σ = 5 m",
               "Los Santos, terreno suavizado": "Terreno suavizado",
               "Los Santos, antenas de 45 m": "Antenas de 45 m"}
    c = Lienzo(926, 380, m=(12, 120, 76, 360))
    lo, hi = 0, 6
    paso = (c.y0 - c.y1) / len(filas)
    for v in range(0, 7):
        x = c.sx(v, lo, hi)
        c.line(x, c.y1, x, c.y0, GRID, 1.5)
        c.text(x, c.y0 + 32, v, 24, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 4, "RMSE en 2000 pares re-simulados (dB)", 26, INK2, "middle", 600)
    xu = c.sx(3, lo, hi)
    c.line(xu, c.y1 - 6, xu, c.y0, INK, 2.5, "8 6")
    for i, f in enumerate(filas):
        y = c.y1 + paso * i + 8
        h = paso - 16
        v = float(f["RMSE (dB)"])
        ok = f["Dentro del umbral"] == "True"
        c.text(c.x0 - 20, y + h / 2 + 9, nombres[f[""]], 26, INK, "end")
        c.rect(c.x0, y, c.sx(v, lo, hi) - c.x0, h, BLUE if ok else TEAL, op=0.9)
        c.text(c.sx(v, lo, hi) + 10, y + h / 2 + 9, f"{fmt(v, 2)}  {'acepta' if ok else 'rechaza'}", 24,
               INK, "start", 700, MONO, HALO)
    return c.svg("Auditoría por re-simulación en seis versiones de los datos")


# ------------------------------------------------------------------ SHAP (Los Santos, red neuronal de 12 descriptores)
# |SHAP| medio en dB, leído de la Figura 16 del cuaderno (celda 73; ±0,03 dB por la resolución de la imagen).
SHAP = [  # descriptor, con línea de vista, sin línea de vista
    ("Despeje mínimo de Fresnel", 34.07, 10.99),
    ("Distancia gateway–nodo", 21.67, 16.58),
    ("Horizonte del gateway", 8.75, 3.06),
    ("Horizonte del nodo", 7.68, 4.01),
    ("Hay línea de vista", 5.59, 1.08),
    ("Altura del obstáculo dominante", 2.32, 2.44),
    ("Desnivel gateway–nodo", 1.03, 2.49),
    ("Posición del obstáculo", 1.59, 1.36),
    ("Rugosidad del perfil", 1.53, 1.03),
    ("Fracción obstruida", 1.59, 0.57),
    ("Número de obstrucciones", 1.42, 0.52),
    ("Altura de antena del gateway", 0.46, 0.52),
]


def fig_shap():
    c = Lienzo(926, 500, m=(70, 70, 70, 360))
    lo, hi = 0, 35
    for v in range(0, 36, 5):
        x = c.sx(v, lo, hi)
        c.line(x, c.y1 - 6, x, c.y0, GRID, 1.5)
        c.text(x, c.y0 + 34, v, 24, INK2, "middle", family=MONO)
    c.text((c.x0 + c.x1) / 2, c.h - 6, "|SHAP| medio (dB)", 26, INK2, "middle", 600)
    fila = (c.y0 - c.y1) / len(SHAP)
    for i, (nom, los, nlos) in enumerate(SHAP):
        y = c.y1 + i * fila
        top = i < 4
        c.text(c.x0 - 16, y + fila / 2 + 9, nom, 25, INK if top else INK2, "end", 700 if top else 400)
        c.rect(c.x0, y + 5, c.sx(los, lo, hi) - c.x0, 13, BLUE)
        c.rect(c.x0, y + 20, c.sx(nlos, lo, hi) - c.x0, 13, BLUE_L)
        if top:
            c.text(c.sx(los, lo, hi) + 8, y + 18, fmt(los), 22, BLUE, "start", 700, MONO, HALO)
    c.line(c.x0, c.y1 - 6, c.x0, c.y0, INK, 2)
    c.rect(20, 20, 40, 16, BLUE); c.text(70, 36, "Con línea de vista", 25, INK, "start", 600)
    c.rect(360, 20, 40, 16, BLUE_L); c.text(410, 36, "Sin línea de vista", 25, INK, "start", 600)
    return c.svg("Contribución media de cada descriptor a la predicción del sustituto en Los Santos")


# ------------------------------------------------------------------ ilustración: qué hace un gateway
def fig_gateway():
    import math
    c = Lienzo(926, 470, m=(0, 0, 0, 0))
    cresta = "M0,352 C70,338 140,330 200,332 C300,334 380,300 460,270 C510,215 570,180 620,260 C660,330 700,390 760,385 C820,380 880,362 926,352"
    c.add(f'<path d="{cresta} L926,470 L0,470 Z" fill="#dfe6ee"/>')
    c.add(f'<path d="{cresta}" fill="none" stroke="#a9b7c6" stroke-width="3"/>')
    ax, ay = 210, 104                                   # punta de la antena
    # enlace a internet
    c.add(f'<path d="M234,228 C300,90 500,70 682,80" fill="none" stroke="{GREY}" stroke-width="3" stroke-dasharray="9 8"/>')
    c.add(f'<polygon points="696,80 678,70 680,91" fill="{GREY}"/>')
    c.text(470, 62, "internet", 24, GREY, "middle", 600, extra='font-style="italic"')
    c.rect(700, 46, 216, 66, "#fff", rx=33); c.add(f'<rect x="700" y="46" width="216" height="66" rx="33" fill="none" stroke="{INK2}" stroke-width="2.5"/>')
    c.text(808, 88, "Servidor de red", 25, INK, "middle", 700)
    # enlaces radio
    for nx, ny in ((290, 326), (360, 309), (420, 283)):
        c.line(ax, ay, nx, ny - 14, TEAL, 3, "10 8")
    c.line(ax, ay, 487, 240, BLUE, 3, "10 8")
    c.line(487, 240, 760, 372, BLUE, 2, "4 10")
    c.add(f'<g stroke="{BLUE}" stroke-width="6" stroke-linecap="round"><line x1="475" y1="228" x2="499" y2="252"/>'
          '<line x1="499" y1="228" x2="475" y2="252"/></g>')
    # nodos
    for nx, ny, col in ((290, 326, TEAL), (360, 309, TEAL), (420, 283, TEAL), (760, 385, BLUE)):
        c.line(nx + 8, ny - 22, nx + 8, ny - 40, INK, 3)
        c.rect(nx - 14, ny - 24, 28, 22, col, rx=4)
    # mástil, gateway y antena
    c.line(210, 334, 210, 180, INK, 7)
    c.rect(187, 214, 46, 58, INK, rx=6); c.circle(222, 228, 4, BLUE_L)
    c.rect(206, ay, 8, 82, "#f4f6f8", rx=4); c.add(f'<rect x="206" y="{ay}" width="8" height="82" rx="4" fill="none" stroke="{INK}" stroke-width="2.5"/>')
    for r in (28, 48, 68):
        a = math.radians(38)
        for sgn in (1, -1):
            x1, y1 = ax + sgn * r * math.cos(a), ay - r * math.sin(a)
            x2, y2 = ax + sgn * r * math.cos(a), ay + r * math.sin(a)
            c.add(f'<path d="M{x1:.1f},{y1:.1f} A{r},{r} 0 0 {1 if sgn > 0 else 0} {x2:.1f},{y2:.1f}" fill="none" '
                  f'stroke="{BLUE}" stroke-width="4" stroke-linecap="round"/>')
    c.text(176, 238, "Gateway", 30, INK, "end", 800)
    c.text(176, 270, "antena a 4 m", 24, INK2, "end")
    # leyenda sobre el suelo
    c.rect(40, 418, 26, 20, TEAL, rx=4); c.text(78, 436, "nodo con señal", 25, INK, "start", 600)
    c.rect(330, 418, 26, 20, BLUE, rx=4); c.text(368, 436, "nodo tapado por el relieve", 25, INK, "start", 600)
    return c.svg("Esquema de un gateway LoRaWAN que recibe a los sensores por radio y los reenvía por internet")



# ------------------------------------------------------------------ ilustración: primera zona de Fresnel
def fig_fresnel():
    import math
    c = Lienzo(926, 430, m=(0, 0, 0, 0))
    xa, xb, yl = 92, 834, 168                  # antenas y altura de la línea de vista
    cx, rx, ry = (xa + xb) / 2, (xb - xa) / 2, 74
    suelo = ("M0,430 L0,366 C120,362 200,350 262,306 C312,266 352,206 382,206 C420,206 462,262 522,302 "
             "C602,346 722,362 926,366 L926,430 Z")
    c.add(f'<ellipse cx="{cx}" cy="{yl}" rx="{rx}" ry="{ry}" fill="{BLUE_L}" fill-opacity="0.45" stroke="{BLUE}" stroke-width="3.5"/>')
    c.add(f'<path d="{suelo}" fill="#e4e1da"/>')
    # parte del cerro que invade la zona: entre la ladera (bezier muestreada) y el borde inferior del elipse
    def bez(p0, p1, p2, p3, n=60):
        return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * cc + t ** 3 * d
                      for a, b, cc, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]
    ladera = bez((262, 306), (312, 266), (352, 206), (382, 206)) + bez((382, 206), (420, 206), (462, 262), (522, 302))
    borde = lambda x: yl + ry * math.sqrt(max(0.0, 1 - ((x - cx) / rx) ** 2))
    dentro = [(x, y) for x, y in ladera if y < borde(x)]
    if dentro:
        x0, x1 = dentro[0][0], dentro[-1][0]
        arco = [(x1 - (x1 - x0) * i / 40, borde(x1 - (x1 - x0) * i / 40)) for i in range(41)]
        c.add('<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in dentro + arco) + f'" fill="{BLUE}"/>')
    c.add(f'<path d="{suelo.split(" L926,430")[0].replace("M0,430 L0,366", "M0,366")}" fill="none" stroke="#9a958b" stroke-width="3"/>')
    c.line(xa, yl, xb, yl, INK, 3, "14 10")
    c.text(cx + 40, yl - 14, "Línea de vista libre", 25, INK, "middle", 700, extra=HALO)
    # radio de Fresnel
    xr = 632
    yr = yl + ry * math.sqrt(1 - ((xr - cx) / rx) ** 2)
    c.line(xr, yl, xr, yr, INK, 3.5)
    c.text(xr + 12, (yl + yr) / 2 + 9, "radio r₁", 25, INK, "start", 700, extra=HALO)
    # obstrucción parcial
    c.line(398, 222, 470, 286, INK, 2)
    c.text(476, 300, "Obstrucción parcial", 25, INK, "start", 700, extra=HALO)
    c.text(476, 328, "de la primera zona", 23, INK2, "start", extra=HALO)
    # torres
    for x, base, nom in ((xa, 362, "Gateway"), (xb, 364, "Nodo")):
        c.add(f'<path d="M{x - 26},{base} L{x},{yl + 6} L{x + 26},{base}" fill="none" stroke="{INK}" stroke-width="4" stroke-linejoin="round"/>')
        c.line(x - 18, base - 60, x + 18, base - 60, INK, 3)
        c.line(x, yl + 6, x, yl - 32, INK, 4)
        c.rect(x - 7, yl - 40, 14, 22, CREAM); c.add(f'<rect x="{x - 7}" y="{yl - 40}" width="14" height="22" fill="none" stroke="{INK}" stroke-width="2.5"/>')
        c.text(x, base + 44, nom, 27, INK, "middle", 800)
    c.text(cx, 52, "r₁ = √( λ · d₁ · d₂ / (d₁ + d₂) )", 28, BLUE, "middle", 700, MONO)
    c.text(cx, 84, "primera zona de Fresnel", 24, INK2, "middle", 600)
    return c.svg("Primera zona de Fresnel entre un gateway y un nodo, parcialmente obstruida por un cerro aunque hay línea de vista")



# ------------------------------------------------------------------ HTML
def construir():
    figs = dict(cob=fig_cobertura(), fam=fig_familias(), ext=fig_externa(), shap=fig_shap(), gateway=fig_gateway(), fresnel=fig_fresnel())
    plantilla = (OUT / "plantilla.html").read_text(encoding="utf-8")
    html = plantilla
    for k, v in figs.items():
        html = html.replace("{{" + k + "}}", v)
    html = html.replace("{{img_mde}}", b64(OUT / "img" / "mde_lg_hd.png"))
    html = html.replace("{{img_osm}}", b64(OUT / "img" / "zona_osm.png"))
    html = html.replace("{{img_mapa}}", b64(RES / "fig_fase5_mapa_poster.png"))
    (OUT / "poster.html").write_text(html, encoding="utf-8")
    print("escrito", OUT / "poster.html", f"{len(html) / 1e6:.1f} MB")


if __name__ == "__main__":
    construir()

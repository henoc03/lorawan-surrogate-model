"""Estilo común de las figuras, el mismo del cuaderno de las fases 1-2 (celda 3)."""
import matplotlib as mpl
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

TINTA, TINTA2, REJILLA = "#0b0b0b", "#52514e", "#e1e0d9"
AZUL, NARANJA, AQUA, VIOLETA, AMARILLO = "#2a78d6", "#eb6834", "#1baf7a", "#6250d6", "#eda100"
COLOR_ZONA = {"llano_grande": AZUL, "los_santos": NARANJA}
SECUENCIAL = LinearSegmentedColormap.from_list("azules", ["#cde2fb", "#5598e7", "#0d366b"])
DIVERGENTE = LinearSegmentedColormap.from_list("div", ["#eb6834", "#f0efec", "#2a78d6"])


def aplicar():
    mpl.rcParams.update({
        "figure.dpi": 110, "figure.facecolor": "white", "axes.facecolor": "white",
        "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c3c2b7",
        "axes.labelcolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
        "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8,
        "legend.frameon": False, "grid.color": REJILLA, "grid.linewidth": 0.6, "lines.linewidth": 2,
    })
    pd.options.display.float_format = "{:,.2f}".format


def sin_ejes(ax):
    ax.set_xticks([]); ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


def titulo_figura(fig, texto):
    fig.suptitle(texto, x=0.01, ha="left", fontsize=10, fontweight="bold")

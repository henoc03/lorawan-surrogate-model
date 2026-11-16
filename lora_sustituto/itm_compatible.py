# Adaptador de Luis Fonseca (RecopilaciónDeDatos/itm_compatible.py en la rama de la investigación), sin cambios,
# verificado contra el núcleo ITM de SPLAT! 1.4.2 (verificacion/FASE3.md). Con él, el módulo calcula ITM igual que
# las etiquetas v2 de la investigación.
"""Preparación ITM de itmlogic 1.2 con índice RX compatible con SPLAT! 1.4.2.

Adaptado de itmlogic/preparatory_subroutines/qlrpfl.py, licencia MIT.
Copyright (c) 2019 Edward Oughton. Ver LICENSE.itmlogic.
Único cambio algorítmico respecto a esa función: pfl[np+2], extremo receptor,
en vez de pfl[np+1] en la rama de horizontes largos. La dependencia no se modifica.
"""
import math

from itmlogic.lrprop import lrprop
from itmlogic.preparatory_subroutines.dlthx import dlthx
from itmlogic.preparatory_subroutines.hzns import hzns
from itmlogic.preparatory_subroutines.zlsq1 import zlsq1


def qlrpfl(prop):
    prop["dist"] = prop["pfl"][0] * prop["pfl"][1]
    np = prop["pfl"][0]
    prop["the"], prop["dl"] = hzns(prop["pfl"], prop["dist"], prop["hg"], prop["gme"])
    xl = {j: min(15 * prop["hg"][j], 0.1 * prop["dl"][j]) for j in range(2)}
    xl[1] = prop["dist"] - xl[1]
    prop["dh"] = dlthx(prop["pfl"], xl[0], xl[1])
    if prop["dl"][0] + prop["dl"][1] >= 1.5 * prop["dist"]:
        za, zb = zlsq1(prop["pfl"], xl[0], xl[1])
        prop["he"] = [prop["hg"][0] + max(prop["pfl"][2] - za, 0),
                      prop["hg"][1] + max(prop["pfl"][np+2] - zb, 0)]
        for j in range(2):
            prop["dl"][j] = (math.sqrt(2 * prop["he"][j] / prop["gme"])
                             * math.exp(-0.07 * math.sqrt(prop["dh"] / max(prop["he"][j], 5))))
        q = prop["dl"][0] + prop["dl"][1]
        if q <= prop["dist"]:
            q = (prop["dist"] / q)**2
            for j in range(2):
                prop["he"][j] *= q
                prop["dl"][j] = (math.sqrt(2 * prop["he"][j] / prop["gme"])
                                 * math.exp(-0.07 * math.sqrt(prop["dh"] / max(prop["he"][j], 5))))
        for j in range(2):
            q = math.sqrt(2 * prop["he"][j] / prop["gme"])
            prop["the"][j] = (0.65 * prop["dh"] * (q / prop["dl"][j] - 1)
                              - 2 * prop["he"][j]) / q
    else:
        za, _ = zlsq1(prop["pfl"], xl[0], 0.9 * prop["dl"][0])
        _, zb = zlsq1(prop["pfl"], prop["dist"] - 0.9 * prop["dl"][1], xl[1])
        prop["he"] = [prop["hg"][0] + max(prop["pfl"][2] - za, 0),
                      prop["hg"][1] + max(prop["pfl"][np+2] - zb, 0)]
    prop["mdp"] = -1
    prop["lvar"] = max(prop["lvar"], 3)
    if prop["mdvarx"] >= 0:
        prop["mdvar"] = prop["mdvarx"]
        prop["lvar"] = max(prop["lvar"], 4)
    if prop["klimx"] > 0:
        prop["klim"] = prop["klimx"]
        prop["lvar"] = 5
    return lrprop(0, prop)


def altitud_media_interior(perfil):
    """Media usada por point_to_point_ITM; reproduce sus índices de perfil PFL."""
    intervalos = len(perfil) - 1
    ja = int(3 + 0.1 * intervalos)
    jb = intervalos - ja + 6
    return float(sum(perfil[ja-3:jb-2]) / (jb-ja+1))

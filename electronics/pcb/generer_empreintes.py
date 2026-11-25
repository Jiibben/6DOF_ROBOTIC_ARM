#!/usr/bin/env python3
"""Genere les empreintes des deux modules (ESP32 et TCA9548A).

Sorties, dans ce dossier :
  bras_pcb.pretty/ESP32_DevKit_30_P22.86_25.4_ou_27.94mm.kicad_mod
  bras_pcb.pretty/TCA9548A_Module_P17.78_ou_20.32mm.kicad_mod
  fp-lib-table                         declare la bibliotheque au projet

La feuille de controle a l'echelle 1 est faite par generer_pcb.py.

Le brochage vient de generer_schema.py : une seule source.

Le TCA9548A a DEUX positions pour sa rangee 2, a 17,78 mm (module courant,
31 x 21 mm) et a 20,32 mm (mesure donnee par Jibs), reliees entre elles :
on soude la barrette femelle dans la rangee qui correspond au module.
L'ESP32 a de meme trois positions pour sa rangee 2 : 22,86 mm (carte
etroite), 25,4 mm (la carte de Jibs) et 27,94 mm (carte large, cote non
confirmee par une source : gardee par precaution).

Usage : python3 generer_empreintes.py
"""
import uuid
from pathlib import Path

from generer_schema import (BIBLIO, ESP32_DROITE, ESP32_GAUCHE, TCA_RANGEE_1,
                            TCA_RANGEE_2)

ICI = Path(__file__).resolve().parent
DOSSIER = ICI / f"{BIBLIO}.pretty"
PAS = 2.54
TRAIT = 0.15            # trait minimal de serigraphie chez le fabricant
ESPACE = uuid.UUID("6d0f0a2b-0000-4000-8000-000000000002")
_compteur = 0

# Depassement de la carte ESP32 au-dela de sa premiere et de sa derniere
# broche. Valeurs relevees sur deux dessins de la carte 30 broches (6,0 a
# 7,9 mm cote antenne, 8,1 a 10,2 mm cote USB) : on prend le plus grand.
ESP32_COTE_ANTENNE, ESP32_COTE_USB = 8.0, 10.0
# Rangee 2 de l'ESP32 : 22,86 mm (carte etroite), 25,4 mm (carte de Jibs) ou
# 27,94 mm (carte large, cote non confirmee).
ESP32_ECARTS = (22.86, 25.4, 27.94)
# Le module TCA9548A courant fait 31 x 21 mm : 1,6 mm au-dela des broches.
TCA_MARGE = 1.6
TCA_ECARTS = (17.78, 20.32)


def uid():
    global _compteur
    _compteur += 1
    return str(uuid.uuid5(ESPACE, f"empreinte-{_compteur}"))


def n(v):
    return f"{round(v, 4):g}"


def ligne(x1, y1, x2, y2, couche, largeur=TRAIT):
    return (f"(fp_line (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) "
            f"(stroke (width {n(largeur)}) (type solid)) (layer \"{couche}\") "
            f"(uuid \"{uid()}\"))")


def rectangle(x1, y1, x2, y2, couche, largeur=TRAIT):
    return (f"(fp_rect (start {n(x1)} {n(y1)}) (end {n(x2)} {n(y2)}) "
            f"(stroke (width {n(largeur)}) (type solid)) (fill no) "
            f"(layer \"{couche}\") (uuid \"{uid()}\"))")


def texte(contenu, x, y, couche="F.SilkS", taille=1.0, justif=None, angle=0):
    j = f" (justify {justif})" if justif else ""
    return (f"(fp_text user \"{contenu}\" (at {n(x)} {n(y)} {angle}) "
            f"(layer \"{couche}\") (uuid \"{uid()}\") (effects (font "
            f"(size {n(taille)} {n(taille)}) "
            f"(thickness {n(max(TRAIT, taille * 0.15))})){j}))")


def empreinte_module(nom, description, rangee_1, rangee_2, ecarts, marge_haut,
                     marge_bas, textes):
    """Deux rangees de pastilles au pas de 2,54 mm, pastille 1 en haut a gauche.

    `ecarts` : position(s) de la rangee 2. S'il y en a plusieurs, la rangee 2
    est dessinee a chaque position avec les memes numeros de pastille (donc
    reliees entre elles). Les noms des broches sont ecrits entre les rangees.
    `textes` : reperes supplementaires (contenu, x, y, taille, justif, angle).
    """
    nb = len(rangee_1)
    longueur = (nb - 1) * PAS
    proche, loin = min(ecarts), max(ecarts)
    e = [
        f'(footprint "{nom}" (version 20241229) (generator "generer_empreintes.py") '
        '(generator_version "9.0") (layer "F.Cu")',
        f'(descr "{description}")',
        f'(property "Reference" "REF**" (at {n(loin / 2)} {n(-marge_haut - 1.5)} 0) '
        f'(layer "F.SilkS") (uuid "{uid()}") '
        "(effects (font (size 1 1) (thickness 0.15))))",
        f'(property "Value" "{nom}" (at {n(loin / 2)} {n(longueur + marge_bas + 1.5)} 0) '
        f'(layer "F.Fab") (uuid "{uid()}") '
        "(effects (font (size 1 1) (thickness 0.15))))",
        "(attr through_hole)",
    ]
    # Barrettes femelles : un cadre par rangee.
    for x1, x2 in ((0, 0), (proche, loin)):
        e.append(rectangle(x1 - 1.33, -1.33, x2 + 1.33, longueur + 1.33, "F.SilkS"))
        e.append(rectangle(x1 - 1.27, -1.27, x2 + 1.27, longueur + 1.27, "F.Fab", 0.1))
    # Encombrement estime du module.
    for couche, largeur in (("F.CrtYd", 0.05), ("Dwgs.User", 0.1)):
        e.append(rectangle(-1.6, -marge_haut, loin + 1.6, longueur + marge_bas,
                           couche, largeur))
    # Repere de la pastille 1.
    e.append(ligne(-2.2, -1.33, -2.2, 1.33, "F.SilkS", 0.3))
    for contenu, x, y, taille, justif, angle in textes:
        e.append(texte(contenu, x, y, taille=taille, justif=justif, angle=angle))
    for i, nom_broche in enumerate(rangee_1):
        forme = "rect" if i == 0 else "circle"
        e.append(f'(pad "{i + 1}" thru_hole {forme} (at 0 {n(i * PAS)}) '
                 f'(size 1.7 1.7) (drill 1) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
        e.append(texte(nom_broche, 1.7, i * PAS, justif="left"))
    for i, nom_broche in enumerate(rangee_2):
        for x in ecarts:
            e.append(f'(pad "{nb + i + 1}" thru_hole circle (at {n(x)} {n(i * PAS)}) '
                     f'(size 1.7 1.7) (drill 1) (layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
        e.append(texte(nom_broche, proche - 1.7, i * PAS, justif="right"))
    e.append("(embedded_fonts no)")
    e.append(")")
    return "\n".join(e) + "\n"


def ecrire_empreintes():
    DOSSIER.mkdir(exist_ok=True)
    for ancien in DOSSIER.glob("*.kicad_mod"):
        ancien.unlink()
    longueur_esp = (len(ESP32_GAUCHE) - 1) * PAS
    (DOSSIER / "ESP32_DevKit_30_P22.86_25.4_ou_27.94mm.kicad_mod").write_text(empreinte_module(
        "ESP32_DevKit_30_P22.86_25.4_ou_27.94mm",
        "ESP32 DevKit 30 broches sur 2 barrettes femelles 1x15. La rangee 2 existe a "
        "22,86, 25,4 et 27,94 mm de la rangee 1, les trois positions sont reliees. "
        "Encombrement estime.",
        ESP32_GAUCHE, ESP32_DROITE, ESP32_ECARTS, ESP32_COTE_ANTENNE, ESP32_COTE_USB,
        textes=[
            # hors du module, donc encore lisible une fois la carte enfichee
            ("ANTENNE", 12.7, -ESP32_COTE_ANTENNE - 1.7, 1.2, None, 0),
            ("ESP32", 12.7, longueur_esp / 2, 1.5, None, 90),
            ("USB", 12.7, longueur_esp + ESP32_COTE_USB - 1.3, 1.2, None, 0),
            ("22,9 / 25,4 / 27,9 mm", max(ESP32_ECARTS) + 1.33, -2.5, 1.0, "right", 0),
        ]))
    longueur_tca = (len(TCA_RANGEE_1) - 1) * PAS
    (DOSSIER / "TCA9548A_Module_P17.78_ou_20.32mm.kicad_mod").write_text(empreinte_module(
        "TCA9548A_Module_P17.78_ou_20.32mm",
        "Module TCA9548A sur 2 barrettes femelles 1x12. La rangee 2 existe a "
        "17,78 et a 20,32 mm de la rangee 1, les deux positions sont reliees.",
        TCA_RANGEE_1, TCA_RANGEE_2, TCA_ECARTS, TCA_MARGE, TCA_MARGE,
        textes=[
            ("TCA9548A", min(TCA_ECARTS) / 2, longueur_tca / 2, 1.2, None, 90),
            # hors du module : cote de la broche VIN
            ("VIN", -2.9, 0, 1.0, "right", 0),
            ("17,8 ou 20,3 mm", max(TCA_ECARTS) / 2, longueur_tca + TCA_MARGE + 1.1,
             1.0, None, 0),
        ]))
    (ICI / "fp-lib-table").write_text(
        "(fp_lib_table\n  (version 7)\n"
        f'  (lib (name "{BIBLIO}")(type "KiCad")(uri "${{KIPRJMOD}}/{BIBLIO}.pretty")'
        '(options "")(descr "Modules de la carte porteuse du bras"))\n)\n')


if __name__ == "__main__":
    ecrire_empreintes()
    print("empreintes ecrites dans", DOSSIER)

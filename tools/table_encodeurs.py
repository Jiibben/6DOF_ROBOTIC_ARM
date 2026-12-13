#!/usr/bin/env python3
"""Table de correction des encodeurs AS5600 de J1 a J3, tiree des balayages.

    python3 tools/table_encodeurs.py logs/balayage_encodeurs/<dossier> [<dossier> ...] [--sans=J2] [--ecrire]

Principe (A_FAIRE.md, point « Balayages des encodeurs ») : le moteur de chaque
axe est une regle juste (capteur de la carte, 16384 points par tour, reduction
de conception exacte) ; l'ecart encodeur - moteur, a un angle donne, melange
trois choses :
  - le defaut de l'encodeur (aimant excentre ou incline) : c'est ce que la table
    doit corriger ;
  - le jeu de la transmission, d'un signe qui depend du cote ou il est pousse :
    l'encodeur le mesure bien, la table ne doit PAS l'enlever ;
  - une constante (le zero), retiree : la table vaut 0 a 0 deg, pour que le
    zero enregistre (bras droit) ne bouge pas.
J1 et J3 : le jeu change de cote avec le sens du mouvement ; la moyenne des deux
sens l'annule. J2 : la pesanteur tient le jeu d'un cote, qui change quand le bras
passe la verticale ; la moyenne des deux sens garde alors une marche, ajustee
puis retiree (marche a l'angle ou le couple de la pesanteur change de signe).

Plusieurs balayages : moyennes ensemble, et leur ecart est affiche (la table
n'a de sens que si la mesure se repete).

--ecrire : ecrit firmware/include/table_encodeurs.h (millidegres, un point tous
les PAS_TABLE degres). La table est appliquee par angleArticulation()
(firmware/src/zero.cpp) : angle corrige = angle lu - table(angle lu).
"""
import csv
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "firmware" / "include" / "table_encodeurs.h"
AXES = ("J1", "J2", "J3")
PAS_TABLE = 5.0          # degres entre deux points de la table


# Reduction avec laquelle chaque balayage a ete fait, lue dans son rapport
# ("reduction du firmware X") ; --reduction J2=85.06 recalcule l'ecart avec une
# autre valeur : ecart = encodeur - moteur x (reduction du balayage / nouvelle).
NOUVELLES_REDUCTIONS = {}


def reductions_du_balayage(dossier):
    import re
    try:
        texte = (Path(dossier) / "rapport.md").read_text()
    except OSError:
        return {}
    res = {}
    for axe, r in re.findall(r"### (J[123]) .*?reduction du firmware ([0-9.]+)", texte, re.S):
        res[axe] = float(r)
    return res


def lire(dossier):
    """{axe: {cible: {sens: [ecart, ...]}}} d'un balayage (aller-retour)."""
    res = {}
    anciennes = reductions_du_balayage(dossier)
    with open(Path(dossier) / "mesures.csv") as f:
        for l in csv.DictReader(f):
            if l["sens"] not in ("1", "-1") or not l["ecart_deg"] or l["ecart_deg"] == "nan":
                continue
            ecart = float(l["ecart_deg"])
            axe = l["axe"]
            if axe in NOUVELLES_REDUCTIONS and axe in anciennes and l["moteur_deg"] not in ("", "nan"):
                ecart = float(l["encodeur_deg"]) - float(l["moteur_deg"]) * anciennes[axe] / NOUVELLES_REDUCTIONS[axe]
            res.setdefault(axe, {}).setdefault(float(l["cible_deg"]), {}).setdefault(int(l["sens"]), []).append(ecart)
    return res


def moyenne(x):
    return sum(x) / len(x)


def interpoler(xs, ys, x):
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    for k in range(1, len(xs)):
        if x <= xs[k]:
            f = (x - xs[k - 1]) / (xs[k] - xs[k - 1])
            return ys[k - 1] + f * (ys[k] - ys[k - 1])
    return ys[-1]


def courbe(balayages, axe):
    """Angles, ecart moyen des deux sens, et dispersion entre balayages (pire, deg)."""
    cibles = None
    par_balayage = []
    for b in balayages:
        if axe not in b:
            continue
        m = {c: moyenne([moyenne(v) for v in s.values()]) for c, s in b[axe].items() if 1 in s and -1 in s}
        if m:
            par_balayage.append(m)
    if not par_balayage:
        return None
    # Un balayage interrompu (aller-retour sur une partie de la course seulement) est ecarte pour cet axe.
    plus_long = max(len(m) for m in par_balayage)
    ecartes = [m for m in par_balayage if len(m) < 0.8 * plus_long]
    par_balayage = [m for m in par_balayage if len(m) >= 0.8 * plus_long]
    if ecartes:
        print(f"{axe} : {len(ecartes)} balayage(s) incomplet(s) ecarte(s)")
    for m in par_balayage:
        cibles = set(m) if cibles is None else cibles & set(m)
    xs = sorted(cibles)
    ys = [moyenne([m[c] for m in par_balayage]) for c in xs]
    # Repetabilite : chaque balayage contre la moyenne, la constante retiree.
    disp = 0.0
    if len(par_balayage) > 1:
        for m in par_balayage:
            d = [m[c] - y for c, y in zip(xs, ys)]
            d0 = moyenne(d)
            disp = max(disp, max(abs(v - d0) for v in d))
    return xs, ys, disp


DEGRE_COURBE = 4        # J2 : defaut de l'encodeur suppose lisse (polynome de ce degre)


def retirer_marche(xs, ys):
    """J2 : ajuste par moindres carres une courbe lisse (le defaut de l'encodeur)
    plus une marche (le jeu tenu par la pesanteur, qui change de cote a un angle
    inconnu), pour chaque position possible de la marche ; garde la meilleure et
    retire la marche seule. Renvoie ys, angle de la marche, hauteur."""
    import numpy as np
    x = np.array(xs) / 100.0
    y = np.array(ys)
    meilleur = None
    for k in range(2, len(xs) - 2):
        marche = (np.arange(len(xs)) >= k).astype(float)
        A = np.column_stack([x ** d for d in range(DEGRE_COURBE + 1)] + [marche])
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        residu = float(np.sum((A @ coef - y) ** 2))
        if meilleur is None or residu < meilleur[0]:
            meilleur = (residu, k, (xs[k - 1] + xs[k]) / 2, float(coef[-1]))
    _, k, x0, h = meilleur
    return [v - (h if i >= k else 0.0) for i, v in enumerate(ys)], x0, h


def table(balayages):
    tables = {}
    for axe in AXES:
        c = courbe(balayages, axe)
        if c is None:
            print(f"{axe} : pas de balayage aller-retour, pas de table")
            continue
        xs, ys, disp = c
        marche = ""
        if axe == "J2":
            ys, x0, h = retirer_marche(xs, ys)
            marche = f" ; marche du jeu retiree : {h:+.2f} deg vers {x0:+.1f} deg"
        y0 = interpoler(xs, ys, 0.0)
        ys = [y - y0 for y in ys]
        debut = PAS_TABLE * round(xs[0] / PAS_TABLE)
        fin = PAS_TABLE * round(xs[-1] / PAS_TABLE)
        n = int(round((fin - debut) / PAS_TABLE)) + 1
        grille = [debut + PAS_TABLE * k for k in range(n)]
        valeurs = [interpoler(xs, ys, g) for g in grille]
        tables[axe] = (debut, valeurs)
        print(f"{axe} : {len(xs)} angles de {xs[0]:+.1f} a {xs[-1]:+.1f} deg ; correction de {min(valeurs):+.2f} a "
              f"{max(valeurs):+.2f} deg{marche} ; repetabilite entre balayages : "
              f"{'%.2f deg au pire' % disp if len(balayages) > 1 else 'un seul balayage'}")
    return tables


def ecrire(tables, sources):
    lignes = ["// Genere par tools/table_encodeurs.py depuis : " + ", ".join(sources) + ". Ne pas modifier a la main.",
              "// Correction de chaque encodeur AS5600 (millidegres), un point tous les PAS_TABLE_DEG degres a partir",
              "// de DEBUT_TABLE_DEG : angle corrige = angle lu - table(angle lu). Vaut 0 a 0 deg (zero inchange).",
              "#pragma once", "", "#include <Arduino.h>", "", "namespace principal {", "",
              f"static const float PAS_TABLE_DEG = {PAS_TABLE:.1f}f;"]
    for k, axe in enumerate(AXES):
        debut, valeurs = tables.get(axe, (0.0, [0]))
        lignes.append(f"static const float DEBUT_TABLE_{axe}_DEG = {debut:.1f}f;")
        lignes.append(f"static const int16_t TABLE_{axe}[] = {{" + ", ".join(str(round(v * 1000)) for v in valeurs) + "};")
    lignes += ["static const float DEBUT_TABLE_DEG[3] = {" + ", ".join(f"DEBUT_TABLE_{a}_DEG" for a in AXES) + "};",
               "static const int16_t *const TABLES[3] = {" + ", ".join(f"TABLE_{a}" for a in AXES) + "};",
               "static const size_t TAILLE_TABLE[3] = {" + ", ".join(f"sizeof(TABLE_{a}) / sizeof(int16_t)" for a in AXES) + "};",
               "", "}  // namespace principal", ""]
    SORTIE.write_text("\n".join(lignes))
    print(f"ecrit : {SORTIE.relative_to(RACINE)}")


def main():
    for a in sys.argv[1:]:
        if a.startswith("--reduction="):
            for morceau in a[12:].split(","):
                axe, valeur = morceau.split("=")
                NOUVELLES_REDUCTIONS[axe] = float(valeur)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    tables = table([lire(d) for d in args])
    for a in sys.argv[1:]:
        if a.startswith("--sans="):
            for axe in a[7:].split(","):
                tables.pop(axe, None)
                print(f"{axe} : laisse sans table (--sans)")
    if "--ecrire" in sys.argv:
        ecrire(tables, [Path(d).name for d in args])


if __name__ == "__main__":
    main()

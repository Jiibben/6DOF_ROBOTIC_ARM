#!/usr/bin/env python3
"""Cinematique directe et inverse du bras, sans materiel.

    python3 tools/cinematique.py directe J1 J2 J3 J4 J5 J6
    python3 tools/cinematique.py inverse X Y Z [AX AY AZ]

"directe" donne la position de la bride de l'outil pour six angles (degres).
"inverse" donne les jeux d'angles qui amenent la bride au point X Y Z (mm),
l'outil pointant dans la direction AX AY AZ (par defaut 0 0 -1 : vers le bas).

ATTENTION : ce modele N'EST PAS ENCORE VERIFIE SUR LE BRAS. Les longueurs
viennent du modele 3D (FIRMWARE_PLAN.md, section 12, et
webapp/modele/geometrie_cad.json). Le reste est suppose : la pose zero est le
bras vertical, les sens positifs sont ceux de SIGNES, et les trois axes du
poignet se coupent en un point. Ce module ne commande donc aucun mouvement ;
il sert a calculer et a preparer la verification.

Repere : origine sur l'axe de J1, au niveau du dessous de la base. Z vers le
haut. X vers l'avant, c'est-a-dire le cote ou le bras se penche quand J2 est
positif avec J1 = 0. Y vers la gauche. Longueurs en mm.

L'avant-bras n'est pas dans le plan de l'axe de J1 : son axe (J4, puis J6
bras tendu) est decale de DECALAGE_LATERAL le long de l'axe de J2.
"""
import math
import sys

HAUTEUR_EPAULE = 246.68   # axe de J2 au-dessus du dessous de la base (242,68 + 4 mm : poulie de J1 rallongee, montee d'apres Jibs le 2026-11-25)
L1 = 200.0                # J2 -> J3
L2 = 236.5                # J3 -> centre du poignet (axe de J5)
L3 = 100.7                # centre du poignet -> bride de l'outil
# Decalage de l'axe de J4 par rapport au plan qui contient l'axe de J1, le
# long de l'axe de J2 (Y du repere, vers la gauche). Mesure dans le CAD le
# 2026-11-23 (webapp/modele/geometrie_cad.json). SIGNE A CONFIRMER : il
# suppose que l'avant du modele est le +z de Fusion ; si le bras penche de
# l'autre cote quand J2 est positif, mettre -12.81.
DECALAGE_LATERAL = 12.81

# Sens de chaque axe du bras par rapport au modele : +1 ou -1.
# Modele : J1 antihoraire vu de dessus ; J2, J3 et J5 font pencher vers
# l'avant ; J4 et J6 tournent en sens antihoraire vu depuis l'outil.
# J1, J2, J3 : coherents avec ce que Jibs a observe (J1 antihoraire, J2 et J3
# "descendent"), mais le sens relatif de J2 et J3 n'est pas confirme.
# J5 : -1. Constate par Jibs le 2026-11-24 dans la vue 3D de la webapp, zeros
# du poignet refaits : le vrai J5 tourne a l'envers du modele. Un J5 du bras
# NEGATIF plie donc l'outil vers l'avant (servo de J5 recentre le meme jour
# pour qu'il ait sa course des deux cotes).
# J6 : -1, A L'ESSAI depuis le 2026-11-24. Pendant les lignes droites, la tete
# de l'outil du vrai bras tournait autrement que dans la vue 3D alors que
# J6 suivait bien sa consigne ; Jibs a demande d'essayer l'autre sens.
# J4 : -1 depuis le 2026-11-24. Le sens est inverse dans le firmware des servos
# (signe -1, flashe le 2026-11-24) : le modele suit le bras reel.
SIGNES = (1, 1, 1, -1, -1, -1)

# Limites d'angle en vigueur (GUIDE_UTILISATION.md, section 6), avec les
# plages reellement atteignables des servos J4 et J6 : recentres le
# 2026-11-24, ils ont 178 degres de chaque cote de leur zero (SERVO_BRUT_MIN
# et MAX du firmware des servos).
LIMITES = ((-97.48, 106.09), (-94.49, 94.58), (-121.56, 117.87),
           (-178.0, 178.0), (-90.36, 91.86), (-178.0, 178.0))

# Plafonds physiques : premier contact entre deux pieces dans le CAD, chaque
# axe balaye seul, moins 5 degres de marge (geometrie_cad.json et note Cowork
# 2026-11-23_05). Sans les cables, donc plus larges que la realite : ce ne
# sont PAS des limites de travail. Ils ne servent qu'a refuser une limite
# trop large ; la limite utilisee est toujours la plus serree des deux.
# J1, J4, J6 : aucun contact dans le CAD, +/-180 (jamais plus d'un tour).
# Donnes dans le sens du MODELE ; plafond_cad() les donne dans le sens du bras.
PLAFONDS_CAD = ((-180.0, 180.0), (-95.0, 95.0), (-130.0, 130.0),
                (-180.0, 180.0), (-94.0, 93.0), (-180.0, 180.0))


# --- petites matrices 3x3, en listes de lignes ---

def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def produit(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def transposee(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def colonne(a, j):
    return [a[i][j] for i in range(3)]


def vers_modele(angles_deg):
    return [math.radians(a) * s for a, s in zip(angles_deg, SIGNES)]


def vers_bras(angles_rad):
    return [math.degrees(a) * s for a, s in zip(angles_rad, SIGNES)]


def directe(angles_deg):
    """Renvoie (position [x, y, z] de la bride en mm, orientation 3x3).
    La troisieme colonne de l'orientation est la direction de l'outil."""
    q1, q2, q3, q4, q5, q6 = vers_modele(angles_deg)
    r1 = rot_z(q1)
    r2 = produit(r1, rot_y(q2))            # bras superieur
    r3 = produit(r2, rot_y(q3))            # avant-bras
    r6 = produit(produit(produit(r3, rot_z(q4)), rot_y(q5)), rot_z(q6))
    bras, avant, outil = colonne(r2, 2), colonne(r3, 2), colonne(r6, 2)
    cote = colonne(r1, 1)                  # axe de J2
    position = [L1 * bras[i] + L2 * avant[i] + L3 * outil[i] + DECALAGE_LATERAL * cote[i]
                for i in range(3)]
    position[2] += HAUTEUR_EPAULE
    return position, r6


def orientation_outil(direction, roulis_deg=0.0):
    """Orientation dont l'axe de l'outil pointe dans "direction"."""
    n = math.sqrt(sum(d * d for d in direction))
    if n < 1e-9:
        raise ValueError("direction de l'outil nulle")
    z = [d / n for d in direction]
    lacet = math.atan2(z[1], z[0])
    tangage = math.atan2(math.hypot(z[0], z[1]), z[2])
    return produit(produit(rot_z(lacet), rot_y(tangage)), rot_z(math.radians(roulis_deg)))


def normaliser(a):
    """Ramene un angle entre -pi et +pi."""
    return math.atan2(math.sin(a), math.cos(a))


def inverse(position, orientation):
    """Tous les jeux de six angles (degres) qui placent la bride a "position"
    avec cette "orientation". Liste vide si le point est hors d'atteinte.
    Jusqu'a huit solutions : epaule devant ou derriere, coude d'un cote ou de
    l'autre, poignet retourne ou non."""
    outil = colonne(orientation, 2)
    cx, cy, cz = (position[i] - L3 * outil[i] for i in range(3))  # centre du poignet
    cz -= HAUTEUR_EPAULE
    solutions = []
    # Dans le repere de la tourelle, le centre du poignet est a (r, DECALAGE_LATERAL) :
    # r est sa distance a l'axe de J1 mesuree dans le plan du bras.
    rayon = math.hypot(cx, cy)
    if rayon < abs(DECALAGE_LATERAL) - 1e-9:
        return []  # plus pres de l'axe de J1 que le decalage : inatteignable
    for devant in (1, -1):
        if rayon < 1e-6:
            q1, r = 0.0, 0.0  # poignet sur l'axe de J1 : J1 est libre, on prend 0
        else:
            r = devant * math.sqrt(max(0.0, rayon * rayon - DECALAGE_LATERAL ** 2))
            q1 = math.atan2(cy, cx) - math.atan2(DECALAGE_LATERAL, r)
        d = (r * r + cz * cz - L1 * L1 - L2 * L2) / (2 * L1 * L2)
        if abs(d) > 1 + 1e-9:
            continue
        d = max(-1.0, min(1.0, d))
        for coude in (1, -1):
            q3 = coude * math.acos(d)
            q2 = math.atan2(r, cz) - math.atan2(L2 * math.sin(q3), L1 + L2 * math.cos(q3))
            r03 = produit(rot_z(q1), rot_y(q2 + q3))
            m = produit(transposee(r03), orientation)   # = Rz(q4) Ry(q5) Rz(q6)
            s5 = math.hypot(m[0][2], m[1][2])
            if s5 < 1e-9:
                # Poignet aligne avec l'avant-bras : seule la somme J4 + J6 compte.
                poignets = [(0.0, math.atan2(s5, m[2][2]), math.atan2(m[1][0], m[0][0]))]
            else:
                poignets = [
                    (math.atan2(m[1][2], m[0][2]), math.atan2(s5, m[2][2]), math.atan2(m[2][1], -m[2][0])),
                    (math.atan2(-m[1][2], -m[0][2]), math.atan2(-s5, m[2][2]), math.atan2(-m[2][1], m[2][0])),
                ]
            for q4, q5, q6 in poignets:
                solutions.append(vers_bras([normaliser(a) for a in (q1, q2, q3, q4, q5, q6)]))
    return solutions


def dans_les_limites(angles_deg, limites=LIMITES):
    return all(lo <= a <= hi for a, (lo, hi) in zip(angles_deg, limites))


def plafond_cad(axe):
    """Plafond du CAD d'un axe (0 a 5), en angles du bras : retourne quand
    le bras tourne a l'envers du modele."""
    lo, hi = PLAFONDS_CAD[axe]
    return (lo, hi) if SIGNES[axe] > 0 else (-hi, -lo)


def limite_utile(axe, basse, haute):
    """La plus serree entre une limite apprise sur le bras, la plage connue
    du modele (LIMITES) et le plafond du CAD. "axe" va de 0 a 5."""
    plo, phi = plafond_cad(axe)
    return max(basse, LIMITES[axe][0], plo), min(haute, LIMITES[axe][1], phi)


def plus_proche(solutions, reference_deg):
    """La solution dont l'axe le plus eloigne de la reference l'est le moins."""
    return min(solutions, key=lambda s: max(abs(a - b) for a, b in zip(s, reference_deg)), default=None)


def main(args):
    try:
        valeurs = [float(a) for a in args[1:]]
    except ValueError:
        sys.exit("Nombre illisible.\n" + __doc__)
    if args[:1] == ["directe"] and len(valeurs) == 6:
        position, orientation = directe(valeurs)
        outil = colonne(orientation, 2)
        print("MODELE NON VERIFIE SUR LE BRAS (voir l'en-tete de tools/cinematique.py)")
        print("bride de l'outil : x = %.1f  y = %.1f  z = %.1f mm" % tuple(position))
        print("direction de l'outil : %.3f %.3f %.3f" % tuple(outil))
    elif args[:1] == ["inverse"] and len(valeurs) in (3, 6):
        orientation = orientation_outil(valeurs[3:] or [0, 0, -1])
        solutions = inverse(valeurs[:3], orientation)
        print("MODELE NON VERIFIE SUR LE BRAS (voir l'en-tete de tools/cinematique.py)")
        if not solutions:
            sys.exit("Point hors d'atteinte.")
        for s in solutions:
            print(" ".join("%8.2f" % a for a in s),
                  "  dans les limites" if dans_les_limites(s) else "  HORS LIMITES")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

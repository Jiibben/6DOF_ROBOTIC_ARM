"""Modele du bras pour l'application : chaine cinematique et apparence.

Les longueurs et les signes viennent de tools/cinematique.py (seule
source). Ce module en tire :
  - la chaine des six articulations (origine et axe de chacune), envoyee au
    navigateur pour la vue 3D et utilisee ici pour la jacobienne ;
  - l'apparence : des formes simples calculees a partir des longueurs, ou
    un maillage par segment si webapp/modele/apparence.json en donne un.
"""
import json
import math
import sys

import numpy as np

from . import reglages

sys.path.insert(0, str(reglages.RACINE / "tools"))
import cinematique  # noqa: E402  (tools/cinematique.py)

# Part de l'avant-bras avant l'axe de J4, et de la main avant l'axe de J6.
# Sans effet sur la cinematique (J4 et J6 tournent autour de l'axe du
# segment) : sert seulement a placer la coupure visible entre deux segments.
# Les maillages exportes du CAD sont decoupes avec ces memes valeurs
# (webapp/modele/geometrie_cad.json) : ne pas les changer sans les reexporter.
PART_J4 = 0.42
PART_J6 = 0.45

AXE = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}


def chaine():
    """Liste des articulations : origine dans le repere du segment
    precedent (mm) et axe de rotation. Le dernier element est la bride."""
    c = cinematique
    return [
        {"nom": "J1", "origine": (0, 0, 0), "axe": "z"},
        {"nom": "J2", "origine": (0, 0, c.HAUTEUR_EPAULE), "axe": "y"},
        {"nom": "J3", "origine": (0, 0, c.L1), "axe": "y"},
        {"nom": "J4", "origine": (0, c.DECALAGE_LATERAL, c.L2 * PART_J4), "axe": "z"},
        {"nom": "J5", "origine": (0, 0, c.L2 * (1 - PART_J4)), "axe": "y"},
        {"nom": "J6", "origine": (0, 0, c.L3 * PART_J6), "axe": "z"},
        {"nom": "bride", "origine": (0, 0, c.L3 * (1 - PART_J6)), "axe": None},
    ]


def _rotation(axe, a):
    c, s = math.cos(a), math.sin(a)
    if axe == "z":
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
    return np.array([[c, 0, s], [0, 1.0, 0], [-s, 0, c]])


def reperes(q_deg):
    """Repere de chaque articulation apres sa rotation, puis de la bride :
    liste de (R 3x3, p) dans le repere de la base."""
    R, p = np.eye(3), np.zeros(3)
    sortie = []
    for i, art in enumerate(chaine()):
        p = p + R @ np.array(art["origine"], dtype=float)
        if art["axe"]:
            R = R @ _rotation(art["axe"], math.radians(q_deg[i] * cinematique.SIGNES[i]))
        sortie.append((R, p))
    return sortie


def directe(q_deg):
    """Position de la bride (mm) et orientation 3x3."""
    R, p = reperes(q_deg)[-1]
    return p, R


def points_bras(q_deg):
    """Coude, centre du poignet et bride (mm), pour le garde-fou de hauteur."""
    r = reperes(q_deg)
    return r[2][1], r[4][1], r[6][1]


def jacobienne(q_deg):
    """Jacobienne 6x6 de la bride : [vitesse mm/s ; rotation rad/s] par
    deg/s de chaque articulation."""
    r = reperes(q_deg)
    bride = r[-1][1]
    J = np.zeros((6, 6))
    for i, art in enumerate(chaine()[:6]):
        axe = r[i][0] @ np.array(AXE[art["axe"]])
        k = math.radians(1.0) * cinematique.SIGNES[i]
        J[:3, i] = np.cross(axe, bride - r[i][1]) * k
        J[3:, i] = axe * k
    return J


def vecteur_rotation(R):
    """Vecteur rotation (axe x angle, rad) d'une matrice de rotation."""
    c = max(-1.0, min(1.0, (np.trace(R) - 1) / 2))
    angle = math.acos(c)
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if angle < 1e-9:
        return v / 2
    if math.pi - angle < 1e-6:  # demi-tour : l'axe vient de la diagonale
        axe = np.sqrt(np.maximum((np.diag(R) + 1) / 2, 0))
        k = int(np.argmax(axe))
        for j in range(3):
            if j != k and R[k, j] + R[j, k] < 0:
                axe[j] = -axe[j]
        return axe / np.linalg.norm(axe) * angle
    return v / (2 * math.sin(angle)) * angle


def rotation_depuis_vecteur(v):
    angle = float(np.linalg.norm(v))
    if angle < 1e-12:
        return np.eye(3)
    k = np.asarray(v) / angle
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(angle) * K + (1 - math.cos(angle)) * K @ K


def angles_outil(R):
    """Orientation lisible de l'outil : direction (vecteur unitaire) et
    lacet, tangage, roulis en degres (R = Rz(lacet) Ry(tangage) Rz(roulis))."""
    z = R[:, 2]
    tangage = math.atan2(math.hypot(z[0], z[1]), z[2])
    if math.sin(tangage) < 1e-6:
        # Outil vertical : seul lacet -/+ roulis compte, on met tout dans le roulis.
        lacet = 0.0
        roulis = math.atan2(R[1, 0], R[0, 0] if z[2] > 0 else -R[0, 0])
    else:
        lacet = math.atan2(z[1], z[0])
        roulis = math.atan2(R[2, 1], -R[2, 0])
    return [math.degrees(a) for a in (lacet, tangage, roulis)]


def orientation_depuis_angles(lacet, tangage, roulis):
    return (_rotation("z", math.radians(lacet)) @ _rotation("y", math.radians(tangage))
            @ _rotation("z", math.radians(roulis)))


# ---------------------------------------------------------------- apparence

def _formes():
    """Formes simples de chaque segment, dans le repere du segment (mm).
    Segment 0 = base fixe ; segment i = ce qui tourne avec l'articulation i."""
    c = cinematique
    H, L1, L2, L3 = c.HAUTEUR_EPAULE, c.L1, c.L2, c.L3
    a4, b4 = L2 * PART_J4, L2 * (1 - PART_J4)
    a6, b6 = L3 * PART_J6, L3 * (1 - PART_J6)

    def cyl(rayon, hauteur, pos, axe="z", couleur="corps"):
        return {"forme": "cylindre", "rayon": rayon, "hauteur": hauteur, "pos": pos, "axe": axe,
                "couleur": couleur}

    def boite(taille, pos, couleur="corps", arrondi=6):
        return {"forme": "boite", "taille": taille, "pos": pos, "couleur": couleur, "arrondi": arrondi}

    return [
        [  # 0 : base
            boite([200, 200, 8], [0, 0, 4], "sombre", 3),
            cyl(70, 62, [0, 0, 39]),
            cyl(72, 5, [0, 0, 72.5], couleur="accent"),
        ],
        [  # 1 : tourelle (J1)
            cyl(60, H - 150, [0, 0, 75 + (H - 150) / 2]),
            boite([96, 14, 130], [0, 50, H - 20], "corps", 7),
            boite([96, 14, 130], [0, -50, H - 20], "corps", 7),
            cyl(40, 62, [0, -88, H], "y", "sombre"),
            cyl(41, 5, [0, -121, H], "y", "accent"),
        ],
        [  # 2 : bras (J2)
            cyl(46, 84, [0, 0, 0], "y", "sombre"),
            boite([64, 58, L1], [0, 0, L1 / 2], "corps", 12),
            cyl(40, 78, [0, 0, L1], "y", "corps"),
            cyl(34, 60, [0, 62, L1], "y", "sombre"),
            cyl(35, 4, [0, 94, L1], "y", "accent"),
        ],
        [  # 3 : avant-bras, cote coude (J3)
            cyl(33, 66, [0, 0, 0], "y", "sombre"),
            cyl(31, a4 - 14, [0, 0, 14 + (a4 - 14) / 2 - 3]),
        ],
        [  # 4 : avant-bras, cote poignet (J4)
            cyl(32, 5, [0, 0, 2.5], couleur="accent"),
            cyl(27, b4 - 42, [0, 0, 5 + (b4 - 42) / 2]),
            boite([38, 8, 58], [0, 27, b4 - 12], "corps", 4),
            boite([38, 8, 58], [0, -27, b4 - 12], "corps", 4),
        ],
        [  # 5 : poignet (J5)
            cyl(21, 45, [0, 0, 0], "y", "sombre"),
            cyl(21, a6 - 4, [0, 0, (a6 - 4) / 2]),
        ],
        [  # 6 : porte-outil (J6)
            cyl(23, 4, [0, 0, 2], couleur="accent"),
            cyl(19, b6 - 10, [0, 0, 4 + (b6 - 10) / 2]),
            cyl(26, 6, [0, 0, b6 - 3], couleur="metal"),
        ],
    ]


def apparence():
    """Formes de chaque segment. Un segment cite dans apparence.json avec
    un maillage (fichier dans webapp/modele/maillages/) remplace ses formes."""
    segments = _formes()
    try:
        perso = json.loads(reglages.FICHIER_APPARENCE.read_text()).get("segments", {})
    except (OSError, ValueError):
        perso = {}
    for cle, s in perso.items():
        if cle.isdigit() and int(cle) < len(segments) and s.get("maillage"):
            if (reglages.DOSSIER_MAILLAGES / s["maillage"]).is_file():
                segments[int(cle)] = [dict(s, forme="maillage")]
    return segments


def description(limites, vitesses):
    """Tout ce dont le navigateur a besoin pour dessiner et borner le bras."""
    arts = []
    for i, art in enumerate(chaine()):
        d = {"nom": art["nom"], "origine": list(art["origine"]), "axe": art["axe"]}
        if art["axe"]:
            d.update(signe=cinematique.SIGNES[i], min=limites[i][0], max=limites[i][1],
                     vitesse=vitesses[i])
        arts.append(d)
    segments = apparence()
    # Sol de la vue 3D : la table sous la vraie base, ou le dessous de la base
    # tant qu'elle est dessinee par des formes simples.
    vraie_base = bool(segments[0]) and segments[0][0].get("forme") == "maillage"
    return {"articulations": arts, "segments": segments,
            "sol": reglages.Z_TABLE_MM if vraie_base else 0.0,
            "longueurs": {"epaule": cinematique.HAUTEUR_EPAULE, "bras": cinematique.L1,
                          "avant_bras": cinematique.L2, "main": cinematique.L3}}

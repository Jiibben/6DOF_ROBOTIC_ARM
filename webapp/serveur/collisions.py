"""Detection de collision du bras avec lui-meme, avec la base et avec la table.

Elle s'appuie sur les maillages des segments (webapp/modele/maillages/,
declares dans apparence.json), places par la meme chaine que la vue 3D : ce
qui est verifie est ce qui est dessine. Sans maillage, il n'y a pas de
detection (il reste le garde-fou de hauteur et les limites des axes).

Methode : chaque maillage est remplace une fois pour toutes par un nuage de
points pris sur sa surface, espaces de COLLISION_PAS_MM. Deux segments
"se touchent" quand deux de leurs points sont a moins de COLLISION_MARGE_MM
l'un de l'autre. La distance entre deux nuages surestime un peu la distance
reelle, jamais l'inverse. Mesure le 2026-11-24 avec un pas de 4 mm, contre
des nuages au pas de 1 mm : moins de 1 mm dans 95 % des cas, 3,4 mm au pire.
Avec la marge de 10 mm, l'alerte tombe donc entre 6 et 10 mm de distance
reelle. Meme resultat que la carte J2 x J3 de Cowork (geometrie_cad.json,
faite avec python-fcl) sur ses 1485 cases, hors butees des axes.

Ce qui n'est PAS vu :
  - deux segments voisins (relies par une articulation) : ils se touchent par
    construction. Leur butee est le plafond de l'axe (cinematique.PLAFONDS_CAD) ;
  - les cables, l'outil monte sur la bride, tout objet pose sur la table ;
  - l'ecart entre le modele et le vrai bras (modele non verifie sur le bras).
"""
import math
import threading

import numpy as np

from . import modele, reglages

try:
    from scipy.spatial import cKDTree
except ImportError:  # sans scipy : pas de detection
    cKDTree = None

NOMS = ("la base", "la tourelle", "le bras", "l'avant-bras (cote coude)",
        "l'avant-bras (cote poignet)", "le poignet", "le porte-outil")

# Bras deja dans la marge : un petit pas est juge d'apres une sonde placee
# SONDE_DEG plus loin dans la meme direction, parce que sur un pas de 0,2
# degre le bruit de la distance (0,5 mm) cache le sens de variation.
SONDE_DEG = 3.0
BRUIT_MM = 0.5

_verrou = threading.Lock()
_nuages = None      # None = pas encore charge ; liste de Nuage ou None par segment
_etat = "pas encore charge"
_signature = None   # fichiers et reglages pour lesquels les nuages ont ete faits


class Nuage:
    def __init__(self, points):
        self.points = points
        self.arbre = cKDTree(points)
        self.mini, self.maxi = points.min(axis=0), points.max(axis=0)
        self.centre = (self.mini + self.maxi) / 2
        self.rayon = float(np.linalg.norm(points - self.centre, axis=1).max())


# ------------------------------------------------------------------ chargement

def _triangles_stl(chemin):
    """Sommets (N, 3, 3) d'un fichier STL binaire."""
    donnees = chemin.read_bytes()
    if len(donnees) < 84:
        raise ValueError("fichier trop court")
    n = int(np.frombuffer(donnees, dtype="<u4", count=1, offset=80)[0])
    if len(donnees) != 84 + 50 * n:
        raise ValueError("ce n'est pas un STL binaire")
    enr = np.frombuffer(donnees, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]),
                        count=n, offset=84)
    return enr["v"].astype(float)


def _echantillonner(tri, pas):
    """Points sur la surface des triangles, espaces d'au plus "pas", puis
    reduits a un point par case de cote "pas"."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    aretes = np.maximum.reduce([np.linalg.norm(b - a, axis=1), np.linalg.norm(c - b, axis=1),
                                np.linalg.norm(a - c, axis=1)])
    divisions = np.maximum(1, np.ceil(aretes / pas).astype(int))
    morceaux = []
    for n in np.unique(divisions):
        qui = divisions == n
        i, j = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing="ij")
        garde = i + j <= n
        u, v = i[garde] / n, j[garde] / n                        # (K,)
        p = (a[qui][:, None, :] * (1 - u - v)[None, :, None] + b[qui][:, None, :] * u[None, :, None]
             + c[qui][:, None, :] * v[None, :, None])
        morceaux.append(p.reshape(-1, 3))
    points = np.vstack(morceaux)
    cases = np.floor(points / pas).astype(np.int64)
    cases -= cases.min(axis=0)
    ny, nz = (int(v) + 1 for v in cases.max(axis=0)[1:])
    _, premier = np.unique((cases[:, 0] * ny + cases[:, 1]) * nz + cases[:, 2], return_index=True)
    return points[premier]


def _rotation_xyz(rot_deg):
    """Meme convention que la vue 3D (three.js, ordre XYZ) : R = Rx Ry Rz."""
    x, y, z = (math.radians(a) for a in rot_deg)
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return rx @ ry @ rz


def _signature_actuelle():
    fichiers = [reglages.FICHIER_APPARENCE] + sorted(reglages.DOSSIER_MAILLAGES.glob("*.stl"))
    etats = []
    for f in fichiers:
        try:
            etats.append((f.name, f.stat().st_size, f.stat().st_mtime_ns))
        except OSError:
            pass
    return tuple(etats), reglages.COLLISION_PAS_MM


def _construire(filtrer=True):
    """Nuage de chaque segment (None sans maillage) et segments manquants.
    filtrer : ne garde d'un maillage que sa "collision_boite" (apparence.json),
    pour ecarter ce qui n'est pas de la matiere (repere dessine sur la bride)."""
    nuages, manquants = [None] * 7, []
    for k, formes in enumerate(modele.apparence()):
        f = formes[0] if formes and formes[0].get("forme") == "maillage" else None
        try:
            tri = _triangles_stl(reglages.DOSSIER_MAILLAGES / f["maillage"])
        except (TypeError, OSError, ValueError):
            manquants.append(k)
            continue
        echelle = float(f.get("echelle") or 1)
        points = _echantillonner(tri * echelle, reglages.COLLISION_PAS_MM)
        if filtrer and f.get("collision_boite"):
            mini, maxi = (np.array(v, dtype=float) * echelle for v in f["collision_boite"])
            points = points[np.all((points >= mini - 1e-6) & (points <= maxi + 1e-6), axis=1)]
        if not len(points):
            manquants.append(k)
            continue
        points = points @ _rotation_xyz(f.get("rot") or (0, 0, 0)).T + np.array(f.get("pos") or (0, 0, 0), dtype=float)
        nuages[k] = Nuage(points)
    return nuages, manquants


def charger(verifier_fichiers=False):
    """Prepare les nuages de points (environ une seconde, une seule fois).
    Avec verifier_fichiers, les refait si apparence.json ou un maillage a
    change. Renvoie une phrase sur l'etat de la detection."""
    global _nuages, _etat, _signature
    with _verrou:
        if _nuages is not None and not (verifier_fichiers and _signature != _signature_actuelle()):
            return _etat
        _signature = _signature_actuelle()
        if cKDTree is None:
            _nuages, _etat = [None] * 7, "inactive (module scipy absent)"
            return _etat
        nuages, manquants = _construire()
        _nuages = nuages
        if len(manquants) == 7:
            _etat = "inactive (aucun maillage)"
        elif manquants:
            _etat = "active, sauf pour " + ", ".join(NOMS[k] for k in manquants) + " (pas de maillage)"
        else:
            _etat = "active"
        return _etat


def active():
    charger()
    return any(n is not None for n in _nuages)


# -------------------------------------------------------------------- distance

def _reperes_segments(q):
    """Repere (R, p) de chaque segment : 0 = base, k = ce qui tourne avec Jk."""
    return [(np.eye(3), np.zeros(3))] + modele.reperes(q)[:6]


def _distance_paire(a, ra, pa, b, rb, pb, marge):
    """Distance entre deux nuages, ou "marge" s'ils sont plus loin que cela."""
    if np.linalg.norm((ra @ a.centre + pa) - (rb @ b.centre + pb)) > a.rayon + b.rayon + marge:
        return marge
    if len(a.points) < len(b.points):     # l'arbre du plus gros, les points du plus petit
        a, ra, pa, b, rb, pb = b, rb, pb, a, ra, pa
    x = b.points @ (rb.T @ ra) + (pb - pa) @ ra          # points de b dans le repere de a
    proches = x[np.all((x > a.mini - marge) & (x < a.maxi + marge), axis=1)]
    if not len(proches):
        return marge
    d, _ = a.arbre.query(proches, k=1, distance_upper_bound=marge)
    return float(min(d.min(), marge))


def degagement(q, marge=None):
    """Plus petite distance (mm) entre deux segments non voisins, ou entre
    le bras et la table, plafonnee a la marge. Renvoie (distance, texte) ;
    le texte est None si tout est plus loin que la marge."""
    charger()
    marge = reglages.COLLISION_MARGE_MM if marge is None else marge
    rep = _reperes_segments(q)
    pire, quoi = marge, None
    for k in range(1, 7):
        n = _nuages[k]
        if n is None:
            continue
        r, p = rep[k]
        if (r @ n.centre + p)[2] - n.rayon > reglages.Z_TABLE_MM + marge:
            continue
        d = float((n.points @ r[2] + p[2]).min()) - reglages.Z_TABLE_MM   # negatif : sous la table
        if d < pire:
            pire, quoi = d, f"{NOMS[k]} toucherait la table"
    for i in range(7):
        for j in range(i + 2, 7):
            if _nuages[i] is None or _nuages[j] is None:
                continue
            d = _distance_paire(_nuages[i], *rep[i], _nuages[j], *rep[j], max(pire, 0.0))
            if d < pire:
                pire, quoi = d, f"{NOMS[j]} toucherait {NOMS[i]}"
    return pire, quoi


def collision(q, depuis=None):
    """Texte de la collision a la pose q, ou None si elle est libre.

    "depuis" est la pose actuelle du bras, a donner pour un petit pas (un
    cycle). Si le bras est deja dans la marge (pose de depart, ecart entre
    le modele et le bras), le pas est accepte quand il ne le rapproche pas
    de l'obstacle : le bras peut toujours s'eloigner. Sous la moitie de la
    marge, il faut qu'il s'eloigne nettement."""
    d, quoi = degagement(q)
    if quoi is None:
        return None
    marge = reglages.COLLISION_MARGE_MM
    if depuis is not None:
        depuis = np.asarray(depuis, dtype=float)
        d0 = degagement(depuis)[0]
        pas = np.asarray(q, dtype=float) - depuis
        ampleur = float(np.abs(pas).max())
        if d0 < marge and ampleur < 1e-9:
            return None                      # immobile
        if d0 < marge and d >= d0 - 2 * BRUIT_MM:
            sonde = degagement(depuis + pas * (SONDE_DEG / ampleur))[0]
            if sonde >= d0 + (-BRUIT_MM if d0 >= marge / 2 else BRUIT_MM):
                return None
    return f"{quoi} (moins de {marge:.0f} mm)"

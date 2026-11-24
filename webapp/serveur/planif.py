"""Planification des trajectoires : mouvements articulaires, lignes droites
de l'outil, raccords sans arret entre les etapes.

Principe :
  1. Chaque etape donne un trajet "brut" a vitesse constante : droite dans
     l'espace des angles (etape "J") ou droite de l'outil dans l'espace
     (etape "L", cinematique inverse en chaque point). Les etapes sont mises
     bout a bout, sans phase d'acceleration.
  2. Le trajet brut est passe dans deux moyennes glissantes. Cela arrondit
     les departs, les arrivees et les angles entre etapes : le bras ne
     s'arrete plus a chaque point, et l'acceleration reste continue.
  3. La ou l'acceleration depasserait la limite d'un axe (demi-tour brusque
     par exemple), le trajet brut est ralenti localement, puis relisse.

Le resultat est une suite d'angles a pas de temps constant, prete a etre
envoyee aux cartes.
"""
import math

import numpy as np

from . import collisions, modele, reglages
from .modele import cinematique


class ErreurTrajet(Exception):
    """Trajet impossible ; le message est affiche tel quel."""


class Trajectoire:
    def __init__(self, q, dt):
        self.q = np.asarray(q, dtype=float)   # (N, 6) degres
        self.dt = dt
        self.duree = (len(self.q) - 1) * dt

    def angles(self, t):
        """Angles a l'instant t (interpolation lineaire, borne aux extremites)."""
        x = min(max(t / self.dt, 0.0), len(self.q) - 1.0)
        i = min(int(x), len(self.q) - 2) if len(self.q) > 1 else 0
        if len(self.q) == 1:
            return self.q[0].copy()
        f = x - i
        return self.q[i] * (1 - f) + self.q[i + 1] * f

    def trace_outil(self, pas_s=0.1):
        """Positions de la bride le long du trajet, pour l'apercu."""
        saut = max(1, int(round(pas_s / self.dt)))
        indices = list(range(0, len(self.q), saut))
        if indices[-1] != len(self.q) - 1:
            indices.append(len(self.q) - 1)
        return [[round(float(v), 1) for v in modele.directe(self.q[i])[0]] for i in indices]


# ------------------------------------------------------------- verifications

def verifier_pose(q, limites, quoi="pose"):
    for i, (a, (lo, hi)) in enumerate(zip(q, limites)):
        if not lo - 1e-6 <= a <= hi + 1e-6:
            raise ErreurTrajet(f"{quoi} : {reglages.AXES[i]} a {a:.1f} deg, hors limites "
                               f"({lo:.1f} a {hi:.1f})")
    verifier_espace(q, quoi)


def verifier_hauteur(q, quoi="pose"):
    for nom, p in zip(("le coude", "le poignet", "l'outil"), modele.points_bras(q)):
        if p[2] < reglages.HAUTEUR_MINI_MM:
            raise ErreurTrajet(f"{quoi} : {nom} descendrait a {p[2]:.0f} mm, sous le minimum de "
                               f"{reglages.HAUTEUR_MINI_MM:.0f} mm")


def verifier_collision(q, quoi="pose", depuis=None):
    """Le bras ne doit toucher ni lui-meme, ni la base, ni la table
    (collisions.py). "depuis" : pose actuelle du bras, a donner quand q en
    est a un cycle ; s'il est deja trop pres d'un obstacle, il garde le
    droit de s'en eloigner."""
    touche = collisions.collision(q, depuis)
    if touche:
        raise ErreurTrajet(f"{quoi} : {touche}")


def verifier_espace(q, quoi="pose", depuis=None):
    """Hauteur minimale, puis collisions."""
    verifier_hauteur(q, quoi)
    verifier_collision(q, quoi, depuis)


# --------------------------------------------------------- cinematique inverse

def solutions(position, orientation, reference, limites):
    """Jeux d'angles dans les limites pour cette pose de la bride, le plus
    proche de la reference en premier."""
    bonnes = []
    for s in cinematique.inverse([float(v) for v in position], np.asarray(orientation).tolist()):
        if abs(s[4]) < 1e-6:
            # Poignet aligne : seule la somme J4 + J6 compte, on garde J4.
            total = s[3] + s[5]
            s[3] = reference[3]
            s[5] = math.degrees(cinematique.normaliser(math.radians(total - s[3])))
        if cinematique.dans_les_limites(s, limites):
            bonnes.append(s)
    bonnes.sort(key=lambda s: max(abs(a - b) for a, b in zip(s, reference)))
    return bonnes


def inverse_proche(position, orientation, reference, limites):
    """La solution la plus proche de la reference, ou une ErreurTrajet."""
    bonnes = solutions(position, orientation, reference, limites)
    if bonnes:
        return bonnes[0]
    if cinematique.inverse([float(v) for v in position], np.asarray(orientation).tolist()):
        raise ErreurTrajet("point atteignable seulement hors des limites des axes")
    raise ErreurTrajet("point hors d'atteinte")


# ----------------------------------------------------------------- trajet brut

def _brut_ligne(q0, etape, limites, vmax):
    """Points (duree depuis le precedent, angles) d'une ligne droite de l'outil."""
    p0, R0 = modele.directe(q0)
    p1 = np.array(etape["pos"], dtype=float)
    R1 = np.array(etape["orientation"], dtype=float) if etape.get("orientation") is not None else R0
    w = modele.vecteur_rotation(R0.T @ R1)
    dist, angle = float(np.linalg.norm(p1 - p0)), math.degrees(float(np.linalg.norm(w)))
    if dist < 1e-6 and angle < 1e-6:
        return []
    v = min(float(etape.get("vitesse") or reglages.VITESSE_OUTIL_MM_S), reglages.VITESSE_OUTIL_MAX_MM_S)
    v /= float(etape.get("allure") or 1.0)
    n = max(1, math.ceil(max(dist / reglages.PAS_LIGNE_MM, angle / reglages.PAS_LIGNE_DEG)))
    dt_nominal = max(dist / v, angle / reglages.ROTATION_OUTIL_DEG_S) / n
    points, q = [], list(q0)
    for k in range(1, n + 1):
        s = k / n
        try:
            suivant = inverse_proche(p0 + s * (p1 - p0), R0 @ modele.rotation_depuis_vecteur(s * w),
                                     q, limites)
        except ErreurTrajet as e:
            raise ErreurTrajet(f"ligne droite impossible a {100 * s:.0f} % du trajet : {e}")
        ecart = [abs(a - b) for a, b in zip(suivant, q)]
        if max(ecart) > reglages.SAUT_MAX_DEG:
            raise ErreurTrajet(f"ligne droite impossible a {100 * s:.0f} % du trajet : le bras devrait "
                               f"changer de configuration (singularite)")
        dt_axes = max(e / vm for e, vm in zip(ecart, vmax))
        if dt_axes > reglages.RALENTI_MAX * dt_nominal:
            raise ErreurTrajet(f"ligne droite trop proche d'une singularite a {100 * s:.0f} % du trajet")
        points.append((max(dt_nominal, dt_axes), suivant))
        q = suivant
    return points


def _brut(q_depart, etapes, limites, vmax):
    """Trajet brut : listes des instants et des angles, vitesse constante
    par morceaux. Verifie chaque point d'arrivee."""
    temps, angles = [0.0], [list(map(float, q_depart))]
    repos = reglages.LISSAGE_1_S + reglages.LISSAGE_2_S
    for numero, etape in enumerate(etapes, 1):
        q = angles[-1]
        quoi = etape.get("nom") or f"etape {numero}"
        try:
            if etape["type"] == "J":
                cible = [a if c is None else float(c) for a, c in zip(q, etape["q"])]
                verifier_pose(cible, limites, quoi)
                duree = max(abs(c - a) / vm for a, c, vm in zip(q, cible, vmax))
                duree = max(duree * float(etape.get("allure") or 1.0), float(etape.get("duree") or 0.0))
                if duree > 1e-9:
                    temps.append(temps[-1] + duree)
                    angles.append(cible)
            elif etape["type"] == "L":
                for dt, suivant in _brut_ligne(q, etape, limites, vmax):
                    temps.append(temps[-1] + dt)
                    angles.append(suivant)
            elif etape["type"] == "pause":
                # Le bras s'immobilise sur le point, puis attend.
                temps.append(temps[-1] + repos + float(etape["duree"]))
                angles.append(list(q))
            else:
                raise ErreurTrajet(f"type d'etape inconnu : {etape['type']!r}")
        except ErreurTrajet as e:
            raise ErreurTrajet(str(e) if str(e).startswith(quoi) else f"{quoi} : {e}")
    return np.array(temps), np.array(angles)


# --------------------------------------------------------------------- lissage

def _moyenne_glissante(x, n):
    if n <= 1:
        return x
    c = np.cumsum(np.vstack([np.zeros((1, x.shape[1])), x]), axis=0)
    return (c[n:] - c[:-n]) / n


def lisser(q, n1, n2):
    """Double moyenne glissante. Le trajet est prolonge par son premier et
    son dernier point : il part et arrive exactement, a vitesse nulle.
    La sortie a n1 + n2 - 2 points de plus que l'entree."""
    marge = n1 + n2 - 2
    x = np.vstack([np.repeat(q[:1], marge, axis=0), q, np.repeat(q[-1:], marge, axis=0)])
    return _moyenne_glissante(_moyenne_glissante(x, n1), n2)


def planifier(q_depart, etapes, limites, vmax=reglages.VITESSE_MAX, amax=reglages.ACCEL_MAX,
              dt=reglages.PERIODE_S):
    """Trajectoire lissee qui part de q_depart (a l'arret) et enchaine les
    etapes sans s'arreter entre elles. Leve ErreurTrajet si c'est impossible.

    Etapes (dictionnaires) :
        {"type": "J", "q": [6 angles ou None], "duree": s, "allure": f}
        {"type": "L", "pos": [x, y, z], "orientation": 3x3 ou None, "vitesse": mm/s}
        {"type": "pause", "duree": s}
    """
    temps, angles = _brut(q_depart, etapes, limites, vmax)
    if temps[-1] < 1e-9:
        return Trajectoire(angles[:1], dt)
    n1 = max(1, round(reglages.LISSAGE_1_S / dt))
    n2 = max(1, round(reglages.LISSAGE_2_S / dt))
    marge = n1 + n2 - 2
    vmax, amax = np.array(vmax), np.array(amax)
    # Morceaux courts, pour que le ralentissement reste local.
    fins = [np.linspace(a, b, max(2, math.ceil((b - a) / 0.25) + 1))[1:] for a, b in zip(temps[:-1], temps[1:])]
    fin = np.concatenate([[0.0]] + fins)
    angles = np.column_stack([np.interp(fin, temps, angles[:, j]) for j in range(6)])
    durees = np.diff(fin)                         # duree de chaque morceau brut
    immobile = np.abs(np.diff(angles, axis=0)).max(axis=1) < 1e-9
    for _ in range(12):
        t = np.concatenate([[0.0], np.cumsum(durees)])
        n = int(math.ceil(t[-1] / dt - 1e-9)) + 1
        grille = np.minimum(np.arange(n) * dt, t[-1])
        brut = np.column_stack([np.interp(grille, t, angles[:, j]) for j in range(6)])
        lisse = lisser(brut, n1, n2)
        acc = np.abs(np.diff(lisse, 2, axis=0)) / dt ** 2 / amax
        exces = np.concatenate([[0.0], acc.max(axis=1), [0.0]])  # un par point lisse
        if exces.max() <= 1.0:
            break
        # Le point lisse k depend des points bruts k - marge a k : chaque
        # point brut prend le pire exces des points lisses qu'il influence.
        par_brut = np.array([exces[j:j + marge + 1].max() for j in range(n)])
        for i in range(len(durees)):
            a, b = int(t[i] / dt), min(n - 1, int(math.ceil(t[i + 1] / dt)))
            pire = par_brut[a:b + 1].max()
            if pire > 1.0 and not immobile[i]:
                durees[i] *= min(pire, 3.0) * 1.02
    else:
        raise ErreurTrajet("trajet impossible a lisser dans les limites d'acceleration")
    vit = np.abs(np.diff(lisse, axis=0)) / dt / vmax
    if vit.max() > 1.02:
        raise ErreurTrajet("trajet au-dela de la vitesse maximale d'un axe")
    for k in range(0, len(lisse), 5):
        verifier_pose(lisse[k], limites, "trajet")
    return Trajectoire(lisse, dt)


def duree_arret():
    return reglages.LISSAGE_1_S + reglages.LISSAGE_2_S

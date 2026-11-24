#!/usr/bin/env python3
"""Balayage des encodeurs de J1 a J3 : moteur contre encodeur, aller et retour.

A refaire apres toute retouche d'un aimant, d'un zero ou d'une limite.

    python3 tools/balayage_encodeurs.py --verifie       ne bouge pas : diagnostic, limites, plan
    python3 tools/balayage_encodeurs.py --zero-seul     met le bras a zero et s'arrete la
    python3 tools/balayage_encodeurs.py                 les trois axes, l'un apres l'autre
    python3 tools/balayage_encodeurs.py J3              un seul axe
    python3 tools/balayage_encodeurs.py --simulation    bras simule, sans materiel

Ce que fait le programme, pour chaque axe, les cinq autres a zero :
  1. il met le bras a zero (les six axes). Si un axe de J1 a J3 est au-dela
     de ses limites apprises (bras retombe sur une butee a la coupure du
     24 V), il le ramene d'abord dedans par le pas a pas du firmware, vers
     zero seulement, et de RENTREE_MAX_DEG au plus ;
  2. il monte jusqu'a la limite haute, redescend jusqu'a la limite basse,
     puis revient a zero, par petits pas. Chaque angle est ainsi vu dans
     les deux sens ;
  3. a chaque pas il note la position du moteur et l'angle de l'encodeur.
Il en tire le jeu (ecart entre les deux sens), la justesse de l'encodeur
(ecart avec le moteur le long de la course) et l'ecart de reduction.
Resultats dans logs/balayage_encodeurs/AAAA-MM-JJ_HHhMM/.

Jusqu'ou il va. Pour chaque axe, la plus serree de deux bornes :
  - la limite apprise sur la carte (deja 5 degres en retrait de la position
    montree au pas a pas, MARGE_LIMITE_DEG du firmware) ;
  - le plafond du CAD (premier contact entre deux pieces dans les maillages,
    moins 5 degres : cinematique.PLAFONDS_CAD).
moins --retrait (0,5 degre). Le maillage ne peut donc que resserrer : il ne
connait pas les cables, et sur J1 il ne donne aucune borne.

Vitesse. Les pas font --pas degres loin des limites, --pas-fin degres dans
les --zone derniers degres ; la duree de chaque pas est la duree minimale
annoncee par la carte multipliee par une allure qui passe de --allure, loin
des limites, a --allure-limite a la limite : le bras ralentit en approchant.

Zero a controler a l'oeil. Tout est compte a partir des zeros enregistres :
si l'un est faux, les bornes sont decalees d'autant sur le bras (le
2026-11-24, le zero de J2 etait faux de 25 degres). Faire d'abord
--zero-seul, regarder que le bras est bien droit, puis lancer le balayage.

Securite. Les mouvements passent par tools/bras.py (commande "bouge") : les
cartes refusent toute cible hors des limites apprises et s'arretent si un
moteur n'avance plus. Ctrl+C (ou "kill" sur le programme) arrete les deux
cartes, les axes restent tenus.
Chaque pose est aussi verifiee par la detection de collision de la webapp
quand elle est disponible. Regles du projet : Jibs present, arret d'urgence
a portee de main.
"""
import argparse
import json
import math
import re
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

import bras as outil_bras
import cinematique

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "logs" / "balayage_encodeurs"
AXES = ("J1", "J2", "J3")
POINTS_PAR_TOUR = 16384.0            # positions des cartes Makerbase, par tour moteur
REDUCTIONS_DEFAUT = {"J1": 36.25, "J2": 88.33, "J3": 36.0}   # firmware/include/config.h
VITESSE_MOTEUR_TR_MIN = 60.0         # MVT_VITESSE_MAX_TR_MIN, pour estimer les durees
ECART_ARRET_DEG = 3.0                # encodeur trop loin de la cible apres un pas : arret
# Axe tenu qui a bouge tout seul entre deux pas de plus que cela : la
# transmission glisse ou le moteur ne tient pas. Arret. (Le 2026-11-24, J2 a
# glisse de 9,6 degres a 55 degres, bras penche, moteur immobile.)
GLISSEMENT_DEG = 2.0
# Axe trouve hors de ses limites au depart : il est ramene RENTREE_DEDANS_DEG
# a l'interieur, s'il n'en est pas a plus de RENTREE_MAX_DEG. Au-dela, la
# lecture est suspecte (zero ou aimant) : le programme ne bouge pas.
RENTREE_DEDANS_DEG = 3.0
RENTREE_MAX_DEG = 20.0


class Arret(Exception):
    """Balayage interrompu ; le message est affiche tel quel."""


# =========================================================================
# Parties sans materiel (testees par tools/test_balayage_encodeurs.py)
# =========================================================================

def reductions_du_firmware(fichier=RACINE / "firmware" / "include" / "config.h"):
    """Reductions de J1 a J3 lues dans la table AXES de config.h."""
    try:
        texte = Path(fichier).read_text()
    except OSError:
        return dict(REDUCTIONS_DEFAUT)
    lues = {nom: float(valeur) for nom, valeur in
            re.findall(r'\{"(J[123])",\s*\d+,\s*\d+,\s*\d+,\s*([0-9.]+)f', texte)}
    return {a: lues.get(a, REDUCTIONS_DEFAUT[a]) for a in AXES}


def bornes(axe, apprises, retrait):
    """Bornes du balayage d'un axe : la plus serree entre la limite apprise
    et le plafond du CAD, moins le retrait. Renvoie (basse, haute, origine)
    ou origine dit quelle borne a servi de chaque cote."""
    i = AXES.index(axe)
    plo, phi = cinematique.plafond_cad(i)
    lo, hi = apprises
    basse, haute = max(lo, plo), min(hi, phi)
    origine = ("limite apprise" if lo >= plo else "plafond du CAD",
               "limite apprise" if hi <= phi else "plafond du CAD")
    basse, haute = basse + retrait, haute - retrait
    if not basse < 0 < haute:
        raise Arret(f"{axe} : bornes incoherentes ({basse:.2f} a {haute:.2f})")
    return basse, haute, origine


def cibles_d_un_cote(borne, pas, pas_fin, zone):
    """Angles de 0 (exclu) jusqu'a la borne (incluse), du cote de la borne :
    tous les "pas" degres, puis tous les "pas_fin" dans la zone d'approche."""
    signe = 1.0 if borne > 0 else -1.0
    fin = abs(borne)
    debut_zone = max(0.0, fin - zone)
    valeurs, a = [], pas
    while a < debut_zone - 1e-9:
        valeurs.append(a)
        a += pas
    a = debut_zone if debut_zone > 0 else pas_fin
    while a < fin - 1e-9:
        if not valeurs or a > valeurs[-1] + 1e-9:
            valeurs.append(a)
        a += pas_fin
    valeurs.append(fin)
    return [round(signe * v, 3) for v in valeurs]


def plan(basse, haute, pas, pas_fin, zone):
    """Suite des cibles : 0 -> haute -> basse -> 0. Renvoie une liste de
    (cible, sens), sens = +1 ou -1 selon la direction d'arrivee."""
    haut = cibles_d_un_cote(haute, pas, pas_fin, zone)
    bas = cibles_d_un_cote(basse, pas, pas_fin, zone)
    etapes = [(c, +1) for c in haut]
    etapes += [(c, -1) for c in reversed(haut[:-1])] + [(0.0, -1)] + [(c, -1) for c in bas]
    etapes += [(c, +1) for c in reversed(bas[:-1])] + [(0.0, +1)]
    return etapes


def allure_du_pas(depart, cible, basse, haute, zone, allure, allure_limite):
    """Facteur de lenteur d'un pas : "allure" loin des limites, puis de plus
    en plus grand jusqu'a "allure_limite" a la limite. Compte le point du
    pas le plus proche d'une limite."""
    distance = min(haute - max(depart, cible), min(depart, cible) - basse)
    if distance >= zone:
        return allure
    return allure_limite + (allure - allure_limite) * max(0.0, distance) / zone


def duree_estimee(etapes, axe, reductions, basse, haute, zone, allure, allure_limite, pause):
    vitesse = VITESSE_MOTEUR_TR_MIN * 6.0 / reductions[axe]     # deg/s de l'articulation
    total, depart = 0.0, 0.0
    for cible, _ in etapes:
        a = allure_du_pas(depart, cible, basse, haute, zone, allure, allure_limite)
        total += (abs(cible - depart) / vitesse + 1.0) * a + pause + 1.5
        depart = cible
    return total


def lire_etat(lignes):
    """{axe: (points moteur, brut encodeur, angle, texte)} depuis les lignes
    "ETAT;J1;moteur 123 points, TENU;encodeur 3557, aimant OK;articulation 0.03 deg"."""
    etat = {}
    for l in lignes:
        champs = l.split(";")
        if len(champs) < 5 or champs[0] != "ETAT" or champs[1] not in AXES:
            continue
        moteur = re.match(r"moteur (-?\d+) points", champs[2].strip())
        encodeur = re.search(r"encodeur (\d+)", champs[3])
        angle = re.match(r"articulation (-?[0-9.]+) deg", champs[4].strip())
        if not (moteur and encodeur and angle):
            raise Arret(f"etat de {champs[1]} illisible ou incomplet : {l}")
        if "INCOHERENT" in l or "LIBRE" in l:
            raise Arret(f"{champs[1]} : {l}")
        etat[champs[1]] = (int(moteur.group(1)), int(encodeur.group(1)), float(angle.group(1)), l)
    return etat


def lire_limites(lignes):
    """{axe: (basse, haute)} depuis "LIMITE;J1;basse -97.48;haute 106.09;plafond +/-180"."""
    limites = {}
    for l in lignes:
        champs = l.split(";")
        if len(champs) >= 4 and champs[0] == "LIMITE" and champs[1] in AXES:
            try:
                limites[champs[1]] = (float(champs[2].split()[1]), float(champs[3].split()[1]))
            except (ValueError, IndexError):
                raise Arret(f"{champs[1]} : limites non apprises sur la carte ({l})")
    return limites


def droite(xs, ys):
    """Moindres carres : y = a + b x. Renvoie (a, b)."""
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx > 0 else 0.0
    return my - b * mx, b


def analyser(mesures, reduction):
    """mesures : liste de dictionnaires {cible, sens, points, angle} dans
    l'ordre du balayage, la premiere etant le depart a zero (sens 0).

    L'angle "moteur" est celui que donnerait le moteur seul, compte depuis
    le depart, avec la reduction du firmware. ecart = encodeur - moteur.
      jeu      : a un meme angle, ecart(sens -) - ecart(sens +) ;
      justesse : moyenne des deux sens, une fois retiree la droite qui
                 passe au mieux (decalage et erreur de reduction)."""
    p0 = mesures[0]["points"]
    for m in mesures:
        m["moteur"] = (m["points"] - p0) * 360.0 / (POINTS_PAR_TOUR * reduction)
        m["ecart"] = m["angle"] - m["moteur"]
    par_cible = {}
    for m in mesures[1:]:
        par_cible.setdefault(m["cible"], {}).setdefault(m["sens"], []).append(m["ecart"])
    lignes = []
    for cible in sorted(par_cible):
        d = par_cible[cible]
        if +1 in d and -1 in d:
            plus, moins = sum(d[+1]) / len(d[+1]), sum(d[-1]) / len(d[-1])
            lignes.append({"angle": cible, "aller": plus, "retour": moins, "jeu": moins - plus,
                           "milieu": (plus + moins) / 2})
    if len(lignes) < 3:
        raise Arret("trop peu d'angles vus dans les deux sens pour conclure")
    a, b = droite([l["angle"] for l in lignes], [l["milieu"] for l in lignes])
    for l in lignes:
        l["justesse"] = l["milieu"] - (a + b * l["angle"])
    jeux = [l["jeu"] for l in lignes]
    pire = max(lignes, key=lambda l: abs(l["justesse"]))
    milieux = [l["milieu"] for l in lignes]
    return {
        "lignes": lignes,
        "jeu_moyen": sum(jeux) / len(jeux), "jeu_min": min(jeux), "jeu_max": max(jeux),
        "justesse_max": abs(pire["justesse"]), "justesse_angle": pire["angle"],
        "justesse_eff": math.sqrt(sum(l["justesse"] ** 2 for l in lignes) / len(lignes)),
        "ecart_min": min(milieux), "ecart_max": max(milieux),
        # L'encodeur avance de (1 + b) degre quand le moteur en annonce 1.
        "pente_pct": 100.0 * b, "reduction": reduction, "reduction_apparente": reduction / (1.0 + b),
    }


def texte_resultat(axe, r, basse, haute):
    lignes = [f"### {axe} : de {basse:.1f} a {haute:.1f} deg",
              "",
              f"- Jeu (ecart entre les deux sens) : {r['jeu_moyen']:.2f} deg en moyenne, "
              f"de {r['jeu_min']:.2f} a {r['jeu_max']:.2f} selon l'angle.",
              f"- Justesse de l'encodeur, droite retiree : {r['justesse_max']:.2f} deg au pire "
              f"(vers {r['justesse_angle']:.0f} deg), {r['justesse_eff']:.2f} deg efficace.",
              f"- Ecart brut encodeur - moteur (moyenne des deux sens) : de {r['ecart_min']:.2f} "
              f"a {r['ecart_max']:.2f} deg sur la course.",
              f"- Pente : l'encodeur avance de {r['pente_pct']:+.2f} % par rapport au moteur "
              f"(reduction du firmware {r['reduction']:g}, reduction vue par l'encodeur "
              f"{r['reduction_apparente']:.2f}).",
              "",
              "| Angle | Ecart a l'aller (+) | Ecart au retour (-) | Jeu | Justesse |",
              "|---:|---:|---:|---:|---:|"]
    lignes += [f"| {l['angle']:.1f} | {l['aller']:.2f} | {l['retour']:.2f} | {l['jeu']:.2f} | "
               f"{l['justesse']:.2f} |" for l in r["lignes"]]
    return "\n".join(lignes)


class BrasSimule:
    """Bras sans materiel, pour --simulation et les tests : meme interface
    que bras.Bras, avec du jeu et des encodeurs un peu faux sur J1 a J3."""
    JEU = {"J1": 0.2, "J2": 2.0, "J3": 0.3}
    FAUX = {"J1": 0.3, "J2": 0.5, "J3": 1.0}          # amplitude du defaut de l'encodeur, deg
    PENTE = {"J1": 0.0, "J2": 0.004, "J3": -0.01}     # erreur de reduction
    LIMITES = {"J1": (-97.48, 106.09), "J2": (-94.49, 94.58), "J3": (-121.56, 117.87)}

    def __init__(self, depart=(10.0, 20.0, -30.0, 5.0, 10.0, 0.0)):
        self.reductions = reductions_du_firmware()
        self.q = list(depart)                 # angles lus (encodeur pour J1 a J3)
        self.moteur = {a: 0.0 for a in AXES}  # angle cote moteur, deg
        for i, a in enumerate(AXES):
            self.moteur[a] = self._moteur_pour(a, self.q[i], +1)
        self.ordres = []                      # (angles demandes, duree) pour les tests
        self.cartes = [self]

    def _encodeur(self, axe, articulation):
        return articulation * (1 + self.PENTE[axe]) + self.FAUX[axe] * math.sin(math.radians(2 * articulation))

    def _moteur_pour(self, axe, lecture, sens):
        """Angle moteur qui amene l'encodeur a "lecture" en arrivant dans ce sens."""
        lo, hi = lecture - 5.0, lecture + 5.0
        for _ in range(60):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if self._encodeur(axe, m) < lecture else (lo, m)
        return (lo + hi) / 2 + sens * self.JEU[axe] / 2

    def diag(self, afficher=False):
        if afficher:
            print("\n".join(self.demander("diag", "DIAG;fin")))

    def _pas_a_pas(self, commande):
        """Seance "jog" du firmware : ne connait que les plafonds."""
        mots = commande.split()
        if mots[0] == "jog":
            self.seance = mots[1]
            return [f"REP;ok;angle {self.q[AXES.index(self.seance)]:.2f};seance sur {self.seance}"]
        if mots[0] == "fin":
            self.seance = None
            return ["REP;ok;angle ?;fin de seance"]
        i = AXES.index(self.seance)
        cible = float(mots[1])
        self.moteur[self.seance] = self._moteur_pour(self.seance, cible, 1 if cible > self.q[i] else -1)
        self.q[i] = cible
        self.ordres.append((commande, None, None))
        return [f"REP;ok;angle {cible:.2f};trajet demande, moteur 100 %"]

    def angles(self):
        return list(self.q)

    def aller(self, angles, duree=None, allure=1.0):
        for i, a in enumerate(angles):
            if a is None:
                continue
            if i < 3:
                lo, hi = self.LIMITES[AXES[i]]
                if not lo <= a <= hi or not lo - 2 <= self.q[i] <= hi + 2:
                    raise outil_bras.Erreur(f"mouvement refuse : {AXES[i]} hors limites")
                if abs(a - self.q[i]) > 1e-9:
                    self.moteur[AXES[i]] = self._moteur_pour(AXES[i], a, 1 if a > self.q[i] else -1)
            self.q[i] = a
        self.ordres.append((list(angles), duree, allure))
        return 0.0

    def demander(self, commande, fin, delai=15.0):
        if commande == "etat":
            return [f"ETAT;{a};moteur {round(self.moteur[a] / 360.0 * self.reductions[a] * POINTS_PAR_TOUR)} "
                    f"points, TENU;encodeur {round((self.q[i] % 360) / 360 * 4096)}, aimant OK;"
                    f"articulation {self.q[i]:.2f} deg" for i, a in enumerate(AXES)] + ["ETAT;fin;diag OK"]
        if commande == "limites":
            return [f"LIMITE;{a};basse {lo:.2f};haute {hi:.2f};plafond +/-180"
                    for a, (lo, hi) in self.LIMITES.items()] + ["LIMITE;fin"]
        if commande == "diag":
            return [f"DIAG;encodeur {a};OK;aimant OK, gain 64 (simule)" for a in AXES] + ["DIAG;fin;OK;simule"]
        if commande.split()[0] in ("jog", "va", "fin"):
            return self._pas_a_pas(commande)
        raise outil_bras.Erreur(f"commande inconnue du bras simule : {commande}")


# =========================================================================
# Balayage
# =========================================================================

def detecteur_de_collision():
    """La fonction collision(q) de la webapp, ou None si elle n'est pas
    disponible (scipy ou maillages absents)."""
    try:
        sys.path.insert(0, str(RACINE / "webapp"))
        from serveur import collisions
        if collisions.active():
            return collisions.collision
    except Exception:
        pass
    return None


class BrasPatient(outil_bras.Bras):
    """bras.Bras, en redemandant "qui" : l'ouverture du port redemarre la
    carte, qui met parfois plus de 4 s a repondre."""

    def __init__(self):
        self.journal = outil_bras.Journal()
        self.cartes = [outil_bras.Carte(*c, self.journal) for c in outil_bras.CARTES]
        time.sleep(4)
        for c in self.cartes:
            for essai in range(4):
                try:
                    qui = c.demander("qui", "QUI;", 3)[-1]
                    break
                except outil_bras.Erreur:
                    if essai == 3:
                        raise
            if not qui.startswith(c.identite):
                raise outil_bras.Erreur(f"carte {c.nom} : mauvaise reponse ({qui})")


def rentrees(angles, apprises):
    """Axes de J1 a J3 hors de leurs limites apprises : {axe: cible} ou la
    cible est RENTREE_DEDANS_DEG a l'interieur. Arret si l'un est trop loin."""
    a_faire = {}
    for axe, angle in zip(AXES, angles):
        lo, hi = apprises[axe]
        if lo <= angle <= hi:
            continue
        dehors = lo - angle if angle < lo else angle - hi
        if dehors > RENTREE_MAX_DEG:
            raise Arret(f"{axe} est a {angle:.1f} deg, {dehors:.1f} deg hors de ses limites ({lo:.1f} a {hi:.1f}) : "
                        f"trop pour le ramener tout seul. Verifier le zero et l'aimant, ou le ramener avec "
                        f"tools/jog.py.")
        a_faire[axe] = lo + RENTREE_DEDANS_DEG if angle < lo else hi - RENTREE_DEDANS_DEG
    return a_faire


class Balayage:
    def __init__(self, bras, args, sortie=print):
        self.bras, self.args, self.dit = bras, args, sortie
        self.principal = bras.cartes[0]
        self.reductions = reductions_du_firmware()
        self.collision = detecteur_de_collision()
        self.mesures = {}
        self.diag = []

    def preparer(self):
        """Diagnostic, limites et plan de chaque axe. Ne bouge pas."""
        self.bras.diag()
        self.diag = [l for l in self.principal.demander("diag", "DIAG;fin") if "gain" in l or "aimant" in l]
        apprises = lire_limites(self.principal.demander("limites", "LIMITE;fin"))
        self.apprises = apprises
        self.depart = self.bras.angles()
        self.a_rentrer = rentrees(self.depart[:3], apprises)
        a = self.args
        self.plans = {}
        for axe in a.axes:
            if axe not in apprises:
                raise Arret(f"{axe} : pas de limites sur la carte")
            basse, haute, origine = bornes(axe, apprises[axe], a.retrait)
            etapes = plan(basse, haute, a.pas, a.pas_fin, a.zone)
            self.plans[axe] = (basse, haute, origine, etapes)
        return apprises

    def decrire(self, apprises):
        a = self.args
        self.dit("Diagnostic des encodeurs :")
        for l in self.diag:
            self.dit("  " + l)
        self.dit("Detection de collision par les maillages : " + ("active" if self.collision else "INDISPONIBLE"))
        self.dit("Pose actuelle : " + " ".join(f"{n} {v:.1f}" for n, v in zip(outil_bras.AXES, self.depart)))
        for axe, cible in self.a_rentrer.items():
            lo, hi = apprises[axe]
            self.dit(f"ATTENTION : {axe} est hors de ses limites apprises ({lo:.2f} a {hi:.2f}). Il sera d'abord "
                     f"ramene a {cible:.2f} deg par le pas a pas du firmware, vers zero.")
        total = 0.0
        for axe, (basse, haute, origine, etapes) in self.plans.items():
            d = duree_estimee(etapes, axe, self.reductions, basse, haute, a.zone, a.allure, a.allure_limite, a.pause)
            total += d
            i = AXES.index(axe)
            self.dit(f"{axe} : balayage de {basse:.2f} ({origine[0]}) a {haute:.2f} ({origine[1]}) ; "
                     f"limites apprises {apprises[axe][0]:.2f} / {apprises[axe][1]:.2f}, plafond du CAD "
                     f"{cinematique.PLAFONDS_CAD[i][0]:.0f} / {cinematique.PLAFONDS_CAD[i][1]:.0f} ; "
                     f"{len(etapes)} pas, environ {d / 60:.0f} min")
        self.dit(f"Pas de {a.pas:g} deg, puis {a.pas_fin:g} deg dans les {a.zone:g} derniers degres ; allure de "
                 f"{a.allure:g} a {a.allure_limite:g} fois la duree minimale. Duree totale : environ "
                 f"{total / 60:.0f} min.")

    def _verifier_pose(self, pose, quoi):
        if self.collision:
            touche = self.collision(pose)
            if touche:
                raise Arret(f"{quoi} : {touche}. Rien n'a bouge pour ce pas.")

    def _mesurer(self, axe, cible, sens):
        time.sleep(self.args.pause)
        lectures = [lire_etat(self.principal.demander("etat", "ETAT;fin"))[axe] for _ in range(2)]
        points = sum(l[0] for l in lectures) / 2
        angle = sum(l[2] for l in lectures) / 2
        if abs(angle - cible) > ECART_ARRET_DEG:
            raise Arret(f"{axe} : encodeur a {angle:.2f} deg pour une cible de {cible:.2f}. Arret.")
        m = {"cible": cible, "sens": sens, "points": points, "brut": lectures[-1][1], "angle": angle}
        self.mesures[axe].append(m)
        return m

    def rentrer(self):
        """Ramene dans leurs limites les axes trouves dehors, un par un, par
        la seance de pas a pas du firmware ("bouge" refuse de partir de la)."""
        for axe, cible in rentrees(self.bras.angles()[:3], self.apprises).items():
            pose = self.bras.angles()
            pose[AXES.index(axe)] = cible
            self._verifier_pose(pose, f"rentree de {axe}")
            self.dit(f"{axe} hors limites : retour a {cible:.2f} deg au pas a pas")
            try:
                for commande in (f"jog {axe}", f"va {cible:.2f}", "fin"):
                    rep = self.principal.demander(commande, "REP;", 60)[-1]
                    if not rep.startswith("REP;ok"):
                        if commande != "fin":
                            self.principal.demander("fin", "REP;", 10)
                        raise Arret(f"rentree de {axe} refusee par la carte ({commande}) : {rep}")
            except KeyboardInterrupt:
                self.principal.arreter()
                raise

    def a_zero(self):
        self.rentrer()
        actuels = self.bras.angles()
        if max(abs(v) for v in actuels) < 0.3:
            return
        self.dit("Mise a zero des six axes depuis " + " ".join(f"{v:.1f}" for v in actuels))
        for k in range(1, 21):       # le trajet est une droite dans l'espace des angles
            self._verifier_pose([v * (1 - k / 20) for v in actuels], "mise a zero")
        self.bras.aller([0.0] * 6, allure=self.args.allure)

    def balayer(self, axe):
        basse, haute, _, etapes = self.plans[axe]
        a, i = self.args, AXES.index(axe)
        self.mesures[axe] = []
        self._mesurer(axe, 0.0, 0)
        depart = 0.0
        for n, (cible, sens) in enumerate(etapes, 1):
            pose = [0.0] * 6
            pose[i] = cible
            self._verifier_pose(pose, f"{axe} a {cible:.1f} deg")
            actuel = lire_etat(self.principal.demander("etat", "ETAT;fin"))[axe][2]
            if abs(actuel - depart) > GLISSEMENT_DEG:
                raise Arret(f"{axe} a bouge tout seul de {actuel - depart:+.1f} deg depuis le dernier pas (encodeur "
                            f"a {actuel:.1f} pour {depart:.1f} demande), moteur tenu : la transmission glisse "
                            f"(courroie, poulie) ou le moteur ne tient pas la charge. Arret avant le pas suivant.")
            lent = allure_du_pas(depart, cible, basse, haute, a.zone, a.allure, a.allure_limite)
            ordre = [None] * 6
            ordre[i] = cible
            self.bras.aller(ordre, allure=lent)
            m = self._mesurer(axe, cible, sens)
            self.dit(f"  {axe} {n:3d}/{len(etapes)}  cible {cible:8.2f}  encodeur {m['angle']:8.2f}  "
                     f"allure x{lent:.1f}")
            depart = cible

    def ecrire(self, debut, resultats, erreur=None):
        dossier = DOSSIER / f"{debut:%Y-%m-%d_%Hh%M}"
        dossier.mkdir(parents=True, exist_ok=True)
        with open(dossier / "mesures.csv", "w") as f:
            f.write("axe,numero,sens,cible_deg,moteur_points,moteur_deg,encodeur_brut,encodeur_deg,ecart_deg\n")
            for axe, mesures in self.mesures.items():
                for n, m in enumerate(mesures):
                    f.write(f"{axe},{n},{m['sens']},{m['cible']:.3f},{m['points']:.1f},"
                            f"{m.get('moteur', float('nan')):.4f},{m['brut']},{m['angle']:.3f},"
                            f"{m.get('ecart', float('nan')):.4f}\n")
        a = self.args
        texte = [f"# Balayage des encodeurs du {debut:%Y-%m-%d a %H:%M}" + (" (SIMULATION)" if a.simulation else ""),
                 "",
                 "Moteur contre encodeur, aller et retour, un axe a la fois, les autres a zero. "
                 "Ecart = angle de l'encodeur - angle que donnerait le moteur seul.",
                 "",
                 f"Reglages : pas {a.pas:g} deg, {a.pas_fin:g} deg dans les {a.zone:g} derniers degres, "
                 f"allure {a.allure:g} a {a.allure_limite:g}, retrait {a.retrait:g} deg.",
                 "", "Diagnostic des encodeurs au depart :", ""]
        texte += ["    " + l for l in self.diag] + [""]
        if erreur:
            texte += [f"**Balayage interrompu : {erreur}**", ""]
        for axe, r in resultats.items():
            texte += [texte_resultat(axe, r, *self.plans[axe][:2]), ""]
        (dossier / "rapport.md").write_text("\n".join(texte))
        resume = {axe: {k: v for k, v in r.items() if k != "lignes"} for axe, r in resultats.items()}
        (dossier / "resume.json").write_text(json.dumps(
            {"date": f"{debut:%Y-%m-%d %H:%M}", "simulation": a.simulation, "diag": self.diag, "axes": resume},
            indent=2) + "\n")
        return dossier


def resume_precedent(simulation, avant):
    """Resume du dernier balayage complet du meme genre fait avant celui-ci."""
    for dossier in sorted(DOSSIER.glob("*/resume.json"), reverse=True):
        if dossier.parent.name >= avant:
            continue
        try:
            r = json.loads(dossier.read_text())
        except (OSError, ValueError):
            continue
        if r.get("simulation") == simulation and r.get("axes"):
            return r
    return None


def main(argv=None):
    p = argparse.ArgumentParser(description="Balayage des encodeurs de J1 a J3 (moteur contre encodeur).")
    p.add_argument("axes", nargs="*", help="J1 J2 J3 (par defaut : les trois)")
    p.add_argument("--verifie", action="store_true", help="ne bouge pas : diagnostic, limites et plan")
    p.add_argument("--zero-seul", action="store_true",
                   help="met le bras a zero et s'arrete : a faire d'abord, pour controler a l'oeil qu'il est droit")
    p.add_argument("--simulation", action="store_true", help="bras simule, sans materiel")
    p.add_argument("--oui", action="store_true", help="ne pas demander de confirmation avant de bouger")
    p.add_argument("--pas", type=float, default=5.0, help="pas loin des limites, en degres (5)")
    p.add_argument("--pas-fin", type=float, default=2.0, help="pas pres des limites (2)")
    p.add_argument("--zone", type=float, default=20.0, help="largeur de la zone d'approche d'une limite (20)")
    p.add_argument("--allure", type=float, default=1.5, help="lenteur loin des limites, 1 = le plus vite (1.5)")
    p.add_argument("--allure-limite", type=float, default=5.0, help="lenteur a la limite (5)")
    p.add_argument("--retrait", type=float, default=0.5, help="degres laisses avant chaque borne (0.5)")
    p.add_argument("--pause", type=float, default=0.5, help="attente avant chaque mesure, en secondes (0.5)")
    args = p.parse_args(argv)
    args.axes = [a.upper() for a in args.axes] or list(AXES)
    if any(a not in AXES for a in args.axes):
        p.error("axes possibles : J1, J2, J3 (les seuls a avoir un encodeur d'articulation)")
    if not (0.2 <= args.pas_fin <= args.pas <= 15 and 1 <= args.allure <= args.allure_limite <= 20
            and 0 <= args.retrait <= 20 and 0 <= args.zone <= 60 and 0 <= args.pause <= 10):
        p.error("reglages hors bornes : 0.2 <= pas-fin <= pas <= 15, 1 <= allure <= allure-limite <= 20, "
                "retrait de 0 a 20, zone de 0 a 60, pause de 0 a 10")
    if args.simulation:
        args.pause = 0.0

    # Ctrl+C, "kill -INT" ou "kill" (TERM) : meme arret propre, y compris quand
    # le programme tourne en arriere-plan, ou le shell fait ignorer SIGINT.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, lambda *_: signal.default_int_handler(signal.SIGINT, None))

    debut = datetime.now()
    resultats, balayage, erreur = {}, None, None
    try:
        bras = BrasSimule() if args.simulation else BrasPatient()
        balayage = Balayage(bras, args)
        apprises = balayage.preparer()
        balayage.decrire(apprises)
        if args.verifie:
            print("Verification seule : rien n'a bouge.")
            return 0
        if not args.simulation and not args.oui:
            print("\nLe bras va " + ("rentrer dans ses limites, " if balayage.a_rentrer else "") +
                  ("se mettre a zero.\n" if args.zero_seul else
                   "se mettre a zero puis balayer " + ", ".join(args.axes) + " jusqu'aux bornes ci-dessus.\n") +
                  "Etes-vous a cote du bras, arret d'urgence a portee de main, rien dans son volume ?")
            if input("Taper oui pour lancer : ").strip().lower() != "oui":
                print("Abandon : rien n'a bouge.")
                return 1
        balayage.a_zero()
        if args.zero_seul:
            print("Bras a zero d'apres les encodeurs : " + " ".join(f"{v:.2f}" for v in bras.angles()) +
                  "\nEst-il bien droit ? Sinon un zero est faux : le refaire (tools/jog.py, touche z) avant "
                  "tout balayage.")
            return 0
        for axe in args.axes:
            print(f"Balayage de {axe}")
            balayage.balayer(axe)
            resultats[axe] = analyser(balayage.mesures[axe], balayage.reductions[axe])
            print(texte_resultat(axe, resultats[axe], *balayage.plans[axe][:2]).split("\n\n| Angle")[0])
    except (Arret, outil_bras.Erreur) as e:
        erreur = str(e)
    except KeyboardInterrupt:
        erreur = "arret demande (Ctrl+C)"
        if balayage is not None and not args.simulation:
            for c in balayage.bras.cartes:
                c.arreter()
    if balayage is not None and balayage.mesures:
        dossier = balayage.ecrire(debut, resultats, erreur)
        print(f"\nMesures et rapport : {dossier}")
        avant = resume_precedent(args.simulation, dossier.name)
        if avant and resultats:
            print(f"Par rapport au balayage du {avant['date']} :")
            for axe, r in resultats.items():
                ancien = avant["axes"].get(axe)
                if ancien:
                    print(f"  {axe} : jeu {ancien['jeu_moyen']:.2f} -> {r['jeu_moyen']:.2f} deg ; justesse au pire "
                          f"{ancien['justesse_max']:.2f} -> {r['justesse_max']:.2f} deg ; pente "
                          f"{ancien['pente_pct']:+.2f} -> {r['pente_pct']:+.2f} %")
    if erreur:
        print(f"\nBALAYAGE INTERROMPU : {erreur}\nLes axes restent tenus la ou ils sont.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

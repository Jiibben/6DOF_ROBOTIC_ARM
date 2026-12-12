"""Faux bras : simule une carte (principale ou servos) derriere le meme
protocole serie que le vrai firmware. Sert a faire tourner l'application
sans materiel, et a essayer la loi de suivi du mode "flux" avant de la
flasher.

Ce qui est simule :
  - les commandes qui, diag, etat, limites, flux, c, stop ;
  - la mecanique d'un axe : un moteur qui suit sa consigne avec sa vitesse
    et sa rampe (comme une carte Makerbase en F5 ou un ST3215), puis, en
    option, du jeu, un encodeur d'articulation faux et bruite ;
  - la loi de suivi du mode flux, ecrite ici comme dans le firmware
    (firmware/src/flux.cpp et firmware_servos/src/flux.cpp) : memes noms,
    memes reglages. Si on change l'une, changer l'autre.
"""
import math
import random
import time
from collections import deque

# Reglages du mode flux : memes noms et memes valeurs que dans les config.h.
FLUX_PERIODE_MS = 20
FLUX_RETARD_MS = 100          # les consignes sont jouees avec ce retard (aligne sur les cartes)
FLUX_AVANCE_MS = 60           # cible envoyee au moteur : la consigne dans 60 ms
FLUX_SILENCE_MS = 400         # sans consigne du PC : arret et tenue
FLUX_GAIN_SUIVI = 6.0         # 1/s : vitesse ajoutee par unite d'ecart
FLUX_GAIN_CORRECTION = 2.0    # 1/s : rattrapage continu d'apres l'encodeur
# Carte principale : rattrapage permanent d'apres l'encodeur de
# l'articulation ; au-dela du maximum, moteur et encodeur divergent (arret).
# Servos : rattrapage a l'arret seulement (frottements), plafonne.
FLUX_BANDE_CORRECTION = {True: 0.10, False: 0.15}   # deg : ecart ignore
FLUX_CORRECTION_MAX = {True: 12.0, False: 3.0}      # deg
FLUX_ECART_DEPART = 2.0       # deg : la premiere consigne doit etre ici
FLUX_ERREUR_MAX = 5.0         # deg : ecart consigne / mesure = arret
FLUX_SURVITESSE = 1.25        # consigne refusee au-dela de vmax x ce facteur
FLUX_TELEMETRIE_TOUS_LES = 2  # une ligne "T;" tous les 2 cycles (25 Hz)
# Anti stick-slip, servos seulement (firmware_servos/include/config.h) :
FLUX_FROTTEMENT_DEG = 0.0     # deg : 0 = neutralise (voir firmware_servos/include/config.h)
FLUX_RECUL_TOLERE_PAS = 0     # pas : 0 = neutralise
FLUX_VITESSE_MIN_PAS = 20     # pas/s : vitesse plancher envoyee (valeur d'origine du firmware)


class Axe:
    """Un axe simule. Unites internes : "points" du moteur."""

    def __init__(self, nom, points_par_deg, vmax_deg_s, rampe_deg_s2, limites, plafond,
                 angle=0.0, jeu=0.0, faussete=0.0, bruit=0.0, pas_encodeur=0.0, quantum=1.0,
                 pas_vitesse=1.0, collage=0.0):
        self.nom = nom
        self.k = points_par_deg          # points moteur par degre d'articulation
        self.vmax = vmax_deg_s * self.k  # points/s
        self.rampe = rampe_deg_s2 * self.k
        self.limites, self.plafond = list(limites), plafond
        self.jeu, self.faussete, self.bruit, self.pas_encodeur = jeu, faussete, bruit, pas_encodeur
        self.quantum = quantum            # grain de la vitesse (points/s) ; aussi la plus petite
        self.pas_vitesse = pas_vitesse    # variation maximale de la vitesse par cycle (deg/s)
        self.collage = collage            # points : le moteur s'arrete a cette distance (frottements)
        self.bande = 20.0 if quantum > 100 else 1.0   # FLUX_BANDE_POINTS / FLUX_BANDE_PAS
        self.pos = angle * self.k         # position du moteur
        self.vel = 0.0
        self.sortie = angle               # angle reel de l'articulation
        self.cible, self.vitesse = self.pos, 0.0

    def ordre(self, cible, vitesse):
        vitesse = round(min(vitesse, self.vmax) / self.quantum) * self.quantum
        self.cible, self.vitesse = cible, max(self.quantum, vitesse)

    def avancer(self, h):
        reste = self.cible - self.pos
        if abs(reste) <= self.collage and abs(self.vel) < self.rampe * h * 2:
            self.vel = 0.0
        else:
            sens = 1.0 if reste > 0 else -1.0
            voulu = sens * min(self.vitesse, math.sqrt(2 * self.rampe * abs(reste)))
            self.vel += max(-self.rampe * h, min(self.rampe * h, voulu - self.vel))
            suivant = self.pos + self.vel * h
            if (self.cible - suivant) * sens <= 0:
                suivant, self.vel = self.cible, 0.0
            self.pos = suivant
        moteur = self.pos / self.k
        if moteur - self.sortie > self.jeu / 2:
            self.sortie = moteur - self.jeu / 2
        elif moteur - self.sortie < -self.jeu / 2:
            self.sortie = moteur + self.jeu / 2

    def mesure(self):
        """Angle vu par le capteur de l'articulation (degres)."""
        a = self.sortie + self.faussete * math.sin(math.radians(self.sortie))
        if self.bruit:
            a += random.gauss(0, self.bruit)
        if self.pas_encodeur:
            a = round(a / self.pas_encodeur) * self.pas_encodeur
        return a


class Suivi:
    """Loi de suivi du mode flux, pour les axes d'une carte.

    Les consignes "c t a1 a2 a3" arrivent du PC avec leur instant t (ms).
    Elles sont rangees dans un tampon et jouees FLUX_RETARD_MS plus tard,
    avec interpolation : les irregularites de la liaison USB disparaissent.
    A chaque cycle, pour chaque axe :
      - le moteur recoit comme cible la consigne de dans FLUX_AVANCE_MS, et
        comme vitesse celle de la consigne, corrigee de l'ecart de position
        (il ne rattrape donc jamais sa cible : pas d'a-coups) ;
      - l'ecart entre la consigne et le capteur de l'articulation est
        rattrape en continu, lentement, par un decalage de la cible.
    """

    def __init__(self, axes, capteur_separe):
        self.axes = axes
        self.capteur_separe = capteur_separe  # vrai : encodeur d'articulation distinct du moteur
        self.tampon = deque(maxlen=32)
        self.decalage = None      # horloge locale - horloge du PC (ms)
        self.dernier_recu = 0.0
        self.correction = [0.0] * len(axes)
        self.vitesse = [0.0] * len(axes)   # derniere vitesse envoyee (deg/s)
        self.base_moteur = [a.pos / a.k for a in axes]
        self.base_mesure = [a.mesure() for a in axes]
        self.cycles = 0

    def consigne(self, t, angles, maintenant):
        """Range une consigne. Renvoie "" ou la raison d'un refus (= arret)."""
        for i, (a, axe) in enumerate(zip(angles, self.axes)):
            if not axe.limites[0] <= a <= axe.limites[1]:
                return f"{axe.nom} : consigne {a:.2f} hors limites"
            if not self.tampon and abs(a - self.base_mesure[i]) > FLUX_ECART_DEPART:
                return f"{axe.nom} : premiere consigne a {a - self.base_mesure[i]:.2f} deg de la position"
        if self.tampon:
            t0, a0 = self.tampon[-1]
            if t <= t0:
                return ""  # doublon ou retour en arriere : ignore
            for a, b, axe in zip(angles, a0, self.axes):
                if abs(a - b) / (t - t0) * 1000.0 > axe.vmax / axe.k * FLUX_SURVITESSE + 0.5:
                    return f"{axe.nom} : consigne trop rapide"
        self.tampon.append((t, list(angles)))
        ecart = maintenant - t
        self.decalage = ecart if self.decalage is None else min(self.decalage + 0.002, ecart)
        self.dernier_recu = maintenant
        return ""

    def _reference(self, t):
        pts = self.tampon
        if t <= pts[0][0]:
            return list(pts[0][1])
        for (t0, a0), (t1, a1) in zip(pts, list(pts)[1:]):
            if t <= t1:
                f = (t - t0) / (t1 - t0)
                return [x + f * (y - x) for x, y in zip(a0, a1)]
        return list(pts[-1][1])

    def cycle(self, maintenant):
        """Un cycle de suivi. Renvoie (raison d'arret ou "", ligne de telemetrie ou None)."""
        if not self.tampon:
            return "", None
        if maintenant - self.dernier_recu > FLUX_SILENCE_MS:
            return "silence du PC", None
        t = maintenant - self.decalage - FLUX_RETARD_MS
        dt = FLUX_PERIODE_MS / 1000.0
        ref = self._reference(t)
        suite = self._reference(t + FLUX_PERIODE_MS)
        avance = self._reference(t + FLUX_AVANCE_MS)
        mesures = []
        for i, axe in enumerate(self.axes):
            mesure = axe.mesure()
            moteur = axe.pos / axe.k
            mesures.append(mesure)
            ecart = ref[i] - mesure
            if abs(ecart) > FLUX_ERREUR_MAX:
                return f"{axe.nom} : ecart de {ecart:.2f} deg entre la consigne et la mesure", None
            # Rattrapage continu d'apres le capteur de l'articulation.
            immobile = suite[i] == ref[i] and avance[i] == ref[i]
            maxi = FLUX_CORRECTION_MAX[self.capteur_separe]
            if abs(ecart) > FLUX_BANDE_CORRECTION[self.capteur_separe] and (self.capteur_separe or immobile):
                self.correction[i] += FLUX_GAIN_CORRECTION * ecart * dt
            if self.capteur_separe and abs(self.correction[i]) > maxi:
                return f"{axe.nom} : moteur et encodeur divergent de {self.correction[i]:.1f} deg", None
            self.correction[i] = max(-maxi, min(maxi, self.correction[i]))

            # Position du moteur voulue maintenant et dans FLUX_AVANCE_MS,
            # en degres d'articulation cote moteur.
            def cote_moteur(angle):
                return self.base_moteur[i] + angle - self.base_mesure[i] + self.correction[i]
            ecart_moteur = cote_moteur(ref[i]) - moteur
            v_ref = (suite[i] - ref[i]) / dt
            v = v_ref + FLUX_GAIN_SUIVI * ecart_moteur
            cible = cote_moteur(avance[i])
            if (cible - moteur) * v <= 0:
                v = 0.0   # la cible est de l'autre cote : vitesse minimale
            if not self.capteur_separe and not immobile and abs(v) > 1.0:
                cible += math.copysign(FLUX_FROTTEMENT_DEG, v)   # anti stick-slip (servos)
            v = max(self.vitesse[i] - axe.pas_vitesse, min(self.vitesse[i] + axe.pas_vitesse, abs(v)))
            v = min(v, axe.vmax / axe.k)
            self.vitesse[i] = v
            if immobile and abs(cible - moteur) * axe.k <= axe.bande:
                self.vitesse[i] = 0.0
                continue   # en place : rien a envoyer
            if not self.capteur_separe:
                # Servos : pas de va-et-vient pour un petit recul, et vitesse plancher.
                ecart_pas = cible * axe.k - axe.pos
                if not immobile and ecart_pas != 0 and abs(ecart_pas) <= FLUX_RECUL_TOLERE_PAS \
                        and (ecart_pas > 0) != (v > 0):
                    cible = axe.pos / axe.k
                v = max(v, FLUX_VITESSE_MIN_PAS / axe.k)
            axe.ordre(cible * axe.k, v * axe.k)
        self.cycles += 1
        if self.cycles % FLUX_TELEMETRIE_TOUS_LES:
            return "", None
        tampon = self.tampon[-1][0] - t
        return "", "T;%d;%s;%d;0" % (t, ";".join("%.2f" % m for m in mesures), tampon)


class FauxBras:
    """Une carte simulee. ecrire() recoit une ligne de commande, lire()
    renvoie les lignes de reponse disponibles."""

    def __init__(self, nom, identite, axes, capteur_separe, horloge=time.monotonic):
        self.nom, self.identite, self.axes = nom, identite, axes
        self.capteur_separe = capteur_separe
        self.horloge = horloge
        self.sortie = []
        self.suivi = None
        self.temps = horloge()       # instant jusqu'ou la simulation a avance
        self.prochain_cycle = 0.0
        self.diag_ok = True

    # -- protocole --

    def ecrire(self, ligne):
        self._avancer()
        ligne = ligne.strip()
        if self.suivi is not None:
            if ligne.startswith("c "):
                try:
                    mots = ligne.split()
                    t, angles = float(mots[1]), [float(m) for m in mots[2:2 + len(self.axes)]]
                    assert len(angles) == len(self.axes)
                except (ValueError, IndexError, AssertionError):
                    return self._fin_flux(False, "consigne illisible")
                raison = self.suivi.consigne(t, angles, self.temps * 1000.0)
                if raison:
                    self._fin_flux(False, raison)
            else:
                self._fin_flux(ligne == "stop", "flux termine" if ligne == "stop" else
                               "commande recue pendant le flux")
            return
        if ligne == "qui":
            self.sortie.append("QUI;" + self.identite)
        elif ligne == "diag":
            self.diag_ok = True
            for a in self.axes:
                self.sortie.append(f"DIAG;{a.nom} (simule);OK;axe {a.mesure():.2f} deg, tenu")
            self.sortie.append("DIAG;fin;OK;0 erreur(s), 0 avertissement(s)")
        elif ligne == "etat":
            for a in self.axes:
                self.sortie.append(f"ETAT;{a.nom};simule, TENU;;articulation {a.mesure():.2f} deg")
            self.sortie.append("ETAT;fin;diag " + ("OK" if self.diag_ok else "PAS OK"))
        elif ligne == "limites":
            for a in self.axes:
                self.sortie.append(f"LIMITE;{a.nom};basse {a.limites[0]:.2f};haute {a.limites[1]:.2f};"
                                   f"plafond +/-{a.plafond:.0f}")
            self.sortie.append("LIMITE;fin")
        elif ligne == "flux":
            self.suivi = Suivi(self.axes, self.capteur_separe)
            self.prochain_cycle = self.temps
            self._rep(True, "flux actif, retard %d ms" % FLUX_RETARD_MS)
        elif ligne == "stop":
            self._rep(True, "pas de flux en cours")
        elif ligne:
            self.sortie.append("commandes : qui | diag | etat | limites | flux | c | stop")

    def lire(self):
        self._avancer()
        lignes, self.sortie = self.sortie, []
        return lignes

    def fermer(self):
        pass

    # -- interne --

    def _rep(self, ok, detail):
        angles = ", ".join(f"{a.nom} {a.mesure():.2f}" for a in self.axes)
        self.sortie.append(f"REP;{'ok' if ok else 'refus'};{angles};{detail}")

    def _fin_flux(self, ok, detail):
        for a in self.axes:   # arret et tenue sur place
            a.ordre(a.pos, a.vmax)
            a.vel = 0.0
        self.suivi = None
        self._rep(ok, detail if ok else "ARRET : " + detail)

    def _avancer(self):
        """Avance la simulation jusqu'a l'heure actuelle, par pas de 2 ms."""
        maintenant = self.horloge()
        h = 0.002
        while self.temps + h <= maintenant:
            self.temps += h
            for a in self.axes:
                a.avancer(h)
            if self.suivi is not None and self.temps >= self.prochain_cycle:
                self.prochain_cycle += FLUX_PERIODE_MS / 1000.0
                raison, ligne = self.suivi.cycle(self.temps * 1000.0)
                if raison:
                    self._fin_flux(False, raison)
                elif ligne:
                    self.sortie.append(ligne)


def bras_simule(angles=(0.0,) * 6, limites=None, realiste=False, horloge=time.monotonic):
    """Les deux cartes simulees, dans l'ordre (principale, servos).
    realiste : ajoute du jeu, des encodeurs faux et du bruit (ordres de
    grandeur releves sur le bras)."""
    from .modele import cinematique
    lim = limites or cinematique.LIMITES
    reductions = (36.25, 88.33, 36.0)
    vmax_tr_min = (120, 75, 150)      # firmware/include/config.h, vMaxTrMin
    defauts = [dict(jeu=0.2, faussete=1.0, bruit=0.03), dict(jeu=2.0, faussete=1.5, bruit=0.03),
               dict(jeu=0.3, faussete=3.0, bruit=0.03)] if realiste else [{}, {}, {}]
    principal = [Axe(f"J{i + 1}", reductions[i] * 16384 / 360.0, vmax_tr_min[i] * reductions[i] ** -1 * 6.0,
                     1000.0 * 6.0 / reductions[i], lim[i], (180, 95, 130)[i], angles[i],
                     pas_encodeur=360 / 4096 if realiste else 0.0, quantum=16384 / 60.0,
                     pas_vitesse=3 * 6.0 / reductions[i], **defauts[i]) for i in range(3)]
    servos = [Axe(f"J{i + 1}", 4096 / 360.0, 700 * 360 / 4096.0, 2500.0, lim[i], (180, 93, 180)[i - 3],
                  angles[i], pas_encodeur=360 / 4096 if realiste else 0.0, quantum=1.0,
                  pas_vitesse=3.5, collage=6.0 if realiste and i == 3 else 0.0) for i in range(3, 6)]
    return (FauxBras("principal", "bras6dof-principal simule", principal, True, horloge),
            FauxBras("servos", "bras6dof-servos simule", servos, False, horloge))

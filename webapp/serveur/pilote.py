"""Pilote du bras : possede les deux liaisons (vraies cartes ou faux bras),
genere les consignes a 50 Hz et les envoie en mode "flux".

Etats de la liaison :
    deconnecte -> connexion -> repos -> activation -> actif
"repos" : cartes connues, rien n'est envoye sauf "etat" ; le bras est tenu
par ses cartes. "actif" : mode flux, une consigne par carte toutes les
20 ms, meme a l'arret (elle sert aussi de signe de vie).

Mouvements en mode actif :
    tenue        la consigne ne bouge pas
    poursuite    chaque axe rejoint sa cible (curseurs, jog articulaire)
    jog          l'outil suit une vitesse cartesienne (jog cartesien), ou
                 rejoint un point vise en gardant son orientation (outil
                 deplace a la souris dans la vue 3D)
    trajectoire  trajet planifie (planif.py), avec pause, reprise, allure
"""
import gc
import math
import threading
import time
from collections import deque
from datetime import datetime

import numpy as np

from . import cadence, collisions, faux_bras, modele, planif, reglages
from .liaison import PortSerie
from .modele import cinematique
from .planif import ErreurTrajet

DT = reglages.PERIODE_S
N_LISSAGE = 10          # moyenne glissante sur la poursuite et le jog (0,2 s)
RAMPE_TAUX_S = 0.9      # duree d'une pause ou d'une reprise
FREINAGE = 0.8          # part de l'acceleration maximale utilisee pour freiner
ACCEL_OUTIL_MM_S2 = 160.0
ACCEL_ROTATION_DEG_S2 = 90.0
LONGUEUR_ROTATION_MM = 150.0   # poids des rotations dans la jacobienne
SEUIL_SINGULARITE = 0.9        # plus petite valeur singuliere acceptee (mm/deg)
# Point vise : sans progres de VISEE_PROGRES_MM en VISEE_DELAI_S, l'outil
# n'y arrivera pas (limite d'un axe ou singularite sur le chemin) : arret.
VISEE_PROGRES_MM = 0.5
VISEE_DELAI_S = 1.5
VISEE_TOLERANCE_MM = 0.05      # arrive : outil a moins de cela du point vise
VISEE_AVANCE_MAX_MM = 8.0      # avance maximale du point ideal sur l'outil


class Refus(Exception):
    """Ordre refuse ; le message est affiche tel quel."""


class Pilote(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.verrou = threading.RLock()
        self.en_marche = True
        self.cartes = []            # dictionnaires : nom, liaison, axes, identite, vue
        self.liaison = None         # "simulation" ou "reel"
        self.etat = "deconnecte"
        self.depuis = 0.0           # instant d'entree dans l'etat
        self.limites = [tuple(l) for l in cinematique.LIMITES]
        self.q_mes = np.zeros(6)
        self.q_ref = np.zeros(6)
        self.mouvement = "tenue"
        self.allure = 0.5
        self.messages = deque(maxlen=300)
        self.numero_message = 0
        self.journal = None
        self.telemetrie = None      # fichier CSV : consigne et mesure a chaque cycle actif
        self.ecart = np.zeros(6)
        self.singulier = False
        self.historique = deque(maxlen=100)  # (t_ms, consigne) pour l'ecart de suivi
        # Chemin parcouru par l'outil (mesure) et trajet prevu, pour la vue 3D.
        self.trace, self.trace_total, self.trace_serie = deque(maxlen=6000), 0, 0
        self.prevu, self.prevu_version = None, 0
        self.t0 = 0.0
        self.t_cycle = 0.0          # instant prevu du cycle en cours
        # Diagnostic de cadence (voir serveur/cadence.py) : periodes de cycle par
        # mouvement, arrivees des lignes T; par carte, pauses du ramasse-miettes.
        self.cadence, self.cadence_T, self.pauses_gc = {}, {}, []
        self.cycles_csv = None      # logs/cycles_AAAA-MM-JJ.csv : temps de chaque cycle actif
        self.diag_csv = {}          # logs/diag_<carte>_AAAA-MM-JJ.csv : lignes "D;" des cartes
        self._dernier_debut = None
        self._t_ecriture = 0.0      # duree des ecritures serie du cycle en cours
        self._t_gc = None
        gc.callbacks.append(self._noter_gc)
        self._raz_mouvement()

    # ------------------------------------------------------------ messages

    def note(self, niveau, texte):
        """niveau : info, ok, avert, erreur."""
        with self.verrou:
            self.numero_message += 1
            self.messages.append({"n": self.numero_message, "niveau": niveau, "texte": texte,
                                  "heure": datetime.now().strftime("%H:%M:%S")})
        self._journal(f"[{niveau}] {texte}")

    def _journal(self, texte):
        try:
            if self.journal is None:
                reglages.DOSSIER_JOURNAUX.mkdir(exist_ok=True)
                self.journal = open(reglages.DOSSIER_JOURNAUX / f"webapp_{datetime.now():%Y-%m-%d}.log", "a")
            self.journal.write(f"{datetime.now():%H:%M:%S.%f}"[:-3] + " " + texte + "\n")
            self.journal.flush()
        except OSError:
            pass

    def _noter_telemetrie(self, t_ms):
        """Une ligne par cycle actif dans logs/telemetrie_AAAA-MM-JJ.csv : consigne
        envoyee, derniere mesure recue des cartes, ecart de suivi (mesure moins
        consigne du meme instant). Sert a analyser un trajet apres coup."""
        try:
            if self.telemetrie is None:
                reglages.DOSSIER_JOURNAUX.mkdir(exist_ok=True)
                chemin = reglages.DOSSIER_JOURNAUX / f"telemetrie_{datetime.now():%Y-%m-%d}.csv"
                nouveau = not chemin.exists()
                self.telemetrie = open(chemin, "a")
                if nouveau:
                    self.telemetrie.write("heure;t_ms;mouvement;" + ";".join(
                        f"{genre}{i}" for genre in ("ref", "mes", "ecart") for i in range(1, 7)) + "\n")
            valeurs = list(self.q_ref) + list(self.q_mes) + list(self.ecart)
            self.telemetrie.write(f"{datetime.now():%H:%M:%S.%f}"[:-3] + f";{t_ms};{self.mouvement};" +
                                  ";".join("%.3f" % v for v in valeurs) + "\n")
        except OSError:
            pass

    def _noter_diag(self, carte, ligne):
        """Lignes "D;" (diagnostic du flux, une par cycle de carte), recopiees telles
        quelles dans logs/diag_<carte>_AAAA-MM-JJ.csv avec l'heure et le mouvement.
        Pas de flush par ligne. Un firmware sans diagnostic n'en envoie aucune."""
        try:
            f = self.diag_csv.get(carte["nom"])
            if f is None:
                reglages.DOSSIER_JOURNAUX.mkdir(exist_ok=True)
                chemin = reglages.DOSSIER_JOURNAUX / f"diag_{carte['nom']}_{datetime.now():%Y-%m-%d}.csv"
                nouveau = not chemin.exists()
                f = self.diag_csv[carte["nom"]] = open(chemin, "a")
                if nouveau:
                    par_axe = (("mot", "enc", "res", "vit", "cor", "ech", "lu") if carte["nom"] == "principal"
                               else ("pos", "but", "vit", "vservo", "charge", "ech"))
                    f.write("heure;mouvement;t_ms;us;" + ";".join(
                        f"{c}{i + 1}" for i in carte["axes"] for c in par_axe) + "\n")
            f.write(f"{datetime.now():%H:%M:%S.%f}"[:-3] + f";{self.mouvement};{ligne[2:]}\n")
        except OSError:
            pass

    # ------------------------------------------------------- ordres (API)

    def connecter(self, mode):
        with self.verrou:
            if self.etat != "deconnecte":
                raise Refus("deja connecte : deconnecter d'abord")
            if mode == "simulation":
                faux = faux_bras.bras_simule(angles=reglages.POSE_TRAVAIL)
                liaisons = list(faux)
            elif mode == "reel":
                liaisons = []
                try:
                    for nom, port, _, _ in reglages.CARTES:
                        liaisons.append(PortSerie(port, reglages.DEBIT, nom))
                except Exception as e:
                    for l in liaisons:
                        l.fermer()
                    raise Refus(f"carte {nom} injoignable ({e}). Branchee ? Un autre programme "
                                f"(tools/bras.py, tools/jog.py) utilise-t-il le port ?")
            else:
                raise Refus("mode inconnu")
            self.cartes = [{"nom": c[0], "liaison": l, "axes": c[3], "identite": c[2], "vue": False,
                            "limites": 0, "rep": None}
                           for c, l in zip(reglages.CARTES, liaisons)]
            self.liaison = mode
            self.limites = [tuple(l) for l in cinematique.LIMITES]
            self._changer_etat("connexion")
            self.note("info", "Connexion " + ("au bras simule" if mode == "simulation" else "aux cartes") + "...")
            # Prepare maintenant (une seconde), pas pendant le premier mouvement.
            self.note("info", "Detection de collision " + collisions.charger(verifier_fichiers=True) + ".")

    def deconnecter(self):
        with self.verrou:
            if self.etat == "actif" and self.mouvement != "tenue":
                raise Refus("le bras bouge : l'arreter d'abord")
            if self.etat in ("actif", "activation"):
                self._envoyer_a_tous("stop")
            for c in self.cartes:
                c["liaison"].fermer()
            self.cartes, self.liaison = [], None
            self._changer_etat("deconnecte")
            self.note("info", "Deconnecte.")

    def diagnostic(self):
        with self.verrou:
            if self.etat != "repos":
                raise Refus("diagnostic possible seulement au repos (connecte, non active)")
            self._envoyer_a_tous("diag")
            self.note("info", "Autodiagnostic demande aux cartes.")

    def activer(self):
        with self.verrou:
            if self.etat != "repos":
                raise Refus("il faut etre connecte et au repos pour activer")
            for c in self.cartes:
                c["rep"] = None
            self._envoyer_a_tous("flux")
            self._changer_etat("activation")

    def desactiver(self):
        with self.verrou:
            if self.etat != "actif":
                raise Refus("le bras n'est pas actif")
            if self.mouvement != "tenue":
                raise Refus("le bras bouge : l'arreter d'abord")
            self._envoyer_a_tous("stop")
            self._changer_etat("repos")
            self.note("info", "Flux arrete. Le bras reste tenu par ses cartes.")

    def arret_immediat(self):
        """Arret net : les cartes stoppent les moteurs et les tiennent."""
        with self.verrou:
            if self.etat in ("actif", "activation"):
                self._envoyer_a_tous("stop")
                self._changer_etat("repos")
                self._raz_mouvement()
                self.note("avert", "ARRET immediat demande. Le bras reste tenu.")

    def effacer_trace(self):
        with self.verrou:
            self.trace.clear()
            self.trace_total = 0
            self.trace_serie += 1
            self.prevu = None
            self.prevu_version += 1

    def trace_depuis(self, serie, total):
        """Points de la trace ajoutes depuis (serie, total) : (serie, total, points)."""
        with self.verrou:
            if serie != self.trace_serie:
                total = 0
            manque = self.trace_total - total
            points = list(self.trace)[-manque:] if manque > 0 else []
            return self.trace_serie, self.trace_total, points

    def regler_allure(self, valeur):
        with self.verrou:
            self.allure = min(1.0, max(0.05, float(valeur)))

    def cible_articulaire(self, q):
        """Les axes rejoignent ces angles (curseurs). None = inchange."""
        with self.verrou:
            self._exiger_actif()
            if self.mouvement not in ("tenue", "poursuite"):
                raise Refus("un autre mouvement est en cours")
            cible = np.array([c if v is None else float(v) for c, v in zip(self.cible, q)])
            cible = np.array([min(hi, max(lo, v)) for v, (lo, hi) in zip(cible, self.limites)])
            try:
                planif.verifier_espace(cible, "cible")
            except ErreurTrajet as e:
                raise Refus(str(e))
            self.cible = cible
            self.jog_axe = None
            self.mouvement = "poursuite"

    def jog_articulaire(self, axe, sens):
        """A rappeler tant que le bouton est tenu ; sens 0 = relache."""
        with self.verrou:
            self._exiger_actif()
            if self.mouvement not in ("tenue", "poursuite"):
                raise Refus("un autre mouvement est en cours")
            if sens == 0:
                return self._fin_jog_articulaire()
            self.cible = self.p.copy()
            self.cible[axe] = self.limites[axe][1 if sens > 0 else 0]
            self.jog_axe, self.jog_vu = axe, time.monotonic()
            self.mouvement = "poursuite"

    def jog_cartesien(self, vecteur, repere):
        """vecteur : 6 valeurs entre -1 et 1 (x y z rx ry rz). A rappeler
        tant que le bouton est tenu ; vecteur nul = relache."""
        with self.verrou:
            self._exiger_actif()
            if self.mouvement not in ("tenue", "jog"):
                raise Refus("un autre mouvement est en cours")
            v = np.clip(np.array(vecteur, dtype=float), -1, 1)
            if self.mouvement == "tenue":
                if not v.any():
                    return
                self.jog_pos, self.jog_R = modele.directe(self.p)
                self.torseur = np.zeros(6)
                self.mouvement = "jog"
            self.jog_but = None
            self.torseur_cible = v * np.array([reglages.JOG_VITESSE_MM_S] * 3 + [reglages.JOG_ROTATION_DEG_S] * 3)
            self.jog_repere = "outil" if repere == "outil" else "monde"
            self.jog_vu = time.monotonic()

    def viser_outil(self, position):
        """L'outil rejoint ce point (mm) en gardant son orientation. Peut
        etre rappele a tout moment avec un autre point : l'outil change de
        direction en douceur (outil deplace a la souris). Sans rappel, il va
        jusqu'au dernier point donne.

        Si le point ne peut pas etre atteint, l'outil va aussi loin que
        possible vers lui en ligne droite, et la raison est renvoyee. Refus
        s'il ne peut pas avancer du tout dans cette direction."""
        with self.verrou:
            self._exiger_actif()
            if self.mouvement not in ("tenue", "jog"):
                raise Refus("un autre mouvement est en cours")
            but = np.array([float(v) for v in position])
            if but.shape != (3,) or not np.isfinite(but).all():
                raise Refus("point vise mal forme")
            depart, R = modele.directe(self.p)
            if self.mouvement == "jog":
                R = self.jog_R

            def obstacle(point):
                try:
                    planif.verifier_espace(planif.inverse_proche(point, R, list(self.p), self.limites),
                                           "point vise")
                except ErreurTrajet as e:
                    return str(e)

            limite = obstacle(but)
            if limite:
                bas, haut = 0.0, 1.0   # part du trajet depuis l'outil : faisable, infaisable
                for _ in range(7):
                    milieu = (bas + haut) / 2
                    if obstacle(depart + milieu * (but - depart)):
                        haut = milieu
                    else:
                        bas = milieu
                if bas * np.linalg.norm(but - depart) < 0.5:
                    raise Refus(limite)
                but = depart + bas * (but - depart)
            if self.mouvement == "tenue":
                self.jog_pos, self.jog_R = modele.directe(self.p)
                self.torseur = np.zeros(6)
                self.mouvement = "jog"
            self.jog_repere = "monde"
            self.jog_but, self.but_cycles = but, 0
            self.but_mieux = float(np.linalg.norm(but - depart))
            return limite

    def planifier(self, etapes):
        """Planifie depuis la consigne actuelle. Renvoie la trajectoire."""
        with self.verrou:
            depart = self.q_ref.copy()
            limites = list(self.limites)
        try:
            return planif.planifier(depart, etapes, limites)
        except ErreurTrajet as e:
            raise Refus(str(e))

    def executer(self, etapes, nom="trajet", boucle=False):
        """Lance le trajet. Avec "boucle", il est rejoue jusqu'a "finir_boucle"
        ou un arret : les tours suivants partent de la fin du premier, et la
        sequence doit y revenir (sinon refus)."""
        trajet = self.planifier(etapes)
        tour = None
        if boucle:
            with self.verrou:
                limites = list(self.limites)
            try:
                tour = planif.planifier(trajet.q[-1].copy(), etapes, limites)
            except ErreurTrajet as e:
                raise Refus(f"boucle : {e}")
            if tour.duree <= 0 or np.abs(tour.q[-1] - tour.q[0]).max() > 1e-6:
                raise Refus("cette sequence ne revient pas a son point de depart : impossible de la boucler")
        with self.verrou:
            self._exiger_actif()
            if self.mouvement != "tenue":
                raise Refus("le bras bouge deja : attendre ou arreter")
            if np.abs(trajet.q[0] - self.q_ref).max() > 1e-6:
                raise Refus("la position a change pendant le calcul : recommencer")
            if trajet.duree <= 0:
                raise Refus("deja en place")
            self.trajet, self.tau, self.taux = trajet, 0.0, 0.0
            self.taux_lisse, self.en_pause, self.annule = 0.0, False, False
            self.nom_trajet = nom
            self.tour_boucle, self.tours = tour, 1
            self.cible = trajet.q[-1].copy()
            self.prevu = trajet.trace_outil()
            self.prevu_version += 1
            self.mouvement = "trajectoire"
            self.note("info", f"{nom} : depart, {trajet.duree:.1f} s a pleine allure.")
        return trajet

    def finir_boucle(self):
        """La boucle s'arrete a la fin du tour en cours."""
        with self.verrou:
            if self.tour_boucle is not None:
                self.tour_boucle = None
                self.note("info", f"{self.nom_trajet} : fin apres ce tour.")

    def pause(self, en_pause):
        with self.verrou:
            if self.mouvement == "trajectoire":
                self.en_pause = bool(en_pause)

    def arreter(self):
        """Arret en douceur du mouvement en cours, sur sa trajectoire."""
        with self.verrou:
            if self.mouvement == "trajectoire":
                self.annule = True
            elif self.mouvement == "poursuite":
                self._fin_jog_articulaire(tous=True)
            elif self.mouvement == "jog":
                self.jog_but = None
                self.torseur_cible = np.zeros(6)

    def resoudre(self, position, orientation):
        """Angles (les plus proches de la consigne actuelle) pour une pose de la bride."""
        with self.verrou:
            ref, limites = list(self.q_ref), list(self.limites)
        try:
            return planif.inverse_proche(position, orientation, ref, limites)
        except ErreurTrajet as e:
            raise Refus(str(e))

    def instantane(self, depuis_message=0):
        """Etat complet pour l'interface."""
        with self.verrou:
            pos, R = modele.directe(self.q_ref)
            pos_mes = modele.directe(self.q_mes)[0]
            progres = None
            if self.mouvement == "trajectoire" and self.trajet is not None:
                progres = {"t": round(self.tau, 2), "duree": round(self.trajet.duree, 2),
                           "nom": self.nom_trajet, "pause": self.en_pause,
                           "boucle": self.tour_boucle is not None, "tours": self.tours}
            return {
                "liaison": self.liaison, "etat": self.etat, "mouvement": self.mouvement,
                "q": [round(float(v), 3) for v in self.q_mes],
                "ref": [round(float(v), 3) for v in self.q_ref],
                "cible": [round(float(v), 3) for v in self.cible],
                "outil": {"pos": [round(float(v), 2) for v in pos],
                          "angles": [round(a, 2) for a in modele.angles_outil(R)],
                          "direction": [round(float(v), 4) for v in R[:, 2]]},
                "outil_mes": [round(float(v), 2) for v in pos_mes],
                "but": None if self.jog_but is None else [round(float(v), 1) for v in self.jog_but],
                "progres": progres, "allure": self.allure, "singulier": self.singulier,
                "ecart": [round(float(v), 2) for v in self.ecart],
                "limites": [list(l) for l in self.limites],
                "cartes": [{"nom": c["nom"], "tampon": c.get("tampon"), "cycle": c.get("cycle")}
                           for c in self.cartes] if self.etat == "actif" else [],
                "messages": [m for m in self.messages if m["n"] > depuis_message],
            }

    # ----------------------------------------------------------- interne

    def _exiger_actif(self):
        if self.etat != "actif":
            raise Refus("le bras n'est pas actif : cliquer sur Activer")

    def _changer_etat(self, etat):
        if self.etat == "actif" and etat != "actif":
            self._bilan_cadence()
        self.etat, self.depuis = etat, time.monotonic()

    # ------------------------------------------------------------ diagnostic de cadence

    def _noter_gc(self, phase, info):
        """Pauses du ramasse-miettes (appele par Python, dans le fil qui alloue)."""
        if phase == "start":
            self._t_gc = time.perf_counter()
        elif phase == "stop" and self._t_gc is not None:
            pause = (time.perf_counter() - self._t_gc) * 1000
            self._t_gc = None
            if len(self.pauses_gc) < 20000:
                self.pauses_gc.append(pause)

    def _noter_cadence(self, t_entree, t_verrou, t_fin):
        """Mesure chaque cycle : periode depuis le cycle precedent, attente du
        verrou, calcul et ecritures serie. Ne fait rien hors mode flux."""
        if self.etat != "actif":
            self._dernier_debut = None
            return
        attente_ms = (t_verrou - t_entree) * 1000
        calcul_ms = (t_fin - t_verrou) * 1000
        ecriture_ms = self._t_ecriture * 1000
        dt_ms = None if self._dernier_debut is None else (t_verrou - self._dernier_debut) * 1000
        self._dernier_debut = t_verrou
        if dt_ms is not None:
            self.cadence.setdefault(self.mouvement, []).append(dt_ms)
            if dt_ms > 35:
                self.note("avert", f"Cycle lent : {dt_ms:.0f} ms (attente du verrou {attente_ms:.1f} ms, "
                                   f"calcul {calcul_ms:.1f} ms, ecritures {ecriture_ms:.1f} ms, "
                                   f"mouvement {self.mouvement})")
        for c in self.cartes:
            lecture = getattr(c["liaison"], "intervalles_T_ms", None)
            if lecture is not None:
                self.cadence_T.setdefault(c["nom"], []).extend(lecture())
        self._ecrire_cycles(dt_ms, attente_ms, calcul_ms, ecriture_ms)

    def _ecrire_cycles(self, dt_ms, attente_ms, calcul_ms, ecriture_ms):
        """Une ligne par cycle actif dans logs/cycles_AAAA-MM-JJ.csv."""
        try:
            if self.cycles_csv is None:
                reglages.DOSSIER_JOURNAUX.mkdir(exist_ok=True)
                chemin = reglages.DOSSIER_JOURNAUX / f"cycles_{datetime.now():%Y-%m-%d}.csv"
                nouveau = not chemin.exists()
                self.cycles_csv = open(chemin, "a")
                if nouveau:
                    colonnes = ["heure", "dt_ms", "verrou_ms", "calcul_ms", "ecriture_ms", "mouvement"]
                    for c in self.cartes:
                        colonnes += [f"tampon_{c['nom']}", f"cycle_{c['nom']}"]
                    self.cycles_csv.write(";".join(colonnes) + "\n")
            champs = [f"{datetime.now():%H:%M:%S.%f}"[:-3],
                      "" if dt_ms is None else f"{dt_ms:.2f}",
                      f"{attente_ms:.3f}", f"{calcul_ms:.3f}", f"{ecriture_ms:.3f}", self.mouvement]
            for c in self.cartes:
                champs += [str(c.get("tampon", "")), str(c.get("cycle", ""))]
            self.cycles_csv.write(";".join(champs) + "\n")
        except OSError:
            pass

    def _bilan_cadence(self):
        """Ecrit dans le journal le bilan de la seance active, puis le remet a zero."""
        for mouvement, dts in self.cadence.items():
            self.note("info", cadence.formater(mouvement, cadence.resumer(dts)))
        for nom, intervalles in self.cadence_T.items():
            # Les lignes T; arrivent toutes les 2 cycles (40 ms) : on les juge par
            # rapport a 40 ms, pas au seuil de 30 ms des cycles.
            r = cadence.quantiles_ms(intervalles)
            if r:
                self.note("info", f"arrivee des lignes T; {nom} : {r}")
        if self.pauses_gc:
            self.note("info", f"ramasse-miettes : {len(self.pauses_gc)} pauses, max {max(self.pauses_gc):.1f} ms, "
                              f">5 ms : {sum(1 for p in self.pauses_gc if p > 5)}")
        self.cadence, self.cadence_T, self.pauses_gc = {}, {}, []
        if self.cycles_csv is not None:
            self.cycles_csv.flush()
        for f in self.diag_csv.values():
            f.flush()
        if self.telemetrie is not None:
            self.telemetrie.flush()

    def _raz_mouvement(self):
        self.mouvement = "tenue"
        self.p = self.q_ref.copy()           # position avant lissage
        self.v = np.zeros(6)
        self.cible = self.q_ref.copy()
        self.tampon = deque([self.q_ref.copy()] * N_LISSAGE, maxlen=N_LISSAGE)
        self.trajet, self.tau, self.taux, self.taux_lisse = None, 0.0, 0.0, 0.0
        self.en_pause, self.annule, self.nom_trajet = False, False, ""
        self.tour_boucle, self.tours = None, 0       # boucle : trajet d'un tour, compteur
        self.jog_axe, self.jog_vu = None, 0.0
        self.torseur, self.torseur_cible = np.zeros(6), np.zeros(6)
        self.jog_pos, self.jog_R, self.jog_repere = np.zeros(3), np.eye(3), "monde"
        self.jog_but, self.but_mieux, self.but_cycles = None, math.inf, 0   # point vise
        self.dernier_arret = None   # dernier arret d'une visee, pour ne pas le redire
        self.avert_collision = (None, 0.0)   # dernier avertissement de collision et son instant
        self.arret_verifie = self.q_ref.copy()   # poursuite : dernier point d'arret sans collision
        self.singulier = False

    def _envoyer(self, carte, ligne):
        t = time.perf_counter()
        try:
            carte["liaison"].ecrire(ligne)
        except Exception as e:
            self._perte(carte, e)
        finally:
            self._t_ecriture += time.perf_counter() - t

    def _envoyer_a_tous(self, ligne):
        for c in list(self.cartes):
            self._envoyer(c, ligne)
        self._journal("> " + ligne)

    def _perte(self, carte, erreur):
        self.note("erreur", f"Liaison perdue avec la carte {carte['nom']} ({erreur}). Deconnexion.")
        for c in self.cartes:
            if c is not carte:
                try:
                    c["liaison"].ecrire("stop")
                except Exception:
                    pass
            c["liaison"].fermer()
        self.cartes, self.liaison = [], None
        self._changer_etat("deconnecte")
        self._raz_mouvement()

    def _fin_jog_articulaire(self, tous=False):
        """La cible devient le point ou chaque axe peut s'arreter en douceur."""
        for i in (range(6) if tous or self.jog_axe is None else [self.jog_axe]):
            frein = self.v[i] ** 2 / (2 * FREINAGE * reglages.ACCEL_MAX[i])
            arret = self.p[i] + math.copysign(frein, self.v[i])
            self.cible[i] = min(self.limites[i][1], max(self.limites[i][0], arret))
        self.jog_axe = None

    # -------------------------------------------------- lecture des cartes

    def _traiter(self, carte, ligne):
        champs = ligne.split(";")
        tete = champs[0]
        if tete == "T" and len(champs) >= 5:
            try:
                t = float(champs[1])
                for k, i in enumerate(carte["axes"]):
                    self.q_mes[i] = float(champs[2 + k])
                # Avance du tampon de consignes et duree maximale d'un cycle, cote carte.
                carte["tampon"], carte["cycle"] = int(float(champs[-2])), int(float(champs[-1]))
            except ValueError:
                return
            for th, ref in self.historique:
                if th >= t:
                    for i in carte["axes"]:
                        self.ecart[i] = self.q_mes[i] - ref[i]
                    break
            return
        if tete == "D":
            self._noter_diag(carte, ligne)
            return
        self._journal(f"< {carte['nom']:9s} {ligne}")
        if tete == "QUI":
            if ligne.startswith(carte["identite"]):
                carte["vue"] = True
            else:
                self.note("erreur", f"Carte {carte['nom']} : identite inattendue ({ligne}). "
                                    "Les deux ports sont-ils inverses ?")
        elif tete == "LIMITE" and len(champs) >= 4 and champs[1] in reglages.AXES:
            i = reglages.AXES.index(champs[1])
            try:
                lo, hi = float(champs[2].split()[1]), float(champs[3].split()[1])
            except (ValueError, IndexError):
                self.note("avert", f"{champs[1]} : limites non apprises sur la carte.")
                return
            # Jamais plus large que les plages atteignables connues du modele,
            # ni que le plafond physique tire du CAD.
            self.limites[i] = cinematique.limite_utile(i, lo, hi)
            plo, phi = cinematique.plafond_cad(i)
            if lo < plo or hi > phi:
                self.note("avert", f"{champs[1]} : limites apprises ({lo:.1f} a {hi:.1f}) au-dela du plafond "
                                   f"du CAD ({plo:.0f} a {phi:.0f}), ramenees a "
                                   f"{self.limites[i][0]:.1f} / {self.limites[i][1]:.1f}.")
        elif tete == "LIMITE" and len(champs) >= 2 and champs[1] == "fin":
            carte["limites"] = 1
        elif tete == "ETAT" and len(champs) >= 3 and champs[1] in reglages.AXES:
            mots = champs[-1].split()
            if len(mots) == 3 and mots[0] == "articulation" and mots[2] == "deg":
                self.q_mes[reglages.AXES.index(champs[1])] = float(mots[1])
            if "INCOHERENT" in ligne or "LIBRE" in ligne or "muet" in ligne:
                cle = "etat " + champs[1]
                if getattr(self, "_dernier_avert", None) != cle + ligne:
                    self._dernier_avert = cle + ligne
                    self.note("avert", f"{champs[1]} : {';'.join(champs[2:])}")
        elif tete == "DIAG":
            if "ERREUR" in champs[2:3] or "AVERT" in champs[2:3] or champs[1:2] == ["fin"]:
                niveau = "erreur" if "ERREUR" in champs[2:3] else "avert" if "AVERT" in champs[2:3] else "ok"
                self.note(niveau, f"Diagnostic {carte['nom']} : {';'.join(champs[1:])}")
        elif tete == "EVT":
            self.note("avert", f"Carte {carte['nom']} : {';'.join(champs[1:])}")
        elif tete == "REP" and len(champs) >= 4:
            self._reponse(carte, champs[1] == "ok", champs[2], ";".join(champs[3:]))

    def _reponse(self, carte, ok, angles, detail):
        if self.etat == "activation":
            if not ok:
                self.note("erreur", f"Activation refusee par la carte {carte['nom']} : {detail}")
                self._envoyer_a_tous("stop")
                self._changer_etat("repos")
                return
            try:
                carte["rep"] = [float(m.split()[1]) for m in angles.split(", ")]
                assert len(carte["rep"]) == len(carte["axes"])
            except (ValueError, IndexError, AssertionError):
                self.note("erreur", f"Carte {carte['nom']} : position illisible a l'activation ({angles}).")
                self._envoyer_a_tous("stop")
                self._changer_etat("repos")
        elif self.etat == "actif" and not ok:
            # Une carte a quitte le flux d'elle-meme : tout arreter.
            self.note("erreur", f"Carte {carte['nom']} : {detail}")
            for c in self.cartes:
                if c is not carte:
                    self._envoyer(c, "stop")
            self._changer_etat("repos")
            self._raz_mouvement()

    # ------------------------------------------------------------ boucle

    def run(self):
        prochain = time.monotonic()
        while self.en_marche:
            t_entree = time.perf_counter()
            self._t_ecriture = 0.0
            with self.verrou:
                t_verrou = time.perf_counter()
                self.t_cycle = prochain
                try:
                    self._cycle()
                except Exception as e:  # ne jamais laisser la boucle mourir
                    self.note("erreur", f"Erreur interne du pilote : {e!r}")
                    if self.etat in ("actif", "activation"):
                        self._envoyer_a_tous("stop")
                        self._changer_etat("repos")
                    self._raz_mouvement()
                t_fin = time.perf_counter()
            self._noter_cadence(t_entree, t_verrou, t_fin)
            prochain += DT
            attente = prochain - time.monotonic()
            if attente < -5 * DT:      # gros retard : repartir d'ici
                prochain = time.monotonic()
            elif attente > 0:
                time.sleep(attente)

    def _cycle(self):
        maintenant = time.monotonic()
        for c in list(self.cartes):
            try:
                lignes = c["liaison"].lire()
            except Exception as e:
                return self._perte(c, e)
            for l in lignes:
                self._traiter(c, l)
        if self.etat == "connexion":
            self._cycle_connexion(maintenant)
        elif self.etat == "repos":
            if maintenant - getattr(self, "_dernier_etat", 0) >= reglages.PERIODE_ETAT_S:
                self._dernier_etat = maintenant
                for c in self.cartes:
                    self._envoyer(c, "etat")
            self.q_ref = self.q_mes.copy()
            if self.mouvement != "tenue" or np.abs(self.cible - self.q_ref).max() > 1e-9:
                self._raz_mouvement()
        elif self.etat == "activation":
            if all(c["rep"] is not None for c in self.cartes):
                for c in self.cartes:
                    for k, i in enumerate(c["axes"]):
                        self.q_ref[i] = self.q_mes[i] = c["rep"][k]
                self._raz_mouvement()
                self.historique.clear()
                self.ecart[:] = 0.0
                self.t0 = self.t_cycle
                self._changer_etat("actif")
                self.note("ok", "Bras actif : consignes envoyees en continu.")
            elif maintenant - self.depuis > 4.0:
                self.note("erreur", "Activation : pas de reponse des cartes. Leur firmware connait-il "
                                    "la commande flux (version 0.2) ?")
                self._envoyer_a_tous("stop")
                self._changer_etat("repos")
        elif self.etat == "actif":
            self._generer(maintenant)
            pos = modele.directe(self.q_mes)[0]
            if not self.trace or np.abs(pos - self.trace[-1]).max() > 0.8:
                self.trace.append(pos)
                self.trace_total += 1
            # Horodatage a l'instant prevu du cycle, pas a l'heure reelle : si
            # le PC prend du retard puis le rattrape, les consignes restent
            # espacees de 20 ms pour la carte. Horodatees a l'heure reelle,
            # deux consignes rapprochees lui paraitraient trop rapides.
            t_ms = int(round((self.t_cycle - self.t0) * 1000))
            self.historique.append((t_ms, self.q_ref.copy()))
            self._noter_telemetrie(t_ms)
            for c in list(self.cartes):
                self._envoyer(c, "c %d %s" % (t_ms, " ".join("%.3f" % self.q_ref[i] for i in c["axes"])))

    def _cycle_connexion(self, maintenant):
        if all(c["vue"] for c in self.cartes):
            if all(c["limites"] == 1 for c in self.cartes):
                self._changer_etat("repos")
                self.note("ok", "Connecte. Limites lues sur les cartes : " + ", ".join(
                    f"{a} {lo:.0f}/{hi:.0f}" for a, (lo, hi) in zip(reglages.AXES, self.limites)))
            elif maintenant - getattr(self, "_demande_limites", 0) > 1.0:
                self._demande_limites = maintenant
                for c in self.cartes:
                    self._envoyer(c, "limites")
                    self._envoyer(c, "etat")
        elif maintenant - getattr(self, "_demande_qui", 0) > 1.0:
            self._demande_qui = maintenant
            for c in self.cartes:
                if not c["vue"]:
                    self._envoyer(c, "qui")
        if self.etat == "connexion" and maintenant - self.depuis > 10.0:
            muettes = [c["nom"] for c in self.cartes if not c["vue"] or c["limites"] != 1]
            self.note("erreur", "Pas de reponse de la carte " + ", ".join(muettes) +
                      ". Alimentee ? Bon firmware ?")
            for c in self.cartes:
                c["liaison"].fermer()
            self.cartes, self.liaison = [], None
            self._changer_etat("deconnecte")

    # ------------------------------------------------ generation de consigne

    def _generer(self, maintenant):
        if self.mouvement == "trajectoire":
            self._cycle_trajectoire()
            return
        if self.mouvement == "poursuite":
            if self.jog_axe is not None and maintenant - self.jog_vu > reglages.JOG_DELAI_S:
                self._fin_jog_articulaire()
            self._cycle_poursuite()
        elif self.mouvement == "jog":
            if self.jog_but is None and maintenant - self.jog_vu > reglages.JOG_DELAI_S:
                self.torseur_cible = np.zeros(6)
            self._cycle_jog()
        self.tampon.append(self.p.copy())
        self.q_ref = np.mean(self.tampon, axis=0)
        if self.mouvement in ("poursuite", "jog") and not self.v.any() and \
                np.abs(self.q_ref - self.p).max() < 1e-5 and self.jog_axe is None and \
                not self.torseur_cible.any() and self.jog_but is None:
            self.q_ref = self.p.copy()
            self.cible = self.p.copy()
            self.mouvement = "tenue"

    def _cycle_trajectoire(self):
        voulu = 0.0 if (self.en_pause or self.annule) else self.allure
        pas = DT / RAMPE_TAUX_S
        self.taux += max(-pas, min(pas, voulu - self.taux))
        self.taux_lisse += (self.taux - self.taux_lisse) * min(1.0, DT / 0.12)
        if self.taux == 0.0 and self.taux_lisse < 2e-3:
            self.taux_lisse = 0.0
        self.tau = min(self.trajet.duree, self.tau + self.taux_lisse * DT)
        self.q_ref = self.trajet.angles(self.tau)
        fini = self.tau >= self.trajet.duree
        annule = self.annule and self.taux_lisse == 0.0
        if fini and not self.annule and self.tour_boucle is not None:
            self.trajet, self.tau = self.tour_boucle, 0.0
            self.tours += 1
            self.prevu = self.trajet.trace_outil()
            self.prevu_version += 1
            self.note("info", f"{self.nom_trajet} : tour {self.tours}.")
            return
        if fini or annule:
            self.note("ok" if fini else "avert", f"{self.nom_trajet} : " + ("termine." if fini else "arrete."))
            self._raz_mouvement()

    def _pas_poursuite(self):
        """Un cycle vers self.cible : position et vitesse suivantes."""
        p, v = self.p.copy(), self.v.copy()
        for i in range(6):
            e = self.cible[i] - p[i]
            a = reglages.ACCEL_MAX[i]
            vmax = reglages.VITESSE_MAX[i] * self.allure
            voulu = math.copysign(min(vmax, math.sqrt(2 * FREINAGE * a * abs(e))), e)
            v[i] += max(-a * DT, min(a * DT, voulu - v[i]))
            p[i] += v[i] * DT
            if abs(self.cible[i] - p[i]) < 0.01 and abs(v[i]) <= 2.5 * a * DT:
                p[i], v[i] = self.cible[i], 0.0
        return p, v

    @staticmethod
    def _point_d_arret(p, v):
        """La ou les axes s'arretent s'ils freinent maintenant."""
        return p + v * np.abs(v) / (2 * FREINAGE * np.array(reglages.ACCEL_MAX))

    def _cycle_poursuite(self):
        if not self.v.any():
            self.arret_verifie = self.p.copy()
        p, v = self._pas_poursuite()
        # Collisions : verifiees la ou le bras s'arreterait en freinant apres
        # ce cycle, pour qu'il s'arrete avant l'obstacle et non dedans.
        arret = self._point_d_arret(p, v)
        touche = collisions.collision(arret, depuis=self.p)
        if touche is None:
            self.arret_verifie = arret
        else:
            # Cycle refuse : le bras freine vers le dernier point d'arret
            # verifie, sans le recalculer (il reculerait devant le bras).
            frein = np.array([min(hi, max(lo, a)) for a, (lo, hi) in zip(self.arret_verifie, self.limites)])
            if self.jog_axe is not None or np.abs(self.cible - frein).max() > 0.05:
                maintenant = time.monotonic()
                if (touche, True) != (self.avert_collision[0], maintenant - self.avert_collision[1] < 3.0):
                    self.note("avert", f"mouvement : {touche}. Arret.")
                self.avert_collision = (touche, maintenant)
            self.cible, self.jog_axe = frein, None
            p, v = self._pas_poursuite()
        self.p, self.v = p, v
        try:
            planif.verifier_hauteur(self.p, "mouvement")
        except ErreurTrajet as e:
            if self.jog_axe is not None or np.abs(self.cible - self.p).max() > 1e-6:
                self.note("avert", f"{e}. Arret.")
                self._fin_jog_articulaire(tous=True)

    def _viser(self, allure):
        """Vitesse de l'outil vers le point vise : plafonnee, puis freinee a
        l'approche (meme profil que la poursuite des axes)."""
        d = self.jog_but - self.jog_pos
        reste = float(np.linalg.norm(d))
        lent = float(np.linalg.norm(self.torseur[:3])) <= 2.5 * ACCEL_OUTIL_MM_S2 * DT
        self.torseur_cible = np.zeros(6)
        if reste < VISEE_TOLERANCE_MM and lent:
            # Le point ideal y est ; le rappel y amene l'outil lui-meme.
            self.jog_pos = self.jog_but.copy()
            self.torseur[:] = 0.0
            return
        vitesse = min(reglages.VISEE_VITESSE_MM_S * allure,
                      math.sqrt(2 * FREINAGE * ACCEL_OUTIL_MM_S2 * reste), 0.4 * reste / DT)
        self.torseur_cible[:3] = d / max(reste, 1e-9) * vitesse

    def _cycle_jog(self):
        allure = min(1.0, self.allure * 2)
        if self.jog_but is not None:
            self._viser(allure)
            allure = 1.0   # deja comptee dans la vitesse de visee
        # Rampe sur la vitesse demandee de l'outil.
        pas = np.array([ACCEL_OUTIL_MM_S2] * 3 + [ACCEL_ROTATION_DEG_S2] * 3) * DT
        self.torseur += np.clip(self.torseur_cible * allure - self.torseur, -pas, pas)
        if self.jog_but is None and not self.torseur.any() and not self.torseur_cible.any():
            self.v[:] = 0.0
            return
        v, w = self.torseur[:3].copy(), np.radians(self.torseur[3:])
        if self.jog_repere == "outil":
            v, w = self.jog_R @ v, self.jog_R @ w
        pos, R = modele.directe(self.p)
        if self.jog_but is not None and not self.torseur.any() and \
                np.linalg.norm(self.jog_but - pos) < VISEE_TOLERANCE_MM:
            self.jog_but = None   # arrive
            self.v[:] = 0.0
            return
        rappel = reglages.JOG_GAIN_RAPPEL * DT
        dx = np.concatenate([v * DT + rappel * (self.jog_pos - pos),
                             w * DT + rappel * modele.vecteur_rotation(self.jog_R @ R.T)])
        # Inverse amortie de la jacobienne (rotations ponderees par une longueur).
        poids = np.array([1, 1, 1] + [LONGUEUR_ROTATION_MM] * 3)
        U, S, Vt = np.linalg.svd(modele.jacobienne(self.p) * poids[:, None])
        self.singulier = bool(S[-1] < SEUIL_SINGULARITE)
        amorti = 0.0 if not self.singulier else (1 - (S[-1] / SEUIL_SINGULARITE) ** 2) * SEUIL_SINGULARITE ** 2
        dq = Vt.T @ ((S / (S ** 2 + amorti)) * (U.T @ (dx * poids)))
        # Respect des vitesses des axes : tout le geste ralentit ensemble.
        vmax = np.array(reglages.VITESSE_MAX) * self.allure * DT
        echelle = min(1.0, float(np.min(vmax / np.maximum(np.abs(dq), 1e-12))))
        dq *= echelle
        suivant = self.p + dq
        raison = None
        for i, (lo, hi) in enumerate(self.limites):
            if not lo <= suivant[i] <= hi:
                raison = f"limite de {reglages.AXES[i]} atteinte"
        if raison is None:
            try:
                planif.verifier_espace(suivant, "jog", self.p)
            except ErreurTrajet as e:
                raison = str(e)
        if raison is None and self.jog_but is not None:
            # Progres vers le point vise, mesure sur l'outil lui-meme.
            reste = float(np.linalg.norm(self.jog_but - pos))
            if reste < self.but_mieux - VISEE_PROGRES_MM:
                self.but_mieux, self.but_cycles, self.dernier_arret = reste, 0, None
            else:
                self.but_cycles += 1
                if self.but_cycles * DT > VISEE_DELAI_S:
                    raison = f"l'outil n'avance plus, a {reste:.1f} mm du point vise"
                    if reste < 1.0:   # assez pres : fin sans avertissement
                        self.jog_but = None
                        self.v[:] = 0.0
                        return
        if raison:
            # Pas deux fois de suite le meme avertissement : a la souris, le
            # point vise est redonne plusieurs fois par seconde.
            vise = self.jog_but is not None
            if vise and raison.split(",")[0] != self.dernier_arret:
                self.note("avert", f"Outil arrete : {raison}.")
            elif not vise and self.torseur_cible.any():
                self.note("avert", f"Jog arrete : {raison}.")
            self.dernier_arret = raison.split(",")[0] if vise else None
            self.jog_but = None
            self.torseur[:] = 0.0
            self.torseur_cible[:] = 0.0
            self.jog_pos, self.jog_R = pos, R
            self.v[:] = 0.0
            return
        self.jog_pos = self.jog_pos + echelle * v * DT
        if self.jog_but is not None:
            # Le point ideal n'a pas le droit de distancer l'outil.
            avance = self.jog_pos - pos
            n = float(np.linalg.norm(avance))
            if n > VISEE_AVANCE_MAX_MM:
                self.jog_pos = pos + avance * (VISEE_AVANCE_MAX_MM / n)
        self.jog_R = modele.rotation_depuis_vecteur(echelle * w * DT) @ self.jog_R
        self.v = dq / DT if self.torseur_cible.any() or np.abs(dq).max() > 1e-4 else np.zeros(6)
        if not self.torseur_cible.any() and not self.torseur.any():
            self.v[:] = 0.0
        self.p = suivant
        self.cible = self.p.copy()

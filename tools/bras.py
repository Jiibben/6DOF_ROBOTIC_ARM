#!/usr/bin/env python3
"""Commande les six axes du bras en parlant aux deux cartes a la fois.

Lancement, depuis la racine du projet :

    uvx --from pyserial python3 tools/bras.py <commande>

Commandes :
    etat                          angle et etat de chaque axe
    diag                          autodiagnostic des deux cartes
    bouge J1 J2 J3 J4 J5 J6 [t=S] va a ces angles (degres) ; "=" laisse un
                                  axe en place ; t=S impose la duree
    pose liste                    poses enregistrees
    pose enregistre NOM           enregistre la pose actuelle du bras
    pose va NOM [t=S]             va a une pose enregistree
    pose supprime NOM
    joue FICHIER                  joue une sequence (voir sequences/)
    joue FICHIER --verifie        verifie la sequence sans rien bouger

J1 a J3 vont au programme principal, J4 a J6 au programme des servos. Les
deux tournent sur le meme ESP32 et partagent son port USB (tools/port_bras.py) :
pour ce programme, ce sont toujours deux cartes.
Avant chaque mouvement, chaque carte verifie l'ordre sans bouger et annonce
sa duree minimale ; les deux recoivent ensuite la meme duree, donc les six
axes partent et arrivent ensemble. Si une carte refuse, rien ne bouge.

Les limites d'angle, l'autodiagnostic et les arrets sont geres par les
firmwares. Ce programme ajoute un garde-fou de hauteur (voir
hauteur_outil_mini) et arrete l'autre carte si l'une s'arrete. Ctrl+C
arrete les deux cartes ; les axes restent tenus.

Guide complet : GUIDE_UTILISATION.md a la racine du projet.
"""
import json
import math
import sys
import time
from datetime import datetime
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FICHIER_POSES = RACINE / "poses" / "poses.json"
DOSSIER_JOURNAUX = RACINE / "logs"

# Un seul ESP32 depuis le 2026-12-12 : les deux cartes logiques partagent son
# port USB (tools/port_bras.py, lignes des servos prefixees "s:").
PORT_PRINCIPAL = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
PORT_SERVOS = PORT_PRINCIPAL
# (nom, port, debut attendu de la reponse a "qui", axes commandes)
CARTES = [("principal", PORT_PRINCIPAL, "QUI;bras6dof-principal", ("J1", "J2", "J3")),
          ("servos", PORT_SERVOS, "QUI;bras6dof-servos", ("J4", "J5", "J6"))]
AXES = ("J1", "J2", "J3", "J4", "J5", "J6")

# --- Garde-fou de hauteur -------------------------------------------------
# Geometrie du modele 3D (FIRMWARE_PLAN.md, section 12), en mm.
HAUTEUR_EPAULE = 246.68   # axe de J2 au-dessus du dessous de la base (meme valeur que tools/cinematique.py)
L1 = 200.0                # J2 -> J3
L2 = 236.5                # J3 -> J5
L3 = 100.7                # J5 -> bride de l'outil
# Hauteur minimale toleree pour le point le plus bas possible de l'outil.
HAUTEUR_MINI = 100.0


class Erreur(Exception):
    """Erreur a afficher telle quelle a l'utilisateur."""


# =========================================================================
# Parties sans materiel (testees par tools/test_bras.py)
# =========================================================================

def hauteur_outil_mini(angles):
    """Hauteur la plus basse que l'outil peut atteindre dans cette pose, en mm
    au-dessus du dessous de la base.

    HYPOTHESES, a confirmer sur le bras : a la pose zero le bras est
    vertical ; J2 et J3 flechissent dans le meme plan. Comme le sens relatif
    de J2 et J3 et l'orientation du poignet ne sont pas verifies, le calcul
    prend le pire cas : J3 dans le sens le plus defavorable, et l'outil
    (L3) pointe droit vers le bas depuis le poignet. C'est donc une borne
    prudente, pas la vraie position de l'outil.
    """
    q2, q3 = math.radians(angles[1]), math.radians(angles[2])
    coude = HAUTEUR_EPAULE + L1 * math.cos(q2)
    poignet = coude + L2 * min(math.cos(q2 + q3), math.cos(q2 - q3))
    return min(coude, poignet - L3)


def verifier_hauteur(angles):
    h = hauteur_outil_mini(angles)
    if h < HAUTEUR_MINI:
        raise Erreur(f"pose refusee par le garde-fou de hauteur : l'outil pourrait descendre a "
                     f"{h:.0f} mm de la base (minimum {HAUTEUR_MINI:.0f}). "
                     f"Angles : {formater_angles(angles)}")


def formater_angles(angles):
    return " ".join("=" if a is None else f"{a:g}" for a in angles)


def analyser_angle(mot):
    if mot == "=":
        return None
    try:
        return float(mot)
    except ValueError:
        raise Erreur(f"angle illisible : {mot!r}")


def analyser_duree(mots):
    """Retire un eventuel "t=S" final de la liste. Renvoie (mots, duree|None)."""
    if mots and mots[-1].startswith("t="):
        try:
            duree = float(mots[-1][2:])
        except ValueError:
            raise Erreur(f"duree illisible : {mots[-1]!r}")
        if not 0 < duree <= 600:
            raise Erreur("la duree doit etre entre 0 et 600 secondes")
        return mots[:-1], duree
    return mots, None


def analyser_sequence(texte, poses):
    """Transforme le texte d'une sequence en liste d'etapes.

    Une instruction par ligne ; "#" commence un commentaire.
        pose NOM [t=S]                    va a une pose enregistree
        angles J1 J2 J3 J4 J5 J6 [t=S]    va a ces angles, "=" = inchange
        attends S                         pause, bras tenu
        allure F                          multiplie les durees minimales
                                          (2 = deux fois plus lent)
        repete N                          repete N fois jusqu'au "fin"
        fin
    Renvoie une liste de tuples :
        ("aller", [6 angles ou None], duree ou None, numero de ligne)
        ("attends", secondes, numero de ligne)
        ("allure", facteur, numero de ligne)
    """
    def bloc(lignes, debut, dans_repete):
        etapes, i = [], debut
        while i < len(lignes):
            numero, mots = lignes[i]
            i += 1
            try:
                cmd = mots[0]
                if cmd == "fin":
                    if not dans_repete:
                        raise Erreur('"fin" sans "repete"')
                    return etapes, i
                if cmd == "repete":
                    if len(mots) != 2 or not mots[1].isdigit() or not 1 <= int(mots[1]) <= 100:
                        raise Erreur("usage : repete N (1 a 100)")
                    corps, i = bloc(lignes, i, True)
                    for _ in range(int(mots[1])):  # copies : pas de liste partagee
                        etapes += [(e[0], list(e[1]), *e[2:]) if e[0] == "aller" else e for e in corps]
                elif cmd == "pose":
                    reste, duree = analyser_duree(mots[1:])
                    if len(reste) != 1:
                        raise Erreur("usage : pose NOM [t=S]")
                    if reste[0] not in poses:
                        raise Erreur(f"pose inconnue : {reste[0]!r}")
                    etapes.append(("aller", list(poses[reste[0]]), duree, numero))
                elif cmd == "angles":
                    reste, duree = analyser_duree(mots[1:])
                    if len(reste) != 6:
                        raise Erreur("usage : angles J1 J2 J3 J4 J5 J6 [t=S]")
                    etapes.append(("aller", [analyser_angle(m) for m in reste], duree, numero))
                elif cmd == "attends":
                    if len(mots) != 2:
                        raise Erreur("usage : attends SECONDES")
                    s = float(mots[1])
                    if not 0 <= s <= 600:
                        raise Erreur("attends : entre 0 et 600 secondes")
                    etapes.append(("attends", s, numero))
                elif cmd == "allure":
                    if len(mots) != 2:
                        raise Erreur("usage : allure FACTEUR")
                    f = float(mots[1])
                    if not 1 <= f <= 20:
                        raise Erreur("allure : entre 1 (le plus vite) et 20")
                    etapes.append(("allure", f, numero))
                else:
                    raise Erreur(f"instruction inconnue : {cmd!r}")
            except ValueError:
                raise Erreur(f"ligne {numero} : nombre illisible")
            except Erreur as e:
                if str(e).startswith("ligne "):
                    raise
                raise Erreur(f"ligne {numero} : {e}")
        if dans_repete:
            raise Erreur('"repete" sans "fin"')
        return etapes, i

    lignes = []
    for numero, ligne in enumerate(texte.splitlines(), 1):
        mots = ligne.split("#", 1)[0].split()
        if mots:
            lignes.append((numero, mots))
    etapes, _ = bloc(lignes, 0, False)
    return etapes


def completer(angles, actuels):
    """Remplace les "=" (None) par les angles actuels."""
    return [actuel if a is None else a for a, actuel in zip(angles, actuels)]


def verifier_sequence_hauteur(etapes, depart):
    """Applique le garde-fou de hauteur a chaque etape, en suivant la pose."""
    pose = list(depart)
    for etape in etapes:
        if etape[0] != "aller":
            continue
        pose = completer(etape[1], pose)
        try:
            verifier_hauteur(pose)
        except Erreur as e:
            raise Erreur(f"ligne {etape[3]} : {e}")
    return pose


def lire_poses(fichier=FICHIER_POSES):
    if not Path(fichier).exists():
        return {}
    poses = json.loads(Path(fichier).read_text())
    for nom, angles in poses.items():
        if len(angles) != 6:
            raise Erreur(f"{fichier} : la pose {nom!r} n'a pas six angles")
    return poses


def ecrire_poses(poses, fichier=FICHIER_POSES):
    Path(fichier).parent.mkdir(parents=True, exist_ok=True)
    Path(fichier).write_text(json.dumps(dict(sorted(poses.items())), indent=2) + "\n")


def angles_depuis_etat(lignes):
    """Extrait {axe: angle} des lignes "ETAT;Jx;...;articulation 12.34 deg"."""
    angles = {}
    for l in lignes:
        champs = l.split(";")
        if len(champs) >= 3 and champs[0] == "ETAT" and champs[1] in AXES:
            dernier = champs[-1].split()
            if len(dernier) == 3 and dernier[0] == "articulation" and dernier[2] == "deg":
                angles[champs[1]] = float(dernier[1])
    return angles


def duree_depuis_reponse(ligne):
    """Extrait la duree d'une reponse "REP;ok;...;duree 5.32"."""
    champs = ligne.split(";")
    if len(champs) >= 4 and champs[0] == "REP" and champs[1] == "ok" and champs[-1].startswith("duree "):
        return float(champs[-1].split()[1])
    return None


# =========================================================================
# Parties avec materiel
# =========================================================================

class Journal:
    """Une ligne horodatee par ordre et par reponse, dans logs/."""

    def __init__(self):
        DOSSIER_JOURNAUX.mkdir(exist_ok=True)
        self.fichier = open(DOSSIER_JOURNAUX / f"bras_{datetime.now():%Y-%m-%d}.log", "a")

    def note(self, qui, texte):
        self.fichier.write(f"{datetime.now():%H:%M:%S.%f}"[:-3] + f" {qui:9s} {texte}\n")
        self.fichier.flush()


class Carte:
    def __init__(self, nom, port, identite, axes, journal):
        import port_bras  # ici, pour que les tests sans materiel n'aient pas besoin de pyserial
        self.nom, self.identite, self.axes, self.journal = nom, identite, axes, journal
        try:
            self.liaison = port_bras.Liaison(nom, port)
        except Exception as e:
            raise Erreur(f"carte {nom} injoignable ({e}). Branchee ? Un autre programme "
                         f"(tools/jog.py, la webapp) utilise-t-il le port ?")

    def envoyer(self, commande):
        self.liaison.vider()
        self.liaison.ecrire(commande)
        self.journal.note(self.nom, "> " + commande)

    def lignes(self):
        """Lignes completes arrivees depuis le dernier appel."""
        recues = self.liaison.lire()
        if not recues:
            time.sleep(0.02)
        for l in recues:
            self.journal.note(self.nom, "< " + l)
        return recues

    def demander(self, commande, fin, delai=15.0):
        """Envoie une commande et renvoie les lignes jusqu'a celle qui commence par fin."""
        self.envoyer(commande)
        recu, debut = [], time.time()
        while time.time() - debut < delai:
            for l in self.lignes():
                recu.append(l)
                if l.startswith(fin):
                    return recu
        raise Erreur(f"carte {self.nom} : pas de reponse a {commande!r}")

    def arreter(self):
        self.liaison.arreter()  # tout caractere arrete un mouvement en cours
        self.journal.note(self.nom, "> (arret)")


class Bras:
    def __init__(self):
        self.journal = Journal()
        self.cartes = [Carte(*c, self.journal) for c in CARTES]
        time.sleep(4)  # l'ouverture du port peut redemarrer une carte
        for c in self.cartes:
            qui = c.demander("qui", "QUI;", 5)[-1]
            if not qui.startswith(c.identite):
                raise Erreur(f"carte {c.nom} : mauvaise reponse ({qui})")

    def diag(self, afficher=False):
        """Lance l'autodiagnostic des deux cartes. Erreur si l'une est en defaut."""
        for c in self.cartes:
            lignes = c.demander("diag", "DIAG;fin")
            if afficher:
                print(f"===== {c.nom}")
                print("\n".join(lignes))
            if "ERREUR" in lignes[-1].split(";")[2]:
                defauts = [l for l in lignes if ";ERREUR;" in l and not l.startswith("DIAG;fin")]
                raise Erreur(f"autodiagnostic en erreur sur la carte {c.nom} :\n  " + "\n  ".join(defauts))

    def angles(self):
        """Angles actuels des six axes, dans l'ordre J1 a J6."""
        tous = {}
        for c in self.cartes:
            tous.update(angles_depuis_etat(c.demander("etat", "ETAT;fin")))
        manquants = [a for a in AXES if a not in tous]
        if manquants:
            raise Erreur("angle inconnu pour " + ", ".join(manquants) + " (zero non defini, ou carte muette)")
        return [tous[a] for a in AXES]

    def verifier(self, angles):
        """Demande a chaque carte de verifier l'ordre sans bouger. Renvoie la
        duree minimale commune. Erreur si une carte refuse."""
        duree = 0.0
        for c, part in zip(self.cartes, (angles[:3], angles[3:])):
            if all(a is None for a in part):
                continue
            rep = c.demander("duree " + formater_angles(part), "REP;", 5)[-1]
            d = duree_depuis_reponse(rep)
            if d is None:
                raise Erreur(f"carte {c.nom} : {rep.split(';')[-1]}")
            duree = max(duree, d)
        return duree

    def aller(self, angles, duree=None, allure=1.0):
        """Va aux angles donnes (None = axe inchange), les six axes ensemble.
        Renvoie la duree reelle. Erreur si le mouvement est refuse ou arrete."""
        if all(a is None for a in angles):
            return 0.0
        verifier_hauteur(completer(angles, self.angles()))
        mini = self.verifier(angles)
        if mini <= 0:
            return 0.0
        duree = max(mini * allure, duree or 0.0)
        actives = [(c, part) for c, part in zip(self.cartes, (angles[:3], angles[3:]))
                   if any(a is not None for a in part)]
        for c, part in actives:
            c.envoyer(f"bouge {formater_angles(part)} t={duree:.2f}")
        reponses, debut = {}, time.time()
        try:
            while len(reponses) < len(actives) and time.time() - debut < 2 * duree + 30:
                for c, _ in actives:
                    for l in c.lignes():
                        if l.startswith("REP;"):
                            reponses[c.nom] = l
                            if not l.startswith("REP;ok"):
                                for autre, _ in actives:
                                    if autre.nom not in reponses:
                                        autre.arreter()
        except KeyboardInterrupt:
            for c, _ in actives:
                c.arreter()
            time.sleep(1.5)
            for c, _ in actives:
                c.lignes()
            raise Erreur("arret demande (Ctrl+C) : les deux cartes ont recu l'ordre d'arret, "
                         "les axes restent tenus")
        echecs = [f"{c.nom} : {reponses.get(c.nom, 'pas de reponse').split(';', 3)[-1]}"
                  for c, _ in actives if not reponses.get(c.nom, "").startswith("REP;ok")]
        if echecs:
            raise Erreur("mouvement arrete, axes tenus sur place.\n  " + "\n  ".join(echecs))
        return time.time() - debut

    def jouer(self, etapes, seulement_verifier=False):
        """Verifie toute la sequence sans bouger, puis la joue."""
        depart = self.angles()
        verifier_sequence_hauteur(etapes, depart)
        allers = [e for e in etapes if e[0] == "aller"]
        for e in allers:  # limites d'angle, verifiees par les firmwares
            try:
                self.verifier(e[1])
            except Erreur as err:
                raise Erreur(f"ligne {e[3]} : {err}")
        print(f"Sequence verifiee : {len(allers)} mouvements, aucun hors limites.")
        if seulement_verifier:
            return
        allure, debut = 1.0, time.time()
        for n, e in enumerate(etapes, 1):
            if e[0] == "allure":
                allure = e[1]
            elif e[0] == "attends":
                print(f"[{n}/{len(etapes)}] attente {e[1]:g} s")
                time.sleep(e[1])
            else:
                print(f"[{n}/{len(etapes)}] ligne {e[3]} : {formater_angles(e[1])}", end="", flush=True)
                try:
                    d = self.aller(e[1], e[2], allure)
                except Erreur as err:
                    print()
                    raise Erreur(f"ligne {e[3]} : {err}")
                print(f"   ({d:.1f} s)")
        print(f"Sequence terminee en {time.time() - debut:.0f} s.")


def main(args):
    if not args or args[0] not in ("etat", "diag", "bouge", "pose", "joue"):
        raise Erreur(__doc__)
    cmd, reste = args[0], args[1:]

    # Tout ce qui peut etre refuse sans materiel l'est avant d'ouvrir les ports.
    poses = lire_poses()
    if cmd == "bouge":
        reste, duree = analyser_duree(reste)
        if len(reste) != 6:
            raise Erreur("bouge attend six valeurs, J1 a J6 (= pour ne pas bouger un axe).")
        cible = [analyser_angle(m) for m in reste]
    elif cmd == "pose":
        if not reste or reste[0] not in ("liste", "enregistre", "va", "supprime"):
            raise Erreur("usage : pose liste | enregistre NOM | va NOM [t=S] | supprime NOM")
        if reste[0] == "liste":
            if not poses:
                print("Aucune pose enregistree.")
            for nom, angles in sorted(poses.items()):
                print(f"{nom:20s} {formater_angles(angles)}")
            return
        reste2, duree = analyser_duree(reste[1:])
        if len(reste2) != 1:
            raise Erreur("il faut un nom de pose, sans espace")
        nom = reste2[0]
        if reste[0] in ("va", "supprime") and nom not in poses:
            raise Erreur(f"pose inconnue : {nom!r}. Voir : pose liste")
        if reste[0] == "supprime":
            del poses[nom]
            ecrire_poses(poses)
            print(f"Pose {nom!r} supprimee.")
            return
    elif cmd == "joue":
        verifie = "--verifie" in reste
        fichiers = [r for r in reste if r != "--verifie"]
        if len(fichiers) != 1:
            raise Erreur("usage : joue FICHIER [--verifie]")
        chemin = Path(fichiers[0])
        if not chemin.exists():
            raise Erreur(f"fichier introuvable : {chemin}")
        etapes = analyser_sequence(chemin.read_text(), poses)

    bras = Bras()
    if cmd == "etat":
        for c in bras.cartes:
            print(f"===== {c.nom}")
            print("\n".join(c.demander("etat", "ETAT;fin")))
        return
    if cmd == "diag":
        bras.diag(afficher=True)
        return
    bras.diag()
    if cmd == "bouge":
        d = bras.aller(cible, duree)
        print(f"Arrive en {d:.1f} s : {formater_angles([round(a, 1) for a in bras.angles()])}")
    elif cmd == "pose" and reste[0] == "enregistre":
        poses[nom] = [round(a, 1) for a in bras.angles()]
        ecrire_poses(poses)
        print(f"Pose {nom!r} enregistree : {formater_angles(poses[nom])}")
    elif cmd == "pose":
        d = bras.aller(list(poses[nom]), duree)
        print(f"Pose {nom!r} atteinte en {d:.1f} s.")
    elif cmd == "joue":
        bras.jouer(etapes, verifie)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Erreur as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit("\nInterrompu.")

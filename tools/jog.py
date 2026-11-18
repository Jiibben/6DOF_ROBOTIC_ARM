#!/usr/bin/env python3
"""Pilote un axe du bras pas a pas, aux fleches, pour apprendre ses limites.

Lancement (depuis la racine du projet) :
    uvx --from pyserial python3 tools/jog.py J2
    uvx --from pyserial python3 tools/jog.py J5
    uvx --from pyserial python3 tools/jog.py J2 --port /dev/ttyUSB0

J1 a J3 passent par l'ESP32 principal, J4 a J6 par la carte des servos ; le
port est choisi d'apres l'axe.

Touches :
    fleche haut / bas      un pas dans le sens positif / negatif
    fleche droite / gauche pas plus grand / plus petit (0.2, 1, 5, 15, 45 degres)
    m                      la position actuelle devient la limite BASSE
    M                      la position actuelle devient la limite HAUTE
    0                      retour a 0 degre
    z                      la position actuelle devient le ZERO de cet axe
                           (a faire AVANT d'apprendre les limites)
    q                      fin : l'axe reste TENU la ou il est
    L                      libere le moteur de cet axe (il peut tomber), fin
    toute touche pendant un mouvement : arret immediat

Les moteurs restent tenus en permanence : quitter ne relache rien. Avant de
couper le 24 V, poser ou soutenir le bras, car J2 et J3 retombent.

Le firmware fait tout le travail de securite (plafonds, butee, pas maximal) ;
ce programme ne fait qu'envoyer des commandes et afficher les reponses.
Un seul programme peut utiliser le port serie a la fois.
"""
import argparse
import os
import select
import sys
import termios
import time
import tty

import serial

PAS = [0.2, 1.0, 5.0, 15.0, 45.0]

# Noms fixes des deux cartes (ttyUSB0 / ttyUSB1 peuvent s'inverser).
PORT_PRINCIPAL = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
PORT_SERVOS = ("/dev/serial/by-id/"
               "usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0")
CARTES = {  # axe -> (port, identite attendue)
    "J1": (PORT_PRINCIPAL, "QUI;bras6dof-principal"),
    "J2": (PORT_PRINCIPAL, "QUI;bras6dof-principal"),
    "J3": (PORT_PRINCIPAL, "QUI;bras6dof-principal"),
    "J4": (PORT_SERVOS, "QUI;bras6dof-servos"),
    "J5": (PORT_SERVOS, "QUI;bras6dof-servos"),
    "J6": (PORT_SERVOS, "QUI;bras6dof-servos"),
}


def ouvrir(port):
    # Sans toucher aux lignes DTR/RTS, pour ne pas redemarrer l'ESP32.
    s = serial.Serial()
    s.port = port
    s.baudrate = 115200
    s.timeout = 0.05
    s.dtr = False
    s.rts = False
    s.open()
    time.sleep(0.3)
    s.reset_input_buffer()
    return s


_attente = []  # touches deja lues, pas encore rendues


def touche(delai=0.0):
    """Renvoie la touche pressee ('haut', 'bas', 'droite', 'gauche' ou le
    caractere), ou None si rien n'arrive dans le delai."""
    # Lecture directe du descripteur : une fleche arrive en 3 octets d'un
    # coup, et la lecture tamponnee de Python en cacherait une partie.
    if not _attente and select.select([sys.stdin], [], [], delai)[0]:
        octets = os.read(sys.stdin.fileno(), 64)
        fleches = {b"[A": "haut", b"[B": "bas", b"[C": "droite", b"[D": "gauche"}
        k = 0
        while k < len(octets):
            if octets[k:k + 1] == b"\x1b" and octets[k + 1:k + 3] in fleches:
                _attente.append(fleches[octets[k + 1:k + 3]])
                k += 3
            else:
                _attente.append(octets[k:k + 1].decode(errors="replace"))
                k += 1
    return _attente.pop(0) if _attente else None


def envoyer(s, commande, fin, delai=120.0, interruptible=False):
    """Envoie une commande et renvoie les lignes recues jusqu'a celle qui
    commence par 'fin'. Si interruptible, une touche arrete le mouvement."""
    s.reset_input_buffer()
    s.write(commande.encode() + b"\n")
    lignes, tampon, debut = [], b"", time.time()
    while time.time() - debut < delai:
        tampon += s.read(256)
        while b"\n" in tampon:
            ligne, tampon = tampon.split(b"\n", 1)
            ligne = ligne.decode(errors="replace").strip()
            if ligne:
                lignes.append(ligne)
            if ligne.startswith(fin):
                return lignes
        if interruptible and touche() is not None:
            _attente.clear()
            s.write(b"\n")  # tout caractere arrete le moteur
    lignes.append("REP;refus;angle ?;pas de reponse du firmware")
    return lignes


def afficher(texte):
    sys.stdout.write("\r\x1b[K" + texte + "\r\n")
    sys.stdout.flush()


def main():
    p = argparse.ArgumentParser(description="Pas a pas d'un axe, aux fleches.")
    p.add_argument("axe", help="J1 a J6")
    p.add_argument("--port", default=None, help="par defaut : choisi d'apres l'axe")
    args = p.parse_args()
    args.axe = args.axe.upper()
    if args.axe not in CARTES:
        sys.exit("Axe inconnu : J1 a J6.")
    port, identite = CARTES[args.axe]

    s = ouvrir(args.port or port)
    time.sleep(3)  # l'ouverture du port peut redemarrer la carte
    qui = envoyer(s, "qui", "QUI;", delai=5)
    if not qui[-1].startswith(identite):
        sys.exit("Ce n'est pas la bonne carte qui repond : " + qui[-1])

    diag = envoyer(s, "diag", "DIAG;fin", delai=15)
    print("\n".join(diag))
    if "DIAG;fin;ERREUR" in diag[-1] or not diag[-1].startswith("DIAG;fin"):
        sys.exit("Autodiagnostic en erreur : pas de mouvement.")
    print("\n".join(envoyer(s, "limites", "LIMITE;fin", delai=5)))

    rep = envoyer(s, "jog " + args.axe, "REP;", delai=5)[-1]
    print(rep)
    if not rep.startswith("REP;ok"):
        sys.exit("Seance refusee.")

    print(__doc__.split("Touches :")[1].split("Le firmware")[0])
    indice = 1
    reglages = termios.tcgetattr(sys.stdin)
    try:
        tty.setraw(sys.stdin.fileno())
        afficher(f"pas = {PAS[indice]} deg. Pret.")
        while True:
            t = touche(0.5)
            if t is None:
                continue
            if t in ("haut", "bas"):
                pas = PAS[indice] if t == "haut" else -PAS[indice]
                afficher(envoyer(s, f"pas {pas}", "REP;", interruptible=True)[-1])
            elif t in ("droite", "gauche"):
                indice = max(0, min(len(PAS) - 1, indice + (1 if t == "droite" else -1)))
                afficher(f"pas = {PAS[indice]} deg")
            elif t == "m":
                afficher(envoyer(s, "limite min", "REP;", delai=5)[-1])
            elif t == "M":
                afficher(envoyer(s, "limite max", "REP;", delai=5)[-1])
            elif t == "z":
                afficher(f"Nouveau zero de {args.axe} ici ? Les limites deja apprises de cet axe "
                         "seront decalees d'autant. o = oui")
                while (c := touche(0.5)) is None:
                    pass
                if c == "o":
                    afficher(" | ".join(envoyer(s, "zero " + args.axe, "ZERO;fin", delai=5)))
                    afficher(" | ".join(envoyer(s, "limites", "LIMITE;fin", delai=5)))
                else:
                    afficher("Annule : zero inchange.")
            elif t == "0":
                afficher("retour a 0 ...")
                afficher(envoyer(s, "va 0", "REP;", interruptible=True)[-1])
            elif t in ("q", "\x03"):
                afficher(envoyer(s, "fin", "REP;", delai=5)[-1])
                break
            elif t == "L":
                afficher(f"Liberer {args.axe} ? Il n'est plus retenu et peut tomber. o = oui")
                while (c := touche(0.5)) is None:
                    pass
                if c == "o":
                    envoyer(s, "fin", "REP;", delai=5)
                    afficher(" | ".join(envoyer(s, "libre " + args.axe, "LIBRE;fin", delai=5)))
                    break
                afficher("Annule : l'axe reste tenu.")
    finally:
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, reglages)
    print("\n".join(envoyer(s, "limites", "LIMITE;fin", delai=5)))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Envoie une commande brute a l'une des deux cartes et affiche la reponse.

    uvx --from pyserial python3 tools/commande.py principal etat
    uvx --from pyserial python3 tools/commande.py servos "tiens J5"
    uvx --from pyserial python3 tools/commande.py servos "centre J4"

Carte : "principal" (J1 a J3) ou "servos" (J4 a J6). La liste des commandes
est dans GUIDE_UTILISATION.md, section 7. Aucune verification n'est faite
ici : ce sont les firmwares qui acceptent ou refusent. Une commande de
mouvement s'execute vraiment.
"""
import sys
import time

import serial

PORTS = {
    "principal": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
    "servos": ("/dev/serial/by-id/"
               "usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0"),
}


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in PORTS:
        sys.exit(__doc__)
    s = serial.Serial(PORTS[sys.argv[1]], 115200, timeout=0.2)
    time.sleep(4)  # l'ouverture du port peut redemarrer la carte
    s.reset_input_buffer()
    s.write(sys.argv[2].encode() + b"\n")
    # Fin de reponse : une ligne "REP;..." ou "...;fin", sinon 1,5 s de silence.
    debut = dernier = time.time()
    tampon = b""
    while time.time() - debut < 120 and time.time() - dernier < 1.5:
        recu = s.read(1024)
        if not recu:
            continue
        dernier = time.time()
        tampon += recu
        *lignes, tampon = tampon.split(b"\n")
        for l in lignes:
            texte = l.decode(errors="replace").strip()
            if texte:
                print(texte)
            champs = texte.split(";")
            if texte.startswith("REP;") or (len(champs) >= 2 and champs[1] == "fin"):
                return


if __name__ == "__main__":
    main()

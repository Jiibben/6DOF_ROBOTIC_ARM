#!/usr/bin/env python3
"""Envoie une commande brute a l'une des deux cartes et affiche la reponse.

    uvx --from pyserial python3 tools/commande.py principal etat
    uvx --from pyserial python3 tools/commande.py servos "tiens J5"
    uvx --from pyserial python3 tools/commande.py servos "centre J4"

Carte : "principal" (J1 a J3) ou "servos" (J4 a J6). Depuis le 2026-12-12 ce
sont deux programmes du meme ESP32, sur le meme port USB : la commande des
servos part precedee de "s:" (tools/port_bras.py). La liste des commandes est
dans GUIDE_UTILISATION.md, section 7. Aucune verification n'est faite ici : ce
sont les firmwares qui acceptent ou refusent. Une commande de mouvement
s'execute vraiment.
"""
import sys
import time

import port_bras


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in port_bras.PREFIXES:
        sys.exit(__doc__)
    s = port_bras.Liaison(sys.argv[1])
    time.sleep(0.5)
    s.vider()
    s.ecrire(sys.argv[2])
    # Fin de reponse : une ligne "REP;..." ou "...;fin", sinon 1,5 s de silence.
    debut = dernier = time.time()
    try:
        while time.time() - debut < 120 and time.time() - dernier < 1.5:
            lignes = s.lire()
            if not lignes:
                time.sleep(0.02)
                continue
            dernier = time.time()
            for texte in lignes:
                print(texte)
                champs = texte.split(";")
                if texte.startswith("REP;") or (len(champs) >= 2 and champs[1] == "fin"):
                    return
    finally:
        s.fermer()


if __name__ == "__main__":
    main()

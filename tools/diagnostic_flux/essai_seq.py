"""Joue une sequence depuis la webapp (deja connectee) : essai_seq.py NOM ALLURE."""
import sys
import time

from pilote_essai import Arret, Client

SEQUENCE = sys.argv[1]
ALLURE = float(sys.argv[2])


def main():
    c = Client()
    try:
        c.attendre(lambda: "q" in c.etat, 10, "etat de la webapp")
        if c.etat.get("etat") == "deconnecte":
            c.ordre("connecter", mode="reel")
            c.attendre(lambda: c.etat.get("etat") == "repos", 40, "connexion aux cartes")
        c._ecrit(f"etat : {c.etat.get('etat')}, mouvement {c.etat.get('mouvement')}")
        if c.etat.get("etat") != "actif":
            c.ordre("activer")
            c.attendre(lambda: c.etat.get("etat") == "actif", 15, "activation")
        c.rester(2)
        c.ordre("allure", valeur=ALLURE)
        c._ecrit(f"--- sequence {SEQUENCE} a allure {ALLURE} ---")
        debut = time.monotonic()
        fin_ok = f"sequence {SEQUENCE} : termine."
        n0 = sum(fin_ok in t for t in c.textes)
        c.ordre("sequence", nom=SEQUENCE)
        c.attendre(lambda: sum(fin_ok in t for t in c.textes) > n0, 900, f"fin de {SEQUENCE}")
        c._ecrit(f"--- fin : {time.monotonic() - debut:.0f} s ---")
        c.rester(3)
        c.ordre("desactiver")
        c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c._ecrit("termine : bras tenu en repos")
    except Arret as e:
        c._ecrit(f"ARRET DE L'ESSAI : {e}")
        try:
            c.ordre("arret_immediat")
            c.ordre("desactiver")
        except Arret as e2:
            c._ecrit(f"arret incomplet : {e2}")
        sys.exit(1)


if __name__ == "__main__":
    main()

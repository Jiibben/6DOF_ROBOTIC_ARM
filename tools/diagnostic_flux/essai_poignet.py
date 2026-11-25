"""Essai du poignet seul (J5 puis J6), a environ 3 deg/s, aller-retour de +-25 deg.

Ne bouge que J5 et J6 ; J1 a J4 gardent leur position. Passe par la webapp
(127.0.0.1:8770, WebSocket /ws) comme le navigateur. S'arrete au premier
message d'erreur, avec arret immediat et desactivation.
"""
import sys
import time

from pilote_essai import Arret, Client

ALLURE = 0.09            # 33 deg/s x 0,09 = 3 deg/s sur les poignets
AMPLITUDE = 25.0
INDEX = {"J5": 4, "J6": 5}


def mouvement(c, q_depart, index, cible, nom):
    q = list(q_depart)
    q[index] = cible
    c._ecrit(f"  {nom} vers {cible:+.1f} deg")
    c.ordre("aller", type="J", q=q, nom=nom)
    c.attendre(lambda: c.etat.get("mouvement") == "trajectoire", 10, f"depart de {nom}")
    c.attendre(lambda: c.etat.get("mouvement") == "tenue", 150, f"fin de {nom}")
    c.rester(1)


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
        for nom, index in INDEX.items():
            q0 = list(c.etat["q"])
            c._ecrit(f"--- {nom} seul : depart {q0[index]:+.2f} deg ---")
            mouvement(c, q0, index, q0[index] + AMPLITUDE, f"{nom} +{AMPLITUDE:.0f}")
            q1 = list(c.etat["q"])
            mouvement(c, q1, index, q1[index] - AMPLITUDE, f"{nom} -{AMPLITUDE:.0f}")
            q2 = list(c.etat["q"])
            mouvement(c, q2, index, q0[index], f"{nom} retour")
            c._ecrit(f"--- {nom} fini : {c.etat['q'][index]:+.2f} deg ---")
            c.rester(3)
        c.ordre("desactiver")
        c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c._ecrit("termine : poignet ramene, bras tenu en repos")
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

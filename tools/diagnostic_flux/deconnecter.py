"""Deconnecte la webapp des cartes (aucun mouvement) et attend que ce soit fait."""
from pilote_essai import Client
c = Client()
c.attendre(lambda: "etat" in c.etat, 10, "etat de la webapp")
if c.etat.get("etat") != "deconnecte":
    c.ordre("deconnecter")
    c.attendre(lambda: c.etat.get("etat") == "deconnecte", 15, "deconnexion")
print("etat webapp :", c.etat.get("etat"))

"""Serveur web local : pages de l'interface, description du bras, et un
WebSocket par navigateur (etat pousse 25 fois par seconde, ordres recus).

Le navigateur n'est qu'un client : toutes les verifications (limites,
hauteur, vitesses) sont faites ici et dans les cartes.
"""
import asyncio
import json
import re
import types

import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import modele, reglages, sequences
from .pilote import Pilote, Refus
from .planif import ErreurTrajet

import bras as outils_bras  # tools/bras.py : poses enregistrees
import dessin as outils_dessin  # tools/dessin.py : dessins traces en l'air

app = FastAPI(title="Bras 6DOF")
pilote = Pilote()


@app.on_event("startup")
def demarrer():
    if not pilote.is_alive():
        pilote.start()


def lire_poses():
    try:
        return outils_bras.lire_poses(reglages.FICHIER_POSES)
    except (outils_bras.Erreur, ValueError, OSError) as e:
        raise Refus(f"poses illisibles : {e}")


def liste_sequences():
    return sorted(f.stem for f in reglages.DOSSIER_SEQUENCES.glob("*.seq"))


@app.get("/api/modele")
def api_modele():
    try:
        poses = lire_poses()
    except Refus:
        poses = {}
    d = modele.description(pilote.limites, reglages.VITESSE_MAX)
    d.update(poses=poses, sequences=liste_sequences(), pose_travail=list(reglages.POSE_TRAVAIL),
             vitesse_outil=reglages.VITESSE_OUTIL_MM_S, vitesse_outil_max=reglages.VITESSE_OUTIL_MAX_MM_S,
             hauteur_mini=reglages.HAUTEUR_MINI_MM)
    return d


# ------------------------------------------------------------------ ordres

def _etapes_aller(m):
    """Etapes de planification pour un ordre "aller"."""
    genre = m.get("type", "J")
    if m.get("q") is not None:
        q = [None if v is None else float(v) for v in m["q"]]
        if genre == "J":
            return [{"type": "J", "q": q}]
        complet = [r if v is None else v for v, r in zip(q, pilote.q_ref)]
        pos, R = modele.directe(complet)
        return [{"type": "L", "pos": pos.tolist(), "orientation": R.tolist(), "vitesse": m.get("vitesse")}]
    pos = [float(v) for v in m["pos"]]
    R = modele.orientation_depuis_angles(*[float(a) for a in m["angles"]]) if m.get("angles") else None
    if genre == "L":
        return [{"type": "L", "pos": pos, "orientation": None if R is None else R.tolist(),
                 "vitesse": m.get("vitesse")}]
    if R is None:
        R = modele.directe(pilote.q_ref)[1]
    return [{"type": "J", "q": pilote.resoudre(pos, R)}]


def _etapes_trajet(m):
    etapes = []
    for p in m["points"]:
        if p.get("type") == "pause":
            etapes.append({"type": "pause", "duree": float(p["duree"])})
        else:
            etapes += _etapes_aller(p)
    return etapes


# Bornes d'un dessin recu du navigateur (onglet "Dessin").
DESSIN_TRAITS_MAX = 300
DESSIN_POINTS_MAX = 50000


def _sequence_dessin(m):
    """Texte de sequence pour un dessin envoye par le navigateur : traits en
    pixels (y vers le bas), memes regles que tools/dessin.py."""
    traits = [[(float(x), -float(y)) for x, y in t] for t in m["traits"] if len(t) >= 2]
    if not traits:
        raise Refus("dessin vide")
    if len(traits) > DESSIN_TRAITS_MAX or sum(len(t) for t in traits) > DESSIN_POINTS_MAX:
        raise Refus("dessin trop charge")
    plan = m.get("plan", "vertical")
    if plan not in ("vertical", "table"):
        raise Refus("plan : vertical ou table")
    taille = float(m.get("taille", 200))
    if not 20 <= taille <= 300:
        raise Refus("taille : 20 a 300 mm")
    args = types.SimpleNamespace(plan=plan, v=min(max(float(m.get("vitesse", 40)), 5), reglages.VITESSE_OUTIL_MAX_MM_S),
                                 recul=min(max(float(m.get("recul", 20)), 0), 60),
                                 x=360.0 if plan == "vertical" else 330.0, z=225.0 if plan == "vertical" else 150.0)
    if m.get("miroir"):
        # Retourne le dessin gauche-droite : pour un tableau lu du cote du bras.
        traits = [[(-x, y) for x, y in t] for t in traits]
    traits = outils_dessin.mettre_a_l_echelle(traits, taille)
    traits = [t for t in (outils_dessin.simplifier(t, 0.3) for t in traits) if len(t) >= 2]
    traits = outils_dessin.ordonner(traits)
    try:
        texte, _ = outils_dessin.sequence(traits, args, "l'onglet Dessin de la webapp")
    except outils_dessin.Erreur as e:
        raise Refus(str(e))
    return texte


def _resultat(trajet):
    return {"duree": round(trajet.duree, 2), "trace": trajet.trace_outil(),
            "fin": [round(float(v), 3) for v in trajet.q[-1]]}


def _lancer(etapes, m, nom):
    if m.get("apercu"):
        return _resultat(pilote.planifier(etapes))
    return _resultat(pilote.executer(etapes, nom, boucle=bool(m.get("boucle"))))


def traiter(m):
    """Execute un ordre du navigateur. Renvoie les donnees de la reponse."""
    cmd = m.get("cmd")
    if cmd == "connecter":
        pilote.connecter(m.get("mode", "simulation"))
    elif cmd == "deconnecter":
        pilote.deconnecter()
    elif cmd == "diagnostic":
        pilote.diagnostic()
    elif cmd == "activer":
        pilote.activer()
    elif cmd == "desactiver":
        pilote.desactiver()
    elif cmd == "arret_immediat":
        pilote.arret_immediat()
    elif cmd == "arreter":
        pilote.arreter()
    elif cmd == "finir_boucle":
        pilote.finir_boucle()
    elif cmd == "pause":
        pilote.pause(m.get("valeur", True))
    elif cmd == "effacer_trace":
        pilote.effacer_trace()
    elif cmd == "allure":
        pilote.regler_allure(m["valeur"])
    elif cmd == "cible":
        pilote.cible_articulaire(m["q"])
    elif cmd == "jog_art":
        pilote.jog_articulaire(int(m["axe"]), int(m["sens"]))
    elif cmd == "jog_cart":
        pilote.jog_cartesien(m["v"], m.get("repere", "monde"))
    elif cmd == "viser_outil":
        return {"limite": pilote.viser_outil(m["pos"])}
    elif cmd == "aller":
        return _lancer(_etapes_aller(m), m, m.get("nom") or ("ligne droite" if m.get("type") == "L" else "deplacement"))
    elif cmd == "trajet":
        return _lancer(_etapes_trajet(m), m, m.get("nom") or "trajet")
    elif cmd == "sequence":
        nom = str(m["nom"])
        if nom not in liste_sequences():
            raise Refus(f"sequence inconnue : {nom}")
        texte = (reglages.DOSSIER_SEQUENCES / f"{nom}.seq").read_text()
        return _lancer(sequences.analyser(texte, lire_poses()), m, f"sequence {nom}")
    elif cmd == "dessin":
        texte = _sequence_dessin(m)
        nom = str(m.get("enregistrer") or "").strip()
        if nom:
            if not re.fullmatch(r"[A-Za-z0-9_]{1,40}", nom):
                raise Refus("nom de sequence : lettres, chiffres et _ seulement")
            sequences.analyser(texte, lire_poses())   # verifiee avant d'etre ecrite
            (reglages.DOSSIER_SEQUENCES / f"{nom}.seq").write_text(texte)
            pilote.note("ok", f"Dessin enregistre : sequences/{nom}.seq")
            return {"sequences": liste_sequences()}
        return _lancer(sequences.analyser(texte, lire_poses()), m, "dessin")
    elif cmd == "pose_aller":
        poses = lire_poses()
        if m["nom"] not in poses:
            raise Refus(f"pose inconnue : {m['nom']}")
        return _lancer([{"type": "J", "q": poses[m["nom"]]}], m, f"pose {m['nom']}")
    elif cmd == "pose_enregistrer":
        nom = str(m["nom"]).strip()
        if not nom or not nom.replace("_", "").isalnum():
            raise Refus("nom de pose : lettres, chiffres et _ seulement")
        poses = lire_poses()
        poses[nom] = [round(float(v), 1) for v in pilote.q_mes]
        outils_bras.ecrire_poses(poses, reglages.FICHIER_POSES)
        pilote.note("ok", f"Pose {nom} enregistree : {poses[nom]}")
        return {"poses": poses}
    elif cmd == "pose_supprimer":
        poses = lire_poses()
        if poses.pop(str(m["nom"]), None) is None:
            raise Refus("pose inconnue")
        outils_bras.ecrire_poses(poses, reglages.FICHIER_POSES)
        return {"poses": poses}
    else:
        raise Refus(f"ordre inconnu : {cmd!r}")
    return {}


@app.websocket("/ws")
async def ws(socket: WebSocket):
    await socket.accept()
    dernier_message = 0

    async def pousser():
        nonlocal dernier_message
        serie, total, prevu, tour = -1, 0, -1, 0
        while True:
            etat = pilote.instantane(dernier_message)
            if etat["messages"]:
                dernier_message = etat["messages"][-1]["n"]
            envoi = {"etat": etat}
            tour += 1
            if tour % 5 == 0:   # trace de l'outil : 5 fois par seconde, par ajouts
                s, t, points = pilote.trace_depuis(serie, total)
                if s != serie or points:
                    envoi["trace"] = {"neuve": s != serie,
                                      "points": [[round(float(v), 1) for v in p] for p in points]}
                    serie, total = s, t
            if pilote.prevu_version != prevu:
                prevu = pilote.prevu_version
                envoi["prevu"] = pilote.prevu
            await socket.send_text(json.dumps(envoi))
            await asyncio.sleep(reglages.PERIODE_INTERFACE_S)

    tache = asyncio.create_task(pousser())
    try:
        while True:
            m = json.loads(await socket.receive_text())
            rep = {"rep": m.get("id"), "ok": True}
            try:
                rep.update(await asyncio.to_thread(traiter, m) or {})
            except (Refus, ErreurTrajet) as e:
                rep.update(ok=False, erreur=str(e))
            except (KeyError, TypeError, ValueError, IndexError) as e:
                rep.update(ok=False, erreur=f"ordre mal forme ({e!r})")
            if m.get("id") is not None:
                await socket.send_text(json.dumps(rep))
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        tache.cancel()


if reglages.DOSSIER_MAILLAGES.is_dir():
    app.mount("/maillages", StaticFiles(directory=reglages.DOSSIER_MAILLAGES), name="maillages")

if (reglages.DOSSIER_INTERFACE / "index.html").is_file():
    app.mount("/", StaticFiles(directory=reglages.DOSSIER_INTERFACE, html=True), name="interface")
else:
    @app.get("/")
    def sans_interface():
        return HTMLResponse("<p>Interface non construite. Dans webapp/interface : "
                            "<code>npm install</code> puis <code>npm run build</code>.</p>")

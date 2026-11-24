"""Sequences de mouvements (fichiers sequences/*.seq).

Meme format que tools/bras.py, plus l'instruction "ligne" :
    pose NOM [t=S]                    va a une pose enregistree
    angles J1 J2 J3 J4 J5 J6 [t=S]    va a ces angles, "=" = inchange
    ligne X Y Z [v=MM_S]              ligne droite de l'outil jusqu'a ce
                                      point (mm), orientation gardee
    attends S                         le bras s'immobilise et attend S secondes
    allure F                          F fois plus lent que le maximum
    repete N ... fin
Dans l'application, les etapes qui se suivent sont raccordees sans arret ;
seul "attends" immobilise le bras sur le point.
"""
from .planif import ErreurTrajet


def _option(mots, cle):
    """Retire un eventuel "cle=valeur" final. Renvoie (mots, valeur ou None)."""
    if mots and mots[-1].startswith(cle + "="):
        return mots[:-1], float(mots[-1][len(cle) + 1:])
    return mots, None


def analyser(texte, poses):
    """Liste d'etapes pour planif.planifier."""
    lignes = []
    for numero, ligne in enumerate(texte.splitlines(), 1):
        mots = ligne.split("#", 1)[0].split()
        if mots:
            lignes.append((numero, mots))
    etat = {"allure": 1.0}

    def bloc(i, dans_repete):
        etapes = []
        while i < len(lignes):
            numero, mots = lignes[i]
            i += 1
            nom = f"ligne {numero}"
            try:
                cmd = mots[0]
                if cmd == "fin":
                    if not dans_repete:
                        raise ErreurTrajet('"fin" sans "repete"')
                    return etapes, i
                if cmd == "repete":
                    if len(mots) != 2 or not mots[1].isdigit() or not 1 <= int(mots[1]) <= 100:
                        raise ErreurTrajet("usage : repete N (1 a 100)")
                    corps, i = bloc(i, True)
                    etapes += [dict(e) for _ in range(int(mots[1])) for e in corps]
                elif cmd in ("pose", "angles"):
                    reste, duree = _option(mots[1:], "t")
                    if cmd == "pose":
                        if len(reste) != 1 or reste[0] not in poses:
                            raise ErreurTrajet(f"pose inconnue ou absente : {' '.join(reste)!r}")
                        q = list(poses[reste[0]])
                    else:
                        if len(reste) != 6:
                            raise ErreurTrajet("usage : angles J1 J2 J3 J4 J5 J6 [t=S]")
                        q = [None if m == "=" else float(m) for m in reste]
                    etapes.append({"type": "J", "q": q, "duree": duree, "allure": etat["allure"], "nom": nom})
                elif cmd == "ligne":
                    reste, vitesse = _option(mots[1:], "v")
                    if len(reste) != 3:
                        raise ErreurTrajet("usage : ligne X Y Z [v=MM_S]")
                    etapes.append({"type": "L", "pos": [float(m) for m in reste], "vitesse": vitesse,
                                   "allure": etat["allure"], "nom": nom})
                elif cmd == "attends":
                    if len(mots) != 2 or not 0 <= float(mots[1]) <= 600:
                        raise ErreurTrajet("usage : attends SECONDES (0 a 600)")
                    etapes.append({"type": "pause", "duree": float(mots[1]), "nom": nom})
                elif cmd == "allure":
                    if len(mots) != 2 or not 1 <= float(mots[1]) <= 20:
                        raise ErreurTrajet("usage : allure FACTEUR (1 a 20)")
                    etat["allure"] = float(mots[1])
                else:
                    raise ErreurTrajet(f"instruction inconnue : {cmd!r}")
            except ValueError:
                raise ErreurTrajet(f"{nom} : nombre illisible")
            except ErreurTrajet as e:
                raise ErreurTrajet(str(e) if str(e).startswith("ligne ") else f"{nom} : {e}")
        if dans_repete:
            raise ErreurTrajet('"repete" sans "fin"')
        return etapes, i

    return bloc(0, False)[0]

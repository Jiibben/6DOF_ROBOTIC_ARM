#!/usr/bin/env python3
"""Transforme un dessin SVG ou DXF en sequence pour le bras (sequences/*.seq),
tracee en l'air comme sequences/coeur_z.seq.

Sens du dessin : plan vertical, il se lit de face (devant le bras, en le
regardant) ; plan table, il se lit depuis derriere le bras, le haut du dessin
vers l'avant.

    uv run --with svgpathtools --with ezdxf python3 tools/dessin.py DESSIN.svg [options]
    uv run --with svgpathtools --with ezdxf python3 tools/dessin.py DESSIN.dxf --plan table

Options :
    --plan vertical|table  vertical (defaut) : plan (Y, Z) a X = --x, outil
                           horizontal pointe vers l'avant (+X), comme le coeur ;
                           table : plan (X, Y) a Z = --z, outil vers le bas.
    --taille MM            plus grande dimension du dessin (200)
    --x MM                 plan vertical : distance devant le bras (360) ;
                           plan table : X du centre du dessin (330 ; plus pres de
                           la base, le bras sort de ses limites)
    --z MM                 plan vertical : hauteur du centre (225) ;
                           plan table : hauteur du plan (150)
    --v MM_S               vitesse de l'outil sur le trait (40)
    --recul MM             recul de l'outil entre deux traits, le long de son
                           axe (20 ; 0 = passer d'un trait a l'autre sans reculer)
    --tolerance MM         ecart maximal entre la courbe et ses segments (0.3)
    --sortie FICHIER       sequences/<nom du dessin>.seq par defaut

Chaque sequence ecrite est verifiee par le planificateur de la webapp
(webapp/serveur/planif.py) : point hors d'atteinte, hors limites ou trop pres
d'une singularite = refus, rien n'est ecrit. Le modele du bras n'a jamais ete
compare a une mesure exterieure : jouer d'abord en simulation, puis a faible
allure.

Les parties sans fichier (mise a l'echelle, ordre des traits, plan) sont
testees sans materiel par tools/test_dessin.py.
"""
import argparse
import math
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "tools"))
import cinematique  # noqa: E402

# Pose de travail de la webapp (webapp/serveur/reglages.py, POSE_TRAVAIL) : sert a
# choisir, parmi les solutions de la cinematique inverse, la plus naturelle.
POSE_REFERENCE = (0.0, 35.0, 75.0, 0.0, -70.0, 0.0)


class Erreur(Exception):
    """Erreur a afficher telle quelle."""


# ------------------------------------------------------------ lecture des fichiers

def traits_svg(chemin, tolerance_unites):
    """Liste de traits (listes de points (x, y), unites du SVG, y vers le bas)."""
    try:
        from svgpathtools import Document
    except ImportError:
        raise Erreur("svgpathtools manque : lancer avec  uv run --with svgpathtools --with ezdxf python3 tools/dessin.py ...")
    traits = []
    for chemin_svg in Document(str(chemin)).paths():   # transformations appliquees
        for sous in chemin_svg.continuous_subpaths():
            points = []
            for segment in sous:
                longueur = segment.length(error=1e-4)
                n = max(1, math.ceil(longueur / max(tolerance_unites * 4, 1e-6))) if segment.__class__.__name__ != "Line" else 1
                for k in range(n + 1):
                    if points and k == 0:
                        continue
                    p = segment.point(k / n)
                    points.append((p.real, p.imag))
            if len(points) >= 2:
                traits.append(points)
    return traits


def traits_dxf(chemin, tolerance_unites):
    """Liste de traits (unites du DXF, y vers le haut)."""
    try:
        import ezdxf
        from ezdxf import path as dxf_path
    except ImportError:
        raise Erreur("ezdxf manque : lancer avec  uv run --with svgpathtools --with ezdxf python3 tools/dessin.py ...")
    doc = ezdxf.readfile(str(chemin))
    traits = []
    for entite in doc.modelspace():
        try:
            p = dxf_path.make_path(entite)
        except (TypeError, ValueError):
            continue  # texte, cote, hachure : ignores
        for sous in p.sub_paths() if hasattr(p, "sub_paths") else [p]:
            points = [(v.x, v.y) for v in sous.flattening(distance=tolerance_unites)]
            if len(points) >= 2:
                traits.append(points)
    return traits


def lire(chemin, tolerance_mm, taille_mm):
    """Traits du fichier, en unites du fichier, y vers le haut."""
    chemin = Path(chemin)
    lecteur = {".svg": traits_svg, ".dxf": traits_dxf}.get(chemin.suffix.lower())
    if lecteur is None:
        raise Erreur("format inconnu : .svg ou .dxf")
    # Premiere lecture grossiere pour l'echelle, puis lecture a la bonne finesse.
    brouillon = lecteur(chemin, 1.0)
    if not brouillon:
        raise Erreur("aucun trait trouve dans le fichier")
    (x0, y0), (x1, y1) = boite(brouillon)
    echelle = taille_mm / max(x1 - x0, y1 - y0, 1e-9)
    traits = lecteur(chemin, tolerance_mm / echelle)
    if chemin.suffix.lower() == ".svg":
        traits = [[(x, -y) for x, y in t] for t in traits]   # SVG : y vers le bas
    return traits


# ------------------------------------------------------------ geometrie (testee)

def boite(traits):
    xs = [x for t in traits for x, _ in t]
    ys = [y for t in traits for _, y in t]
    return (min(xs), min(ys)), (max(xs), max(ys))


def mettre_a_l_echelle(traits, taille_mm):
    """Centre le dessin sur (0, 0) et met sa plus grande dimension a taille_mm."""
    (x0, y0), (x1, y1) = boite(traits)
    echelle = taille_mm / max(x1 - x0, y1 - y0, 1e-9)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [[((x - cx) * echelle, (y - cy) * echelle) for x, y in t] for t in traits]


def simplifier(points, tolerance):
    """Ramer-Douglas-Peucker : retire les points inutiles a tolerance pres."""
    if len(points) < 3:
        return list(points)
    (ax, ay), (bx, by) = points[0], points[-1]
    dx, dy = bx - ax, by - ay
    n = math.hypot(dx, dy)
    pire, k = -1.0, 0
    for i in range(1, len(points) - 1):
        px, py = points[i]
        d = abs(dy * (px - ax) - dx * (py - ay)) / n if n > 1e-12 else math.hypot(px - ax, py - ay)
        if d > pire:
            pire, k = d, i
    if pire <= tolerance:
        return [points[0], points[-1]]
    return simplifier(points[:k + 1], tolerance)[:-1] + simplifier(points[k:], tolerance)


def ordonner(traits):
    """Ordre des traits (et sens de parcours) qui raccourcit les trajets a vide,
    au plus proche voisin, en partant du trait le plus en haut a gauche."""
    reste = [list(t) for t in traits]
    depart = min(range(len(reste)), key=lambda i: (-reste[i][0][1], reste[i][0][0]))
    ordre = [reste.pop(depart)]
    while reste:
        fx, fy = ordre[-1][-1]
        meilleur = None
        for i, t in enumerate(reste):
            for inverse in (False, True):
                px, py = t[-1] if inverse else t[0]
                d = math.hypot(px - fx, py - fy)
                if meilleur is None or d < meilleur[0]:
                    meilleur = (d, i, inverse)
        _, i, inverse = meilleur
        t = reste.pop(i)
        ordre.append(t[::-1] if inverse else t)
    return ordre


def plan(args):
    """(fonction 2D -> 3D, direction de l'outil) pour le plan choisi."""
    if args.plan == "vertical":
        return (lambda u, v: (args.x, u, args.z + v)), (1.0, 0.0, 0.0)
    return (lambda u, v: (args.x + v, -u, args.z)), (0.0, 0.0, -1.0)


# ------------------------------------------------------------ sequence

def pose_de_depart(position, direction):
    """Angles qui placent l'outil a "position", oriente selon "direction", dans
    les limites, au plus pres de la pose de travail."""
    solutions = cinematique.inverse(position, cinematique.orientation_outil(direction))
    valides = [s for s in solutions if cinematique.dans_les_limites(s)]
    if not valides:
        raise Erreur(f"point de depart {['%.1f' % c for c in position]} hors d'atteinte ou hors limites")
    return cinematique.plus_proche(valides, POSE_REFERENCE)


def sequence(traits_mm, args, source):
    vers_3d, direction = plan(args)
    recul = [-args.recul * d for d in direction]
    def decaler(p):
        return [p[k] + recul[k] for k in range(3)]

    lignes = []
    premier = vers_3d(*traits_mm[0][0])
    depart = decaler(premier) if args.recul > 0 else premier
    q = pose_de_depart(depart, direction)
    longueur = sum(math.dist(a, b) for t in traits_mm for a, b in zip(t, t[1:]))
    (x0, y0), (x1, y1) = boite(traits_mm)
    titre = "plan vertical (Y, Z) a X = %g mm, outil horizontal vers l'avant" % args.x if args.plan == "vertical" \
        else "plan horizontal a Z = %g mm, outil vers le bas" % args.z
    lignes += [f"# Dessin genere par tools/dessin.py depuis {source}.",
               f"# {titre} ; {x1 - x0:.0f} x {y1 - y0:.0f} mm, {len(traits_mm)} trait(s), "
               f"{longueur:.0f} mm de trace a {args.v:g} mm/s.",
               "# Points en mm (X avant, Y lateral, Z haut). MODELE NON VERIFIE SUR LE BRAS :",
               "# jouer d'abord en simulation, puis a faible allure.", "",
               "angles " + " ".join(f"{a:.2f}" for a in q), "attends 0.5"]
    for t in traits_mm:
        points = [vers_3d(*p) for p in t]
        if args.recul > 0:
            lignes.append("ligne %.1f %.1f %.1f v=%g    # approche" % (*points[0], args.v))
        for p in points[1:]:
            lignes.append("ligne %.1f %.1f %.1f v=%g" % (*p, args.v))
        if args.recul > 0:
            lignes.append("ligne %.1f %.1f %.1f v=%g    # recul" % (*decaler(points[-1]), args.v))
            if t is not traits_mm[-1]:
                suivant = decaler(vers_3d(*traits_mm[traits_mm.index(t) + 1][0]))
                lignes.append("ligne %.1f %.1f %.1f v=%g    # trait suivant" % (*suivant, args.v))
    lignes += ["attends 0.5", "", "pose droit", ""]
    return "\n".join(lignes), q


def verifier(texte, q_depart):
    """Passe la sequence au planificateur de la webapp. Renvoie sa duree (s)."""
    sys.path.insert(0, str(RACINE / "webapp"))
    from serveur import planif, reglages, sequences as seq   # noqa: E402
    import json
    poses = json.loads((RACINE / "poses" / "poses.json").read_text())
    poses = {nom: (p["angles"] if isinstance(p, dict) else p) for nom, p in poses.items()}
    etapes = seq.analyser(texte, poses)
    trajet = planif.planifier(list(q_depart), etapes, [tuple(l) for l in cinematique.LIMITES])
    return trajet.duree


def main(argv=None):
    a = argparse.ArgumentParser(description="SVG ou DXF -> sequence du bras (trace en l'air)")
    a.add_argument("fichier")
    a.add_argument("--plan", choices=("vertical", "table"), default="vertical")
    a.add_argument("--taille", type=float, default=200.0)
    a.add_argument("--x", type=float, default=None)
    a.add_argument("--z", type=float, default=None)
    a.add_argument("--v", type=float, default=40.0)
    a.add_argument("--recul", type=float, default=20.0)
    a.add_argument("--tolerance", type=float, default=0.3)
    a.add_argument("--sortie", default=None)
    args = a.parse_args(argv)
    if args.x is None:
        args.x = 360.0 if args.plan == "vertical" else 330.0
    if args.z is None:
        args.z = 225.0 if args.plan == "vertical" else 150.0
    try:
        traits = lire(args.fichier, args.tolerance, args.taille)
        traits = mettre_a_l_echelle(traits, args.taille)
        traits = [simplifier(t, args.tolerance) for t in traits]
        traits = [t for t in traits if len(t) >= 2]
        traits = ordonner(traits)
        texte, q = sequence(traits, args, Path(args.fichier).name)
        try:
            duree = verifier(texte, q)
        except Exception as e:  # ErreurTrajet du planificateur, ou modules absents
            raise Erreur(f"sequence refusee par le planificateur : {e}")
    except Erreur as e:
        sys.exit(f"Erreur : {e}")
    sortie = Path(args.sortie) if args.sortie else RACINE / "sequences" / (Path(args.fichier).stem + ".seq")
    sortie.write_text(texte)
    nb = sum(1 for l in texte.splitlines() if l.startswith("ligne"))
    print(f"ecrit : {sortie} ({len(traits)} trait(s), {nb} lignes droites, environ {duree:.0f} s a pleine allure)")


if __name__ == "__main__":
    main()

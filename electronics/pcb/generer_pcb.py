#!/usr/bin/env python3
"""Genere le circuit imprime de la carte porteuse : placement, routage, plans de masse.

Entrees : carte_porteuse.kicad_sch (liste des liaisons) et bras_pcb.pretty/.
Sorties : carte_porteuse.kicad_pcb
          carte_porteuse_echelle_1.pdf   la carte a imprimer SANS mise a
                                         l'echelle, pour y poser les pieces

ATTENTION : relancer ce script ecrase carte_porteuse.kicad_pcb. Une fois la
carte retouchee a la main dans KiCad, ne plus le relancer.

Le routage est fait par un petit routeur sur une grille de 1,27 mm, deux
couches, sans piste entre deux pastilles voisines. Le placement est dans
PLACEMENT ci-dessous, en millimetres depuis le coin haut gauche de la carte.

Usage : python3 generer_pcb.py
"""
import heapq
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

from generer_empreintes import ESP32_ECARTS
from generer_schema import BIBLIO, PROJET, bloc_equilibre

ICI = Path(__file__).resolve().parent
EMPREINTES_KICAD = Path("/usr/share/kicad/footprints")

PAS = 1.27                       # grille du routeur
LARGEUR, HAUTEUR = 85.09, 64.77  # carte, mm
ORIGINE = (101.6, 63.5)          # coin haut gauche de la carte sur la feuille
PISTE_SIGNAL, PISTE_PUISSANCE = 0.5, 0.8
ISOLEMENT = 0.25
VIA_DIAMETRE, VIA_PERCAGE = 0.8, 0.4
RESEAUX_PUISSANCE = ("/+3V3", "/+5V", "/+5V_BUCK", "/GND")
CONTRESENS, COUT_VIA = 1.0, 6.0  # reglages du routeur
ENTRAXE_TROUS = (77.0, 56.5)     # entraxes des 4 trous M3, mm
DEGAGEMENT_TROU = 4.0            # rayon sans aucun cuivre autour d'un trou M3
MARGE_TROU = DEGAGEMENT_TROU + 0.6   # rayon interdit au routeur (axe des pistes)
TRAIT_SERIGRAPHIE = 0.15         # trait minimal chez le fabricant

# reference -> (x, y, rotation en degres). Le point pose est la pastille 1
# (le centre pour les trous).
PLACEMENT = {
    "U1": (11.43, 17.78, 0),     # ESP32, antenne en haut, USB en bas
    "U2": (46.99, 8.89, 0),      # TCA9548A
    "X1": (5.08, 30.48, 270),    # 5 V du buck, bord gauche : GND en haut, 5 V en bas
    "D1": (5.08, 49.53, 90),     # diode du 5 V, cathode en bas (cote VIN)
    "X2": (43.18, 59.69, 0),     # module CAN, bord bas
    "X3": (57.15, 59.69, 0),     # adaptateur servos, bord bas
    "X4": (80.01, 17.78, 90),    # encodeur J1, bord droit
    "X5": (80.01, 30.48, 90),    # encodeur J2
    "X6": (80.01, 43.18, 90),    # encodeur J3
    # Tirage de CAN TX, entre ESP32 et TCA9548A : 3V3 en haut, CAN TX en bas,
    # a 5 mm de la broche D4 de l'ESP32.
    "R9": (43.18, 30.48, 270),
}
for _i in range(8):              # R1 a R8 debout cote a cote, 3V3 en bas
    PLACEMENT[f"R{_i + 1}"] = (44.45 + 3.81 * _i, 49.53, 90)
_tx = (LARGEUR - ENTRAXE_TROUS[0]) / 2
_ty = (HAUTEUR - ENTRAXE_TROUS[1]) / 2
for _k, (_x, _y) in enumerate(((_tx, _ty), (LARGEUR - _tx, _ty), (_tx, HAUTEUR - _ty),
                               (LARGEUR - _tx, HAUTEUR - _ty)), start=1):
    PLACEMENT[f"H{_k}"] = (_x, _y, 0)


def zone_antenne():
    """Rectangle sans cuivre sous l'antenne : du haut de la carte jusqu'a la
    premiere rangee de pastilles de l'ESP32, sur toute la largeur du module
    le plus large."""
    x, y, _ = PLACEMENT["U1"]
    return (x - 1.6, 0.0, x + max(ESP32_ECARTS) + 1.6, y - 1.6)

ORDRE_ROUTAGE = ["/+5V_BUCK", "/+5V", "/+3V3", "/I2C_SDA", "/I2C_SCL", "/ENC_J1_SDA",
                 "/ENC_J1_SCL", "/ENC_J2_SDA", "/ENC_J2_SCL", "/ENC_J3_SDA",
                 "/ENC_J3_SCL", "/CAN_TX", "/CAN_RX", "/SERVO_TX", "/SERVO_RX",
                 "/GND"]


def mm(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(ORIGINE[0] + x), pcbnew.FromMM(ORIGINE[1] + y))


# ---------------------------------------------------------------------------
# Liste des liaisons, lue dans le schema
# ---------------------------------------------------------------------------
def lire_liaisons():
    with tempfile.TemporaryDirectory() as tmp:
        fichier = Path(tmp) / "liaisons.net"
        subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format",
                        "kicadsexpr", "-o", str(fichier),
                        str(ICI / f"{PROJET}.kicad_sch")],
                       check=True, capture_output=True)
        texte = fichier.read_text()
    composants = {}
    for m in re.finditer(r"\(comp \(ref ", texte):
        bloc = bloc_equilibre(texte, m.start())
        ref = re.search(r'\(ref "([^"]+)"', bloc).group(1)
        composants[ref] = {
            "valeur": re.search(r'\(value "([^"]*)"', bloc).group(1),
            "empreinte": re.search(r'\(footprint "([^"]*)"', bloc).group(1),
            # le premier (tstamps "/") est celui de la feuille : prendre le dernier
            "uuid": re.findall(r'\(tstamps "([^"]+)"\)', bloc)[-1],
        }
    pastilles = {}
    debut = texte.find("(nets")
    for m in re.finditer(r"\(net \(code ", texte[debut:]):
        bloc = bloc_equilibre(texte[debut:], m.start())
        nom = re.search(r'\(name "([^"]*)"', bloc).group(1)
        for ref, num in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', bloc):
            pastilles[(ref, num)] = nom
    return composants, pastilles


# ---------------------------------------------------------------------------
# Routeur sur grille
# ---------------------------------------------------------------------------
class Routeur:
    def __init__(self):
        self.nx = round(LARGEUR / PAS) + 1
        self.ny = round(HAUTEUR / PAS) + 1
        vide = lambda v: [[[v] * self.ny for _ in range(self.nx)] for _ in range(2)]
        self.occupe = vide(None)     # reseau qui occupe la case
        self.voisin = vide(None)     # reseau dont une pastille est tout pres
        self.interdit = [[False] * self.ny for _ in range(self.nx)]
        self.centres = {}            # (i, j) -> reseau de la pastille
        self.segments = []           # (reseau, couche, (i, j), (i2, j2))
        self.vias = []               # (reseau, (i, j))
        for i in range(self.nx):
            for j in range(self.ny):
                if i in (0, self.nx - 1) or j in (0, self.ny - 1):
                    self.interdit[i][j] = True

    def case(self, x, y):
        i, j = x / PAS, y / PAS
        if abs(i - round(i)) > 1e-3 or abs(j - round(j)) > 1e-3:
            raise SystemExit(f"pastille hors grille : ({x:.3f}, {y:.3f})")
        return round(i), round(j)

    def interdire_disque(self, x, y, rayon):
        for i in range(self.nx):
            for j in range(self.ny):
                if math.hypot(i * PAS - x, j * PAS - y) <= rayon:
                    self.interdit[i][j] = True

    def interdire_rectangle(self, x1, y1, x2, y2):
        for i in range(self.nx):
            for j in range(self.ny):
                if x1 <= i * PAS <= x2 and y1 <= j * PAS <= y2:
                    self.interdit[i][j] = True

    def pastille(self, x, y, rayon, reseau):
        ci, cj = self.case(x, y)
        self.centres[(ci, cj)] = reseau
        portee = rayon + ISOLEMENT + PISTE_PUISSANCE / 2
        for i in range(max(0, ci - 2), min(self.nx, ci + 3)):
            for j in range(max(0, cj - 2), min(self.ny, cj + 3)):
                if math.hypot((i - ci) * PAS, (j - cj) * PAS) > portee:
                    continue
                for c in (0, 1):
                    if (i, j) == (ci, cj):
                        self.occupe[c][i][j] = reseau
                    deja = self.voisin[c][i][j]
                    self.voisin[c][i][j] = reseau if deja in (None, reseau) else "#"

    def libre(self, reseau, c, i, j):
        if not (0 <= i < self.nx and 0 <= j < self.ny) or self.interdit[i][j]:
            return False
        return (self.occupe[c][i][j] in (None, reseau)
                and self.voisin[c][i][j] in (None, reseau))

    def relier(self, reseau, pastilles):
        """Relie toutes les pastilles d'un reseau, de proche en proche."""
        arbre = {(c, *pastilles[0]) for c in (0, 1)}
        restantes = set(pastilles[1:])
        while restantes:
            chemin = self.plus_court(reseau, arbre, restantes)
            if chemin is None:
                raise SystemExit(f"routage impossible : {reseau}, reste {sorted(restantes)}")
            for (c, i, j), (c2, i2, j2) in zip(chemin, chemin[1:]):
                if c == c2:
                    self.segments.append((reseau, c, (i, j), (i2, j2)))
                elif self.centres.get((i, j)) != reseau:
                    self.vias.append((reseau, (i, j)))
            for c, i, j in chemin:
                self.occupe[c][i][j] = reseau
                arbre.add((c, i, j))
            arrivee = chemin[-1][1:]
            restantes.discard(arrivee)
            arbre.update({(0, *arrivee), (1, *arrivee)})

    def plus_court(self, reseau, arbre, cibles):
        pas = ((1, 0), (-1, 0), (0, 1), (0, -1))
        dist, origine, tas = {}, {}, []
        for c, i, j in arbre:
            dist[(c, i, j, 4)] = 0.0
            heapq.heappush(tas, (0.0, c, i, j, 4))
        while tas:
            d, c, i, j, sens = heapq.heappop(tas)
            if d > dist.get((c, i, j, sens), 1e9):
                continue
            if (i, j) in cibles:
                chemin, etat = [], (c, i, j, sens)
                while etat is not None:
                    chemin.append(etat[:3])
                    etat = origine.get(etat)
                return chemin[::-1]
            suivants = []
            for s, (di, dj) in enumerate(pas):
                if self.libre(reseau, c, i + di, j + dj):
                    cout = 1.0 + (0.4 if sens not in (4, s) else 0.0)
                    # dessus : pistes horizontales ; dessous : pistes verticales
                    if (c == 0) == (di == 0):
                        cout += CONTRESENS
                    suivants.append((cout, c, i + di, j + dj, s))
            if self.libre(reseau, 1 - c, i, j):
                sur_pastille = self.centres.get((i, j)) == reseau
                suivants.append((0.1 if sur_pastille else COUT_VIA, 1 - c, i, j, 4))
            for cout, *etat in suivants:
                etat = tuple(etat)
                if d + cout < dist.get(etat, 1e9):
                    dist[etat] = d + cout
                    origine[etat] = (c, i, j, sens)
                    heapq.heappush(tas, (d + cout, *etat))
        return None


def fusionner(segments):
    """Regroupe les petits pas alignes en longs segments."""
    resultat = []
    for reseau, c, a, b in segments:
        if resultat:
            r2, c2, a2, b2 = resultat[-1]
            aligne = (b2 == a and r2 == reseau and c2 == c
                      and (b[0] - a[0], b[1] - a[1]) == _sens(a2, b2))
            if aligne:
                resultat[-1] = (reseau, c, a2, b)
                continue
        resultat.append((reseau, c, a, b))
    return resultat


def _sens(a, b):
    f = lambda v: (v > 0) - (v < 0)
    return f(b[0] - a[0]), f(b[1] - a[1])


# ---------------------------------------------------------------------------
# Carte
# ---------------------------------------------------------------------------
def texte(carte, contenu, x, y, taille=1.0, angle=0, justif="centre", couche=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(carte)
    t.SetText(contenu)
    t.SetPosition(mm(x, y))
    t.SetLayer(couche)
    t.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(taille), pcbnew.FromMM(taille)))
    t.SetTextThickness(pcbnew.FromMM(max(TRAIT_SERIGRAPHIE, taille * 0.15)))
    t.SetTextAngleDegrees(angle)
    t.SetHorizJustify({"centre": pcbnew.GR_TEXT_H_ALIGN_CENTER,
                       "gauche": pcbnew.GR_TEXT_H_ALIGN_LEFT,
                       "droite": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justif])
    carte.Add(t)


def rectangle_zone(zone, x1, y1, x2, y2):
    contour = zone.Outline()
    contour.NewOutline()
    for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
        contour.Append(mm(x, y))


def disque_zone(zone, x, y, rayon, cotes=48):
    contour = zone.Outline()
    contour.NewOutline()
    for k in range(cotes):
        a = 2 * math.pi * k / cotes
        contour.Append(mm(x + rayon * math.cos(a), y + rayon * math.sin(a)))


def zone_sans_cuivre(carte, nom):
    zone = pcbnew.ZONE(carte)
    zone.SetIsRuleArea(True)
    zone.SetZoneName(nom)
    zone.SetLayerSet(pcbnew.LSET.AllCuMask())
    zone.SetDoNotAllowCopperPour(True)
    zone.SetDoNotAllowTracks(True)
    zone.SetDoNotAllowVias(True)
    zone.SetDoNotAllowPads(False)
    zone.SetDoNotAllowFootprints(False)
    carte.Add(zone)
    return zone


def construire():
    composants, liaisons = lire_liaisons()
    carte = pcbnew.BOARD()

    regles = carte.GetDesignSettings()
    classe = regles.m_NetSettings.GetDefaultNetclass()
    classe.SetClearance(pcbnew.FromMM(ISOLEMENT))
    classe.SetTrackWidth(pcbnew.FromMM(PISTE_SIGNAL))
    classe.SetViaDiameter(pcbnew.FromMM(VIA_DIAMETRE))
    classe.SetViaDrill(pcbnew.FromMM(VIA_PERCAGE))

    contour = pcbnew.PCB_SHAPE(carte)
    contour.SetShape(pcbnew.SHAPE_T_RECT)
    contour.SetStart(mm(0, 0))
    contour.SetEnd(mm(LARGEUR, HAUTEUR))
    contour.SetLayer(pcbnew.Edge_Cuts)
    contour.SetWidth(pcbnew.FromMM(0.1))
    carte.Add(contour)

    reseaux = {}

    def reseau(nom):
        if nom not in reseaux:
            reseaux[nom] = pcbnew.NETINFO_ITEM(carte, nom)
            carte.Add(reseaux[nom])
        return reseaux[nom]

    routeur = Routeur()
    routeur.interdire_rectangle(*zone_antenne())
    par_reseau = {}

    for ref in sorted(composants):
        if ref.startswith("#"):
            continue
        info = composants[ref]
        biblio, nom = info["empreinte"].split(":")
        dossier = ICI / f"{BIBLIO}.pretty" if biblio == BIBLIO else EMPREINTES_KICAD / f"{biblio}.pretty"
        fp = pcbnew.FootprintLoad(str(dossier), nom)
        if fp is None:
            raise SystemExit(f"empreinte introuvable : {info['empreinte']}")
        x, y, angle = PLACEMENT[ref]
        fp.SetFPID(pcbnew.LIB_ID(biblio, nom))
        fp.SetReference(ref)
        fp.SetValue(info["valeur"])
        fp.SetPath(pcbnew.KIID_PATH("/" + info["uuid"]))
        fp.SetPosition(mm(x, y))
        fp.SetOrientationDegrees(angle)
        fp.Reference().SetVisible(False)
        carte.Add(fp)
        for pastille in fp.Pads():
            px = pcbnew.ToMM(pastille.GetPosition().x) - ORIGINE[0]
            py = pcbnew.ToMM(pastille.GetPosition().y) - ORIGINE[1]
            if ref.startswith("H"):
                routeur.interdire_disque(px, py, MARGE_TROU)
                continue
            rayon = pcbnew.ToMM(pastille.GetSize().x) / 2
            if pastille.GetShape(pcbnew.F_Cu) != pcbnew.PAD_SHAPE_CIRCLE:
                rayon *= math.sqrt(2)     # pastille carree : compter le coin
            if not pastille.GetNumber():      # trou sans numero : simple obstacle
                routeur.interdire_disque(px, py, rayon + 0.8)
                continue
            nom_reseau = liaisons[(ref, pastille.GetNumber())]
            pastille.SetNet(reseau(nom_reseau))
            routeur.pastille(px, py, rayon, nom_reseau)
            par_reseau.setdefault(nom_reseau, []).append(routeur.case(px, py))

    # --- Routage -----------------------------------------------------------
    # D'abord les broches doublees des deux modules qui ne servent pas (liaison
    # directe entre les deux positions de la rangee 2), puis les vrais reseaux.
    doubles = sorted(n for n, c in par_reseau.items()
                     if len(c) > 1 and n not in ORDRE_ROUTAGE)
    if any(not n.startswith("unconnected-") for n in doubles):
        raise SystemExit(f"reseaux absents de ORDRE_ROUTAGE : {doubles}")
    for nom in doubles + ORDRE_ROUTAGE:
        routeur.relier(nom, sorted(par_reseau[nom]))

    couches = (pcbnew.F_Cu, pcbnew.B_Cu)
    for nom, c, a, b in fusionner(routeur.segments):
        piste = pcbnew.PCB_TRACK(carte)
        piste.SetStart(mm(a[0] * PAS, a[1] * PAS))
        piste.SetEnd(mm(b[0] * PAS, b[1] * PAS))
        piste.SetLayer(couches[c])
        piste.SetWidth(pcbnew.FromMM(PISTE_PUISSANCE if nom in RESEAUX_PUISSANCE else PISTE_SIGNAL))
        piste.SetNet(reseaux[nom])
        carte.Add(piste)
    for nom, (i, j) in routeur.vias:
        via = pcbnew.PCB_VIA(carte)
        via.SetPosition(mm(i * PAS, j * PAS))
        via.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
        via.SetWidth(pcbnew.F_Cu, pcbnew.FromMM(VIA_DIAMETRE))
        via.SetDrill(pcbnew.FromMM(VIA_PERCAGE))
        via.SetNet(reseaux[nom])
        carte.Add(via)

    # --- Plans de masse et zone sans cuivre sous l'antenne ------------------
    for couche in couches:
        zone = pcbnew.ZONE(carte)
        zone.SetLayer(couche)
        zone.SetNet(reseaux["/GND"])
        zone.SetZoneName("GND")
        zone.SetLocalClearance(pcbnew.FromMM(0.4))
        zone.SetMinThickness(pcbnew.FromMM(0.3))
        zone.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        zone.SetThermalReliefGap(pcbnew.FromMM(0.4))
        zone.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5))
        rectangle_zone(zone, 0, 0, LARGEUR, HAUTEUR)
        carte.Add(zone)
    rectangle_zone(zone_sans_cuivre(carte, "antenne"), *zone_antenne())
    # Aucun cuivre sous les tetes de vis et les entretoises : la plaque alu est
    # a la terre, la masse logique ne doit pas la toucher.
    for k in range(1, 5):
        x, y, _ = PLACEMENT[f"H{k}"]
        disque_zone(zone_sans_cuivre(carte, f"trou H{k}"), x, y, DEGAGEMENT_TROU)
        cercle = pcbnew.PCB_SHAPE(carte)
        cercle.SetShape(pcbnew.SHAPE_T_CIRCLE)
        cercle.SetCenter(mm(x, y))
        cercle.SetEnd(mm(x + 3.2, y))
        cercle.SetLayer(pcbnew.F_SilkS)
        cercle.SetWidth(pcbnew.FromMM(TRAIT_SERIGRAPHIE))
        carte.Add(cercle)

    # --- Serigraphie -------------------------------------------------------
    # Chaque nom de borne est pose a cote de SA pastille, d'apres PLACEMENT.
    texte(carte, "Bras 6DOF - carte porteuse v0.5", 43.0, 3.0, 1.0, justif="gauche")
    texte(carte, "2026-11-25", 43.0, 4.9, 1.0, justif="gauche")
    x, y, _ = PLACEMENT["X1"]            # borne 1 (GND) en haut, borne 2 (5 V) en bas
    texte(carte, "BUCK", x, y - 4.9, 1.0)
    texte(carte, "GND", x, y - 3.1, 1.0)
    texte(carte, "5V", x, y + 2.54 + 3.3, 1.0)
    x, y, _ = PLACEMENT["D1"]
    texte(carte, "D1 1N5819", x + 2.9, y - 5.08, 0.9, angle=90)
    for ref, titre, noms in (("X2", "CAN", ("3V3", "GND", "TX", "RX")),
                             ("X3", "SERVOS", ("TX", "RX", "GND", "NC"))):
        x, y, _ = PLACEMENT[ref]         # borne 1 a gauche
        for i, nom in enumerate(noms):
            texte(carte, nom, x + 2.54 * i, y - 5.3, 1.0, angle=90)
        texte(carte, titre, x + 1.27 * (len(noms) - 1), y - 7.95, 1.0)
    texte(carte, "ENCODEURS", 73.2, 6.3, 1.0)
    for k in (1, 2, 3):
        x, y, _ = PLACEMENT[f"X{3 + k}"]  # borne 1 en bas, les suivantes au-dessus
        for i, nom in enumerate(("3V3", "GND", "SDA", "SCL")):
            texte(carte, nom, x - 3.81, y - 2.54 * i, 1.0, justif="droite")
        texte(carte, f"J{k}", x - 9.1, y - 3.81, 1.5)
    for ref in [f"R{i}" for i in range(1, 10)]:
        x, y, angle = PLACEMENT[ref]     # pastille 2 au-dessus (90) ou au-dessous (270)
        texte(carte, f"{ref} {composants[ref]['valeur']}", x,
              y - 3.81 if angle == 90 else y + 3.81, 0.9, angle=90)

    chemin = ICI / f"{PROJET}.kicad_pcb"
    pcbnew.SaveBoard(str(chemin), carte)
    # Remplissage des plans de masse dans un second processus, sur le fichier
    # relu : le remplissage direct d'une carte neuve plante.
    subprocess.run([sys.executable, "-c",
                    "import pcbnew, sys; c = pcbnew.LoadBoard(sys.argv[1]); "
                    "pcbnew.ZONE_FILLER(c).Fill(c.Zones()); "
                    "pcbnew.SaveBoard(sys.argv[1], c)", str(chemin)], check=True)
    return chemin, len(fusionner(routeur.segments)), len(routeur.vias)


def feuille_de_controle(chemin):
    """La carte a l'echelle 1 (pastilles, serigraphie, contour) avec une regle."""
    carte = pcbnew.LoadBoard(str(chemin))

    def ecrire(contenu, x, y, taille=2.0):
        texte(carte, contenu, x, y, taille, justif="gauche", couche=pcbnew.Dwgs_User)

    def trait(x1, y1, x2, y2, largeur=0.2):
        s = pcbnew.PCB_SHAPE(carte)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(mm(x1, y1))
        s.SetEnd(mm(x2, y2))
        s.SetLayer(pcbnew.Dwgs_User)
        s.SetWidth(pcbnew.FromMM(largeur))
        carte.Add(s)

    ecrire("Carte porteuse a l'echelle 1 : imprimer a 100 %, sans ajustement a la page",
           -60, -30, 2.5)
    ecrire("1. Mesurer le trait ci-dessous : il doit faire 100 mm.", -60, 75)
    trait(-60, 84, 40, 84, 0.3)
    for k in range(11):
        trait(-60 + 10 * k, 82, -60 + 10 * k, 86)
    ecrire(f"2. La carte doit mesurer {LARGEUR:.1f} x {HAUTEUR:.1f} mm.".replace(".", ","),
           -60, 93)
    ecrire("3. Poser chaque piece sur son dessin, pattes sur les pastilles :", -60, 99)
    ecrire("   ESP32, TCA9548A, un bornier de chaque taille, une resistance, la diode.", -60, 104)
    ecrire("   L'ESP32 (3) et le TCA9548A (2) ont plusieurs rangees a droite : noter laquelle convient.",
           -60, 109)
    ecrire("4. Comparer chaque nom ecrit ici au nom imprime sur le module.", -60, 115)
    ecrire("Les cadres fins autour des modules sont leur encombrement estime.", -60, 121)
    ecrire("Les cercles autour des trous sont la place d'une tete de vis M3.", -60, 126)
    with tempfile.TemporaryDirectory() as tmp:
        copie = Path(tmp) / "controle.kicad_pcb"
        pcbnew.SaveBoard(str(copie), carte)
        pdf = ICI / f"{PROJET}_echelle_1.pdf"
        subprocess.run(["kicad-cli", "pcb", "export", "pdf", "--output", str(pdf),
                        "--layers", "F.Mask,F.SilkS,Edge.Cuts,Dwgs.User",
                        "--black-and-white", "--drill-shape-opt", "2", str(copie)],
                       check=True, capture_output=True)
    return pdf


if __name__ == "__main__":
    chemin, nb_pistes, nb_vias = construire()
    print(f"carte ecrite : {chemin} ({nb_pistes} segments de piste, {nb_vias} vias)")
    print("feuille de controle :", feuille_de_controle(chemin))

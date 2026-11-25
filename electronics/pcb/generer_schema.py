#!/usr/bin/env python3
"""Genere le schema KiCad de la carte porteuse (ESP32 + multiplexeur + borniers).

Sorties, dans ce dossier :
  carte_porteuse.kicad_pro   projet (cree seulement s'il n'existe pas)
  carte_porteuse.kicad_sch   schema
  bras_pcb.kicad_sym         symboles des deux modules
  sym-lib-table              declare la bibliotheque de symboles au projet

ATTENTION : relancer ce script ecrase carte_porteuse.kicad_sch. Une fois le
schema retouche a la main dans KiCad, ne plus le relancer.

Source des liaisons : electronics/WIRING.md (2.6 a 2.8) et
electronics/PCB_HANDOFF_2026-11-20.md.

Usage : python3 generer_schema.py
"""
import re
import uuid
from pathlib import Path

ICI = Path(__file__).resolve().parent
PROJET = "carte_porteuse"
BIBLIO = "bras_pcb"
SYMBOLES_KICAD = Path("/usr/share/kicad/symbols")
ESPACE = uuid.UUID("6d0f0a2b-0000-4000-8000-000000000001")
UUID_RACINE = str(uuid.uuid5(ESPACE, "racine"))

# ---------------------------------------------------------------------------
# Brochage des modules. Numero de pastille : rangee 1 du haut vers le bas,
# puis rangee 2 du haut vers le bas (la premiere pastille de la rangee 2 est
# en face de la pastille 1).
# ---------------------------------------------------------------------------

# ESP32 DevKit 30 broches (2 x 15, compte par Jibs le 2026-11-25), antenne en
# haut, USB en bas, vu de dessus. Ordre de la carte DOIT ESP32 DevKit V1 :
# A CONTROLER sur la carte de Jibs. TX2 = GPIO 17, RX2 = GPIO 16, VIN = 5 V.
ESP32_GAUCHE = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26",
                "D27", "D14", "D12", "D13", "GND", "VIN"]
ESP32_DROITE = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "TX2",
                "RX2", "D4", "D2", "D15", "GND", "3V3"]

# Module TCA9548A, 2 rangees de 12. Rangee 1 confirmee par Jibs.
# Rangee 2 : sens A CONTROLER sur le module (ici SC7 en face de VIN, comme
# sur le module violet courant ; inverser la liste si SD2 est en face de VIN).
TCA_RANGEE_1 = ["VIN", "GND", "SDA", "SCL", "RST", "A0", "A1", "A2",
                "SD0", "SC0", "SD1", "SC1"]
TCA_RANGEE_2 = ["SC7", "SD7", "SC6", "SD6", "SC5", "SD5", "SC4", "SD4",
                "SC3", "SD3", "SC2", "SD2"]

# Reseau de chaque broche utilisee. Les autres recoivent un « non connecte ».
RESEAUX_ESP32 = {
    "3V3": "+3V3", "VIN": "+5V", "GND": "GND",
    "D21": "I2C_SDA", "D22": "I2C_SCL",
    "D4": "CAN_TX", "D5": "CAN_RX",
    "TX2": "SERVO_TX", "RX2": "SERVO_RX",
}
RESEAUX_TCA = {
    "VIN": "+3V3", "GND": "GND", "SDA": "I2C_SDA", "SCL": "I2C_SCL",
    "A0": "GND", "A1": "GND", "A2": "GND",
    "SD5": "ENC_J1_SDA", "SC5": "ENC_J1_SCL",
    "SD6": "ENC_J2_SDA", "SC6": "ENC_J2_SCL",
    "SD7": "ENC_J3_SDA", "SC7": "ENC_J3_SCL",
}
TYPES_ESP32 = {"3V3": "power_out", "VIN": "power_in", "GND": "power_in"}

EMPREINTE_R = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal"
EMPREINTE_D = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
EMPREINTE_TROU = "MountingHole:MountingHole_3.2mm_M3"


def empreinte_bornier(n):
    # Bornier vert courant au pas de 2,54 mm (Xinya XY308, equivalent KF128).
    return (f"TerminalBlock:TerminalBlock_Xinya_XY308-2.54-{n}P_"
            f"1x{n:02d}_P2.54mm_Horizontal")


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
_compteur = 0


def uid(cle=None):
    global _compteur
    _compteur += 1
    return str(uuid.uuid5(ESPACE, cle or f"objet-{_compteur}"))


def n(v):
    """Nombre sans zeros inutiles."""
    return f"{round(v, 4):g}"


def bloc_equilibre(texte, debut):
    prof, i, chaine = 0, debut, False
    while True:
        c = texte[i]
        if c == '"' and texte[i - 1] != "\\":
            chaine = not chaine
        elif not chaine:
            if c == "(":
                prof += 1
            elif c == ")":
                prof -= 1
                if prof == 0:
                    return texte[debut:i + 1]
        i += 1


def symbole_kicad(biblio, nom):
    """Copie un symbole d'une bibliotheque KiCad, renomme « biblio:nom »."""
    texte = (SYMBOLES_KICAD / f"{biblio}.kicad_sym").read_text()
    debut = texte.find(f'(symbol "{nom}"\n')
    if debut < 0:
        raise SystemExit(f"symbole introuvable : {biblio}:{nom}")
    bloc = bloc_equilibre(texte, debut)
    if "(extends" in bloc:
        raise SystemExit(f"symbole derive non gere : {biblio}:{nom}")
    return bloc.replace(f'(symbol "{nom}"\n', f'(symbol "{biblio}:{nom}"\n', 1)


def broches(bloc):
    """{numero: (x, y, angle)} en coordonnees du symbole (y vers le haut)."""
    resultat = {}
    for m in re.finditer(r"\(pin \w+ \w+", bloc):
        b = bloc_equilibre(bloc, m.start())
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+) (\d+)\)", b)
        num = re.search(r'\(number "([^"]+)"', b).group(1)
        resultat[num] = (float(at.group(1)), float(at.group(2)), int(at.group(3)))
    return resultat


def police(taille=1.27, cache=False, justif=None):
    j = f" (justify {justif})" if justif else ""
    c = " (hide yes)" if cache else ""
    return f"(effects (font (size {n(taille)} {n(taille)})){j}{c})"


def symbole_module(nom, gauche, droite, demi_largeur, description, empreinte,
                   types=None, prefixe=""):
    """Symbole rectangulaire d'un module a deux rangees de broches."""
    types = types or {}
    nb = max(len(gauche), len(droite))
    haut = (nb - 1) * 1.27
    lignes = [
        f'(symbol "{prefixe}{nom}"',
        "(pin_names (offset 1.016))",
        "(exclude_from_sim no) (in_bom yes) (on_board yes)",
        f'(property "Reference" "U" (at {n(-demi_largeur)} {n(haut + 3.81)} 0) '
        f'{police(justif="left")})',
        f'(property "Value" "{nom}" (at {n(-demi_largeur)} {n(-haut - 3.81)} 0) '
        f'{police(justif="left")})',
        f'(property "Footprint" "{empreinte}" (at 0 0 0) {police(cache=True)})',
        f'(property "Datasheet" "~" (at 0 0 0) {police(cache=True)})',
        f'(property "Description" "{description}" (at 0 0 0) {police(cache=True)})',
        f'(symbol "{nom}_0_1" (rectangle (start {n(-demi_largeur)} {n(haut + 2.54)}) '
        f"(end {n(demi_largeur)} {n(-haut - 2.54)}) "
        "(stroke (width 0.254) (type default)) (fill (type background))))",
        f'(symbol "{nom}_1_1"',
    ]
    numero = 0
    for cote, noms in (("g", gauche), ("d", droite)):
        for i, nom_broche in enumerate(noms):
            numero += 1
            x = -(demi_largeur + 5.08) if cote == "g" else demi_largeur + 5.08
            angle = 0 if cote == "g" else 180
            lignes.append(
                f"(pin {types.get(nom_broche, 'passive')} line "
                f"(at {n(x)} {n(haut - 2.54 * i)} {angle}) (length 5.08) "
                f'(name "{nom_broche}" {police()}) (number "{numero}" {police()}))')
    lignes += [")", "(embedded_fonts no)", ")"]
    return "\n".join(lignes)


# ---------------------------------------------------------------------------
# Construction du schema
# ---------------------------------------------------------------------------
class Schema:
    def __init__(self):
        self.biblio = {}      # lib_id -> bloc du symbole
        self.elements = []
        self.refs = set()

    def declarer(self, lib_id, bloc):
        self.biblio[lib_id] = bloc

    def placer(self, lib_id, ref, valeur, x, y, empreinte="", pos_ref=None,
               pos_val=None, sur_carte=True, nomenclature=True):
        """Pose un symbole (sans rotation). Renvoie {numero: (x, y, angle)}."""
        assert ref not in self.refs, ref
        self.refs.add(ref)
        bloc = self.biblio[lib_id]
        pins = broches(bloc)
        rx, ry, rj = pos_ref or (x, y - 5.08, None)
        vx, vy, vj = pos_val or (x, y + 5.08, None)
        cache_ref = ref.startswith("#")
        oui_non = "yes" if sur_carte else "no"
        lignes = [
            f'(symbol (lib_id "{lib_id}") (at {n(x)} {n(y)} 0) (unit 1)',
            f"(exclude_from_sim no) (in_bom {'yes' if sur_carte and nomenclature else 'no'}) "
            f"(on_board {oui_non}) (dnp no)",
            f'(uuid "{uid("sym-" + ref)}")',
            f'(property "Reference" "{ref}" (at {n(rx)} {n(ry)} 0) '
            f"{police(cache=cache_ref, justif=rj)})",
            f'(property "Value" "{valeur}" (at {n(vx)} {n(vy)} 0) {police(justif=vj)})',
            f'(property "Footprint" "{empreinte}" (at {n(x)} {n(y)} 0) {police(cache=True)})',
            f'(property "Datasheet" "~" (at {n(x)} {n(y)} 0) {police(cache=True)})',
            f'(property "Description" "" (at {n(x)} {n(y)} 0) {police(cache=True)})',
        ]
        for num in pins:
            lignes.append(f'(pin "{num}" (uuid "{uid(f"pin-{ref}-{num}")}"))')
        lignes.append(
            f'(instances (project "{PROJET}" (path "/{UUID_RACINE}" '
            f'(reference "{ref}") (unit 1))))')
        lignes.append(")")
        self.elements.append("\n".join(lignes))
        return {num: (x + px, y - py, a) for num, (px, py, a) in pins.items()}

    def etiquette(self, nom, position):
        """Etiquette de reseau au bout d'une broche, ecrite vers l'exterieur."""
        x, y, angle_broche = position
        angle, justif = {0: (180, "right bottom"), 180: (0, "left bottom"),
                         270: (90, "left bottom"), 90: (270, "right bottom")}[angle_broche]
        self.elements.append(
            f'(label "{nom}" (at {n(x)} {n(y)} {angle}) {police(justif=justif)} '
            f'(uuid "{uid()}"))')

    def non_connecte(self, position):
        self.elements.append(
            f'(no_connect (at {n(position[0])} {n(position[1])}) (uuid "{uid()}"))')

    def texte(self, contenu, x, y, taille=1.27):
        contenu = contenu.replace('"', "'").replace("\n", "\\n")
        self.elements.append(
            f'(text "{contenu}" (exclude_from_sim no) (at {n(x)} {n(y)} 0) '
            f'{police(taille, justif="left bottom")} (uuid "{uid()}"))')

    def ecrire(self, chemin):
        corps = "\n".join([
            "(kicad_sch (version 20250114) (generator \"eeschema\") "
            "(generator_version \"9.0\")",
            f'(uuid "{UUID_RACINE}")',
            '(paper "A4")',
            '(title_block (title "Bras 6DOF : carte porteuse ESP32 et multiplexeur")'
            ' (date "2026-11-25") (rev "0.5")'
            ' (comment 1 "Genere par generer_schema.py")'
            ' (comment 2 "CAN, buck et 12 V hors de la carte"))',
            "(lib_symbols", *self.biblio.values(), ")",
            *self.elements,
            '(sheet_instances (path "/" (page "1")))',
            "(embedded_fonts no)",
            ")",
        ])
        chemin.write_text(corps + "\n")


def construire():
    s = Schema()
    esp = "ESP32_DevKit_30"
    tca = "TCA9548A_Module"
    args_esp = (esp, ESP32_GAUCHE, ESP32_DROITE, 12.7,
                "ESP32 DevKit 30 broches, rangees a 22,86, 25,4 ou 27,94 mm, sur barrettes",
                f"{BIBLIO}:ESP32_DevKit_30_P22.86_25.4_ou_27.94mm", TYPES_ESP32)
    args_tca = (tca, TCA_RANGEE_1, TCA_RANGEE_2, 10.16,
                "Module multiplexeur I2C TCA9548A, 2 x 12 broches, rangees a 17,78 ou 20,32 mm",
                f"{BIBLIO}:TCA9548A_Module_P17.78_ou_20.32mm")
    s.declarer(f"{BIBLIO}:{esp}", symbole_module(*args_esp, prefixe=f"{BIBLIO}:"))
    s.declarer(f"{BIBLIO}:{tca}", symbole_module(*args_tca, prefixe=f"{BIBLIO}:"))
    for biblio, nom in [("Device", "R"), ("Device", "D_Schottky"),
                        ("Connector", "Screw_Terminal_01x02"),
                        ("Connector", "Screw_Terminal_01x03"),
                        ("Connector", "Screw_Terminal_01x04"),
                        ("Mechanical", "MountingHole"), ("power", "PWR_FLAG")]:
        s.declarer(f"{biblio}:{nom}", symbole_kicad(biblio, nom))

    # --- ESP32 -------------------------------------------------------------
    ex, ey = 76.2, 96.52
    pins = s.placer(f"{BIBLIO}:{esp}", "U1", "ESP32 DevKit 30", ex, ey,
                    f"{BIBLIO}:ESP32_DevKit_30_P22.86_25.4_ou_27.94mm",
                    pos_ref=(ex - 12.7, ey - 22.86, "left"),
                    pos_val=(ex - 12.7, ey + 22.86, "left"))
    for i, nom in enumerate(ESP32_GAUCHE + ESP32_DROITE, start=1):
        if nom in RESEAUX_ESP32:
            s.etiquette(RESEAUX_ESP32[nom], pins[str(i)])
        else:
            s.non_connecte(pins[str(i)])
    s.texte("Antenne en haut, USB en bas, vu de dessus.\\n"
            "Broches 1 a 15 : rangee gauche. 16 a 30 : rangee droite.",
            ex - 12.7, ey + 30.48)

    # --- Multiplexeur ------------------------------------------------------
    tx, ty = 160.02, 96.52
    pins = s.placer(f"{BIBLIO}:{tca}", "U2", "TCA9548A (adresse 0x70)", tx, ty,
                    f"{BIBLIO}:TCA9548A_Module_P17.78_ou_20.32mm",
                    pos_ref=(tx - 10.16, ty - 19.05, "left"),
                    pos_val=(tx - 10.16, ty + 19.05, "left"))
    for i, nom in enumerate(TCA_RANGEE_1 + TCA_RANGEE_2, start=1):
        if nom in RESEAUX_TCA:
            s.etiquette(RESEAUX_TCA[nom], pins[str(i)])
        else:
            s.non_connecte(pins[str(i)])
    s.texte("Canaux 5, 6, 7 = encodeurs J1, J2, J3.\\n"
            "RST et canaux 0 a 4 non cables.", tx - 10.16, ty + 26.67)

    # --- Resistances de tirage ---------------------------------------------
    tirages = ["I2C_SDA", "I2C_SCL", "ENC_J1_SDA", "ENC_J1_SCL", "ENC_J2_SDA",
               "ENC_J2_SCL", "ENC_J3_SDA", "ENC_J3_SCL"]
    for i, reseau in enumerate(tirages):
        x = 137.16 + 10.16 * i
        y = 40.64
        pins = s.placer("Device:R", f"R{i + 1}", "2k2", x, y, EMPREINTE_R,
                        pos_ref=(x + 2.54, y - 1.27, "left"),
                        pos_val=(x + 2.54, y + 1.27, "left"))
        s.etiquette("+3V3", pins["1"])
        s.etiquette(reseau, pins["2"])
    # Tirage de la ligne CAN TX : GPIO 4 est tire vers le bas pendant un reset
    # de l'ESP32, ce qui tiendrait le bus CAN a l'etat dominant.
    x = 137.16 + 10.16 * 8
    pins = s.placer("Device:R", "R9", "10k", x, 40.64, EMPREINTE_R,
                    pos_ref=(x + 2.54, 39.37, "left"),
                    pos_val=(x + 2.54, 41.91, "left"))
    s.etiquette("+3V3", pins["1"])
    s.etiquette("CAN_TX", pins["2"])
    s.texte("Tirages vers le 3V3. I2C : R1, R2 cote ESP32 ; R3 a R8 cote encodeurs.\\n"
            "R9 : tient la ligne CAN TX au repos pendant un reset de l'ESP32.",
            137.16, 22.86)

    # --- Borniers ----------------------------------------------------------
    def bornier(ref, titre, x, y, reseaux):
        nb = len(reseaux)
        pins = s.placer(f"Connector:Screw_Terminal_01x{nb:02d}", ref, titre, x, y,
                        empreinte_bornier(nb),
                        pos_ref=(x + 2.54, y - 1.27, "left"),
                        pos_val=(x + 2.54, y + 1.27, "left"))
        for i, reseau in enumerate(reseaux, start=1):
            if reseau is None:           # borne libre
                s.non_connecte(pins[str(i)])
            else:
                s.etiquette(reseau, pins[str(i)])

    bornier("X1", "5 V du buck : GND, 5V", 40.64, 35.56, ["GND", "+5V_BUCK"])
    # Diode en serie : protege d'une inversion des fils du 5 V et empeche l'USB
    # d'alimenter le buck a l'envers quand le 12 V est coupe.
    pins = s.placer("Device:D_Schottky", "D1", "1N5819", 45.72, 55.88, EMPREINTE_D,
                    pos_ref=(45.72, 52.07, None), pos_val=(45.72, 59.69, None))
    s.etiquette("+5V", pins["1"])
    s.etiquette("+5V_BUCK", pins["2"])
    s.texte("D1 : contre l'inversion du 5 V et le retour de l'USB vers le buck.",
            22.86, 64.77)
    bornier("X2", "Module CAN : 3V3, GND, TX, RX", 40.64, 149.86,
            ["+3V3", "GND", "CAN_TX", "CAN_RX"])
    # 4 poles au lieu de 3 : pas de bornier a 3 poles sur le campus. La
    # quatrieme borne n'est reliee a rien.
    bornier("X3", "Adaptateur servos : TX, RX, GND, libre", 40.64, 172.72,
            ["SERVO_TX", "SERVO_RX", "GND", None])
    for i in range(3):
        j = i + 1
        bornier(f"X{4 + i}", f"Encodeur J{j} : 3V3, GND, SDA, SCL", 233.68,
                86.36 + 20.32 * i,
                ["+3V3", "GND", f"ENC_J{j}_SDA", f"ENC_J{j}_SCL"])
    s.texte("TX et RX portent les noms des pastilles du module ou de l'adaptateur :\\n"
            "relier TX a TX et RX a RX, sans croisement.", 22.86, 187.96)

    # --- Indicateurs d'alimentation (pour le controle electrique) ----------
    for ref, reseau, x in (("#FLG01", "+5V", 76.2), ("#FLG02", "GND", 88.9)):
        pins = s.placer("power:PWR_FLAG", ref, "PWR_FLAG", x, 35.56,
                        pos_ref=(x, 33.655, None), pos_val=(x, 31.75, None),
                        sur_carte=False)
        px, py, _ = pins["1"]
        s.etiquette(reseau, (px, py, 90))

    # --- Trous de fixation -------------------------------------------------
    for i in range(4):
        x = 96.52 + 12.7 * i
        s.placer("Mechanical:MountingHole", f"H{i + 1}", "M3", x, 172.72,
                 EMPREINTE_TROU, pos_ref=(x, 167.64, None), pos_val=(x, 177.8, None),
                 nomenclature=False)
    s.texte("4 trous de fixation M3", 96.52, 162.56)

    s.ecrire(ICI / f"{PROJET}.kicad_sch")

    # Bibliotheque de symboles du projet
    (ICI / f"{BIBLIO}.kicad_sym").write_text(
        '(kicad_symbol_lib (version 20241209) (generator "generer_schema.py") '
        '(generator_version "9.0")\n'
        + symbole_module(*args_esp) + "\n" + symbole_module(*args_tca) + "\n)\n")
    (ICI / "sym-lib-table").write_text(
        "(sym_lib_table\n  (version 7)\n"
        f'  (lib (name "{BIBLIO}")(type "KiCad")'
        f'(uri "${{KIPRJMOD}}/{BIBLIO}.kicad_sym")(options "")'
        '(descr "Modules de la carte porteuse du bras"))\n)\n')
    projet = ICI / f"{PROJET}.kicad_pro"
    if not projet.exists():
        projet.write_text('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n'
                          '    "version": 3\n  }\n}\n' % PROJET)


if __name__ == "__main__":
    construire()
    print("schema ecrit :", ICI / f"{PROJET}.kicad_sch")

#!/usr/bin/env python3
"""Exporte les fichiers de fabrication de la carte porteuse (PCBWay, ACI).

Lit carte_porteuse.kicad_pcb tel qu'il est sur le disque, donc aussi apres une
retouche a la main dans KiCad.

1. Lance le controle des regles (DRC) avec la comparaison au schema. S'il reste
   un defaut, rien n'est exporte.
2. Ecrit les Gerber et le fichier de percage dans fabrication/.
3. En fait une archive carte_porteuse_gerbers.zip, a deposer sur le site du
   fabricant.

Usage : python3 exporter_fabrication.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
CARTE = ICI / "carte_porteuse.kicad_pcb"
DOSSIER = ICI / "fabrication"
ARCHIVE = ICI / "carte_porteuse_gerbers.zip"
COUCHES = "F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts"


def controle():
    with tempfile.TemporaryDirectory() as tmp:
        rapport = Path(tmp) / "drc.rpt"
        sortie = subprocess.run(["kicad-cli", "pcb", "drc", "--schematic-parity",
                                 "--severity-all", "--output", str(rapport), str(CARTE)],
                                check=True, capture_output=True, text=True)
        texte = rapport.read_text()
    # Sans schema lisible, kicad-cli saute la comparaison sans le signaler dans
    # le rapport : exiger la ligne qui prouve qu'elle a eu lieu.
    if "schematic parity issues" not in sortie.stdout + sortie.stderr:
        print(sortie.stdout, sortie.stderr)
        sys.exit("La comparaison au schema n'a pas ete faite : rien n'est exporte.")
    comptes = [int(v) for v in re.findall(r"\*\* Found (\d+) ", texte)]
    if any(comptes):
        print(texte)
        sys.exit("Le controle des regles signale des defauts : rien n'est exporte.")
    print("controle des regles : 0 defaut, 0 liaison manquante, schema et carte identiques")


def exporter():
    if DOSSIER.exists():
        shutil.rmtree(DOSSIER)
    DOSSIER.mkdir()
    subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "--output", str(DOSSIER),
                    "--layers", COUCHES, "--subtract-soldermask", str(CARTE)],
                   check=True, capture_output=True)
    subprocess.run(["kicad-cli", "pcb", "export", "drill", "--output", str(DOSSIER),
                    "--format", "excellon", "--excellon-units", "mm",
                    "--excellon-separate-th", str(CARTE)],
                   check=True, capture_output=True)
    fichiers = sorted(f for f in DOSSIER.iterdir() if f.suffix != ".gbrjob")
    with zipfile.ZipFile(ARCHIVE, "w", zipfile.ZIP_DEFLATED) as archive:
        for f in fichiers:
            archive.write(f, f.name)
    for f in fichiers:
        print("  ", f.name)
    print("archive :", ARCHIVE)


if __name__ == "__main__":
    controle()
    exporter()

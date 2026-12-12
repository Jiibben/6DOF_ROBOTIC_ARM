"""Mesure le tremblement a l'arret : ouvre le port une seule fois (sans reset
de la carte), envoie "etat" en lecture seule et releve les angles pendant 20 s.
Les deux cartes logiques partagent le port de l'ESP32 unique (tools/port_bras.py)."""
import re, statistics as st, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import port_bras  # noqa: E402

DUREE = 20.0
ports = {nom: port_bras.Liaison(nom) for nom in port_bras.PREFIXES}
time.sleep(2)
for s in ports.values():
    s.vider()

mesures = {f"J{i}": [] for i in range(1, 7)}
brut = {f"J{i}": [] for i in range(1, 7)}
debut = time.time()
dernier_envoi = 0
while time.time() - debut < DUREE:
    if time.time() - dernier_envoi > 0.5:
        for s in ports.values():
            s.ecrire("etat")
        dernier_envoi = time.time()
    time.sleep(0.02)
    for nom, s in ports.items():
        for t in s.lire():
            m = re.search(r"ETAT;(J\d);.*articulation (-?[\d.]+) deg", t)
            if m and m.group(1) in mesures:
                mesures[m.group(1)].append(float(m.group(2)))
            m2 = re.search(r"ETAT;(J\d);.*encodeur (\d+)", t)
            if m2 and m2.group(1) in brut:
                brut[m2.group(1)].append(int(m2.group(2)))
for s in ports.values():
    s.fermer()

print(f"Mesure de {DUREE:.0f} s, bras a l'arret (moteurs tenus)")
for j in mesures:
    v = mesures[j]
    if len(v) < 5:
        print(f"{j}: pas assez de lectures ({len(v)})")
        continue
    print(f"{j}: {len(v)} lectures | moyenne {st.mean(v):+.3f} deg | ecart-type {st.pstdev(v):.3f} deg | min {min(v):+.2f} | max {max(v):+.2f} | plage {max(v)-min(v):.2f}")

"""Mesure le tremblement a l'arret : ouvre chaque port une seule fois (sans reset
de la carte), envoie "etat" en lecture seule et releve les angles pendant 20 s."""
import re, statistics as st, time
import serial

PORTS = {
    "principal": "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0",
    "servos": "/dev/serial/by-id/usb-Silicon_Labs_CP2102_USB_to_UART_Bridge_Controller_0001-if00-port0",
}
DUREE = 20.0
ports = {}
for nom, chemin in PORTS.items():
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = chemin, 115200, 0.2
    s.dtr, s.rts = False, False
    s.open()
    ports[nom] = s
time.sleep(2)
for s in ports.values():
    s.reset_input_buffer()

mesures = {f"J{i}": [] for i in range(1, 7)}
brut = {f"J{i}": [] for i in range(1, 7)}
debut = time.time()
tampon = {nom: b"" for nom in ports}
dernier_envoi = 0
while time.time() - debut < DUREE:
    if time.time() - dernier_envoi > 0.5:
        for s in ports.values():
            s.write(b"etat\n")
        dernier_envoi = time.time()
    for nom, s in ports.items():
        tampon[nom] += s.read(1024)
        *lignes, tampon[nom] = tampon[nom].split(b"\n")
        for l in lignes:
            t = l.decode(errors="replace")
            m = re.search(r"ETAT;(J\d);.*articulation (-?[\d.]+) deg", t)
            if m and m.group(1) in mesures:
                mesures[m.group(1)].append(float(m.group(2)))
            m2 = re.search(r"ETAT;(J\d);.*encodeur (\d+)", t)
            if m2 and m2.group(1) in brut:
                brut[m2.group(1)].append(int(m2.group(2)))
for s in ports.values():
    s.close()

print(f"Mesure de {DUREE:.0f} s, bras a l'arret (moteurs tenus)")
for j in mesures:
    v = mesures[j]
    if len(v) < 5:
        print(f"{j}: pas assez de lectures ({len(v)})")
        continue
    print(f"{j}: {len(v)} lectures | moyenne {st.mean(v):+.3f} deg | ecart-type {st.pstdev(v):.3f} deg | min {min(v):+.2f} | max {max(v):+.2f} | plage {max(v)-min(v):.2f}")

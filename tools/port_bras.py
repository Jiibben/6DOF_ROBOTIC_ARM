"""Port USB du bras : un seul ESP32 depuis le regroupement (2026-12-12).

L'ESP32 de la carte porteuse fait tourner les deux programmes du bras, chacun
dans sa tache : "principal" (J1 a J3) et "servos" (J4 a J6, par l'adaptateur
Waveshare). Ils partagent ce port (firmware/include/canal.h) :
    PC -> ESP32   "s:<commande>" va aux servos, toute autre ligne au principal ;
    ESP32 -> PC   les lignes des servos arrivent precedees de "s:".
Ce module ouvre le port une seule fois et rend une liaison par carte logique,
qui ajoute et retire le prefixe : pour le reste du code, il y a toujours deux
cartes, avec les memes commandes qu'avant.

Le port est ouvert sans toucher aux lignes DTR/RTS, pour ne pas redemarrer
l'ESP32 (comme tools/jog.py et la webapp le faisaient deja).
"""
import queue
import threading
import time
from collections import deque

PORT = "/dev/serial/by-id/usb-1a86_USB_Serial-if00-port0"
DEBIT = 460800                 # firmware/include/canal.h, DEBIT_LIAISON_PC
PREFIXES = {"principal": "", "servos": "s:"}
IDENTITES = {"principal": "QUI;bras6dof-principal", "servos": "QUI;bras6dof-servos"}


class PortPartage:
    """Le port serie, lu par un seul fil d'execution qui trie les lignes par prefixe."""

    def __init__(self, port, debit):
        import serial  # ici, pour que la simulation et les tests n'en aient pas besoin
        self.s = serial.Serial()
        self.s.port = port
        self.s.baudrate = debit
        self.s.timeout = 0.02
        self.s.write_timeout = 0.2
        self.s.dtr = False
        self.s.rts = False
        self.s.open()
        self.port, self.debit = port, debit
        self.files = {p: queue.Queue() for p in PREFIXES.values()}
        # Instant d'arrivee des lignes de mesure "T;" (diagnostic de cadence), par carte.
        self.arrivees_T = {p: deque(maxlen=5000) for p in PREFIXES.values()}
        self.verrou_ecriture = threading.Lock()
        self.utilisateurs = 0
        self.ouvert = True
        self.erreur = None
        threading.Thread(target=self._lecture, daemon=True).start()

    def _prefixe(self, ligne):
        for p in PREFIXES.values():
            if p and ligne.startswith(p):
                return p
        return ""

    def _lecture(self):
        tampon = b""
        while self.ouvert:
            try:
                # Rend ce qui est deja arrive, sans attendre un tampon plein.
                tampon += self.s.read(max(1, self.s.in_waiting))
            except Exception as e:  # port debranche
                self.erreur = str(e)
                return
            *completes, tampon = tampon.split(b"\n")
            for l in completes:
                l = l.decode(errors="replace").strip()
                p = self._prefixe(l)
                l = l[len(p):].strip()
                if l:
                    if l.startswith("T;"):
                        self.arrivees_T[p].append(time.monotonic())
                    self.files[p].put(l)

    def ecrire(self, prefixe, ligne):
        if self.erreur:
            raise OSError(self.erreur)
        with self.verrou_ecriture:
            self.s.write((prefixe + ligne).encode() + b"\n")

    def fermer(self):
        self.ouvert = False
        try:
            self.s.close()
        except Exception:
            pass


_ouverts = {}                  # port -> PortPartage
_verrou_ouverts = threading.Lock()


class Liaison:
    """Une carte logique ("principal" ou "servos") sur le port partage.
    Meme interface que webapp/serveur/faux_bras.FauxBras : ecrire(ligne),
    lire() -> lignes recues, fermer()."""

    def __init__(self, carte, port=PORT, debit=DEBIT):
        if carte not in PREFIXES:
            raise ValueError(f"carte inconnue : {carte!r} (principal ou servos)")
        self.carte, self.prefixe = carte, PREFIXES[carte]
        with _verrou_ouverts:
            partage = _ouverts.get(port)
            if partage is None or not partage.ouvert:
                partage = _ouverts[port] = PortPartage(port, debit)
            elif partage.debit != debit:
                raise ValueError(f"{port} deja ouvert a {partage.debit} bauds")
            partage.utilisateurs += 1
        self.partage = partage
        self.ferme = False

    @property
    def erreur(self):
        return self.partage.erreur

    def ecrire(self, ligne):
        self.partage.ecrire(self.prefixe, ligne)

    def lire(self):
        if self.partage.erreur:
            raise OSError(self.partage.erreur)
        lignes, file = [], self.partage.files[self.prefixe]
        while True:
            try:
                lignes.append(file.get_nowait())
            except queue.Empty:
                return lignes

    def vider(self):
        """Oublie les lignes deja recues pour cette carte."""
        self.lire()

    def arreter(self):
        """Ligne vide (ou "s:" seul) : tout caractere recu arrete un mouvement en cours."""
        self.ecrire("")

    def intervalles_T_ms(self):
        """Ecarts (ms) entre lignes T arrivees depuis le dernier appel, puis oubli."""
        arrivees = self.partage.arrivees_T[self.prefixe]
        instants = list(arrivees)
        arrivees.clear()
        if instants:
            arrivees.append(instants[-1])   # garde le dernier pour le prochain ecart
        return [(b - a) * 1000 for a, b in zip(instants, instants[1:])]

    def fermer(self):
        if self.ferme:
            return
        self.ferme = True
        with _verrou_ouverts:
            self.partage.utilisateurs -= 1
            if self.partage.utilisateurs <= 0:
                self.partage.fermer()
                if _ouverts.get(self.partage.port) is self.partage:
                    del _ouverts[self.partage.port]

"""Liaison serie avec une carte. Meme interface que faux_bras.FauxBras :
ecrire(ligne), lire() -> lignes recues, fermer()."""
import queue
import threading
import time
from collections import deque


class PortSerie:
    def __init__(self, port, debit):
        import serial  # ici, pour que la simulation n'en ait pas besoin
        # Sans toucher aux lignes DTR/RTS, pour ne pas redemarrer l'ESP32
        # (comme tools/jog.py).
        self.s = serial.Serial()
        self.s.port = port
        self.s.baudrate = debit
        self.s.timeout = 0.02
        self.s.write_timeout = 0.2
        self.s.dtr = False
        self.s.rts = False
        self.s.open()
        self.recues = queue.Queue()
        self.ouvert = True
        self.erreur = None
        # Instant d'arrivee des lignes de mesure "T;" (diagnostic de cadence).
        self.arrivees_T = deque(maxlen=5000)
        threading.Thread(target=self._lecture, daemon=True).start()

    def _lecture(self):
        tampon = b""
        while self.ouvert:
            try:
                # Rend ce qui est deja arrive, sans attendre 256 octets : la
                # lecture ne retarde plus les lignes d'environ 20 ms.
                tampon += self.s.read(max(1, self.s.in_waiting))
            except Exception as e:  # port debranche
                self.erreur = str(e)
                return
            *completes, tampon = tampon.split(b"\n")
            for l in completes:
                l = l.decode(errors="replace").strip()
                if l:
                    if l.startswith("T;"):
                        self.arrivees_T.append(time.monotonic())
                    self.recues.put(l)

    def intervalles_T_ms(self):
        """Ecarts (ms) entre lignes T arrivees depuis le dernier appel, puis oubli."""
        instants = list(self.arrivees_T)
        self.arrivees_T.clear()
        if len(instants) >= 2:
            self.arrivees_T.append(instants[-1])   # garde le dernier pour le prochain ecart
            return [(b - a) * 1000 for a, b in zip(instants, instants[1:])]
        if instants:
            self.arrivees_T.append(instants[-1])
        return []

    def ecrire(self, ligne):
        if self.erreur:
            raise OSError(self.erreur)
        self.s.write(ligne.encode() + b"\n")

    def lire(self):
        if self.erreur:
            raise OSError(self.erreur)
        lignes = []
        while True:
            try:
                lignes.append(self.recues.get_nowait())
            except queue.Empty:
                return lignes

    def fermer(self):
        self.ouvert = False
        try:
            self.s.close()
        except Exception:
            pass

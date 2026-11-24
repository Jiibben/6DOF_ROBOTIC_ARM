"""Liaison serie avec une carte. Meme interface que faux_bras.FauxBras :
ecrire(ligne), lire() -> lignes recues, fermer()."""
import queue
import threading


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
        threading.Thread(target=self._lecture, daemon=True).start()

    def _lecture(self):
        tampon = b""
        while self.ouvert:
            try:
                tampon += self.s.read(256)
            except Exception as e:  # port debranche
                self.erreur = str(e)
                return
            *completes, tampon = tampon.split(b"\n")
            for l in completes:
                l = l.decode(errors="replace").strip()
                if l:
                    self.recues.put(l)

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

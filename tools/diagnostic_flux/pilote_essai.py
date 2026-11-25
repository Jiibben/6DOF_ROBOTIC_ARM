"""Pilote de l'essai de vitesse : parle a la webapp deja lancee (127.0.0.1:8770)
par son WebSocket /ws, exactement comme le navigateur.

Sequence : connecter (reel) -> diagnostic -> activer -> demo_lignes a allure
1.0, 0.7, 0.5 -> desactiver. S'arrete au premier message d'erreur, avec un
arret immediat. Journal : scratchpad/essai_journal.txt
"""
import json
import socket
import sys
import time

from wsproto import ConnectionType, WSConnection
from wsproto.events import AcceptConnection, Request, TextMessage

HOTE, PORT = "127.0.0.1", 8770
JOURNAL = __import__("os").path.join(__import__("tempfile").gettempdir(), "essai_journal.txt")
SEQUENCE = "demo_lignes"
ALLURES = [1.0, 0.7, 0.5]


class Arret(Exception):
    pass


class Client:
    def __init__(self):
        self.sock = socket.create_connection((HOTE, PORT), timeout=5)
        self.conn = WSConnection(ConnectionType.CLIENT)
        self.sock.sendall(self.conn.send(Request(host=f"{HOTE}:{PORT}", target="/ws")))
        self.buf = ""
        self.etat = {}
        self.reps = {}
        self.vus = set()          # numeros de messages deja traites
        self.textes = []          # textes des messages recus, dans l'ordre
        self.next_id = 1
        self.ouvert = False
        self.debut = time.monotonic()   # les messages de la premiere seconde sont l'historique
        while not self.ouvert:
            self._pompe(2.0)

    def _ecrit(self, ligne):
        with open(JOURNAL, "a") as f:
            f.write(time.strftime("%H:%M:%S ") + ligne + "\n")
        print(ligne, flush=True)

    def _pompe(self, delai):
        self.sock.settimeout(delai)
        try:
            donnees = self.sock.recv(65536)
        except socket.timeout:
            return
        if not donnees:
            raise Arret("connexion fermee par la webapp")
        self.conn.receive_data(donnees)
        for ev in self.conn.events():
            if isinstance(ev, AcceptConnection):
                self.ouvert = True
            elif isinstance(ev, TextMessage):
                self.buf += ev.data
                if ev.message_finished:
                    m = json.loads(self.buf)
                    self.buf = ""
                    self._traite(m)

    def _traite(self, m):
        if "rep" in m:
            self.reps[m["rep"]] = m
        if "etat" in m:
            self.etat = m["etat"]
            for msg in self.etat.get("messages", []):
                if msg["n"] in self.vus:
                    continue
                self.vus.add(msg["n"])
                self.textes.append(msg["texte"])
                self._ecrit(f"  [{msg['niveau']}] {msg['texte']}")
                historique = time.monotonic() - self.debut < 3.0
                if msg["niveau"] == "erreur" and not historique:
                    raise Arret("erreur de la webapp : " + msg["texte"])

    def ordre(self, cmd, **kw):
        numero = self.next_id
        self.next_id += 1
        envoi = {"cmd": cmd, "id": numero, **kw}
        self._ecrit(f"> {cmd} {kw if kw else ''}".rstrip())
        self.sock.sendall(self.conn.send(TextMessage(data=json.dumps(envoi))))
        debut = time.monotonic()
        while numero not in self.reps:
            self._pompe(0.2)
            if time.monotonic() - debut > 15:
                raise Arret(f"pas de reponse a {cmd}")
        rep = self.reps[numero]
        if not rep.get("ok"):
            raise Arret(f"{cmd} refuse : {rep.get('erreur')}")
        return rep

    def attendre(self, condition, delai, quoi):
        debut = time.monotonic()
        while not condition():
            self._pompe(0.2)
            if time.monotonic() - debut > delai:
                raise Arret(f"delai depasse : {quoi}")

    def rester(self, secondes):
        fin = time.monotonic() + secondes
        while time.monotonic() < fin:
            self._pompe(0.2)


def main():
    c = Client()
    try:
        c.ordre("connecter", mode="reel")
        c.attendre(lambda: c.etat.get("etat") == "repos", 40, "connexion aux cartes")
        c._ecrit(f"etat : {c.etat.get('etat')}, mouvement {c.etat.get('mouvement')}")
        c.ordre("diagnostic")
        c.rester(3)
        c.ordre("activer")
        c.attendre(lambda: c.etat.get("etat") == "actif", 15, "activation")
        c._ecrit("actif : le bras doit rester immobile ; attente de 5 s")
        c.rester(5)
        for allure in ALLURES:
            c._ecrit(f"--- essai : {SEQUENCE} a allure {allure} ---")
            c.ordre("allure", valeur=allure)
            debut = time.monotonic()
            c.ordre("sequence", nom=SEQUENCE)
            fin_ok = f"sequence {SEQUENCE} : termine."
            n0 = sum(fin_ok in t for t in c.textes)
            c.attendre(lambda: sum(fin_ok in t for t in c.textes) > n0, 600,
                       f"fin de {SEQUENCE} a {allure}")
            c._ecrit(f"--- fin : {time.monotonic() - debut:.0f} s ---")
            c.rester(5)
        c.ordre("desactiver")
        c.attendre(lambda: c.etat.get("etat") == "repos", 15, "desactivation")
        c._ecrit("termine : bras tenu en repos, webapp toujours connectee")
    except Arret as e:
        c._ecrit(f"ARRET DE L'ESSAI : {e}")
        try:
            c.ordre("arret_immediat")
            c.ordre("desactiver")
        except Arret as e2:
            c._ecrit(f"arret incomplet : {e2}")
        sys.exit(1)


if __name__ == "__main__":
    main()

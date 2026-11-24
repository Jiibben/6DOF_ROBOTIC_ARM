#!/usr/bin/env python3
"""Lance l'application web du bras.

    python3 webapp/lancer.py            demarre en simulation (aucun materiel)
    python3 webapp/lancer.py --reel     ne se connecte a rien : choisir
                                        "Bras reel" dans l'interface
    python3 webapp/lancer.py --port 8770

Puis ouvrir http://127.0.0.1:8770 dans un navigateur.
Mode d'emploi : webapp/LISEZ_MOI.md.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    p = argparse.ArgumentParser(description="Application web du bras 6DOF")
    p.add_argument("--reel", action="store_true", help="ne pas demarrer la simulation")
    p.add_argument("--port", type=int, default=8770)
    args = p.parse_args()

    import socket
    essai = socket.socket()
    # Sans cela, le port reste "pris" une minute apres l'arret du serveur
    # precedent si un onglet du navigateur y etait encore relie.
    essai.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        essai.bind(("127.0.0.1", args.port))
    except OSError:
        sys.exit(f"Le port {args.port} est deja pris par un autre programme. "
                 f"Essayer : python3 webapp/lancer.py --port {args.port + 1}")
    finally:
        essai.close()

    import uvicorn
    from serveur.app import app, pilote

    if not args.reel:
        pilote.connecter("simulation")
    print(f"\n  Bras 6DOF : http://127.0.0.1:{args.port}\n")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

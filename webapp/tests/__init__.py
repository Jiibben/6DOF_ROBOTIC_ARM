"""Les essais n'ecrivent pas dans le vrai logs/ (donnees du bras).

Ce fichier est execute avant tout module de test : le dossier des journaux
est fixe ici, avant l'import de serveur.reglages par un module quelconque.
"""
import os
import tempfile

os.environ.setdefault("BRAS_JOURNAUX", tempfile.mkdtemp(prefix="bras_test_"))

import errno
import os
import tempfile
import unittest

from fletchscore.gui.ecriture_fichier import essayer_ecriture, nom_fichier_propose
from fletchscore.io.import_csv import exporter_clubs_csv


def _echec(erreur: Exception):
    def ecrire() -> None:
        raise erreur

    return ecrire


class TestEssayerEcriture(unittest.TestCase):
    def test_succes_sans_message(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "clubs.csv")
            self.assertIsNone(
                essayer_ecriture(lambda: exporter_clubs_csv([], chemin), chemin, "fr")
            )
            self.assertTrue(os.path.exists(chemin))

    def test_dossier_inexistant(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "absent", "clubs.csv")
            with self.assertLogs("fletchscore.gui.ecriture_fichier", "WARNING"):
                message = essayer_ecriture(lambda: exporter_clubs_csv([], chemin), chemin, "fr")
        self.assertIn("dossier n'existe pas", message)
        self.assertIn(chemin, message)

    def test_fichier_ouvert_ailleurs_et_disque_plein(self):
        """Erreurs simulées : Windows refuse d'écrire un fichier ouvert dans Excel."""
        for erreur, attendu in (
            (PermissionError(errno.EACCES, "Permission denied"), "ferme-le"),
            (OSError(errno.ENOSPC, "No space left on device"), "No space left"),
        ):
            with self.subTest(attendu), self.assertLogs("fletchscore.gui.ecriture_fichier"):
                self.assertIn(attendu, essayer_ecriture(_echec(erreur), "a.csv", "fr"))

    def test_un_vrai_bug_n_est_pas_masque(self):
        with self.assertRaises(KeyError):
            essayer_ecriture(_echec(KeyError("x")), "a.csv", "fr")


class TestNomFichierPropose(unittest.TestCase):
    def test_caracteres_interdits_remplaces(self):
        self.assertEqual(nom_fichier_propose("Flint 1/2 : été", ".csv"), "Flint 1-2 - été.csv")

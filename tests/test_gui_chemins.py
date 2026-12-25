import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

from fletchscore.gui.chemins import (
    nettoyer_chemin,
    options_selecteur,
    selecteur_natif_disponible,
)
from fletchscore.logo_club import charger_logo


class TestChemins(unittest.TestCase):
    def test_guillemets_de_windows_retires(self):
        self.assertEqual(nettoyer_chemin(' "C:\\club\\logo.png" '), "C:\\club\\logo.png")
        self.assertEqual(nettoyer_chemin("l'arc.png"), "l'arc.png")
        self.assertEqual(nettoyer_chemin('"'), '"')
        self.assertEqual(nettoyer_chemin("  "), "")

    def test_pas_de_selecteur_natif_sur_android(self):
        with mock.patch.dict(os.environ, {"ANDROID_ROOT": "/system"}):
            self.assertFalse(selecteur_natif_disponible())
        with mock.patch.dict(os.environ):
            os.environ.pop("ANDROID_ROOT", None)
            self.assertTrue(selecteur_natif_disponible())

    def test_options_pour_creer_un_fichier(self):
        options = options_selecteur("Concours.pdf", "", "Tous")
        self.assertEqual(options["defaultextension"], ".pdf")
        self.assertEqual(options["initialfile"], "Concours.pdf")
        self.assertEqual(options["filetypes"], [(".pdf", ("*.pdf",)), ("Tous", "*")])

    def test_options_pour_ouvrir_un_fichier(self):
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "a.xlsm"
            options = options_selecteur(str(fichier), "*.xlsm *.xlsx", "Tous")
            self.assertNotIn("initialfile", options)
            self.assertEqual(options["initialdir"], str(Path(dossier).resolve()))
            fichier.touch()
            options = options_selecteur(str(fichier), "*.xlsm *.xlsx", "Tous")
            self.assertEqual(options["initialfile"], "a.xlsm")
        self.assertEqual(options["filetypes"][0], (".xlsm .xlsx", ("*.xlsm", "*.xlsx")))
        self.assertEqual(options_selecteur("", "", "Tous"), {"filetypes": [("Tous", "*")]})


class TestLogoClub(unittest.TestCase):
    def test_image_reduite_sans_deformation(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = str(Path(dossier) / "logo.jpg")
            Image.new("RGB", (3000, 1500)).save(chemin)
            self.assertEqual(charger_logo(chemin).size, (600, 300))

    def test_logo_absent_ou_illisible(self):
        self.assertIsNone(charger_logo(""))
        with tempfile.TemporaryDirectory() as dossier, self.assertLogs("fletchscore", "WARNING"):
            faux = Path(dossier) / "faux.png"
            faux.write_text("x")
            self.assertIsNone(charger_logo(str(faux)))
            self.assertIsNone(charger_logo(str(faux) + ".absent"))


if __name__ == "__main__":
    unittest.main()

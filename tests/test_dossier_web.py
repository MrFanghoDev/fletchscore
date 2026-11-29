"""Résolution du dossier ``web/`` -- en source comme empaqueté par PyInstaller.

Régression : en mode gelé, ``Path(__file__).parent.parent / "web"`` pointait
vers ``<exe>/fletchscore/web/`` alors que les pages sont embarquées à part
(``sys._MEIPASS``, soit ``<exe>/_internal/``) -- la fenêtre ne s'ouvrait
pas (logo introuvable).
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

from fletchscore.api.competiteur import dossier_web


class TestDossierWeb(unittest.TestCase):
    def test_depuis_les_sources_contient_le_logo(self) -> None:
        self.assertTrue((dossier_web() / "logo.png").is_file())

    def test_gele_pointe_dans_le_contenu_embarque(self) -> None:
        embarque = Path("/opt/FletchScore/_internal")
        with (
            mock.patch.object(sys, "frozen", True, create=True),
            mock.patch.object(sys, "_MEIPASS", str(embarque), create=True),
        ):
            self.assertEqual(dossier_web(), embarque / "web")


if __name__ == "__main__":
    unittest.main()

"""Vue compétiteur dans un vrai navigateur, contre un vrai serveur.

À part de ``tests/`` : demande Chrome et ``selenium``.

    pip install selenium
    PYTHONPATH=src python -m unittest discover -s tests_navigateur -v

``FLETCHSCORE_CHROME`` et ``FLETCHSCORE_CHROMEDRIVER`` indiquent d'autres
exécutables si Selenium ne les trouve pas seul.
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

from fletchscore import securite, services
from fletchscore.api import competiteur
from fletchscore.api.competiteur import creer_serveur
from fletchscore.models import Sexe
from fletchscore.storage import db


def ouvrir_chrome() -> webdriver.Chrome:
    options = webdriver.ChromeOptions()
    for argument in ("headless=new", "no-sandbox", "disable-dev-shm-usage", "disable-gpu"):
        options.add_argument(f"--{argument}")
    options.add_argument("--window-size=412,900")
    if chrome := os.environ.get("FLETCHSCORE_CHROME"):
        options.binary_location = chrome
    return webdriver.Chrome(
        options=options, service=Service(os.environ.get("FLETCHSCORE_CHROMEDRIVER"))
    )


class TestVueCompetiteur(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chrome = ouvrir_chrome()
        cls.addClassCleanup(cls.chrome.quit)

    def setUp(self) -> None:
        dossier = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(dossier.cleanup)
        cle = mock.patch.object(securite, "CHEMIN_CLE_PAR_DEFAUT", Path(dossier.name) / "cle.txt")
        cle.start()
        self.addCleanup(cle.stop)
        chemin = str(Path(dossier.name) / "t.db")
        self.conn = db.ouvrir_base(chemin)
        self.addCleanup(self.conn.close)
        jour = date(2026, 2, 7)
        services.creer_club(self.conn, "C1", "Club")
        self.compet = services.creer_competition(self.conn, "Concours", jour, jour)
        self.epreuve = services.creer_epreuve(
            self.conn, self.compet.id, "Indoor", jour, "ifaa-indoor"
        )
        for ident, naissance in (("ANNE", date(1960, 1, 1)), ("JULIE", date(1990, 1, 1))):
            services.creer_competiteur(
                self.conn, ident, ident, "Mme", "C1", Sexe.F, naissance, "BB-R"
            )
            services.inscrire(self.conn, ident, self.epreuve.id)

        serveur = creer_serveur(chemin)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        self.adresse = f"http://127.0.0.1:{serveur.server_port}"
        self.chrome.get(self.adresse)
        self.chrome.delete_all_cookies()

    def _aller(self, page: str) -> str:
        self.chrome.get(self.adresse + page)
        return self._texte()

    def _texte(self) -> str:
        return self.chrome.find_element(By.TAG_NAME, "body").text

    def _envoyer(self, champ: str) -> str:
        formulaire = self.chrome.find_element(By.ID, champ).find_element(
            By.XPATH, "./ancestor::form"
        )
        self.chrome.execute_script("window.anciennePage = true")
        formulaire.find_element(By.CSS_SELECTOR, "button").click()
        # Le clic peut rendre la main avant la réponse du serveur. Pendant le
        # changement de page, Chrome peut refuser la question : on la repose.
        WebDriverWait(self.chrome, 10, ignored_exceptions=[WebDriverException]).until(
            lambda chrome: chrome.execute_script(
                "return !window.anciennePage && document.readyState === 'complete'"
            )
        )
        return self._texte()

    def _se_connecter(self, ident: str) -> None:
        token, _ = services.generer_token(self.conn, ident, self.compet.id)
        self._aller("/")
        self.chrome.find_element(By.ID, "code").send_keys(token.code_court.lower())
        self.assertIn(ident, self._envoyer("code"))

    def test_proposer_un_score_puis_le_voir_classe(self) -> None:
        self._se_connecter("ANNE")
        self.assertNotIn("264", self._aller(f"/epreuve/{self.epreuve.id}"))
        self.chrome.find_element(By.ID, "total").send_keys("264")
        self.chrome.find_element(By.ID, "nombre_x").send_keys("9")
        self.assertIn("Proposition envoyée", self._envoyer("total"))
        [(_archer, vue)] = services.lister_propositions_en_attente(self.conn, self.epreuve.id)
        services.valider_score_propose(self.conn, vue.inscription_id, vue)
        self._aller(f"/epreuve/{self.epreuve.id}")
        lignes = [
            [cellule.text for cellule in ligne.find_elements(By.TAG_NAME, "td")]
            for ligne in self.chrome.find_elements(By.CSS_SELECTOR, "table.classement tr")
        ]
        self.assertIn(["1", "Mme ANNE", "Club", "264", "9"], lignes)
        self.assertIn(["-", "Mme JULIE", "Club", "-", ""], lignes)  # pas encore de score

    def test_choisir_sa_division(self) -> None:
        self._se_connecter("ANNE")
        self.assertIn("AFBB-R", self._aller(f"/competition/{self.compet.id}"))
        Select(self.chrome.find_element(By.ID, "division")).select_by_visible_text("Vétéran")
        self.assertIn("VFBB-R", self._envoyer("division"))

    def test_un_acces_revoque_deconnecte(self) -> None:
        self._se_connecter("JULIE")
        self.assertIn("JULIE", self._aller("/mes-donnees"))
        services.revoquer_acces(self.conn, "JULIE", self.compet.id)
        self._aller("/mes-donnees")
        self.assertEqual(self.chrome.current_url, f"{self.adresse}/")
        self.assertTrue(self.chrome.find_element(By.ID, "code").is_displayed())

    def test_une_saisie_en_cours_n_est_pas_effacee(self) -> None:
        with mock.patch.object(competiteur, "RAFRAICHISSEMENT_SECONDES", 1):
            self._aller("/")
            self._taper_puis_attendre("code", "ABC")
            self._se_connecter("ANNE")
            self._aller(f"/epreuve/{self.epreuve.id}")
            self._taper_puis_attendre("total", "26")
            self._aller(f"/competition/{self.compet.id}")
            self._taper_puis_attendre("division", "Vétéran", "veteran")

    def _taper_puis_attendre(self, champ: str, texte: str, valeur: str | None = None) -> None:
        self.chrome.find_element(By.ID, champ).send_keys(texte)
        time.sleep(2)  # deux fois le délai de rechargement
        actuelle = self.chrome.find_element(By.ID, champ).get_attribute("value")
        self.assertEqual(actuelle, valeur or texte)

    def test_pages_sans_debordement_sur_telephone(self) -> None:
        for page in (
            "/",
            "/aide",
            f"/competition/{self.compet.id}",
            f"/affichage/{self.compet.id}",
        ):
            with self.subTest(page=page):
                self._aller(page)
                self.assertFalse(
                    self.chrome.execute_script(
                        "return document.documentElement.scrollWidth > window.innerWidth"
                    )
                )


if __name__ == "__main__":
    unittest.main()

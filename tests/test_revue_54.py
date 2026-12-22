"""Non-régression de la revue v0.4.3 (ticket #54) : classement, accès,
corrections de scores, serveur web et copies de sécurité."""

from __future__ import annotations

import http.client
import io
import json
import os
import socket
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.parse
from datetime import date
from pathlib import Path
from unittest import mock

from fletchscore import securite, services
from fletchscore.__main__ import _se_placer_a_cote_de_l_executable
from fletchscore.api.competiteur import creer_serveur
from fletchscore.io.sauvegarde_competition import (
    ErreurSauvegarde,
    exporter_competition,
    importer_competition,
)
from fletchscore.models import DivisionAge, MethodeDepartage, Sexe, StatutScore
from fletchscore.scoring import podium_par_categorie
from fletchscore.services import ErreurMetier
from fletchscore.storage import copie_auto, db

SAMEDI, DIMANCHE = date(2026, 2, 7), date(2026, 2, 8)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dossier = Path(tmp.name)
        self.chemin = str(self.dossier / "t.db")
        cle = mock.patch.object(securite, "CHEMIN_CLE_PAR_DEFAUT", self.dossier / "cle.txt")
        cle.start()
        self.addCleanup(cle.stop)
        self.conn = db.ouvrir_base(self.chemin)
        self.addCleanup(self.conn.close)
        services.creer_club(self.conn, "C1", "Club")
        self.compet = services.creer_competition(self.conn, "Concours", SAMEDI, DIMANCHE)
        self.epreuve = self._epreuve("ifaa-indoor")

    def _epreuve(self, bareme: str, jour: date = SAMEDI, compet=None):
        compet = compet or self.compet
        return services.creer_epreuve(self.conn, compet.id, bareme, jour, bareme)

    def _archer(self, ident: str, naissance: date = date(1990, 5, 5), *epreuves) -> str:
        services.creer_competiteur(
            self.conn, ident, ident, "Prénom", "C1", Sexe.F, naissance, "BB-R"
        )
        inscriptions = [
            services.inscrire(self.conn, ident, e.id) for e in epreuves or (self.epreuve,)
        ]
        return inscriptions[0].id

    def _score(self, inscription: str, total: int, nombre_x: int = 0) -> None:
        services.saisir_score_final(self.conn, inscription, total, nombre_x=nombre_x)

    def _rangs(self) -> dict[str, int]:
        classement = services.classement_epreuve(self.conn, self.epreuve.id)
        return {x.competiteur.id_federal: x.rang for lignes in classement.values() for x in lignes}


class TestClassement(Base):
    def test_sans_score_valide_non_classe_et_hors_podium(self) -> None:
        self._archer("ABSENT")
        zero = self._archer("ZERO")
        self.assertEqual(self._rangs(), {"ABSENT": 0, "ZERO": 0})
        self._score(zero, 0)  # un vrai zéro, lui, est classé
        self.assertEqual(self._rangs(), {"ABSENT": 0, "ZERO": 1})
        podium = podium_par_categorie(services.classement_epreuve(self.conn, self.epreuve.id))
        noms = [x.competiteur.id_federal for lignes in podium.values() for x in lignes]
        self.assertEqual(noms, ["ZERO"])

    def test_age_juge_au_premier_jour_du_tournoi(self) -> None:
        flint = self._epreuve("flint-indoor", DIMANCHE)
        self._archer("J", date(2005, 2, 8), self.epreuve, flint)  # 21 ans le dimanche
        for classement in (
            services.classement_epreuve(self.conn, self.epreuve.id),
            services.classement_epreuve(self.conn, flint.id),
            services.classement_global_competition(self.conn, self.compet.id)[1],
        ):
            self.assertEqual(list(classement), ["YAFBB-R"])

    def test_field_en_14_et_28_cibles(self) -> None:
        for bareme, maximum in (("field", 280), ("field-28", 560), ("hunter-28", 560)):
            self.assertEqual(db.get_bareme(self.conn, bareme).score_max, maximum)

    def test_x_incoherents_refuses(self) -> None:
        inscription = self._archer("A")
        with self.assertRaises(ErreurMetier):
            self._score(inscription, 99, 20)
        self._score(inscription, 100, 20)

    def test_division_choisie_par_l_archer(self) -> None:
        inscription = self._archer("V", date(1960, 1, 1))  # 66 ans
        self._archer("JEUNE")

        def categorie() -> str:
            classement = services.classement_epreuve(self.conn, self.epreuve.id)
            return next(
                c
                for c, lignes in classement.items()
                if any(x.competiteur.id_federal == "V" for x in lignes)
            )

        self.assertEqual(categorie(), "AFBB-R")
        for division, attendu in ((DivisionAge.VETERAN, "V"), (DivisionAge.SENIOR, "S")):
            services.choisir_division(self.conn, "V", self.compet.id, division, par_l_archer=True)
            self.assertEqual(categorie(), f"{attendu}FBB-R")
        with self.assertRaises(ErreurMetier):
            services.choisir_division(self.conn, "JEUNE", self.compet.id, DivisionAge.VETERAN)
        self._score(inscription, 200)
        with self.assertRaises(ErreurMetier):  # plus après un score officiel...
            services.choisir_division(self.conn, "V", self.compet.id, None, par_l_archer=True)
        services.choisir_division(self.conn, "V", self.compet.id, None)  # ... sauf l'organisateur


class TestDepartage(Base):
    def setUp(self) -> None:
        super().setUp()
        self.ins = {i: self._archer(i) for i in "ABCDE"}
        for ident, total, x in (
            ("A", 280, 10),
            ("B", 280, 20),
            ("C", 250, 5),
            ("D", 250, 9),
            ("E", 240, 0),
        ):
            self._score(self.ins[ident], total, x)

    def test_par_defaut_les_x_departagent(self) -> None:
        self.assertEqual(self._rangs(), {"B": 1, "A": 2, "D": 3, "C": 4, "E": 5})

    def test_deux_egalites_departagees_differemment(self) -> None:
        portee = self.epreuve.id
        services.departager(
            self.conn, portee, ["A", "B"], MethodeDepartage.BARRAGE, {"A": 1, "B": 2}
        )
        services.departager(self.conn, portee, ["C", "D"], MethodeDepartage.EX_AEQUO)
        self.assertEqual(self._rangs(), {"A": 1, "B": 2, "C": 3, "D": 3, "E": 5})
        services.departager(self.conn, portee, ["C", "D"], None)
        self.assertEqual(self._rangs(), {"A": 1, "B": 2, "D": 3, "C": 4, "E": 5})

    def test_une_decision_ne_survit_pas_a_un_score_corrige(self) -> None:
        services.departager(
            self.conn, self.epreuve.id, ["A", "B"], MethodeDepartage.BARRAGE, {"A": 1, "B": 2}
        )
        self._score(self.ins["E"], 280, 1)  # un troisième archer rejoint l'égalité
        self.assertEqual(self._rangs(), {"B": 1, "A": 2, "E": 3, "D": 4, "C": 5})

    def test_refus_si_ce_n_est_pas_une_egalite_ou_place_manquante(self) -> None:
        for ids, places in ((["A", "C"], {"A": 1, "C": 2}), (["A", "B"], {"A": 1}), (["A"], {})):
            with self.subTest(ids=ids), self.assertRaises(ErreurMetier):
                services.departager(
                    self.conn, self.epreuve.id, ids, MethodeDepartage.BARRAGE, places
                )

    def test_classement_general(self) -> None:
        def rangs() -> dict[str, int]:
            _e, classement = services.classement_global_competition(self.conn, self.compet.id)
            return {x.competiteur.id_federal: x.rang for ls in classement.values() for x in ls}

        self.assertEqual((rangs()["A"], rangs()["B"]), (1, 1))
        services.departager(self.conn, self.compet.id, ["A", "B"], MethodeDepartage.X)
        self.assertEqual((rangs()["A"], rangs()["B"]), (2, 1))


class TestScores(Base):
    def test_valide_exactement_le_score_vu(self) -> None:
        inscription = self._archer("A")
        services.proposer_score(self.conn, "A", self.epreuve.id, 250)
        [(_archer, vue)] = services.lister_propositions_en_attente(self.conn, self.epreuve.id)
        services.proposer_score(self.conn, "A", self.epreuve.id, 300)
        with self.assertRaises(ErreurMetier):
            services.valider_score_propose(self.conn, inscription, vue)
        actuel = db.get_score_by_inscription(self.conn, inscription)
        self.assertEqual((actuel.total, actuel.statut), (300, StatutScore.PROPOSE))
        self.assertFalse(self.conn.in_transaction)
        services.valider_score_propose(self.conn, inscription, actuel)
        self.assertEqual(self._rangs(), {"A": 1})

    def test_une_proposition_simultanee_n_ecrase_pas_un_score_officiel(self) -> None:
        inscription = self._archer("A")
        self._score(inscription, 200)
        with (
            mock.patch.object(services.db, "get_score_by_inscription", return_value=None),
            self.assertRaises(ErreurMetier),
        ):
            services.proposer_score(self.conn, "A", self.epreuve.id, 300)
        self.assertEqual(db.get_score_by_inscription(self.conn, inscription).total, 200)

    def test_effacer_garde_une_trace_et_libere_l_inscription(self) -> None:
        inscription = self._archer("A")
        self._score(inscription, 200)
        self._score(inscription, 210)
        services.effacer_score(self.conn, inscription)
        self.assertEqual(self._rangs(), {"A": 0})
        historique = services.historique_score(self.conn, inscription)
        self.assertEqual(len(historique), 3)
        self.assertIn("210 pts, 0 X (valide) → aucun", historique[0])
        services.annuler_inscription(self.conn, inscription)


class TestAcces(Base):
    def test_redonner_un_acces_revoque(self) -> None:
        self._archer("A")
        ancien, _ = services.generer_token(self.conn, "A", self.compet.id)
        services.revoquer_acces(self.conn, "A", self.compet.id)
        demande = services.demander_rattachement(self.conn, "A", self.compet.id)
        nouveau, _ = services.valider_rattachement(self.conn, demande.id)
        self.assertIsNone(services.verifier_code_court(self.conn, ancien.code_court))
        self.assertIsNotNone(services.verifier_code_court(self.conn, nouveau.code_court))

    def test_une_ecriture_en_echec_ne_verrouille_pas_la_base(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute("INSERT INTO clubs (code_club, nom) VALUES ('C1', 'Double')")
        self.assertFalse(self.conn.in_transaction)

    def test_la_session_suit_l_acces(self) -> None:
        self._archer("A")

        def session() -> str:
            token, _ = services.generer_token(self.conn, "A", self.compet.id)
            return services.signer_identite_competiteur("A", self.compet.id, token.code_court)

        premiere = session()
        self.assertEqual(services.verifier_session(self.conn, premiere), ("A", self.compet.id))
        services.revoquer_acces(self.conn, "A", self.compet.id)
        self.assertIsNone(services.verifier_session(self.conn, premiere))
        seconde = session()  # redonner un accès ne ranime pas l'ancienne session
        self.assertIsNone(services.verifier_session(self.conn, premiere))
        self.assertIsNotNone(services.verifier_session(self.conn, seconde))


class TestSite(Base):
    def setUp(self) -> None:
        super().setUp()
        self.serveur = creer_serveur(self.chemin)
        fil = threading.Thread(target=self.serveur.serve_forever, daemon=True)
        fil.start()
        self.addCleanup(self.serveur.server_close)
        self.addCleanup(self.serveur.shutdown)

    def _requete(self, methode: str, page: str, champs=None, cookie: str = ""):
        lien = http.client.HTTPConnection("127.0.0.1", self.serveur.server_port, timeout=10)
        self.addCleanup(lien.close)
        lien.request(
            methode,
            page,
            urllib.parse.urlencode(champs) if champs else None,
            {"Cookie": cookie} if cookie else {},
        )
        reponse = lien.getresponse()
        return reponse.status, reponse.read().decode(), reponse.headers

    def _connecter(self, ident: str) -> str:
        token, _ = services.generer_token(self.conn, ident, self.compet.id)
        _s, _c, entetes = self._requete("POST", "/code", {"code": token.code_court})
        return entetes["Set-Cookie"].split(";")[0]

    def test_un_client_muet_ne_bloque_personne(self) -> None:
        with socket.create_connection(("127.0.0.1", self.serveur.server_port)):
            self.assertEqual(self._requete("GET", "/")[0], 200)

    def test_acces_revoque_ferme_la_session_ouverte(self) -> None:
        inscription = self._archer("A")
        cookie = self._connecter("A")
        self.assertEqual(self._requete("GET", "/mes-donnees", cookie=cookie)[0], 200)
        services.revoquer_acces(self.conn, "A", self.compet.id)
        self.assertEqual(self._requete("GET", "/mes-donnees/export.json", cookie=cookie)[0], 302)
        page = f"/proposer-score/{self.epreuve.id}"
        self._requete("POST", page, {"total": "300"}, cookie)
        self.assertIsNone(db.get_score_by_inscription(self.conn, inscription))

    def test_un_acces_ne_vaut_que_pour_sa_competition(self) -> None:
        autre = services.creer_competition(self.conn, "Autre", SAMEDI, SAMEDI)
        ailleurs = self._epreuve("flint-indoor", SAMEDI, autre)
        inscription = self._archer("A", date(1990, 1, 1), ailleurs, self.epreuve)
        cookie = self._connecter("A")
        self._requete("POST", f"/proposer-score/{ailleurs.id}", {"total": "100"}, cookie)
        self.assertIsNone(db.get_score_by_inscription(self.conn, inscription))

    def test_choix_de_division_depuis_le_telephone(self) -> None:
        self._archer("V", date(1960, 1, 1))
        cookie = self._connecter("V")
        page = f"/competition/{self.compet.id}"
        self.assertIn("Vétéran", self._requete("GET", page, cookie=cookie)[1])
        self.assertNotIn("Vétéran", self._requete("GET", page)[1])
        self._requete("POST", f"/division/{self.compet.id}", {"division": "senior"}, cookie)
        choix = db.get_choix_divisions(self.conn, self.compet.id)
        self.assertEqual(choix, {"V": DivisionAge.SENIOR})

    def test_formulaire_demesure_refuse(self) -> None:
        with socket.create_connection(("127.0.0.1", self.serveur.server_port), timeout=10) as lien:
            lien.sendall(b"POST /code HTTP/1.0\r\nContent-Length: 999999999\r\n\r\n")
            self.assertIn(b" 400 ", lien.recv(200))


class TestDonnees(Base):
    def test_sauvegarde_abimee_expliquee_et_rien_n_est_ecrit(self) -> None:
        tampon = io.StringIO()
        exporter_competition(self.conn, self.compet.id, tampon)
        texte = tampon.getvalue()
        incomplet = json.loads(texte)
        del incomplet["scores"]
        for contenu in (texte[:200], json.dumps(incomplet), "[]"):
            cible = db.ouvrir_base(":memory:")
            with self.assertRaises(ErreurSauvegarde):
                importer_competition(cible, io.StringIO(contenu))
            self.assertEqual(db.list_competitions(cible), [])
            cible.close()

    def test_choix_et_departages_restaures(self) -> None:
        for ident in ("A", "B"):
            self._score(self._archer(ident, date(1960, 1, 1)), 200)
        services.departager(
            self.conn, self.epreuve.id, ["A", "B"], MethodeDepartage.BARRAGE, {"A": 2, "B": 1}
        )
        for ident in ("A", "B"):
            services.choisir_division(self.conn, ident, self.compet.id, DivisionAge.VETERAN)
        tampon = io.StringIO()
        exporter_competition(self.conn, self.compet.id, tampon)
        cible = db.ouvrir_base(":memory:")
        self.addCleanup(cible.close)
        importer_competition(cible, io.StringIO(tampon.getvalue()))
        [(categorie, lignes)] = services.classement_epreuve(cible, self.epreuve.id).items()
        self.assertEqual(categorie, "VFBB-R")
        self.assertEqual([x.competiteur.id_federal for x in lignes], ["B", "A"])

    def test_copies_de_securite(self) -> None:
        with mock.patch.object(copie_auto, "NOMBRE_CONSERVE", 2):
            for index in range(4):
                with mock.patch.object(copie_auto, "datetime") as horloge:
                    horloge.now.return_value.strftime.return_value = f"2026010{index}-000000"
                    copie = copie_auto.copier(self.chemin)
        copies = sorted(p.name for p in copie_auto.dossier_copies(self.chemin).iterdir())
        self.assertEqual(copies, ["t-20260102-000000.db", "t-20260103-000000.db"])
        relue = db.connect(str(copie))
        self.assertEqual([c.nom for c in db.list_competitions(relue)], ["Concours"])
        relue.close()

    def test_anonymiser_efface_le_jour_de_naissance_partout(self) -> None:
        inscription = self._archer("A", date(1990, 5, 17))
        self._score(inscription, 200)
        copie_auto.copier(self.chemin)
        avant = services.classement_epreuve(self.conn, self.epreuve.id)
        services.anonymiser_competiteur(self.conn, "A")
        self.assertEqual(db.get_competiteur(self.conn, "A").date_naissance, date(1990, 1, 1))
        self.assertEqual(list(services.classement_epreuve(self.conn, self.epreuve.id)), list(avant))
        for copie in copie_auto.dossier_copies(self.chemin).iterdir():
            self.assertNotIn(b"1990-05-17", copie.read_bytes())

    def test_base_existante_migree(self) -> None:
        self.conn.execute("UPDATE baremes SET nom = 'Field Round' WHERE id = 'field'")
        self.conn.execute("DELETE FROM baremes WHERE id = 'field-28'")
        self.conn.execute("UPDATE schema_version SET version = 2")
        for table in ("choix_division", "departages", "historique_scores"):
            self.conn.execute(f"DROP TABLE {table}")
        self.conn.commit()
        rouverte = db.ouvrir_base(self.chemin)
        self.addCleanup(rouverte.close)
        self.assertEqual(db.get_bareme(rouverte, "field").nom, "Field Round (14 cibles)")
        self.assertIsNotNone(db.get_bareme(rouverte, "field-28"))
        self.assertEqual(db.get_departages(rouverte, "x"), {})


class TestDossierDeLancement(unittest.TestCase):
    def test_l_executable_utilise_sa_propre_base(self) -> None:
        depart = Path.cwd()
        self.addCleanup(os.chdir, depart)
        with tempfile.TemporaryDirectory() as tmp:
            racine = Path(tmp).resolve()
            appli, ailleurs = racine / "appli", racine / "ailleurs"
            appli.mkdir()
            ailleurs.mkdir()
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "executable", str(appli / "FletchScore")),
            ):
                os.chdir(ailleurs)
                _se_placer_a_cote_de_l_executable()
                self.assertEqual(Path.cwd(), appli)
                # Habitude antérieure : une base existe déjà là où on lance.
                (ailleurs / "fletchscore.db").touch()
                os.chdir(ailleurs)
                _se_placer_a_cote_de_l_executable()
                self.assertEqual(Path.cwd(), ailleurs)
            os.chdir(depart)


if __name__ == "__main__":
    unittest.main()

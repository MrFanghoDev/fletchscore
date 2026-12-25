"""Repas, paiement, licence provisoire et date de naissance inconnue."""

import io
import json
import unittest
from datetime import date

from fletchscore import services
from fletchscore.io.export.pdf import exporter_liste_accueil_pdf
from fletchscore.io.sauvegarde_competition import exporter_competition, importer_competition
from fletchscore.models import DivisionAge, Sexe, Suivi
from fletchscore.services import ErreurMetier
from fletchscore.storage import db

_JOUR = date(2026, 2, 1)


def _base():
    conn = db.connect(":memory:")
    db.init_schema(conn)
    db.seed_referentiel_styles(conn)
    db.seed_baremes_preconfigures(conn)
    return conn


class TestSuivi(unittest.TestCase):
    def setUp(self):
        self.conn = _base()
        self.addCleanup(self.conn.close)
        services.creer_club(self.conn, "77", "Club Test")
        self.competition = services.creer_competition(
            self.conn, "Concours", _JOUR, _JOUR, categories_veteran_actives=True
        )
        bareme = db.list_baremes(self.conn)[0].id
        self.epreuve = services.creer_epreuve(
            self.conn, self.competition.id, "Flint", _JOUR, bareme
        )
        self.id = "SANS-LICENCE-1"
        services.creer_competiteur(self.conn, self.id, "Ŀœ", "Zoé", "77", Sexe.F, None, "BB-R")
        self.inscription = services.inscrire(self.conn, self.id, self.epreuve.id)

    def _suivi(self, conn=None):
        return db.get_suivis(conn or self.conn, self.competition.id).get(self.id)

    def test_modifie_seulement_ce_qui_est_donne(self):
        def modifier(**k):
            services.modifier_suivi(self.conn, self.competition.id, self.id, **k)

        modifier(paye=True)
        modifier(repas={_JOUR: True})
        modifier(remarque=" sans gluten ")
        self.assertEqual(self._suivi(), Suivi(True, {_JOUR}, "sans gluten"))
        modifier(paye=False, repas={_JOUR: False})
        self.assertEqual(self._suivi(), Suivi(False, set(), "sans gluten"))

    def test_modifiable_apres_cloture(self):
        services.cloturer_competition(self.conn, self.competition.id)
        services.modifier_suivi(self.conn, self.competition.id, self.id, paye=True)
        self.assertTrue(self._suivi().paye)

    def test_licence_attribuee_partout(self):
        services.modifier_suivi(self.conn, self.competition.id, self.id, paye=True)
        db.definir_choix_division(self.conn, self.competition.id, self.id, "senior")
        services.saisir_score_final(self.conn, self.inscription.id, 100)
        services.attribuer_licence(self.conn, self.id, " 4242 ")
        self.assertIsNone(db.get_competiteur(self.conn, self.id))
        for table, colonne in db._COLONNES_ID_FEDERAL:
            restes = self.conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE {colonne} = ?", (self.id,)
            ).fetchone()[0]
            self.assertEqual(restes, 0, table)
        self.assertEqual(self.conn.execute("PRAGMA foreign_key_check").fetchall(), [])
        lignes = services.classement_epreuve(self.conn, self.epreuve.id)["SFBB-R"]
        self.assertEqual((lignes[0].competiteur.id_federal, lignes[0].total), ("4242", 100))
        self.assertTrue(db.get_suivis(self.conn, self.competition.id)["4242"].paye)

    def test_toutes_les_colonnes_d_identifiant_sont_suivies(self):
        """Une table ajoutée plus tard doit l'être aussi à ``remplacer_id_federal``."""
        trouvees = {
            (table["name"], colonne["name"])
            for table in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            for colonne in self.conn.execute(f"PRAGMA table_info({table['name']})")
            if "id_federal" in colonne["name"] or colonne["name"] == "auteur"
        }
        self.assertEqual(trouvees, set(db._COLONNES_ID_FEDERAL))

    def test_licence_refusee(self):
        services.creer_competiteur(self.conn, "5", "B", "B", "77", Sexe.F, date(1990, 1, 1), "BB-R")
        for ancien, nouveau in ((self.id, "5"), (self.id, " "), ("5", "6")):
            with self.subTest(nouveau), self.assertRaises(ErreurMetier):
                services.attribuer_licence(self.conn, ancien, nouveau)

    def test_division_sans_date_de_naissance(self):
        def codes():
            return list(services.classement_epreuve(self.conn, self.epreuve.id))

        self.assertEqual(codes(), ["AFBB-R"])
        services.choisir_division(self.conn, self.id, self.competition.id, DivisionAge.VETERAN)
        self.assertEqual(codes(), ["VFBB-R"])
        # La compétition ne distingue plus les vétérans : le choix suit.
        self.conn.execute("UPDATE competitions SET categories_veteran_actives = 0")
        self.assertEqual(codes(), ["AFBB-R"])
        possibles, choix = services.divisions_possibles(self.conn, self.id, self.competition.id)
        self.assertNotIn(DivisionAge.VETERAN, possibles)
        self.assertIn(choix, possibles)

    def test_l_archer_ne_choisit_pas_sa_division_sans_date(self):
        with self.assertRaisesRegex(ErreurMetier, "organisateur"):
            services.choisir_division(
                self.conn, self.id, self.competition.id, DivisionAge.CUB, par_l_archer=True
            )

    def test_sauvegarde_et_restauration(self):
        services.modifier_suivi(
            self.conn, self.competition.id, self.id, paye=True, repas={_JOUR: True}
        )
        sauvegarde = io.StringIO()
        exporter_competition(self.conn, self.competition.id, sauvegarde)
        autre = _base()
        self.addCleanup(autre.close)
        importer_competition(autre, io.StringIO(sauvegarde.getvalue()))
        self.assertEqual(self._suivi(autre), Suivi(True, {_JOUR}))
        self.assertIsNone(db.get_competiteur(autre, self.id).date_naissance)
        # Sauvegarde d'une version précédente : pas de suivi.
        ancienne = json.loads(sauvegarde.getvalue())
        del ancienne["suivis"]
        encore = _base()
        self.addCleanup(encore.close)
        importer_competition(encore, io.StringIO(json.dumps(ancienne)))
        self.assertIsNone(self._suivi(encore))

    def test_donnees_personnelles_et_effacement(self):
        services.modifier_suivi(self.conn, self.competition.id, self.id, paye=True)
        donnees = services.donnees_personnelles_en_dict(
            services.rassembler_donnees_personnelles(self.conn, self.id)
        )
        self.assertIsNone(donnees["date_naissance"])
        self.assertTrue(donnees["repas_et_paiements"][0]["paye"])
        services.anonymiser_competiteur(self.conn, self.id)
        self.assertIsNone(self._suivi())
        self.assertIsNone(db.get_competiteur(self.conn, self.id).date_naissance)

    def test_supprimer_la_competition_supprime_le_suivi(self):
        services.modifier_suivi(self.conn, self.competition.id, self.id, paye=True)
        services.supprimer_competition(self.conn, self.competition.id)
        self.assertIsNone(self._suivi())

    def test_liste_d_accueil_pdf(self):
        lignes = services.lister_suivis(self.conn, self.competition.id)
        self.assertEqual(services.jours_de_repas(lignes), [_JOUR])
        sortie = io.BytesIO()
        exporter_liste_accueil_pdf(
            lignes, [_JOUR], sortie, services.entete_classement(self.conn, self.competition.id)
        )
        self.assertTrue(sortie.getvalue().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()

"""Import de la feuille d'inscription Excel (archers fictifs)."""

import unittest
from datetime import date, datetime
from io import BytesIO

from openpyxl import Workbook

from fletchscore import services
from fletchscore.io.import_inscriptions import (
    _jours_et_repas,
    formater_rapport_inscriptions,
    importer_inscriptions,
)
from fletchscore.models import DivisionAge, Sexe, Suivi
from fletchscore.services import ErreurMetier
from fletchscore.storage import db

_TITRES = ["", "Nom", "Prenom", "sexe", "date de naissance", "", "n° licence", "categorie"]
_TITRES += ["ARMES", "clubs", "inscription", "", "", "", "blasons", "REPAS SURPRISE 12€", ""]
_SOUS_TITRES = [""] * 5 + ["Fede"] + [""] * 4 + ["Samedi", "LG TIR", "dimanche", "LG TIR"]
_SOUS_TITRES += ["", "S", "D"]


def _archer(nom="Martin", prenom="Zoé", sexe="F", ne=datetime(1990, 5, 17), licence=1234, **k):
    return [1, nom, prenom, sexe, ne, "FFTL", licence, k.get("cat"), k.get("arme", "BB-R")] + [
        k.get("club", "Club Test"),
        k.get("sam", "x"),
        2,
        k.get("dim"),
    ]


def _feuille(*lignes, titres=_TITRES, sous_titres=_SOUS_TITRES) -> BytesIO:
    """Même structure que la feuille du club : titre, deux lignes de titres
    fusionnées, puis des lignes numérotées d'avance."""
    classeur = Workbook()
    feuille = classeur.active
    for ligne in (["", "CONCOURS"], ["", "Le club"], [], titres, sous_titres, *lignes, [98], [99]):
        feuille.append([v if v != "" else None for v in ligne])
    feuille.merge_cells("K4:N4")
    sortie = BytesIO()
    classeur.save(sortie)
    sortie.seek(0)
    return sortie


class TestImportInscriptions(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        self.addCleanup(self.conn.close)
        db.init_schema(self.conn)
        db.seed_referentiel_styles(self.conn)
        db.seed_baremes_preconfigures(self.conn)
        services.creer_club(self.conn, "77", "Club Test")
        self.competition = services.creer_competition(
            self.conn,
            "Concours",
            date(2026, 1, 31),
            date(2026, 2, 1),
            categories_veteran_actives=True,
        )
        bareme = db.list_baremes(self.conn)[0].id
        self.samedi, self.dimanche = (
            services.creer_epreuve(self.conn, self.competition.id, nom, jour, bareme)
            for nom, jour in (("Sam", date(2026, 1, 31)), ("Dim", date(2026, 2, 1)))
        )

    def _importer(self, *lignes, **k):
        return importer_inscriptions(self.conn, self.competition.id, _feuille(*lignes, **k))

    def _inscrits(self, epreuve):
        return [i.id_federal for i in db.list_inscriptions_by_epreuve(self.conn, epreuve.id)]

    def test_cree_les_fiches_et_inscrit_selon_les_jours(self):
        rapport = self._importer(
            _archer(),
            _archer("Petit", "Luc", "H", "03/02/1980", " 55 ", arme="barebow compound", dim="oui"),
            _archer("Roy", "Ana", "Femme", datetime(1985, 1, 1), 56.0, sam="non", dim=1, club="77"),
        )
        self.assertEqual(rapport.erreurs + rapport.a_verifier, [])
        self.assertEqual((rapport.lignes_traitees, rapport.fiches_creees), (3, 3))
        self.assertEqual(rapport.inscriptions, 4)
        self.assertCountEqual(self._inscrits(self.samedi), ["1234", "55"])
        self.assertCountEqual(self._inscrits(self.dimanche), ["55", "56"])
        luc = db.get_competiteur(self.conn, "55")
        self.assertEqual(
            (luc.sexe, luc.date_naissance, luc.code_style, luc.code_club),
            (Sexe.M, date(1980, 2, 3), "BB-C", "77"),
        )

    def test_relancer_ne_cree_pas_de_doublon(self):
        self._importer(_archer())
        rapport = self._importer(_archer("MARTIN", "Zoe", dim="x"))
        self.assertEqual((rapport.fiches_creees, rapport.fiches_connues), (0, 1))
        self.assertEqual((rapport.inscriptions, rapport.deja_inscrits), (1, 1))

    def test_club_inconnu_jamais_cree_et_cite_une_fois(self):
        rapport = self._importer(
            _archer(licence=1, club="Les Aigles"),
            _archer(licence=2, club="les aigles"),
            _archer(licence=3),
        )
        self.assertEqual(rapport.clubs_inconnus, ["Les Aigles"])
        self.assertEqual([e.numero_ligne for e in rapport.erreurs], [6, 7])
        self.assertEqual(rapport.fiches_creees, 1)
        self.assertEqual(len(db.list_clubs(self.conn)), 1)
        self.assertIn("  - Les Aigles", formater_rapport_inscriptions(rapport))

    def test_lignes_refusees(self):
        cas = {
            "nom manquant": _archer(nom=None),
            "sexe invalide": _archer(sexe="?"),
            "il faut une date de naissance, ou une catégorie": _archer(ne=None),
            "date de naissance invalide": _archer(ne="12/03/85"),
            "date de naissance impossible": _archer(ne=datetime(2026, 5, 1)),
            "arme inconnue": _archer(arme="Barebow"),
            "arme manquante": _archer(arme=None),
            "club manquant": _archer(club=None),
        }
        for attendu, ligne in cas.items():
            with self.subTest(attendu):
                rapport = self._importer(ligne)
                self.assertEqual(len(rapport.erreurs), 1)
                self.assertIn(attendu, rapport.erreurs[0].message)
        self.assertEqual(db.list_competiteurs(self.conn), [])

    def test_licence_en_double_ou_deja_a_un_autre(self):
        rapport = self._importer(_archer(), _archer("Autre", "Nom"))
        self.assertIn("plusieurs fois", rapport.erreurs[0].message)
        rapport = self._importer(_archer("Autre", "Nom", dim="x"))
        self.assertIn("déjà celle de Zoé Martin", rapport.erreurs[0].message)
        self.assertEqual(self._inscrits(self.dimanche), [])

    def test_aucun_jour_coche_cree_la_fiche_et_le_signale(self):
        rapport = self._importer(_archer(sam=None))
        self.assertEqual((rapport.fiches_creees, rapport.inscriptions), (1, 0))
        self.assertIn("aucun jour coché", rapport.a_verifier[0].message)

    def test_jour_sans_epreuve_signale(self):
        services.supprimer_epreuve(self.conn, self.dimanche.id)
        rapport = self._importer(_archer(dim="x"))
        self.assertIn("aucune épreuve le dimanche", rapport.a_verifier[0].message)

    def test_categorie_choisie_a_partir_de_55_ans(self):
        ne = datetime(1950, 1, 1)
        self._importer(_archer(ne=ne, cat="Adulte"), _archer("B", "B", ne=ne, licence=2, cat="S"))
        self.assertEqual(
            db.get_choix_divisions(self.conn, self.competition.id), {"1234": DivisionAge.ADULT}
        )
        # Un choix déjà fait n'est pas écrasé par la feuille.
        self._importer(_archer(ne=ne, cat="Vétéran"))
        self.assertEqual(
            db.get_choix_divisions(self.conn, self.competition.id), {"1234": DivisionAge.ADULT}
        )

    def test_categorie_incompatible_avec_l_age_signalee(self):
        rapport = self._importer(_archer(cat="Junior"))
        self.assertIn("impossible avec sa date", rapport.a_verifier[0].message)
        self.assertEqual(db.get_choix_divisions(self.conn, self.competition.id), {})

    def test_sans_colonne_de_jour(self):
        rapport = self._importer(_archer(), sous_titres=[])
        self.assertEqual((rapport.fiches_creees, rapport.inscriptions), (1, 0))
        self.assertIn("personne n'est inscrit", formater_rapport_inscriptions(rapport))

    def test_fichiers_inutilisables(self):
        sans_club = [t for t in _TITRES if t != "clubs"]
        for attendu, source in (
            ("clubs", _feuille(titres=sans_club)),
            ("ne ressemble pas", _feuille(titres=["a", "b"])),
            ("pas un classeur Excel", BytesIO(b"nom;prenom")),
            ("introuvable", "/nexiste/pas.xlsx"),
        ):
            with self.subTest(attendu), self.assertRaisesRegex(ErreurMetier, attendu):
                importer_inscriptions(self.conn, self.competition.id, source)

    def test_competition_cloturee_ou_sans_epreuve(self):
        vide = services.creer_competition(self.conn, "Vide", date(2026, 1, 31), date(2026, 1, 31))
        with self.assertRaisesRegex(ErreurMetier, "épreuves"):
            importer_inscriptions(self.conn, vide.id, _feuille(_archer()))
        services.cloturer_competition(self.conn, self.competition.id)
        with self.assertRaisesRegex(ErreurMetier, "clôturée"):
            self._importer(_archer())

    # -------------------------------------------- classeur officiel FFTL --

    _TITRES_FFTL = ["Dossard", "Nom", "Prénom", "Sexe", "Catégorie", "Tir", "N° licence", "Club"]
    _TITRES_FFTL += ["DIMANCHE", "REPAS DIMANCHE", "PRIX", "PAYER", "", "", "CIBLE"]

    def _importer_fftl(self, *lignes):
        classeur = Workbook()
        feuille = classeur.active
        feuille.title = "Inscriptions"
        total = [None] * 8 + [270, 264, 534, 88]
        for ligne in (self._TITRES_FFTL, *lignes, [], total):
            feuille.append([v if v != "" else None for v in ligne])
        sortie = BytesIO()
        classeur.save(sortie)
        sortie.seek(0)
        return importer_inscriptions(self.conn, self.competition.id, sortie)

    @staticmethod
    def _ligne_fftl(nom, licence, code, *, cat="Adult", jour=10, repas=0, paye=None):
        debut = [1, nom, "Zoé", "Female", cat, "BB-R", licence, "Club Test"]
        return [*debut, jour, repas, 22, paye, "AFBB-R", code, None]

    def _suivi(self, id_federal):
        return db.get_suivis(self.conn, self.competition.id).get(id_federal)

    def test_classeur_fftl(self):
        rapport = self._importer_fftl(
            self._ligne_fftl("Un", 1, "D R", repas=12, paye=22, cat="Veteran"),
            self._ligne_fftl("Deux", 2, "SD R2", jour="*", repas="*"),
            self._ligne_fftl("Trois", 3, "SD SR", jour="*", repas=None),
            self._ligne_fftl("Quatre", None, "DR", repas=12),
        )
        self.assertEqual(rapport.erreurs + rapport.a_verifier, [])
        self.assertEqual((rapport.fiches_creees, rapport.sans_naissance), (4, 4))
        self.assertCountEqual(self._inscrits(self.samedi), ["2", "3"])
        self.assertCountEqual(self._inscrits(self.dimanche), ["1", "2", "3", "SANS-LICENCE-1"])
        samedi, dimanche = self.samedi.date, self.dimanche.date
        self.assertEqual(self._suivi("1"), Suivi(paye=True, repas={dimanche}))
        self.assertEqual(self._suivi("2"), Suivi(repas={samedi, dimanche}))
        self.assertIsNone(self._suivi("3"))
        self.assertEqual((rapport.repas[samedi], rapport.repas[dimanche]), (1, 3))
        texte = formater_rapport_inscriptions(rapport)
        self.assertIn("Zoé Quatre (SANS-LICENCE-1)", texte)
        self.assertIn("Paiements notés : 1", texte)
        codes = services.classement_epreuve(self.conn, self.dimanche.id)
        self.assertEqual({c: len(li) for c, li in codes.items()}, {"VFBB-R": 1, "AFBB-R": 3})

    def test_lecture_des_codes(self):
        s, d = "samedi", "dimanche"
        for code, jours, repas in (
            ("D R", {d}, {d}),
            ("DR", {d}, {d}),
            ("D SR", {d}, set()),
            ("dsr", {d}, set()),
            ("S SR", {s}, set()),
            ("SD R2", {s, d}, {s, d}),
            ("SD SR", {s, d}, set()),
            ("DS R2", {s, d}, {s, d}),
            ("SD", {s, d}, set()),
        ):
            with self.subTest(code):
                self.assertEqual(_jours_et_repas({"code": code}), (jours, repas, []))

    def test_licence_ajoutee_ensuite_dans_la_feuille(self):
        self._importer_fftl(*[self._ligne_fftl(n, None, "D R") for n in ("Un", "Deux")])
        rapport = self._importer_fftl(
            self._ligne_fftl("Un", 71, "D R"), self._ligne_fftl("Deux", None, "D R")
        )
        self.assertEqual((rapport.fiches_creees, rapport.deja_inscrits), (0, 2))
        self.assertCountEqual(self._inscrits(self.dimanche), ["71", "SANS-LICENCE-2"])

    def test_sans_licence_reconnu_par_son_nom(self):
        self._importer(_archer())
        rapport = self._importer(_archer(licence=None, dim="x"))
        self.assertEqual(self._inscrits(self.dimanche), ["1234"])
        self.assertIn("reconnu par son nom (1234)", rapport.a_verifier[0].message)

    def test_repas_ambigu_signale(self):
        rapport = self._importer_fftl(
            self._ligne_fftl("Un", 1, "SD R"), self._ligne_fftl("Deux", 2, "D R")
        )
        self.assertIn("repas à préciser", rapport.a_verifier[0].message)
        self.assertIsNone(self._suivi("1"))

    def test_relancer_n_efface_pas_le_suivi_note_dans_fletchscore(self):
        ligne = self._ligne_fftl("Un", 1, "D SR"), self._ligne_fftl("Deux", 2, "D SR")
        self._importer_fftl(*ligne)
        services.modifier_suivi(self.conn, self.competition.id, "1", paye=True, remarque="ok")
        self._importer_fftl(*ligne)
        self.assertEqual(self._suivi("1"), Suivi(paye=True, remarque="ok"))

    def test_repas_de_la_feuille_du_club(self):
        rapport = self._importer(_archer(dim="x") + [None, None, None, "x"])
        self.assertEqual(rapport.erreurs + rapport.a_verifier, [])
        self.assertEqual(self._suivi("1234").repas, {self.dimanche.date})


if __name__ == "__main__":
    unittest.main()

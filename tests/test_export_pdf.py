"""Tests de io/export/pdf.py -- le texte est relu dans le PDF produit."""

import io
import re
import tempfile
import unittest
import zlib
from datetime import date
from pathlib import Path

try:
    from fletchscore.io.export.pdf import exporter_classement_global_pdf, exporter_classement_pdf

    FPDF2_DISPONIBLE = True
except ImportError:
    exporter_classement_pdf = None
    exporter_classement_global_pdf = None
    FPDF2_DISPONIBLE = False

from fletchscore import services
from fletchscore.io.export.entete import EnTeteClassement
from fletchscore.models import BAREME_FLINT_INDOOR, Competiteur, Epreuve, Score, Sexe, StatutScore
from fletchscore.scoring import classement_global, classement_par_categorie
from fletchscore.storage import db

_ENTETE = EnTeteClassement(
    titre="Concours d'hiver",
    club="Club Test",
    dates="14/03/2026",
    lieu="Gymnase",
    epreuves=["Indoor"],
    noms_clubs={"77123": "Les Archers du Test"},
    noms_styles={"BB-R": "Barebow Recurve"},
)


def _texte(contenu: bytes) -> str:
    """Textes du PDF, dans l'ordre d'écriture."""
    flux = re.findall(rb"stream\n(.*?)\nendstream", contenu, re.S)
    pages = []
    for brut in flux:
        try:
            pages.append(zlib.decompress(brut).decode("latin-1"))
        except zlib.error:
            continue  # police ou image
    morceaux = re.findall(r"\((.*?)(?<!\\)\) Tj", "\n".join(pages))
    return "\n".join(m.replace("\\(", "(").replace("\\)", ")") for m in morceaux)


def _competiteur(id_federal: str, sexe: Sexe) -> Competiteur:
    return Competiteur(
        id_federal=id_federal,
        nom=f"Nom-{id_federal}",
        prenom=f"Prenom-{id_federal}",
        code_club="77123",
        sexe=sexe,
        date_naissance=date(1995, 1, 1),
        code_style="BB-R",
    )


def _score(inscription_id: str, total: int) -> Score:
    return Score(
        id=f"s-{inscription_id}",
        inscription_id=inscription_id,
        total=total,
        statut=StatutScore.VALIDE,
    )


@unittest.skipUnless(FPDF2_DISPONIBLE, "fpdf2 n'est pas installé dans cet environnement de test")
class TestExporterClassementPdf(unittest.TestCase):
    def setUp(self):
        entrees = [
            (_competiteur("FR-1", Sexe.M), _score("i1", 20)),
            (_competiteur("FR-2", Sexe.F), _score("i2", 19)),
            (_competiteur("FR-3", Sexe.F), None),
        ]
        self.classement = classement_par_categorie(BAREME_FLINT_INDOOR, date(2026, 1, 1), entrees)

    def test_produit_un_pdf_valide_dans_un_flux_binaire(self):
        destination = io.BytesIO()
        exporter_classement_pdf(self.classement, destination, _ENTETE)
        contenu = destination.getvalue()
        self.assertTrue(contenu.startswith(b"%PDF"))
        self.assertGreater(len(contenu), 0)

    def _exporter(self, entete=_ENTETE, **options) -> str:
        destination = io.BytesIO()
        exporter_classement_pdf(self.classement, destination, entete, **options)
        return _texte(destination.getvalue())

    def test_en_tete_et_contenu(self):
        texte = self._exporter()
        for attendu in (
            "Club Test",
            "Concours d'hiver",
            "14/03/2026 - Gymnase",
            "Barebow Recurve (BB-R) - Adulte Femme",
            "NOM-FR-1 Prenom-FR-1",
            "Les Archers du Test",
            "Page 1 / \n1",
        ):
            self.assertIn(attendu, texte)
        # Sans score validé : ni rang ni total, plutôt que 0 point.
        self.assertRegex(texte, r"-\nNOM-FR-3 Prenom-FR-3\nLes Archers du Test\n-\n")

    def test_licences_seulement_sur_demande(self):
        self.assertNotRegex(self._exporter(), r"(?m)^(FR-1|Licence)$")
        self.assertRegex(self._exporter(licences=True), r"(?m)^FR-1$")

    def test_caracteres_absents_de_la_police(self):
        entete = EnTeteClassement(titre="L’Œuvre – Łódź 10 € 漢", club="Cœur")
        texte = self._exporter(entete)
        self.assertIn("L'OEuvre - Lódz 10 EUR ?", texte)
        self.assertIn("Coeur", texte)

    def test_plusieurs_pages_numerotees_avec_titres_repetes(self):
        entrees = [(_competiteur(f"FR-{n}", Sexe.M), _score(f"i{n}", 100 + n)) for n in range(90)]
        self.classement = classement_par_categorie(BAREME_FLINT_INDOOR, date(2026, 1, 1), entrees)
        texte = self._exporter()
        self.assertIn("Page 3 / \n3", texte)
        self.assertEqual(texte.count("Archer\n"), 3)
        self.assertEqual(texte.count("(suite)"), 2)
        self.assertEqual(texte.count("NOM-FR-"), 90)

    def test_logo(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as dossier:
            logo = str(Path(dossier) / "logo.png")
            Image.new("RGBA", (40, 80), "red").save(logo)
            for chemin, attendu in ((logo, True), (logo + ".absent", False)):
                destination = io.BytesIO()
                exporter_classement_pdf(self.classement, destination, _ENTETE, logo=chemin)
                self.assertEqual(b"/Subtype /Image" in destination.getvalue(), attendu)

    def test_classement_vide_produit_quand_meme_un_pdf(self):
        destination = io.BytesIO()
        exporter_classement_pdf({}, destination, _ENTETE)
        self.assertTrue(destination.getvalue().startswith(b"%PDF"))

    def test_ecriture_dans_un_fichier_reel(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = str(Path(dossier) / "classement.pdf")
            exporter_classement_pdf(self.classement, chemin, _ENTETE)
            self.assertTrue(Path(chemin).exists())
            self.assertGreater(Path(chemin).stat().st_size, 0)


@unittest.skipUnless(FPDF2_DISPONIBLE, "fpdf2 n'est pas installé dans cet environnement de test")
class TestExporterClassementGlobalPdf(unittest.TestCase):
    def setUp(self):
        self.epreuve1 = Epreuve(
            id="epr-1",
            competition_id="comp-1",
            nom="Indoor",
            date=date(2026, 3, 14),
            bareme_id="ifaa-indoor",
        )
        self.epreuve2 = Epreuve(
            id="epr-2",
            competition_id="comp-1",
            nom="Flint",
            date=date(2026, 3, 15),
            bareme_id="flint-indoor",
        )
        competiteur = _competiteur("FR-1", Sexe.M)
        entrees = [(competiteur, {"epr-1": _score("i1", 260), "epr-2": _score("i2", 220)})]
        self.classement = classement_global(date(2026, 3, 14), ["epr-1", "epr-2"], entrees)

    def test_produit_un_pdf_valide(self):
        destination = io.BytesIO()
        exporter_classement_global_pdf(
            [self.epreuve1, self.epreuve2], self.classement, destination, _ENTETE
        )
        contenu = destination.getvalue()
        self.assertTrue(contenu.startswith(b"%PDF"))
        self.assertGreater(len(contenu), 0)

    def test_classement_vide_produit_quand_meme_un_pdf(self):
        destination = io.BytesIO()
        exporter_classement_global_pdf([self.epreuve1, self.epreuve2], {}, destination, _ENTETE)
        self.assertTrue(destination.getvalue().startswith(b"%PDF"))

    def test_beaucoup_depreuves_ne_plante_pas(self):
        # Vérifie que le calcul de largeur de colonnes (largeur plancher
        # 20mm) ne casse pas avec un grand nombre d'épreuves, même si ça
        # dépasse la largeur de la page.
        epreuves = [
            Epreuve(
                id=f"epr-{i}",
                competition_id="comp-1",
                nom=f"Épreuve {i}",
                date=date(2026, 3, 14),
                bareme_id="flint-indoor",
            )
            for i in range(10)
        ]
        destination = io.BytesIO()
        exporter_classement_global_pdf(epreuves, {}, destination, _ENTETE)
        self.assertTrue(destination.getvalue().startswith(b"%PDF"))

    def test_ecriture_dans_un_fichier_reel(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = str(Path(dossier) / "classement_global.pdf")
            exporter_classement_global_pdf(
                [self.epreuve1, self.epreuve2], self.classement, chemin, _ENTETE
            )
            self.assertTrue(Path(chemin).exists())
            self.assertGreater(Path(chemin).stat().st_size, 0)


class TestEnTeteClassement(unittest.TestCase):
    def test_libelle_categorie(self):
        self.assertEqual(
            _ENTETE.libelle_categorie("YAFBB-R"), "Barebow Recurve (BB-R) - Jeune Adulte Femme"
        )
        self.assertEqual(_ENTETE.libelle_categorie("VMLOCAL"), "LOCAL - Vétéran Homme")

    def test_donnees_de_la_competition(self):
        conn = db.connect(":memory:")
        self.addCleanup(conn.close)
        db.init_schema(conn)
        db.seed_baremes_preconfigures(conn)
        services.creer_club(conn, "77", "Club Test")
        competition = services.creer_competition(
            conn, "Hiver", date(2026, 1, 31), date(2026, 2, 1), lieu="Gymnase", code_club="77"
        )
        epreuve = services.creer_epreuve(
            conn, competition.id, "Matin", date(2026, 2, 1), BAREME_FLINT_INDOOR.id
        )
        entete = services.entete_classement(conn, competition.id)
        self.assertEqual(
            (entete.titre, entete.club, entete.lieu), ("Hiver", "Club Test", "Gymnase")
        )
        self.assertEqual(entete.dates, "31/01/2026 au 01/02/2026")
        self.assertEqual(entete.epreuves, [f"Matin ({BAREME_FLINT_INDOOR.nom}) le 01/02"])
        entete = services.entete_classement(conn, competition.id, epreuve.id)
        self.assertEqual(entete.dates, "01/02/2026")


if __name__ == "__main__":
    unittest.main()

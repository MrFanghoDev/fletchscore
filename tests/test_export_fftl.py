"""Export dans l'outil officiel FFTL (issue #6).

Le vrai classeur n'est pas dans le dépôt (il appartient à la FFTL et peut
contenir des données d'archers) : ces tests fabriquent un classeur minimal
de même structure.
"""

import tempfile
import unittest
import zipfile
from datetime import date
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from fletchscore import services
from fletchscore.io.export.fftl import (
    ArcherFftl,
    ConcoursFftl,
    ModeleFftlInvalide,
    exporter_outil_fftl,
    licence_utilisable,
    ordonner,
    titre_parcours,
)
from fletchscore.models import Club, Competiteur, Sexe
from fletchscore.services import ErreurMetier
from fletchscore.storage import db

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PAQUET = "http://schemas.openxmlformats.org/package/2006"
_ENTETE = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'


def _texte(reference: str, valeur: str) -> str:
    return f'<c r="{reference}" t="inlineStr"><is><t>{valeur}</t></is></c>'


def _feuille(lignes: str, fin: str = "") -> str:
    return (
        f'{_ENTETE}<worksheet xmlns="{_NS}" xmlns:r="{_REL}">'
        f"<sheetData>{lignes}</sheetData>{fin}</worksheet>"
    )


def _modele(chemin: Path, *, macros: bool = True) -> None:
    """Un classeur « déjà utilisé » : l'archer ANCIEN ne doit pas ressortir."""
    inscriptions = '<row r="1">' + '<c r="A1" t="s"><v>0</v></c></row>'
    scores = '<row r="1">' + _texte("E1", "P1") + _texte("H1", "P4") + "</row>"
    for n in range(2, 8):
        ancien = n < 7
        inscriptions += f'<row r="{n}"><c r="A{n}"><f>ROW()-1</f><v>9</v></c>'
        if ancien:
            inscriptions += (
                f'<c r="B{n}" t="s"><v>1</v></c>' + f'<c r="K{n}"><f>I{n}+J{n}</f><v>22</v></c>'
            )
        inscriptions += "</row>"
        scores += (
            f'<row r="{n}"><c r="B{n}" t="str"><f>Inscriptions!B{n}</f><v>ANCIEN</v></c>'
            f'<c r="E{n}"><v>111</v></c><c r="I{n}"><f>SUM(E{n}:H{n})</f><v>111</v></c></row>'
        )
    classement = (
        '<row r="2">' + _texte("B2", "Votre club") + "</row>"
        '<row r="13"><c r="A13" s="1"/></row>'
        '<row r="14"><c r="A14" s="0"/>' + _texte("B14", "ANCIEN") + "</row>"
    )
    fusions = (
        '<mergeCells count="2"><mergeCell ref="B2:H2"/><mergeCell ref="A13:I13"/></mergeCells>'
    )
    rapport = '<row r="5">' + _texte("F5", "Responsable") + "</row>"
    rapport += '<row r="85">' + _texte("B85", "Pluie") + "</row>"
    rapport += '<row r="91"><c r="D91"><v>7</v></c></row>'
    feuilles = {
        "Inscriptions": _feuille(inscriptions),
        "Saisie des scores": _feuille(scores),
        "Classement": _feuille(classement, fusions),
        "Rapport": _feuille(rapport),
    }
    types = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, 5)
    )
    relations = "".join(
        f'<Relationship Id="rId{i}" Type="{_REL}/worksheet" Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, 5)
    )
    onglets = "".join(
        f'<sheet name="{nom}" sheetId="{i}" r:id="rId{i}"/>'
        for i, nom in enumerate(feuilles, start=1)
    )
    with zipfile.ZipFile(chemin, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            f'{_ENTETE}<Types xmlns="{_PAQUET}/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
            'relationships+xml"/><Default Extension="bin" ContentType="application/octet-stream"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.ms-excel.sheet.'
            'macroEnabled.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats'
            '-officedocument.spreadsheetml.sharedStrings+xml"/>'
            '<Override PartName="/xl/calcChain.xml" ContentType="application/xml"/>'
            f"{types}</Types>",
        )
        archive.writestr(
            "_rels/.rels",
            f'{_ENTETE}<Relationships xmlns="{_PAQUET}/relationships"><Relationship Id="rId1" '
            f'Type="{_REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        archive.writestr(
            "xl/workbook.xml",
            f'{_ENTETE}<workbook xmlns="{_NS}" xmlns:r="{_REL}"><sheets>{onglets}</sheets>'
            '<calcPr calcId="162913"/></workbook>',
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            f'{_ENTETE}<Relationships xmlns="{_PAQUET}/relationships">{relations}'
            f'<Relationship Id="rId8" Type="{_REL}/calcChain" Target="calcChain.xml"/>'
            f'<Relationship Id="rId9" Type="{_REL}/styles" Target="styles.xml"/>'
            f'<Relationship Id="rId10" Type="{_REL}/sharedStrings" Target="sharedStrings.xml"/>'
            "</Relationships>",
        )
        archive.writestr(
            "xl/styles.xml",
            f'{_ENTETE}<styleSheet xmlns="{_NS}"><fonts count="1"><font/></fonts>'
            '<fills count="1"><fill><patternFill/></fill></fills><borders count="1"><border/></borders>'
            '<cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf/><xf/></cellXfs>'
            "</styleSheet>",
        )
        archive.writestr(
            "xl/sharedStrings.xml",
            f'{_ENTETE}<sst xmlns="{_NS}"><si><t>Dossard</t></si><si><t>ANCIEN</t></si></sst>',
        )
        archive.writestr("xl/calcChain.xml", f'{_ENTETE}<calcChain xmlns="{_NS}"/>')
        if macros:
            archive.writestr("xl/vbaProject.bin", b"macros de la FFTL")
        for i, contenu in enumerate(feuilles.values(), start=1):
            archive.writestr(f"xl/worksheets/sheet{i}.xml", contenu)


def _archer(nom: str, scores: list, **autres) -> ArcherFftl:
    valeurs = {
        "prenom": "Zoé",
        "sexe": "F",
        "division": "adult",
        "style": "BB-R",
        "licence": "4729",
        "club": "Club <A> & B",
    }
    return ArcherFftl(nom=nom, scores=scores, **{**valeurs, **autres})


class TestExporterOutilFftl(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.modele = Path(dossier.name) / "modele.xlsm"
        self.sortie = Path(dossier.name) / "sortie.xlsm"
        _modele(self.modele)

    def _exporter(
        self, archers, parcours=(("Indoor 1/2", "ifaa-indoor"), ("Flint", "flint-indoor"))
    ):
        concours = ConcoursFftl("01/02/2026", "Mon club", "Gymnase", list(parcours), archers)
        exporter_outil_fftl(concours, self.modele, self.sortie)
        return load_workbook(BytesIO(self.sortie.read_bytes()), data_only=True)

    def test_inscriptions_et_scores(self):
        classeur = self._exporter(
            [
                _archer("Bernard", [250, None], sexe="M", division="young_adult", licence="FR-1"),
                _archer("Arnaud", [218, 195]),
            ]
        )
        inscriptions = classeur["Inscriptions"]
        self.assertEqual(inscriptions["A1"].value, "Dossard")
        self.assertEqual(
            [c.value for c in inscriptions[2][:8]],
            [1, "Arnaud", "Zoé", "Female", "Adult", "BB-R", 4729, "Club <A> & B"],
        )
        self.assertEqual(
            [c.value for c in inscriptions[3][:8]],
            [2, "Bernard", "Zoé", "Male", "Young Adult", "BB-R", "FR-1", "Club <A> & B"],
        )
        saisie = classeur["Saisie des scores"]
        self.assertEqual([saisie["E1"].value, saisie["F1"].value], ["Indoor 1-2", "Flint"])
        self.assertIsNone(saisie["H1"].value)
        self.assertEqual([c.value for c in saisie[2][3:9]], ["AF-BB-R", 218, 195, None, None, 413])
        self.assertEqual([c.value for c in saisie[3][3:6]], ["YM-BB-R", 250, None])

    def test_rien_ne_reste_du_concours_precedent(self):
        self._exporter([_archer("Arnaud", [218, 195])])
        with zipfile.ZipFile(self.sortie) as archive:
            for nom in archive.namelist():
                self.assertNotIn(b"ANCIEN", archive.read(nom), nom)
            self.assertNotIn(b"I2+J2", archive.read("xl/worksheets/sheet1.xml"))
            self.assertNotIn(b"Pluie", archive.read("xl/worksheets/sheet4.xml"))

    def test_macros_et_formules_conservees(self):
        self._exporter([_archer("Arnaud", [218, 195])])
        with zipfile.ZipFile(self.sortie) as archive:
            self.assertEqual(archive.read("xl/vbaProject.bin"), b"macros de la FFTL")
            self.assertIn(b"<f>SUM(E2:H2)</f>", archive.read("xl/worksheets/sheet2.xml"))
            self.assertIn(b'fullCalcOnLoad="1"', archive.read("xl/workbook.xml"))
            self.assertNotIn("xl/calcChain.xml", archive.namelist())
            for nom in ("[Content_Types].xml", "xl/_rels/workbook.xml.rels"):
                self.assertNotIn(b"calcChain", archive.read(nom))

    def test_classement_et_rapport(self):
        classeur = self._exporter(
            [
                _archer("Arnaud", [200, 100]),
                _archer("Bernard", [210, 100]),
                _archer("Colin", [150, 90], sexe="M", division="senior", style="LB"),
                _archer("Denis", [140, 90], sexe="M", division="veteran", style="LB"),
            ]
        )
        classement = classeur["Classement"]
        self.assertEqual(classement["B2"].value, "Mon club")
        self.assertEqual(
            [classement.cell(ligne, 1).value for ligne in range(13, 20)],
            [
                "Catégorie Longbow (LB) Vétéran Homme",
                1,
                "Catégorie Longbow (LB) Sénior Homme",
                1,
                "Catégorie Barebow Recurve (BB-R) Adulte Femme",
                1,
                2,
            ],
        )
        self.assertEqual(classement["B18"].value, "BERNARD ZOÉ")
        self.assertEqual(classement["I18"].value, 310)
        self.assertEqual(
            {str(plage) for plage in classement.merged_cells.ranges},
            {"B2:H2", "A13:I13", "A15:I15", "A17:I17"},
        )
        rapport = classeur["Rapport"]
        self.assertEqual(rapport["D101"].value, 2)  # vétéran + sénior, même colonne
        self.assertEqual(rapport["G92"].value, 2)
        self.assertIsNone(rapport["D91"].value)
        self.assertEqual([rapport["M22"].value, rapport["M23"].value], [1, 1])
        self.assertEqual(rapport["F5"].value, "Responsable")  # propre au club, gardé

    def test_mauvais_fichier_refuse_sans_toucher_la_destination(self):
        self.sortie.write_text("précieux")
        archers = [_archer("Arnaud", [1])]
        concours = ConcoursFftl("d", "c", "l", [("P", "field")], archers)
        _modele(self.modele, macros=False)
        with self.assertRaises(ModeleFftlInvalide):
            exporter_outil_fftl(concours, self.modele, self.sortie)
        self.modele.write_text("pas un classeur")
        with self.assertRaises(ModeleFftlInvalide):
            exporter_outil_fftl(concours, self.modele, self.sortie)
        self.assertEqual(self.sortie.read_text(), "précieux")


class TestRegles(unittest.TestCase):
    def test_departage_retrouve_par_les_macros(self):
        """Les macros trient des textes « catégorie,total,ligne » en ordre
        décroissant : la ligne « 9 » y passe devant la ligne « 10 »."""
        archers = [_archer(f"N{i:02}", [100], rang=12 - i) for i in range(12)]
        lignes = list(enumerate(ordonner(archers), start=2))
        lignes.sort(key=lambda e: f"{e[1].categorie},{e[1].total:04},{e[0]}", reverse=True)
        self.assertEqual([archer.rang for _, archer in lignes], list(range(1, 13)))

    def test_licence_utilisable(self):
        self.assertTrue(licence_utilisable("4729"))
        for licence in ("", "0", "FR-1", "32768", "²"):
            self.assertFalse(licence_utilisable(licence), licence)

    def test_titre_parcours(self):
        self.assertEqual(titre_parcours("Flint 1/2"), "Flint 1-2")
        self.assertLessEqual(len(titre_parcours("Un nom d'épreuve vraiment long")), 20)


class TestDonneesOutilFftl(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(":memory:")
        db.init_schema(self.conn)
        self.addCleanup(self.conn.close)
        db.seed_referentiel_styles(self.conn)
        db.seed_baremes_preconfigures(self.conn)
        db.insert_club(self.conn, Club("ALFP", "Les Archers Libres"))
        for numero, (nom, annee) in enumerate((("Un", 1990), ("Deux", 1965), ("Trois", 1990)), 1):
            db.insert_competiteur(
                self.conn,
                Competiteur(str(numero), nom, "P", "ALFP", Sexe.M, date(annee, 1, 1), "LB"),
            )
        self.competition = services.creer_competition(
            self.conn,
            "Concours",
            date(2026, 1, 31),
            date(2026, 2, 1),
            lieu="Gymnase",
            categories_veteran_actives=True,
        )

    def _epreuve(self, nom: str = "Indoor"):
        return services.creer_epreuve(
            self.conn, self.competition.id, nom, date(2026, 1, 31), "ifaa-indoor"
        )

    def test_absents_a_part_et_divisions(self):
        epreuve = self._epreuve()
        for id_federal, total in (("1", 200), ("2", 0), ("3", None)):
            inscription = services.inscrire(self.conn, id_federal, epreuve.id)
            if total is not None:
                services.saisir_score_final(self.conn, inscription.id, total)
        concours, absents = services.donnees_outil_fftl(self.conn, self.competition.id)
        self.assertEqual(concours.dates, "31/01/2026 au 01/02/2026")
        self.assertEqual(
            {a.nom: (a.division, a.scores) for a in concours.archers},
            {"Un": ("adult", [200]), "Deux": ("veteran", [0])},
        )
        self.assertEqual([a.nom for a in absents], ["Trois"])
        self.assertEqual(concours.archers[0].club, "Les Archers Libres")

    def test_refus_explicites(self):
        with self.assertRaisesRegex(ErreurMetier, "aucune épreuve"):
            services.donnees_outil_fftl(self.conn, self.competition.id)
        self._epreuve()
        with self.assertRaisesRegex(ErreurMetier, "Aucun score"):
            services.donnees_outil_fftl(self.conn, self.competition.id)
        for numero in range(4):
            self._epreuve(f"E{numero}")
        with self.assertRaisesRegex(ErreurMetier, "au plus 4"):
            services.donnees_outil_fftl(self.conn, self.competition.id)


if __name__ == "__main__":
    unittest.main()

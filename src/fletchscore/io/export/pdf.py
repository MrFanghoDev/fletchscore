"""Export PDF du classement, présenté comme celui d'un concours officiel.

Un seul tableau : une bande par catégorie, puis rang, archer, club, licence
(facultative), scores et total. L'en-tête des colonnes revient à chaque page.

Utilise fpdf2, en pur Python (plus sûr sur Pydroid/Android). Ses polices de
base ne connaissent que les caractères latin-1 : tout texte passe par
``_imprimable``, sinon un simple « œ » dans un nom ferait échouer l'export.
"""

from __future__ import annotations

import unicodedata
from datetime import date, datetime
from typing import BinaryIO

from fpdf import FPDF

from fletchscore.io.export.entete import EnTeteClassement
from fletchscore.logo_club import charger_logo
from fletchscore.models import Competiteur, Epreuve, Suivi
from fletchscore.scoring import LigneClassement, LigneClassementGlobal, rang_affiche

_POLICE = "Helvetica"
_BANDE = (200, 230, 230)
_FILET = (64, 64, 180)
_HAUTEUR_LIGNE = 6
_HAUTEUR_BANDE = 7
_HAUTEUR_TITRES = 9
_COTE_LOGO = 28
_MAX_EPREUVES_PORTRAIT = 4
_TAILLE_MINI = 6.5

_REMPLACEMENTS = str.maketrans(
    {
        "œ": "oe",
        "Œ": "OE",
        "’": "'",
        "‘": "'",
        "“": '"',
        "”": '"',
        "–": "-",
        "—": "-",
        "…": "...",
        "€": "EUR",
        "ł": "l",
        "Ł": "L",
    }
)


def _imprimable(texte: str) -> str:
    """Le même texte, limité aux caractères que la police sait écrire."""
    resultat = ""
    for caractere in unicodedata.normalize("NFC", texte).translate(_REMPLACEMENTS):
        if ord(caractere) > 255:
            sans_accent = unicodedata.normalize("NFD", caractere)[0]
            caractere = sans_accent if ord(sans_accent) < 256 else "?"
        resultat += caractere
    return resultat


class _Document(FPDF):
    def __init__(
        self,
        entete: EnTeteClassement,
        colonnes: list[tuple[str, float, str]],
        logo: str,
        paysage: bool,
    ) -> None:
        super().__init__(orientation="L" if paysage else "P", unit="mm", format="A4")
        self.set_auto_page_break(auto=True, margin=15)
        self.set_title(_imprimable(entete.titre))
        self.entete = entete
        self.logo = logo
        self.colonnes = colonnes
        """(titre, largeur en mm, alignement) de chaque colonne."""
        self.edite_le = f"{datetime.now():%d/%m/%Y à %H:%M}"

    # Appelées par fpdf2 à chaque nouvelle page.

    def header(self) -> None:
        if self.page_no() == 1:
            self._en_tete_complet()
        else:
            self.set_font(_POLICE, "B", 10)
            self.ecrire(self.epw, 6, self.entete.titre, "C")
            self.ln(8)
        self._titres_colonnes()

    def footer(self) -> None:
        self.set_y(-12)
        self.set_font(_POLICE, "", 8)
        self.cell(self.epw / 2, 5, f"Édité le {self.edite_le} avec FletchScore")
        self.cell(self.epw / 2, 5, f"Page {self.page_no()} / {{nb}}", align="R")

    def _en_tete_complet(self) -> None:
        haut = self.t_margin
        marge = 0
        if self._poser_logo(haut):
            marge = _COTE_LOGO + 4
        # Même marge à droite, pour que le texte reste centré sur la page.
        largeur = self.epw - 2 * marge
        dates_et_lieu = " - ".join(t for t in (self.entete.dates, self.entete.lieu) if t)
        blocs = [
            (self.entete.club, "B", 16, 8),
            (self.entete.titre, "B", 13, 7),
            (dates_et_lieu, "", 11, 6),
            (" / ".join(self.entete.epreuves), "", 9, 4.5),
        ]
        self.set_y(haut)
        for texte, style, taille, hauteur in blocs:
            if texte:
                self.set_font(_POLICE, style, taille)
                self.set_x(self.l_margin + marge)
                self.multi_cell(
                    largeur, hauteur, _imprimable(texte), align="C", new_x="LMARGIN", new_y="NEXT"
                )
        self.set_y(max(self.get_y(), haut + (_COTE_LOGO if marge else 0)) + 4)

    def _poser_logo(self, haut: float) -> bool:
        image = charger_logo(self.logo)
        if image is None:
            return False
        self.image(image, self.l_margin, haut, _COTE_LOGO, _COTE_LOGO, keep_aspect_ratio=True)
        return True

    def _titres_colonnes(self) -> None:
        self.set_fill_color(*_FILET)
        self.set_text_color(255, 255, 255)
        self.set_font(_POLICE, "B", 9)
        gauche, haut = self.l_margin, self.get_y()
        for titre, largeur, alignement in self.colonnes:
            self.rect(gauche, haut, largeur, _HAUTEUR_TITRES, style="F")
            lignes = self._couper_en_deux(titre, largeur)
            hauteur = _HAUTEUR_TITRES / len(lignes)
            # Même taille pour les deux lignes d'un titre.
            self.set_font_size(9)
            while self.font_size_pt > _TAILLE_MINI and any(
                self.get_string_width(_imprimable(texte)) > largeur - 2 * self.c_margin
                for texte in lignes
            ):
                self.set_font_size(self.font_size_pt - 0.5)
            for rang, texte in enumerate(lignes):
                self.set_xy(gauche, haut + rang * hauteur)
                self.ecrire(largeur, hauteur, texte, alignement)
            gauche += largeur
        self.set_xy(self.l_margin, haut + _HAUTEUR_TITRES)
        self.set_text_color(0, 0, 0)

    def _couper_en_deux(self, titre: str, largeur: float) -> list[str]:
        mots = titre.split()
        if len(mots) < 2 or self.get_string_width(_imprimable(titre)) <= largeur - 2:
            return [titre]
        coupes = [(" ".join(mots[:i]), " ".join(mots[i:])) for i in range(1, len(mots))]
        return list(min(coupes, key=lambda c: max(len(c[0]), len(c[1]))))

    def ecrire(self, largeur: float, hauteur: float, texte: str, alignement: str = "L") -> None:
        """Une case qui ne déborde jamais : police réduite, puis texte coupé."""
        texte = _imprimable(texte)
        taille = self.font_size_pt
        place = largeur - 2 * self.c_margin
        reduite = taille
        while reduite > _TAILLE_MINI and self.get_string_width(texte) > place:
            reduite -= 0.5
            self.set_font_size(reduite)
        if self.get_string_width(texte) > place:
            while texte and self.get_string_width(texte + "...") > place:
                texte = texte[:-1]
            texte += "..."
        self.cell(largeur, hauteur, texte, align=alignement)
        self.set_font_size(taille)

    def bande(self, texte: str) -> None:
        self.set_font(_POLICE, "B", 10)
        self.set_fill_color(*_BANDE)
        self.set_draw_color(*_FILET)
        haut = self.get_y()
        self.rect(self.l_margin, haut, self.epw, _HAUTEUR_BANDE, style="F")
        self.ecrire(self.epw, _HAUTEUR_BANDE, texte, "C")
        self.line(
            self.l_margin, haut + _HAUTEUR_BANDE, self.l_margin + self.epw, haut + _HAUTEUR_BANDE
        )
        self.ln(_HAUTEUR_BANDE)

    def categorie(self, titre: str, lignes: list[list[str]]) -> None:
        # Pas de bande seule en bas de page.
        if self.will_page_break(_HAUTEUR_BANDE + _HAUTEUR_LIGNE):
            self.add_page()
        self.bande(titre)
        for valeurs in lignes:
            if self.will_page_break(_HAUTEUR_LIGNE):
                self.add_page()
                self.bande(f"{titre} (suite)")
            self.set_font(_POLICE, "", 9)
            for (_titre, largeur, alignement), valeur in zip(self.colonnes, valeurs, strict=True):
                self.ecrire(largeur, _HAUTEUR_LIGNE, valeur, alignement)
            self.ln(_HAUTEUR_LIGNE)
        self.ln(1.5)


def exporter_classement_pdf(
    classement: dict[str, list[LigneClassement]],
    destination: str | BinaryIO,
    entete: EnTeteClassement,
    *,
    licences: bool = False,
    logo: str = "",
) -> None:
    """Classement d'une épreuve. ``licences`` ajoute les numéros de licence :
    utile à la fédération, à éviter sur un document affiché ou publié."""
    _exporter(
        {
            code: [
                (ligne.competiteur, ligne.rang, [], ligne.total, ligne.nombre_x) for ligne in lignes
            ]
            for code, lignes in classement.items()
        },
        [],
        destination,
        entete,
        licences,
        logo,
    )


def exporter_classement_global_pdf(
    epreuves: list[Epreuve],
    classement: dict[str, list[LigneClassementGlobal]],
    destination: str | BinaryIO,
    entete: EnTeteClassement,
    *,
    licences: bool = False,
    logo: str = "",
) -> None:
    """Classement cumulé d'une compétition : une colonne par épreuve. En
    paysage au-delà de 4 épreuves."""
    _exporter(
        {
            code: [
                (
                    ligne.competiteur,
                    ligne.rang,
                    [ligne.totaux_par_epreuve.get(epreuve.id, 0) for epreuve in epreuves],
                    ligne.total_global,
                    ligne.nombre_x_global,
                )
                for ligne in lignes
            ]
            for code, lignes in classement.items()
        },
        [epreuve.nom for epreuve in epreuves],
        destination,
        entete,
        licences,
        logo,
    )


_Ligne = tuple[Competiteur, int, list[int], int, int]
"""Archer, rang, score de chaque épreuve, total, nombre de X."""


def _exporter(
    categories: dict[str, list[_Ligne]],
    noms_epreuves: list[str],
    destination: str | BinaryIO,
    entete: EnTeteClassement,
    licences: bool,
    logo: str,
) -> None:
    avec_x = any(ligne[4] for lignes in categories.values() for ligne in lignes)
    paysage = len(noms_epreuves) > _MAX_EPREUVES_PORTRAIT
    colonnes = _colonnes(noms_epreuves, licences, avec_x, 277 if paysage else 190)
    pdf = _Document(entete, colonnes, logo, paysage)
    pdf.add_page()
    if not categories:
        pdf.set_font(_POLICE, "", 11)
        pdf.cell(0, 12, "Aucun compétiteur classé.", align="C")

    for code in sorted(categories):
        lignes = []
        for archer, rang, scores, total, nombre_x in categories[code]:
            valeurs = [
                rang_affiche(rang),
                f"{archer.nom.upper()} {archer.prenom}",
                entete.noms_clubs.get(archer.code_club, archer.code_club),
            ]
            if licences:
                valeurs.append(archer.id_federal)
            valeurs += [str(score) for score in scores]
            valeurs.append(str(total) if rang else "-")
            if avec_x:
                valeurs.append(str(nombre_x or ""))
            lignes.append(valeurs)
        pdf.categorie(entete.libelle_categorie(code), lignes)

    if isinstance(destination, str):
        pdf.output(destination)
    else:
        destination.write(bytes(pdf.output()))


def _colonnes(
    noms_epreuves: list[str], licences: bool, avec_x: bool, largeur_page: float
) -> list[tuple[str, float, str]]:
    """Le club prend la place restante, avec 32 mm au moins : ce sont les
    colonnes d'épreuves qui se resserrent."""
    fixes = 11 + 47 + 14 + (16 if licences else 0) + (9 if avec_x else 0)
    nombre = len(noms_epreuves)
    epreuve = min(16.0, (largeur_page - fixes - 32) / nombre) if nombre else 0.0
    colonnes = [
        ("Rang", 11.0, "C"),
        ("Archer", 47.0, "L"),
        ("Club", largeur_page - fixes - epreuve * nombre, "L"),
    ]
    if licences:
        colonnes.append(("Licence", 16.0, "C"))
    colonnes += [(nom, epreuve, "C") for nom in noms_epreuves]
    colonnes.append(("Total", 14.0, "C"))
    if avec_x:
        colonnes.append(("X", 9.0, "C"))
    return colonnes


def exporter_liste_accueil_pdf(
    lignes: list[tuple[Competiteur, set[date], Suivi]],
    jours: list[date],
    destination: str | BinaryIO,
    entete: EnTeteClassement,
    *,
    logo: str = "",
) -> None:
    """Liste à imprimer pour l'accueil : jours de tir, repas, paiement."""
    colonnes = [("Archer", 48.0, "L"), ("Club", 40.0, "L"), ("Style", 14.0, "C")]
    colonnes += [("Tir", 20.0, "C"), ("Repas", 20.0, "C"), ("Payé", 12.0, "C")]
    colonnes.append(("Remarque", 190.0 - sum(c[1] for c in colonnes), "L"))
    pdf = _Document(entete, colonnes, logo, False)
    pdf.add_page()

    def dates(retenus: set[date]) -> str:
        return " ".join(f"{jour:%d/%m}" for jour in sorted(retenus))

    pdf.categorie(
        f"Accueil : {len(lignes)} inscrits",
        [
            [
                f"{archer.nom.upper()} {archer.prenom}",
                entete.noms_clubs.get(archer.code_club, archer.code_club),
                archer.code_style,
                dates(jours_tir),
                dates(suivi.repas),
                "oui" if suivi.paye else "",
                suivi.remarque,
            ]
            for archer, jours_tir, suivi in lignes
        ],
    )
    totaux = [f"Payé : {sum(suivi.paye for _a, _j, suivi in lignes)} / {len(lignes)}"]
    for jour in jours:
        totaux.append(f"Repas du {jour:%d/%m} : {sum(jour in s.repas for _a, _j, s in lignes)}")
    pdf.set_font(_POLICE, "B", 10)
    for total in totaux:
        pdf.ecrire(pdf.epw, 6, total)
        pdf.ln(6)

    if isinstance(destination, str):
        pdf.output(destination)
    else:
        destination.write(bytes(pdf.output()))

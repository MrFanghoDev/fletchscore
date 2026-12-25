"""Entité Compétiteur et calcul de la division d'âge officielle."""

from dataclasses import dataclass
from datetime import date

from fletchscore.models.enums import DivisionAge, Sexe


def categorie_age(
    date_naissance: date,
    date_reference: date,
    *,
    categories_veteran_actives: bool = False,
) -> DivisionAge:
    """Détermine la division d'âge IFAA/FFTL à une date donnée.

    L'âge est calculé à la date de référence (l'épreuve), jamais figé sur
    la fiche du compétiteur -- voir
    docs/cahier-des-charges/modele-donnees.rst.

    Veteran (55+) et Senior (65+) sont explicitement "optionnelles, non
    contraignantes" dans le règlement IFAA -- une compétition peut choisir
    de ne pas les distinguer et de tout regrouper sous Adult, d'où le
    paramètre ``categories_veteran_actives`` (résout un point ouvert du
    cahier des charges : ce réglage vit sur l'entité Competition).
    """
    age = date_reference.year - date_naissance.year
    if (date_reference.month, date_reference.day) < (
        date_naissance.month,
        date_naissance.day,
    ):
        age -= 1

    if age < 0:
        raise ValueError("La date de référence précède la date de naissance.")

    if age < 13:
        return DivisionAge.CUB
    if age <= 16:
        return DivisionAge.JUNIOR
    if age <= 20:
        return DivisionAge.YOUNG_ADULT
    if categories_veteran_actives:
        if age >= 65:
            return DivisionAge.SENIOR
        if age >= 55:
            return DivisionAge.VETERAN
    return DivisionAge.ADULT


def divisions_au_choix(date_naissance: date | None, date_reference: date) -> list[DivisionAge]:
    """Divisions entre lesquelles l'archer peut choisir pour ce tournoi
    (règlement IFAA : le choix lui appartient, et ne l'engage pas pour les
    suivants). Liste vide avant 55 ans : rien à choisir.

    Sans date de naissance, l'âge ne dit rien : toutes sont possibles."""
    if date_naissance is None:
        return list(DivisionAge)
    plein = categorie_age(date_naissance, date_reference, categories_veteran_actives=True)
    if plein == DivisionAge.SENIOR:
        return [DivisionAge.ADULT, DivisionAge.VETERAN, DivisionAge.SENIOR]
    if plein == DivisionAge.VETERAN:
        return [DivisionAge.ADULT, DivisionAge.VETERAN]
    return []


@dataclass(slots=True)
class Competiteur:
    id_federal: str
    nom: str
    prenom: str
    code_club: str
    sexe: Sexe
    date_naissance: date | None
    """``None`` si elle n'est pas connue (classeur FFTL, qui ne donne que la
    catégorie) : la division vient alors du choix fait pour la compétition."""
    code_style: str
    licence_valide_jusqu_au: date | None = None

    def division(
        self,
        date_reference: date,
        *,
        categories_veteran_actives: bool = False,
        choix: DivisionAge | None = None,
    ) -> DivisionAge:
        """Division de tir. ``choix`` : celui de l'archer pour ce tournoi
        (voir :func:`divisions_au_choix`), ignoré s'il n'est pas permis."""
        if self.date_naissance is None:
            # Le choix remplace l'âge : il suit donc le réglage de la compétition.
            if choix is None or (
                not categories_veteran_actives
                and choix in (DivisionAge.VETERAN, DivisionAge.SENIOR)
            ):
                return DivisionAge.ADULT
            return choix
        if choix in divisions_au_choix(self.date_naissance, date_reference):
            return choix
        return categorie_age(
            self.date_naissance,
            date_reference,
            categories_veteran_actives=categories_veteran_actives,
        )

    def licence_valide(self, date_reference: date) -> bool:
        """True si aucune date de validité n'est renseignée (pas de
        contrôle possible) ou si elle n'est pas encore expirée."""
        if self.licence_valide_jusqu_au is None:
            return True
        return date_reference <= self.licence_valide_jusqu_au

    def code_categorie(
        self,
        date_reference: date,
        *,
        categories_veteran_actives: bool = False,
        division: DivisionAge | None = None,
    ) -> str:
        """Code combiné sexe + division d'âge + style, ex. ``AMBB-R``
        (Adulte Homme Barebow-Recurve) -- voir la nomenclature officielle
        dans docs/cahier-des-charges/regles-metier.rst. ``division`` : choix
        de l'archer pour ce tournoi (voir :func:`divisions_au_choix`)."""
        prefixe_age = {
            DivisionAge.CUB: "C",
            DivisionAge.JUNIOR: "J",
            DivisionAge.YOUNG_ADULT: "YA",
            DivisionAge.ADULT: "A",
            DivisionAge.VETERAN: "V",
            DivisionAge.SENIOR: "S",
        }[
            self.division(
                date_reference,
                categories_veteran_actives=categories_veteran_actives,
                choix=division,
            )
        ]
        return f"{prefixe_age}{self.sexe.value}{self.code_style}"


_PROVISOIRE = "SANS-LICENCE-"


def licence_provisoire(id_federal: str) -> bool:
    """Numéro inventé par FletchScore, à remplacer par la vraie licence."""
    return id_federal.startswith(_PROVISOIRE)


def nouvelle_licence_provisoire(deja_pris: set[str]) -> str:
    numero = 1
    while f"{_PROVISOIRE}{numero}" in deja_pris:
        numero += 1
    return f"{_PROVISOIRE}{numero}"

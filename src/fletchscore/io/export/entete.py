"""Ce qui entoure le classement dans un PDF : en-tête et noms lisibles.

À part de ``pdf.py`` pour que ``services`` puisse l'utiliser même si fpdf2
n'est pas installé.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_DIVISIONS = {
    "C": "Cadet",
    "J": "Junior",
    "YA": "Jeune Adulte",
    "A": "Adulte",
    "V": "Vétéran",
    "S": "Sénior",
}
_SEXES = {"F": "Femme", "M": "Homme"}


@dataclass(slots=True)
class EnTeteClassement:
    titre: str
    club: str = ""
    """Club organisateur, vide s'il n'est pas renseigné."""
    dates: str = ""
    lieu: str = ""
    epreuves: list[str] = field(default_factory=list)
    """Une description par épreuve."""
    noms_clubs: dict[str, str] = field(default_factory=dict)
    """Nom de chaque club, par code."""
    noms_styles: dict[str, str] = field(default_factory=dict)
    """Libellé de chaque style, par code."""

    def libelle_categorie(self, code: str) -> str:
        """« AMBB-R » -> « Barebow Recurve (BB-R) - Adulte Homme »."""
        division = "YA" if code.startswith("YA") else code[:1]
        sexe, style = code[len(division) :][:1], code[len(division) + 1 :]
        if division not in _DIVISIONS or sexe not in _SEXES:
            return code
        nom = f"{self.noms_styles[style]} ({style})" if style in self.noms_styles else style
        return f"{nom} - {_DIVISIONS[division]} {_SEXES[sexe]}"

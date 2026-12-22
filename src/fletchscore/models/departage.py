"""Départage d'une égalité, décidé par l'organisateur pendant le tournoi."""

from dataclasses import dataclass
from enum import StrEnum


class MethodeDepartage(StrEnum):
    X = "x"
    BARRAGE = "barrage"
    EX_AEQUO = "ex_aequo"


@dataclass(slots=True)
class Departage:
    portee: str
    """Id de l'épreuve, ou de la compétition pour le classement général."""
    id_federal: str
    decision_id: str
    """Commun à tous les archers départagés ensemble."""
    total: int
    """Total au moment de la décision : si un score change ensuite, la
    décision ne s'applique plus."""
    methode: MethodeDepartage
    rang: int = 0
    """Place dans le tir de barrage (1 = vainqueur), 0 pour les autres
    méthodes."""

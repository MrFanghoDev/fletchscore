"""Suivi d'un archer pour une compétition : repas et paiement."""

from dataclasses import dataclass, field
from datetime import date


@dataclass(slots=True)
class Suivi:
    paye: bool = False
    """Fait ou pas fait : FletchScore ne connaît ni tarif ni montant."""
    repas: set[date] = field(default_factory=set)
    """Jours où l'archer prend un repas."""
    remarque: str = ""

"""Écriture CSV commune à tous les exports (référentiels et classements).

Points-virgules et UTF-8 avec marque (BOM) : ce qu'attend un tableur en
français pour séparer les colonnes et lire les accents en ouvrant le
fichier par double-clic. ``import_csv`` relit ce format.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Sequence
from typing import TextIO


def ecrire_csv(destination: str | TextIO, lignes: Iterable[Sequence[object]]) -> None:
    """Écrit les lignes (en-tête comprise) dans un chemin ou un objet texte."""
    if isinstance(destination, str):
        with open(destination, "w", encoding="utf-8-sig", newline="") as fichier:
            csv.writer(fichier, delimiter=";").writerows(lignes)
    else:
        csv.writer(destination, delimiter=";").writerows(lignes)

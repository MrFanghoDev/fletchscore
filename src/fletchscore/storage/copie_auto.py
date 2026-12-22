"""Copies de sécurité automatiques de la base.

Un seul fichier contient tout le concours : une copie est faite à chaque
lancement (donc avant toute migration), puis régulièrement tant que la base
change. Les plus anciennes sont supprimées.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("fletchscore")

NOMBRE_CONSERVE = 30
INTERVALLE_MINUTES = 10


def dossier_copies(chemin_base: str | Path) -> Path:
    return Path(chemin_base).resolve().parent / "sauvegardes"


def copier(chemin_base: str | Path) -> Path | None:
    """Copie la base (API de sauvegarde de SQLite : sûre même pendant une
    écriture). Un échec est journalisé, jamais bloquant : ne pas pouvoir
    copier ne doit pas empêcher de tenir le concours."""
    chemin_base = Path(chemin_base)
    if not chemin_base.is_file() or chemin_base.stat().st_size == 0:
        return None
    dossier = dossier_copies(chemin_base)
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S")
    cible = dossier / f"{chemin_base.stem}-{horodatage}.db"
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        source = sqlite3.connect(chemin_base)
        destination = sqlite3.connect(cible)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        for ancienne in _copies(chemin_base)[:-NOMBRE_CONSERVE]:
            ancienne.unlink()
    except (OSError, sqlite3.Error):
        logger.exception("Copie de sécurité impossible")
        return None
    return cible


def purger(chemin_base: str | Path) -> None:
    """Supprime toutes les copies -- après une demande d'effacement, elles
    contiendraient encore les données de la personne."""
    for copie in _copies(Path(chemin_base)):
        try:
            copie.unlink()
        except OSError:
            logger.exception("Copie de sécurité non supprimée : %s", copie.name)


def _copies(chemin_base: Path) -> list[Path]:
    return sorted(dossier_copies(chemin_base).glob(f"{chemin_base.stem}-*.db"))

"""Écriture d'un export, avec un message lisible si elle échoue.

Une exception levée dans un bouton Tkinter ne s'affiche nulle part pour
l'organisateur (issue #58). Module sans customtkinter, donc testable.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable

from fletchscore.gui.i18n import traduire

logger = logging.getLogger(__name__)


def nom_fichier_propose(nom: str, extension: str) -> str:
    """Nom de fichier valable partout : « Flint 1/2 » donnerait un dossier."""
    return re.sub(r'[<>:"/\\|?*]', "-", nom) + extension


def essayer_ecriture(ecrire: Callable[[], None], chemin: str, lang: str) -> str | None:
    """Appelle ``ecrire``. Renvoie ``None`` si tout va bien, sinon le
    message à afficher à l'organisateur."""
    try:
        ecrire()
    except OSError as erreur:
        logger.warning("Écriture impossible : %s", erreur)
        if isinstance(erreur, PermissionError):
            cle = "export_refuse"
        elif isinstance(erreur, FileNotFoundError):
            cle = "export_dossier_absent"
        else:
            cle = "export_impossible"
        return traduire(cle, lang, chemin=chemin, raison=erreur.strerror or str(erreur))
    return None

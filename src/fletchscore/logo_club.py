"""Logo du club : une image choisie par l'organisateur, affichée dans la
fenêtre et en haut des classements PDF."""

from __future__ import annotations

import logging

from PIL import Image

logger = logging.getLogger(__name__)

_COTE_MAX = 600
"""En pixels : une photo de 5 Mo alourdirait chaque PDF."""


def charger_logo(chemin: str) -> Image.Image | None:
    """L'image réduite, ou ``None`` sans logo ou s'il est illisible (fichier
    déplacé, par exemple) : un logo ne doit jamais bloquer le reste."""
    if not chemin:
        return None
    try:
        with Image.open(chemin) as image:
            image.thumbnail((_COTE_MAX, _COTE_MAX))
            return image.convert("RGBA")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as erreur:
        logger.warning("Logo du club illisible : %s", erreur)
        return None

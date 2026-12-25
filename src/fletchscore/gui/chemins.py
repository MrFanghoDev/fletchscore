"""Chemins de fichiers donnés par l'organisateur.

Module sans customtkinter, donc testable partout.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def selecteur_natif_disponible() -> bool:
    """Faux sur Android : dans Pydroid, la fenêtre de choix de fichier du
    système bloque l'application à sa deuxième ouverture."""
    return not hasattr(sys, "getandroidapilevel") and "ANDROID_ROOT" not in os.environ


def nettoyer_chemin(texte: str) -> str:
    """Retire les guillemets que Windows ajoute avec « Copier en tant que
    chemin »."""
    texte = texte.strip()
    if len(texte) >= 2 and texte[0] == texte[-1] and texte[0] in "\"'":
        texte = texte[1:-1].strip()
    return texte


def options_selecteur(champ: str, ouvrir: str, tous_les_fichiers: str) -> dict:
    """Options de ``tkinter.filedialog`` d'après ce qui est déjà saisi.

    ``ouvrir`` : motifs du fichier à lire (``"*.png *.jpg"``) ; vide pour un
    fichier à créer, dont l'extension vient alors du nom proposé."""
    propose = Path(champ) if champ else None
    extension = propose.suffix if propose and not ouvrir else ""
    motifs = ouvrir or (f"*{extension}" if extension else "")
    options: dict = {"filetypes": [(tous_les_fichiers, "*")]}
    if motifs:
        options["filetypes"].insert(0, (motifs.replace("*", ""), tuple(motifs.split())))
    if extension:
        options["defaultextension"] = extension
    if propose is not None:
        if propose.parent.is_dir():
            options["initialdir"] = str(propose.parent.resolve())
        # Un nom proposé pour un fichier à lire n'existe pas forcément.
        if not ouvrir or propose.is_file():
            options["initialfile"] = propose.name
    return options

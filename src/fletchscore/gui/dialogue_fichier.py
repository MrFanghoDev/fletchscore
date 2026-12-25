"""Fenêtre qui demande un chemin de fichier.

Le chemin peut toujours être tapé ou collé. Sur ordinateur, un bouton
« Parcourir... » ouvre en plus la fenêtre de choix du système. Il est absent
sur Android : dans Pydroid, cette fenêtre bloque l'application à sa deuxième
ouverture (voir ``gui/chemins.py``).
"""

from __future__ import annotations

from tkinter import filedialog

import customtkinter as ctk

from fletchscore.gui.chemins import (
    nettoyer_chemin,
    options_selecteur,
    selecteur_natif_disponible,
)
from fletchscore.gui.i18n import traduire


class _FenetreChemin(ctk.CTkToplevel):
    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        titre: str,
        valeur_initiale: str,
        lang: str = "fr",
        ouvrir: str = "",
    ) -> None:
        super().__init__(parent)
        self.lang = lang
        self.ouvrir = ouvrir
        self.resultat: str | None = None

        self.title(titre)
        self.geometry("480x160")
        self.transient(parent)

        ctk.CTkLabel(self, text=titre, wraplength=440).pack(padx=20, pady=(20, 10))

        self.champ = ctk.CTkEntry(self, width=440)
        self.champ.insert(0, valeur_initiale)
        self.champ.pack(padx=20, pady=10)
        self.champ.focus()

        cadre_boutons = ctk.CTkFrame(self, fg_color="transparent")
        cadre_boutons.pack(pady=10)
        if selecteur_natif_disponible():
            ctk.CTkButton(
                cadre_boutons, text=traduire("parcourir", lang), command=self._parcourir
            ).pack(side="left", padx=5)
        ctk.CTkButton(cadre_boutons, text="OK", command=self._valider).pack(side="left", padx=5)
        ctk.CTkButton(
            cadre_boutons,
            text=traduire("annuler", lang),
            fg_color="gray40",
            command=self._annuler,
        ).pack(side="left", padx=5)

        self.protocol("WM_DELETE_WINDOW", self._annuler)
        self.champ.bind("<Return>", lambda _evenement: self._valider())

        # Modal : bloque jusqu'à fermeture, comme le ferait un vrai
        # sélecteur de fichier -- grab_set() différé pour laisser la
        # fenêtre s'afficher avant de capturer le focus (sinon risque
        # d'erreur "grab failed" sur certaines plateformes).
        self.after(50, self.grab_set)
        self.wait_window(self)

    def _parcourir(self) -> None:
        demander = filedialog.askopenfilename if self.ouvrir else filedialog.asksaveasfilename
        options = options_selecteur(
            nettoyer_chemin(self.champ.get()), self.ouvrir, traduire("tous_les_fichiers", self.lang)
        )
        chemin = demander(parent=self, **options)
        if chemin:  # vide si annulé : ce qui était saisi reste
            self.champ.delete(0, "end")
            self.champ.insert(0, chemin)
        self.lift()
        self.champ.focus()

    def _valider(self) -> None:
        self.resultat = nettoyer_chemin(self.champ.get()) or None
        self.destroy()

    def _annuler(self) -> None:
        self.resultat = None
        self.destroy()


def demander_chemin(
    parent: ctk.CTkBaseClass,
    titre: str,
    valeur_initiale: str = "",
    lang: str = "fr",
    ouvrir: str = "",
) -> str | None:
    """Demande un chemin de fichier. ``None`` si annulé.

    ``ouvrir`` : motifs du fichier à lire, par exemple ``"*.png *.jpg"``.
    Vide pour un fichier à créer."""
    return _FenetreChemin(parent, titre, valeur_initiale, lang, ouvrir).resultat

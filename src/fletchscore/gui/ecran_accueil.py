"""Écran « Accueil » : résumé rapide et raccourcis de navigation.

⚠️ Non vérifié dans l'environnement de développement (pas d'affichage
disponible). Le calcul du résumé vit dans
``fletchscore.services.resumer_accueil`` (déjà testé) -- ce module ne
fait qu'afficher le résultat et déclencher la navigation.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from pathlib import Path

import customtkinter as ctk

from fletchscore import services
from fletchscore.gui.dialogue_fichier import demander_chemin
from fletchscore.gui.i18n import traduire
from fletchscore.services import libelle_epreuve

_RACCOURCIS = ("competitions", "competiteurs", "saisie", "classement", "connexions")


class EcranAccueil(ctk.CTkFrame):
    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        conn: sqlite3.Connection,
        on_naviguer: Callable[[str], None],
        lang: str = "fr",
    ) -> None:
        super().__init__(parent, fg_color="transparent")
        self.conn = conn
        self.on_naviguer = on_naviguer
        self.lang = lang

        self.grid_columnconfigure(0, weight=1)

        self._construire_bienvenue()
        self._construire_resume()
        self._construire_raccourcis()
        self._construire_logo_club()

    def _t(self, cle: str, **kwargs: object) -> str:
        return traduire(cle, self.lang, **kwargs)

    def _construire_bienvenue(self) -> None:
        ctk.CTkLabel(
            self,
            text=self._t("accueil_bienvenue"),
            font=ctk.CTkFont(size=22, weight="bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, 5))
        ctk.CTkLabel(
            self,
            text=self._t("accueil_tagline"),
            text_color="gray60",
        ).grid(row=1, column=0, sticky="w", pady=(0, 20))

    def _construire_resume(self) -> None:
        cadre = ctk.CTkFrame(self)
        cadre.grid(row=2, column=0, sticky="ew", pady=(0, 20))
        cadre.grid_columnconfigure((0, 1, 2), weight=1)

        resume = services.resumer_accueil(self.conn)

        self._construire_chiffre(cadre, 0, self._t("section_competitions"), resume.nb_competitions)
        self._construire_chiffre(cadre, 1, self._t("section_competiteurs"), resume.nb_competiteurs)
        self._construire_chiffre(cadre, 2, self._t("epreuves"), resume.nb_epreuves)

        if resume.derniere_epreuve is not None:
            competition, epreuve = resume.derniere_epreuve
            texte_activite = self._t(
                "accueil_derniere_epreuve", libelle=libelle_epreuve(competition, epreuve)
            )
        else:
            texte_activite = self._t("accueil_aucune_competition")

        ctk.CTkLabel(cadre, text=texte_activite, text_color="gray60").grid(
            row=1, column=0, columnspan=3, sticky="w", padx=15, pady=(0, 15)
        )

    def _construire_chiffre(
        self, parent: ctk.CTkBaseClass, colonne: int, libelle: str, valeur: int
    ) -> None:
        sous_cadre = ctk.CTkFrame(parent, fg_color="transparent")
        sous_cadre.grid(row=0, column=colonne, sticky="ew", padx=15, pady=(15, 5))
        ctk.CTkLabel(sous_cadre, text=str(valeur), font=ctk.CTkFont(size=28, weight="bold")).pack()
        ctk.CTkLabel(sous_cadre, text=libelle, text_color="gray60").pack()

    def _construire_raccourcis(self) -> None:
        ctk.CTkLabel(
            self, text=self._t("accueil_acces_rapide"), font=ctk.CTkFont(size=14, weight="bold")
        ).grid(row=3, column=0, sticky="w", pady=(0, 10))

        cadre = ctk.CTkFrame(self, fg_color="transparent")
        cadre.grid(row=4, column=0, sticky="ew")
        cadre.grid_columnconfigure((0, 1), weight=1)

        for index, cle in enumerate(_RACCOURCIS):
            titre = self._t(f"section_{cle}")
            description = self._t(f"accueil_raccourci_{cle}_desc")
            bouton = ctk.CTkButton(
                cadre,
                text=f"{titre}\n{description}",
                height=60,
                command=lambda c=cle: self.on_naviguer(c),
            )
            bouton.grid(
                row=index // 2,
                column=index % 2,
                sticky="ew",
                padx=(0, 10) if index % 2 == 0 else 0,
                pady=(0, 10),
            )

    # -- Logo du club ------------------------------------------------------

    def _construire_logo_club(self) -> None:
        cadre = ctk.CTkFrame(self, fg_color="transparent")
        cadre.grid(row=5, column=0, sticky="ew", pady=(10, 0))
        self.bouton_logo = ctk.CTkButton(
            cadre, width=170, fg_color="gray40", command=self._basculer_logo
        )
        self.bouton_logo.grid(row=0, column=0, padx=(0, 12))
        self.info_logo = ctk.CTkLabel(cadre, text="", wraplength=600, justify="left")
        self.info_logo.grid(row=0, column=1, sticky="w")

        logo = self.winfo_toplevel().config_gui.logo_club
        self._rafraichir_logo()
        if logo and not Path(logo).is_file():
            self._signaler_logo(self._t("logo_club_absent", chemin=logo))

    def _rafraichir_logo(self) -> None:
        present = bool(self.winfo_toplevel().config_gui.logo_club)
        self.bouton_logo.configure(
            text=self._t("logo_club_retirer" if present else "logo_club_choisir")
        )
        self.info_logo.configure(text=self._t("logo_club_aide"), text_color="gray60")

    def _signaler_logo(self, message: str) -> None:
        self.info_logo.configure(text=message, text_color="red")

    def _basculer_logo(self) -> None:
        """Choisit le logo du club, ou le retire s'il y en a déjà un."""
        fenetre = self.winfo_toplevel()
        chemin = ""
        if not fenetre.config_gui.logo_club:
            chemin = demander_chemin(
                self, self._t("logo_club_chemin"), "", self.lang, "*.png *.jpg *.jpeg"
            )
            if not chemin:
                return
        if not fenetre.changer_logo_club(chemin):
            self._signaler_logo(self._t("logo_club_invalide", chemin=chemin))
            return
        self._rafraichir_logo()

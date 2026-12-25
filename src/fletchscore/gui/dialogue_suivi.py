"""Fenêtre « Repas et paiements » d'une compétition.

Chaque case est enregistrée dès qu'elle est cochée : à l'accueil d'un concours,
personne ne pense à un bouton « Enregistrer »."""

from __future__ import annotations

import sqlite3
from datetime import date

import customtkinter as ctk

from fletchscore import services
from fletchscore.gui.dialogue_fichier import demander_chemin
from fletchscore.gui.ecriture_fichier import essayer_ecriture, nom_fichier_propose
from fletchscore.gui.i18n import traduire
from fletchscore.models import Competiteur, Competition, Suivi


class DialogueSuivi(ctk.CTkToplevel):
    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        conn: sqlite3.Connection,
        competition: Competition,
        lang: str,
        logo: str = "",
    ) -> None:
        super().__init__(parent)
        self.conn = conn
        self.competition = competition
        self.lang = lang
        self.logo = logo
        self.lignes = services.lister_suivis(conn, competition.id)
        self.jours = services.jours_de_repas(self.lignes)

        self.title(self._t("suivi_title", nom=competition.nom))
        self.geometry("820x560")
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.totaux = ctk.CTkLabel(self, text="", anchor="w", justify="left")
        self.totaux.grid(row=0, column=0, sticky="ew", padx=15, pady=(15, 5))
        self.liste = ctk.CTkScrollableFrame(self)
        self.liste.grid(row=1, column=0, sticky="nsew", padx=15)
        self.liste.grid_columnconfigure(0, weight=1)
        self.liste.grid_columnconfigure(len(self.jours) + 2, weight=1)
        self._construire_lignes()

        self.message = ctk.CTkLabel(self, text="", anchor="w", wraplength=780, justify="left")
        self.message.grid(row=2, column=0, sticky="ew", padx=15)
        boutons = ctk.CTkFrame(self, fg_color="transparent")
        boutons.grid(row=3, column=0, pady=(5, 15))
        self.bouton_pdf = ctk.CTkButton(boutons, text=self._t("suivi_pdf"), command=self._pdf)
        self.bouton_pdf.pack(side="left", padx=5)
        if not self.lignes:
            self.bouton_pdf.configure(state="disabled")
        ctk.CTkButton(boutons, text=self._t("suivi_close"), command=self._fermer).pack(
            side="left", padx=5
        )
        self.protocol("WM_DELETE_WINDOW", self._fermer)
        self._rafraichir_totaux()
        self.transient(parent)
        self.after(50, self.grab_set)

    def _t(self, cle: str, **kwargs: object) -> str:
        return traduire(cle, self.lang, **kwargs)

    def _construire_lignes(self) -> None:
        if not self.lignes:
            ctk.CTkLabel(self.liste, text=self._t("saisie_no_one_registered")).grid(row=0, column=0)
            return
        titres = [
            self._t("suivi_archer"),
            self._t("suivi_paye"),
            *(self._t("suivi_repas", jour=f"{jour:%d/%m}") for jour in self.jours),
            self._t("suivi_remarque"),
        ]
        for colonne, titre in enumerate(titres):
            ctk.CTkLabel(self.liste, text=titre, font=ctk.CTkFont(weight="bold")).grid(
                row=0, column=colonne, sticky="w", padx=6
            )
        self._champs: list[tuple[Competiteur, Suivi, ctk.CTkEntry]] = []
        for rang, (archer, _jours, suivi) in enumerate(self.lignes, start=1):
            ctk.CTkLabel(self.liste, text=f"{archer.nom} {archer.prenom}", anchor="w").grid(
                row=rang, column=0, sticky="w", padx=6, pady=2
            )
            self._case(rang, 1, suivi.paye, lambda c, a=archer, s=suivi: self._payer(a, s, c))
            for colonne, jour in enumerate(self.jours, start=2):
                self._case(
                    rang,
                    colonne,
                    jour in suivi.repas,
                    lambda c, a=archer, s=suivi, j=jour: self._repas(a, s, j, c),
                )
            champ = ctk.CTkEntry(self.liste)
            champ.insert(0, suivi.remarque)
            champ.grid(row=rang, column=len(self.jours) + 2, sticky="ew", padx=6)
            for evenement in ("<FocusOut>", "<Return>"):
                champ.bind(evenement, lambda _e: self._enregistrer_remarques())
            self._champs.append((archer, suivi, champ))

    def _case(self, rang: int, colonne: int, cochee: bool, changer) -> None:
        case = ctk.CTkCheckBox(self.liste, text="", width=24)
        if cochee:
            case.select()
        case.configure(command=lambda: changer(bool(case.get())))
        case.grid(row=rang, column=colonne, padx=6)

    def _payer(self, archer: Competiteur, suivi: Suivi, coche: bool) -> None:
        services.modifier_suivi(self.conn, self.competition.id, archer.id_federal, paye=coche)
        suivi.paye = coche
        self._rafraichir_totaux()

    def _repas(self, archer: Competiteur, suivi: Suivi, jour: date, coche: bool) -> None:
        services.modifier_suivi(
            self.conn, self.competition.id, archer.id_federal, repas={jour: coche}
        )
        (suivi.repas.add if coche else suivi.repas.discard)(jour)
        self._rafraichir_totaux()

    def _enregistrer_remarques(self) -> None:
        for archer, suivi, champ in getattr(self, "_champs", []):
            texte = champ.get().strip()
            if texte != suivi.remarque:
                services.modifier_suivi(
                    self.conn, self.competition.id, archer.id_federal, remarque=texte
                )
                suivi.remarque = texte

    def _rafraichir_totaux(self) -> None:
        payes = sum(suivi.paye for _a, _j, suivi in self.lignes)
        morceaux = [self._t("suivi_total_payes", n=payes, total=len(self.lignes))]
        morceaux += [
            self._t(
                "suivi_total_repas",
                jour=f"{jour:%d/%m}",
                n=sum(jour in suivi.repas for _a, _j, suivi in self.lignes),
            )
            for jour in self.jours
        ]
        self.totaux.configure(text="   ".join(morceaux))

    def _pdf(self) -> None:
        self._enregistrer_remarques()
        try:
            from fletchscore.io.export.pdf import exporter_liste_accueil_pdf
        except ImportError:
            self.message.configure(text=self._t("classement_pdf_unavailable"), text_color="red")
            return
        chemin = demander_chemin(
            self,
            self._t("suivi_pdf_path"),
            nom_fichier_propose(f"{self.competition.nom} - accueil", ".pdf"),
            self.lang,
        )
        if not chemin:
            return
        erreur = essayer_ecriture(
            lambda: exporter_liste_accueil_pdf(
                self.lignes,
                self.jours,
                chemin,
                services.entete_classement(self.conn, self.competition.id),
                logo=self.logo,
            ),
            chemin,
            self.lang,
        )
        self.message.configure(
            text=erreur or self._t("suivi_pdf_done", chemin=chemin),
            text_color="red" if erreur else "green",
        )

    def _fermer(self) -> None:
        self._enregistrer_remarques()
        self.destroy()

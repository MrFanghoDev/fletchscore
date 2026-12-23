"""Import et export des référentiels clubs.csv et competiteurs.csv.

Règle centrale pour l'import (voir
docs/cahier-des-charges/modele-donnees.rst §6.1) : si un code_club ou
code_style référencé n'existe pas dans son référentiel, la ligne est
REJETÉE avec un message explicite -- jamais de création automatique
silencieuse, pour éviter les doublons du type "ALFP" / "Archers Libres
FP".

Les fonctions d'export utilisent exactement le même format de colonnes
que l'import correspondant -- un fichier exporté ici se réimporte tel
quel (round-trip garanti), utile pour sauvegarder, partager avec un
autre club, ou corriger dans un tableur puis réimporter.

L'import accepte ce que produit un tableur en français : points-virgules,
encodage Windows-1252, dates JJ/MM/AAAA (fletchscore#56).

Toutes les fonctions acceptent soit un chemin de fichier (str), soit un
objet texte déjà ouvert (io.StringIO en test, un fichier uploadé...) --
ça évite de dépendre du système de fichiers réel dans les tests
unitaires.
"""

from __future__ import annotations

import csv
import io
import sqlite3
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import TextIO

from fletchscore.models import Club, Competiteur, Sexe
from fletchscore.storage import db


@dataclass(slots=True)
class ErreurImport:
    numero_ligne: int
    """Numéro de ligne dans le fichier source, en-tête comprise (la
    première ligne de données est donc la ligne 2) -- pour que le message
    corresponde à ce que l'organisateur voit s'il ouvre le fichier dans
    un tableur."""
    message: str


@dataclass(slots=True)
class RapportImport:
    lignes_traitees: int = 0
    importees: int = 0
    ignorees: int = 0
    """Lignes valides mais déjà présentes en base (ex. club déjà importé
    lors d'une session précédente) -- pas une erreur, juste un import
    idempotent."""
    erreurs: list[ErreurImport] = field(default_factory=list)

    @property
    def succes(self) -> bool:
        return not self.erreurs


def formater_rapport(rapport: RapportImport) -> str:
    """Résumé lisible d'un RapportImport, pensé pour être affiché tel
    quel à l'organisateur (GUI ou sortie CLI) -- vit ici plutôt que dans
    un module ``gui/`` pour rester testable sans customtkinter."""
    lignes = [
        f"{rapport.importees} importé(s), {rapport.ignorees} ignoré(s), "
        f"{len(rapport.erreurs)} erreur(s) sur {rapport.lignes_traitees} ligne(s)."
    ]
    for erreur in rapport.erreurs:
        lignes.append(f"  - ligne {erreur.numero_ligne} : {erreur.message}")
    return "\n".join(lignes)


class _FichierIllisible(Exception):
    """Fichier impossible à lire ; le message est destiné à l'organisateur."""


def _lire_texte(source: str | TextIO) -> str:
    """Contenu du fichier : UTF-8, sinon Windows-1252 (Excel en français)."""
    if not isinstance(source, str):
        return source.read()
    try:
        with open(source, "rb") as fichier:
            contenu = fichier.read()
    except FileNotFoundError:
        raise _FichierIllisible(f"fichier introuvable : {source}") from None
    except OSError as erreur:
        raise _FichierIllisible(
            f"impossible de lire {source} ({erreur.strerror or erreur})"
        ) from None

    # Classeur Excel/LibreOffice (archive zip) ou texte UTF-16 : Windows-1252
    # les décoderait en charabia plutôt que d'échouer.
    if not contenu.startswith(b"PK") and b"\0" not in contenu:
        for encodage in ("utf-8-sig", "cp1252"):
            try:
                return contenu.decode(encodage)
            except UnicodeDecodeError:
                continue
    raise _FichierIllisible(
        "ce n'est pas un fichier CSV lisible -- dans ton tableur, choisis "
        "« Enregistrer sous », puis le format « CSV UTF-8 »"
    )


def _lire_lignes(
    source: str | TextIO, entete: list[str], obligatoires: set[str], rapport: RapportImport
) -> list[tuple[int, dict[str, str]]]:
    """Lignes de données non vides, avec leur numéro. Si le fichier entier est
    inutilisable, note l'erreur dans le rapport et ne renvoie rien."""
    try:
        texte = _lire_texte(source)
        premiere_ligne = texte.partition("\n")[0]
        separateur = ";" if premiere_ligne.count(";") > premiere_ligne.count(",") else ","
        lecteur = csv.DictReader(
            io.StringIO(texte, newline=""), delimiter=separateur, restkey="", restval=""
        )
        lecteur.fieldnames = [nom.strip().lower() for nom in lecteur.fieldnames or []]
        # Tout est lu avant d'importer : un fichier abîmé n'est pas importé à moitié.
        lignes = list(enumerate(lecteur, start=2))
    except _FichierIllisible as erreur:
        rapport.erreurs.append(ErreurImport(1, str(erreur)))
        return []
    except csv.Error as erreur:
        rapport.erreurs.append(ErreurImport(1, f"fichier CSV abîmé ({erreur})"))
        return []

    manquantes = obligatoires - set(lecteur.fieldnames)
    if manquantes:
        rapport.erreurs.append(
            ErreurImport(
                1,
                f"Colonne(s) manquante(s) : {', '.join(sorted(manquantes))} -- "
                f"première ligne attendue : {separateur.join(entete)}",
            )
        )
        return []

    # Un tableur ajoute parfois des lignes sans contenu (";;;") en fin de fichier.
    return [
        (numero, ligne)
        for numero, ligne in lignes
        if any(valeur.strip() for colonne, valeur in ligne.items() if colonne)
    ]


def _lire_date(texte: str) -> date:
    """AAAA-MM-JJ, ou JJ/MM/AAAA comme l'écrit un tableur en français."""
    if "/" in texte:
        return datetime.strptime(texte, "%d/%m/%Y").date()
    return date.fromisoformat(texte)


def _ouvrir_ecriture(destination: str | TextIO) -> TextIO:
    if isinstance(destination, str):
        return open(destination, "w", encoding="utf-8", newline="")
    return destination


_ENTETE_CLUBS = ["code_club", "nom", "ville"]
_ENTETE_COMPETITEURS = [
    "id_federal",
    "nom",
    "prenom",
    "code_club",
    "sexe",
    "date_naissance",
    "code_style",
    "licence_valide_jusqu_au",
]

_COLONNES_CLUBS = {"code_club", "nom"}
_COLONNES_COMPETITEURS = {
    "id_federal",
    "nom",
    "prenom",
    "code_club",
    "sexe",
    "date_naissance",
    "code_style",
}


def import_clubs(conn: sqlite3.Connection, source: str | TextIO) -> RapportImport:
    """Importe clubs.csv -- colonnes attendues : code_club, nom, ville
    (ville optionnelle)."""
    rapport = RapportImport()
    codes_vus_dans_ce_fichier: set[str] = set()
    for numero_ligne, ligne in _lire_lignes(source, _ENTETE_CLUBS, _COLONNES_CLUBS, rapport):
        rapport.lignes_traitees += 1
        code_club = (ligne.get("code_club") or "").strip()
        nom = (ligne.get("nom") or "").strip()
        ville = (ligne.get("ville") or "").strip()

        if not code_club:
            rapport.erreurs.append(ErreurImport(numero_ligne, "code_club manquant ou vide"))
            continue
        if not nom:
            rapport.erreurs.append(ErreurImport(numero_ligne, "nom manquant ou vide"))
            continue
        if code_club in codes_vus_dans_ce_fichier:
            rapport.erreurs.append(
                ErreurImport(
                    numero_ligne,
                    f"code_club '{code_club}' apparaît plusieurs fois dans ce fichier",
                )
            )
            continue

        if db.get_club(conn, code_club) is not None:
            rapport.ignorees += 1
            codes_vus_dans_ce_fichier.add(code_club)
            continue

        db.insert_club(conn, Club(code_club, nom, ville))
        codes_vus_dans_ce_fichier.add(code_club)
        rapport.importees += 1

    return rapport


def import_competiteurs(conn: sqlite3.Connection, source: str | TextIO) -> RapportImport:
    """Importe competiteurs.csv -- colonnes attendues : id_federal, nom,
    prenom, code_club, sexe, date_naissance, code_style
    (licence_valide_jusqu_au optionnelle).

    code_club et code_style doivent déjà exister dans leurs référentiels
    respectifs -- une ligne qui en référence un absent est rejetée, pas
    corrigée automatiquement (voir docstring du module)."""
    rapport = RapportImport()
    ids_vus_dans_ce_fichier: set[str] = set()
    for numero_ligne, ligne in _lire_lignes(
        source, _ENTETE_COMPETITEURS, _COLONNES_COMPETITEURS, rapport
    ):
        rapport.lignes_traitees += 1
        erreur = _valider_et_inserer_competiteur(conn, ligne, numero_ligne, ids_vus_dans_ce_fichier)
        if erreur is not None:
            rapport.erreurs.append(erreur)
            continue
        rapport.importees += 1

    return rapport


def _valider_et_inserer_competiteur(
    conn: sqlite3.Connection,
    ligne: dict[str, str],
    numero_ligne: int,
    ids_vus_dans_ce_fichier: set[str],
) -> ErreurImport | None:
    id_federal = (ligne.get("id_federal") or "").strip()
    nom = (ligne.get("nom") or "").strip()
    prenom = (ligne.get("prenom") or "").strip()
    code_club = (ligne.get("code_club") or "").strip()
    sexe_brut = (ligne.get("sexe") or "").strip().upper()
    date_naissance_brute = (ligne.get("date_naissance") or "").strip()
    code_style = (ligne.get("code_style") or "").strip()
    licence_brute = (ligne.get("licence_valide_jusqu_au") or "").strip()

    if not id_federal:
        return ErreurImport(numero_ligne, "id_federal manquant ou vide")
    if not nom:
        return ErreurImport(numero_ligne, "nom manquant ou vide")
    if not prenom:
        return ErreurImport(numero_ligne, "prenom manquant ou vide")

    if id_federal in ids_vus_dans_ce_fichier:
        return ErreurImport(
            numero_ligne,
            f"id_federal '{id_federal}' apparaît plusieurs fois dans ce fichier",
        )
    if db.get_competiteur(conn, id_federal) is not None:
        return ErreurImport(
            numero_ligne,
            f"id_federal '{id_federal}' existe déjà en base -- pas de mise à "
            "jour automatique, corrige ou retire la fiche existante d'abord",
        )

    if sexe_brut not in ("F", "M"):
        return ErreurImport(numero_ligne, f"sexe invalide '{sexe_brut}' -- attendu 'F' ou 'M'")

    try:
        date_naissance = _lire_date(date_naissance_brute)
    except ValueError:
        return ErreurImport(
            numero_ligne,
            f"date_naissance invalide '{date_naissance_brute}' -- format attendu AAAA-MM-JJ ou JJ/MM/AAAA",
        )

    licence_valide_jusqu_au: date | None = None
    if licence_brute:
        try:
            licence_valide_jusqu_au = _lire_date(licence_brute)
        except ValueError:
            return ErreurImport(
                numero_ligne,
                f"licence_valide_jusqu_au invalide '{licence_brute}' -- format attendu AAAA-MM-JJ ou JJ/MM/AAAA",
            )

    if not code_club:
        return ErreurImport(numero_ligne, "code_club manquant ou vide")
    if db.get_club(conn, code_club) is None:
        return ErreurImport(
            numero_ligne,
            f"code_club '{code_club}' inconnu -- importe d'abord clubs.csv, "
            "ou vérifie l'orthographe (aucune création automatique)",
        )

    if not code_style:
        return ErreurImport(numero_ligne, "code_style manquant ou vide")
    if db.get_style(conn, code_style) is None:
        return ErreurImport(
            numero_ligne,
            f"code_style '{code_style}' inconnu -- vérifie le référentiel de "
            "styles (aucune création automatique)",
        )

    competiteur = Competiteur(
        id_federal=id_federal,
        nom=nom,
        prenom=prenom,
        code_club=code_club,
        sexe=Sexe(sexe_brut),
        date_naissance=date_naissance,
        code_style=code_style,
        licence_valide_jusqu_au=licence_valide_jusqu_au,
    )
    db.insert_competiteur(conn, competiteur)
    ids_vus_dans_ce_fichier.add(id_federal)
    return None


# ------------------------------------------------------------- Export --


def exporter_clubs_csv(clubs: list[Club], destination: str | TextIO) -> None:
    """Exporte les clubs au même format que celui attendu par
    ``import_clubs`` -- un fichier exporté ici se réimporte tel quel,
    ailleurs ou après correction dans un tableur."""
    fichier = _ouvrir_ecriture(destination)
    try:
        redacteur = csv.writer(fichier)
        redacteur.writerow(_ENTETE_CLUBS)
        for club in clubs:
            redacteur.writerow([club.code_club, club.nom, club.ville])
    finally:
        if isinstance(destination, str):
            fichier.close()


def exporter_competiteurs_csv(competiteurs: list[Competiteur], destination: str | TextIO) -> None:
    """Exporte les compétiteurs au même format que celui attendu par
    ``import_competiteurs`` -- même principe que ``exporter_clubs_csv``."""
    fichier = _ouvrir_ecriture(destination)
    try:
        redacteur = csv.writer(fichier)
        redacteur.writerow(_ENTETE_COMPETITEURS)
        for competiteur in competiteurs:
            redacteur.writerow(
                [
                    competiteur.id_federal,
                    competiteur.nom,
                    competiteur.prenom,
                    competiteur.code_club,
                    competiteur.sexe.value,
                    competiteur.date_naissance.isoformat(),
                    competiteur.code_style,
                    (
                        competiteur.licence_valide_jusqu_au.isoformat()
                        if competiteur.licence_valide_jusqu_au
                        else ""
                    ),
                ]
            )
    finally:
        if isinstance(destination, str):
            fichier.close()

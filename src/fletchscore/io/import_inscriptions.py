"""Import des inscrits depuis un classeur Excel : la feuille d'inscription du
club, ou la feuille « Inscriptions » du classeur officiel FFTL.

Les colonnes sont retrouvées par leur titre, pas par leur position : le club
peut en ajouter, en retirer ou les déplacer. Les jours viennent des colonnes
« samedi » et « dimanche », ou d'une colonne de codes : ``D R`` (dimanche, avec
repas), ``SD R2`` (les deux jours, deux repas), ``D SR`` (sans repas).

Mêmes règles que l'import CSV (voir ``import_csv.py``) : un club ou un style
inconnu n'est jamais créé, une ligne refusée n'empêche pas les autres, une
fiche déjà enregistrée n'est pas modifiée. Relancer l'import après avoir
corrigé la feuille ne crée donc pas de doublon.

Le classeur FFTL ne donne pas la date de naissance : la catégorie écrite sert
alors de division pour cette compétition. Un archer sans licence reçoit un
numéro provisoire, à remplacer dans l'écran Compétiteurs.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import BinaryIO

from openpyxl import load_workbook

from fletchscore import services
from fletchscore.io.import_csv import ErreurImport
from fletchscore.models import (
    Competiteur,
    Competition,
    DivisionAge,
    Epreuve,
    Sexe,
    StatutCompetition,
    categorie_age,
    divisions_au_choix,
    licence_provisoire,
    nouvelle_licence_provisoire,
)
from fletchscore.services import ErreurMetier
from fletchscore.storage import db

_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

_TITRES = {
    "nom": "nom",
    "prenom": "prenom",
    "sexe": "sexe",
    "datedenaissance": "naissance",
    "naissance": "naissance",
    "nlicence": "licence",
    "nodelicence": "licence",
    "ndelicence": "licence",
    "numerolicence": "licence",
    "numerodelicence": "licence",
    "licence": "licence",
    "categorie": "categorie",
    "categories": "categorie",
    "arme": "style",
    "armes": "style",
    "style": "style",
    "tir": "style",
    "club": "club",
    "clubs": "club",
    **dict.fromkeys(("payer", "paye", "paiement", "reglement"), "paye"),
    **dict.fromkeys(("jours", "jour", "code"), "code"),
    **{jour: jour for jour in _JOURS},
}
_OBLIGATOIRES = {
    "nom": "Nom",
    "prenom": "Prenom",
    "sexe": "sexe",
    "licence": "n° licence",
    "style": "ARMES",
    "club": "clubs",
}
_LIGNES_AVANT_TITRES = 20

_SEXES = {
    **dict.fromkeys(("f", "femme", "female", "feminin"), Sexe.F),
    **dict.fromkeys(("m", "h", "homme", "male", "masculin"), Sexe.M),
}
_DIVISIONS = {
    **dict.fromkeys(("cub", "cadet"), DivisionAge.CUB),
    "junior": DivisionAge.JUNIOR,
    **dict.fromkeys(("youngadult", "jeuneadulte"), DivisionAge.YOUNG_ADULT),
    **dict.fromkeys(("adult", "adulte"), DivisionAge.ADULT),
    "veteran": DivisionAge.VETERAN,
    "senior": DivisionAge.SENIOR,
}
_ABSENT = {"", "non", "n", "no", "0", "false", "faux", "absent"}
_JOURS_REPAS = {"s": "samedi", "d": "dimanche", **{jour: jour for jour in _JOURS}}
_CODE = re.compile(r"(sd|s|d|ds)\s*(?:(sr)|r([12]?))?", re.IGNORECASE)
"""Lu avec ses espaces : « D SR » (sans repas) n'est pas « DS R »."""


@dataclass(slots=True)
class RapportInscriptions:
    lignes_traitees: int = 0
    fiches_creees: int = 0
    fiches_connues: int = 0
    inscriptions: int = 0
    deja_inscrits: int = 0
    """Inscriptions déjà présentes -- normal quand on relance l'import."""
    paiements: int = 0
    repas: Counter[date] = field(default_factory=Counter)
    sans_naissance: int = 0
    licences_provisoires: list[str] = field(default_factory=list)
    jours_ignores: set[str] = field(default_factory=set)
    """Jours cochés hors des dates de la compétition."""
    clubs_inconnus: list[str] = field(default_factory=list)
    erreurs: list[ErreurImport] = field(default_factory=list)
    """Lignes refusées : rien n'a été enregistré pour elles."""
    a_verifier: list[ErreurImport] = field(default_factory=list)
    """Lignes importées, mais qui demandent un coup d'œil."""


def formater_rapport_inscriptions(rapport: RapportInscriptions) -> str:
    """Résumé affiché tel quel à l'organisateur."""
    lignes = [
        f"{rapport.lignes_traitees} archer(s) dans la feuille.",
        f"Fiches : {rapport.fiches_creees} créée(s), {rapport.fiches_connues} déjà connue(s).",
        f"Inscriptions aux épreuves : {rapport.inscriptions} ajoutée(s), "
        f"{rapport.deja_inscrits} déjà faite(s).",
    ]
    if rapport.repas or rapport.paiements:
        repas = ", ".join(f"{n} le {jour:%d/%m}" for jour, n in sorted(rapport.repas.items()))
        lignes.append(f"Repas : {repas or 'aucun'}. Paiements notés : {rapport.paiements}.")
    if rapport.sans_naissance:
        lignes.append(
            f"{rapport.sans_naissance} archer(s) sans date de naissance : classés dans la "
            "catégorie écrite dans la feuille."
        )
    for jour in sorted(rapport.jours_ignores, key=_JOURS.index):
        lignes.append(f"Le {jour} n'est pas dans les dates de cette compétition : ignoré.")
    if rapport.licences_provisoires:
        lignes += [
            "",
            "Licence à compléter dans l'écran Compétiteurs (numéro provisoire) :",
            *(f"  - {nom}" for nom in rapport.licences_provisoires),
        ]
    if rapport.clubs_inconnus:
        lignes += [
            "",
            "Clubs à ajouter dans l'écran Compétiteurs, avec ce nom ou ce code, "
            "avant de relancer l'import :",
            *(f"  - {club}" for club in rapport.clubs_inconnus),
        ]
    for titre, details in (
        (f"{len(rapport.erreurs)} ligne(s) refusée(s) :", rapport.erreurs),
        ("À vérifier :", rapport.a_verifier),
    ):
        if details:
            lignes += ["", titre]
            lignes += [
                (
                    f"  - ligne {d.numero_ligne} : {d.message}"
                    if d.numero_ligne
                    else f"  - {d.message}"
                )
                for d in details
            ]
    return "\n".join(lignes)


def importer_inscriptions(
    conn: sqlite3.Connection, competition_id: str, source: str | BinaryIO
) -> RapportInscriptions:
    """Crée les fiches manquantes et inscrit chaque archer aux épreuves des
    jours cochés dans la feuille. Lève ``ErreurMetier`` si le fichier ou la
    compétition ne permettent pas du tout l'import."""
    competition = db.get_competition(conn, competition_id)
    if competition is None:
        raise ErreurMetier("Compétition introuvable.")
    if competition.statut == StatutCompetition.CLOTUREE:
        raise ErreurMetier("Cette compétition est clôturée -- impossible d'y inscrire des archers.")
    epreuves = db.list_epreuves_by_competition(conn, competition_id)
    if not epreuves:
        raise ErreurMetier("Crée d'abord les épreuves de cette compétition, avec leur date.")

    jours, lignes = _lire_feuille(source)
    rapport = RapportInscriptions()
    if not jours:
        rapport.a_verifier.append(
            ErreurImport(0, "aucune colonne « samedi » ou « dimanche » : personne n'est inscrit")
        )
    dates: dict[str, date] = {}
    for jour in services.jours_competition(competition):
        dates.setdefault(_JOURS[jour.weekday()], jour)

    vus: set[str] = set()
    for numero, ligne in lignes:
        rapport.lignes_traitees += 1
        try:
            competiteur, cree = _fiche(conn, ligne, competition, rapport, vus)
        except ErreurMetier as erreur:
            rapport.erreurs.append(ErreurImport(numero, str(erreur)))
            continue
        vus.add(competiteur.id_federal)
        qui = f"{competiteur.prenom} {competiteur.nom}"
        rapport.fiches_creees += cree
        rapport.fiches_connues += not cree
        rapport.sans_naissance += competiteur.date_naissance is None
        if licence_provisoire(competiteur.id_federal):
            rapport.licences_provisoires.append(f"{qui} ({competiteur.id_federal})")

        remarques = []
        sans_licence = _simplifier(ligne["licence"]) in _ABSENT
        if not cree and sans_licence and not licence_provisoire(competiteur.id_federal):
            remarques.append(f"sans licence, reconnu par son nom ({competiteur.id_federal})")
        if jours:
            remarques += _inscrire(conn, competiteur, ligne, epreuves, dates, rapport)
        remarques += _appliquer_division(conn, competiteur, ligne.get("categorie"), competition)
        rapport.a_verifier += [ErreurImport(numero, f"{qui} : {r}") for r in remarques]
    return rapport


# ------------------------------------------------------- Lecture du classeur --


def _lire_feuille(source: str | BinaryIO) -> tuple[list[str], list[tuple[int, dict]]]:
    """Jours présents en colonnes, puis lignes d'archers avec leur numéro."""
    for feuille in _valeurs_des_feuilles(source):
        for index, rangee in enumerate(feuille[:_LIGNES_AVANT_TITRES]):
            colonnes = _reperer_colonnes(rangee)
            if not {"nom", "prenom"} <= set(colonnes):
                continue
            # « samedi » et « dimanche » sont sur une seconde ligne de titres,
            # sous une case « inscription ».
            if index + 1 < len(feuille):
                for cle, position in _reperer_colonnes(feuille[index + 1]).items():
                    if cle in _JOURS:
                        colonnes.setdefault(cle, position)
            suivante = feuille[index + 1] if index + 1 < len(feuille) else ()
            colonnes |= _reperer_repas(rangee, suivante)
            if "code" not in colonnes:
                position = _reperer_codes(rangee, suivante, feuille[index + 1 :])
                if position is not None:
                    colonnes["code"] = position
            manquantes = [titre for cle, titre in _OBLIGATOIRES.items() if cle not in colonnes]
            if not {"naissance", "categorie"} & set(colonnes):
                manquantes.append("date de naissance ou catégorie")
            if manquantes:
                raise ErreurMetier(f"Colonne(s) introuvable(s) : {', '.join(manquantes)}.")

            lignes = []
            for numero, valeurs in enumerate(feuille[index + 1 :], start=index + 2):
                ligne = {cle: valeurs[position] for cle, position in colonnes.items()}
                # Lignes numérotées d'avance mais vides, et seconde ligne de titres.
                if any(_texte(ligne[cle]) for cle in ("nom", "prenom", "licence")):
                    lignes.append((numero, ligne))
            avec_codes = "code" in colonnes
            return [j for j in _JOURS if j in colonnes or avec_codes], lignes
    raise ErreurMetier(
        "Ce classeur ne ressemble pas à la feuille d'inscription : "
        "aucune ligne de titres avec « Nom » et « Prenom »."
    )


def _valeurs_des_feuilles(source: str | BinaryIO) -> Iterator[list[tuple]]:
    try:
        if isinstance(source, str):
            # Ouvert ici : openpyxl refuserait un fichier selon son extension.
            with open(source, "rb") as fichier:
                classeur = load_workbook(fichier, data_only=True)
        else:
            classeur = load_workbook(source, data_only=True)
    except FileNotFoundError:
        raise ErreurMetier(f"Fichier introuvable : {source}") from None
    except OSError as erreur:
        raise ErreurMetier(
            f"Impossible de lire {source} ({erreur.strerror or erreur}). "
            "S'il est ouvert dans Excel, ferme-le."
        ) from None
    except Exception:  # openpyxl : selon ce qui est abîmé, l'exception change
        raise ErreurMetier(
            "Ce fichier n'est pas un classeur Excel lisible (.xlsx). Un ancien "
            "fichier .xls ou .ods doit d'abord être enregistré au format .xlsx."
        ) from None
    for feuille in classeur.worksheets:
        yield list(feuille.iter_rows(values_only=True))


def _reperer_colonnes(rangee: tuple) -> dict[str, int]:
    colonnes: dict[str, int] = {}
    for position, valeur in enumerate(rangee):
        cle = _TITRES.get(_simplifier(valeur))
        if cle is not None:
            colonnes.setdefault(cle, position)
    return colonnes


def _reperer_repas(rangee: tuple, suivante: tuple) -> dict[str, int]:
    """Colonnes « REPAS DIMANCHE », ou « REPAS » avec S et D juste dessous."""
    colonnes: dict[str, int] = {}
    for position, valeur in enumerate(rangee):
        titre = _simplifier(valeur)
        if not titre.startswith("repas"):
            continue
        for jour in _JOURS:
            if titre.endswith(jour):
                colonnes[f"repas {jour}"] = position
        for sous in range(position, min(position + 7, len(suivante))):
            if sous > position and _texte(rangee[sous]):
                break  # titre suivant
            jour = _JOURS_REPAS.get(_simplifier(suivante[sous]))
            if jour:
                colonnes.setdefault(f"repas {jour}", sous)
    return colonnes


def _reperer_codes(rangee: tuple, suivante: tuple, lignes: list[tuple]) -> int | None:
    """La colonne sans titre dont presque toutes les cases sont des codes."""
    for position, titre in enumerate(rangee):
        if _texte(titre) or _simplifier(suivante[position] if suivante else "") in _TITRES:
            continue
        cases = [c for ligne in lignes if (c := _texte(ligne[position]))]
        if len(cases) >= 2 and sum(bool(_CODE.fullmatch(c)) for c in cases) >= 0.8 * len(cases):
            # Des « S » et « D » seuls peuvent être un sous-titre ou une taille.
            if any(len(c) > 1 for c in cases):
                return position
    return None


# ------------------------------------------------- Interprétation des cases --


def _texte(valeur: object) -> str:
    if valeur is None:
        return ""
    if isinstance(valeur, float) and valeur.is_integer():
        valeur = int(valeur)  # une licence saisie comme un nombre
    return " ".join(str(valeur).split())


def _simplifier(valeur: object) -> str:
    """Sans accents, espaces, ponctuation ni majuscules, pour comparer."""
    sans_accents = unicodedata.normalize("NFD", _texte(valeur).lower())
    return re.sub(r"[^a-z0-9]", "", sans_accents)


def _lire_date_naissance(valeur: object) -> date:
    if isinstance(valeur, datetime):
        return valeur.date()
    if isinstance(valeur, date):
        return valeur
    texte = _texte(valeur)
    if not texte:
        raise ErreurMetier("date de naissance manquante")
    try:
        # Année sur 4 chiffres seulement : « 12/03/20 » serait ambigu.
        if m := re.fullmatch(r"(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4})", texte):
            return date(int(m[3]), int(m[2]), int(m[1]))
        return date.fromisoformat(texte)
    except ValueError:
        raise ErreurMetier(
            f"date de naissance invalide « {texte} » -- attendu JJ/MM/AAAA"
        ) from None


def _trouver_style(conn: sqlite3.Connection, valeur: object) -> str:
    texte = _texte(valeur)
    if not texte:
        raise ErreurMetier("arme manquante")
    cherches = {_simplifier(texte)}
    if m := re.fullmatch(r"(.*)\((.*)\)", texte):  # « Barebow Recurve (BB-R) »
        cherches = {_simplifier(m[1]), _simplifier(m[2])}
    trouves = {
        style.code
        for style in db.list_styles(conn)
        if cherches & {_simplifier(style.code), _simplifier(style.libelle)}
    }
    if len(trouves) != 1:
        raise ErreurMetier(f"arme inconnue « {texte} » -- écris son code, par exemple BB-R")
    return trouves.pop()


def _trouver_club(conn: sqlite3.Connection, valeur: object, rapport: RapportInscriptions) -> str:
    texte = _texte(valeur)
    cherche = _simplifier(texte)
    if not cherche:
        raise ErreurMetier("club manquant")
    clubs = db.list_clubs(conn)
    trouves = [c.code_club for c in clubs if _simplifier(c.code_club) == cherche] or [
        c.code_club for c in clubs if _simplifier(c.nom) == cherche
    ]
    if len(trouves) > 1:
        raise ErreurMetier(f"plusieurs clubs s'appellent « {texte} » -- écris le code du club")
    if not trouves:
        if cherche not in {_simplifier(club) for club in rapport.clubs_inconnus}:
            rapport.clubs_inconnus.append(texte)
        raise ErreurMetier(f"club inconnu « {texte} »")
    return trouves[0]


# ------------------------------------------------------------ Enregistrement --


def _fiche(
    conn: sqlite3.Connection,
    ligne: dict,
    competition: Competition,
    rapport: RapportInscriptions,
    vus: set[str],
) -> tuple[Competiteur, bool]:
    """La fiche de l'archer, et si elle vient d'être créée."""
    licence, nom, prenom = (_texte(ligne[cle]) for cle in ("licence", "nom", "prenom"))
    if _simplifier(licence) in _ABSENT:
        licence = ""
    for valeur, libelle in ((nom, "nom"), (prenom, "prénom")):
        if not valeur:
            raise ErreurMetier(f"{libelle} manquant")
    if licence and licence in vus:
        raise ErreurMetier(f"la licence {licence} apparaît plusieurs fois dans la feuille")

    connu = _fiche_connue(conn, licence, nom, prenom)
    if connu is not None:
        if connu.id_federal in vus:
            raise ErreurMetier(f"{prenom} {nom} apparaît plusieurs fois, sans licence")
        return connu, False

    sexe = _SEXES.get(_simplifier(ligne["sexe"]))
    if sexe is None:
        raise ErreurMetier(f"sexe invalide « {_texte(ligne['sexe'])} » -- attendu F, M ou H")
    naissance = None
    if _texte(ligne.get("naissance")):
        naissance = _lire_date_naissance(ligne["naissance"])
        if not 1900 <= naissance.year or naissance >= competition.date_debut:
            raise ErreurMetier(f"date de naissance impossible : {naissance:%d/%m/%Y}")
    elif _simplifier(ligne.get("categorie")) not in _DIVISIONS:
        raise ErreurMetier("il faut une date de naissance, ou une catégorie comme « Adulte »")
    style = _trouver_style(conn, ligne["style"])
    club = _trouver_club(conn, ligne["club"], rapport)
    if not licence:
        licence = nouvelle_licence_provisoire({c.id_federal for c in db.list_competiteurs(conn)})
    return (
        services.creer_competiteur(conn, licence, nom, prenom, club, sexe, naissance, style),
        True,
    )


def _fiche_connue(
    conn: sqlite3.Connection, licence: str, nom: str, prenom: str
) -> Competiteur | None:
    cherche = (_simplifier(nom), _simplifier(prenom))
    connu = db.get_competiteur(conn, licence) if licence else None
    if connu is not None:
        # Une licence mal recopiée inscrirait quelqu'un d'autre.
        if (_simplifier(connu.nom), _simplifier(connu.prenom)) != cherche:
            raise ErreurMetier(
                f"la licence {licence} est déjà celle de {connu.prenom} {connu.nom}, "
                f"pas de {prenom} {nom}"
            )
        return connu
    homonymes = [
        c
        for c in db.list_competiteurs(conn)
        if (_simplifier(c.nom), _simplifier(c.prenom)) == cherche
    ]
    if licence:
        # La licence manquait au premier import : elle est maintenant connue.
        provisoires = [c for c in homonymes if licence_provisoire(c.id_federal)]
        if len(provisoires) == 1:
            return services.attribuer_licence(conn, provisoires[0].id_federal, licence)
        return None
    if len(homonymes) > 1:
        raise ErreurMetier(f"plusieurs fiches au nom de {prenom} {nom} : écris sa licence")
    return homonymes[0] if homonymes else None


def _jours_et_repas(ligne: dict) -> tuple[set[str], set[str], list[str]]:
    """Jours de tir, jours avec repas, et remarques. La colonne de codes prime :
    c'est la seule à dire les deux jours dans le classeur FFTL."""
    code = _CODE.fullmatch(_texte(ligne.get("code")))
    repas = {
        jour
        for jour in _JOURS
        if _texte(ligne.get(f"repas {jour}")) != "*"
        and _simplifier(ligne.get(f"repas {jour}")) not in _ABSENT
    }
    if code is None:
        jours = {
            jour
            for jour in _JOURS
            if _simplifier(ligne.get(jour)) not in _ABSENT or _texte(ligne.get(jour)) == "*"
        }
        return jours, repas, []
    jours = {_JOURS_REPAS[lettre] for lettre in code[1].lower()}
    if code[2]:
        return jours, set(), []
    if code[3] is None:
        return jours, repas, []
    if int(code[3] or 1) == len(jours):
        return jours, set(jours), []
    return jours, set(), [f"repas à préciser (code « {_texte(ligne['code'])} »)"]


def _inscrire(
    conn: sqlite3.Connection,
    competiteur: Competiteur,
    ligne: dict,
    epreuves: list[Epreuve],
    dates: dict[str, date],
    rapport: RapportInscriptions,
) -> list[str]:
    jours, repas, remarques = _jours_et_repas(ligne)
    if not jours:
        return ["aucun jour coché, pas inscrit·e"]
    rapport.jours_ignores |= jours - set(dates)
    inscrit = False
    for jour in sorted(jours & set(dates), key=_JOURS.index):
        du_jour = [e for e in epreuves if e.date.weekday() == _JOURS.index(jour)]
        if not du_jour:
            remarques.append(f"aucune épreuve le {jour} dans cette compétition")
        for epreuve in du_jour:
            inscrit = True
            if db.get_inscription_par_competiteur_epreuve(conn, competiteur.id_federal, epreuve.id):
                rapport.deja_inscrits += 1
            else:
                services.inscrire(conn, competiteur.id_federal, epreuve.id)
                rapport.inscriptions += 1

    # Ajoute seulement : ce qui a été noté dans FletchScore n'est pas effacé.
    jours_repas = {dates[jour] for jour in repas if jour in dates}
    paye = _simplifier(ligne.get("paye")) not in _ABSENT
    if inscrit and (jours_repas or paye):
        services.modifier_suivi(
            conn,
            competition_id=epreuves[0].competition_id,
            id_federal=competiteur.id_federal,
            paye=paye or None,
            repas=dict.fromkeys(jours_repas, True),
        )
        rapport.repas.update(jours_repas)
        rapport.paiements += paye
    return remarques


def _appliquer_division(
    conn: sqlite3.Connection, competiteur: Competiteur, valeur: object, competition: Competition
) -> list[str]:
    """Compare la catégorie écrite à celle de l'âge. À partir de 55 ans, c'est
    un choix permis de l'archer : il est enregistré, si la compétition
    distingue les vétérans et que rien n'a déjà été choisi."""
    voulue = _DIVISIONS.get(_simplifier(valeur))
    if voulue is None:
        return []
    if competiteur.date_naissance is None:
        if competiteur.id_federal not in db.get_choix_divisions(conn, competition.id):
            db.definir_choix_division(conn, competition.id, competiteur.id_federal, voulue.value)
        return []
    avec_veterans = competition.categories_veteran_actives
    calculee = categorie_age(
        competiteur.date_naissance,
        competition.date_debut,
        categories_veteran_actives=avec_veterans,
    )
    if voulue == calculee:
        return []
    if voulue in divisions_au_choix(competiteur.date_naissance, competition.date_debut):
        if not avec_veterans:
            return []  # réglage de l'organisateur : tout le monde en Adulte
        _possibles, choix = services.divisions_possibles(
            conn, competiteur.id_federal, competition.id
        )
        if choix is None:
            services.choisir_division(conn, competiteur.id_federal, competition.id, voulue)
        return []
    return [
        f"catégorie « {_texte(valeur)} » impossible avec sa date de naissance "
        f"({competiteur.date_naissance:%d/%m/%Y})"
    ]

"""Export dans l'outil officiel FFTL (« Concours officiel FFTL ... .xlsm »).

On ne recrée pas ce classeur : on remplit une copie du fichier fourni par
l'organisateur. Ses macros produisent ensuite, à l'enregistrement dans
Excel, le classement, les PDF et les fichiers de cartes de score signés --
FletchScore ne fabrique jamais ces derniers lui-même.

Le XML est modifié directement plutôt qu'avec openpyxl, qui perdrait les
listes déroulantes de la feuille « Inscriptions ». Tout ce qui n'est pas
rempli ici reste à l'octet près celui de la FFTL.

Le classeur officiel n'est PAS distribué avec FletchScore : il appartient à
la FFTL, et un fichier déjà utilisé contient des données d'archers.
"""

from __future__ import annotations

import re
import zipfile
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path
from xml.dom import minidom
from xml.parsers.expat import ExpatError

MAX_PARCOURS = 4
MAX_ARCHERS = 349
"""Lignes 2 à 350 : au-delà, la feuille n'a plus de formules."""
LICENCE_MAX = 32767
"""Les macros lisent la licence dans un entier 16 bits ; au-delà (ou si elle
n'est pas un nombre), l'archer est absent des cartes de score."""

_FEUILLES = ("Inscriptions", "Saisie des scores", "Classement", "Rapport")
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

# Même ordre que la feuille « Configuration », donc que la grille du rapport.
_STYLES = {
    "BB-C": "Barebow Compound (BB-C)",
    "BB-R": "Barebow Recurve (BB-R)",
    "BH-C": "Bowhunter Compound (BH-C)",
    "BH-R": "Bowhunter Recurve (BH-R)",
    "BL": "Bowhunter Limited (BL)",
    "BU": "Bowhunter Unlimited (BU)",
    "FS-C": "Freestyle Compound (FS-C)",
    "FS-R": "Freestyle Recurve (FS-R)",
    "FU": "Freestyle Unlimited",
    "HB": "Historical Bow (HB)",
    "LB": "Longbow (LB)",
    "TR": "Traditional Recurve (TR)",
}
# Division FletchScore -> (mot de l'outil, libellé, colonne « homme » du rapport)
_DIVISIONS = {
    "cub": ("Cub", "Cadet", "L"),
    "junior": ("Junior", "Junior", "J"),
    "young_adult": ("Young Adult", "Jeune Adulte", "H"),
    "adult": ("Adult", "Adulte", "F"),
    "veteran": ("Veteran", "Vétéran", "D"),
    "senior": ("Senior", "Sénior", "D"),
}
_LIGNE_RAPPORT_PAR_BAREME = {
    "field": 11,
    "field-28": 11,
    "hunter": 12,
    "hunter-28": 12,
    "international": 20,
    "expert-field": 21,
    "expert-field-28": 21,
    "flint-indoor": 22,
    "ifaa-indoor": 23,
}


class ModeleFftlInvalide(Exception):
    """Le fichier choisi n'est pas l'outil officiel FFTL avec ses macros."""


@dataclass(slots=True)
class ArcherFftl:
    nom: str
    prenom: str
    sexe: str
    """``F`` ou ``M``."""
    division: str
    """Valeur de ``DivisionAge``."""
    style: str
    licence: str
    club: str
    scores: list[int | None]
    """Un par parcours, ``None`` sans score validé."""
    rang: int = 0

    @property
    def total(self) -> int:
        return sum(score or 0 for score in self.scores)

    @property
    def categorie(self) -> str:
        """Même code que la colonne D de « Saisie des scores »."""
        return f"{_DIVISIONS[self.division][0][0]}{self.sexe}-{self.style}"


@dataclass(slots=True)
class ConcoursFftl:
    dates: str
    club: str
    lieu: str
    parcours: list[tuple[str, str]]
    """(nom, id du barème), dans l'ordre."""
    archers: list[ArcherFftl]


def licence_utilisable(licence: str) -> bool:
    return licence.isascii() and licence.isdigit() and 0 < int(licence) <= LICENCE_MAX


def titre_parcours(nom: str) -> str:
    """Les macros mettent ce titre dans un nom de fichier : court, et sans
    caractère refusé par Windows."""
    return re.sub(r'[<>:"/\\|?*;]', "-", nom).strip()[:20].strip()


def ordonner(archers: Iterable[ArcherFftl]) -> list[ArcherFftl]:
    """Ordre alphabétique, sauf entre archers à égalité.

    Les macros ne connaissent pas les départages : à total égal, elles
    placent premier l'archer dont le numéro de ligne, comparé comme du
    TEXTE, est le plus grand. On répartit donc les ex æquo sur leurs lignes
    pour que l'outil retrouve l'ordre décidé dans FletchScore."""
    liste = sorted(archers, key=lambda a: (a.nom.upper(), a.prenom.upper(), a.licence))
    groupes: dict[tuple[str, int], list[int]] = {}
    for index, archer in enumerate(liste):
        groupes.setdefault((archer.categorie, archer.total), []).append(index)
    resultat = list(liste)
    for indices in groupes.values():
        lignes = sorted(indices, key=lambda i: str(i + 2), reverse=True)
        classes = sorted((liste[i] for i in indices), key=lambda a: a.rang)
        for index, archer in zip(lignes, classes, strict=True):
            resultat[index] = archer
    return resultat


def _numero_colonne(lettres: str) -> int:
    numero = 0
    for lettre in lettres:
        numero = numero * 26 + ord(lettre) - 64
    return numero


def _decouper(reference: str) -> tuple[str, int]:
    lettres, chiffres = re.fullmatch(r"([A-Z]+)(\d+)", reference).groups()
    return lettres, int(chiffres)


class _Feuille:
    """Accès aux cellules d'une feuille, styles et formules conservés."""

    def __init__(self, contenu: bytes) -> None:
        self.doc = minidom.parseString(contenu)
        self.donnees = self.doc.getElementsByTagName("sheetData")[0]
        self.lignes = {int(r.getAttribute("r")): r for r in self._enfants(self.donnees, "row")}
        self.cellules = {
            c.getAttribute("r"): c for r in self.lignes.values() for c in self._enfants(r, "c")
        }

    @staticmethod
    def _enfants(parent, nom: str) -> list:
        return [n for n in parent.childNodes if n.nodeName == nom]

    def style(self, reference: str) -> str:
        cellule = self.cellules.get(reference)
        return cellule.getAttribute("s") if cellule is not None else ""

    def ligne(self, numero: int):
        if numero not in self.lignes:
            ligne = self.doc.createElement("row")
            ligne.setAttribute("r", str(numero))
            suivantes = [n for n in self.lignes if n > numero]
            avant = self.lignes[min(suivantes)] if suivantes else None
            self.donnees.insertBefore(ligne, avant)
            self.lignes[numero] = ligne
        return self.lignes[numero]

    def _cellule(self, reference: str):
        if reference not in self.cellules:
            lettres, numero = _decouper(reference)
            ligne = self.ligne(numero)
            cellule = self.doc.createElement("c")
            cellule.setAttribute("r", reference)
            avant = next(
                (
                    c
                    for c in self._enfants(ligne, "c")
                    if _numero_colonne(_decouper(c.getAttribute("r"))[0]) > _numero_colonne(lettres)
                ),
                None,
            )
            ligne.insertBefore(cellule, avant)
            self.cellules[reference] = cellule
        return self.cellules[reference]

    def ecrire(
        self, reference: str, valeur: str | int | None, *, formule: bool = False, style: str = ""
    ) -> None:
        """``formule`` : garde la formule, ne met à jour que son résultat."""
        if valeur is None and not style and reference not in self.cellules:
            return
        cellule = self._cellule(reference)
        for enfant in list(cellule.childNodes):
            if not (formule and enfant.nodeName == "f"):
                cellule.removeChild(enfant)
        if cellule.hasAttribute("t"):
            cellule.removeAttribute("t")
        if style:
            cellule.setAttribute("s", style)
        if valeur is None:
            return
        parent = cellule
        balise = "v"
        if isinstance(valeur, str):
            cellule.setAttribute("t", "str" if formule else "inlineStr")
            if not formule:
                parent = cellule.appendChild(self.doc.createElement("is"))
                balise = "t"
        noeud = parent.appendChild(self.doc.createElement(balise))
        if balise == "t":
            noeud.setAttribute("xml:space", "preserve")
        noeud.appendChild(self.doc.createTextNode(str(valeur)))

    def supprimer_lignes_depuis(self, premiere: int) -> None:
        for numero in [n for n in self.lignes if n >= premiere]:
            self.donnees.removeChild(self.lignes.pop(numero))
        for reference in [r for r in self.cellules if _decouper(r)[1] >= premiere]:
            del self.cellules[reference]
        for fusion in list(self.doc.getElementsByTagName("mergeCell")):
            if _decouper(fusion.getAttribute("ref").split(":")[0])[1] >= premiere:
                fusion.parentNode.removeChild(fusion)
        self._compter_fusions()

    def fusionner(self, plage: str) -> None:
        zones = self.doc.getElementsByTagName("mergeCells")
        if zones:  # toujours là : l'entête de « Classement » est fusionné
            fusion = self.doc.createElement("mergeCell")
            fusion.setAttribute("ref", plage)
            zones[0].appendChild(fusion)
            self._compter_fusions()

    def _compter_fusions(self) -> None:
        for zone in self.doc.getElementsByTagName("mergeCells"):
            zone.setAttribute("count", str(len(self._enfants(zone, "mergeCell"))))

    def octets(self) -> bytes:
        return self.doc.toxml(encoding="UTF-8")


def _nettoyer_xml(texte: str) -> str:
    """Un caractère de contrôle rendrait le classeur illisible."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", texte)


def _chemins_feuilles(archive: zipfile.ZipFile) -> dict[str, str]:
    relations = {
        r.getAttribute("Id"): r.getAttribute("Target")
        for r in minidom.parseString(
            archive.read("xl/_rels/workbook.xml.rels")
        ).getElementsByTagName("Relationship")
    }
    chemins = {}
    for feuille in minidom.parseString(archive.read("xl/workbook.xml")).getElementsByTagName(
        "sheet"
    ):
        cible = relations[feuille.getAttributeNS(_NS_REL, "id")]
        chemins[feuille.getAttribute("name")] = (
            cible.lstrip("/") if cible.startswith("/") else f"xl/{cible}"
        )
    return chemins


def exporter_outil_fftl(
    concours: ConcoursFftl, modele: str | Path, destination: str | Path
) -> None:
    """Écrit ``destination`` (``.xlsm``) : ``modele`` rempli avec
    ``concours``. Lève ``ModeleFftlInvalide`` si ``modele`` n'est pas le bon
    fichier. ``modele`` n'est jamais modifié."""
    if not 1 <= len(concours.parcours) <= MAX_PARCOURS:
        raise ValueError(f"L'outil FFTL accepte de 1 à {MAX_PARCOURS} parcours.")
    if len(concours.archers) > MAX_ARCHERS:
        raise ValueError(f"L'outil FFTL accepte au plus {MAX_ARCHERS} archers.")
    archers = [
        replace(
            a,
            nom=_nettoyer_xml(a.nom),
            prenom=_nettoyer_xml(a.prenom),
            club=_nettoyer_xml(a.club),
            licence=_nettoyer_xml(a.licence),
        )
        for a in ordonner(concours.archers)
    ]
    titres = [titre_parcours(_nettoyer_xml(nom)) for nom, _ in concours.parcours]

    try:
        with zipfile.ZipFile(modele) as archive:
            contenus = {info: archive.read(info) for info in archive.infolist()}
            chemins = _chemins_feuilles(archive)
            if "xl/vbaProject.bin" not in archive.namelist() or any(
                nom not in chemins for nom in _FEUILLES
            ):
                raise ModeleFftlInvalide
            feuilles = {nom: _Feuille(archive.read(chemins[nom])) for nom in _FEUILLES}
    except (zipfile.BadZipFile, KeyError, IndexError, ExpatError) as erreur:
        raise ModeleFftlInvalide from erreur

    _remplir_inscriptions(feuilles["Inscriptions"], archers)
    _remplir_scores(feuilles["Saisie des scores"], archers, titres)
    _remplir_classement(feuilles["Classement"], concours, archers, titres)
    _remplir_rapport(feuilles["Rapport"], concours, archers)
    nouvelles = {chemins[nom]: feuille.octets() for nom, feuille in feuilles.items()}
    _oublier_textes_inutilises(contenus, nouvelles)

    # Tout est prêt en mémoire avant d'ouvrir la destination : un modèle
    # refusé n'efface pas un fichier existant, même si c'est lui-même.
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as sortie:
        for info, contenu in contenus.items():
            if info.filename == "xl/calcChain.xml":
                continue  # index des formules, qu'Excel refait tout seul
            contenu = nouvelles.get(info.filename, contenu)
            if info.filename in ("[Content_Types].xml", "xl/_rels/workbook.xml.rels"):
                contenu = re.sub(
                    rb"<(?:Override|Relationship)\b[^>]*calcChain[^>]*/>", b"", contenu
                )
            elif info.filename == "xl/workbook.xml":
                contenu = re.sub(
                    rb"<calcPr\b(?![^>]*fullCalcOnLoad)", b'<calcPr fullCalcOnLoad="1"', contenu
                )
            sortie.writestr(info.filename, contenu, zipfile.ZIP_DEFLATED)


def _oublier_textes_inutilises(
    contenus: dict[zipfile.ZipInfo, bytes], nouvelles: dict[str, bytes]
) -> None:
    """Vide les textes partagés qu'aucune cellule n'utilise plus : sans ça,
    les noms des archers du concours précédent resteraient dans le fichier.
    Les entrées sont vidées, pas retirées : les cellules y font référence
    par leur position."""
    anciens = {info.filename: contenu for info, contenu in contenus.items()}
    if "xl/sharedStrings.xml" not in anciens:
        return
    utilises = set()
    for nom, contenu in (anciens | nouvelles).items():
        if nom.startswith("xl/worksheets/") and nom.endswith(".xml"):
            for cellule in minidom.parseString(contenu).getElementsByTagName("c"):
                if cellule.getAttribute("t") == "s":
                    valeur = cellule.getElementsByTagName("v")[0]
                    utilises.add(int(valeur.firstChild.data))
    doc = minidom.parseString(anciens["xl/sharedStrings.xml"])
    for index, texte in enumerate(doc.getElementsByTagName("si")):
        if index not in utilises:
            while texte.firstChild:
                texte.removeChild(texte.firstChild)
            texte.appendChild(doc.createElement("t"))
    nouvelles["xl/sharedStrings.xml"] = doc.toxml(encoding="UTF-8")


def _remplir_inscriptions(feuille: _Feuille, archers: list[ArcherFftl]) -> None:
    # Le modèle peut avoir déjà servi : tout vider, colonnes libres comprises
    # (paiements, repas...), sauf la formule du dossard en colonne A.
    for reference in list(feuille.cellules):
        lettres, numero = _decouper(reference)
        if numero >= 2:
            if lettres == "A":
                feuille.ecrire(reference, "", formule=True)
            else:
                feuille.ecrire(reference, None)
    for numero, archer in enumerate(archers, start=2):
        feuille.ecrire(f"A{numero}", numero - 1, formule=True)
        licence = int(archer.licence) if licence_utilisable(archer.licence) else archer.licence
        valeurs = (
            archer.nom,
            archer.prenom,
            "Female" if archer.sexe == "F" else "Male",
            _DIVISIONS[archer.division][0],
            archer.style,
            licence,
            archer.club,
        )
        for lettre, valeur in zip("BCDEFGH", valeurs, strict=True):
            feuille.ecrire(f"{lettre}{numero}", valeur)


def _remplir_scores(feuille: _Feuille, archers: list[ArcherFftl], titres: list[str]) -> None:
    for index, lettre in enumerate("EFGH"):
        feuille.ecrire(f"{lettre}1", titres[index] if index < len(titres) else None)
    for reference in list(feuille.cellules):
        lettres, numero = _decouper(reference)
        if numero >= 2:
            if lettres in "ABCDI":
                feuille.ecrire(reference, "", formule=True)
            else:
                feuille.ecrire(reference, None)
    for numero, archer in enumerate(archers, start=2):
        resultats = (numero - 1, archer.nom, archer.prenom, archer.categorie, archer.total)
        for lettre, valeur in zip("ABCDI", resultats, strict=True):
            feuille.ecrire(f"{lettre}{numero}", valeur, formule=True)
        for lettre, score in zip("EFGH", archer.scores, strict=False):
            feuille.ecrire(f"{lettre}{numero}", score)


def _remplir_classement(
    feuille: _Feuille, concours: ConcoursFftl, archers: list[ArcherFftl], titres: list[str]
) -> None:
    """Même présentation que les macros, qui referont ce classement au
    premier enregistrement : sans ça, on verrait celui du concours précédent
    en ouvrant le fichier."""
    if concours.club:
        feuille.ecrire("B2", _nettoyer_xml(concours.club))
    feuille.ecrire("B4", f"Classement du concours de Tir à l'Arc du {concours.dates}")
    feuille.ecrire("B6", _nettoyer_xml(" / ".join(nom for nom, _ in concours.parcours)))
    feuille.ecrire("B8", _nettoyer_xml(concours.lieu))
    for index, lettre in enumerate("EFGH"):
        feuille.ecrire(f"{lettre}11", titres[index] if index < len(titres) else None)

    style_titre = feuille.style("A13")
    styles = [feuille.style(f"{lettre}14") for lettre in "ABCDEFGHI"]
    feuille.supprimer_lignes_depuis(13)

    # Ordre des macros : code de catégorie décroissant, puis total décroissant.
    par_categorie: dict[str, list[tuple[int, ArcherFftl]]] = {}
    for numero, archer in enumerate(archers, start=2):
        par_categorie.setdefault(archer.categorie, []).append((numero, archer))
    ligne = 13
    for categorie in sorted(par_categorie, reverse=True):
        groupe = sorted(
            par_categorie[categorie], key=lambda e: (e[1].total, str(e[0])), reverse=True
        )
        premier = groupe[0][1]
        titre = " ".join(
            (
                "Catégorie",
                _STYLES[premier.style],
                _DIVISIONS[premier.division][1],
                "Femme" if premier.sexe == "F" else "Homme",
            )
        )
        for lettre in "ABCDEFGHI":
            feuille.ecrire(f"{lettre}{ligne}", titre if lettre == "A" else None, style=style_titre)
        feuille.fusionner(f"A{ligne}:I{ligne}")
        ligne += 1
        for rang, (_, archer) in enumerate(groupe, start=1):
            licence = int(archer.licence) if licence_utilisable(archer.licence) else archer.licence
            scores = [*archer.scores, None, None, None][:MAX_PARCOURS]
            valeurs = (
                rang,
                f"{archer.nom} {archer.prenom}".upper(),
                archer.club,
                licence,
                *scores,
                archer.total,
            )
            for lettre, valeur, style in zip("ABCDEFGHI", valeurs, styles, strict=True):
                feuille.ecrire(f"{lettre}{ligne}", valeur, style=style)
            ligne += 1


def _remplir_rapport(feuille: _Feuille, concours: ConcoursFftl, archers: list[ArcherFftl]) -> None:
    """Ne remplit que ce que FletchScore sait. Vide ce qui est propre au
    concours précédent (météo, date et nom de signature, cibles), et laisse
    ce qu'un club garde d'une fois sur l'autre (responsable, buttes, prix)."""
    feuille.ecrire("F3", concours.dates)
    if concours.club:
        feuille.ecrire("F4", _nettoyer_xml(concours.club))
    feuille.ecrire("F6", _nettoyer_xml(concours.lieu))
    for reference in ("B85", "C112", "H113"):
        feuille.ecrire(reference, None)
    for numero in range(28, 32):
        for lettre in "DEFGHIJKLM":
            feuille.ecrire(f"{lettre}{numero}", None)

    nombres = Counter(_LIGNE_RAPPORT_PAR_BAREME.get(bareme) for _, bareme in concours.parcours)
    for numero in range(11, 24):
        feuille.ecrire(f"M{numero}", nombres.get(numero))

    participants = Counter((a.style, _DIVISIONS[a.division][2], a.sexe) for a in archers)
    for numero, style in enumerate(_STYLES, start=91):
        for homme in "DFHJL":
            feuille.ecrire(f"{homme}{numero}", participants.get((style, homme, "M")))
            femme = chr(ord(homme) + 1)
            feuille.ecrire(f"{femme}{numero}", participants.get((style, homme, "F")))

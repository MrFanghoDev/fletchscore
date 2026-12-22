"""Classement par catégorie et départage au X.

Fonctions pures : reçoivent des objets déjà chargés (Competiteur, Score),
sans dépendance au stockage ni à la GUI -- voir
docs/cahier-des-charges/architecture.rst.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from fletchscore.models import (
    Bareme,
    Competiteur,
    Departage,
    DivisionAge,
    MethodeDepartage,
    Score,
    StatutScore,
)

RANG_NON_CLASSE = 0
"""Aucun score validé : l'archer figure en fin de liste, sans rang. Le
classer avec 0 point le confondrait avec un vrai zéro, et le mettrait
premier s'il est seul dans sa catégorie."""


def a_un_score_officiel(score: Score | None) -> bool:
    return score is not None and score.statut == StatutScore.VALIDE


def rang_affiche(rang: int) -> str:
    return "-" if rang == RANG_NON_CLASSE else str(rang)


def total_scores(score: Score | None) -> tuple[int, int]:
    """Total de points et nombre de X, en ne comptant QUE si le score est
    validé -- une proposition en attente ne doit jamais influencer un
    classement officiel (voir docs/cahier-des-charges/securite.rst §7.2).
    Un compétiteur sans score saisi (``None``) compte pour 0."""
    if score is None or score.statut != StatutScore.VALIDE:
        return 0, 0
    return score.total, score.nombre_x


@dataclass(slots=True)
class LigneClassement:
    competiteur: Competiteur
    code_categorie: str
    total: int
    nombre_x: int
    rang: int = 0
    """Rang au sein de sa catégorie -- calculé par
    :func:`classement_par_categorie`, pas par l'appelant. Deux
    compétiteurs à égalité totale (et à égalité de X si le barème en tient
    compte) partagent le même rang ; le rang suivant saute en conséquence
    (1, 2, 2, 4 -- convention sportive standard). ``RANG_NON_CLASSE``
    sans score validé."""
    egalite: bool = False
    """Même total qu'un autre archer de la catégorie : l'organisateur peut
    choisir comment les départager (voir services.departager)."""
    methode_departage: MethodeDepartage | None = None
    """Décision de l'organisateur appliquée ici, ``None`` si la règle par
    défaut s'applique (X si le barème en a, sinon ex æquo)."""


def classement_par_categorie(
    bareme: Bareme,
    date_reference: date,
    entrees: list[tuple[Competiteur, Score | None]],
    *,
    categories_veteran_actives: bool = False,
    divisions: dict[str, DivisionAge] | None = None,
    departages: dict[str, Departage] | None = None,
) -> dict[str, list[LigneClassement]]:
    """Construit le classement, groupé par code de catégorie combiné
    (ex. ``AMBB-R``), trié par total décroissant puis, si le barème
    utilise un départage au X (``bareme.departage_par_x``), par nombre de
    X décroissant.

    ``entrees`` associe chaque compétiteur à son score final (au plus un
    par inscription -- voir models/score.py) ou ``None`` s'il n'a pas
    encore été saisi. ``divisions`` et ``departages`` : choix des archers et
    décisions de l'organisateur, par id fédéral.
    """
    par_categorie: dict[str, list[LigneClassement]] = {}

    for competiteur, score in entrees:
        total, nombre_x = total_scores(score)
        code_categorie = competiteur.code_categorie(
            date_reference,
            categories_veteran_actives=categories_veteran_actives,
            division=(divisions or {}).get(competiteur.id_federal),
        )
        ligne = LigneClassement(
            competiteur=competiteur,
            code_categorie=code_categorie,
            total=total,
            nombre_x=nombre_x,
            rang=1 if a_un_score_officiel(score) else RANG_NON_CLASSE,
        )
        par_categorie.setdefault(code_categorie, []).append(ligne)

    for lignes in par_categorie.values():
        _classer(lignes, par_defaut_x=bareme.departage_par_x, departages=departages or {})

    return par_categorie


def podium_par_categorie(
    classement: dict[str, list[LigneClassement]], taille: int = 3
) -> dict[str, list[LigneClassement]]:
    """Extrait le podium (par défaut top 3) de chaque catégorie d'un
    classement déjà calculé.

    Filtre sur le *rang* (``ligne.rang <= taille``), pas sur la position
    dans la liste : si deux personnes sont ex-aequo au rang 1, les DEUX
    sont sur le podium, comme au rang 2 il n'y en aura donc aucune --
    cohérent avec la convention 1, 2, 2, 4 déjà utilisée pour l'attribution
    des rangs. Une catégorie avec moins de compétiteurs que ``taille``
    retourne simplement tout le monde.
    """
    return {
        categorie: [ligne for ligne in lignes if RANG_NON_CLASSE < ligne.rang <= taille]
        for categorie, lignes in classement.items()
    }


def _classer(lignes: list, *, par_defaut_x: bool, departages: dict[str, Departage]) -> None:
    """Trie ``lignes`` sur place et attribue les rangs. Les archers sans
    score officiel (déjà marqués ``RANG_NON_CLASSE``) passent en dernier."""
    classees = [ligne for ligne in lignes if ligne.rang != RANG_NON_CLASSE]
    non_classees = [ligne for ligne in lignes if ligne.rang == RANG_NON_CLASSE]

    groupes: dict[int, list] = {}
    for ligne in classees:
        groupes.setdefault(ligne.total, []).append(ligne)

    resultat: list = []
    for total in sorted(groupes, reverse=True):
        groupe = groupes[total]
        methode = _decision_applicable(groupe, departages) if len(groupe) > 1 else None

        def cle(ligne, methode=methode) -> int:
            if methode == MethodeDepartage.BARRAGE:
                return departages[ligne.competiteur.id_federal].rang
            if methode == MethodeDepartage.X or (methode is None and par_defaut_x):
                return -ligne.nombre_x
            return 0

        groupe.sort(key=cle)
        debut = len(resultat) + 1
        for position, ligne in enumerate(groupe):
            ligne.egalite = len(groupe) > 1
            ligne.methode_departage = methode
            meme_rang = position > 0 and cle(ligne) == cle(groupe[position - 1])
            ligne.rang = groupe[position - 1].rang if meme_rang else debut + position
        resultat += groupe

    lignes[:] = resultat + non_classees


def _decision_applicable(groupe: list, departages: dict[str, Departage]) -> MethodeDepartage | None:
    """La décision de l'organisateur, si elle couvre encore exactement cette
    égalité : tout le groupe, avec le même total. Un score corrigé ou un
    nouvel archer à égalité la rend caduque."""
    decisions = [departages.get(ligne.competiteur.id_federal) for ligne in groupe]
    if any(d is None or d.total != groupe[0].total for d in decisions):
        return None
    if len({d.decision_id for d in decisions}) != 1:
        return None
    return decisions[0].methode


@dataclass(slots=True)
class LigneClassementGlobal:
    competiteur: Competiteur
    code_categorie: str
    totaux_par_epreuve: dict[str, int]
    """Total de chaque épreuve, indexé par ``epreuve_id`` -- 0 si le
    compétiteur n'y était pas inscrit ou n'y a pas de score validé."""
    total_global: int
    nombre_x_global: int
    egalite: bool = False
    methode_departage: MethodeDepartage | None = None
    rang: int = 0
    """Rang au sein de sa catégorie, sur le total global uniquement --
    voir :func:`classement_global`."""

    @property
    def total(self) -> int:
        return self.total_global

    @property
    def nombre_x(self) -> int:
        return self.nombre_x_global


def classement_global(
    date_reference: date,
    epreuve_ids: list[str],
    entrees: list[tuple[Competiteur, dict[str, Score | None]]],
    *,
    categories_veteran_actives: bool = False,
    divisions: dict[str, DivisionAge] | None = None,
    departages: dict[str, Departage] | None = None,
) -> dict[str, list[LigneClassementGlobal]]:
    """Classement cumulé sur plusieurs épreuves d'une même compétition --
    un total par épreuve, plus un total global qui sert seul de critère
    de tri.

    Volontairement pas de départage au X ici : les épreuves d'une même
    compétition peuvent utiliser des barèmes différents (certains avec
    zone X, d'autres non), un critère uniforme n'aurait pas de sens
    garanti -- contrairement à :func:`classement_par_categorie`, qui
    connaît le barème d'une seule épreuve et peut s'y fier.

    ``entrees`` associe chaque compétiteur à un dict {epreuve_id: Score
    ou None} -- une entrée manquante pour une épreuve compte pour 0,
    pas une erreur (un compétiteur peut ne pas être inscrit à toutes les
    épreuves de la compétition).
    """
    par_categorie: dict[str, list[LigneClassementGlobal]] = {}

    for competiteur, scores_par_epreuve in entrees:
        totaux: dict[str, int] = {}
        total_global = 0
        nombre_x_global = 0
        for epreuve_id in epreuve_ids:
            total, nombre_x = total_scores(scores_par_epreuve.get(epreuve_id))
            totaux[epreuve_id] = total
            total_global += total
            nombre_x_global += nombre_x

        code_categorie = competiteur.code_categorie(
            date_reference,
            categories_veteran_actives=categories_veteran_actives,
            division=(divisions or {}).get(competiteur.id_federal),
        )
        ligne = LigneClassementGlobal(
            competiteur=competiteur,
            code_categorie=code_categorie,
            totaux_par_epreuve=totaux,
            total_global=total_global,
            nombre_x_global=nombre_x_global,
            rang=(
                1
                if any(a_un_score_officiel(score) for score in scores_par_epreuve.values())
                else RANG_NON_CLASSE
            ),
        )
        par_categorie.setdefault(code_categorie, []).append(ligne)

    for lignes in par_categorie.values():
        _classer(lignes, par_defaut_x=False, departages=departages or {})

    return par_categorie

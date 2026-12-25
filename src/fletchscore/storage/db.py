"""Stockage SQLite local -- source de vérité unique de FletchScore.

Un seul fichier, pas de serveur distant, pas d'écriture concurrente à
gérer (poste organisateur unique en v0.1 -- voir
docs/cahier-des-charges/architecture.rst). Les dates sont stockées en
ISO 8601 (TEXT), les listes (valeurs de zones, valeurs de flèches) en
JSON (TEXT) -- SQLite n'a pas de type liste natif.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable
from datetime import date, datetime

from fletchscore.models import (
    BAREMES_PRECONFIGURES,
    STYLES_IFAA,
    Bareme,
    Club,
    Competiteur,
    Competition,
    CompetitionTemplate,
    CompetitionTemplateEpreuve,
    DemandeRattachement,
    Departage,
    DivisionAge,
    Epreuve,
    EpreuveTemplate,
    Inscription,
    Message,
    MethodeDepartage,
    Procuration,
    Score,
    Sexe,
    StatutCompetition,
    StatutDemandeRattachement,
    StatutProcuration,
    StatutScore,
    StatutToken,
    Style,
    Suivi,
    Token,
)
from fletchscore.storage import copie_auto

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clubs (
    code_club TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    ville TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS styles (
    code TEXT PRIMARY KEY,
    libelle TEXT NOT NULL,
    libelle_en TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS competiteurs (
    id_federal TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    prenom TEXT NOT NULL,
    code_club TEXT NOT NULL REFERENCES clubs(code_club),
    sexe TEXT NOT NULL,
    date_naissance TEXT NOT NULL,
    code_style TEXT NOT NULL REFERENCES styles(code),
    licence_valide_jusqu_au TEXT
);

CREATE TABLE IF NOT EXISTS baremes (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    nb_series INTEGER NOT NULL,
    volees_par_serie INTEGER NOT NULL,
    fleches_par_volee INTEGER NOT NULL,
    valeurs_zones TEXT NOT NULL,
    departage_par_x INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS competitions (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    date_debut TEXT NOT NULL,
    date_fin TEXT NOT NULL,
    lieu TEXT NOT NULL DEFAULT '',
    statut TEXT NOT NULL DEFAULT 'ouverte',
    categories_veteran_actives INTEGER NOT NULL DEFAULT 0,
    code_club TEXT REFERENCES clubs(code_club)
);

CREATE TABLE IF NOT EXISTS epreuves (
    id TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL REFERENCES competitions(id),
    nom TEXT NOT NULL,
    date TEXT NOT NULL,
    bareme_id TEXT NOT NULL REFERENCES baremes(id)
);

CREATE TABLE IF NOT EXISTS epreuve_templates (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL,
    bareme_id TEXT NOT NULL REFERENCES baremes(id)
);

CREATE TABLE IF NOT EXISTS competition_templates (
    id TEXT PRIMARY KEY,
    nom TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS competition_template_epreuves (
    id TEXT PRIMARY KEY,
    competition_template_id TEXT NOT NULL REFERENCES competition_templates(id),
    nom TEXT NOT NULL,
    bareme_id TEXT NOT NULL REFERENCES baremes(id),
    ordre INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inscriptions (
    id TEXT PRIMARY KEY,
    id_federal TEXT NOT NULL REFERENCES competiteurs(id_federal),
    epreuve_id TEXT NOT NULL REFERENCES epreuves(id),
    UNIQUE (id_federal, epreuve_id)
);

CREATE TABLE IF NOT EXISTS scores (
    id TEXT PRIMARY KEY,
    inscription_id TEXT NOT NULL UNIQUE REFERENCES inscriptions(id),
    total INTEGER NOT NULL,
    nombre_x INTEGER NOT NULL DEFAULT 0,
    statut TEXT NOT NULL DEFAULT 'propose',
    propose_par_id_federal TEXT
);

CREATE TABLE IF NOT EXISTS procurations (
    id TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL,
    id_federal_mandataire TEXT NOT NULL,
    id_federal_mandant TEXT NOT NULL,
    statut TEXT NOT NULL DEFAULT 'en_attente',
    demandee_le TEXT
);

CREATE TABLE IF NOT EXISTS tokens (
    id_federal TEXT NOT NULL,
    competition_id TEXT NOT NULL,
    code_court TEXT NOT NULL UNIQUE,
    hash_token TEXT NOT NULL,
    statut TEXT NOT NULL DEFAULT 'emis',
    cree_le TEXT,
    expire_le TEXT,
    PRIMARY KEY (id_federal, competition_id)
);

CREATE TABLE IF NOT EXISTS demandes_rattachement (
    id TEXT PRIMARY KEY,
    id_federal TEXT NOT NULL,
    competition_id TEXT NOT NULL,
    statut TEXT NOT NULL DEFAULT 'en_attente',
    horodatage TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    competition_id TEXT NOT NULL,
    contenu TEXT NOT NULL,
    id_federal TEXT,
    envoye_le TEXT
);

CREATE TABLE IF NOT EXISTS choix_division (
    competition_id TEXT NOT NULL,
    id_federal TEXT NOT NULL,
    division TEXT NOT NULL,
    PRIMARY KEY (competition_id, id_federal)
);

CREATE TABLE IF NOT EXISTS suivi_inscriptions (
    competition_id TEXT NOT NULL,
    id_federal TEXT NOT NULL,
    paye INTEGER NOT NULL DEFAULT 0,
    repas TEXT NOT NULL DEFAULT '',
    remarque TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (competition_id, id_federal)
);

CREATE TABLE IF NOT EXISTS departages (
    portee TEXT NOT NULL,
    id_federal TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    total INTEGER NOT NULL,
    methode TEXT NOT NULL,
    rang INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (portee, id_federal)
);

CREATE TABLE IF NOT EXISTS historique_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inscription_id TEXT NOT NULL,
    le TEXT NOT NULL,
    auteur TEXT,
    ancien_total INTEGER,
    ancien_x INTEGER,
    ancien_statut TEXT,
    total INTEGER,
    nombre_x INTEGER,
    statut TEXT
);

CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);
"""


class ConnexionSure(sqlite3.Connection):
    """Annule la transaction en cours dès qu'une écriture échoue.

    Sans cela, une seule erreur (clé en double...) laissait la transaction
    ouverte : la base restait verrouillée et plus aucun archer ne pouvait
    proposer de score, jusqu'à la prochaine écriture réussie."""

    def execute(self, *args):
        try:
            return super().execute(*args)
        except sqlite3.Error:
            if self.in_transaction:
                self.rollback()
            raise


def connect(path: str) -> sqlite3.Connection:
    """Ouvre (ou crée) le fichier SQLite local et active les clés
    étrangères -- désactivées par défaut par SQLite, ce qui laisserait
    passer silencieusement une inscription vers une épreuve inexistante."""
    conn = sqlite3.connect(path, factory=ConnexionSure)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _table_existe(conn: sqlite3.Connection, nom: str) -> bool:
    ligne = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (nom,)
    ).fetchone()
    return ligne is not None


def _colonne_existe(conn: sqlite3.Connection, table: str, colonne: str) -> bool:
    lignes = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(ligne["name"] == colonne for ligne in lignes)


def _migration_0001_propose_par_id_federal(conn: sqlite3.Connection) -> None:
    """Ajoute ``scores.propose_par_id_federal`` -- absente des bases
    créées avant l'introduction de la procuration (voir
    docs/architecture.md, section sur ``Score.propose_par_id_federal``).
    ``CREATE TABLE IF NOT EXISTS`` ne suffisait pas : sur une base déjà
    existante, il ne touche jamais aux colonnes d'une table déjà créée
    -- d'où ce ticket."""
    if not _colonne_existe(conn, "scores", "propose_par_id_federal"):
        conn.execute("ALTER TABLE scores ADD COLUMN propose_par_id_federal TEXT")


def _migration_0002_competition_code_club(conn: sqlite3.Connection) -> None:
    """Ajoute ``competitions.code_club`` -- club organisateur optionnel
    (issue #48), absent des bases créées avant. Toujours NULL sur une
    base migrée (pas de club organisateur rétroactivement deviné) --
    l'organisateur peut le renseigner ensuite via "Modifier"."""
    if not _colonne_existe(conn, "competitions", "code_club"):
        conn.execute(
            "ALTER TABLE competitions ADD COLUMN code_club TEXT REFERENCES clubs(code_club)"
        )


def _migration_0003_noms_baremes_14_cibles(conn: sqlite3.Connection) -> None:
    """Field, Hunter et Expert Field existent maintenant en 14 et 28 cibles :
    précise le nom des anciens, s'il n'a pas été changé."""
    for identifiant, nom in (
        ("field", "Field Round"),
        ("hunter", "Hunter Round"),
        ("expert-field", "Expert Field Round"),
    ):
        conn.execute(
            "UPDATE baremes SET nom = ? WHERE id = ? AND nom = ?",
            (f"{nom} (14 cibles)", identifiant, nom),
        )


# Migrations séquentielles, appliquées dans l'ordre à partir de la
# version stockée en base -- pur SQL/Python, pas de dépendance externe
# (type Alembic), cohérent avec la philosophie "stdlib d'abord" du
# projet (voir CLAUDE.md). Chaque migration doit être idempotente
# (voir _migration_0001_*, qui vérifie avant d'agir) : une base déjà
# passée par une version ultérieure du code peut arriver ici avec la
# colonne déjà présente mais sans ligne schema_version (ex. créée entre
# l'ajout de la colonne dans _SCHEMA et l'introduction de ce mécanisme).
MIGRATIONS: list[tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "ajoute scores.propose_par_id_federal", _migration_0001_propose_par_id_federal),
    (2, "ajoute competitions.code_club", _migration_0002_competition_code_club),
    (3, "noms des barèmes à 14 cibles", _migration_0003_noms_baremes_14_cibles),
]
SCHEMA_VERSION_ACTUELLE = MIGRATIONS[-1][0]


def _appliquer_migrations(conn: sqlite3.Connection) -> None:
    version = conn.execute("SELECT version FROM schema_version").fetchone()["version"]
    for cible, _description, migration in MIGRATIONS:
        if version < cible:
            migration(conn)
            conn.execute("UPDATE schema_version SET version = ?", (cible,))
            version = cible
    conn.commit()


def init_schema(conn: sqlite3.Connection) -> None:
    """Crée le schéma s'il n'existe pas encore, puis applique les
    migrations en attente (voir ``MIGRATIONS``) -- idempotent, peut être
    rappelée à chaque démarrage sans risque, que la base soit neuve,
    déjà à jour, ou dans un état intermédiaire laissé par une version
    antérieure du code.

    Distingue une base neuve (aucune migration à rejouer : ``_SCHEMA``
    crée déjà tout dans son état le plus récent) d'une base préexistante
    créée avant ce mécanisme (``scores`` déjà là mais pas
    ``schema_version`` -- part de la version 0, migrations rejouées).
    Sans cette distinction, une base neuve se verrait inutilement
    rejouer des migrations déjà satisfaites par ``_SCHEMA``."""
    base_preexistante = _table_existe(conn, "scores")
    conn.executescript(_SCHEMA)
    conn.commit()

    ligne = conn.execute("SELECT version FROM schema_version").fetchone()
    if ligne is None:
        version_initiale = 0 if base_preexistante else SCHEMA_VERSION_ACTUELLE
        conn.execute("INSERT INTO schema_version (version) VALUES (?)", (version_initiale,))
        conn.commit()

    _appliquer_migrations(conn)


def seed_referentiel_styles(conn: sqlite3.Connection) -> None:
    """Insère les 12 styles IFAA s'ils n'existent pas déjà -- idempotent,
    à appeler à chaque démarrage sans risque de doublon."""
    for style in STYLES_IFAA:
        insert_style(conn, style, ignore_if_exists=True)
    conn.commit()


def seed_baremes_preconfigures(conn: sqlite3.Connection) -> None:
    """Insère les barèmes préconfigurés (Flint Indoor, IFAA Indoor) s'ils
    n'existent pas déjà -- idempotent."""
    for bareme in BAREMES_PRECONFIGURES:
        insert_bareme(conn, bareme, ignore_if_exists=True)
    conn.commit()


# ---------------------------------------------------------------- Club --


def insert_club(conn: sqlite3.Connection, club: Club) -> None:
    conn.execute(
        "INSERT INTO clubs (code_club, nom, ville) VALUES (?, ?, ?)",
        (club.code_club, club.nom, club.ville),
    )
    conn.commit()


def get_club(conn: sqlite3.Connection, code_club: str) -> Club | None:
    row = conn.execute("SELECT * FROM clubs WHERE code_club = ?", (code_club,)).fetchone()
    return Club(row["code_club"], row["nom"], row["ville"]) if row else None


def list_clubs(conn: sqlite3.Connection) -> list[Club]:
    rows = conn.execute("SELECT * FROM clubs ORDER BY nom").fetchall()
    return [Club(r["code_club"], r["nom"], r["ville"]) for r in rows]


def update_club(conn: sqlite3.Connection, club: Club) -> None:
    """``code_club`` n'est pas modifiable via cette fonction -- c'est
    l'identifiant référencé par competiteurs.code_club, le changer
    demanderait de mettre à jour toutes les fiches compétiteur qui le
    référencent. Seuls nom et ville sont corrigibles."""
    conn.execute(
        "UPDATE clubs SET nom = ?, ville = ? WHERE code_club = ?",
        (club.nom, club.ville, club.code_club),
    )
    conn.commit()


# --------------------------------------------------------------- Style --


def insert_style(conn: sqlite3.Connection, style: Style, *, ignore_if_exists: bool = False) -> None:
    sql = "INSERT OR IGNORE INTO styles" if ignore_if_exists else "INSERT INTO styles"
    conn.execute(
        f"{sql} (code, libelle, libelle_en) VALUES (?, ?, ?)",
        (style.code, style.libelle, style.libelle_en),
    )
    if not ignore_if_exists:
        conn.commit()


def get_style(conn: sqlite3.Connection, code: str) -> Style | None:
    row = conn.execute("SELECT * FROM styles WHERE code = ?", (code,)).fetchone()
    return Style(row["code"], row["libelle"], row["libelle_en"]) if row else None


def list_styles(conn: sqlite3.Connection) -> list[Style]:
    rows = conn.execute("SELECT * FROM styles ORDER BY code").fetchall()
    return [Style(r["code"], r["libelle"], r["libelle_en"]) for r in rows]


# --------------------------------------------------------- Compétiteur --


def _date_ou_vide(jour: date | None) -> str:
    """La colonne ``date_naissance`` est NOT NULL depuis l'origine : une date
    inconnue y est une chaîne vide, pour ne pas reconstruire la table."""
    return jour.isoformat() if jour else ""


def insert_competiteur(conn: sqlite3.Connection, competiteur: Competiteur) -> None:
    conn.execute(
        """INSERT INTO competiteurs
           (id_federal, nom, prenom, code_club, sexe, date_naissance,
            code_style, licence_valide_jusqu_au)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            competiteur.id_federal,
            competiteur.nom,
            competiteur.prenom,
            competiteur.code_club,
            competiteur.sexe.value,
            _date_ou_vide(competiteur.date_naissance),
            competiteur.code_style,
            (
                competiteur.licence_valide_jusqu_au.isoformat()
                if competiteur.licence_valide_jusqu_au
                else None
            ),
        ),
    )
    conn.commit()


def _row_to_competiteur(row: sqlite3.Row) -> Competiteur:
    return Competiteur(
        id_federal=row["id_federal"],
        nom=row["nom"],
        prenom=row["prenom"],
        code_club=row["code_club"],
        sexe=Sexe(row["sexe"]),
        date_naissance=(
            date.fromisoformat(row["date_naissance"]) if row["date_naissance"] else None
        ),
        code_style=row["code_style"],
        licence_valide_jusqu_au=(
            date.fromisoformat(row["licence_valide_jusqu_au"])
            if row["licence_valide_jusqu_au"]
            else None
        ),
    )


def get_competiteur(conn: sqlite3.Connection, id_federal: str) -> Competiteur | None:
    row = conn.execute("SELECT * FROM competiteurs WHERE id_federal = ?", (id_federal,)).fetchone()
    return _row_to_competiteur(row) if row else None


def list_competiteurs(conn: sqlite3.Connection) -> list[Competiteur]:
    rows = conn.execute("SELECT * FROM competiteurs ORDER BY nom, prenom").fetchall()
    return [_row_to_competiteur(r) for r in rows]


def date_derniere_activite_competiteur(conn: sqlite3.Connection, id_federal: str) -> date | None:
    """Date de l'épreuve la plus récente à laquelle ce compétiteur a été
    inscrit, toutes compétitions confondues -- ``None`` s'il n'a jamais
    été inscrit nulle part. Utilisé pour la purge RGPD par inactivité
    (issue #40) : un compétiteur jamais inscrit est déjà supprimable
    sans attendre (voir ``supprimer_competiteur``, #43), pas besoin
    d'un délai d'inactivité pour lui."""
    row = conn.execute(
        """SELECT MAX(e.date) AS derniere
           FROM inscriptions i
           JOIN epreuves e ON e.id = i.epreuve_id
           WHERE i.id_federal = ?""",
        (id_federal,),
    ).fetchone()
    return date.fromisoformat(row["derniere"]) if row and row["derniere"] else None


def update_competiteur(conn: sqlite3.Connection, competiteur: Competiteur) -> None:
    """``id_federal`` n'est pas modifiable via cette fonction -- c'est
    l'identifiant fédéral, la clé de tout le reste (inscriptions,
    tokens...). Tous les autres champs sont corrigibles."""
    conn.execute(
        """UPDATE competiteurs SET
               nom = ?, prenom = ?, code_club = ?, sexe = ?,
               date_naissance = ?, code_style = ?, licence_valide_jusqu_au = ?
           WHERE id_federal = ?""",
        (
            competiteur.nom,
            competiteur.prenom,
            competiteur.code_club,
            competiteur.sexe.value,
            _date_ou_vide(competiteur.date_naissance),
            competiteur.code_style,
            (
                competiteur.licence_valide_jusqu_au.isoformat()
                if competiteur.licence_valide_jusqu_au
                else None
            ),
            competiteur.id_federal,
        ),
    )
    conn.commit()


_COLONNES_ID_FEDERAL = (
    ("competiteurs", "id_federal"),
    ("inscriptions", "id_federal"),
    ("scores", "propose_par_id_federal"),
    ("procurations", "id_federal_mandataire"),
    ("procurations", "id_federal_mandant"),
    ("tokens", "id_federal"),
    ("demandes_rattachement", "id_federal"),
    ("messages", "id_federal"),
    ("choix_division", "id_federal"),
    ("suivi_inscriptions", "id_federal"),
    ("departages", "id_federal"),
    ("historique_scores", "auteur"),
)


def remplacer_id_federal(conn: sqlite3.Connection, ancien: str, nouveau: str) -> None:
    """Change l'identifiant partout où il sert de référence, en une seule
    transaction (voir ``services.attribuer_licence``)."""
    conn.commit()
    try:
        # Les références ne redeviennent cohérentes qu'à la fin.
        conn.execute("BEGIN")
        conn.execute("PRAGMA defer_foreign_keys = ON")
        for table, colonne in _COLONNES_ID_FEDERAL:
            conn.execute(f"UPDATE {table} SET {colonne} = ? WHERE {colonne} = ?", (nouveau, ancien))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def anonymiser_competiteur(
    conn: sqlite3.Connection, id_federal: str, nom_anonyme: str, date_naissance: date | None
) -> None:
    """Anonymise un compétiteur -- droit à l'effacement RGPD (issue #37).

    Nom/prénom remplacés par ``nom_anonyme`` (prénom vidé) ; scores et
    inscriptions volontairement conservés, pour ne pas fausser les
    classements déjà publiés (le rang d'un tiers ne doit pas se
    retrouver décalé par la suppression d'un autre compétiteur). Tokens,
    procurations (comme mandataire et comme mandant) et demandes de
    rattachement supprimés -- l'accès de ce compétiteur doit cesser,
    aucune raison de le garder après une demande d'effacement. Messages
    qui lui étaient adressés supprimés aussi (jamais les messages
    diffusés à tous, ``id_federal IS NULL``, sans lien avec lui).

    Transaction unique (tout ou rien) -- un état à moitié anonymisé
    (ex. nom effacé mais token encore valide) serait pire que l'état de
    départ."""
    try:
        conn.execute(
            """UPDATE competiteurs SET nom = ?, prenom = '', licence_valide_jusqu_au = NULL,
               date_naissance = ? WHERE id_federal = ?""",
            (nom_anonyme, _date_ou_vide(date_naissance), id_federal),
        )
        conn.execute("DELETE FROM tokens WHERE id_federal = ?", (id_federal,))
        conn.execute(
            "DELETE FROM procurations WHERE id_federal_mandataire = ? OR id_federal_mandant = ?",
            (id_federal, id_federal),
        )
        conn.execute("DELETE FROM demandes_rattachement WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM messages WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM suivi_inscriptions WHERE id_federal = ?", (id_federal,))
    except Exception:
        conn.rollback()
        raise
    conn.commit()


def supprimer_competiteur(conn: sqlite3.Connection, id_federal: str) -> None:
    """Supprime purement et simplement la fiche compétiteur -- issue
    #43, réservée à un compétiteur sans aucune inscription (vérifié en
    amont par ``services.supprimer_competiteur``, jamais ici -- cette
    fonction fait juste l'écriture). Contrairement à
    ``anonymiser_competiteur`` (#37), qui garde la ligne pour ne pas
    fausser un classement déjà publié, il n'y a ici justement aucun
    classement concerné : rien à perdre en supprimant réellement.

    Tokens, procurations (mandataire et mandant), demandes de
    rattachement et messages qui lui étaient adressés supprimés avec --
    un accès sans fiche compétiteur derrière n'a plus de sens. Même
    transaction unique (tout ou rien) que ``anonymiser_competiteur``."""
    try:
        conn.execute("DELETE FROM tokens WHERE id_federal = ?", (id_federal,))
        conn.execute(
            "DELETE FROM procurations WHERE id_federal_mandataire = ? OR id_federal_mandant = ?",
            (id_federal, id_federal),
        )
        conn.execute("DELETE FROM demandes_rattachement WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM messages WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM choix_division WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM suivi_inscriptions WHERE id_federal = ?", (id_federal,))
        conn.execute("DELETE FROM competiteurs WHERE id_federal = ?", (id_federal,))
    except Exception:
        conn.rollback()
        raise
    conn.commit()


# -------------------------------------------------------------- Barème --


def insert_bareme(
    conn: sqlite3.Connection, bareme: Bareme, *, ignore_if_exists: bool = False
) -> None:
    sql = "INSERT OR IGNORE INTO baremes" if ignore_if_exists else "INSERT INTO baremes"
    conn.execute(
        f"""{sql}
           (id, nom, nb_series, volees_par_serie, fleches_par_volee,
            valeurs_zones, departage_par_x)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            bareme.id,
            bareme.nom,
            bareme.nb_series,
            bareme.volees_par_serie,
            bareme.fleches_par_volee,
            json.dumps(bareme.valeurs_zones),
            int(bareme.departage_par_x),
        ),
    )
    if not ignore_if_exists:
        conn.commit()


def _row_to_bareme(row: sqlite3.Row) -> Bareme:
    return Bareme(
        id=row["id"],
        nom=row["nom"],
        nb_series=row["nb_series"],
        volees_par_serie=row["volees_par_serie"],
        fleches_par_volee=row["fleches_par_volee"],
        valeurs_zones=json.loads(row["valeurs_zones"]),
        departage_par_x=bool(row["departage_par_x"]),
    )


def get_bareme(conn: sqlite3.Connection, bareme_id: str) -> Bareme | None:
    row = conn.execute("SELECT * FROM baremes WHERE id = ?", (bareme_id,)).fetchone()
    return _row_to_bareme(row) if row else None


def list_baremes(conn: sqlite3.Connection) -> list[Bareme]:
    rows = conn.execute("SELECT * FROM baremes ORDER BY nom").fetchall()
    return [_row_to_bareme(r) for r in rows]


# --------------------------------------------------------- Compétition --


def insert_competition(conn: sqlite3.Connection, competition: Competition) -> None:
    conn.execute(
        """INSERT INTO competitions
           (id, nom, date_debut, date_fin, lieu, statut,
            categories_veteran_actives, code_club)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            competition.id,
            competition.nom,
            competition.date_debut.isoformat(),
            competition.date_fin.isoformat(),
            competition.lieu,
            competition.statut.value,
            int(competition.categories_veteran_actives),
            competition.code_club,
        ),
    )
    conn.commit()


def _row_to_competition(row: sqlite3.Row) -> Competition:
    return Competition(
        id=row["id"],
        nom=row["nom"],
        date_debut=date.fromisoformat(row["date_debut"]),
        date_fin=date.fromisoformat(row["date_fin"]),
        lieu=row["lieu"],
        statut=StatutCompetition(row["statut"]),
        categories_veteran_actives=bool(row["categories_veteran_actives"]),
        code_club=row["code_club"],
    )


def get_competition(conn: sqlite3.Connection, competition_id: str) -> Competition | None:
    row = conn.execute("SELECT * FROM competitions WHERE id = ?", (competition_id,)).fetchone()
    return _row_to_competition(row) if row else None


def list_competitions(conn: sqlite3.Connection) -> list[Competition]:
    """Triées par date de début décroissante -- la plus récente (ou à
    venir) en premier, la plus utile à retrouver pour un organisateur."""
    rows = conn.execute("SELECT * FROM competitions ORDER BY date_debut DESC").fetchall()
    return [_row_to_competition(r) for r in rows]


def update_competition(conn: sqlite3.Connection, competition: Competition) -> None:
    conn.execute(
        """UPDATE competitions SET
               nom = ?, date_debut = ?, date_fin = ?, lieu = ?,
               statut = ?, categories_veteran_actives = ?, code_club = ?
           WHERE id = ?""",
        (
            competition.nom,
            competition.date_debut.isoformat(),
            competition.date_fin.isoformat(),
            competition.lieu,
            competition.statut.value,
            int(competition.categories_veteran_actives),
            competition.code_club,
            competition.id,
        ),
    )
    conn.commit()


def supprimer_competition(conn: sqlite3.Connection, competition_id: str) -> None:
    """Supprime une compétition et tout ce qui en dépend sans avoir de
    score -- issue #45, réservée à une compétition sans aucun score
    (vérifié en amont par ``services.supprimer_competition`` via
    ``epreuve_a_des_scores`` sur chacune de ses épreuves, jamais ici).

    Cascade complète : épreuves, leurs inscriptions (aucune n'a de
    score si on arrive ici, même logique que ``supprimer_epreuve``), et
    l'état d'accès propre à cette compétition -- tokens, procurations,
    demandes de rattachement, messages -- sans objet une fois la
    compétition partie. Transaction unique, même pattern que les autres
    suppressions de ce lot."""
    try:
        conn.execute(
            """DELETE FROM historique_scores WHERE inscription_id IN (
                   SELECT i.id FROM inscriptions i JOIN epreuves e ON e.id = i.epreuve_id
                   WHERE e.competition_id = ?)""",
            (competition_id,),
        )
        conn.execute(
            """DELETE FROM departages WHERE portee = ?
               OR portee IN (SELECT id FROM epreuves WHERE competition_id = ?)""",
            (competition_id, competition_id),
        )
        conn.execute("DELETE FROM choix_division WHERE competition_id = ?", (competition_id,))
        conn.execute("DELETE FROM suivi_inscriptions WHERE competition_id = ?", (competition_id,))
        conn.execute(
            """DELETE FROM inscriptions
               WHERE epreuve_id IN (SELECT id FROM epreuves WHERE competition_id = ?)""",
            (competition_id,),
        )
        conn.execute("DELETE FROM epreuves WHERE competition_id = ?", (competition_id,))
        conn.execute("DELETE FROM tokens WHERE competition_id = ?", (competition_id,))
        conn.execute("DELETE FROM procurations WHERE competition_id = ?", (competition_id,))
        conn.execute(
            "DELETE FROM demandes_rattachement WHERE competition_id = ?", (competition_id,)
        )
        conn.execute("DELETE FROM messages WHERE competition_id = ?", (competition_id,))
        conn.execute("DELETE FROM competitions WHERE id = ?", (competition_id,))
    except Exception:
        conn.rollback()
        raise
    conn.commit()


# ------------------------------------------------------------- Épreuve --


def insert_epreuve(conn: sqlite3.Connection, epreuve: Epreuve) -> None:
    conn.execute(
        """INSERT INTO epreuves (id, competition_id, nom, date, bareme_id)
           VALUES (?, ?, ?, ?, ?)""",
        (
            epreuve.id,
            epreuve.competition_id,
            epreuve.nom,
            epreuve.date.isoformat(),
            epreuve.bareme_id,
        ),
    )
    conn.commit()


def get_epreuve(conn: sqlite3.Connection, epreuve_id: str) -> Epreuve | None:
    row = conn.execute("SELECT * FROM epreuves WHERE id = ?", (epreuve_id,)).fetchone()
    if not row:
        return None
    return Epreuve(
        id=row["id"],
        competition_id=row["competition_id"],
        nom=row["nom"],
        date=date.fromisoformat(row["date"]),
        bareme_id=row["bareme_id"],
    )


def list_epreuves_by_competition(conn: sqlite3.Connection, competition_id: str) -> list[Epreuve]:
    rows = conn.execute(
        "SELECT * FROM epreuves WHERE competition_id = ? ORDER BY date",
        (competition_id,),
    ).fetchall()
    return [
        Epreuve(
            id=r["id"],
            competition_id=r["competition_id"],
            nom=r["nom"],
            date=date.fromisoformat(r["date"]),
            bareme_id=r["bareme_id"],
        )
        for r in rows
    ]


def update_epreuve(conn: sqlite3.Connection, epreuve: Epreuve) -> None:
    conn.execute(
        "UPDATE epreuves SET nom = ?, date = ?, bareme_id = ? WHERE id = ?",
        (epreuve.nom, epreuve.date.isoformat(), epreuve.bareme_id, epreuve.id),
    )
    conn.commit()


def epreuve_a_des_scores(conn: sqlite3.Connection, epreuve_id: str) -> bool:
    """True si au moins un score a été saisi pour une inscription de
    cette épreuve -- utilisé pour interdire un changement de barème une
    fois la saisie commencée (le score déjà entré a été validé contre
    le score_max de l'ancien barème, pas forcément cohérent avec un
    nouveau)."""
    row = conn.execute(
        """SELECT 1 FROM scores
           WHERE inscription_id IN (
               SELECT id FROM inscriptions WHERE epreuve_id = ?
           )
           LIMIT 1""",
        (epreuve_id,),
    ).fetchone()
    return row is not None


def supprimer_epreuve(conn: sqlite3.Connection, epreuve_id: str) -> None:
    """Supprime une épreuve et ses inscriptions -- issue #44, réservée à
    une épreuve sans aucun score (vérifié en amont par
    ``services.supprimer_epreuve`` via ``epreuve_a_des_scores``, jamais
    ici). Cascade sur les inscriptions : si on arrive ici, aucune n'a de
    score, rien d'irréversible à perdre en les supprimant avec.
    Transaction unique, même pattern que ``supprimer_competiteur``."""
    try:
        conn.execute(
            """DELETE FROM historique_scores
               WHERE inscription_id IN (SELECT id FROM inscriptions WHERE epreuve_id = ?)""",
            (epreuve_id,),
        )
        conn.execute("DELETE FROM departages WHERE portee = ?", (epreuve_id,))
        conn.execute("DELETE FROM inscriptions WHERE epreuve_id = ?", (epreuve_id,))
        conn.execute("DELETE FROM epreuves WHERE id = ?", (epreuve_id,))
    except Exception:
        conn.rollback()
        raise
    conn.commit()


# ------------------------------------------------------ EpreuveTemplate --


def insert_epreuve_template(conn: sqlite3.Connection, template: EpreuveTemplate) -> None:
    conn.execute(
        "INSERT INTO epreuve_templates (id, nom, bareme_id) VALUES (?, ?, ?)",
        (template.id, template.nom, template.bareme_id),
    )
    conn.commit()


def get_epreuve_template(conn: sqlite3.Connection, template_id: str) -> EpreuveTemplate | None:
    row = conn.execute("SELECT * FROM epreuve_templates WHERE id = ?", (template_id,)).fetchone()
    if not row:
        return None
    return EpreuveTemplate(id=row["id"], nom=row["nom"], bareme_id=row["bareme_id"])


def list_epreuve_templates(conn: sqlite3.Connection) -> list[EpreuveTemplate]:
    rows = conn.execute("SELECT * FROM epreuve_templates ORDER BY nom").fetchall()
    return [EpreuveTemplate(id=r["id"], nom=r["nom"], bareme_id=r["bareme_id"]) for r in rows]


# ------------------------------------------------ Modèle de compétition --


def insert_competition_template(conn: sqlite3.Connection, template: CompetitionTemplate) -> None:
    conn.execute(
        "INSERT INTO competition_templates (id, nom) VALUES (?, ?)",
        (template.id, template.nom),
    )
    conn.commit()


def get_competition_template(
    conn: sqlite3.Connection, template_id: str
) -> CompetitionTemplate | None:
    row = conn.execute(
        "SELECT * FROM competition_templates WHERE id = ?", (template_id,)
    ).fetchone()
    if not row:
        return None
    return CompetitionTemplate(id=row["id"], nom=row["nom"])


def list_competition_templates(conn: sqlite3.Connection) -> list[CompetitionTemplate]:
    rows = conn.execute("SELECT * FROM competition_templates ORDER BY nom").fetchall()
    return [CompetitionTemplate(id=r["id"], nom=r["nom"]) for r in rows]


def insert_competition_template_epreuve(
    conn: sqlite3.Connection, epreuve_template: CompetitionTemplateEpreuve
) -> None:
    conn.execute(
        """INSERT INTO competition_template_epreuves
           (id, competition_template_id, nom, bareme_id, ordre)
           VALUES (?, ?, ?, ?, ?)""",
        (
            epreuve_template.id,
            epreuve_template.competition_template_id,
            epreuve_template.nom,
            epreuve_template.bareme_id,
            epreuve_template.ordre,
        ),
    )
    conn.commit()


def list_competition_template_epreuves(
    conn: sqlite3.Connection, competition_template_id: str
) -> list[CompetitionTemplateEpreuve]:
    rows = conn.execute(
        """SELECT * FROM competition_template_epreuves
           WHERE competition_template_id = ? ORDER BY ordre""",
        (competition_template_id,),
    ).fetchall()
    return [
        CompetitionTemplateEpreuve(
            id=r["id"],
            competition_template_id=r["competition_template_id"],
            nom=r["nom"],
            bareme_id=r["bareme_id"],
            ordre=r["ordre"],
        )
        for r in rows
    ]


# --------------------------------------------------------- Inscription --


def insert_inscription(conn: sqlite3.Connection, inscription: Inscription) -> None:
    conn.execute(
        "INSERT INTO inscriptions (id, id_federal, epreuve_id) VALUES (?, ?, ?)",
        (inscription.id, inscription.id_federal, inscription.epreuve_id),
    )
    conn.commit()


def list_inscriptions_by_epreuve(conn: sqlite3.Connection, epreuve_id: str) -> list[Inscription]:
    rows = conn.execute("SELECT * FROM inscriptions WHERE epreuve_id = ?", (epreuve_id,)).fetchall()
    return [Inscription(r["id"], r["id_federal"], r["epreuve_id"]) for r in rows]


def list_inscriptions_by_competiteur(
    conn: sqlite3.Connection, id_federal: str
) -> list[Inscription]:
    """Toutes épreuves confondues -- utilisé pour savoir si un
    compétiteur a déjà concouru (issue #43 : condition de suppression)."""
    rows = conn.execute("SELECT * FROM inscriptions WHERE id_federal = ?", (id_federal,)).fetchall()
    return [Inscription(r["id"], r["id_federal"], r["epreuve_id"]) for r in rows]


def get_inscription_par_competiteur_epreuve(
    conn: sqlite3.Connection, id_federal: str, epreuve_id: str
) -> Inscription | None:
    row = conn.execute(
        "SELECT * FROM inscriptions WHERE id_federal = ? AND epreuve_id = ?",
        (id_federal, epreuve_id),
    ).fetchone()
    return Inscription(row["id"], row["id_federal"], row["epreuve_id"]) if row else None


def get_inscription(conn: sqlite3.Connection, inscription_id: str) -> Inscription | None:
    row = conn.execute("SELECT * FROM inscriptions WHERE id = ?", (inscription_id,)).fetchone()
    return Inscription(row["id"], row["id_federal"], row["epreuve_id"]) if row else None


def supprimer_inscription(conn: sqlite3.Connection, inscription_id: str) -> None:
    """Annule une inscription sans score -- issue #46, réservée à une
    inscription sans score (vérifié en amont par
    ``services.annuler_inscription`` via ``get_score_by_inscription``,
    jamais ici). Une seule instruction -- pas de transaction dédiée
    nécessaire, contrairement aux suppressions en cascade du même lot
    (#43/#44/#45)."""
    conn.execute("DELETE FROM historique_scores WHERE inscription_id = ?", (inscription_id,))
    conn.execute("DELETE FROM inscriptions WHERE id = ?", (inscription_id,))
    conn.commit()


# --------------------------------------------------------------- Score --


def _ecrire_historique(
    conn: sqlite3.Connection, inscription_id: str, nouveau: Score | None, auteur: str | None
) -> None:
    """Garde la trace d'un changement de score, dans la même transaction que
    le changement lui-même. ``auteur`` : ``None`` pour l'organisateur, sinon
    l'id fédéral de qui a proposé."""
    ancien = get_score_by_inscription(conn, inscription_id)
    conn.execute(
        """INSERT INTO historique_scores
           (inscription_id, le, auteur, ancien_total, ancien_x, ancien_statut,
            total, nombre_x, statut)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            inscription_id,
            datetime.now().isoformat(timespec="seconds"),
            auteur,
            ancien.total if ancien else None,
            ancien.nombre_x if ancien else None,
            ancien.statut.value if ancien else None,
            nouveau.total if nouveau else None,
            nouveau.nombre_x if nouveau else None,
            nouveau.statut.value if nouveau else None,
        ),
    )


def list_historique_scores(conn: sqlite3.Connection, inscription_id: str) -> list[sqlite3.Row]:
    """Changements du score de cette inscription, du plus récent au plus
    ancien."""
    return conn.execute(
        "SELECT * FROM historique_scores WHERE inscription_id = ? ORDER BY id DESC",
        (inscription_id,),
    ).fetchall()


def upsert_score(
    conn: sqlite3.Connection, score: Score, *, refuser_si_valide: bool = False
) -> bool:
    """Insère ou remplace le score de cette inscription (au plus un par
    inscription). ``refuser_si_valide`` : ne touche pas à un score déjà
    officiel -- vérifié dans la requête elle-même, pour qu'une proposition
    arrivée au même instant qu'une saisie de l'organisateur ne l'écrase
    jamais. Retourne ``False`` si rien n'a été écrit."""
    auteur = score.propose_par_id_federal if score.statut == StatutScore.PROPOSE else None
    conn.execute("BEGIN IMMEDIATE") if not conn.in_transaction else None
    _ecrire_historique(conn, score.inscription_id, score, auteur)
    curseur = conn.execute(
        f"""INSERT INTO scores
           (id, inscription_id, total, nombre_x, statut, propose_par_id_federal)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT (inscription_id) DO UPDATE SET
               total = excluded.total,
               nombre_x = excluded.nombre_x,
               statut = excluded.statut,
               propose_par_id_federal = excluded.propose_par_id_federal
           {"WHERE scores.statut != 'valide'" if refuser_si_valide else ""}""",
        (
            score.id,
            score.inscription_id,
            score.total,
            score.nombre_x,
            score.statut.value,
            score.propose_par_id_federal,
        ),
    )
    if curseur.rowcount == 0:
        conn.rollback()
        return False
    conn.commit()
    return True


def traiter_proposition(conn: sqlite3.Connection, vue: Score, statut: StatutScore) -> bool:
    """Valide ou rejette une proposition, seulement si elle est encore
    exactement celle que l'organisateur a vue. Retourne ``False`` sinon."""
    conn.execute("BEGIN IMMEDIATE") if not conn.in_transaction else None
    traitee = Score(vue.id, vue.inscription_id, vue.total, vue.nombre_x, statut)
    _ecrire_historique(conn, vue.inscription_id, traitee, None)
    curseur = conn.execute(
        """UPDATE scores SET statut = ? WHERE inscription_id = ? AND statut = 'propose'
           AND total = ? AND nombre_x = ? AND propose_par_id_federal IS ?""",
        (statut.value, vue.inscription_id, vue.total, vue.nombre_x, vue.propose_par_id_federal),
    )
    if curseur.rowcount == 0:
        conn.rollback()
        return False
    conn.commit()
    return True


def supprimer_score(conn: sqlite3.Connection, inscription_id: str) -> None:
    """Efface le score de cette inscription ; l'historique garde sa trace."""
    _ecrire_historique(conn, inscription_id, None, None)
    conn.execute("DELETE FROM scores WHERE inscription_id = ?", (inscription_id,))
    conn.commit()


# ------------------------------------------- Choix de division, départage --


def definir_choix_division(
    conn: sqlite3.Connection, competition_id: str, id_federal: str, division: str | None
) -> None:
    if division is None:
        conn.execute(
            "DELETE FROM choix_division WHERE competition_id = ? AND id_federal = ?",
            (competition_id, id_federal),
        )
    else:
        conn.execute(
            "INSERT OR REPLACE INTO choix_division VALUES (?, ?, ?)",
            (competition_id, id_federal, division),
        )
    conn.commit()


def get_choix_divisions(conn: sqlite3.Connection, competition_id: str) -> dict[str, DivisionAge]:
    lignes = conn.execute(
        "SELECT id_federal, division FROM choix_division WHERE competition_id = ?",
        (competition_id,),
    )
    return {ligne["id_federal"]: DivisionAge(ligne["division"]) for ligne in lignes}


def _ecrire_suivi(
    conn: sqlite3.Connection, competition_id: str, id_federal: str, suivi: Suivi
) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO suivi_inscriptions VALUES (?, ?, ?, ?, ?)",
        (
            competition_id,
            id_federal,
            int(suivi.paye),
            ",".join(jour.isoformat() for jour in sorted(suivi.repas)),
            suivi.remarque,
        ),
    )


def definir_suivi(
    conn: sqlite3.Connection, competition_id: str, id_federal: str, suivi: Suivi
) -> None:
    _ecrire_suivi(conn, competition_id, id_federal, suivi)
    conn.commit()


def get_suivis(conn: sqlite3.Connection, competition_id: str) -> dict[str, Suivi]:
    lignes = conn.execute(
        "SELECT * FROM suivi_inscriptions WHERE competition_id = ?", (competition_id,)
    )
    return {
        ligne["id_federal"]: Suivi(
            paye=bool(ligne["paye"]),
            repas={date.fromisoformat(jour) for jour in ligne["repas"].split(",") if jour},
            remarque=ligne["remarque"],
        )
        for ligne in lignes
    }


def remplacer_departages(
    conn: sqlite3.Connection, portee: str, ids: list[str], departages: list[Departage]
) -> None:
    """Remplace la décision qui concerne ces archers (``departages`` vide :
    retour à la règle par défaut). Tout ou rien."""
    for id_federal in ids:
        conn.execute(
            "DELETE FROM departages WHERE portee = ? AND id_federal = ?", (portee, id_federal)
        )
    for d in departages:
        conn.execute(
            "INSERT INTO departages VALUES (?, ?, ?, ?, ?, ?)",
            (d.portee, d.id_federal, d.decision_id, d.total, d.methode.value, d.rang),
        )
    conn.commit()


def get_departages(conn: sqlite3.Connection, portee: str) -> dict[str, Departage]:
    lignes = conn.execute("SELECT * FROM departages WHERE portee = ?", (portee,))
    return {
        ligne["id_federal"]: Departage(
            portee=portee,
            id_federal=ligne["id_federal"],
            decision_id=ligne["decision_id"],
            total=ligne["total"],
            methode=MethodeDepartage(ligne["methode"]),
            rang=ligne["rang"],
        )
        for ligne in lignes
    }


def _row_to_score(row: sqlite3.Row) -> Score:
    return Score(
        id=row["id"],
        inscription_id=row["inscription_id"],
        total=row["total"],
        nombre_x=row["nombre_x"],
        statut=StatutScore(row["statut"]),
        propose_par_id_federal=row["propose_par_id_federal"],
    )


def get_score_by_inscription(conn: sqlite3.Connection, inscription_id: str) -> Score | None:
    row = conn.execute(
        "SELECT * FROM scores WHERE inscription_id = ?", (inscription_id,)
    ).fetchone()
    return _row_to_score(row) if row else None


# --------------------------------------------------------------- Token --


def insert_token(conn: sqlite3.Connection, token: Token) -> None:
    """Remplace l'accès précédent de cet archer à cette compétition (révoqué,
    expiré ou perdu) : au plus un accès par personne et par compétition."""
    conn.execute(
        """INSERT OR REPLACE INTO tokens
           (id_federal, competition_id, code_court, hash_token, statut,
            cree_le, expire_le)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            token.id_federal,
            token.competition_id,
            token.code_court,
            token.hash_token,
            token.statut.value,
            token.cree_le.isoformat() if token.cree_le else None,
            token.expire_le.isoformat() if token.expire_le else None,
        ),
    )
    conn.commit()


def _row_to_token(row: sqlite3.Row) -> Token:
    return Token(
        id_federal=row["id_federal"],
        competition_id=row["competition_id"],
        code_court=row["code_court"],
        hash_token=row["hash_token"],
        statut=StatutToken(row["statut"]),
        cree_le=datetime.fromisoformat(row["cree_le"]) if row["cree_le"] else None,
        expire_le=datetime.fromisoformat(row["expire_le"]) if row["expire_le"] else None,
    )


def get_token_by_code_court(conn: sqlite3.Connection, code_court: str) -> Token | None:
    row = conn.execute("SELECT * FROM tokens WHERE code_court = ?", (code_court,)).fetchone()
    return _row_to_token(row) if row else None


def list_tokens_by_competition(conn: sqlite3.Connection, competition_id: str) -> list[Token]:
    rows = conn.execute(
        "SELECT * FROM tokens WHERE competition_id = ? ORDER BY cree_le", (competition_id,)
    ).fetchall()
    return [_row_to_token(r) for r in rows]


def revoquer_token(conn: sqlite3.Connection, id_federal: str, competition_id: str) -> None:
    conn.execute(
        """UPDATE tokens SET statut = ?
           WHERE id_federal = ? AND competition_id = ?""",
        (StatutToken.REVOQUE.value, id_federal, competition_id),
    )
    conn.commit()


def revoquer_tokens_by_competition(conn: sqlite3.Connection, competition_id: str) -> None:
    """Révoque d'un coup tous les tokens actifs d'une compétition --
    utilisé à sa clôture (services.cloturer_competition, issue #50)."""
    conn.execute(
        """UPDATE tokens SET statut = ?
           WHERE competition_id = ? AND statut != ?""",
        (StatutToken.REVOQUE.value, competition_id, StatutToken.REVOQUE.value),
    )
    conn.commit()


# ----------------------------------------------- Demande de rattachement --


def insert_demande_rattachement(conn: sqlite3.Connection, demande: DemandeRattachement) -> None:
    conn.execute(
        """INSERT INTO demandes_rattachement
           (id, id_federal, competition_id, statut, horodatage)
           VALUES (?, ?, ?, ?, ?)""",
        (
            demande.id,
            demande.id_federal,
            demande.competition_id,
            demande.statut.value,
            demande.horodatage.isoformat() if demande.horodatage else None,
        ),
    )
    conn.commit()


def get_demande_rattachement(
    conn: sqlite3.Connection, demande_id: str
) -> DemandeRattachement | None:
    row = conn.execute("SELECT * FROM demandes_rattachement WHERE id = ?", (demande_id,)).fetchone()
    if not row:
        return None
    return DemandeRattachement(
        id=row["id"],
        id_federal=row["id_federal"],
        competition_id=row["competition_id"],
        statut=StatutDemandeRattachement(row["statut"]),
        horodatage=datetime.fromisoformat(row["horodatage"]) if row["horodatage"] else None,
    )


def list_demandes_en_attente(
    conn: sqlite3.Connection, competition_id: str
) -> list[DemandeRattachement]:
    rows = conn.execute(
        """SELECT * FROM demandes_rattachement
           WHERE competition_id = ? AND statut = ?
           ORDER BY horodatage""",
        (competition_id, StatutDemandeRattachement.EN_ATTENTE.value),
    ).fetchall()
    return [
        DemandeRattachement(
            id=r["id"],
            id_federal=r["id_federal"],
            competition_id=r["competition_id"],
            statut=StatutDemandeRattachement(r["statut"]),
            horodatage=datetime.fromisoformat(r["horodatage"]) if r["horodatage"] else None,
        )
        for r in rows
    ]


def update_statut_demande(
    conn: sqlite3.Connection, demande_id: str, statut: StatutDemandeRattachement
) -> None:
    conn.execute(
        "UPDATE demandes_rattachement SET statut = ? WHERE id = ?",
        (statut.value, demande_id),
    )
    conn.commit()


# ------------------------------------------------------------ Procuration --


def insert_procuration(conn: sqlite3.Connection, procuration: Procuration) -> None:
    conn.execute(
        """INSERT INTO procurations
           (id, competition_id, id_federal_mandataire, id_federal_mandant, statut, demandee_le)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            procuration.id,
            procuration.competition_id,
            procuration.id_federal_mandataire,
            procuration.id_federal_mandant,
            procuration.statut.value,
            procuration.demandee_le.isoformat() if procuration.demandee_le else None,
        ),
    )
    conn.commit()


def _row_to_procuration(row: sqlite3.Row) -> Procuration:
    return Procuration(
        id=row["id"],
        competition_id=row["competition_id"],
        id_federal_mandataire=row["id_federal_mandataire"],
        id_federal_mandant=row["id_federal_mandant"],
        statut=StatutProcuration(row["statut"]),
        demandee_le=datetime.fromisoformat(row["demandee_le"]) if row["demandee_le"] else None,
    )


def get_procuration(conn: sqlite3.Connection, procuration_id: str) -> Procuration | None:
    row = conn.execute("SELECT * FROM procurations WHERE id = ?", (procuration_id,)).fetchone()
    return _row_to_procuration(row) if row else None


def get_procuration_validee(
    conn: sqlite3.Connection,
    competition_id: str,
    id_federal_mandataire: str,
    id_federal_mandant: str,
) -> Procuration | None:
    row = conn.execute(
        """SELECT * FROM procurations
           WHERE competition_id = ? AND id_federal_mandataire = ?
           AND id_federal_mandant = ? AND statut = ?""",
        (
            competition_id,
            id_federal_mandataire,
            id_federal_mandant,
            StatutProcuration.VALIDEE.value,
        ),
    ).fetchone()
    return _row_to_procuration(row) if row else None


def list_procurations_en_attente(
    conn: sqlite3.Connection, competition_id: str
) -> list[Procuration]:
    rows = conn.execute(
        "SELECT * FROM procurations WHERE competition_id = ? AND statut = ?",
        (competition_id, StatutProcuration.EN_ATTENTE.value),
    ).fetchall()
    return [_row_to_procuration(r) for r in rows]


def list_procurations_validees(conn: sqlite3.Connection, competition_id: str) -> list[Procuration]:
    rows = conn.execute(
        "SELECT * FROM procurations WHERE competition_id = ? AND statut = ?",
        (competition_id, StatutProcuration.VALIDEE.value),
    ).fetchall()
    return [_row_to_procuration(r) for r in rows]


def list_procurations_by_competiteur(
    conn: sqlite3.Connection, id_federal: str
) -> list[Procuration]:
    """Toutes les procurations où ce compétiteur apparaît, comme
    mandataire ou comme mandant -- tout statut, toute compétition.
    Utilisé pour le droit d'accès RGPD (issue #38), qui porte sur
    l'ensemble des données détenues, pas une seule compétition."""
    rows = conn.execute(
        """SELECT * FROM procurations
           WHERE id_federal_mandataire = ? OR id_federal_mandant = ?""",
        (id_federal, id_federal),
    ).fetchall()
    return [_row_to_procuration(r) for r in rows]


def list_procurations_validees_par_mandataire(
    conn: sqlite3.Connection, competition_id: str, id_federal_mandataire: str
) -> list[Procuration]:
    rows = conn.execute(
        """SELECT * FROM procurations
           WHERE competition_id = ? AND id_federal_mandataire = ? AND statut = ?""",
        (competition_id, id_federal_mandataire, StatutProcuration.VALIDEE.value),
    ).fetchall()
    return [_row_to_procuration(r) for r in rows]


def update_statut_procuration(
    conn: sqlite3.Connection, procuration_id: str, statut: StatutProcuration
) -> None:
    conn.execute("UPDATE procurations SET statut = ? WHERE id = ?", (statut.value, procuration_id))
    conn.commit()


# ---------------------------------------------------------------- Message --


def insert_message(conn: sqlite3.Connection, message: Message) -> None:
    conn.execute(
        """INSERT INTO messages (id, competition_id, contenu, id_federal, envoye_le)
           VALUES (?, ?, ?, ?, ?)""",
        (
            message.id,
            message.competition_id,
            message.contenu,
            message.id_federal,
            message.envoye_le.isoformat() if message.envoye_le else None,
        ),
    )
    conn.commit()


def _row_to_message(row: sqlite3.Row) -> Message:
    return Message(
        id=row["id"],
        competition_id=row["competition_id"],
        contenu=row["contenu"],
        id_federal=row["id_federal"],
        envoye_le=datetime.fromisoformat(row["envoye_le"]) if row["envoye_le"] else None,
    )


def list_messages_for(
    conn: sqlite3.Connection, competition_id: str, id_federal: str
) -> list[Message]:
    """Messages visibles par ce compétiteur pour cette compétition --
    ceux qui lui sont adressés (``id_federal`` correspond) et ceux
    adressés à tous (``id_federal IS NULL``). Triés du plus récent au
    plus ancien."""
    rows = conn.execute(
        """SELECT * FROM messages
           WHERE competition_id = ? AND (id_federal = ? OR id_federal IS NULL)
           ORDER BY envoye_le DESC""",
        (competition_id, id_federal),
    ).fetchall()
    return [_row_to_message(r) for r in rows]


def list_messages_by_competition(conn: sqlite3.Connection, competition_id: str) -> list[Message]:
    """Tous les messages d'une compétition, tous destinataires confondus
    -- pour l'écran organisateur (historique de ce qui a été envoyé)."""
    rows = conn.execute(
        "SELECT * FROM messages WHERE competition_id = ? ORDER BY envoye_le DESC",
        (competition_id,),
    ).fetchall()
    return [_row_to_message(r) for r in rows]


# -------------------------------------- Restauration de compétition --


def importer_donnees_competition(
    conn: sqlite3.Connection,
    *,
    competition: Competition,
    epreuves: list[Epreuve],
    clubs_a_creer: list[Club],
    competiteurs_a_creer: list[Competiteur],
    baremes_a_creer: list[Bareme],
    inscriptions: list[Inscription],
    scores: list[Score],
    divisions: dict[str, str] | None = None,
    departages: list[Departage] | None = None,
    suivis: dict[str, Suivi] | None = None,
) -> None:
    """Écrit en une seule transaction tout ce qu'il faut pour restaurer
    une compétition complète (issue #7) -- voir
    ``io.sauvegarde_competition.importer_competition``, qui résout en
    amont quels clubs/compétiteurs/barèmes doivent réellement être créés
    (ceux déjà présents sur cette base sont réutilisés, jamais passés
    ici). Compétition/épreuves/inscriptions/scores toujours neufs.

    Ordre d'insertion contraint par les clés étrangères : clubs avant
    compétiteurs (``competiteurs.code_club``), barèmes avant épreuves
    (``epreuves.bareme_id``), compétition avant épreuves
    (``epreuves.competition_id``), compétiteurs+épreuves avant
    inscriptions, inscriptions avant scores. Rollback complet si un seul
    insert échoue -- une compétition à moitié restaurée serait pire
    qu'un échec net."""
    try:
        for club in clubs_a_creer:
            conn.execute(
                "INSERT INTO clubs (code_club, nom, ville) VALUES (?, ?, ?)",
                (club.code_club, club.nom, club.ville),
            )
        for bareme in baremes_a_creer:
            conn.execute(
                """INSERT INTO baremes
                   (id, nom, nb_series, volees_par_serie, fleches_par_volee,
                    valeurs_zones, departage_par_x)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    bareme.id,
                    bareme.nom,
                    bareme.nb_series,
                    bareme.volees_par_serie,
                    bareme.fleches_par_volee,
                    json.dumps(bareme.valeurs_zones),
                    int(bareme.departage_par_x),
                ),
            )
        for competiteur in competiteurs_a_creer:
            conn.execute(
                """INSERT INTO competiteurs
                   (id_federal, nom, prenom, code_club, sexe, date_naissance,
                    code_style, licence_valide_jusqu_au)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    competiteur.id_federal,
                    competiteur.nom,
                    competiteur.prenom,
                    competiteur.code_club,
                    competiteur.sexe.value,
                    _date_ou_vide(competiteur.date_naissance),
                    competiteur.code_style,
                    (
                        competiteur.licence_valide_jusqu_au.isoformat()
                        if competiteur.licence_valide_jusqu_au
                        else None
                    ),
                ),
            )
        conn.execute(
            """INSERT INTO competitions
               (id, nom, date_debut, date_fin, lieu, statut,
                categories_veteran_actives, code_club)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                competition.id,
                competition.nom,
                competition.date_debut.isoformat(),
                competition.date_fin.isoformat(),
                competition.lieu,
                competition.statut.value,
                int(competition.categories_veteran_actives),
                competition.code_club,
            ),
        )
        for epreuve in epreuves:
            conn.execute(
                """INSERT INTO epreuves (id, competition_id, nom, date, bareme_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    epreuve.id,
                    epreuve.competition_id,
                    epreuve.nom,
                    epreuve.date.isoformat(),
                    epreuve.bareme_id,
                ),
            )
        for inscription in inscriptions:
            conn.execute(
                "INSERT INTO inscriptions (id, id_federal, epreuve_id) VALUES (?, ?, ?)",
                (inscription.id, inscription.id_federal, inscription.epreuve_id),
            )
        for score in scores:
            conn.execute(
                """INSERT INTO scores
                   (id, inscription_id, total, nombre_x, statut, propose_par_id_federal)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    score.id,
                    score.inscription_id,
                    score.total,
                    score.nombre_x,
                    score.statut.value,
                    score.propose_par_id_federal,
                ),
            )
        for id_federal, division in (divisions or {}).items():
            conn.execute(
                "INSERT INTO choix_division VALUES (?, ?, ?)",
                (competition.id, id_federal, division),
            )
        for id_federal, suivi in (suivis or {}).items():
            _ecrire_suivi(conn, competition.id, id_federal, suivi)
        for d in departages or []:
            conn.execute(
                "INSERT INTO departages VALUES (?, ?, ?, ?, ?, ?)",
                (d.portee, d.id_federal, d.decision_id, d.total, d.methode.value, d.rang),
            )
    except Exception:
        conn.rollback()
        raise
    conn.commit()


# ------------------------------------------------- Ouverture complète --


def ouvrir_base(
    chemin: str = "fletchscore.db", *, copie_de_securite: bool = False
) -> sqlite3.Connection:
    """Ouvre la base locale, crée le schéma et charge les référentiels.

    Point d'entrée unique du démarrage : la GUI comme les scripts passent
    par ici plutôt que d'enchaîner connect/init_schema/seed à la main.
    Les deux ``seed_*`` sont idempotents -- les appeler à chaque
    démarrage ne duplique rien et rattrape une base créée par une version
    antérieure qui n'aurait pas encore tel barème.
    """
    if copie_de_securite:
        copie_auto.copier(chemin)  # avant toute migration
    conn = connect(chemin)
    init_schema(conn)
    seed_referentiel_styles(conn)
    seed_baremes_preconfigures(conn)
    return conn

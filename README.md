<img src="branding/logo.svg" alt="Logo FletchScore" width="96" align="right">

[![Documentation](https://img.shields.io/badge/GitHub%20Pages-Documentation-d1a13d?logo=github)](https://mrfanghodev.github.io/fletchscore/)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![Licence](https://img.shields.io/github/license/MrFanghoDev/fletchscore)](LICENSE)
[![Tests](https://github.com/MrFanghoDev/fletchscore/actions/workflows/test.yml/badge.svg?branch=master)](https://github.com/MrFanghoDev/fletchscore/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/fletchscore)](https://pypi.org/project/fletchscore/)

# FletchScore

**[Lire la documentation en ligne](https://mrfanghodev.github.io/fletchscore/)**

Application open source d'enregistrement des scores de compétitions de
tir à l'arc (FFTL / IFAA), tous formats (Indoor, Flint, Field, Hunter,
Animal...). Projet frère de [FletchTime](https://github.com/MrFanghoDev/fletchtime)
(chronométrage), né d'un usage de club (Les Aigles 77 / Archers Libres de
Fontaine le Port).

## Ce que ça fait

- Enregistrement du score final de chaque compétiteur, par épreuve
- Classements et podiums automatiques par catégorie (sexe, âge, style)
- Export Excel / PDF / CSV
- Vue compétiteur web (QR code) pour proposer un score, soumis à
  validation de l'organisateur, y compris pour un tiers (procuration)

Pour s'en servir : [guide utilisateur](https://mrfanghodev.github.io/fletchscore/guide-utilisateur/index.html).
Pour y contribuer : [guide développeur](https://mrfanghodev.github.io/fletchscore/dev-guide/index.html).

## Installation

### Sur un PC Windows ou Linux : le programme tout prêt

Rien d'autre à installer :

1. Télécharge `FletchScore-...-windows.zip` ou `FletchScore-...-linux.tar.gz`
   dans la [dernière version publiée](https://github.com/MrFanghoDev/fletchscore/releases/latest).
2. Décompresse l'archive dans un dossier à toi.
3. Lance `FletchScore.exe` (Windows) ou `./FletchScore` (Linux).

Tes données sont dans `fletchscore.db`, à côté du programme. **Pour mettre à
jour**, décompresse la nouvelle version dans un nouveau dossier, puis copie
dedans `fletchscore.db` et `config/` de l'ancien. Le détail est dans
[Installer et mettre à jour](https://mrfanghodev.github.io/fletchscore/guide-utilisateur/installation.html).

### Avec Python 3.11 ou plus, ou Pydroid 3 (Android)

```bash
pip install fletchscore
fletchscore
```

Lance toujours FletchScore depuis le même dossier : c'est là qu'il range tes
données.

### Pour contribuer, ou essayer la version de développement

Voir le [guide développeur](https://mrfanghodev.github.io/fletchscore/dev-guide/index.html)
et [CONTRIBUTING.md](CONTRIBUTING.md) (dont le travail sur Pydroid 3).

Chaque version publiée contient aussi le paquet Python (`.whl`, `.tar.gz`) et
sa documentation (`FletchScore-...-docs.tar.gz`, à décompresser puis ouvrir
`index.html`).

## Contribuer

Envie de proposer un correctif, une idée, ou juste signaler un bug ? Voir
[CONTRIBUTING.md](CONTRIBUTING.md) (français/anglais) -- processus
volontairement simple, flux classique fork/branche/Pull Request.

Merci aux membres du club qui ont testé l'outil et proposé des idées au
fil du développement -- voir [REMERCIEMENTS.md](REMERCIEMENTS.md).

Une faille de sécurité à signaler ? Voir [SECURITY.md](SECURITY.md) --
pas d'Issue publique pour ça.

## Qualité continue

Chaque push et pull request déclenche `.github/workflows/test.yml` :
formatage/lint (Black + Ruff -- corrigés et recommités automatiquement sur
un push direct, juste vérifiés sur une pull request) puis la suite de
tests complète.

En local :

```bash
pip install -e ".[dev]"
black src tests
ruff check --fix src tests
python -m unittest discover -s tests -v   # ou : python run_tests.py
```

## Publication (pour les mainteneurs)

Trois workflows GitHub Actions couvrent toute la chaîne, organisés par
type de production plutôt que par outil : `test.yml` (lint + tests),
`docs.yml` (doc Sphinx : construction, publication GitHub Pages,
archivage sur Release), `build.yml` (paquet Python + exécutables
PyInstaller).

- **TestPyPI** (essai avant publication réelle) : publication automatique
  via `.github/workflows/build.yml` (job `publish-testpypi`) à chaque push
  sur `main`/`master` qui touche au code. La version est dérivée
  automatiquement du tag git le plus proche par `setuptools_scm` (voir
  `pyproject.toml`) : sur un commit qui n'est pas exactement un tag, elle
  inclut le nombre de commits depuis ce tag (ex. `0.3.1.dev4`), donc
  jamais de conflit de version sur TestPyPI, sans bricolage manuel.
  Configuration ponctuelle sur
  [test.pypi.org/manage/account/publishing](https://test.pypi.org/manage/account/publishing/)
  -- **compte séparé de pypi.org**, à créer indépendamment sur
  [test.pypi.org](https://test.pypi.org). Le champ "Workflow name" doit
  être `build.yml`.
- **PyPI** (`pip install fletchscore`) : publication automatique via
  `.github/workflows/build.yml` (job `publish-pypi`, Trusted Publishing
  OIDC, sans jeton API) à chaque Release GitHub. Configuration ponctuelle
  nécessaire sur
  [pypi.org/manage/account/publishing](https://pypi.org/manage/account/publishing/)
  -- le champ "Workflow name" doit être `build.yml`. À faire une fois que
  les essais sur TestPyPI sont concluants : contrairement à TestPyPI, un
  numéro de version publié sur PyPI ne peut plus jamais être réutilisé ni
  supprimé.
- **Exécutables** : construits au même moment et joints à la Release GitHub.

## Documentation

Documentation technique (Sphinx) : specs (cahier des charges), guide
utilisateur, guide développeur, référence de l'API Python générée depuis
le code. En local :

```bash
pip install -e ".[docs]"      # ou : pip install -r docs/requirements.txt
sphinx-build -b html docs docs/_build/html
```

Ouvrir ensuite `docs/_build/html/index.html` dans un navigateur.

Elle est aussi publiée automatiquement sur **GitHub Pages** à chaque tag
(voir `.github/workflows/docs.yml`). Configuration à faire une seule
fois sur GitHub : *Settings → Pages → Source : "GitHub Actions"*.

## État du projet

Utilisable, encore jeune : voir les
[notes de version](https://github.com/MrFanghoDev/fletchscore/releases) et les
[tickets ouverts](https://github.com/MrFanghoDev/fletchscore/issues).

## Licence

[GPL-3.0-or-later](LICENSE)

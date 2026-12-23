.. image:: ../branding/logo.svg
   :alt: FletchScore
   :width: 140px
   :align: center

.. |python-badge| image:: https://img.shields.io/badge/python-3.11%2B-blue
   :target: https://github.com/MrFanghoDev/fletchscore/blob/master/pyproject.toml
   :alt: Python

.. |licence-badge| image:: https://img.shields.io/github/license/MrFanghoDev/fletchscore
   :target: https://github.com/MrFanghoDev/fletchscore/blob/master/LICENSE
   :alt: Licence

.. |tests-badge| image:: https://github.com/MrFanghoDev/fletchscore/actions/workflows/test.yml/badge.svg?branch=master
   :target: https://github.com/MrFanghoDev/fletchscore/actions/workflows/test.yml
   :alt: Tests

.. |pypi-badge| image:: https://img.shields.io/pypi/v/fletchscore
   :target: https://pypi.org/project/fletchscore/
   :alt: PyPI

|python-badge| |licence-badge| |tests-badge| |pypi-badge|

.. role:: marque

===========================
Fletch\ :marque:`Score`
===========================

Application d'enregistrement des scores de compétitions
d'archerie FFTL/IFAA (tous formats), open source, développée pour un
usage club puis partagée avec la fédération.

.. grid:: 1 2 2 2
   :gutter: 3

   .. grid-item-card:: 🏹 Je veux l'utiliser
      :link: guide-utilisateur/index
      :link-type: doc

      Installer, préparer une compétition, saisir les scores, se dépanner.
      Aucune connaissance technique nécessaire.

   .. grid-item-card:: 🔧 Je veux y contribuer
      :link: dev-guide/index
      :link-type: doc

      Lancer le code et les tests, comprendre l'architecture, publier.

Première visite ? :doc:`premier-club` présente FletchScore en une page.

Tu participes à une compétition ? Rien à lire ici : ouvre l'adresse donnée
par l'organisateur, l'aide est en bas de la page.

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: Utiliser FletchScore

   premier-club
   guide-utilisateur/index

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: Développer FletchScore

   dev-guide/index
   cahier-des-charges/index
   api-reference

.. toctree::
   :hidden:
   :maxdepth: 1
   :caption: Historique du projet

   roadmap
   architecture
   remerciements

En bref
==========

.. grid:: 1 2 2 2
   :gutter: 3

   .. grid-item-card:: 🖥️ Poste organisateur

      Une application sur un seul ordinateur, qui fonctionne sans
      internet.

   .. grid-item-card:: 📱 Vue compétiteur

      Une page ouverte par QR code sur le wifi de la compétition :
      classement en direct, proposition de score.

Liens utiles
===============

- **Code source** : `github.com/MrFanghoDev/fletchscore <https://github.com/MrFanghoDev/fletchscore>`_
- **Releases** (exécutables Windows/Linux, historique des versions) :
  `github.com/MrFanghoDev/fletchscore/releases <https://github.com/MrFanghoDev/fletchscore/releases>`_

.. note::

   Cette documentation en ligne correspond à la dernière **version
   publiée**. **La documentation correspondant exactement
   à une version précédente est disponible dans chaque Release GitHub**,
   sous forme d'archive téléchargeable : ouvre la Release voulue,
   télécharge ``FletchScore-<version>-docs.tar.gz``, décompresse-la,
   puis ouvre ``index.html``.

----

*Version* |doc_version|

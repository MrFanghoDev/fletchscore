.. _fletchscore-architecture:

===========================
Architecture technique
===========================

Stack
========

.. grid:: 1 2 2 2
   :gutter: 2

   .. grid-item-card:: 🐍 Python
      :class-card: sd-text-center

      Structure ``src`` layout, ``setuptools_scm`` pour le versioning,
      ``PyInstaller`` pour le packaging.

   .. grid-item-card:: 🗄️ SQLite
      :class-card: sd-text-center

      Fichier local, pas de serveur distant, pas d'écriture concurrente à
      gérer (poste unique organisateur).

   .. grid-item-card:: 🖥️ customtkinter
      :class-card: sd-text-center

      Fenêtre de l'organisateur : 9 écrans, un fichier ``ecran_*.py``
      chacun.

   .. grid-item-card:: 📄 openpyxl / fpdf2
      :class-card: sd-text-center

      Export Excel et PDF du classement -- CSV via la stdlib.

.. note::

   CI/CD : ``test.yml``, ``docs.yml`` et ``build.yml``, sur le modèle de
   FletchTime. Voir le :doc:`../dev-guide/index`.

Vue d'ensemble des flux
==========================

.. mermaid::

   flowchart TB
       subgraph "Poste organisateur"
           GUI["gui/ (9 écrans)"]
           SERVICES[services.py]
           DB[(SQLite local)]
           SCORING[scoring/]
           GUI --> SERVICES
           SERVICES --> SCORING
           SERVICES --> DB
       end

       DB --> EXPORT["io/export/"]
       EXPORT --> XLSX[Excel]
       EXPORT --> PDF[PDF]
       EXPORT --> CSV[CSV]

       subgraph "Vue compétiteur"
           WEB["api/competiteur.py\n(http.server, thread séparé)"]
           NAVIGATEUR["Navigateur du compétiteur\n(même wifi que le club)"]
           NAVIGATEUR -->|GET/POST, token optionnel| WEB
       end

       DB -.connexion SQLite dédiée, lecture seule pour la\nconsultation, écriture pour accès et propositions.-> WEB

``api/competiteur.py`` sert les pages des compétiteurs : classement en direct,
demande d'accès, proposition de score, messages, données personnelles. Rien
n'a d'effet officiel sans validation de l'organisateur.

Arborescence
===============

.. code-block:: text

   fletchscore/
   ├── src/fletchscore/
   │   ├── __main__.py         # ligne de commande, point d'entrée
   │   ├── services.py         # TOUS les cas d'usage organisateur, avec
   │   │                       # ErreurMetier pour les messages lisibles
   │   ├── models/             # entités, sans dépendance
   │   ├── storage/
   │   │   ├── db.py           # schéma SQLite, CRUD et migrations
   │   │   │                   # (liste MIGRATIONS) -- pas d'ORM
   │   │   └── copie_auto.py   # copies de sécurité automatiques
   │   ├── referentiels/       # styles de tir
   │   ├── scoring/            # classements, testables sans base ni GUI
   │   ├── io/
   │   │   ├── import_csv.py   # import ET export des clubs et archers
   │   │   ├── import_inscriptions.py  # inscriptions Excel (club ou FFTL)
   │   │   ├── ecriture_csv.py # format commun des exports CSV
   │   │   ├── sauvegarde_competition.py  # une compétition en .json
   │   │   └── export/         # classements : csv, excel, pdf
   │   ├── gui/
   │   │   ├── app.py          # fenêtre principale, navigation
   │   │   ├── i18n.py         # textes FR/EN
   │   │   ├── robustesse.py   # absence d'affichage, Ctrl+C
   │   │   ├── dialogue_suivi.py  # repas et paiements
   │   │   ├── dialogue_fichier.py  # demande de chemin, « Parcourir » sauf
   │   │   │                        # sur Android (bloque Pydroid)
   │   │   ├── chemins.py      # chemins saisis, sans customtkinter
   │   │   └── ecran_*.py      # un fichier par écran
   │   ├── api/competiteur.py  # serveur web local
   │   ├── auth.py, securite.py, certificat_https.py, limiteur_debit.py
   │   └── web/                # CSS et images de la page compétiteur
   ├── tests/                  # unittest
   ├── tests_navigateur/       # scénarios dans un vrai Chrome
   ├── exemples/               # CSV d'exemple
   ├── branding/               # logo
   └── docs/                   # ce site

.. tip:: Pourquoi ``services.py`` et pas un module par écran ?

   Toute la logique métier (créer une compétition, saisir un score,
   calculer un classement...) vit dans ``services.py``, jamais dans
   ``gui/``. Conséquence directe : chaque écran GUI reste un simple
   assemblage de widgets, et l'intégralité des règles métier est
   testable sans jamais avoir besoin d'un affichage -- ce qui a permis
   de développer et tester tout FletchScore dans un environnement sans
   ``tkinter`` ni ``customtkinter`` installés.


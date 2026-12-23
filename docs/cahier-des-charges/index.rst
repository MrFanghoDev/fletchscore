.. _fletchscore-cdc:

===========================================
FletchScore — Cahier des charges
===========================================

.. admonition:: À propos de ce document
   :class: note

   Application open source d'enregistrement des scores de compétitions de
   tir à l'arc (FFTL / IFAA), complémentaire à `FletchTime
   <https://github.com/MrFanghoDev/fletchtime>`_ (chronométrage).
   Il s'adresse aux développeurs : ce que FletchScore doit faire et
   comment il est conçu.

.. grid:: 1 2 2 3
   :gutter: 3

   .. grid-item-card:: 🎯 Contexte
      :link: contexte
      :link-type: doc

      Objectifs du projet et positionnement vis-à-vis de FletchTime.

   .. grid-item-card:: 📋 Périmètre
      :link: perimetre
      :link-type: doc

      Ce qui est dans / hors périmètre de la v1, rôles utilisateurs.

   .. grid-item-card:: 🗃️ Modèle de données
      :link: modele-donnees
      :link-type: doc

      Entités, hiérarchie Compétition → Épreuve → Score, formats
      d'import/export.

   .. grid-item-card:: 🏗️ Architecture
      :link: architecture
      :link-type: doc

      Stack technique, arborescence du projet, choix de stockage.

   .. grid-item-card:: 🔐 Sécurité & vue compétiteur
      :link: securite
      :link-type: doc

      Flux de validation des scores, tokens, rattachement a posteriori.

Les barèmes et catégories (:doc:`regles-metier`) et les données personnelles
(:doc:`rgpd`) sont dans le guide utilisateur : ils concernent d'abord
l'organisateur.

.. toctree::
   :maxdepth: 2
   :hidden:

   contexte
   perimetre
   modele-donnees
   architecture
   securite
   roadmap

Vue d'ensemble éclair
======================

.. mermaid::

   flowchart LR
       A[Organisateur] -->|crée| B(Compétition)
       B -->|regroupe| C(Épreuves)
       C -->|utilise| D(Barème)
       E[Compétiteur] -->|inscrit à| C
       E -->|propose un score| F{Validation\norganisateur}
       F -->|validé| G[(Classement officiel)]
       G -->|export| H[Excel / PDF / CSV]

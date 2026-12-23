.. _guide-importer:

===========================================
Importer les clubs et les archers
===========================================

Pour ne pas saisir chaque archer à la main, FletchScore lit deux fichiers
CSV, à importer **dans cet ordre** depuis l'écran **Compétiteurs** :

1. ``clubs.csv``
2. ``competiteurs.csv``

Des modèles à remplir sont dans le `dossier exemples
<https://github.com/MrFanghoDev/fletchscore/tree/master/exemples>`_.

clubs.csv
============

.. code-block:: text

   code_club,nom,ville
   77123,Archers Libres de Fontaine le Port,Fontaine-le-Port

La ville est facultative.

competiteurs.csv
===================

.. code-block:: text

   id_federal,nom,prenom,code_club,sexe,date_naissance,code_style,licence_valide_jusqu_au
   FR-100001,Dupont,Marie,77123,F,1995-03-14,BB-R,2026-12-31

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Colonne
     - À savoir
   * - ``id_federal``
     - Numéro de licence, différent pour chaque archer
   * - ``nom``, ``prenom``
     - Obligatoires
   * - ``code_club``
     - Un code déjà présent dans ``clubs.csv``
   * - ``sexe``
     - ``F`` ou ``M``
   * - ``date_naissance``
     - Année-mois-jour : ``1995-03-14``
   * - ``code_style``
     - Un des 12 codes de :doc:`../cahier-des-charges/regles-metier`
   * - ``licence_valide_jusqu_au``
     - Facultatif, même format de date

Enregistrer depuis un tableur
================================

Le fichier doit être au format CSV, séparé par des **virgules** et encodé
en **UTF-8**. Avec LibreOffice, ces deux choix sont proposés au moment
d'enregistrer en CSV. Un tableur réglé en français utilise souvent des
points-virgules : l'import répond alors « Colonne(s) manquante(s) ».

Ce que dit le rapport
========================

- Une ligne refusée n'empêche pas les autres d'être importées. Le rapport
  donne son numéro et la raison.
- Un club inconnu n'est jamais créé tout seul : corrige le code ou ajoute
  d'abord le club.
- Un archer déjà enregistré n'est pas modifié : corrige sa fiche avec ✏️.

Les boutons **Exporter** produisent des fichiers au même format.

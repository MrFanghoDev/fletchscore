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
     - ``1995-03-14`` ou ``14/03/1995`` (jour, mois, année)
   * - ``code_style``
     - Un des 12 codes de :doc:`../cahier-des-charges/regles-metier`
   * - ``licence_valide_jusqu_au``
     - Facultatif, même format de date

Enregistrer depuis un tableur
================================

Choisis « Enregistrer sous », puis un format **CSV**. Si ton tableur propose
« CSV UTF-8 », prends celui-là. Virgules ou points-virgules, dates en
``1995-03-14`` ou en ``14/03/1995`` : FletchScore reconnaît les deux.

Pour ces deux fichiers, un classeur Excel ou LibreOffice (``.xlsx``, ``.ods``)
ne peut pas être importé directement. Si tu as une feuille d'inscription Excel,
voir :ref:`importer-inscrits` ci-dessous.

Ce que dit le rapport
========================

- Une ligne refusée n'empêche pas les autres d'être importées. Le rapport
  donne son numéro et la raison.
- Un club inconnu n'est jamais créé tout seul : corrige le code ou ajoute
  d'abord le club.
- Un archer déjà enregistré n'est pas modifié : corrige sa fiche avec ✏️.

Les boutons **Exporter** produisent des fichiers séparés par des points-virgules,
prévus pour un tableur en français. Tu peux les corriger, puis les réimporter.

.. _importer-inscrits:

Importer les inscrits d'un concours depuis Excel
====================================================

FletchScore lit aussi la feuille d'inscription du club (``.xlsx``), avec un
archer par ligne. Il crée les fiches manquantes et inscrit chacun aux épreuves
des jours cochés.

#. Dans l'écran **Compétiteurs**, ajoute les clubs participants.
#. Dans l'écran **Compétitions**, crée la compétition et ses épreuves, avec la
   bonne date pour chacune.
#. Sélectionne la compétition, puis clique sur **Importer les inscrits
   (Excel)**.
#. Lis le rapport, corrige la feuille si besoin et relance l'import : les
   archers déjà inscrits ne le sont pas deux fois.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Colonne
     - À savoir
   * - ``Nom``, ``Prenom``, ``n° licence``
     - Obligatoires
   * - ``sexe``
     - ``F``, ``M`` ou ``H``
   * - ``date de naissance``
     - Une date Excel ou ``14/03/1995``, avec l'année sur quatre chiffres
   * - ``ARMES``
     - Le code (``BB-R``) ou le nom complet (``Barebow Recurve``)
   * - ``clubs``
     - Le code ou le nom exact d'un club déjà enregistré. Majuscules et accents
       ne comptent pas.
   * - ``Samedi``, ``dimanche``
     - Une croix ou n'importe quel texte inscrit l'archer à **toutes** les
       épreuves de ce jour. Vide ou ``non`` : pas inscrit.
   * - ``categorie``
     - Facultatif. Sert seulement à partir de 55 ans, pour tirer en Adulte ou en
       Vétéran, si la compétition distingue ces catégories. Sinon FletchScore se
       fie à la date de naissance et signale une catégorie impossible.

Les colonnes sont reconnues à leur titre : leur ordre peut changer. Les autres
(ligne de tir, blasons, repas, règlement...) ne sont pas importées.

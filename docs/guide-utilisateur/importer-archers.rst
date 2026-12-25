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

FletchScore lit la feuille d'inscription du club (``.xlsx``) et la feuille
« Inscriptions » du classeur officiel FFTL, avec un archer par ligne. Il crée les fiches manquantes et inscrit chacun aux épreuves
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
   * - ``Nom``, ``Prenom``
     - Obligatoires
   * - ``n° licence``
     - Si la case est vide, l'archer reçoit un numéro provisoire
       (``SANS-LICENCE-1``), listé dans le rapport
   * - ``sexe``
     - ``F``, ``M`` ou ``H``
   * - ``date de naissance``
     - Une date Excel ou ``14/03/1995``, avec l'année sur quatre chiffres. Sans
       date, la catégorie est obligatoire.
   * - ``ARMES`` ou ``Tir``
     - Le code (``BB-R``) ou le nom complet (``Barebow Recurve``)
   * - ``clubs``
     - Le code ou le nom exact d'un club déjà enregistré. Majuscules et accents
       ne comptent pas.
   * - ``Samedi``, ``dimanche``
     - Une croix ou n'importe quel texte inscrit l'archer à **toutes** les
       épreuves de ce jour. Vide ou ``non`` : pas inscrit.
   * - ``categorie``
     - Sans date de naissance, c'est elle qui classe l'archer, pour cette
       compétition. Avec une date, elle sert seulement à partir de 55 ans, pour
       tirer en Adulte ou en Vétéran, et une catégorie impossible est signalée.
   * - Codes, sans titre
     - ``D R`` : dimanche avec repas. ``SD R2`` : samedi et dimanche, deux repas.
       ``D SR`` : dimanche sans repas. S'ils sont là, ils remplacent les colonnes
       de jour.
   * - ``REPAS``
     - Avec ``S`` et ``D`` dessous, ou ``REPAS DIMANCHE``. Vide, ``0`` ou ``non`` :
       pas de repas.
   * - ``PAYER`` ou ``Payé``
     - Case remplie : payé. Le montant n'est pas gardé.

Les colonnes sont reconnues à leur titre : leur ordre peut changer. Les autres
(prix, ligne de tir, blasons...) ne sont pas importées.

Pour que les catégories Vétéran et Senior du classeur soient suivies, coche
« Classer en Vétéran / Senior » dans la compétition.

.. admonition:: Compléter une licence
   :class: tip

   Écris le vrai numéro dans la feuille et relance l'import, ou ouvre la fiche
   de l'archer avec ✏️ et remplace le numéro provisoire. Ses inscriptions et ses
   scores suivent. Une vraie licence, elle, ne se modifie pas.

.. _repas-et-paiements:

Suivre les repas et les paiements
====================================

Dans l'écran **Compétitions**, sélectionne la compétition puis clique sur
**Repas et paiements**. Coche les archers qui ont payé et leurs repas, ajoute une
remarque si besoin : tout est enregistré au fur et à mesure, même après la
clôture. Les totaux sont en haut de la fenêtre.

**Liste d'accueil (PDF)** produit la liste à imprimer.

- FletchScore note seulement si le paiement est fait, pas les montants.
- Relancer l'import ajoute des repas et des paiements, il n'en retire jamais.
- L'archer voit ces informations, remarque comprise, dans « Mes données ».
  Personne d'autre ne les voit depuis la page compétiteur.

.. _guide-premiers-pas:

===========================================
Premiers pas
===========================================

Ce guide suit le déroulé complet d'une compétition, du lancement de
l'application au premier classement exporté.

Lancer FletchScore
=====================

Double-clique sur ``FletchScore.exe`` (ou tape ``fletchscore`` si tu l'as
installé avec ``pip``, voir :doc:`installation`).

Tout est enregistré au fur et à mesure dans le fichier ``fletchscore.db``.
Garde le même d'une session à l'autre : FletchScore ne fusionne pas deux
bases. Pour en utiliser un autre, lance-le depuis un terminal avec
``--db /chemin/vers/ma_base.db``.

L'écran d'accueil s'affiche en premier : un résumé rapide (nombre de
compétitions, de compétiteurs, d'épreuves) et des raccourcis vers les
autres écrans.

.. figure:: screenshots/organisateur-accueil.png
   :alt: Écran d'accueil de FletchScore

   L'écran d'accueil au lancement.

1. Créer une compétition
============================

.. figure:: screenshots/organisateur-competitions.png
   :alt: Écran Compétitions

   Onglet Compétitions -- une fois une compétition sélectionnée à
   gauche, ses épreuves apparaissent à droite (voir étape 2).

Onglet **Compétitions**, colonne de gauche, formulaire "Nouvelle
compétition" :

- **Nom**, **lieu** (optionnel)
- **Dates** de début et de fin (format ``AAAA-MM-JJ``)
- Case **"Classer en Vétéran / Senior par défaut dès 55 / 65 ans"** :
  règle la division de ceux qui n'ont rien choisi. Sans elle, ils
  comptent comme "Adulte". Dans tous les cas, **chaque archer de 55 ans
  ou plus peut choisir** sa division pour cette compétition : depuis son
  téléphone jusqu'à son premier score officiel, ou auprès de toi, sur
  l'écran Saisie.
- L'âge est jugé au **premier jour de la compétition**, pour toutes ses
  épreuves.

2. Créer une ou plusieurs épreuves
=======================================

Une fois la compétition créée et sélectionnée, colonne de droite,
formulaire "Nouvelle épreuve" :

- **Nom** et **date** de l'épreuve
- **Barème** : le type de round (IFAA Indoor, Flint Indoor, Field,
  Hunter, International, Expert Field) -- voir
  :doc:`../cahier-des-charges/regles-metier`
- Si tu as déjà un modèle enregistré (voir :doc:`ecrans`), le menu
  **"Modèle"** te propose de préremplir nom et barème automatiquement

3. Ajouter les compétiteurs
================================

.. figure:: screenshots/organisateur-competiteurs.png
   :alt: Écran Compétiteurs

   Onglet Compétiteurs -- import/export CSV, ajout au coup par coup, et
   la liste de tous les compétiteurs enregistrés.

Onglet **Compétiteurs**, deux façons de faire, pas exclusives l'une de
l'autre :

- **Import CSV** : boutons "Importer clubs.csv" puis "Importer
  competiteurs.csv" (format et modèles : :doc:`importer-archers`). Un rapport détaille les lignes rejetées et
  pourquoi.
- **Saisie au coup par coup** : formulaires "Ajouter un club" et
  "Ajouter un compétiteur", pour un archer isolé qui n'était pas dans le
  fichier fédéral.

4. Inscrire et saisir les scores
=====================================

.. figure:: screenshots/organisateur-saisie.png
   :alt: Écran Saisie

   Onglet Saisie -- liste des inscrit·e·s à gauche, formulaire de score
   final à droite.

Si tu as la feuille d'inscription Excel du club, tu peux inscrire tout le monde
en une fois : voir :ref:`importer-inscrits`.

Onglet **Saisie des scores** :

1. Choisis l'épreuve dans le menu déroulant en haut
2. Sélectionne un compétiteur dans le menu "non inscrits", clique
   **"Inscrire"**
3. Une fois inscrit, clique sur son nom dans la liste "Inscrit·e·s"
4. Renseigne le **score total** et le **nombre de X** (uniquement si le
   barème en utilise), clique **"Enregistrer"**

.. important:: Score final, pas volée par volée

   FletchScore enregistre le score final de l'épreuve tel que totalisé
   sur la feuille de match -- pas une saisie flèche par flèche. C'est un
   choix délibéré : les scores sont déjà comptés à la main pendant le
   tir, FletchScore sert à les enregistrer et à classer, pas à rejouer
   le calcul.

5. Consulter et exporter le classement
===========================================

.. figure:: screenshots/organisateur-classement.png
   :alt: Écran Classement

   Onglet Classement -- groupé par catégorie, avec les boutons d'export.

Onglet **Classement** :

- Choisis une épreuve pour voir son classement, groupé par catégorie
- Ou choisis une **compétition** dans la section "Export global" pour
  cumuler toutes ses épreuves (une colonne par épreuve, un total)
- Boutons **Exporter CSV / Excel / PDF** dans les deux cas -- une petite
  fenêtre te demande où enregistrer le fichier
- Pour un concours officiel, **Exporter FFTL** remplit le fichier de la
  fédération : voir :doc:`export-fftl`

C'est fini -- tu as fait le tour complet. Pour le détail de chaque
écran, voir :doc:`ecrans`.

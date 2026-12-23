.. _fletchscore-regles-metier:

===========================================
Barèmes et catégories
===========================================

.. note::

   D'après le *IFAA Book of Rules 2021-2022*, appliqué à l'identique par
   la FFTL.

Scores maximums
==================

.. list-table::
   :header-rows: 1
   :widths: 50 15 15 20

   * - Barème dans FletchScore
     - Flèches
     - Maximum
     - X
   * - Flint Indoor Round
     - 56
     - 280
     - non
   * - IFAA Indoor Round
     - 60
     - 300
     - oui
   * - Field ou Hunter Round, 14 cibles
     - 56
     - 280
     - non
   * - Field ou Hunter Round, 28 cibles
     - 112
     - 560
     - non
   * - International Round
     - 60
     - 300
     - non
   * - Expert Field Round, 14 cibles
     - 56
     - 280
     - oui
   * - Expert Field Round, 28 cibles
     - 112
     - 560
     - oui

Rounds en salle
==================

.. tab-set::

   .. tab-item:: Flint Indoor Round

      - 2 séries standard de 7 volées de 4 flèches = **56 flèches**.
      - 7 distances différentes par série.
      - Cibles 20 cm / 35 cm (35 cm / 50 cm pour la catégorie Cub).
      - Score : **5** (spot), **4** (anneau intérieur), **3** (anneau
        extérieur) — identique au Field Round.

   .. tab-item:: IFAA Indoor Round

      - 2 séries de 6 volées de 5 flèches = **60 flèches**, à 18,3 m
        (10 yards pour les Cubs).
      - Cible 40 cm, score **5/4/3/2/1** du centre vers l'extérieur.
      - X-ring interne au 5, utilisé uniquement comme critère de
        départage, jamais compté dans le score brut.
      - Variante « 5-spot » possible : 5 cibles de 16 cm, une flèche par
        spot, score 5 (zone blanche) / 4 (zone bleue).

Rounds en extérieur, distances marquées
==========================================

.. tab-set::

   .. tab-item:: Field Round

      - Unité standard de 14 cibles marquées, 4 flèches par cible = 56
        flèches.
      - Cibles 20/35/50/65 cm selon la distance (4/5/6/7 selon la
        catégorie).
      - Score : **5** (spot), **4** (anneau intérieur), **3** (anneau
        extérieur) — même barème que le Flint Indoor.

   .. tab-item:: Hunter Round

      - Même structure que le Field Round (14 cibles, 4 flèches, score
        5/4/3) -- seules les cibles diffèrent (tout noir avec un spot
        blanc, plutôt que spot blanc + anneau noir + anneau blanc).

   .. tab-item:: International Round

      - 2 séries de 10 cibles, 3 flèches par cible = 60 flèches.
      - Cibles conformes au Hunter Round (20/35/50/65 cm).
      - Score 5/4/3, mêmes règles que le Field Round pour le reste.

   .. tab-item:: Expert Field Round

      - Mêmes distances que le Field Round (14 cibles, 4 flèches = 56
        flèches).
      - Chaque zone du Field Round (5/4/3) est subdivisée en deux,
        donnant un score **5/4/3/2/1**.
      - X-ring interne au 5, départage uniquement (comme l'IFAA Indoor).

.. note:: 14 ou 28 cibles

   Le règlement IFAA définit un round Field, Hunter ou Expert Field complet
   comme **deux unités de 14 cibles** (560 points au plus). Beaucoup de clubs
   n'en tirent qu'une (280 points) : chaque round existe en deux barèmes, à
   choisir à la création de l'épreuve.

.. note:: Animal Round et rounds 3-D

   Pas encore proposés dans FletchScore.

Catégories
=============

Le règlement définit un code combinant **sexe + division d'âge + style de
tir** (ex. ``AMBB-R`` = Adulte Homme Barebow-Recurve). FletchScore classe
les archers par catégorie.

L'âge est jugé au **premier jour du tournoi**. Le choix entre Adult, Veteran
et Senior appartient à l'archer, tournoi par tournoi.

.. list-table:: Divisions d'âge
   :header-rows: 1
   :widths: 30 70

   * - Division
     - Bornes
   * - Cub
     - moins de 13 ans
   * - Junior
     - 13 à 16 ans
   * - Young Adult
     - 17 à 20 ans
   * - Adult
     - 21 à 54 ans
   * - Veteran
     - 55 ans et plus *(optionnel, non contraignant)*
   * - Senior
     - 65 ans et plus *(optionnel, non contraignant)*

Les 12 codes de style, à utiliser aussi dans ``competiteurs.csv`` :

.. grid:: 2 3 4 4
   :gutter: 1

   .. grid-item-card:: BB-R
      :class-card: sd-text-center sd-shadow-none

      Barebow Recurve

   .. grid-item-card:: BB-C
      :class-card: sd-text-center sd-shadow-none

      Barebow Compound

   .. grid-item-card:: FS-R
      :class-card: sd-text-center sd-shadow-none

      Freestyle Ltd Recurve

   .. grid-item-card:: FS-C
      :class-card: sd-text-center sd-shadow-none

      Freestyle Ltd Compound

   .. grid-item-card:: FU
      :class-card: sd-text-center sd-shadow-none

      Freestyle Unlimited

   .. grid-item-card:: BH-R
      :class-card: sd-text-center sd-shadow-none

      Bowhunter Recurve

   .. grid-item-card:: BH-C
      :class-card: sd-text-center sd-shadow-none

      Bowhunter Compound

   .. grid-item-card:: BL
      :class-card: sd-text-center sd-shadow-none

      Bowhunter Limited

   .. grid-item-card:: BU
      :class-card: sd-text-center sd-shadow-none

      Bowhunter Unlimited

   .. grid-item-card:: LB
      :class-card: sd-text-center sd-shadow-none

      Longbow

   .. grid-item-card:: HB
      :class-card: sd-text-center sd-shadow-none

      Historical Bow

   .. grid-item-card:: TR
      :class-card: sd-text-center sd-shadow-none

      Traditional Recurve

Cas particuliers, à régler sur la feuille de match
=====================================================

Ces règles s'appliquent au moment du tir, sous la responsabilité du juge
sur le pas de tir -- FletchScore reçoit directement le score final déjà
corrigé de ces cas. Seul le départage des égalités (en bas) se fait dans
FletchScore, sur l'écran **Classement**.

.. mermaid::

   flowchart TD
       A[Flèche tirée] --> B{Cas particulier ?}
       B -->|Plus de flèches que prévu dans la volée| C[Seules les n\nplus faibles valeurs comptent]
       B -->|Moins de flèches, non signalé avant fin de volée| D[Flèches manquantes = 0]
       B -->|Flèche sur mauvaise cible| E[Comptée à 0]
       B -->|Panne matériel| F[Volées de rattrapage\nmax. 3, en fin de round]
       B -->|Aucun cas particulier| G[Score standard]
       H[Égalité au classement] --> I[Par défaut : nombre de X]
       H --> J[Choix de l'organisateur :\ntir de barrage ou ex æquo]

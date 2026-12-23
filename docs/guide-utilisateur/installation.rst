.. _guide-installation:

===========================================
Installer et mettre à jour
===========================================

Sur un PC : le programme tout prêt
=====================================

Rien d'autre à installer. C'est le bon choix dans la plupart des cas.

1. Ouvre la page des `versions publiées
   <https://github.com/MrFanghoDev/fletchscore/releases/latest>`_ et
   télécharge, tout en bas (« Assets »), ``FletchScore-...-windows.zip``
   (Windows) ou ``FletchScore-...-linux.tar.gz`` (Linux).
2. Décompresse l'archive dans un dossier à toi, par exemple dans tes
   documents. Ne lance pas le programme depuis l'intérieur du zip.
3. Double-clique sur ``FletchScore.exe`` (``FletchScore`` sous Linux).

Garde le dossier ``_internal`` à côté du programme : il en fait partie.

Au premier lancement, FletchScore crée ses fichiers dans ce même dossier :

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Fichier ou dossier
     - Contenu
   * - ``fletchscore.db``
     - Toutes tes données : compétitions, archers, scores. **C'est le
       fichier à ne pas perdre.**
   * - ``sauvegardes/``
     - Copies automatiques de ce fichier (voir :doc:`ecrans`).
   * - ``config/``
     - Tes réglages.
   * - ``logs/``
     - Le journal, utile en cas de problème.

Mettre à jour
================

1. Ferme FletchScore.
2. Décompresse la nouvelle version dans un **nouveau** dossier.
3. Copie dedans ``fletchscore.db`` et ``config/`` de l'ancien dossier.
4. Lance la nouvelle version : elle adapte ta base toute seule, après en
   avoir fait une copie.

Garde l'ancien dossier jusqu'à avoir vérifié que tes compétitions sont là.

Avec Python, ou sur une tablette Android
============================================

Si Python est déjà installé, ou sur Android avec l'application Pydroid 3 :

.. code-block:: bash

   pip install fletchscore
   fletchscore

Pour mettre à jour : ``pip install --upgrade fletchscore``.

.. important::

   Installé ainsi, FletchScore range ses fichiers dans le dossier depuis
   lequel tu le lances. Lance-le toujours depuis le même.

Une fois installé : :doc:`premiers-pas`.

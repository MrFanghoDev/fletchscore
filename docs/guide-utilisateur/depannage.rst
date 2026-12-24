.. _guide-depannage:

===========================================
Dépannage
===========================================

Mes compétitions ont disparu
===============================

**Ne supprime rien.** FletchScore a sans doute ouvert une autre base,
neuve et vide.

- Avec le programme Windows ou Linux : la base est ``fletchscore.db``, à
  côté du programme. Après une mise à jour, elle est encore dans l'ancien
  dossier : copie-la dans le nouveau (voir :doc:`installation`).
- Avec ``pip`` : FletchScore utilise la base du dossier depuis lequel tu le
  lances. Relance-le depuis ton dossier habituel.

Si le fichier est vraiment perdu ou abîmé, reprends une copie du dossier
``sauvegardes/`` (voir « Copies de sécurité » dans :doc:`ecrans`).

Un problème après une mise à jour
====================================

FletchScore adapte la base d'une ancienne version au premier lancement,
après en avoir fait une copie dans ``sauvegardes/``. Il ne faut donc
**jamais supprimer** ``fletchscore.db``.

Si un écran reste vide, regarde l'écran **Journal** et signale le problème
(voir en bas de page).

L'import CSV ne marche pas
=============================

Le rapport affiché sous les boutons dit pourquoi :

- **« Colonne(s) manquante(s) »** : la première ligne n'a pas les bons noms.
  Le message rappelle ceux qui sont attendus.
- **« ce n'est pas un fichier CSV lisible »** : c'est sans doute un classeur
  Excel. Enregistre-le au format « CSV UTF-8 ».
- **« fichier introuvable »** : vérifie le chemin et le nom du fichier.

Voir :doc:`importer-archers`.

Un compétiteur n'apparaît pas dans le menu d'inscription
=============================================================

Le menu de l'écran **Saisie** ne liste que les archers *pas encore
inscrits* à l'épreuve choisie. Regarde la liste « Inscrit·e·s » juste en
dessous.

« Score total invalide -- dépasse le score maximum possible »
=================================================================

Vérifie que le barème de l'épreuve est bien celui qui a été tiré : les
maximums sont dans :doc:`../cahier-des-charges/regles-metier`. Tant
qu'aucun score n'est saisi, le barème se change avec ✏️.

Un téléphone affiche « connexion non sécurisée »
===================================================

C'est normal : la connexion est chiffrée, mais avec un certificat créé par
ton ordinateur, que le téléphone ne connaît pas. Il faut l'accepter une
fois. Vérifie que l'adresse est bien celle affichée par FletchScore.

Un export dit « Écriture refusée »
=====================================

Le fichier est sans doute encore ouvert dans Excel ou un autre programme :
ferme-le, puis recommence.

L'export PDF échoue avec « fpdf2 n'est pas installée »
=========================================================

L'installation avec ``pip`` est incomplète. Réinstalle avec
``pip install --force-reinstall fletchscore``.

Signaler un problème
=======================

Ouvre une `Issue sur GitHub
<https://github.com/MrFanghoDev/fletchscore/issues>`_ en indiquant ta
version (en bas à gauche de la fenêtre), ce que tu faisais et ce qui s'est
passé. L'écran **Journal** donne souvent la raison. Tout y est public :
**retire les noms des archers**, et ne joins jamais ``fletchscore.db``.

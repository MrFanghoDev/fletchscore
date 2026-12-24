Exporter vers l'outil officiel FFTL
======================================

Pour un concours officiel, la fédération demande son propre classeur Excel,
« Concours officiel FFTL ». FletchScore le remplit à ta place avec les
archers et les scores de ta compétition.

Ce qu'il te faut
----------------

- Le fichier officiel fourni par la FFTL. Il n'est pas inclus dans
  FletchScore. Un fichier qui a déjà servi convient : les archers et les
  scores du concours précédent sont effacés de la copie.
- Excel, avec les macros. FletchScore n'en a pas besoin, mais c'est l'outil
  de la FFTL qui crée le rapport PDF et les fichiers de cartes de score.

Dans FletchScore
----------------

#. Ouvre l'écran **Classement** et choisis ta compétition dans
   **« Export global »**.
#. Clique sur **Exporter FFTL**.
#. Donne le chemin du fichier officiel. Il n'est pas modifié, et FletchScore
   te reproposera ce chemin la prochaine fois.
#. Donne le nom du fichier à créer. Il se termine par ``.xlsm``.

Dans Excel
----------

#. Mets le fichier créé dans un dossier à lui : l'outil y ajoutera les siens.
#. Ouvre-le et active les macros.
#. Complète la feuille **Rapport** : terrain, cibles, météo, prix,
   signature. FletchScore a déjà rempli les dates, le club, le lieu, les
   parcours et le nombre de participants. Relis ce qui vient d'un concours
   précédent.
#. Enregistre. L'outil crée le rapport PDF et les fichiers de cartes de
   score. Ne modifie ni leur nom ni leur contenu.

À savoir
--------

- **Quatre épreuves au maximum**, et 349 archers.
- **Archers sans aucun score validé** : ils ne sont pas exportés, car
  l'outil les classerait avec 0 point. FletchScore t'indique combien.
- **Numéro de licence** : il vient de l'identifiant fédéral de l'archer et ne
  doit contenir que des chiffres. Sinon l'archer est classé, mais absent des
  cartes de score. FletchScore te donne les noms concernés.
- **Vétérans et Séniors** : active ces catégories dans la compétition si tu
  veux les distinguer.
- **Égalités** : l'outil FFTL ne connaît pas les ex æquo. Tes départages sont
  respectés, mais deux archers laissés ex æquo auront deux rangs différents.
- **Nombre de participants** : l'outil recalcule cette grille à chaque
  enregistrement. S'il y a des Vétérans et des Séniors dans le même style et
  le même sexe, il ne compte que les Séniors. C'est un défaut de
  l'outil : précise le bon nombre dans ton envoi à la FFTL.

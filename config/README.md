# Dossier config/

Ce dossier accueille les fichiers de configuration locale, générés au
premier lancement de FletchScore -- aucun n'est committé dans le dépôt :

- `auth.toml` -- mot de passe/session de contrôle organisateur (secret réel)
- `gui.toml` -- préférences d'affichage (thème system/light/dark)

Voir `.gitignore` et `CLAUDE.md`.

<!--
Ce fichier README existe pour que git suive le dossier config/ (git ne
suit pas les dossiers vides). Il n'est plus embarqué dans l'exécutable
PyInstaller (voir fletchscore.spec et l'issue #53).
-->

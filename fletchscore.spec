# Spec PyInstaller pour FletchScore -- exécutable autoporteur.
#
# Construction locale :
#   pip install pyinstaller customtkinter
#   pyinstaller fletchscore.spec
#
# Produit dist/FletchScore/ (mode --onedir : un dossier, pas un seul .exe) --
# démarrage quasi instantané, et surtout les fichiers restent des fichiers
# normaux (pas enfouis dans une archive à extraire à chaque lancement comme
# le ferait --onefile) : l'exécutable à la racine, le reste dans _internal/. Repris tel quel du choix
# FletchTime -- voir fletchtime.spec / CLAUDE.md.
#
# Les données propres à un club (logo...) ne sont PAS embarquées ici :
# elles seraient bootstrapées au premier lancement, comme pour une
# installation pip, si/quand cette fonctionnalité existe côté FletchScore
# -- voir web/assets/club/ (gitignoré) dans .gitignore.
#
# Le résultat est spécifique à l'OS sur lequel tourne PyInstaller : lancer
# ce spec sous Windows produit un .exe Windows, sous Linux un binaire
# Linux -- voir .github/workflows/build.yml qui construit les deux
# séparément via les runners windows-latest/ubuntu-latest.

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

project_root = Path(SPECPATH)

a = Analysis(
    [str(project_root / "src" / "fletchscore" / "__main__.py")],
    pathex=[str(project_root / "src")],
    binaries=[],
    datas=[
        (str(project_root / "src" / "fletchscore" / "web"), "web"),
        # customtkinter embarque ses thèmes (.json) et polices (.otf) comme
        # données de paquet -- PyInstaller ne les détecte pas tout seul,
        # d'où ce collect_data_files explicite (piège documenté par le
        # projet customtkinter lui-même, déjà rencontré sur FletchTime).
        *collect_data_files("customtkinter"),
    ],
    # PIL._tkinter_finder : importé dynamiquement par PIL.ImageTk (donc par
    # CTkImage), jamais détecté par l'analyse statique de PyInstaller --
    # sans lui, l'exécutable gelé retombait en mode terminal avec "No
    # module named 'PIL._tkinter_finder'" dès l'ouverture de la fenêtre.
    hiddenimports=["customtkinter", "openpyxl", "PIL._tkinter_finder"],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FletchScore",
    debug=False,
    # Console gardée visible, même raisonnement que FletchTime : filet de
    # sécurité si l'import de fletchscore.gui échoue (ex. customtkinter
    # cassé sur cette machine) -- le mode terminal a besoin d'une console
    # pour être visible.
    console=True,
    upx=False,
    # Layout par défaut de PyInstaller 6 (contents_directory="_internal") :
    # DLL, bibliothèques et pages embarquées vont dans _internal/, et
    # l'archive n'expose que l'exécutable à la racine. dossier_web() lit les
    # pages dans sys._MEIPASS ; la base et config/ sont relatives au dossier
    # courant (créés à l'usage). Ne pas remettre "." sans adapter le code.
    # Icône générée depuis branding/logo.png (recadré depuis un PNG haute
    # résolution fourni par l'utilisateur, 968x703 -- contient un vrai
    # 256x256, contrairement à la première version générée depuis le JPG
    # 126x128 fourni initialement).
    icon=str(project_root / "branding" / "fletchscore.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="FletchScore",
)

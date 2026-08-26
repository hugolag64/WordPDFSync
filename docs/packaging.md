# Packaging Windows

## Lancement par double-clic

Le fichier `WordPdfSync.bat` à la racine prépare automatiquement `.venv` avec `scripts/setup.ps1` si nécessaire, puis lance l’interface via `scripts/run.ps1`. Il peut être placé en raccourci sur le bureau sans dépendre du dossier courant.

## Build portable

Installer l’environnement de développement et PyInstaller :

```powershell
.\scripts\setup.ps1
.\.venv\Scripts\python.exe -m pip install -e ".[dev,windows-ui,build]"
```

Puis lancer :

```powershell
.\scripts\build_portable.ps1
```

Le résultat attendu est `dist\WordPdfSync\WordPdfSync.exe` et son dossier de dépendances. Le build est en mode `onedir` afin de rendre les erreurs de DLL et les mises à jour plus diagnostiquables.

## Installateur

Le fichier `installer/WordPdfSync.iss` est prévu pour Inno Setup après génération du dossier portable. L’installation n’écrit pas dans le profil utilisateur et la désinstallation ne supprime pas `%LOCALAPPDATA%\WordPdfSync`, qui contient l’historique et les backups.

Le build réel doit être exécuté sur Windows avec PySide6, pywin32, PyInstaller et Word disponibles pour valider l’export COM. L’environnement Codex actuel ne contient pas PySide6 ni PyInstaller ; seul le code et les tests sans interface sont vérifiés ici.

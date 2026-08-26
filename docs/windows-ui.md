# Interface Windows

WordPdfSync fournit une interface PySide6 optionnelle. La logique métier reste dans `DesktopController` et `SyncService`, afin que les tests et les futures entrées watcher ne dépendent pas de Qt.

## Installation

Depuis PowerShell :

```powershell
.\scripts\setup.ps1
```

Ou manuellement :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,windows-ui]"
```

Lancer l’application avec :

```powershell
.\scripts\run.ps1
```

Les données applicatives sont conservées dans `%LOCALAPPDATA%\WordPdfSync` : historique SQLite et backups. Aucun contenu de cours n’est envoyé vers un service distant.

## Fonctionnalités actuelles

- sélection d’un dossier projet et scan récursif ;
- affichage des associations sûres, ambiguës et absentes ;
- pause/reprise des actions manuelles ;
- synchronisation de la ligne sélectionnée dans un worker Qt ;
- messages distincts pour succès, avertissement, conflit et échec ;
- zone de notification Windows avec ouverture, pause/reprise et sortie ;
- activation explicite du démarrage avec Windows via la clé utilisateur `Run`.
- activation d’une surveillance automatique avec polling et debounce de 2 secondes ;
- synchronisation automatique exécutée hors du thread graphique.
- résolution explicite d’une association ambiguë avec mémorisation SQLite.
- restauration du dernier backup avec nouveau contrôle de hash.
- consultation de l’historique des synchronisations et des backups par document.
- mémorisation du dernier dossier analysé et réouverture automatique au démarrage.

Une association `Ambiguous` ou `Missing` n’est pas synchronisée automatiquement. Sélectionnez une ligne ambiguë puis `Associer un candidat` pour mémoriser le choix. Le bouton `Restaurer le dernier backup` vérifie le hash du PDF courant avant d’appliquer la restauration et sauvegarde l’état courant. Un nouveau fichier Word nécessite un scan explicite avant d’être surveillé ; cela évite toute association implicite. La résolution détaillée d’annotations sera ajoutée sur un prochain jalon. Fermer la fenêtre la masque dans la zone de notification lorsqu’elle est disponible ; utiliser `Quitter` dans le menu du tray pour arrêter complètement l’application.

## Limite d’environnement

PySide6 et pywin32 ne sont pas installés dans l’environnement de développement courant. Le module UI reste importable sans ces paquets et le lancement retourne une instruction d’installation lisible au lieu d’une traceback technique.

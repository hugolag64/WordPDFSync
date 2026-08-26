# WordPdfSync

WordPdfSync est un moteur local qui migre les annotations d’un PDF de révision vers une nouvelle exportation depuis Word. Il est conçu pour garder Word comme source éditable et le PDF comme document annotable vivant, sans upload ni analyse distante.

## Jalon actuel : moteur de migration

Ce premier jalon est indépendant de l’interface, du watcher et de l’automatisation Word. Il fournit :

- extraction PDF et indexation des mots avec géométrie ;
- matching exact, normalisé et fuzzy avec score explicable ;
- migration des highlights, underline, strikeout et commentaires simples ;
- rapport JSON avec états `Migrated`, `NeedsReview`, `Orphaned`, `Unsupported` et `Conflict` ;
- validation du PDF après écriture ;
- backup, hash SHA-256, remplacement atomique et rollback.

## Installation de développement

Sur Windows 10/11 x64 avec Python 3.11 ou plus récent :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
```

Pour utiliser l’interface Windows, installer l’extra `windows-ui` :

```powershell
.\scripts\setup.ps1
```

Puis lancer :

```powershell
.\scripts\run.ps1
```

Pour une utilisation par double-clic, lancer `WordPdfSync.bat` à la racine du projet. Il installe automatiquement l’environnement manquant, puis ouvre l’interface Windows. Le dernier dossier analysé est mémorisé et rouvert automatiquement s’il existe encore. L’historique des synchronisations et les chemins des backups sont conservés dans `%LOCALAPPDATA%\WordPdfSync` et consultables depuis le bouton « Historique et backups ».

Vérifier l’installation :

```powershell
pwsh -File scripts\verify_migration.ps1
```

## Export Word COM

L’adaptateur Word ouvre le document en lecture seule, désactive les macros et exporte un PDF temporaire avec `ExportAsFixedFormat`. Sur Windows avec Word Desktop, installer l’extra optionnel :

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev,windows]"
```

Le composant refuse un fichier source instable, un PDF invalide ou une sortie déjà existante. Il ne modifie jamais le document Word. Word reste le moteur prioritaire ; LibreOffice peut servir de fallback local optionnel si Word COM est indisponible. Le moteur effectivement utilisé est retourné dans le résultat de synchronisation et affiché par l’interface. Voir [le guide Word COM](docs/word-com-export.md) pour le contrat Python, les codes d’erreur et les limites. Ce jalon ne lance pas encore le watcher et ne remplace pas le PDF courant.

## Watcher et conflits

Le watcher local détecte les modifications `.docx` par polling, ignore les fichiers temporaires Word et regroupe les sauvegardes rapprochées avec un debounce. Avant remplacement, `PdfConflictGuard` vérifie le SHA-256 du PDF courant et lève `ConflictError` si le fichier a changé. Voir [le guide watcher](docs/watcher-conflicts.md). Le déclenchement automatique du pipeline complet sera ajouté dans un service ultérieur.

## Historique local SQLite

La base locale conserve les projets, associations Word/PDF, runs, quatre hashes par run, résultats d’annotations, backups et conflits. Elle reste hors ligne, préserve les chemins Unicode et annule les transactions incomplètes. Voir [le guide de l’historique SQLite](docs/sqlite-history.md).

## Synchronisation manuelle

Le service de synchronisation assemble l’export Word, la migration des annotations, la détection de conflit, le backup et le remplacement atomique. Il est indépendant de l’interface et du watcher, qui pourront l’appeler sans dupliquer la logique. Voir [le guide du service de synchronisation](docs/sync-service.md).

Une commande manuelle est disponible avec `wordpdfsync.cli sync`; elle retourne un résultat JSON et peut générer un rapport HTML détaillé avec `--report-html`.

## Scan et associations

Le scanner récursif recense les documents d’un projet et propose les associations Word/PDF sans modifier les fichiers. Les doublons et associations incertaines sont explicitement marqués `Ambiguous`. Voir [le guide du scanner](docs/project-scanner.md).

## Interface Windows

Une fenêtre PySide6 permet de choisir un projet, consulter les associations, résoudre les candidats ambigus, restaurer un backup et déclencher une synchronisation sans bloquer l’interface. La zone de notification permet la pause/reprise et l’activation explicite du démarrage Windows ; la surveillance automatique détecte les sauvegardes Word après debounce. Voir [le guide de l’interface Windows](docs/windows-ui.md).

## Build portable et installateur

Le build PyInstaller et le modèle Inno Setup sont disponibles dans [la documentation de packaging](docs/packaging.md). Le build produit un dossier portable `dist\WordPdfSync` sans supprimer l’historique local lors d’une désinstallation.

## Utilisation du moteur

Le CLI prend l’ancien PDF annoté et le nouveau PDF exporté depuis Word. Il écrit un nouveau PDF et un rapport séparé :

```powershell
.\.venv\Scripts\python.exe -m wordpdfsync.cli migrate old.pdf new.pdf `
  --output migrated.pdf `
  --report migration-report.json
```

Le code retour vaut `0` si la migration est complète, `2` si des annotations sont à vérifier, et `1` si le PDF est invalide ou si la migration échoue.

## Sécurité des fichiers

Le moteur pur travaille en mémoire. La couche transactionnelle vérifie le hash du PDF courant, crée un backup avant remplacement, refuse les changements externes et restaure la version précédente en cas d’échec. L’ancien PDF reste intact si le nouveau PDF est corrompu. There is no cloud upload.

Le projet ne modifie jamais le document Word, ne lance aucune macro, ne supprime aucune annotation et n’effectue aucun cloud upload. Les temporaires applicatifs sont limités à `%LOCALAPPDATA%\\WordPdfSync\\temp`.

## Limites connues

Les documents scannés sans couche texte, annotations propriétaires, signatures, formulaires complexes, appearance streams Acrobat non copiables et contextes textuels ambigus peuvent être classés `NeedsReview`, `Orphaned` ou `Unsupported`. L’application conserve le backup et fournit une explication au lieu de déplacer une annotation silencieusement.

La conservation exacte des appearance streams et des threads de commentaires doit encore être validée sur des PDF réels annotés dans Acrobat.

## Documentation

- [Spécification d’architecture](docs/superpowers/specs/2026-08-26-word-pdf-sync-design.md)
- [Plan du moteur de migration](docs/superpowers/plans/2026-08-26-word-pdf-sync-migration-engine.md)
- [Décision sur les bibliothèques PDF](docs/technical-decisions/pdf-library.md)
- [Guide du moteur de migration](docs/migration-engine.md)

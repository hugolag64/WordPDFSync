# Service de synchronisation

`SyncService` assemble les composants locaux déjà validés pour synchroniser une paire Word/PDF. Il ne dépend pas de l’interface graphique et pourra donc être appelé par le watcher, une commande manuelle ou un contrôleur Qt.

## Flux

Le service :

1. prend un snapshot hashé du Word et du PDF courant ;
2. exporte Word vers un fichier temporaire via le contrat `WordExporter` ;
3. vérifie que Word n’a pas changé pendant l’export ;
4. migre les annotations vers le nouvel export ;
5. vérifie le conflit juste avant l’installation ;
6. crée le backup puis remplace atomiquement le PDF, ou crée le premier PDF ;
7. enregistre le run, les résultats, les mappings, le backup et les conflits dans SQLite ;
8. met à jour la baseline uniquement après une installation réussie.

## Utilisation interne

```python
from pathlib import Path

from wordpdfsync.storage import HistoryRepository
from wordpdfsync.sync import SyncRequest, SyncService
from wordpdfsync.word import ComWordExporter

with HistoryRepository(Path("history.sqlite3")) as history:
    outcome = SyncService(
        history,
        ComWordExporter(),
        Path(".pdfsync/backups"),
    ).synchronize(
        SyncRequest(
            project_id="...",
            pair_id="...",
            word_path=Path(r"C:\Cours\Cardiologie.docx"),
            pdf_path=Path(r"C:\Cours\Cardiologie.pdf"),
        )
    )
```

`Completed` indique une migration complète. `CompletedWithWarnings` signifie que le PDF a été remplacé mais qu’une ou plusieurs annotations restent à vérifier. `Conflict` conserve le fichier externe et `Failed` laisse le PDF courant intact.

## Déclenchement manuel

Une commande CLI appelle le même service :

```powershell
.\.venv\Scripts\python.exe -m wordpdfsync.cli sync `
  --database "$env:LOCALAPPDATA\WordPdfSync\history.sqlite3" `
  --project-id "..." `
  --pair-id "..." `
  --word "C:\Cours\Cardiologie.docx" `
  --pdf "C:\Cours\Cardiologie.pdf" `
  --backup-dir "C:\Cours\.pdfsync\backups" `
  --report-html "C:\Cours\.pdfsync\reports\Cardiologie.html"
```

Le résultat JSON est conçu pour être affiché tel quel par l’interface. `--report-html` génère un rapport lisible avec les scores, candidats et explications échappés. Les codes retour sont `0` pour `Completed`, `2` pour `CompletedWithWarnings`, `3` pour `Conflict` et `1` pour `Failed`.

Les tests utilisent un exporteur simulé : aucune installation de Word n’est nécessaire pour valider le workflow. L’export Word réel reste soumis à la présence de Word Desktop et de l’extra `windows`.

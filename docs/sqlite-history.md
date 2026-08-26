# Historique SQLite local

WordPdfSync conserve les métadonnées de synchronisation dans une base SQLite locale. Cette couche ne dépend ni de Word, ni de l’interface, ni du watcher, et n’envoie aucune donnée vers un service distant.

## Initialisation

```python
import os
from pathlib import Path

from wordpdfsync.storage import HistoryRepository

with HistoryRepository(Path(os.environ["LOCALAPPDATA"]) / "WordPdfSync" / "history.sqlite3") as history:
    project = history.create_project("Mon cours", Path(r"C:\Cours"))
```

La base est créée automatiquement et migrée vers le schéma courant. Les migrations sont versionnées avec `PRAGMA user_version`, exécutées transactionnellement et protégées par `foreign_keys=ON`.

## Données conservées

Le schéma v1 contient les projets, documents, associations Word/PDF, runs, annotations, mappings, backups, conflits et paramètres. Un run conserve les quatre hashes SHA-256 (ancien/nouveau Word et ancien/nouveau PDF), son statut, sa durée et son erreur éventuelle.

Les statuts de fin sont `Completed`, `CompletedWithWarnings`, `Conflict` et `Failed`. Un run interrompu reste dans son dernier état afin d’être identifié lors d’une reprise.

Les chemins sont stockés en Unicode tels quels. Les écritures utilisent des paramètres SQLite et les groupes d’écriture sont annulés intégralement si une exception survient.

## Limites et rétention

La base ne contient ni le texte complet des cours, ni le contenu des PDF, ni les données d’authentification. Elle contient seulement les chemins, hashes, états, scores et détails JSON nécessaires à l’audit local.

Aucune suppression automatique n’est exécutée par le repository : l’historique et les backups restent disponibles jusqu’à une politique de rétention explicite de l’application ou à la suppression manuelle de la base. La base doit être sauvegardée avec le reste des données locales si l’historique est important.

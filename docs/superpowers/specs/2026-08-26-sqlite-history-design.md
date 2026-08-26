# Historique SQLite — spécification

Date : 2026-08-26  
Statut : approuvée pour implémentation  
Plateforme cible : Windows 10/11 x64

## Objectif

Ajouter une couche SQLite locale qui conserve les projets surveillés, les associations Word/PDF, les runs de synchronisation, les snapshots d’annotations, les mappings, les backups et les conflits. Cette couche ne lance aucune opération métier et ne dépend ni de Word, ni du watcher, ni de Qt.

## Principes

- SQLite est ouvert avec `foreign_keys=ON`, un `row_factory` nommé et des transactions explicites.
- Le schéma est versionné avec `PRAGMA user_version` et chaque migration s’exécute dans une transaction.
- Les chemins sont stockés en Unicode tels quels ; la normalisation ne sert qu’aux comparaisons métier.
- Chaque run conserve les quatre hashes SHA-256 : ancien/nouveau Word et ancien/nouveau PDF.
- Les résultats d’annotation sont persistés avec leur état, score, marge, détails JSON et erreur éventuelle.
- Les logs et messages ne stockent jamais le texte complet d’un cours ni le contenu d’un PDF.
- Les écritures utilisent des paramètres SQLite, jamais une interpolation de valeurs utilisateur.

## Schéma initial

Le schéma version 1 contient :

- `projects` : racine surveillée, nom et paramètres JSON ;
- `documents` : chemins Word et métadonnées ;
- `word_pdf_pairs` : association validée Word/PDF et baseline ;
- `sync_runs` : état, durée, erreur et quatre hashes ;
- `annotations` : snapshot d’une annotation connue ;
- `annotation_mappings` : résultat et candidates d’un matching ;
- `backups` : chemins, hashes, tailles et dates restaurables ;
- `conflicts` : chemin, hash attendu/observé et résolution ;
- `settings` : préférences locales clé/valeur.

Les tables liées utilisent des clés étrangères et des index sur chemins, dates de run et états. Les suppressions en cascade sont limitées aux enfants d’un projet explicitement supprimé ; un run terminé et ses backups restent consultables.

## API repository

`HistoryRepository(db_path: Path)` ouvre/crée la base et applique les migrations. L’API fournit :

```python
create_project(name: str, root_path: Path) -> ProjectRecord
upsert_document(project_id: str, word_path: Path, pdf_path: Path | None) -> DocumentRecord
start_run(pair_id: str, hashes: RunHashes) -> SyncRunRecord
finish_run(run_id: str, status: str, error: str | None = None) -> SyncRunRecord
record_annotation(run_id: str, annotation: AnnotationRecord) -> None
record_mapping(run_id: str, mapping: MappingRecord) -> None
record_backup(run_id: str, backup: BackupRecord) -> None
record_conflict(run_id: str, conflict: ConflictRecord) -> None
list_runs(pair_id: str, limit: int = 50) -> tuple[SyncRunRecord, ...]
```

Les dataclasses retournées sont immuables. Les méthodes valident les identifiants non vides, les limites positives et les statuts connus avant écriture.

## Reprise et intégrité

Un run est créé dans l’état `Started` avec ses hashes initiaux. Il devient `Completed`, `CompletedWithWarnings`, `Conflict` ou `Failed` à la fin. Une fermeture du processus laisse le run dans son dernier état et permet au service suivant de l’identifier comme incomplet sans supprimer de données.

Les transactions sont courtes et atomiques : une erreur d’écriture annule toutes les lignes du groupe courant. Une lecture d’historique ne modifie jamais la base.

## Critères d’acceptation

1. Une base vide est migrée automatiquement vers la version 1.
2. Les relations Word/PDF et les runs sont persistés avec les quatre hashes.
3. Les annotations, mappings, backups et conflits sont reliés au run parent.
4. Une exception pendant un groupe d’écriture provoque un rollback SQLite.
5. Les données Unicode et les chemins Windows sont relus sans perte.
6. Une base existante reste lisible après réouverture du repository.
7. Les tests n’écrivent que sous `tmp_path` et n’utilisent aucun fichier utilisateur.

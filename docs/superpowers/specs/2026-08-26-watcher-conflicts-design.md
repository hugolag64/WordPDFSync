# Watcher et détection de conflits — spécification

Date : 2026-08-26  
Statut : approuvée pour implémentation  
Plateforme cible : Windows 10/11 x64

## Objectif

Détecter les modifications de documents Word dans un dossier local, ignorer les fichiers temporaires générés par Word, regrouper les événements rapprochés et fournir une garde de hash pour empêcher toute écriture si le PDF courant a changé pendant un export.

Ce jalon ne lance pas encore le pipeline complet de synchronisation, ne manipule pas SQLite et ne dépend pas de l’interface. Il fournit des composants déterministes que le futur service de synchronisation pourra appeler.

## Choix d’implémentation

Le MVP utilise un polling configurable plutôt que des événements OS directs. Chaque scan compare les chemins de fichiers Word, leur taille et leur `mtime_ns`. Cette stratégie est portable, facile à tester et suffisamment robuste pour le premier service ; l’implémentation pourra être remplacée par ReadDirectoryChangesW sans changer les contrats publics.

## Contrats

Le module `watcher.models` expose :

- `FileChangeKind` : `Created`, `Modified`, `Deleted` ;
- `WatchEvent` : chemin, type de changement et timestamp monotone ;
- `FileState` : chemin, taille et `mtime_ns`.

`PollingWatcher(root: Path, extension: str = ".docx")` expose `scan() -> tuple[WatchEvent, ...]`. Le premier scan établit la baseline et ne produit pas d’événement. Les scans suivants produisent les créations, modifications et suppressions de documents Word, triées par chemin.

`is_ignored_word_file(path: Path) -> bool` ignore les noms temporaires Word commençant par `~$`, ainsi que les extensions `.tmp`, `.asd`, `.wbk` et `.bak`. Les chemins sont comparés sans distinguer la casse.

`DebounceQueue(delay_seconds: float)` expose `push(event: WatchEvent) -> None` et `ready(now: float | None = None) -> tuple[WatchEvent, ...]`. Pour un chemin donné, seul le dernier événement est conservé. Un événement devient prêt après une période silencieuse complète ; les résultats sont triés par chemin.

Le module `safety.conflicts` expose `PdfConflictGuard` :

```python
class PdfConflictGuard:
    def snapshot(self, pdf_path: Path) -> str: ...
    def assert_unchanged(self, pdf_path: Path, expected_sha256: str) -> None: ...
```

Une différence de hash lève `ConflictError` avec un message sans contenu PDF. Les fichiers absents ou illisibles sont également refusés. Le remplacement atomique existant reste la dernière garde ; ce composant permet au service de vérifier le PDF juste avant l’écriture.

## Flux cible

```text
PollingWatcher.scan
        ↓
filtre Word temporaire
        ↓
DebounceQueue.ready
        ↓
attente wait_for_stable_file
        ↓
snapshot SHA-256 du PDF courant
        ↓
export Word + migration
        ↓
PdfConflictGuard.assert_unchanged
        ↓
atomic_replace_pdf
```

Le service appelant décidera plus tard s’il traite une suppression, une création ou une modification ; ce jalon ne lance aucun export automatiquement.

## Critères d’acceptation

1. Le premier scan ne déclenche pas de synchronisation.
2. Une modification de taille ou de `mtime_ns` produit un événement `Modified`.
3. Les fichiers Word temporaires sont ignorés.
4. Plusieurs événements rapprochés pour le même chemin deviennent un seul événement après debounce.
5. Les événements prêts sont déterministes et triés.
6. Une modification du PDF entre snapshot et remplacement produit `ConflictError`.
7. Les tests n’écrivent que dans `tmp/` et ne dépendent d’aucun watcher Windows réel.

# Watcher local et conflits PDF

Ce jalon ajoute un watcher par polling pour les documents Word locaux. Le premier scan établit une baseline silencieuse ; les scans suivants détectent les créations, modifications et suppressions de fichiers `.docx` à partir de leur taille et de leur `mtime_ns`.

## Filtrage et debounce

Les fichiers temporaires Word commençant par `~$`, ainsi que les extensions `.tmp`, `.asd`, `.wbk` et `.bak`, ne déclenchent jamais d’événement. Les événements sont immuables et triés par chemin.

La file de debounce conserve uniquement le dernier événement de chaque chemin et attend une période silencieuse avant de le rendre disponible. Elle absorbe ainsi les multiples événements produits pendant une sauvegarde Word ou une synchronisation locale.

Le polling est volontairement indépendant des événements OS : il est déterministe, testable sans Windows et remplaçable plus tard par ReadDirectoryChangesW sans changer le contrat de service.

## Garde de conflit PDF

Avant un export ou une migration, le service peut prendre un snapshot SHA-256 du PDF courant. Juste avant le remplacement atomique, `PdfConflictGuard.assert_unchanged` recalcule le hash. Une différence, une absence ou une lecture impossible lève `ConflictError` et interdit l’écrasement du PDF actif.

Cette garde complète `atomic_replace_pdf`, qui vérifie également le hash, crée le backup et restaure la version active si une étape échoue. Les messages de conflit ne contiennent pas le contenu du PDF.

## Limites du jalon

Le watcher ne démarre pas Word, ne lance pas automatiquement la migration, ne persiste pas les jobs dans SQLite et ne présente aucune notification UI. Le futur service d’orchestration enchaînera le debounce, `wait_for_stable_file`, l’export Word COM, la migration PDF, la garde SHA-256 et le remplacement transactionnel.

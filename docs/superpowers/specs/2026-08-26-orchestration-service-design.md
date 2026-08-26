# Service d’orchestration de synchronisation

Date : 2026-08-26  
Statut : approuvée pour implémentation

## Objectif

Assembler les composants déjà validés en un workflow local déclenchable manuellement et réutilisable par le futur watcher et l’interface Windows : export Word, migration des annotations, vérification de conflit, backup, remplacement atomique et journal SQLite.

## Frontière

Le service ne connaît ni Qt, ni les événements filesystem, ni Google Drive. Il reçoit une paire Word/PDF déjà associée. Le scan récursif et la résolution des associations restent des services séparés.

## Flux nominal

1. Vérifier et hacher le Word et le PDF courant.
2. Exporter Word vers un fichier PDF temporaire avec `WordExporter`.
3. Vérifier que le Word n’a pas changé pendant l’export.
4. Créer un run SQLite avec les quatre hashes.
5. Migrer les annotations de l’ancien PDF vers l’export.
6. Refuser le remplacement si le PDF courant a changé depuis le snapshot.
7. Valider, sauvegarder puis remplacer atomiquement le PDF courant.
8. Enregistrer résultats, mapping, backup ou conflit et terminer le run.
9. Mettre à jour la baseline de la paire seulement après remplacement réussi.

Si aucun PDF n’existe encore, le service installe l’export validé sans écraser un fichier apparu entre-temps. Il n’y a pas de backup à créer pour une première création.

## Sécurité

- Les fichiers temporaires sont créés dans un répertoire contrôlé et nettoyés.
- Le service ne remplace jamais un PDF dont le hash ne correspond plus au snapshot.
- Un échec de migration ne remplace pas le PDF existant.
- Toute annotation non migrée reste dans le rapport et l’historique ; elle n’est jamais supprimée silencieusement.
- Les erreurs d’export ou de fichier sont retournées dans un résultat lisible et ne doivent pas faire tomber le watcher.

## Contrat de sortie

`SyncOutcome` contient le statut, le run éventuel, le rapport de migration, le résultat de remplacement et un message d’erreur. Les statuts sont ceux de l’historique SQLite : `Completed`, `CompletedWithWarnings`, `Conflict` et `Failed`.

## Évolutions prévues

Le futur watcher appellera le même service après stabilisation du Word. L’UI pourra afficher `SyncOutcome` et relire les détails depuis SQLite sans dépendre de l’implémentation des composants PDF ou Word.

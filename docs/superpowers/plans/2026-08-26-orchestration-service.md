# Service d’orchestration — plan d’implémentation

**Objectif :** fournir une synchronisation manuelle atomique d’une paire Word/PDF déjà associée.

## Tâches

1. Définir les contrats `SyncRequest` et `SyncOutcome`.
2. Étendre le repository avec lecture et mise à jour de baseline de paire.
3. Implémenter le workflow d’export, migration, conflit, backup et journalisation.
4. Tester les chemins nominal, première création, échec de migration et conflit.
5. Documenter l’utilisation et ajouter un script de vérification sans Word réel.
6. Exécuter toute la suite, publier la branche puis intégrer localement dans `master`.

## Contraintes

- Pas de dépendance UI ou watcher.
- Pas de force-push.
- Toute modification de fichier critique doit passer par les primitives de sécurité existantes.
- Les tests utilisent des faux exporters et des PDF de fixture.

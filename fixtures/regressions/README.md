# Fixtures de régression

Ce dossier documente le format des cas de régression du moteur de migration.

Chaque cas complet peut contenir :

- `old.pdf` : PDF courant contenant les annotations ;
- `new.pdf` : nouvelle exportation Word non annotée ;
- `expected_annotations.json` : statut, identifiant, score et propriétés attendus.

Les tests unitaires construisent actuellement les PDF synthétiques en mémoire pour garder le dépôt léger. Les cas exportés depuis Word et annotés dans Acrobat seront ajoutés ici après validation sur des fichiers réels ; ils ne doivent contenir aucune donnée de cours sensible.

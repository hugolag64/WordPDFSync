# Scanner et association de projets

Date : 2026-08-26  
Statut : approuvée pour implémentation

## Objectif

Fournir un scan récursif non destructif d’un dossier projet et proposer les associations Word/PDF nécessaires à l’activation de la surveillance.

## Règles

- Le scan ne crée, ne modifie et ne supprime aucun document utilisateur.
- Les fichiers Word temporaires (`~$`, `.tmp`, `.asd`, `.wbk`, `.bak`) sont ignorés.
- Les inclusions et exclusions sont exprimées relativement à la racine ou en chemins absolus.
- L’association priorise le même nom dans le même dossier, puis les dossiers PDF configurés, puis une correspondance récursive unique.
- Plusieurs candidats de score comparable produisent `Ambiguous`, jamais une sélection silencieuse.
- Aucun PDF n’est généré pendant le scan ; la création est une action séparée de synchronisation.

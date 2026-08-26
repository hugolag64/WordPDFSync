# Guide développeur — moteur de migration

## Contrat public

Le point d’entrée applicatif est :

```python
from wordpdfsync.migration.engine import MigrationEngine

report = MigrationEngine().migrate(old_pdf_bytes, new_pdf_bytes)
if report.output_pdf is not None:
    output_path.write_bytes(report.output_pdf)
```

`MigrationEngine` ne touche jamais au disque. Il extrait les annotations de l’ancien PDF, indexe les deux documents, construit les ancres, classe les candidates, écrit les annotations migrées et valide le résultat.

## Résultats

Chaque annotation ancienne reçoit un résultat. `Migrated` contient une candidate validée et ses QuadPoints cibles. `NeedsReview` conserve les candidates et leurs scores. `Orphaned` signale qu’aucun passage sûr n’a été retrouvé. `Unsupported` indique que le type n’est pas pris en charge par le MVP.

Le JSON ne contient pas les pages complètes du cours. Il contient l’identifiant, le type, le statut, le score, le nombre de candidates et l’explication du score.

## Convention géométrique

Le domaine utilise des coordonnées top-origin pour faciliter la comparaison avec pdfplumber. Les annotations PDF sont lues et écrites en coordonnées PDF bottom-origin uniquement dans `annotation_reader.py` et `annotation_writer.py`. Toute modification de cette convention doit mettre à jour les tests de QuadPoints.

## Ajouter un backend PDF

Un backend doit produire les mêmes `AnnotationSnapshot`, `PageTextIndex`, `TextSpan` et `Quad` que le backend de référence. Le matcher et le validateur ne doivent pas importer la bibliothèque concrète. Toute nouvelle capacité doit être démontrée par une fixture et un test de round-trip.

## Exécuter les vérifications

```powershell
.\.venv\Scripts\python.exe -m pytest -q
pwsh -File scripts\verify_migration.ps1
```

La vérification complète construit des PDF synthétiques, exécute le CLI et relit le PDF produit. Les fixtures lourdes, documents utilisateur, backups et logs ne doivent pas être commités.

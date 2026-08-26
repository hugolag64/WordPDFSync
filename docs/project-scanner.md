# Scanner de projets et associations Word/PDF

Le scanner parcourt une racine de projet sans modifier les fichiers. Il renvoie les Word et PDF détectés ainsi qu’une proposition explicable pour chaque document Word.

## Priorité des associations

1. même nom normalisé dans le même dossier (`Certain`, score 1,00) ;
2. même nom dans un dossier PDF configuré (`Certain`, score 0,95) ;
3. même nom trouvé récursivement une seule fois (`Certain`, score 0,85) ;
4. nom suffisamment proche (`Ambiguous`, score inférieur) ;
5. candidats de score comparable (`Ambiguous`) ;
6. aucun candidat (`Missing`).

Les caractères Unicode sont normalisés uniquement pour comparer les noms ; les chemins retournés restent inchangés. Les fichiers Word temporaires créés par Word sont ignorés. Les dossiers inclus/exclus peuvent être relatifs à la racine ou absolus.

Le scan ne génère jamais automatiquement de PDF. Une proposition `Ambiguous` ou `Missing` doit être validée par l’utilisateur avant de créer ou mémoriser une association.

## Exemple

```python
from pathlib import Path

from wordpdfsync.scanner import ProjectScanConfig, ProjectScanner

result = ProjectScanner().scan(
    ProjectScanConfig(
        root_path=Path(r"G:\Mon Drive\Médecine"),
        exclude_dirs=(Path("Archives"),),
        pdf_dirs=(Path("PDF"),),
    )
)

for association in result.associations:
    print(association.status.value, association.word_path, association.selected_pdf)
```

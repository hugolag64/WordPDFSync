# Export Word COM vers PDF

Ce jalon ajoute l’adaptateur local qui exporte un document Word vers un PDF temporaire avant la migration des annotations. Il nécessite Microsoft Word Desktop sur Windows 10/11 ; l’export ne fonctionne pas avec Word Online et ne lance pas LibreOffice.

## Installation Windows

Depuis la racine du projet :

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev,windows]"
```

Le module pywin32 est une dépendance optionnelle. Le moteur PDF pur et les tests de CI restent importables sans Word et sans pywin32.

## Garanties de sécurité

ComWordExporter crée une instance Word isolée et configure Word pour rester invisible, silencieux et sans mise à jour d’écran. L’automatisation force la désactivation des macros avant l’ouverture du fichier.

Le document est ouvert en lecture seule, sans ajout aux fichiers récents, puis exporté avec ExportAsFixedFormat. WordPdfSync ne sauvegarde jamais le document source, ne le modifie pas et ne l’écrase pas.

Le fichier source doit être stable : taille et date de modification doivent rester identiques pendant les échantillons configurés. La sortie est un chemin temporaire distinct du PDF courant et un PDF invalide est refusé après relecture avec pypdf.

## Contrat Python

```python
from pathlib import Path

from wordpdfsync.word import ComWordExporter

result = ComWordExporter().export(
    Path("cours.docx"),
    Path(r"%LOCALAPPDATA%\WordPdfSync\temp\export-unique.pdf"),
)
print(result.output_pdf, result.output_size)
```

Le service appelant doit créer un nom de sortie unique dans le dossier temporaire contrôlé. L’export refuse de remplacer un fichier existant.

## Erreurs destinées à l’interface

- Word absent ou impossible à démarrer : WORD_UNAVAILABLE ;
- document absent ou encore écrit : SOURCE_NOT_FOUND ou SOURCE_NOT_STABLE ;
- ouverture refusée : DOCUMENT_OPEN_FAILED ;
- export Word interrompu : EXPORT_FAILED ;
- sortie absente : OUTPUT_MISSING ;
- PDF invalide : OUTPUT_INVALID ;
- sortie déjà présente : OUTPUT_EXISTS.

Les messages restent génériques et ne contiennent pas le texte du document ni une page complète. Une sortie PDF invalide est conservée sous le chemin temporaire fourni pour faciliter le diagnostic local.

## Vérification

Les tests utilisent un faux runtime COM et de faux objets Word. Ils vérifient le mode lecture seule, la désactivation des macros, les arguments d’export, le PDF relu, ainsi que la fermeture du document et de l’application en cas de succès ou d’erreur.

Un export réel doit être validé sur la machine cible avec la version Office utilisée, les polices disponibles et des documents représentatifs. L’absence de Word est un résultat attendu sur une machine de CI : elle est signalée explicitement comme Word absent, sans faire échouer l’import du package.

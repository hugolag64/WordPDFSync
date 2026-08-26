# Décision technique — bibliothèques PDF

Date : 2026-08-26  
Jalon : moteur de migration PDF  
Probe : `tools/pdf_capability_probe.py`

## Décision

Le moteur utilise des adaptateurs séparés :

- `pypdf` pour lire les dictionnaires PDF, écrire les annotations standard et effectuer les validations structurelles ;
- `pdfplumber` pour extraire les mots, leurs bounding boxes et l’ordre de lecture utile au matching ;
- `pikepdf` pour les opérations PDF bas niveau et les sauvegardes contrôlées ;
- PyMuPDF reste un adaptateur optionnel à évaluer sur les documents Word réels si la géométrie de caractères ou les textes tournés l’exigent.

Le matching ne dépend d’aucune bibliothèque : il consomme des modèles de domaine immuables. Cela permet de tester les signatures et scores sans PDF ni UI.

## Méthode de validation

Le probe crée un PDF d’une page en mémoire avec ReportLab, lui ajoute un highlight, une underline, une strikeout et une note, puis relit les bytes avec pypdf et pikepdf. Aucun fichier utilisateur n’est lu ou modifié.

Commande :

```powershell
.\.venv\Scripts\python.exe tools/pdf_capability_probe.py
```

Résultat mesuré dans l’environnement du 2026-08-26 :

```json
{
  "pdfplumber": {
    "available": true
  },
  "pikepdf": {
    "annotation_object_access": true,
    "available": true,
    "safe_bytes_save_roundtrip": true,
    "version": "10.12.0"
  },
  "pymupdf": {
    "available": false
  },
  "pypdf": {
    "annotation_count": 4,
    "appearance_stream_present": false,
    "contents_roundtrip": true,
    "custom_color_roundtrip": true,
    "highlight_quadpoints_roundtrip": true,
    "nm_roundtrip": true,
    "opacity_roundtrip": true,
    "strikeout_builder": false,
    "underline_builder": false,
    "version": "6.16.2"
  }
}
```

## Comparaison des capacités

### pypdf

La documentation officielle montre la lecture des annotations via `/Annots`, `/Subtype`, `/Rect` et `/QuadPoints`, ainsi que la création de highlights avec des QuadPoints. Le probe confirme les QuadPoints, les couleurs, l’opacité, le contenu et `/NM` sur le runtime installé. La version installée n’expose pas de classes haut niveau `Underline` et `StrikeOut`, donc ces types doivent être construits par dictionnaire PDF bas niveau.

Le probe ne trouve pas d’appearance stream généré automatiquement pour le highlight. Le writer doit donc soit générer une appearance valide, soit conserver explicitement l’ancienne appearance quand sa copie vers le nouveau document est sûre. Une migration ne sera jamais déclarée fidèle uniquement parce que le dictionnaire a été écrit.

Références : [lecture des annotations](https://pypdf.readthedocs.io/en/latest/user/reading-pdf-annotations.html), [ajout des annotations](https://pypdf.readthedocs.io/en/latest/user/adding-pdf-annotations.html).

### pdfplumber

pdfplumber expose les mots avec leurs coordonnées et s’appuie sur pdfminer.six. Il convient à l’index texte du MVP et permet de reconstruire des rectangles par mot et par ligne. Les transformations de coordonnées PDF et pdfplumber doivent rester dans un helper testé ; aucune position ne doit être comparée directement sans conversion.

pdfplumber n’est pas le writer d’annotations. Il est utilisé uniquement pour l’extraction et l’indexation.

### pikepdf

pikepdf donne accès aux objets PDF bas niveau, aux pages et aux structures d’annotations. Le probe confirme la lecture d’un PDF annoté et la sauvegarde de bytes. Sa sauvegarde protège un chemin existant avec un fichier temporaire, mais elle consolide les mises à jour incrémentales en un PDF non incrémental. Cela impose de conserver un backup et de traiter le PDF comme une nouvelle version complète.

pikepdf ne remplace pas le validateur : chaque output doit être relu après écriture et testé sur les propriétés d’annotation et le rendu.

Référence : [API principale et save](https://pikepdf.readthedocs.io/en/latest/api/main.html).

### PyMuPDF

La documentation officielle fournit l’extraction `words`/`rawdict`, les QuadPoints pour highlights multilignes, les couleurs, l’opacité, les métadonnées, les popups et les relations `In Response To`. C’est un excellent candidat pour les cas de géométrie avancée et les textes tournés.

PyMuPDF/MuPDF est distribué sous AGPL ou licence commerciale. Il ne devient donc pas une dépendance obligatoire du binaire tant que le choix de licence n’est pas arrêté. L’adaptateur pourra être benchmarké séparément dans un environnement où cette licence est acceptable.

Références : [annotations](https://pymupdf.readthedocs.io/en/latest/annot.html), [extraction du texte](https://pymupdf.readthedocs.io/en/latest/recipes-text.html), [FAQ licence](https://pymupdf.readthedocs.io/en/latest/faq/index.html).

## Conséquences

- Les annotations MVP sont représentées par des modèles propres à WordPdfSync, jamais par des objets de bibliothèque exposés à la logique métier.
- La conservation exacte d’une appearance stream Acrobat reste une propriété à démontrer avec fixtures Acrobat réelles.
- Les couleurs, l’opacité, les QuadPoints, les commentaires simples et les identifiants `/NM` sont des propriétés critiques du validateur.
- Les annotations non recréables sont classées `Unsupported` et restent présentes dans le PDF ancien et l’historique.
- La licence des dépendances redistribuées doit être incluse dans le packaging, notamment pikepdf/MPL-2.0, qpdf/Apache-2.0 et pypdf/BSD-3-Clause.

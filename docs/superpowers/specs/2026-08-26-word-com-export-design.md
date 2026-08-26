# Word COM Export — spécification

Date : 2026-08-26  
Statut : approuvée pour implémentation  
Plateforme cible : Windows 10/11 x64 avec Microsoft Word Desktop

## Objectif

Ajouter un adaptateur local qui ouvre un document Word en lecture seule et produit un PDF temporaire via `Document.ExportAsFixedFormat`. Cet adaptateur ne modifie jamais le document source et expose des erreurs structurées afin que le service de synchronisation puisse distinguer Word indisponible, fichier instable, ouverture refusée, export échoué et PDF produit invalide.

Le composant reste indépendant de l’interface Qt, du watcher, de SQLite et du moteur de matching. Il fournit uniquement un PDF exporté et un contrat d’erreur consommable par les jalons suivants.

## Contrat public

Le module `word.contracts` expose :

```python
class WordExporter(Protocol):
    def export(self, source_docx: Path, output_pdf: Path) -> WordExportResult: ...
```

`WordExportResult` contient le chemin Word source, le chemin PDF produit, les tailles des fichiers et la durée d’export. Les chemins sont des `Path` locaux et aucun contenu du document n’est placé dans le résultat ou dans les logs.

`WordExportError` contient un code de type `WordExportFailure` et un message utilisateur en français. Les codes MVP sont `SOURCE_NOT_FOUND`, `SOURCE_NOT_STABLE`, `WORD_UNAVAILABLE`, `DOCUMENT_OPEN_FAILED`, `EXPORT_FAILED`, `OUTPUT_MISSING`, `OUTPUT_INVALID` et `OUTPUT_EXISTS`.

## Adaptateur COM

`ComWordExporter` utilise une instance Word isolée créée par `DispatchEx("Word.Application")`. Le runtime COM est chargé paresseusement afin que l’import du package reste possible hors Windows et que les tests CI n’aient pas besoin de Word.

Avant l’ouverture, l’adaptateur configure l’instance :

- `Visible = False` ;
- `DisplayAlerts = 0` ;
- `ScreenUpdating = False` ;
- `AutomationSecurity = 3` (`msoAutomationSecurityForceDisable`) pour empêcher l’exécution de macros.

Le document est ouvert avec `ReadOnly=True`, `AddToRecentFiles=False`, `ConfirmConversions=False`, `Revert=False` et `NoEncodingDialog=True`. L’export appelle `ExportAsFixedFormat` en PDF, pour tout le document, sans ouverture automatique, puis le résultat est relu avec pypdf et doit contenir au moins une page.

Le document est fermé dans un bloc `finally` avec `SaveChanges=0`, puis l’instance Word est quittée avec `SaveChanges=0`. Une erreur de fermeture ne masque pas l’erreur principale. Le fichier PDF invalide reste présent pour diagnostic sous le chemin temporaire fourni par l’appelant.

## Stabilité et fichiers temporaires

`wait_for_stable_file` vérifie qu’un fichier existe et que sa taille et son `mtime_ns` restent identiques pendant un nombre configurable d’échantillons consécutifs. Le sommeil et la fonction `stat` sont injectables pour des tests déterministes. Le service appelant reste responsable de choisir un chemin temporaire unique sous `%LOCALAPPDATA%\\WordPdfSync\\temp` et de ne jamais utiliser le PDF courant comme sortie directe.

L’export refuse un chemin de sortie déjà existant afin d’éviter un écrasement implicite. Le dossier parent doit être créé ou contrôlé par l’appelant.

## Isolation testable

Le code ne référence pas `win32com` au niveau module. Un `ComRuntime` injectable fournit `initialize`, `create_application` et `uninitialize`. Le runtime réel encapsule les imports `pythoncom` et `win32com.client`; les tests utilisent un faux runtime et de faux objets Word pour vérifier les propriétés, les arguments COM, l’ordre de fermeture et les erreurs.

## Limites explicites

- Word Desktop doit être installé et activable par l’utilisateur Windows ; LibreOffice n’est pas utilisé par ce jalon.
- Le rendu PDF dépend de la version Office, des polices disponibles et des paramètres Word.
- L’adaptateur ne tente pas de réparer un document corrompu et ne modifie pas les liens Word/PDF.
- Ce jalon n’orchestre pas encore le watcher, le debounce, SQLite, la transaction de remplacement ni le moteur de migration ; il produit seulement le nouveau PDF vérifié.

## Critères d’acceptation

1. Un document existant est exporté sans modification et le PDF est lisible.
2. Les propriétés Word empêchent l’UI, les alertes et les macros pendant l’automatisation.
3. Un fichier instable, Word absent, une ouverture refusée ou un export échoué produit un code d’erreur explicite.
4. Un PDF absent, vide ou invalide est refusé.
5. Le document et l’application Word sont toujours fermés après succès ou exception.
6. Les tests passent sur une machine sans Word grâce au runtime injectable.

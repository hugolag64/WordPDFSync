# WordPdfSync — spécification d’architecture

Date : 2026-08-26  
Statut : conception approuvée pour planification  
Plateforme cible : Windows 10/11 x64

## 1. Objectif

WordPdfSync maintient l’association entre un document Word éditable et son PDF de révision annotable. Après une modification du `.docx`, l’application exporte une nouvelle version PDF dans un fichier temporaire, retrouve les annotations de l’ancienne version par leur ancrage textuel ou géométrique, valide la migration, puis remplace le PDF courant uniquement si l’opération est sûre.

Le Word reste la source éditable. Le PDF reste la version de révision. Le document Word source n’est jamais modifié, supprimé ou écrasé par l’application.

## 2. Décisions structurantes

### 2.1 Application locale

L’application est un exécutable Windows local, sans serveur, sans télémétrie, sans API cloud et sans analyse distante. Google Drive for Desktop reste entièrement responsable de la synchronisation : WordPdfSync ne manipule que les chemins locaux.

### 2.2 Backend PDF interchangeable

Le moteur expose des interfaces indépendantes de la bibliothèque PDF afin de pouvoir comparer plusieurs implémentations sur les fixtures et de remplacer un backend sans modifier le matching.

Le backend de référence du MVP est :

- `pypdf` pour l’inspection PDF, les dictionnaires d’annotations et la validation de structure ;
- `pdfplumber` pour l’extraction initiale des mots et de leur géométrie ;
- `pikepdf` pour les opérations bas niveau nécessitant la copie contrôlée d’objets PDF et une écriture protégée ;
- un adaptateur PyMuPDF sera benchmarké séparément pour les coordonnées de caractères, les textes tournés et les cas géométriques difficiles. Il ne sera pas une dépendance obligatoire tant que la licence AGPL ou commerciale n’aura pas été explicitement acceptée.

Ce choix privilégie la distribuabilité du binaire et la séparation des responsabilités. Les fixtures décideront si l’adaptateur PyMuPDF devient nécessaire pour une version ultérieure.

### 2.3 Politique de conservation

Chaque annotation ancienne reçoit un identifiant stable interne basé sur ses propriétés PDF et son ordre d’apparition. Pour chaque identifiant, le résultat est exactement l’un des états suivants :

- `Migrated` : une nouvelle annotation a été créée et validée ;
- `NeedsReview` : une ou plusieurs candidates existent mais le score ou l’écart entre candidates est insuffisant ;
- `Orphaned` : le texte ou l’objet d’ancrage n’a pas été retrouvé ;
- `Unsupported` : le type ou les propriétés ne peuvent pas être recréés fidèlement ;
- `Conflict` : le fichier source a changé pendant l’opération.

Aucun état ne permet la suppression silencieuse d’une annotation. L’ancienne annotation reste consultable dans l’historique et le PDF source reste sauvegardé avant remplacement.

## 3. Architecture logique

```mermaid
flowchart LR
    W[Document Word] --> F[File Watcher / mise à jour manuelle]
    F --> E[WordExporter COM lecture seule]
    E --> T[Nouveau PDF temporaire]
    T --> V1[Validation PDF]
    P[PDF annoté courant] --> X[AnnotationExtractor]
    P --> O[OldTextIndexer]
    T --> N[NewTextIndexer]
    X --> A[AnchorBuilder]
    O --> A
    A --> M[AnnotationMatcher + ConfidenceScorer]
    N --> M
    M --> V2[MigrationValidator]
    V2 --> C{Sûr et sans conflit ?}
    C -->|oui| B[Backup + manifeste transaction]
    B --> R[Remplacement atomique]
    R --> V3[Relecture et validation finale]
    C -->|non| H[Rapport / annotations à vérifier]
    V3 --> D[Historique SQLite]
    H --> D
```

Les couches sont séparées ainsi :

1. `domain` : modèles, états de job, règles et résultats de matching ;
2. `pdf` : extraction, indexation, génération de QuadPoints, écriture et validation ;
3. `word` : isolation COM et stratégie de fallback ;
4. `storage` : SQLite, hashes, backups, transactions et conflits ;
5. `services` : orchestration d’une synchronisation et surveillance ;
6. `ui` : fenêtres, modèles Qt, notifications et tray ;
7. `packaging` : scripts portables et installateur.

La logique métier ne dépend jamais directement des widgets Qt.

## 4. Flux de synchronisation

### 4.1 Déclenchement

Une sauvegarde Word déclenche un debounce configurable, par défaut de quelques secondes. Une mise à jour manuelle utilise le même pipeline. Le watcher ignore les fichiers temporaires Word et les événements qui ne correspondent pas au hash ou à la taille attendue.

Avant export, l’application attend que le `.docx` soit stable : taille et date inchangées pendant plusieurs contrôles espacés. Elle vérifie également que le chemin est accessible et que Google Drive ne signale pas un fichier encore en cours de synchronisation lorsqu’un tel signal est disponible.

### 4.2 Export

`WordExporter` ouvre le document en lecture seule dans une instance COM isolée ou réutilisable, invisible si possible, puis appelle `ExportAsFixedFormat` vers un chemin temporaire distinct du PDF courant. Il ne lance aucune macro, ne modifie pas le document et ferme/libère tous les objets COM.

Si Word est occupé, verrouillé ou indisponible, le job devient `WaitingForStability` ou `Failed` avec un message utilisateur compréhensible. L’export LibreOffice est un fallback optionnel et explicitement marqué comme rendu différent ; il n’est pas supposé être installé.

### 4.3 Extraction et ancrage

Pour chaque annotation du PDF courant, l’extracteur conserve :

- type `/Subtype` ;
- page, `/Rect`, `/QuadPoints` et rotation ;
- couleur brute `/C`, opacité `/CA` et propriétés d’apparence pertinentes ;
- `/Contents`, `/T`, `/M`, `/NM`, `/Subj`, flags ;
- popup et relation `/IRT` quand présentes ;
- dictionnaire brut et appearance stream quand leur copie est sûre ;
- état de support et raison explicable en cas de limitation.

Les highlights, underlines et strikeouts sont reliés au texte via le recouvrement des QuadPoints avec les mots/caractères de l’ancien PDF. Pour les notes simples, l’ancre combine le texte de la page proche de la note, sa position et ses métadonnées.

Chaque ancre contient une fenêtre de contexte avant/après, un heading voisin lorsque détectable, le texte normalisé et les signatures exactes et tokenisées. Le stockage local peut contenir ces extraits car ils ne quittent jamais le PC ; les logs ne contiennent pas les pages complètes.

### 4.4 Matching

Le moteur recherche les candidates dans cet ordre :

1. texte exact avec séquence de mots et géométrie compatible ;
2. texte normalisé Unicode, espaces et ponctuation ;
3. similarité de tokens et séquence fuzzy ;
4. contexte précédent/suivant ;
5. heading et bloc de texte ;
6. position et page comme signaux secondaires ;
7. ancre d’image ou de dessin seulement lorsqu’un fingerprint stable existe.

La page ancienne n’est jamais une clé primaire, car une insertion peut décaler toutes les pages. Un déplacement de paragraphe peut donc être retrouvé par le texte sans proximité géographique.

Le score est explicable, par exemple :

```text
texte exact                 +40
contexte précédent          +20
contexte suivant            +20
heading identique           +10
position/page compatible    +06
ambiguïté                   -20 à -40
```

Les coefficients et seuils sont des paramètres testés, pas des constantes cachées. La politique initiale est : score élevé et marge suffisante → migration automatique ; score intermédiaire ou candidates proches → `NeedsReview` ; aucune candidate → `Orphaned`.

Pour une phrase dupliquée, l’algorithme conserve toutes les candidates dans le rapport et refuse l’auto-migration si le contexte ne départage pas les occurrences.

### 4.5 Recréation

Les highlights, underlines et strikeouts sont recréés à partir de QuadPoints par ligne, jamais à partir d’un unique rectangle englobant. Les couleurs, opacité, flags, texte, auteur, dates et identifiants sont recopiés autant que le standard et le backend le permettent.

Les commentaires simples sont recréés avec leur contenu et leur relation à l’annotation parent. Les réponses complexes, annotations dessinées, stamps propriétaires, fichiers attachés, formulaires, signatures et appearance streams incompatibles sont conservés dans le rapport et classés `Unsupported` plutôt que simulés silencieusement.

### 4.6 Validation et remplacement

Avant remplacement, le validateur vérifie :

- que le nouveau PDF est lisible ;
- que toutes les annotations anciennes ont un résultat explicite ;
- que le nombre de migrations correspond aux annotations recréées ;
- que les propriétés critiques correspondent ;
- que le PDF relu après écriture contient bien les annotations attendues ;
- que la nouvelle version est différente et que ses hashes sont calculés ;
- que le PDF courant n’a pas changé depuis le snapshot initial.

Le remplacement utilise un fichier temporaire sur le même volume, un backup vérifié, puis un `replace` atomique. Si le PDF est ouvert dans Acrobat, l’opération passe à `WaitingForPdfUnlock`. Si le hash courant ne correspond plus au snapshot, aucun écrasement n’est effectué : une copie de conflit et un rapport sont créés.

## 5. Transactions, backups et récupération

Chaque job possède un manifeste contenant :

- chemin Word et PDF ;
- hash SHA-256 Word avant/après ;
- hash SHA-256 PDF avant/après ;
- identifiants de fichiers, timestamps et tailles ;
- état courant du job ;
- chemin du temporaire et du backup ;
- résultat par annotation ;
- erreur technique et message utilisateur.

Les états principaux sont `Idle`, `WaitingForStability`, `Exporting`, `ExtractingAnnotations`, `IndexingNewPdf`, `Matching`, `Validating`, `WaitingForPdfUnlock`, `Replacing`, `Completed`, `CompletedWithWarnings`, `Conflict` et `Failed`.

Au redémarrage, le gestionnaire recherche les manifestes incomplets, les temporaires et les backups existants. Il reprend ou annule de manière déterministe selon l’étape constatée, sans supprimer le PDF courant tant que l’intégrité de la nouvelle version n’est pas démontrée.

Les backups sont conservés dans un stockage applicatif local avec rétention configurable. Un rollback sauvegarde d’abord la version actuellement active, vérifie le backup choisi et effectue le même remplacement atomique.

## 6. Modèle SQLite

Le schéma initial contient :

- `projects` : dossiers surveillés et paramètres ;
- `documents` : fichiers Word détectés ;
- `word_pdf_pairs` : associations validées et baseline ;
- `sync_runs` : jobs, durées, états, hashes et erreurs ;
- `annotations` : snapshot des annotations connues ;
- `annotation_mappings` : candidate, score, détails et résultat ;
- `backups` : versions restaurables et hashes ;
- `conflicts` : conflits externes et résolution ;
- `settings` : préférences locales.

Les migrations SQLite sont versionnées et exécutées dans une transaction. Les chemins sont stockés en Unicode et normalisés uniquement pour comparaison, jamais pour remplacement de fichiers.

## 7. Support du MVP

Support automatique visé :

- Word vers PDF via Word Desktop ;
- highlight Acrobat ;
- underline ;
- strikeout ;
- commentaire simple ;
- insertion de texte avant une annotation ;
- insertion de pages ;
- changement de page ou déplacement de paragraphe ;
- mise à jour manuelle ;
- backup et rollback.

Support différé ou soumis à validation explicite : dessins Ink, stamps, pièces jointes, formulaires, signatures, annotations 3D/multimédia, commentaires avec threads complexes, PDF chiffrés et documents image-only.

## 8. Tests et fixtures

Les tests sont séparés en tests unitaires, intégration et système de fichiers. Le matcher est testable sans UI ni Word. Les fixtures synthétiques sont petites et versionnées sous forme de PDF, JSON attendu et éventuellement image de rendu.

Le minimum couvre :

1. PDF identique, 100 % conservé ;
2. ajout en fin ;
3. paragraphe ajouté au début ;
4. pages ajoutées au milieu ;
5. texte présent deux fois mais contexte distinct ;
6. duplication ambiguë ;
7. texte supprimé ;
8. image déplacée ;
9. image supprimée ;
10. PDF verrouillé dans Acrobat ;
11. modification concurrente ;
12. échec Word ;
13. PDF temporaire corrompu ;
14. crash à chaque étape transactionnelle.

Les validations PDF relisent le fichier après écriture et utilisent Poppler pour le rendu lorsque disponible. Les fixtures Acrobat réelles seront nécessaires avant de déclarer la conservation des apparences et commentaires comme fiable.

## 9. Sécurité et confidentialité

L’application :

- ne lance aucune macro ;
- ne modifie jamais le Word ;
- ne supprime pas d’annotation ;
- ne supprime pas le Word ;
- ne remplace pas un PDF sans backup et vérification ;
- n’envoie aucun contenu hors du PC ;
- limite les logs aux métadonnées nécessaires ;
- rédige les chemins et contenus sensibles lorsque cela est possible.

Les fichiers utilisateur sont ouverts avec des handles explicites et les temporaires sont créés dans un dossier contrôlé sous `%LOCALAPPDATA%\\WordPdfSync\\temp`. Le nettoyage des temporaires est limité à ce dossier et ne touche jamais les sources.

## 10. UI et exploitation

PySide6 sera utilisé pour une interface française, réactive et compatible avec le scaling Windows. Les opérations longues s’exécutent hors du thread UI ; les view models reçoivent des événements de progression et de changement d’état.

L’interface comprendra : tableau de bord, ajout de dossier, scan initial non destructif, associations ambiguës, synchronisation manuelle, détail d’un job, liste des annotations à vérifier, historique, backups et rollback. Le tray proposera surveillance, pause, reprise, ouverture, synchronisation et sortie.

Les messages destinés à l’utilisateur sont distincts des détails techniques. Un résultat typique sera : `PDF mis à jour — 40 annotations conservées, 2 à vérifier`.

## 11. Packaging

Le projet fournira :

- `.venv` et dépendances verrouillées ;
- `setup.ps1`, `run.ps1`, `test.ps1`, `build.ps1` ;
- `scripts/build_portable.ps1` produisant `dist/WordPdfSync/WordPdfSync.exe` ;
- un script d’installateur Windows séparé, avec raccourcis optionnels, démarrage optionnel et désinstallation propre ;
- les notices de licences des bibliothèques redistribuées.

Le build portable sera validé sur Windows avec Word installé, sans supposer que LibreOffice est présent.

## 12. Risques acceptés et limites explicites

La migration ne peut pas promettre une fidélité parfaite pour un PDF scanné, une annotation propriétaire ou une appearance stream incompatible. Dans ces cas, l’ancien PDF est conservé, l’annotation est signalée et le job devient `CompletedWithWarnings` ou `Failed` selon que le remplacement global reste sûr.

Le risque principal est l’ambiguïté sémantique : deux passages identiques ne peuvent pas toujours être distingués après une modification. La stratégie choisie est conservatrice : demander une vérification plutôt que déplacer silencieusement une annotation.

Le second risque est la compatibilité de rendu Word entre versions Office, polices et imprimantes. Les tests de matching s’appuient donc sur le texte et la géométrie du PDF réellement exporté, et non sur des positions Word supposées.

## 13. Jalons d’implémentation

1. Initialisation Git, dépendances, licence et benchmark PDF.
2. Fixtures, extracteur, index texte et matcher.
3. Écriture des quatre types MVP et validation post-écriture.
4. Transactions, backups, hashes, rollback et reprise après crash.
5. Export Word COM et diagnostic des dépendances.
6. Watcher, debounce, stabilité et conflits Google Drive/Acrobat.
7. SQLite, historique et rapports.
8. UI PySide6, onboarding et tray.
9. Tests réels Word/Acrobat, build portable et installateur.

Chaque jalon doit être testé et versionné séparément. Une fonctionnalité n’est pas considérée terminée parce qu’elle compile : le PDF produit doit être relu, rendu et inspecté.

# NiakVIO — feuille de route Brain-first vers les réparations réellement validées

## État directeur — 15 décembre 2026 (prioritaire sur le checkpoint du 19 novembre ci-dessous)

**Nature : feuille de décision exécutable, pas preuve de lecture ni permission de publication.** NiakVIO `main` observé à `9418b5b7644e74ad308f6254d3161925c0bacefe`, Brain externe épinglé à `9f2285206df129803517389cce817ec55b08b47b`. Census persisté #49398902805 sur une source plus ancienne : **98** recensés, **13** en `repairQueue`, **13** media-positive (12 historiques, 1 nouveau), **5** `FULL OK` au sens du census, mais aucune autorité de décodage natif global. **0 réparation provider nouvelle certifiée**. Les compteurs de census ne sont pas ceux du HEAD actuel ni une validation lecteur.

**Problème d'orchestration vérifié :** `brain-android-tv-emulator-feedback.yml` invoque `route_android_tv_emulator_feedback.py`, dont le contrat est `modelExecuted=false`, sans lancer Qwen. Certaines expériences HLS ont une voie de dispatch spéciale, mais une route TV `llm_repair` / `source_pinned_brain_causal_diagnosis` n'est pas, à elle seule, un appel LLM ni un transfert exécutable vers le Learning Lab. `brain-learning-lab.yml` possède séparément le démarrage du modèle et la génération. **Le P0 est cette jonction conditionnelle et observable**, pas le changement aléatoire de profils ni l'ajout d'un extracteur de plus.

### P0 quantifié — réconciliation des archives du 15 décembre

**Bilan mécanique réel** : deux jobs TV Purstream #49447486947 et Mugiwarastream #49435518896 avaient déjà terminé la classe instrumentée officielle en 12–14 minutes, puis la sortie GitHub est restée ouverte plus de **12 000 secondes** avant annulation. Les ZIP vidéo, les PixelCopy et les comptes de flux existent. **Le pipeline ne peut pas déclarer un provider non fonctionnel sur la seule conclusion CANCELLED du runner.** Les phases doivent rester distinctes.

1. **Harness, critère de sortie** : tous les processus de lecture de logs ont un propriétaire ou un FD shell ; aucun enfant `tee/tail` ne garde stdout ouvert. Les quatre suites TV/Mobile et les fallback sont corrigées ; le témoin unitaire reproduit fermeture et présence des marqueurs. **Preflight #49482765945 SUCCESS, non-régression #49482765990 SUCCESS** sur les mêmes bytes. Une seule nouvelle exécution officielle **Purstream #49483091874** a été déclenchée pour mesurer l'effet natif ; tant qu'elle n'a pas terminé, ne pas annoncer un gain chronométré confirmé. Prochaines campagnes TV exact-provider/exact-fixture plafonnées à **55 min**, sans altérer les parcours généraux.
2. **Lecteur, critère de sortie** : Purstream publié a 1 flux, READY, PixelCopy 720p, final stream Node/Android rapproché, mais 2 pistes audio Media3 supportées ne signifient pas menu/sélection UI ; sous-titres et identité du bon épisode restent à certifier. Mugi publié a 2 flux, READY, images réelles, mais join Node/Android manquant ; ne pas fusionner ces familles causales.
3. **Brain/Repair, critère de sortie** : Neko-Sama Learning #49451848369 a **1 appel Qwen, 1 guidance admise, 0 mutation provider acceptée, 0 provider proposal**, puis des essais Quick Lab `runtime_empty` ; deux profils advisor `priorOnly` ne constituent pas une mutation générée. Le prochain essai de Repair doit montrer des *bytes effectivement nouveaux compilés, rematérialisés et rejoués*, ou s'arrêter avec `0 réparation` et un motif causal enregistré. Aucun nouveau lot de 10 sans premier représentant démontré.

**Stop/go** : le flux de retour Android TV ne doit pas consommer des heures après l'écriture de la dernière preuve; la queue Brain ne doit pas s'autoqualifier « repair success » parce que le modèle a suggéré un profil. Les quatre manifests 5.21.194 et les JS publiés restent intacts.

### Tableau opérationnel unique (ordre strict des portes)

| Rang | File et représentant | État observé (source exacte à conserver) | Une seule prochaine action admissible | Critère de sortie / arrêt |
| --- | --- | --- | --- | --- |
| **P0-A** | **Harness / Purstream publié** | Trois archives NuvioTV : stream 1, READY, PixelCopy 720p, Media3 audio 2 supportés / 1 sélectionné, menu audio UI non confirmé ; HLS+Node↔Android cohérents. | Consommer le prochain test TV sur les **octets corrigés du banc**, contrôler titre/visibilité du menu audio, puis sous-titres, contenu correct et phase finale. Ne pas lancer LLM provider pour une dette UI. | `ui_audio_observed`, sélection réelle, sous-titres, identité et captures terminales ; sinon défaut `harness/client` nominativement enregistré, pas « provider cassé ». |
| **P0-B** | **Identité / Webflix publié** | Archive #49417091465 : 1 stream, READY et pixels 1080p, mais hash final Node↔Android non corrélé ; Brain TV `llm_repair` sans exécution modèle. | Différentiel source-pinned (URL entière si non sensible en mémoire volatile, origin/path et identifiant film/épisode séparément), puis discriminer rotation de signature vs média divergent. Ne pas modifier le provider sans contradiction réellement attribuée. | Join d'identité confirmé ou preuve d'écart causal ; `llm_repair` diagnostic seul ne vaut aucune progression. |
| **P0-C** | **Vraie réparation / représentant de `repairQueue`** | Dernier census : 13 cibles, parmi elles Neko-Sama et Anime-Sama ; les anciennes générations ne sont pas des correctifs certifiés. | Choisir **un seul** représentant sur sa panne reproduite sur source courante (priorité à celui qui fournit un frontier contrôlable) ; garantir le passage `TV proof → Learning/Qwen exécuté ou abstention motivée → stratégie/Bloc nouveau → compilation → bytes matérialisés → replay source-pinned`. Ne pas passer de `llm_repair` à `generatedByBrain=true` sans exécution observable. | 1 boucle complète démontrée avec verdict positif ou négatif persisté. Maximum **2 hypothèses nouvelles** par même signature sans nouvel indice discriminant ; ensuite différer cette famille et changer de représentant. |
| **P1** | **Transfert de compétence familiale** | Aucune réparation Brain validée à propager aujourd'hui. | Rejouer le même mécanisme sur **un sibling de même cause attestée**, avec négatifs précédents conservés ; puis seulement ouvrir un lot de 10. | Le sibling reproduit le gain et passe ses gates d'identité/lecture sans régression ; sinon pas de fanout. |
| **P2** | **Ressources externes réutilisables** | Bibliothèques connues mais non portées ni prouvées dans le runtime NiakVIO. | Trois oracles ciblés : yt-dlp Generic pour iframe/HTML statique ; CloudStream `ExtractorApi` pour hoster/lecteur ; Streamlink pour session/HLS/variantes. Pour chaque : fixture redacted source-pinnée, contrat transformable en Bloc Brain, résultat Node puis Android officiel. | Conserver seulement une capacité apportant un gain mesuré par rapport à la baseline, sans exécuter de JS distant ni contourner les règles de provenance et d'identité. |
| **P3** | **Scale 60 → 600–1 000+** | Objectif d'architecture, aucun chiffre de providers fonctionnels à cette échelle. | Cohortes par famille après P0/P1, écritures mémoire séquentielles, workers isolés, déduplication d'expériences. | Taux de réparation validée par famille, coût par succès, non-régression des quatre manifests et des clients ; jamais une activation pour remplir le quota. |

### Porte de passage obligatoire par run

**Observé → source exacte → propriétaire causal → modèle réellement exécuté (ou abstention explicite) → mutation générée → compilation → sélection → SHA des bytes appliqués → SHA des bytes rematérialisés → test sur ces bytes → identité et média terminal Android TV → non-régression → mémoire persistée → publication autorisée.**

Chaque étape est une valeur indépendante : `observed`, `diagnosed`, `model_executed`, `generated`, `compiled`, `selected`, `applied`, `rematerialized`, `replayed`, `native_decoded`, `identity_verified`, `audio_ui_verified`, `subtitle_ui_verified`, `certified`. Les valeurs non prouvées restent **false/unverified**, jamais déduites d'un workflow vert. Un essai termine avec **`0 réparation`** si `certified=0`, et conserve son premier étage bloquant + son fingerprint négatif.

**Budget anti-boucle :** au plus un représentant par signature à la fois, au plus deux nouvelles hypothèses causales sans gain, aucun nouveau test natif si aucune différence de candidat/harness/identité mesurable ; réutilisation des artefacts complets existants avant nouvelles dépenses d'émulateur. Ne pas laisser un candidat média déjà positif absorber toute la capacité des repairs réellement cassés.

### Vérifications au checkpoint du 15 décembre

- **Natif en cours et non validé :** Purstream #49447486947 (source `ca8c20237`) et Mugiwarastream #49435518896 (source `17737ee65`) avaient l'étape Android TV instrumentée en cours, **0 artefact publié à cette vérification**. Ces runs précèdent une partie des modifications ultérieures : verdict à attribuer au SHA exécuté.
- **Brain intégré testé :** #49449845403 (preflight), #49449845271 (mémoire), #49449845249 (non-régression), tous SUCCESS sur `b332edf85`. Cela prouve le routage Media3→`harness`, pas une réparation provider.
- **Catalogue courant au dernier census persisté :** `FULL OK=5`, `PARTIAL OK=3`, `CHAIN REACHED=20`, `DISABLED=26`, `NO PROOF=32` et autres états documentés. Ne pas associer `FULL OK` à « client officiel entièrement certifié » sans preuves terminales.

**Prochain verrou précis avant d'accélérer :** prouver que le retour d'une route TV nécessitant le modèle a effectivement un consommateur Learning avec provenance source/fixture/fingerprint, budget borné et résultat d'exécution ou d'abstention écrit. Corriger la jonction au niveau orchestration **avant** de lancer de nouveaux lots de 10. Le routage `harness` de Purstream doit rester non mutant.

### Références externes, usages strictement limités

- yt-dlp Generic : https://github.com/yt-dlp/yt-dlp/blob/master/yt_dlp/extractor/generic.py
- CloudStream ExtractorApi : https://github.com/recloudstream/cloudstream/blob/master/library/src/commonMain/kotlin/com/lagradost/cloudstream3/utils/ExtractorApi.kt
- Streamlink plugins : https://github.com/streamlink/streamlink/blob/master/docs/plugins.rst

---


> Baseline vérifiée le 19 novembre 2026. Ce document est une trajectoire avec portes de sortie mesurables, pas une déclaration de réparation ni une autorité de publication.

## Baseline et preuves

- Census le plus récent inspecté : `44609268223`, source SHA `0251d7dae8dd4b2e4d51ca2f2cb52862f64c09a9` : 111 providers, 5 `FULL OK`, 1 `PARTIAL OK`, 11 dans la `repairQueue`. Le census n'est **pas** une validation du HEAD plus récent.
- Fast Brain `44602295350` sur `20b9116e...` : 10 sélectionnés, 4 vagues sur 6, budget épuisé, 0 candidat/repair accepté, 0 validé, 5 progressions exploratoires précoces non promues. Le workflow vert atteste son exécution et la conservation des observations, pas des providers réparés.
- Family-frontier scheduler implémenté ultérieurement : un oracle par famille causale en absence de compétence trusted, puis fanout conditionné à une compétence validée (capability et failure family). Le test de 1000 providers prouve l'ordonnancement synthétique seulement.
- Native French-Manga `44567912230` : même master HLS signé observé d'abord 200 puis 403, résultat provider zéro et absence de lecture décodée prouvée. Le replay redacted `44600919814` récupère la signature. Le Brain route `llm_diagnose`, layer Core, mais `modelExecuted=false` et aucune mutation validée. Ce diagnostic est une hypothèse de causalité, pas une preuve que le Core en est la cause.
- `.github/workflows/brain-android-tv-emulator-feedback.yml` se limite explicitement à une route read-only diagnostic. `provider-fast-repair.yml` contraint le résultat aux mutations provider-locales : une observation attribuée au Core ne devient donc pas automatiquement une réparation du Core via ce chemin.
- Deuxième campagne family-frontier `44609250980` et replay TV `44610510286` étaient encore en cours au contrôle initial. Vérifier leurs verdicts par SHA exact avant mise à jour de ce document.

## Principes de planification

1. Un gate est acquis uniquement si la preuve et son SHA sont persistés. `FULL OK`, `CHAIN REACHED`, `CANDIDATE OK`, correction générée, bytes matérialisés et lecture décodée sont des états distincts.
2. Le choix de l'expérience dépend du **niveau causal** (Core, Brain, pipeline, provider, réseau, harness, client), non du seul nom du provider.
3. Dès qu'un profil exécuté n'apporte aucun gain de frontière vérifiable, il doit produire un négatif fingerprinté ; ne pas dépenser une nouvelle vague sur la même mutation/contexte sans hypothèse réellement nouvelle ou variation d'environnement démontrée.
4. Pas de fanout à 10, 60 ou 1000 providers sans un mécanisme représentatif prouvé ; chaque sibling reste soumis à ses propres gates current-byte, identité, terminal media et non-régression.
5. Les cases WAF, DNS, backend indisponible et environnement inconclusif restent hors mutation provider tant que la cause n'est pas prouvée.

## Priorités et portes de sortie

| Priorité | Livrable réel | Preuve de sortie obligatoire |
| --- | --- | --- |
| **P0 — arrêter la fausse progression** | Faire produire à chaque run un bilan unique par cause et famille : candidats générés/compilés/appliqués/rematérialisés/testés/validés, temps consommé, expériences nouvelles vs déjà négatives, statut exact du SHA et raison de non-progression. Empêcher l'amplification sans gain et conserver la dette hors de Learning si le sibling n'a pas été tenté. | Test de non-répétition sur mémoire négative réelle + run sur source actuelle ; une exécution avec 0 validé est enregistrée comme **0 réparation** et les frères non visités ne sont pas comptés comme échecs. |
| **P1 — fermer le circuit Brain ↔ Core/ProviderBase** | Prendre une observation native source-pinned, déterminer le propriétaire exact du doublon HLS (trace d'appel partagée), produire via Brain une proposition exécutable ciblant ce propriétaire, appliquer sur les vrais bytes, contrôler les fetch du master et les playlists enfants, puis retester avec le client officiel. Le routage `llm_diagnose` seul est insuffisant. | Une expérience Brain réellement générée, compilée, appliquée et matérialisée ; trace prouvant disparition de la cause observée **sans** désactiver la validation ; stream correct décodé (vidéo/audio/épisode) + non-régression. Si Core innocenté, réattribuer à la bonne couche avant correction. |
| **P2 — premier succès de réparation intégral** | Choisir l'oracle ayant le meilleur niveau de preuve parmi `french-manga`, `corsflix`, `nakios`, `sadisflix` (réévaluer après runs natifs). Corriger la vraie rupture, pas son symptôme ni un seul fixture. | Baseline cassée reproduite ; mutation Brain → compilation → sélection → application → rematérialisation SHA → media terminal décodé et identité correcte → non-régression → expérience positive durable + statut réconcilié au census sur la nouvelle source. |
| **P3 — couverture des familles** | Valider au moins un oracle pour terminal extraction, recherche/épisodes/identité, et mixed embed/transport seulement quand le transport est causalement provider-owned. Apprendre le nouveau Bloc/profil et la signature qui le déclenche. | Pour chaque famille : positif identifié, négatifs conservés, changement des bytes observé, test natif et régression d'un sibling distinct. Aucun transfert automatique par simple nom de domaine/statut. |
| **P4 — vague de cohortes** | Élargir à toute `repairQueue` courante, puis aux catalogues Global/VF avec rétention 10 JS et conservation des quatre manifests ; agents/workers isolés et fusion déterministe pour éviter des courses mémoire/publication. | Compteurs séparés `FULL OK`, `PARTIAL OK`, `CHAIN REACHED`, `blocked`, `disabled` par manifeste ; aucune promotion sans flux réel. La progression est le nombre de providers validés sur des nouveaux SHAs, pas les tentatives. |
| **P5 — échelle 600–1000+** | Généraliser l'ordonnancement des familles et Learning distribuée **après** P2/P3, avec coût/heure et taux de succès par famille, déclenchement incrémental par nouvelles signatures, barrières de persistance et contrôle de régression. | Test de charge du pipeline, conservation de la mémoire, absence de course et démonstration de réparation sur familles inconnues avec preuves jouables. Le test synthétique actuel de 1000 items ne suffit pas. |

## Cadence de décision

- Chaque campagne publie un **tableau de sortie** : `runId`, `sourceSha`, `currentMainSha`, `selected`, `processed`, `generated`, `compiled`, `applied`, `materialized`, `nativeValidated`, `accepted`, `newNegativeFingerprints`, `elapsedSeconds`, `owner`, `nextExperiment`. Si un compteur n'est pas instrumenté, indiquer `unavailable`, jamais zéro inventé.
- Quand 0 candidat est accepté, ne relancer le même profil que si la nouvelle observation ou le fingerprint montre une différence causale testable. Sinon : escalade Brain génération/Bloc, Core/harness ou transport selon le niveau responsable.
- Pendant l'exécution native et les CI, vérifier en parallèle code path, traces, artefacts, bytes et docs ; ne pas empiler de nouveaux jobs coûteux avec SHAs anciens.
- `MEMORY.md` et les banques Brain retiennent les causes et les expériences ; ce document reste le contrat de décision. Les nouveaux résultats doivent mettre à jour explicitement les gates P0–P5 sans réécrire l'histoire.

**Prochaine action déterminante :** faire aboutir **P1 et P2**. Tant que le pipeline ne sait pas transformer une preuve native en correction Brain appliquée et lue, augmenter de 10 à 1000 providers ne résout pas le problème.

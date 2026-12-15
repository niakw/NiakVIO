## 2026-12-15 — Différentiel Node origin/path rejoint le Brain et change le choix causal de preuve

- **Observation réelle précédente** : le différentiel 3 providers #49423482283 a constaté pour Mugiwarastream publié Global sur l'anime témoin `health-anime-95479-s1e1` : Node enrichi 2, minimal 2, URL exactes communes **0**, chemins `origin+pathname` communs **2**. Contrôle Purstream Global : 1/1, exact 1, chemin 1. Webflix VF : enrichi 0. Cela ne démontre ni les mêmes épisodes ni la présence de signatures d'URL : une query peut contenir un identifiant de saison/épisode.
- **Cause Brain** : `native_identity_context_relation.cjs` produit depuis la version précédente `originPathOverlap`, mais `emit_native_node_context_marker.py` supprimait ce compteur et `diagnose-native-reader.mjs` / `native-proof-debt.mjs` ne pouvaient pas différencier une même voie media à query variable d'un media situé sur un chemin distinct. La sélection de preuve se repliait sur `node_url_rotation_vs_native_final_media` même lorsque aucun chemin n'était commun.
- **Correction Brain, sans provider** : exporter uniquement `origin_path_overlap` numérique borné (ou `unavailable` pour anciens sidecars), valider les valeurs contre les nombres de flux Node, parser le champ sous la portée provider/fixture/sourceLog, et distinguer en `nativeProofDebtTasks` : `no_exact_overlap` avec chemin commun -> `node_url_rotation_vs_native_final_media` ; sans aucun chemin commun -> `node_native_final_media_receipt`. Les deux sont des outils de collecte de preuve **sans** autorité de lecture, d'identité, de réparation ou de publication.
- **Contre-exemple décisif** : deux URLs signées ou à query différentes mais un seul `origin+pathname` donnent `exactUrlOverlap=2` et `originPathOverlap=1` ; **le chemin ne peut pas être minoré par le nombre d'URLs exactes** (ensembles cardinalement distincts). Ne jamais exiger `originPathOverlap >= exactUrlOverlap`. Rejeter en revanche les négatifs, booléens, dépassements, contextes contradictoires et sources sans provenance ; ne jamais enregistrer les URLs, query, cookies ou tokens.
- **Validation** : étendre `tests/native_node_context_differential_test.cjs` (primitive, sidecar→marker→Brain, cas faux épisode même chemin) et `tests/native_proof_debt_test.mjs` (choix causal, bornes, aucune mutation). Les intégrer au preflight et au workflow de trois vrais providers ; verdict réel des CI attendu. Le run ciblé Android TV Purstream #49430900590 reste indépendant sur son code déjà épinglé, en exécution sans verdict à ce stade. **0 réparation native nouvellement certifiée**.

## 2026-12-15 — Correction du test Bash validée ; native ciblé Purstream v95 déclenché

- Premier `BRAIN - Native Evidence Preflight #49430041262` rouge **à cause du nouveau test** `native_tv_instrumentation_scope_test.py` : extraction incorrecte du sélecteur fallback à cause d'une indentation différente, entraînant l'exécution accidentelle du fragment Gradle dans le test. Aucune preuve de panne Android TV ni provider dans ce rouge.
- Réparation du test sur `92e9d97bbff2dd730cbf6b64cea76a3d8f1c3565` : extraction robuste de la borne de commande `timeout` ; `BRAIN - Native Evidence Preflight #49430509962` **SUCCESS** avec `NATIVE_TV_INSTRUMENTATION_SCOPE_OK targeted_generated_class_only=true full_baseline_unchanged=true`, `Provider Non-Regression Gate #49430509950` **SUCCESS**. Toute l'instrumentation utilisateur NiakVIO reste présente, le runtime officiel inchangé.
- Déclencheur natif v95 : provider **Purstream publié Global**, fixture `health-tv-1396-s1e1` (Breaking Bad S01E01), Android TV officiel, lecture et preuve Media3, sélection ciblée de `NiakvioNativeCorpusTvTest`. Nouveau SHA de ce trigger attendu dans les logs ; CI seule ne démontre ni l'usage runtime de la classe filtrée ni la lecture. Ne pas attribuer les anciennes campagnes non filtrées à la nouvelle source.
- **État produit : 0 réparation native nouvellement certifiée**, identité et audio/sous-titres attendus. Aucune mutation provider, ProviderBase ou des quatre manifests.

## 2026-12-15 — Correctif causal du périmètre d'instrumentation native Android TV

- **État réel** : les runs publiés Webflix VF #49417091465, Purstream Global #49411212771 et Purstream Global Media3 #49426679600 étaient tous encore à l'étape `Execute six works across every provider in isolated Android TV emulator` sans artefact de lecture disponible. Pas de preuve de réparation supplémentaire.
- **Cause harness vérifiée indépendamment** : `scripts/run_native_corpus_tv_suite.sh` et `scripts/run_native_catalog_fallback_tv.sh` appelaient `:app:connectedFullDebugAndroidTest` **sans argument de classe**. Le HEAD officiel NuvioTV `7834d93280d2b39320858faf71c38258caa0617b` fournit déjà **39 fichiers Kotlin sous app/src/androidTest/**, incluant benchmark, stress, et tests de services. Le programme cible produit `com.nuvio.tv.core.plugin.NiakvioNativeCorpusTvTest` ; le Gradle task large peut lancer les classes upstream étrangères avant que le banc n'enregistre une preuve NiakVIO. Cela constitue une perte de fidélité/budget d'observation possible, pas la preuve que tous les blocages passés viennent de ce défaut.
- **Correctif minimal autorisé par `automation/native-human-ux-policy.json`** : lorsque la campagne est précisément ciblée sur un provider (ou le fallback certifie un seul provider), passer `-Pandroid.testInstrumentationRunnerArguments.class=com.nuvio.tv.core.plugin.NiakvioNativeCorpusTvTest` au même `connectedFullDebugAndroidTest`. Garder tous les méthodes `@Test` du corpus, le vrai `PluginManager`, l'écran lecteur et les preuves HLS/PixelCopy/identité, sans modifier production NuvioTV, OS, réseau, permissions ni les budgets. Le census large `declared-type/all/fixture` conserve sa configuration précédente sans filtre.
- **Validation** : test comportemental dédié `tests/native_tv_instrumentation_scope_test.py` exécute les sélecteurs Bash sur les quatre identités providers et les modes non ciblés, vérifie la classe générée, la commande Gradle et l'absence de filtre dans le census large ; `bash -n` sur les deux scripts. Test ajouté au preflight natif. La première exécution réelle sur ce nouveau code est nécessaire pour mesurer la correction ; **0 réparation native nouvellement certifiée**.

## 2026-12-15 — Persistance Brain des pistes Media3 natives, source-pinned et en lecture seule

- **Défaut causal observé dans le code** : `diagnose-native-reader.mjs` exposait depuis `98290ed32d` la divergence entre pistes du lecteur Media3 officiel et boutons Compose, mais `ingest_brain_android_tv_emulator.py` ne transportait **aucun de ces diagnostics vers Learning**. Les prochaines réparations auraient pu répéter les mêmes hypothèses sans récupérer l'observation antérieure.
- **Correction Brain/Learning** : ajouter `sourceLogIndex` sur les observations lecteur + piste, corréler **client=tv + provider + fixture + type + index + source-log**, exiger la sélection réelle de l'application, une extraction positive et un lecteur `ready` dont le format vidéo a été observé. Seuls les comptes numériques bornés/cohérents, les langues ISO assainies, les états Media3 et les familles de divergence UI sont conservés dans `nativeTvMedia3TrackEvidence`. Une preuve incomplète peut contribuer au diagnostic négatif, jamais à la certification ; pas d'URL, token, cookie ou changement de provider.
- **Apprentissage** : inclure la classe d'observation dans `causal_reader_history_family` pour retenir un représentant par famille, plutôt que d'effacer une divergence de menu sous dix `ready` génériques ; filtrer les expériences historiques au même contrat de provenance/absence d'autorité.
- **Non-régression dédiée** : le test `tests/native_tv_media3_track_ingest_test.py` rejette faux client, mauvais index/log, identité étrangère, compteurs incohérents, langue malveillante, disparition des pistes, redondance contradictoire et mutation implicite ; contrôle également la reprise des expériences après `merge`. Le préflight Brain en exécute le contrat.
- **Statut** : le nouveau run officiel NuvioTV Purstream Global #49426679600 a atteint l'exécution Android TV mais n'avait pas encore produit de verdict au dernier contrôle. Les runs historiques Webflix #49417091465 et Purstream #49411212771 étaient également encore actifs ; ne pas leur attribuer le code actuel. **0 réparation certifiée.** Maintien des quatre manifests et de ProviderBase inchangés.

## 2026-12-15 — Observer Media3 : garde contre fausses pistes, requalification Purstream réelle

- Correctif de robustesse post-préflight : le Brain refuse de diagnostiquer une liste audio TV défaillante à partir d'une unique piste audio par défaut. Il exige au moins **deux formats audio supportés**, un format sélectionné et des nombres cohérents (selected ≤ supported ≤ formats). Même contrôle de cohérence pour les textes. Les pistes `tracks_pending`, compteurs malformés et données contradictoires restent non conclusives. Deux témoins supplémentaires ont été ajoutés dans `tests/native_tv_media3_track_observer_brain_test.cjs`. Aucun affaiblissement du contrôle de saison/épisode, lecteur ou identité.
- Première version `f1c6714` : BRAIN Native Evidence Preflight #49425946685 SUCCESS (codegen Kotlin, test synthétique Brain Media3, pipeline), Provider Non-Regression Gate #49425946504 SUCCESS, Visual Replay #49425946674 SUCCESS. **CORE Finalize Accepted Release #49425946439 FAILED** car trois clients officiels présentent `contract_review_required` sur des fichiers métier. Ce blocage reste actif ; ne pas accepter automatiquement des contrats upstream non audités.
- Déclencheur natif version 94 sur la **version publiée Purstream Global**, fixture `health-tv-1396-s1e1`, candidat temporaire désactivé : nouvel observer read-only Media3 sur le vrai NuvioTV officiel, avec test sur le même SHA que le trigger. Les tests précédents Purstream #49403029565 / #49411212771 et Webflix #49417091465 restent historiquement séparés de cette instrumentation. Le workflow peut être bloqué par compilation ou réseau ; seul son artefact natif permet un verdict.
- **Réparations native nouvellement certifiées : 0.** Aucun fichier provider JS, ProviderBase ni manifest de production modifié.

## 2026-12-15 — TV official Media3 track observer (source-pinned, non certifiant)

- **Cause prioritaire** : le run Purstream Global #49403029565 avait démontré 720p, PixelCopy et jointure HLS/identité, mais l'UI TV affichait 0 ligne audio, sous-titres observer_exception. Le HLS annonce des pistes sans prouver que le lecteur les expose ou peut les commuter. Les nouveaux runs native Webflix #49417091465 et Purstream #49411212771 étaient toujours en cours au dernier contrôle ; ce correctif n'est PAS présent dans leurs anciens SHA.
- **Correction Brain/harness générique** : le codegen NuvioTV lit en lecture seule `PlayerView.player.currentTracks` sur le thread UI **dans la même activité officielle qui rend PixelCopy**, uniquement après le lecteur. Il vérifie `COMMAND_GET_TRACKS`, borne groupes/formats, consigne séparément les nombres de formats audio/texte exposés, supportés et sélectionnés, les codes langue ISO et un état explicite (observed, tracks_pending, missing, etc). Aucun Player supplémentaire, aucun changement de piste, aucune requête réseau. Les valeurs sont dans le `FIELD_NATIVE_PLAYER` déjà scopé provider/fixture/route/index, et ne remplacent pas les états UI réels.
- **Chaîne vers Brain** : `diagnose-native-reader.mjs` produit `nativeTvMedia3TrackDiagnostics`, avec `audioUiObserverGap` si une piste Media3 est effectivement sélectionnée mais que l'observateur UI trouve zéro, et `subtitleUiObserverGap` si un format texte existe mais aucune ligne de sous-titres n'est visible. État de lecteur non prêt, piste manquante, comptage invalide et observation `tracks_pending` n'accordent aucun faux statut. Ces diagnostics ont `proofAuthority=false`, `publicationAuthority=false`, `providerJsMutationAllowed=false`, `contentIdentityAuthority=false` et ne prouvent pas la sortie sonore ni la commutation de sous-titres.
- **Validation** : tests codegen + test de relecture Brain (cas positif, groupes non encore chargés, compteurs invalides, rejet des langues/URL non fiables) dans le preflight natif, à confirmer sur SHA de publication. Aucun provider JS, ProviderBase ni manifest de production modifié. **0 réparation native acceptée** tant que les tests natifs d'identité/UX ne l'attestent pas.

## 2026-12-15 — Cohorte réelle : recoupement chemin média validé dans Brain

- Run source-pinned **#49423482283**, parent 97ec8070c6de94a51bdebb3f011b6c7724beb639 : 3/3 jobs Node de diagnostic SUCCESS, aucune certification Android. Mugiwarastream publié Global : enriched=2, minimal=2, node identity matches=2, URL exactes communes=0, origin+pathname communs=2. Purstream publié Global : enriched=1, minimal=1, URL exactes=1, origin+pathname=1. Webflix publié VF : enriched=0, minimal NOT RUN, pas d'inférence de panne native. Aucune URL, host ou hash média retenu.
- L'expérience `hist-2026-12-15-node-session-url-drift-positive-native-cohort` est maintenant persistée dans les DEUX magasins historiques consommables par le Brain (`automation/brain-historical-experience-seed.json`, `automation/brain-repair-experience.json`) comme historical-prior-only. Sa famille distingue URL complète changeante d'un chemin commun, tout en rappelant qu'un même chemin de lecteur peut servir un épisode différent selon les paramètres.
- Verdict : hypothèse de paramètres de session renforcée pour Mugi (sans établir leur rôle exact), témoin stable Purstream, Webflix courant négatif Node. Reprise native Webflix #49417091465 et Purstream #49411212771 toujours non concluantes à la dernière consultation. 0 réparation native acceptée ; aucune publication ni provider patch.

## 2026-12-15 — Diagnostic différentiel des chemins média entre sessions Node

- Provenance : cohorte source-pinned #49422741207, Webflix VF Node enrichi 0 et minimal non exécuté, Mugiwarastream publié Global Node 2/2 mais 0 URL exactes communes, Purstream publié Global Node 1/1 avec 1 URL exacte commune. Aucun de ces compteurs ne certifie une lecture native ni un épisode.
- Nouveau fait diagnostic calculé en mémoire dans scripts/native_identity_context_relation.cjs : intersection de (origin,pathname) hachés localement, sans query/fragment et sans conserver les hashes ni leurs composants ; expose SEULEMENT un compteur originPathOverlap dans le sidecar et le log du workflow. Des URL /watch?v=S01E01 et /watch?v=S02E05 donnent le même origin+path : ce compteur NE certifie donc JAMAIS l'identité de saison/épisode, ni une URL native. Le Brain peut comparer cet indice aux différences d'URL exactes sans dégrader le garde de validation.
- Workflow source exact re-déclenché par le code et son test adversarial. Aucun JS provider ni les quatre manifests modifiés, réparation native certifiée 0. Une prochaine collecte reste distincte d'un verdict Android TV.

## 2026-12-15 — Cohorte ciblée contexte Node sur vrais médias positifs

- Le workflow BRAIN - Native Node Context Differential bascule de cinq fixtures historiques sans nouveau verdict média vers une cohorte source-pinned de 3 providers avec lecteur natif positif/candidat : Webflix (Breaking Bad S01E01, VF publié), Mugiwarastream (Jujutsu Kaisen S01E01, Global publié baseline), Purstream (Breaking Bad S01E01, Global publié). La différence candidat/baseline de Mugiwara reste une limite de preuve : ce workflow ne teste PAS la version candidate.
- Le workflow fournit explicitement manifest par fixture : vf/manifest.json pour Webflix, manifest.json pour les deux autres. Même JS source-pinned dans les deux modes Node enrichi/minimal ; 3 workers bornés par 18 minutes, sans mutation provider, sans transport URL brut persisté, sans pouvoir Android TV ou publication.
- Contrat dans tests/native_provider_worker_context_differential.test.cjs : matrice, scopes et consommation effective du manifeste propres aux trois cas. Les anciennes preuves restent historiques ; tout nouvel échec de workflow doit être distingué des résultats natifs déjà observés.

## 2026-12-15 — Priorité Brain : différentiel de contexte avant rotation d'URL native

- Observation source-pinned : Webflix VF publié, NuvioTV #49405865647, Breaking Bad S01E01 : lecteur READY 1080p, 1 flux réel et 2 images PixelCopy, mais node_native_stream_hash_unmatched. Le sidecar Node exact provider produit 1 flux avec contexte enrichi, 0 avec contexte minimal ; son écart de contexte n'explique pas à lui seul l'URL native différente.
- Correction Brain, sans changement provider/client : engine_v2/src/native-proof-debt.mjs choisit maintenant official_vs_node_request_context pour la famille node_native_stream_hash_unmatched uniquement si un empty_context authentifié comporte enrichedCount>0 et minimalCount===0. Cela étend la règle qui couvrait déjà native_stream_not_observed. Une comparaison absente, invalide, en échec ou deux ensembles non vides ne déclenchent pas ce choix. Le différentiel sert à prioriser une collecte de preuve, jamais à certifier l'identité ni à autoriser une mutation provider.
- Contre-tests : tests/native_proof_debt_test.mjs couvre le vrai schéma Webflix, les diagnostics invalides/absents et tous les interdits d'autorité. Contrôle CI à réaliser sur les octets publiés ; aucune nouvelle réparation certifiée attribuable à cette mutation.

## 2026-12-14 — Closed-loop diagnostic pour candidats ProviderBase source-qualifiés

La chaîne Brain comporte maintenant trois origines disjointes : (1) mutation générée par Brain/LLM (`generatedByBrain=true`) ; (2) correction source-owned d'une famille compilée, `catalogue-json-anime-seasons-v1` ; (3) **candidat déterministe ProviderBase rematérialisé**, qualifié au préalable par un TestBench indépendant et *non attribuable au LLM*. La troisième origine était rejetée comme `candidate origin not recognized` pendant les feedbacks réels Mugiwarastream #49407999710 et #49408015088.

Le module `scripts/ingest_qualified_providerbase_native_candidate.py` exige des SHA-256 **identiques** entre `native-candidate-remat-proof.json` et `automation/provider-remat-qualified-candidates.json`, la baseline publiée distincte et attestée, un contexte source officiel exact, `generatedByProviderBase=true`, `generatedByBrain=false`, des drapeaux publication/mutation/natif tous à `false`. Le parcours natif est observé dans les logs *sanitisés* par ses receipts de chargement baseline, SHA candidat exécuté, compte des flux, restauration des octets, lecteur READY, et raison de blocage identité. Le nouveau registre `automation/native-providerbase-candidate-history.json` ne stocke ni URL média signée, ni headers, ni tokens, ni droit de publication. Les fausses origines restent rejetées ; le code legacy LLM et source-family ne change pas.

Pour les sorties terminées avant ce correctif, `scripts/recover_qualified_providerbase_native_feedback.py` autorise le reimport **sans relancer NuvioTV**, à partir de la requête bornée `.github/triggers/brain-providerbase-native-recovery.json` et d'un artefact natif GitHub unique non expiré. L'API du run atteste dépôt, SHA de l'événement, statut terminé et identité de l'artefact ; source qualification et ledger refusent les mismatches et doublons. L'import #49410459007 a réellement persisté Mugiwarastream, 2 flux, player READY 1080p, `node_native_stream_hash_unmatched`, **0 certification**. Le preflight #49410829064 et la non-régression #49410829152 sont verts ; ce sont des tests d'architecture et d'attribution, pas des tests du bon épisode.

Le contre-exemple Webflix est indépendant : le **provider déjà publié VF** dans `vf/manifest.json` a lu un média direct 1080p de 3500 s avec deux vraies captures officielles dans #49405865647, mais la jointure de l'identité indépendante Node/native a échoué elle aussi pour des SHA de flux divergents. Le prochain changement correct est un mécanisme de preuve d'origine de l'épisode dans la **même exécution native** ; ne pas rendre le contrôle de jointure permissif simplement parce que la vidéo ou un filename semble correspondre. Purstream publié possède déjà une jointure HLS+identité positive, mais garde une vraie dette UI audio et sous-titres. Les quatre manifests, les providers publiés, et l'évaluation stricte ne sont pas modifiés par l'apprentissage.

## Android TV native URL origin compatibility (2026-12-14)

A source-owned catalogue adapter checking that a configured HTTPS authority has the root pathname must account for the official NuvioTV Java URL polyfill (`java.net.URL.path` produces empty string for a bare origin) as well as Node WHATWG URL (`/`). The generic source-family adapter accepts only empty-or-slash root, still rejects non-root path, query, fragment, unsafe origin or content/episode mismatches. An executed differential on the same authored JavaScript must show baseline zero, candidate positive source coordinates, and non-root negative; this is a harness result, not a native-video or publisher proof. The two original native zero-stream candidates are superseded diagnostic inputs, not repaired providers.

## Brain family candidate negative-replay guard (2026-12-14)

**Closed-loop negative provenance:** `automation/native-source-family-candidate-history.json` is diagnostic-only, but it contains official-TV, source-owned experiments with exact `candidateJsSha256`, upstream-source SHA-256, provider, work/season/episode, byte matching, returned count and restoration. `prepare_native_candidate_remat.py` now checks that history *after a new candidate has actually been generated*, before expensive native staging. A record suppresses a replay only if it matches all identities and contains `source-owned-candidate-runtime-attested`, `native_zero_stream`, integer zero count, three positive runtime byte/result/restoration checks, and all authority/decoder/functional certification flags false. The root ledger must have the expected authority and forbidden flags false.

This stops identical bytes under the same evidence even when a documentation commit changed `main`; it does **not** suppress a new generated candidate hash, different fixture or new upstream source. Untrusted ledgers fail closed. A duplicate causes an explicit guard failure containing the previous native run ID, never a false successful repair. The guard does **not** yet choose a replacement strategy, which must follow from enriched TMDB-vs-source-stage evidence. The client runtime and all production manifests remain unchanged.

**Sanitized request taxonomy:** exact official TMDB origin provides `tmdb_metadata`, `tmdb_episode` or `tmdb_other`; independently a source path ending in `/search.json` yields the existing `search_path_hint`. These are network response observations, not proof of correct series matching, source episode resolution, stream playback or provider ownership.

## Native anime zero-stream failure: evidence stage attribution (2026-12-14)

A source-owned candidate that is byte-identical in the official NuvioTV Android TV PluginManager and returns zero streams is **not** a repaired provider. The 2026-12-14 `neko-sama` replay `49326759352` returned 0/5 native results despite 2 Node minimal candidates for Jujutsu Kaisen S01E01; official reader, episode identity, and decoded media were not reached. The persisted source-family ledger stores exact source/candidate SHA, native result count and restoration, and must remain diagnostic-only. It is not proof of Brain LLM generation, even when it uses a learned source-family Bloc.

**Stage attribution contract:** the official NuvioTV `PluginRuntime` injects the configured TMDB key and calls `getStreams(tmdbId, mediaType, season, episode)` positionally. Core TMDB fetches and provider catalogue fetches both appear as HTTP success in the existing sanitized log; a generic `2xx+json_object_prefix` cannot certify either stage. The native sanitizer now emits only privacy-safe enum hints `tmdb_metadata`, `tmdb_episode`, `tmdb_other` when the exact original hostname is `api.themoviedb.org` and the path matches an allowlisted TMDB route; host lookalikes cannot acquire Core identity. The Brain ingest and reader diagnosis allow those hints but treat them as **client-runtime unattributed**, with zero mutation or playback authority. No URL, token, cookie, Referer, media link, request body or raw response is saved.

The causal chain needed for next native experiments is: **TMDB request and response shape → authoritative series aliases → source catalogue response and identity → exact season/episode link → terminal resolver and headers → official player → two visible frames and content identity**. Fail closed if data is missing; a 200, a candidate count, or a positive Node fixture does not establish a functional provider. Compare source- and client-pinned request stages across fixtures before propagating a family correction. Do not mask transport/WAF errors with synthetic fallback metadata. The four production manifests remain protected.

**CI/persistence:** `tests/native_source_family_candidate_history_test.py` must emit runtime-result SHA and `authority=diagnostic_only` to satisfy `persist_native_source_family_candidate.py`'s exact attestation; the first failing preflight exposed a stale synthetic fixture, not a reason to weaken the validator. `.github/workflows/brain-native-evidence-preflight.yml` now triggers on either file. Negative run `49326759352` is persisted in `automation/native-source-family-candidate-history.json`; `49320840617` is preserved separately. The official replay verdict remains **0 newly certified native provider repairs**.

## 2026-12-14 — Native positional TMDB ABI and candidate proof join (source-exact)

The official NuvioTV PluginRuntime calls getStreams(tmdbId, mediaType, season, episode), without the enriched __nuvioMediaContext provided by the Node TestBench. The shared anime-catalogue runtime previously required context-supplied aliases and returned [] before contacting the source JSON. The shared Brain-authored Bloc now asynchronously requests real metadata from the existing authenticated Core __nuvioCoreGetTmdbDataV1 capability only when aliases are absent. It verifies exact numeric TMDB identity, state=ok and namespace=tv, and preserves season/episode and provider-owned JSON identity gates. No synthetic title, credential copy or provider-specific hardcoding is allowed. Positional official-client simulation plus missing/wrong Core response, title and episode negatives are guarded by the four-version non-regression gate (#49327597167, success).

The official PluginManager initially loads the published JS, while the isolated candidate instrumentation executes a *different* SHA-attested candidate JS then restores the published state. The independent native identity join must therefore compare the candidate sidecar's SHA-256 against the candidate actually executed, with source/runtime-byte/result/restored markers, not against the original published load hash. The extra --candidate-sha256 gate is candidate-only and never grants production authority. Stream identity, terminal HLS/segment receipt and decoded frames from official Android TV remain mandatory. A companion offline native candidate join test requires complete execution attestation and strictly rejects missing markers, inconsistent stream counts and unverified terminal media.

Push-triggered native candidate runs do not have workflow_dispatch inputs.candidate_rematerialize. The native coordinator now derives whether to invoke serialized Brain feedback from the resolved exact one-TV-provider candidate matrix. Source-owned Bloc candidates are not counted as LLM-generated Core experiments. Their bounded diagnostic ledger stores only source/fixture/bytes and exact source-runtime count/stage; 0 native streams is preserved as an executed negative, not as a product repair. Official TV run #49320840617: correctly staged/executed Neko JSON S01E01 returned zero native streams and no decoded frames despite two Node sidecar media results; source-owned negative is persisted. Source-pinned repeat #49326759352 launched on the shared TMDB-ABI fix but was pending an independently observed playback verdict at this documentation checkpoint. No production Neko publication or manifest changes; 0 new native-certified repairs.

## 2026-12-14 — Family candidate evidence is not a Brain-LLM mutation

The native Android TV source-owned anime JSON family replay emits a candidate with generatedByBrain=false and generatedByProviderBase=true. The existing Brain Core experiment verdict handler requires a unique LLM-generated, SHA-pinned mutation; routing the family artifact through that handler is an attribution bug, not failed video playback. Feedback now uses a disjoint source_owned_family branch with exact proof checks and stores sanitized candidate facts in automation/native-source-family-candidate-history.json. That ledger's immutable authority is native-source-family-candidate-diagnostic-only: publisher baseline hash, new candidate hash, source LKG hash and exact provider/fixture are coupled with official TV staging/runtime signals. Logs and signed URLs are not copied. Runtime byte/result/restored markers never imply decoded frames, identity, production repair or promotion. Forged source, tampered flags and conflicting duplicate artifact fail closed. LLM Core experiments continue through their existing Brain verifier and memories unchanged. Native preflight #49323162024 validates the separation and serialization.

## 2026-12-14 — Family candidate → official Android TV: exact-source native boundary

An authored, generic anime JSON catalogue Bloc that Repair selects from two independently observed route proofs may now be exercised by the official NuvioTV instrumentation without editing production manifests. The new native candidate marker is limited to TV + one active provider + one canonical anime fixture. Candidate selection replays only the exact-source paired-route LKG already accepted by the Brain family selector, verifies source SHA, source fixture vs native canonical episode, source provider identity, and mutually coherent HTTPS origin. It changes provider Bloc options **only in the ephemeral workspace**, then rematerializes the candidate, requires executable family-mode marker, confirms candidate differs from the published baseline, and compares SHA-256 with the actual official TV test asset before Gradle/decoder execution.

This is not Brain mutation permission, production activation, or native proof: candidate provenance separately records source family, exact source SHA and fixture, with publicationAllowed=false and productionPlaybackVerified=false. A previously observed HTTP 200 on an HLS playlist and a successful staged asset check are not decoded frames. Source-origin and episode counterexamples fail closed; historical LKG may seed an isolated candidate but a fresh negative must not be overwritten. Native playback evidence is accepted only from the actual official client run and its redacted artifact.

The four published manifests and active Neko-Sama WordPress bytes remain unchanged by the candidate path. Historical Node-positive fixtures are archived with their original byte hashes; the Node witness scheduler rejects any witness no longer matching current published provider bytes instead of incorrectly rejecting the whole preflight. Evidence: native source-family nonreg #49320523956 (pass), native-TV candidate #49320840617 (rematerialization and staged asset SHA match; decoder verdict pending at this architecture checkpoint), native preflight #49321048046 (pass).

## 2026-12-14 — Source-exact Repair LKG is a bounded candidate prior, never an acceptance oracle

An isolated Fast Repair wave may rediscover only the legacy site family even though its durable `automation/provider-route-proof-lkg.json` contains an independent successful upstream-current strategy. `select_proven_anime_json_family_candidate_v1.py` now tests the current wave first, then optionally restores an **exactly source-pinned** `/fr/data/search.json` + `/anime/{slug}` pair from LKG. Both rows must share the same upstream blob/source identity, public origin and fixture; a current observation of either JSON route blocks any historical fallback, including when that observation is a negative. The selected Bloc may only alter a **temporary candidate checkout**, followed by compilation, rematerialization, current-byte replay and strict acceptance. The LKG prior cannot change manifests, status, production publication or native certification.

The source code of a shared family renderer is publication input. A safe deterministic HTML title scanner must be checked both in that source and in exact, active published provider bytes; changing a renderer without rematerializing its dependents is an unresolved publication regression. In the 2026-12-14 Neko case, projection rebuilt a separate production **safe HTML scanner** (not the JSON candidate), and the four-manifest non-regression became green. Fast Repair #49317757488 separately materialized JSON candidate bytes and verified two HLS streams against provider-owned S01E01 source coordinates. That run's current upstream recovery contained the JSON pair, so the historical fallback's necessity is proven by the executable negative/positive LKG test, not by the live wave. No official Android TV frame/episode proof, no functional production promotion.

## 2026-12-14 — Canonical Repair negative-memory causal-exercise boundary

The Brain's single strategy-execution-proof registry distinguishes executed JS from the role-specific request needed to exercise a causal hypothesis. Canonical Repair must not debit an experimental failure or penalize a skill when its actual sanitized role-specific execution record says `causalExerciseObserved=false`; record `executed_inconclusive` instead. This is now consistent with the separate Learning queue, and applies to both nonpublishable exploration and rejected Deep candidates. Earlier bona fide failure counts remain intact. Missing legacy evidence does not become an invented true signal. The player/media, compiled-byte, identity, decoder and publication gates are unchanged.

Observed witness: Corsflix #49233197808, wave 2, had 36 selected HTML readers, zero selected external-script src candidates/fetches/bootstrap requests, though aggregate player-script metadata listed 12 resources and provider requests increased. Its bootstrap code executed but did not exercise the requested capability; any negative failure classification on those bytes is not a causal strategy verdict. This distinction prevents misleading cross-provider Learning extrapolation.

## 2026-12-14 — Source-attested causal successor replay for narrow Repair

The canonical Repair caller now reserves at most **two** Brain waves when a Repair operation explicitly covers one or two providers. Wave 1 can execute a source-pinned sandbox child and attach an identity-safe nonpublishable player-script successor; a one-wave caller cap previously made the existing exact-parent replay mechanism unreachable. The second wave is only used if the Brain schedules the SHA-verified exact child, with the original negative-memory, causal evidence, runtime cap, compilation and publication/decoder safety gates intact. Broader Repair and representative FORCE retain one wave; broader FORCE retains three. The overall 600-second narrow-repair budget and one Deep round per wave are unchanged.

Real Corsflix Repair #49233197808 on scheduler source ea488a798c60: an exact `adaptive_runtime_recovery` child made nonpublishable player-frontier progress in wave 1, then `external_player_script_request_bootstrap_v1` executed in wave 2 from the byte-verified child. The second method did not advance beyond request amplification; zero media, zero accepted programs, zero production provider repairs, and no native decoding proof. Learning owns the executed negative; it is not permission to replay the same fingerprint.

## Reader evidence provenance and Brain-LLM exact pin (2026-12-14)

The Brain->LLM adapter now preserves bounded typed counters for *selected executed reader script scans* separately from aggregate player-script resource observations. A script resource observed anywhere in a provider test does not show that the script belongs to the reader where the selected Brain strategy executed. Missing src, zero script-fetch, and missing media are causal diagnostic signals, never successful mutations, resolved identity or native playback. Only the exact validated Brain-LLM gitlink from `automation/brain-pinned-source.json` may be loaded by operational workflows; the switch requires full external Brain CI, security inventory and independent old/red-new/green evidence.

## 2026-12-09 — Isolate a changed conditional URL compiler from unrelated Learning fingerprints

The bounded conditional-member resolver runs only under `player_response_continuation_v1`, but its JavaScript helper source is included in the shared generated runtime for many profiles. When calculating a `strategyImplementationFingerprint`, canonicalize the four changes to `jsStaticConditionalValues` back to historical bytes for every *unaffected* sibling profile; the continuation profile retains the actual changed bytes and therefore a fresh fingerprint. This is not permission to discard or reset negative memory globally. Regression fixture compares the new and historical generator material on seven sibling strategies and proves only the owning strategy changes.

### Targeted Learning proposal isolation, not memory erasure (2026-12-08)

A `--provider-filter` Learning run must distinguish **global durable
history** from the **active provider cohort**. Prior code filtered several
provider-specific proposal families, but omitted:
- `repair.brain.plans` when producing family failure-count/skill proposals;
- `targetedLab.providers` when classifying cross-client Lab observations;
- `learningQueue.hiddenFailureProviders` when projecting hidden failures.

The real 67movies Learning artifact emitted seven unrelated provider proposals.
An independent TestBench `48059242492` reproduced the plan-family leak on
exact old bytes. The Brain now filters all three evidence/proposal surfaces
to the selected provider set, retaining global `learningQueue`,
`experimentMemory` and `learnedSkills` unchanged for later scheduled
sessions. Plans lacking a trustworthy provider ID cannot enter a filtered
cohort; known `published`, `published-vN` and `provider` key forms
are supported as identifiers. The unfiltered run retains global coverage.

TestBench `48059437864` succeeded on the corrected real source and ran
the production memory and native-reader suites. A green Learning Lab is NOT
a verified movie/episode, native video decode or production provider repair.
All native and wrong-content acceptance requirements remain mandatory.

### Native-reader Learning evidence scope: global ≠ provider (2026-12-08)

`build_native_reader_learning_summary.py` intentionally emits two separate
authorities: `readerFailureSignals`, aggregated over **all** providers by
failure class (with a 24-provider display cap), and the complete
`providerReaderFailures` ledger with per-provider class counters. An active
Learning `--provider-filter` used to filter only the aggregate's provider
list, leaving `occurrences` untouched. In the actual 67movies targeted
Learning result, this produced **2818** apparent 67movies reader failures
where its own row contained **6**. The Brain must not convert global
statistics into an individual provider's causal evidence.

Learning Lab now derives its scoped count by summing **exact, safe integer**
per-provider failure-class counters from the untruncated ledger. The proposal
separately carries `evidenceCount` (target or global as declared),
`globalEvidenceCount` and `evidenceScope`, and binds client labels and
priority to the selected scope. Missing/invalid provider evidence or a count
larger than the global aggregate is discarded instead of fabricated; full
global mode remains clearly global. This is diagnostic/scheduling authority
only, never proof of a stream, correct movie, successful native decoder or
permission to mutate a provider.

TestBench `48058381166` reproduced the old count leak (100 vs 2); the
source-pinned corrected gate `48058614204` passed (100 global, 2/98
separate providers; malformed and missing ledgers refused). Production
`engine_v2/tests/learning-lab-memory.test.mjs` adds the same independent
process-level positive and negative scopes. No provider, catalog, ProviderBase
or manifest changes; **0 repairs accepted**.

### Causal successor vs fallback attribution and cross-family negatives (2026-12-08)

A generated sandbox child may reach an identity-safe HTML player and refine
the diagnosis from `search_gap` to `media_extraction_gap`. Once the
exact-source follow-up requests `external_player_script_request_bootstrap_v1`,
an **executed negative** on the exact parent/program is still valid even if
the current census or candidate classification remains `search_gap`.
The original `causalFamilyMemoryMatches` selector dropped that negative.
TestBench `48057390249` reproduced the error against the real Node planner.

The Brain's cross-wave and explicit Learning preferred selectors now consult
`providerCurrentMemory`, which is already scoped by canonical provider and
exact parent SHA. The installed `postExhaustionStrategyHint` continues to
enforce exact profile, generation/fingerprint, true executed-negative,
consecutive-failure and causal boundary rules. A distinct family diagnosis no
longer permits repetition of the same actually failed implementation.

A selected *different* fallback is now separately labelled as such:
`crossWaveCausalSelected` only indicates that the requested script executor
actually won final selection, while `crossWaveCausalFallbackSelected` and
`crossWaveCausalFallbackProfile` record a different installed fallback.
This is selection provenance only; no bypass of publication, identity,
native-reader or generated-byte tests is allowed.

Independent source-pinned TestBench `48057638710` passed the real selected-
script and negative-memory fallback tests on `9c683237` after the red oracle.
Real Learning `48056630049` on the prior code returned zero streams across
script, document and session strategies, so remains **0 repairs**. The actual
67movies external-script Fast attempt reached 110 bootstrap requests but had
11 contradictory identities; it remains correctly rejected.

### Controlled generated-child execution and real 67movies negative lineage (2026-12-08)

Independent TestBench `48054592497` qualified current source's
pre-sanitization refusal of forged proof and publication claims.
TestBench `48055301196` compared **two real historical Fast ZIPs**
(`48048881191`, `48050907647`) with no private network addresses:
67movies generated and explored distinct exact child digests that reached
an HTML player and recorded same-origin script resources, then failed
to schedule their attested script-bootstrap successor in the following
waves. Historical output remains **zero repairs**; the bytes of those
experimental JS children were not retained in the inspected artifacts.

TestBench `48055827932` then performed real-source
Brain selection → Python plan snapshot → adaptive runtime options →
runtime JS generation → Node syntax compilation → Node VM execution,
against a **controlled** HTML player with same-origin script bootstrap
and static source POST contract. The generated module produced the
expected controlled HLS source, sent the intended method/body/referer
and rejected unrelated cross-origin/login/comment requests. This
demonstrates the *mechanism* can generate and execute an extractor,
not 67movies service access, the correct movie/episode, native video
decoding, or any production publication authority.

Current-source three-provider Fast `48054589126` is the next
strictly separate real production experiment. Its unobserved verdict
must not be inferred from successful TestBench controls. Four
production manifests and all published provider JS remain untouched.

### Source-child-bound causal successor before generic variants exhaust (2026-12-08)

On real 67movies Fast artefacts `48048881191`/`48050907647`, Deep
generated and actually exercised a `search_contract_inference_v1` child
that reached an HTML player and revealed same-origin script resources.
It produced a strictly sanitized
`external_player_script_request_bootstrap_v1` follow-up, but the
cross-wave registry carried only the child bytes. Later Brain planning
rotated generic `adaptive_runtime_recovery` and eventually
`player_media_extractor_v1`; **zero provider repairs** were accepted.

The Brain now binds an *inert causal-successor descriptor* to the
nonpublishable, SHA-256-verified cross-wave child. Admission requires
one exact source generated attempt + one Deep exploration result
with matching child digest, source profile and round; an actually
observed HTML player, positive player/script resource deltas,
same-origin `src_attribute`, zero script bootstrap requests and
nonincreasing identity contradictions. No inherited published-parent
authority or direct publication can result. Malformed counts,
missing player responses, unbound profile, mismatched digest,
bad identity and source drift fail closed.

At the next eligible one-hop replay, Python passes a bounded,
allowlisted descriptor through `_planner_candidate`, Node Brain
selects the installed source-attested script executor immediately
(subject to profile-specific executed negative memory and the existing
FORCE/positive-program ordering), and `_plan_snapshot` retains
that decision so the shared runtime generator also preserves the
player-owning resolver and source request recipes. This closes the
previous gap between **selection** and **generation** without
patching any provider JS.

Independent exact-source NiakVIO-TestBench `48054243385` passed
generated/explored child lineage, source-bound Node planner selection,
negative controls, Python plan serialization and the actual
`_adaptive_runtime_options` stage on controlled routes. These
are Brain implementation gates: zero newly certified media,
zero official NuvioTV decoding, no production manifest writes.
A real multi-provider, current-source live Deep replay remains the
separate functionality and identity gate.

### One-hop cross-wave replay and actual 67movies Learning handoff (2026-12-08)

A real Fast cohort `48048881191` exposed redundant sandbox overlay:
67movies' nonpublishable player-frontier child was rematerialized as a
baseline in **both waves 2 and 3**. The intended one-retest guard checked
priority scheduling only, while `apply_cross_wave_exploration_parents`
unconditionally re-applied the old parent when another strategy selected the
same provider. The common overlay now rejects providers already present in
`sandbox_exploration_replayed`; the caller passes that set and records a
successful first replay. On a later strategy wave, the published baseline is
not overwritten by the same child. Exact child SHA, sandbox-only authority,
budget and selected-family contracts remain unchanged.

NiakVIO-TestBench `48051459097` independently executed the original
source-pinned orchestration function: wave 2 applies exact child bytes, wave 3
preserves the published bytes and candidate registry. Provider Non-Regression
`48051344899` is green on this code. These are replay controls, not media
validation.

For the real 67movies handoff, source-pinned TestBench `48050888439`
computed the published JS digest and confirmed that old Census provenance
is admitted only through the exact current provider bytes + active Repair
queue. The script successor `external_player_script_request_bootstrap_v1`
is scheduling-eligible; it has **not** thereby been executed, found terminal
media, passed identity or decoded on NuvioTV. Fast's 11 identity contradictions
remain a correct rejection. No production publication authority is granted.

### Follow-up: same-prefix movie sequels without release-year metadata

Nested items do not always declare their own `year` or `tmdbId`.
A requested movie root may contain `streams:[{title:'Requested Movie 2',
source:'...'}]`; before this additional gate the nested sequel could still
be emitted even though the root was correlated. The generic Brain now also
rejects a **nested same-prefix movie title continuation** when the strict
title/alias/quality scorer says it is not the selected work, *without relying
on an explicit nested release year*. Technical source entries (such as
`Server 1` or `Requested Movie VF 1080p`) remain eligible and their metadata
labels themselves cannot become media URLs. The movie-specific conservative
rule does not replace the independently verified TV/anime season-episode gate.

NiakVIO-TestBench `48047308381` on exact generator source `f7b479e7`
executed the generated Node module and **25** independent real JS work/ID/
episode scenarios, SUCCESS. A separate actual Fast run `48045210117`
observed **67movies** emitting four streams from another profile but with
8–11 content-identity contradictions; those were correctly **rejected**.
This proves the need for strict identity gates, not that 67movies is repaired.
0 certified providers and 0 new official native decodes.

## 2026-12-08 — Nested structured work identity is a recursive trust boundary

A selected JSON root work identity is **not** authority over every nested
object. A correctly matched `{title,year}` can contain `related`,
`recommendations`, `similar`, and work-labelled nested stream branches for
another film, sequel or episode. The legacy `responseIdentityScope` returned
the entire root; `responseMediaRows` and `collectRecipeBindings` then
flattened those unrelated media URLs and IDs as though they belonged to the
requested work. This was reproduced on extracted actual generated JavaScript.

The common Brain generator now prunes auxiliary recommendation/related branches
and rejects nested work-shaped objects whose labelled identity contradicts
the selected work, *before* extracting URLs or request-binding IDs. Technical
server objects with no independent work identity keep their source fields;
`title=Server 1` and other metadata values are not interpreted as relative
media URLs just because an enclosing `streams` field carries media context.
These filters operate only on explicitly scoped JSON work identities; the
historical anonymous/no-label fallback remains available as a diagnostic,
never as a native playback proof.

Independent NiakVIO-TestBench workflow `48046542764` checked exact NiakVIO
generator/wrapper/Node-regression blobs at source `b3bb8058`, executed the
generated module and 22 real-JS micro-oracle cases, and completed SUCCESS.
It tested correct title/year, alias/quality, wrong sequel, nested unrelated
source/ID, server labels, HTML chain and anime coordinates without external
provider networks. It does **not** certify playback, terminal video decoding,
product acceptance or any new provider. The Brain/Repair acceptance boundary
remains unchanged and **0 new repairs** are claimed.

### Cross-wave sandbox baseline identity and strict target-only Fast freshness

NiakVIO Fast `48042283275` was the first three-wave real execution to
rematerialize the exact, earlier nonpublishable Primewire child on a later
wave. It confirmed the byte handoff (`CROSS_WAVE_EXPLORATION_APPLIED
wave=3`) but returned **zero terminal media**, and its new two
`adaptive_runtime_recovery` children did not reproduce the HTML-player
frontier. This is actual generation and replay evidence, not a passed repair
or evidence that the suggested next player-script extractor ran.

The rematerialized candidate must not inherit the published-parent
authority merely because its staging registry key remains
`published:provider` or still carries a
`learning_parent_published_sha256` prior. The Brain's
`_candidate_parent_identity` now recognizes the strict
`brain_cross_wave_exploration_parent` contract, requires nonpublishable
sandbox markers, the previous Deep exploration parent, bounded ordered
source/target wave integers, SHA-256 candidate bytes and no ProviderBase
publication authorization, then binds the *actual* child SHA with
`sandbox-cross-wave-nonpublishable`. A malformed marker fails closed
without impersonating `published-exact-current-bytes`. A genuine
non-carried provider continues using its original published-parent identity.

Separate GitHub Actions incident: the Fast workflow's monolithic inline
shell surpassed GitHub expression-size validation when the late stale-source
gate gained a second embedded JQ comparator. GitHub rejected the workflow
*before job creation*. Moved the target-only family and handoff comparison
to sourced `scripts/fast_repair_target_scope.sh`, reducing the run block
while retaining a fail-closed helper and exact source SHA guard. Unrelated
global Census-plan or LEARN-ledger changes no longer force needless
repeated Fast runs; changes to selected provider family, selected handoff,
selected Census or executable source still prevent stale negative-debt
persistence. **Stale positive provider publication remains forbidden.**
Independent NiakVIO-TestBench `48044155823` verified the actual helper
against a temporary isolated Git history built from source-pinned real
Census family snapshots and negative controls.

The downstream causal issue remains: retaining a player-reaching child
across waves does not by itself retain/reproduce that player's network
context, so `external_player_script_request_bootstrap_v1` is not proven
exercised on Primewire. The next mechanism must attach a strongly
source-owned causal successor to the exact reproduced child, with strict
current player-stage evidence and without bypassing negative memory,
sandbox isolation, the final native reader or publication gates.

### Player-document V1 failure debt and same-run exact exploration parent replay

For `document_request_contract_mining_v1`, generic search and chain discovery
may legitimately exercise provider requests without reaching a player. But
when the planner specifically claims `media_extraction_gap`, **player-owned
document mining is not exercised** unless the child reaches a current player
and obtains at least one successful player response with a typed positive
request delta. An attempted-but-pre-player child must not exhaust the strategy.

Three historical Corsflix/Primewire `document_request_contract_mining_v1`
negatives were incorrectly debited by the old generic provider-request-delta
rule. Their original bytes remain preserved. The read-only, strict,
failure-class-aware projection is applied consistently to production Brain
memory ingestion, Learning queue experiment entries, and the sandbox's own
negative-profile suppression view. Search/chain V1 and real player-stage
rejections retain their historical behavior. NiakVIO-TestBench 48040255423
replayed these selected real sanitized historical rows on exact corrected source.

A second issue was present within a *single* Fast portfolio execution:
`capture_cross_wave_exploration_parents` saved an actual HTML-player-reaching
sandbox child, but the same provider could be immediately deferred to LEARN,
removed from `remaining`, and never receive the next wave's byte-verified
retest. Historical Fast 48034118927 exhibited that for Corsflix at wave 2;
with its strict two-wave cap, **no third-wave replay happened**.

`replayable_next_wave_parents` now schedules at most one exact,
SHA-256-matching, nonpublishable child per provider for a later
**caller-authorized** wave with sufficient budget. It removes only that
one-hop candidate from the immediate LEARN deferral, places it in
`sandbox_exploration_priority`, and once applied records its
`sandbox_exploration_replayed` identity to avoid a loop. The
`requiresBaselineRetest` marker does not itself constitute replay proof;
the following wave must rematerialize and actually execute the child.
All child programs remain in sandbox and are barred from publication unless
the independent strict acceptance/retest/native client decoder gates succeed.

Independent source-pinned NiakVIO-TestBench 48040758347 passed the actual
Python one-hop helper, malformed digest/authority/budget refusals and inert
synthetic cross-wave rematerialization. It explicitly reports
`historical_replayed=0`: the archive's original candidate was **not**
replayed. Provider Non-Regression on new code 48040598243 succeeded.
A separately triggered three-wave cohort must establish actual replay or
record why the frontier was absent; neither synthetic Bench nor green CI
counts as a newly fixed provider. **0 new certified repairs**.

### Historical negative-memory reprojection on source-owned player stages

The immutable Learning archive originally contained five executed Primewire
`document_request_contract_mining_v2` rows with a request delta of 3,
`deepestStage=episode`, `successfulPlayerResponseCount=0`, and the old
`causalExerciseObserved=true` + rejected/no-playable-proof outcome. The
current corrected execution-proof contract requires the *player prerequisite*
before debiting document extraction, but source-only corrections do not erase
past, already persisted false-negative memory.

`brain_repair_runtime.repair_memory` now performs **read-only, deterministic
reprojection after production/Learning negative ledger merge**. It checks
profile, observed execution, a recognized execution stage (including `player`
or `media`), typed request delta, **zero successful player responses**,
zero validated successes, and the current
`strategy_causal_exercise_observed` fail-closed verdict. Only those
historically contradicted rows become planner-visible
`executed_inconclusive`, failures=0, causalExerciseObserved=false.
Production archive and Learning branch source bytes are unchanged; all
fingerprints and matching identities remain intact. Missing/invalid telemetry
remains historically unknown, not invented as a new successful experiment.
When a player document responded successfully, a genuinely exercised but
failed terminal extractor remains rejected; merely reaching a `player`/`media`
request that failed does not establish that causal exercise.

NiakVIO-TestBench `48038437864` executed current Brain's projection on
**all five actual sanitized memory entries** from the pinned archived blob,
including malformed controls and a genuine player-reaching negative, and
succeeded. Bench `48038097248` independently validates production + Learning
overlay merge order, no raw mutation, causal-stage ledger and planner projection.
No provider has been repaired or native video decoded as a result.

### Learning causal exercise requires actually reacquired player response

The family `document_request_contract_mining_v2` previously registered its
causal exercise proof as **any** `providerRequestDelta > 0`. That permits a
sandbox candidate with extra *search or episode* requests and zero player
responses to be marked as a **failed media document extraction**. The first
Primewire Learning 48030944265 did precisely that; the player was proven on
a different Fast-generated predecessor, not reacquired in Learning.

The shared Brain execution-proof registry now uses
`player_document_request_delta`. For an executable v2 candidate it requires
strictly typed positive provider-request delta **and** current
`deepestStage in {player, media}` **and** positive strictly typed
`successfulPlayerResponseCount`. An explicit pre-player stage yields false;
missing/invalid telemetry is unknown and fails closed. This affects **negative
experiment accounting**, not playable media authority or provider promotion.
`run_brain_learning_queue.phase_experiment_entries` consequently persists
`executed_inconclusive`, zero failure debits, when the source document
prerequisite was not reached, preserving the executed child but not poisoning
the failure fingerprint. Reaching a player with a **successful player response**
but no terminal media remains a genuine rejected extractor attempt; a failed
player/media request with zero successful player responses does not.

The source-pinned NiakVIO-TestBench 48036616872 on corrected current code
executes both pre-player and player-reaching cases plus strict malformed
telemetry and the planner-memory bridge. Actual Fast 48034118927 reached a
Corsflix HTML player via an installed terminal graph v2 child but produced
zero terminal video; the separate causal dispatch gate now recognizes
source-attested graph versions v1–v14 without accepting fabricated v99.
These are **sandbox contracts only**. Native Android TV decode, right work,
right episode, duration, audio/quality and all four production manifests
remain independent, required final acceptance gates. **0 repairs**.

### Preserving executable source-failure provenance across Repair → Learning

A successful *sandbox* player frontier is not the published provider's current
runtime state. The preceding Fast run can generate a source child that reaches
a player page without reaching a media terminal. The successor Learning
strategy must reacquire or reconstruct that source capability before its
player-script/document continuation is meaningful. Never promote the source
child to production simply because its HTML page returned 2xx.

The JavaScript Brain planner's `postExhaustionSourceFailureClass` was lost
inside `brain_repair_runtime._plan_snapshot`. Consequently a selected
`external_player_script_request_bootstrap_v1` Learning child received
`learningPreferredSelected=true` but *without* the source-failure field
used by `runtime_repair._adaptive_runtime_options` to compose the
same-origin resolver and retained player request recipes. This is a pipeline
serialization defect, not permission to hand patch any provider. The
snapshot now retains the typed, bounded source label; malformed and
non-string labels fail closed.

The Repair → Learning dispatch gate must also attest a *source-executed*
generated child: matching provider, profile, round, 64-hex parent/child
digests, source-child Deep `exploration_progress` on those same bytes,
and positive player HTML counters (plus same-origin script ownership for
bootstrap). A plausible profile name, a count of successful requests, or
an old abstract family signature is not sufficient. Both
`external_player_script_request_bootstrap_v1` and
`document_request_contract_mining_v2` now use this common gate.
It authorizes a bounded sandbox experiment only, not Core production,
native reader, media truth, catalogue status or playlist.

The source-pinned independent NiakVIO-TestBench runs `48033660542` and
`48033660468` are green on exact corrected bytes, including actual
sanitized Fast `48029497992` dual-oracle control and negative SHA/origin
tests. Fresh source-provider retest + actual terminal NuvioTV decoder proof
remain separate; accepted repair count remains **0**.

### Causal subfamily scheduling after exact executed player frontier

A static catalog family based on `network_zero_result` can contain different
causal mechanisms. Previously Fast Repair chose only one Learning oracle per
static `groupId`, silently deferring a sibling whose **different executor**
was justified by source-executed Brain/Deep evidence. That prevented the
corrected Repair→Learning handoff from being exercised, despite a new stable
method fingerprint.

The Repair causal selector now emits three sanitized labels
(`executedCausalFailureClass`, `executedCausalSourceProfile`,
`executedCausalSuccessorProfile`) **only** after its exact child SHA/profile/
round-joined player progression check. The family scheduler consumes this
gate-created selection, never an arbitrary provider prompt or HTTP counter.
It partitions only a current census family by the bounded hash of that triple.
Members with the same executed method share one oracle; unproven methods
cannot inherit prior generic family validation or activate siblings.
When the plan is stale it already falls back to one isolated provider per
group, and no stale causal grouping is trusted. The existing bounded
8-cohort default, 1000-provider stress and one-to-three-to-trusted family
fanout contract remain unchanged.

NiakVIO-TestBench source-pinned run `48029132837` proves that replay of the
actual Primewire Fast handoff against the documented real Corsflix/Primewire
static family no longer defers Primewire: two independent oracles replace one
coarse oracle. A forged successor/missing SHA does not split the family. This
is **scheduler proof**, not a media repair, permission to promote a provider,
or evidence that NuvioTV has decoded the correct episode. The final Retest,
sibling transfer and client playback gates remain separate.

### Exact rejected-child identity and source-executed player Learning successor

Two distinct Brain evidence boundaries were repaired and regression tested
against NiakVIO-TestBench's source-pinned Python/Node contracts.

1. **Deep rejection lineage.** The evaluated rejected child must carry its
   actual candidate SHA-256 plus parent SHA-256 from the executed sandbox.
   The Fast funnel links `attempts/generated` with `rejected/no_streams`,
   `rejected/degraded` or other evaluated failures only when canonical
   provider, Deep round, executed profile, and full child digest agree in the
   same batch. Unknown/legacy child hashes remain
   `unattributedRejectedAttemptCount`; a matching provider label is not
   enough to claim a specific mutation was tested. All of these counters
   remain non-publishing observations.

2. **Player-frontier Repair → Learning handoff.** The causal Brain can
   observe a successful HTML player page but no terminal video. When it
   recommends `document_request_contract_mining_v2`, the generic Learning
   dispatcher must treat that as a potentially *new executor*, not collapse
   it into the old generic search/chain plan fingerprint. The narrow
   transition is allowed only with positive same-run provider request and
   HTML player deltas, a known source profile, an exact source generated
   child SHA matched by a Deep `exploration_progress` SHA in the same
   provider/batch/round, an unexecuted target profile, no proof authority
   and a new durable causal-method fingerprint. Historical ledger entries
   for another method do not veto it; exact repeats do.

The real five-provider Fast `48024619842` selected zero new repairs.
Its sanitized Primewire executed player evidence and historic
`brain-learning/proposals` ledger were replayed successfully through the
**current** source-pinned gate in TestBench `48027541298`; a sixteen-case
JSON/HTML work identity gate and separate synthetic compiler contract also
remain green. This proves correct causal *selection* only. Learning must
still generate, compile, materialize, execute against correct media,
demonstrate actual official NuvioTV decoded frames and full identity/language
coverage, pass non-regression and current-byte Retest before any promotion.
No provider or catalog activation may follow from a correct dispatch alone.

### Strict whole-work aliases for structured/HTML Brain source-owned identity

The generic Brain must not treat a work-title **prefix** as source-owned identity
when consuming labelled structured JSON: a match of `Interstellar` against
`Interstellar 2` or `Interstellar Returns` is a wrong-work link even if both
rows claim the requested release year. `responseIdentityStrictLabelScore` now
requires a whole normalized title or exact TMDB alias, allowing only tightly
bounded technical quality/release-year suffixes. For TV/anime, season/episode
annotations must agree with the requested coordinate; independent episode row
selection remains mandatory. This is separate from the deliberately broader
`identityLabelScore` used for *discovery*; that fuzzy score never authorizes
a labelled JSON media candidate or a trusted ID binding.

The HTML recipe chain had a parallel risk: wrong-title `<a data-id>` elements
could be selected by fuzzy `correlatedHtml`, or by the unscoped generic
text ID scraper even after correlation rejected them. HTML anchor binding now
requires strict whole-work label correlation, and title-bearing anchors are
excluded from raw data-ID fallback. A document without anchors can retain its
opaque binding observation. This makes the choice conservative without
inventing site-specific identifiers or weakening terminal media proof.

Source-pinned NiakVIO-TestBench `48023088528` on corrected Core source
`4e78b69d` executed the actual JS generator internals in 16 synthetic
JSON/HTML/film/anime cases and the complete generated-module Node regression,
all successful. The earlier Bench was stale; its 7 December green did not
validate today's code. These tests are neither provider repairs nor official
NuvioTV decoding. The counters remain 0 new validated repairs until exact-byte
Retest and terminal native identity/decode proof.

### Identity-scoped Brain salvage: generic title/year/episode correlation

The historical nine-provider sandbox returned up to 10–12 media-looking
candidates from 67movies, Primewire and FrenchStream that subsequently failed
content identity (10–20 contradictions). Returning links without title
correlation is not progress, even when those URLs resolve. The common
`runtime_response_salvage_v1` path formerly flattened every URL in structured
provider JSON with `jsonUrls`, despite a pre-existing, bounded
`responseIdentityScope` + `responseMediaRows` implementation in the more
specialized `media_response_shape_inference_v1` family.

The generic salvage interpreter now calls `identityScopedSalvageRows` on
each **already captured** successful response. If structured JSON contains
explicit work identity labels, a title alias, release year and requested
season/episode scope must match before *any* candidate from that response is
traversed. A labelled but nonmatching catalogue yields zero candidates, never
a fallback to every unrelated link. An unlabelled JSON response or HTML
response remains on the existing generic fallback so direct media responses
without title metadata still work. The logic runs on bounded captured
network evidence and does not invent a provider-owned identifier, synthesize
a media URL or accept playback from a metadata match alone. Existing final
native decoding, audio and identity checks remain mandatory.

The executable Node contract `tests/brain_third_order_strategy_runtime_test.py`
covers exact title, wrong year, unrelated title, mixed catalogue, poster,
trailer and title-less direct media responses. This change is Brain/Core
capability transfer across the salvage family, **not** a provider-specific fix
or a validated provider playback.

**CI workflow caution:** a trial late Fast stale gate that embedded an
additional global-to-selected causal-plan comparison made GitHub reject the
workflow definition before jobs could run; the previous valid workflow was
restored with its earlier bounded unvisited sibling continuation intact. The
existing *early* scoped causal-plan comparison remains. A better late
comparison must pass actual workflow parsing and source-pinned tests before
reintroduction. This is separate from provider playback quality.

### Proof-first Brain variant selection and bounded unvisited Fast continuation

When a single parent has several Brain-generated, compiled, rematerialized and
deep-retested JS variants, selecting solely by `quality_vector` may discard
a separately executed correct variant: a higher number of wrong/unverified
links is not equivalent to better identity or a deeper safe network chain.
`deep_repair_loop.choose_repair_variant` now evaluates the *existing*
`compare_results`, strict `durable_promotion_state` identity gate, and
`compare_exploration_progress` for **each** already-reteted child before
sorting **within** the first nonempty priority tier: (1) identity-positive
accepted, (2) provisional accepted (sandbox until further proof),
(3) safe observed deeper frontier (sandbox only), (4) raw best rejected
fallback for transparent negative learning. The actual winning bytes are the
ones carried into the next bounded stage. No untested proposal, wrong stream,
synthetic stage label or HTTP 200 gains publication/playback authority.
Regression: `tests/brain_exploration_chain_test.py`.

An unvisited sibling must not be starved by an already-pinned representative.
`repair_wave_frontier` prioritizes **unvisited** members before previously
visited pinned members, while preserving one oracle per untrusted causal
family and the validated skill fanout contract. When the explicit wave cap
stops before all selected members are executed, the Brain emits
`unvisited_provider_wave_cap`, leaves the exact unvisited set in its report,
and requests a bounded continuation. `select_provider_repair_resume_scope.py`
only permits matching source-census, selected cohort, last Repair status,
strict cap, actual unvisited partition and live repairQueue. The Fast workflow
now **actually dispatches** at most one 12-provider follow-up on current main
using `prior_fast_run_id`, two rounds/waves and strict proof checks; it
refuses stale HEAD, competing queued Fast jobs, corrupted state and
production mutation pending a fresh Retest. Larger portfolios retain durable
unvisited debt for subsequent family cohorts, never auto-trigger an
unbounded 600-provider job. Regression:
`tests/provider_brain_repair_orchestrator_test.py`,
`tests/provider_repair_resume_scope_test.py`, and the isolated executable
git/gh dispatch harness in `tests/provider_fast_repair_separation_test.py`.
Neither this scheduling mechanism nor its CI result establishes actual
media decoding or a repaired provider.

### Multi-family zero-progress rotation contract

Causal Repair runs one untrusted representative of each family before transferring
any strategy. If that representative produces zero output and no negative-memory
delta, its result **does not** prove that an unvisited sibling is equally broken.
`experiment_rotation_decision` and `repeated_wave_no_frontier` now receive
the number of remaining providers not yet executed in this run. They permit a
bounded next wave when this count is positive and prohibit a global "stalled"
verdict on the whole family. The trusted fanout gate, strict `--waves` cap,
wall-clock budget, causal audit requirement and publication gates remain
unchanged. Wave reports persist `unvisitedProviderCount`; the
`FIELD_PROVIDER_BRAIN_UNVISITED_SIBLING_ROTATION` event makes continued
cross-provider discovery auditable. This is a **scheduling correction**, not
a claim of successful media decoding or a blanket provider repair.
Regression: `tests/provider_brain_causal_frontier_budget_test.py`.

### Typed Repair→Learning handoff observation counters

`provider_repair_learn_handoff_v1.py` and advisory `rank_provider_repair_difficulty.py` use a shared bounded, **typed** counter contract, not `int(... or 0)`. Native nonnegative JSON integers alone can count historical observations; booleans, floats (including integral floats), numeric strings, negatives, and structured input represent zero. Valid values saturate at 20 attempts and 9999 observations. An invalid previous count does not stop counting the one newly observed handoff. This prevents false history penalties and malformed-JSON crashes but cannot prove a repaired provider, film identity, client decoding or publication authority. Regression tests: `tests/provider_repair_learn_handoff_v1_test.py` and `tests/provider_repair_difficulty_test.py`.

### Causal strategy activity and transferable Learning skill must not be coerced

An executed candidate is not necessarily a causally exercised candidate. For
all registered proof-bearing Brain strategy families (provider fetch count,
provider-request delta, external-script bootstrap, and player continuation),
`strategy_causal_exercise_observed` uses the common strict telemetry parser
rather than `int(value or 0)`. `True`, fractional counters, nonnumeric
strings, overflow and structured values become **unknown** (`None`), not
proof that the declared capability ran. Valid exact integer telemetry still
permits positive and explicit-zero observations. In the two-field continuation
case one valid positive signal proves the activity, otherwise an invalid
signal keeps the verdict unknown rather than fabricating a definite negative.

Learning skill promotion is a separate trust boundary. A skill needs an
explicit native `validated=True`, a finite typed numeric confidence in
`[0,1]`, and typed nonnegative integer success/failure counts. Malformed
rows are quarantined individually. They may not gain 100% confidence from
`float(True)` or one success from `int(True)`. Sanitized skills remain
hypothesis-only and `autoApply=False`; no combination of these fields
authorizes provider publication, a media identity, or a decoded TV frame.
Regression: `tests/brain_causal_exercise_memory_test.py` and
`tests/brain_learning_memory_import_test.py`.

## 2026-12-08 — Closed-loop exact-negative Learning guidance, strict typed execution memory

A Learning experiment is an actionable **negative** only if it generated a real
executed child, the execution had a failed/rejected outcome, and the original
source-pinned experiment fingerprint matches the requested candidate. Stream
count progress is not playable proof: Nakios `provider_origin_failover_v1`
returned 11 streams versus zero before, but introduced two identity
contradictions and yielded no proven playable media. The safety gate rejected
it. This failure must inform future strategy selection without blacklisting
unexecuted ideas or sibling providers.

The shared `filter_failed_guidance` predicate uses a **native JSON integer**
`consecutiveFailures` between 1 and 10000 and explicitly
`executionObserved is True`, rejecting strings, booleans, fractional values,
negative and implausibly large counters. The Learning -> Repair sanitizer must
retain typed counts for attempted/executed/failed/progress metrics and
stream/identity evidence instead of coercing `True` into `1`. The external
Brain-LLM uses its separately CI-validated `strict_counts.py` for the
same anti-fabrication rule.

At publication, `scripts/publish_brain_learning_memory.sh` filters guidance
against **both** the persisted Repair negative ledger and the **current
Learning run's merged** `brain-learning-output/latest.json`. This order
matters: a planner may propose an exact experiment that just executed and
failed in the same run; it must not be re-exported as new executable guidance.
All Fast and canonical Repair consumers must likewise check **both** the
Repair and sanitized persistent Learning negatives, including the Fast fallback
`import_persistent_brain_learning_guidance.py` path. Empty filtered guidance
means abstain/replan, **not** retry an identical failed fingerprint. The
original failure record remains durable in `brain-learning/proposals`; only
the inadmissible guidance row is dropped.

Tests: `tests/brain_learning_guidance_negative_filter_test.py`,
`tests/brain_learning_memory_import_test.py` and workflow contracts. Runtime
source-byte lineage, current provider-scope drift checks, sandbox compilation,
materialization, exact media identity, terminal decode and official NuvioTV
playback remain *separate and mandatory* for any `FULL OK` or provider
publication. No four-manifest mutation or network-proof downgrade is part of
this change.

### Single-provider architecture FORCE, family-aware cohort selection

The Brain architecture materializer accepts one exact current provider. A
multi-provider Repair/Force debt must be planned by the existing bounded
recency-aware family scheduler, then dispatched one representative per
architecture run. Sibling debt remains in Learning, and a stale family plan
cannot authorize a sibling transfer. Neither scheduling nor dispatch carries
publication or playback authority.

### Force portfolio is ordered by cheap proof before network costs

For each signed Brain-LLM candidate, stage original published bytes, apply
an isolated mutation, rematerialize and compare exact bundle digests first.
Only a candidate whose mutation actually appears in the rematerialized
provider advances to paired Deep network/decoder health. Source/checkout
errors and noncausal candidates remain non-executed diagnostic rows, not
negative experiments. One row's failure cannot stop other providers.
The baseline and candidate must still share immutable category/episode
fixtures before decoded identity proof.

### Strict decoded-media fixtures follow the published Global+France union

Source-pinned Force candidate staging and decoded-media fixture selection use
the same `build_published_provider_stage.projection_rows` identity boundary.
A France-only provider remains France-only in production, yet its declared
canonical media types supply immutable movie/TV/anime test coordinates. A
disabled, conflicting, missing or workspace-escaping asset fails closed.
Historical advisor failures need an explicit executed-child receipt before
reducing the set of executable fingerprints; no amount of legacy counters
can substitute for running an experiment. These guards do **not** certify
any provider, episode or native decode without the usual gates.

### Brain Bloc semantic regression: no newly introduced split/join identity

A model snippet may end before the surrounding JS expression. Validate
the effect against the entire provider-owned source after performing the exact
one-occurrence string replacement. `split(delim).join(delim)` with the same
simple literal delimiter is an identity, not a recovery of escaped path
separators. Newly introduced instances are rejected before creating a Bloc.
This is a non-publication safety filter; strict execution is still required
for every different, nontrivial candidate.

### FORCE model output is not semantic progress; France-only files are first class

The four production manifests are independent catalogue projections. An active
VF-only provider's runtime is resolved from its declaring manifest directory,
canonicalized to a workspace-owned `providers/*.js` file, and required to
agree across all projections that list that provider; competing paths fail
closed. Global does not gain a VF-only provider through this lookup. Exact
bytes and their contextual SHA remain the Force mutation authority.

A generated provider Bloc that only reorders literal characters inside a
simple JS regex character class, with unchanged regex-looking surrounding
text, has **no change of regex meaning** and is rejected as a semantic
no-op before generation. A different character set or altered expression
still requires ordinary compilation, rematerialization, strict execution,
identity and official client playback proof.

### Outer Repair exhaustion must match planner evidence authority

The post-wave scheduler must not reintroduce raw legacy debt after the planner has
already quarantined it. `exhausted_from_negative_memory` requires an explicitly
executed child, a causal exercise not explicitly disproven, and (for
`published-exact-current-bytes`) the **same 64-hex parent digest** as the
current plan. `not_generated`, `profile_unavailable`, accepted outcomes, stale
parent digests and malformed counters are not proof that a strategy failed.
Historical successes are not immunity from later same-byte executed failure.
Matching two variants can only defer the provider to Learning; it cannot certify
a repair or a decoded terminal media stream.

### V1 profile-only guidance is diagnostic, not executable

Any historical V1 row without an exact canonical experiment/fingerprint remains readable only as a **count** (`legacyDiagnosticRowCount`), not as an advisor profile or mutation program. The external and persistent importers emit no executable rows for such a payload; V2 exact fingerprints plus provider-byte source drift and negative execution memory are required to enter the planner. A V1 history entry cannot be silently materialized by choosing the installed default experiment. This prevents a false `llmAdvisorApplied` claim, not a certified provider repair.

## 2026-12-07 — Historical Learning guidance: exact provenance before any Repair retry

The `brain-learning/proposals` branch is persistent **historical** memory; its previous `sourceSha` does not become the current Repair source simply because a workflow consumes its JSON. All consumers, including the fallback of `provider-recognition-repair-v6.yml`, must call `scripts/import_persistent_brain_learning_guidance.py`, not reimplement an inline parser. The shared importer checks explicit schema version, native confidence, exact canonical V2 experiment/fingerprint, valid Brain SHA and negative proof-authority flags, then consults the committed `source_drift`/provider materialization classifier. It filters changed providers and only *afterwards* rebinds eligible non-authoritative prior rows to the current source, preserving `sourcePersistentLearningSha` for audit.

The Repair fallback uses both historical Repair and recent Learning negative ledgers, counting only fingerprint failures with an explicit executed-child receipt (`executionObserved is True`). A reserved/generated-only or legacy unverified failure is not an executed-negative experiment and cannot remove a valid hypothesis. Malformed **individual** historical rows are quarantined with an explicit `malformed_rows` counter while valid sibling priors survive; invalid top-level schema/provenance or stale non-neutral source results in `imported=false` and does not interrupt Repair. An explicitly required fresh external Brain guidance request remains fail-closed. No inferred output stream, identity, publish permission, or decoded playback follows from a successful import.

The regression lives in `tests/brain_persistent_learning_guidance_import_test.py` and `tests/brain_external_llm_guidance_import_test.py`, both required by CORE Workflow Gate. The separately pinned Brain code, actual executed source bytes and client playback remain independent proof stages; all four production manifests stay untouched.

## 2026-12-07 — Frontière Brain-LLM : validation typée, quarantaine par ligne, empreinte obligatoire

Le passage d'une proposition Brain-LLM à une expérience publique est une frontière de confiance, pas une preuve d'exécution. Pour les seules propositions dont l'expérience est *absente*, `from_proposal` applique les valeurs par défaut de la stratégie. Un champ explicitement présent mais mal typé est rejeté : politiques/roles de type chaîne et membres autorisés, liste de rôles non vide, options booléennes natives, budgets entiers bornés. Aucun fallback silencieux ne peut changer l'empreinte d'un essai demandé.

`brain_llm_guidance.sanitize` traite chaque ligne indépendamment : une proposition invalide est écartée, sans muter de provider ni interrompre la validation des autres lignes. Le champ `abstain` est obligatoire et doit être littéralement `false`, conformément au schéma advisor du Brain épinglé : absence, chaîne « false » et booléen true n'autorisent aucune ligne. La déduplication n'intervient qu'après une expérience valide et son fingerprint canonicalisé. À l'import d'un prior externe, `schemaVersion` doit être exactement l'entier 1 ou 2 ; le schéma V2 exige un `experimentFingerprint` SHA-256 hexadécimal explicitement fourni et correspondant aux paramètres, tandis qu'un V1 explicite reste historique/diagnostic sans programme exécutable. Le décodeur générique `validate_public` conserve sa capacité de calcul d'empreinte pour les programmes locaux, **pas** pour l'autorisation d'un document externe sans empreinte.

Les contrats `tests/brain_llm_guidance_contract_test.py` et `tests/brain_external_llm_guidance_import_test.py` sont désormais appelés dans CORE Workflow Gate. Un run vert montre seulement ce contrat ; il n'accorde ni `directMutationAuthority`, ni `publicationAuthority`, ni `proofAuthority`. La génération → compilation → matérialisation → replay sur bytes exacts → identité → décodage client officiel et non-régression restent obligatoires pour toute réparation fonctionnelle.

## 2026-11-28 — Rotation obligatoire d'un executor advisor causalement épuisé

Le mode `llm_repair` signifie une nouvelle hypothèse causale, pas un nouveau texte autour du même executor. Pour un advisor provider-only, un profil devient causalement épuisé uniquement lorsque la mémoire exacte contient au moins trois `llmAdvisorExperimentFingerprint` distincts, réellement exécutés, négatifs et appartenant au même profil installé. Les propositions non exécutées, `not_generated`, `profile_unavailable` ou simples historiques ne peuvent pas épuiser un executor.

Cette dette est partagée entre routing, prompt, schéma et validation finale :
- le routeur peut demander un nouveau raisonnement modèle ;
- le prompt compact conserve `exhausted_advisor_profiles` même sous forte réduction CPU ;
- le layer causal à haute confiance reste contraint ;
- le `strategy_prior` dont l'executor est épuisé est déverrouillé pour cette décision seulement ;
- le schéma restreint alors la stratégie aux executors installés non épuisés ;
- si le backend ignore encore le contrat et répète un executor épuisé, le plan devient une abstention diagnostic-only. L'expérience proposée peut être conservée pour mémoire, mais elle ne reçoit ni mutation, ni exécution, ni publication.

Cette rotation ne constitue jamais une preuve de réparation et ne propage rien aux siblings. Une nouvelle stratégie doit encore traverser génération, compilation, matérialisation, replay exact-parent, média terminal, identité, lecture stricte/client officiel et non-régression avant tout succès produit.

## 2026-11-28 — Fan-out familial progressif et budget d'oracle isolé

Le scheduler Learning ne doit plus propager une stratégie familiale avant qu'elle ait produit un signal positif validé. Le contrat d'exécution est désormais progressif :

1. Une famille causale exacte sans prior positif validé exécute **un seul oracle**. Le reste des siblings est différé, pas abandonné.
2. Un prior familial validé portant le même `familyKeyHash` et une stratégie de capacité compatible, avec confiance >= 0,50, autorise une cohorte de transfert bornée à **3 providers**.
3. Seul un prior de maturité `trusted`, confiance >= 0,80, autorise le fan-out large, toujours borné par `max_family_providers` (8 dans l'Autopilot courant).
4. Une même apparence de panne n'est jamais une autorité de transfert. Scope, capacité, runtime/protocole, signature causale et profondeur de preuve restent des dimensions de famille.

Le budget interne suit la même logique. Un workflow `oracle-only` avec un unique représentant peut exécuter au maximum **3 hypothèses distinctes** dans son slice de 120 s lorsque le premier essai n'est pas playable, que le plan reste `probe-targeted-repair`, qu'un profil exécutable existe et que l'expérience n'est pas épuisée. Chaque verdict est fusionné dans la mémoire de phase avant le choix suivant, afin que la deuxième hypothèse ne rejoue pas silencieusement la première. Le plafond temporel reste autoritaire. Les cohortes multi-provider conservent un essai ordinaire par provider avant rotation ; les continuations evolved/post-g5 restent soumises à leurs gardes existants.

Aucun de ces mécanismes n'accorde une autorité de publication. Un succès familial, un stream retourné ou une progression de frontière ne certifie pas un provider : il faut toujours bytes générés et appliqués, rematérialisation, identité correcte, média terminal, lecture stricte/cliente officielle selon le niveau de preuve et non-régression. Tant que ces preuves manquent, le résultat reste Learning et le compteur de réparations reste zéro.

## 2026-11-27 — Frontier resolver → player HTML cross-origin

Le contrat source-family possède désormais trois étages distincts : (1) matrice épisode inline, (2) resolver opaque same-origin `/api/lien.php`, (3) cible résolue. Une cible HTTPS résolue qui répond `html_player` et n'est pas same-origin déplace la causalité vers la famille de traversée/extraction player ; elle ne justifie ni une nouvelle version du resolver ni une mutation transport générique sans preuve supplémentaire.

L'oracle de target-shape reste diagnostique : statut, same-origin et enum de forme seulement. URL, host cible, body, jeton et identifiants opaques ne sont pas persistés. La validation terminale reste séparée : bon épisode, média, décodage, audio/langues et client officiel.

## 2026-11-27 — Contrat de version de la preuve entre Oracle et Brain-LLM

Une évolution d'oracle n'est intégrée que si ses champs sanitizés traversent la frontière Brain-LLM. Toute augmentation bornée de requêtes, nouvel enum causal ou nouvel étage de forme doit être couverte simultanément par : producteur NiakVIO, persistance, adaptateur Brain, témoin prompt et tests hostiles. Une ligne valide rejetée par un adaptateur supersédé est une panne d'orchestration, même si le JSON est correctement persisté.

Le resolver V2 a révélé ce cas : NiakVIO conservait une preuve 13-requêtes avec `catalogue_inline_token_resolver_observed_unverified`, tandis que Brain-LLM acceptait encore seulement le plafond V1 de 12 et deux hypothèses antérieures. Brain `2ba59f84` rétablit le contrat exact-parent sans augmenter l'autorité de la preuve.

## 2026-11-27 — Handoff préféré = autorité one-shot, pas verrou permanent

Un exécuteur fraîchement installé doit obtenir un essai représentatif exact avant tout fallback. Tant que le planner marque `learningPreferredSelected=true`, la frontière de mutation exige l'identité stricte entre profil préféré, `allowedProfiles` et profil exécuté. Après un négatif réellement exécuté et persisté, le planner peut marquer `learningPreferredSelected=false` et tourner vers un sibling causal ; le nouveau `allowedProfiles` devient alors l'autorité. Conserver `learningPreferredRequested` dans le plan sert à la provenance, pas à interdire l'apprentissage après l'essai initial.

## 2026-11-27 — Contrat d'intention Brain exécutable

Le plan Brain est une autorité d'exécution, pas une suggestion. La chaîne canonique est : preuve → planner → `allowedProfiles` → matching → générateur → bytes → matérialisation → replay → validation. À la frontière de mutation, le profil réellement demandé doit appartenir au `allowedProfiles` du plan ; un handoff Learning explicitement préféré doit exécuter exactement ce profil. Toute substitution implicite, notamment par `adaptive_runtime_recovery`, échoue avant mutation.

Les registries séparées du planner, du Brain et du runtime adaptive restent les trois gates intentionnelles du FORCE et sont validées comme transaction d'installation. Learning ne possède plus de quatrième copie : il dérive sa vue de la registry Brain, et les gates vérifient la cohérence Brain ↔ runtime. Une capacité promue doit en outre disposer d'un test court traversant réellement planner → matching → mutation ; tester séparément la sélection et le transformateur ne suffit plus.

Ce contrat ne change aucune autorité produit : génération, compilation ou bytes différents ne prouvent ni le bon épisode ni un média terminal. Les gates de rematérialisation, identité, décodage, client officiel et non-régression restent obligatoires.

## 2026-11-27 — Handoff d'executor installé dans Learning

Une capacité Brain promue doit être reliée à la machine d'état qui l'a demandée. Lorsque la queue atteste un resolver source et constate `resolver_installed_replay_required`, elle transmet au planner enfant le couple profil installé + famille causale. Ce canal est Learning-only, sans autorité de publication ou de preuve, et reste distinct du FORCE production. Le planner rejette toute paire qui n'appartient pas à sa table de stratégies.

## 2026-11-27 — Source-family V2 : resolver opaque comme preuve non autoritaire

Après le parser reader-matrix V1, le pipeline peut observer un resolver same-origin de manière bornée. Un couple jeton/id extrait de la page source est éphémère ; seul le contrat `same-origin-api-lien-j-l-v1`, le statut HTTP et trois booléens de forme JSON sont persistables. Une URL `u` HTTPS observée sur runner indépendant reste **diagnostique uniquement** : elle ne prouve ni bon épisode, ni lecteur terminal, ni média, ni client officiel. L'exécuteur V2 doit rester un étage Architecture séparé et ne peut être généré/promu qu'après cette preuve exacte-current-byte.

## 2026-11-27 — Classification challenge structurelle

Le Brain ne doit pas sélectionner une stratégie transport/antibot à partir d'un mot présent dans une page HTML. Le probe provider distingue désormais la **preuve interactive** (header cf-mitigated, challenge-platform/cf-chl/challenge-form, Turnstile/captcha markup, titre de challenge) de la simple prose. Une page 200 ordinaire qui ne contient aucun flux reste négative et peut devenir un gap de route/search ; elle n'acquiert aucune preuve média ni autorité de publication. Ce contrat évite notamment de transformer un reach cross-transport en faux `transport_blocked`.

## 2026-11-27 — État installé des Bloc source-family

Une promotion Architecture FORCE n'est plus assimilée à une dette éternelle. Le runtime vérifie la capacité par son triplet déterministe module + hook classificateur + test et rejoue l'oracle de source-family. Une capacité valide passe de `new_family_required` à `parser_installed_replay_required` et retourne dans Learning. Une capacité absente ou ayant dérivé reste fail-closed et peut demander Architecture FORCE. Le V1 ne possède aucune autorité playback/provider : le resolver réseau et la mutation restent des étages distincts à démontrer.

## 2026-11-27 — Reader-matrix-v2 : frontière modèle / compilateur

Le modèle choisit une grammaire **typée** dans le contrat source-family, mais ne possède ni fichiers, ni Python, ni hook, ni test. Pour `reader-matrix-v2`, la preuve indépendante et la source observée bornent `slotPrefix=eps`, `matrixAxis=reader-slots`, `slotOrder=numeric`, `valuePrefix=lien:` et exigent la déclaration `var`. Une réponse hors contrat est rejetée avant matérialisation et le programme typé rejeté est fourni à l'unique correction Qwen.

Après cette prévalidation, toute panne du parser/hook/test matérialisé est attribuée au **compilateur Brain**, pas au modèle. Le pipeline échoue fermé au lieu de payer plusieurs régénérations identiques. L'oracle multi-épisode reste indépendant et obligatoire.

## 2026-11-27 — Reprise Repair déterministe par cohorte non visitée

Un épuisement de budget peut produire `processedProviders` et `unvisitedProviders`. La continuation n'est valide que si le rapport est marqué resumable, si le dernier Repair du census porte le même `sourceCensusRunId`, la même cohorte sélectionnée et un vrai `timeBudgetExhausted`. Le run suivant reçoit alors les providers non visités encore présents dans la repairQueue comme scope explicite unique. Aucun worker concurrent ni fusion de mémoire concurrente : la continuation reste séquentielle.

## 2026-11-27 — Learning multi-step non-publishable exploration

Learning may retain an intermediate sandbox improvement across a bounded three-round attempt by setting the Deep-loop chain flag, but this does **not** set the production planner exploration bit: `brain_repair_runtime._exploration_chain_enabled()` remains false whenever planner mode is `learning`. Provider proposals still require durable promotion eligibility, positive content identity and at least one playable stream. This closes the one-round throwaway loop without granting publication/FORCE authority.

## 2026-11-27 — Contrats de scope catalogue et budget Learning

Le garde de sortie média est global au produit, donc sa source d'identité provider est `provider_catalog.json` (Global + France), pas le seul manifest Global. Les quatre manifests restent des projections de publication contrôlées séparément. Un filtre ciblé France-only ne doit jamais être classé « provider inconnu » parce qu'il n'appartient pas au catalogue Global.

En Learning fair-share, `provider_deadline` est un budget de rotation et non le budget de phase. Une expiration de route discovery/refresh avec `provider_deadline < work_deadline` est persistée comme `fair_share_slice_exhausted`, sans preuve, puis le provider est remis en retry et la cohorte continue. Seule l'expiration du vrai `work_deadline` peut produire `FIELD_BRAIN_QUEUE_BUDGET_EXHAUSTED` et arrêter toute la phase.

## 2026-11-27 — Propriété causale des expériences advisor après épuisement

Après épuisement des variantes de base, une expérience advisor compatible portant un fingerprint SHA-256 valide est un programme Brain exécutable, pas une simple annotation. Ordre d'autorité : programme positif strict du même provider ; replay FORCE explicitement demandé ; expérience advisor fraîche ; stratégie post-exhaustion codée. Le runtime ne doit persister le fingerprint advisor comme exécuté que si ses paramètres ont réellement possédé le programme testé. Après rejet exact, le fingerprint est filtré et le fallback codé peut reprendre la main. Les gates de lecture, identité et non-régression restent inchangées.

## 2026-11-27 — Escalade modèle après dette exécutée 3/3

Le seuil de trois fingerprints distincts exécutés/rejetés pour `chain_terminal_extractor_v1` est maintenant atteint sur Primewire. La prochaine décision n'a plus le droit de recycler une quatrième recette déterministe du même executor : le Brain-LLM doit passer par `llm_repair`. La preuve attendue comporte séparément le routage, l'appel modèle, la nouvelle hypothèse, son fingerprint, son exécution effective et son verdict de lecture. Aucun de ces stades intermédiaires n'est une réparation provider.

## 2026-11-27 — Compatibilité ascendante des migrations ProviderBase

Les migrations anciennes ne doivent pas exiger textuellement une implémentation supersédée lorsqu'une version ultérieure conserve et renforce son invariant. V14 accepte l'ancien crawl direct de huit détails ou le contrat V28 complet : huit détails corrélés maximum, résolution individuelle, crawl du même ensemble borné, déduplication et cap global. Une disparition de l'un de ces éléments reste fail-closed.

## 2026-11-27 — Seuil de causalité Primewire : 2/3

Pour `chain_terminal_extractor_v1`, seules les hypothèses réellement exécutées avec fingerprint comptent : `c1c5bdb3...` (g2) et `9ebbb0c3...` (g3). Les deux ont produit un stream non jouable et ont été rejetées. Le troisième fingerprint doit être exécuté avant que l'escalade Qwen soit autorisée. Une guidance synthétisée mais non exécutée, comme `5a773898...`, ne débite pas ce budget.

Pré-route et planner lisent désormais la même mémoire cross-day en `advisor_only`; leurs résumés exposent le nombre de sources mémoire advisor pour preuve.
## 2026-11-27 — Pré-route et planner partagent la même dette

Le pré-route qui décide de démarrer Qwen et le planner advisor-only qui choisit l'expérience doivent consommer la même mémoire cross-day et le même mode `advisor_only`. À partir de Brain `ffa619b0`, les deux CLI acceptent la mémoire advisor supplémentaire ; NiakVIO leur transmet `brain-learning-input/previous.json`.

La progression V72 est causale mais non fonctionnelle : nouveau fingerprint exécuté, 1 stream observé, 0 playable. Elle autorise une nouvelle hypothèse, pas une réparation comptée.
## 2026-11-27 — Pont cross-day → routage Brain-LLM

La décision d'appeler Qwen doit consommer la même mémoire négative que le filtre de guidance et le runtime. La mémoire cross-day Learning est une autorité d'**exclusion d'hypothèses exécutées**, jamais une autorité de preuve média ou de publication. NiakVIO transmet `brain-learning-input/previous.json` au planner Brain-LLM ; l'adapter projette seulement les champs d'expérience sanitizés et fusionne les doublons sans pouvoir dégrader un `executionObserved=true`.

Le seuil de trois fingerprints exécutés distincts par même executor reste inchangé. L'objectif du raccordement est d'éviter les répétitions silencieuses et de permettre l'escalade Qwen quand la dette réelle l'exige, pas d'accélérer artificiellement le compteur.

## 2026-11-27 — Unifier la mémoire du synthétiseur et du filtre de guidance

La sélection du prochain meta-gap et son rapport d'épuisement doivent voir exactement les mêmes négatifs exécutés que le filtre final. Learning cross-day et Repair canonique sont donc joints en lecture seule avant `synthesize_rows`; aucune ligne n'acquiert d'autorité supplémentaire. Un fingerprint absent de Repair mais rejeté en Learning doit être traité comme déjà exécuté pour l'ordonnancement de l'hypothèse suivante.

## 2026-11-27 — Mémoire cross-day des hypothèses LLM

Le ledger runtime et la mémoire cross-day doivent partager la même identité : provider/version/failure/signature/profile + positive-program fingerprint + strategy-implementation fingerprint + **LLM experiment fingerprint** + génération/variante. Le fingerprint LLM est un SHA-256 sanitizé, jamais du contenu modèle ; guidance kind et meta-gap generation sont une provenance bornée. Une hypothèse exécutée/rejetée doit survivre à la sérialisation quotidienne afin que le planner change réellement de stratégie au run suivant.

## 2026-11-27 — Méta-gap : fingerprint = identité d'expérience durable

Une stratégie Qwen/meta-gap ne peut pas être identifiée uniquement par son profil et sa génération de base. Son `llmAdvisorExperimentFingerprint` fait partie des bytes/logiques de l'hypothèse et doit traverser : plan → event snapshot → ledger de phase → mémoire Learning → mémoire Repair/planner. Le merge Learning utilise la même identité que `brain_repair_runtime._memory_entry_key`, y compris le fingerprint LLM. Ainsi `failedFingerprint()` peut supprimer une hypothèse déjà exécutée et le plafond de trois fingerprints peut réellement faire changer d'exécuteur.

La publication de la mémoire doit être un vrai merge trois voies. Le snapshot exact `brain-learning-input/previous.json` restauré par le job sandbox fait donc partie de l'artefact transmis au job Publish ; sans lui, le code de merge base/previous/current est inactif et des runs concurrents peuvent perdre des expériences.

## 2026-11-27 — Budget de causalité des stratégies évoluées

Une suite de profils versionnés appartenant à la même méthode `brain-evolved-executable-transition` n'est pas une preuve de nouveauté illimitée. Après trois implémentations distinctes réellement exécutées et rejetées dans la même famille causale, le planner doit changer de méthode. Les non-exécutions (`profile_unavailable`, `not_generated`) restent une dette de génération/architecture et ne sont pas débitées comme échecs runtime. Une architecture FORCE fraîche peut toutefois imposer une fois son profil exact sur le représentant afin de tester une nouvelle implémentation validée.

L'épuisement des expériences de base est défini par les variantes de base puis la génération finale complète (g2..g5 selon la policy), pas par cinq numéros de variante seuls.

## 2026-11-26 — Requeue Fast Repair : continuité de mémoire négative

Toute requeue Fast après détection de SHA obsolète doit préserver le `prior_fast_run_id` reçu. Cette valeur n'accorde aucune mutation : le run suivant n'importe que la mémoire négative après validation same-repo/same-workflow, ancestry et absence de drift des bytes/runtime autorisés. Un requeue préflight ne doit jamais casser cette chaîne.

## 2026-11-26 — Fraîcheur d'autorité des handoffs Repair/Remat

Un handoff LEARN est une autorité d'orchestration uniquement s'il porte le `sourceCensusRunId` et le `sourceCensusSha` exacts du census courant. Les lignes anciennes restent utiles comme expérience négative/historique, mais ne préemptent pas le propriétaire causal actuel. Fast Repair, Remat et Repair parallèle écrivent tous cette provenance.

## 2026-11-26 — Fermeture de boucle Remat → Learning

REMAT_TEST reste un diagnostic read-only. Quand ses bytes reconstruits diffèrent mais que le current-byte retest reste non playable/non verified et que le report demande explicitement de retrouver/reconstruire le programme candidat, le verdict devient un handoff LEARN sanitizé. Le workflow de persistance, séparé du Remat, est seul autorisé à écrire ce registre. Un Remat strictement vérifié retire la dette. Sans action causale explicite, le propriétaire n'est pas changé.

## 2026-11-26 — Gate de phase : ciblé ≠ automatique global

Les flags `automatic_brain_repair/learning` contrôlent l'automatisation flotte entière. Une campagne causal-owner explicitement bornée doit utiliser des flags ciblés distincts, et n'est exécutable que si `checkpoint_required_before_brain=false`. Le plan causal conserve l'autorité de cohorte ; ces flags ne créent ni mutation ni publication authority.

## 2026-11-26 — Propriété causale avant scope Learning

La repairQueue est une file de symptômes, pas une autorité d'exécution. Le scheduler doit compiler le batch plan et le census exacts via le routeur commun, retenir uniquement les rows BRAIN_LEARNING dispatchables, puis ajouter uniquement les handoffs explicites owner=LEARN encore courants. Les mémoires négatives choisissent la stratégie mais ne changent pas le propriétaire causal. Un mismatch run/SHA du batch plan fail closed.

## 2026-11-26 — Scheduler family-first : scope Repair avant frontier

Le frontier causal ne doit jamais être calculé sur le portfolio complet simplement parce qu'un Fast-Handoff existe. La frontière d'exécution d'une phase Repair/Learning est l'explicit cohort ou, à défaut, la dette `census repair + exhausted handoff` actuelle. Le backlog de reconstruction et les provider-local hors Repair restent observables et différés. Les siblings d'une même famille restent différés jusqu'à mémoire commune puis replay indépendant. Le parallélisme n'est activable qu'avec stages/workers isolés et fusion déterministe des expériences.

## 2026-11-24 — Transport de provenance d'identité dans le worker

Une preuve provider peut être correcte avant le worker et devenir inconnue après sérialisation. Le worker est donc un maillon explicite de la chaîne d'identité. Il ne doit ni supprimer une provenance gérée, ni faire confiance à des champs arbitraires d'un provider. Les autorités `niakvioIdentity*` sont copiées seulement quand les bytes du provider contiennent le managed STARTFIX et le marqueur NiakVIO associés, puis après validation stricte des scalaires. Le validator final conserve l'autorité de contradiction et de match ; le worker ne transforme jamais une URL lisible en preuve.

## 2026-11-24 — Freshness obligatoire des parents source-family

Une rematérialisation Core change les bytes provider et invalide les témoins source/natifs liés au SHA-256 précédent. Le frontier catalogue doit rester fail-closed tant que le parent Android TV officiel et le probe indépendant ne portent pas exactement le SHA-256 du bundle courant. Un trigger FORCE ne peut pas remplacer cette fraîcheur : il peut apprendre, mais il ne doit pas promouvoir un source-family Bloc avec un digest historique.

## 2026-11-24 — Publication Core V21 et préflight FORCE

Le Core identité publié est désormais recoupé contre les quatre manifests : 75 bundles actifs uniques = 75 entrées du rapport de matérialisation, tous avec CORE.STREAM_IDENTITY.V1, le script global d'identité et un fixed point SHA256. Le census suivant reste 0/102 fresh : la preuve statique de propagation est distincte de la preuve fonctionnelle.

Le FORCE 45312901394 n'a pas exécuté le modèle : un test de workflow obsolète rejetait le nouveau staging exact. Le test est corrigé pour contrôler le staging des changedFiles du rapport et l'export vérifié, au lieu d'exiger le staging de répertoires entiers.

## 2026-11-24 — FORCE : intégrité de la transaction de promotion

Le rapport doit porter les SHA256 des bytes effectivement appliqués et le provider ciblé. Export Git depuis les chemins exacts du rapport, y compris les créations via intent-to-add ; les headers du patch doivent être identiques au set annoncé. Le garde après git apply revalide les trois chemins déterministes du compilateur et les empreintes, puis exécute le vrai classificateur et l'oracle indépendant. Ne pas confondre cette promotion architecturale read-only avec une mutation de provider.

## 2026-11-24 — Source-family : distinction slot lecteur / position épisode

**Supersède l'hypothèse V49 du 21 novembre.** Le diff de référence indépendant `414c9bc8` établit pour cette implémentation que les tableaux numérotés représentent des lecteurs et que la position à l'intérieur de chaque tableau représente l'épisode. Il faut préserver les cellules vides (pas de décalage d'index) et vérifier la sémantique sur le site courant puis sur le client officiel. Les deux oracles Brain sont corrigés en conséquence ; la référence reste une hypothèse de protocole, non une preuve de lecture. Les précédents essais sous l'oracle transposé ne sont pas réutilisables comme preuves positives.

Le contrôle Core des coordonnées contradictoires multiples est central et doit être rematérialisé dans tous les bundles actifs des quatre manifests. Deep ne s'arrête plus sur une qualité HD seule : identité positive et probe acceptable sont nécessaires.

## 2026-11-24 — Identité épisodique : contrat commun des validateurs

La validation de TV/anime doit distinguer l'identité du programme de l'identité de l'épisode. Le titre ou la durée, même compatible, ne constituent pas seuls une preuve. La saison 0 est une valeur explicite et non un défaut. Toute contradiction de coordonnées explicitement observées dans un label, filename ou chemin/paramètres d'URL terminale est négative, même si le titre concorde. Les cinq chemins de validation partagent la règle episodicIdentityRequired ; le transport et la durée restent des observations distinctes. Les films conservent leur comportement antérieur. Les assertions synthétiques ne certifient pas les mappings provider ni la lecture officielle : les épisodes adjacents doivent être rejoués sur bytes générés, sans confusion de numérotation canonique/absolue.

## 2026-11-21 — Contrat source `epsN` — **SUPERSEDE** : axe corrigé le 24/11

Cette section avait initialement conclu à tort que `epsN` désignait l'épisode. **Ne pas utiliser cette hypothèse.** La référence indépendante `yuzono/anime-extensions@414c9bc8c8c2b904232264f279d9b4e814c4bde9`, le compilateur Brain courant et ses tests convergent sur le contrat de référence suivant : **`epsN` désigne un slot lecteur ; l'index dans chaque tableau sélectionne l'épisode demandé.** Les cellules vides doivent être conservées pour ne jamais décaler les épisodes. Cette sémantique reste une hypothèse source jusqu'à preuve sur la source courante ; elle ne constitue ni une identité épisode NuvioTV ni une autorité de publication.

Le test négatif doit donc rejeter l'ancien parseur transposé « un tableau = un épisode ». La validation finale reste : source courante épinglée, résolution opaque bornée, média terminal, identité épisode/langue/audio et lecture décodée NuvioTV.

## 2026-11-21 — FORCE source-family : algorithme modèle, test généré par le Brain

Le dernier FORCE Qwen 7B `44833212893` a franchi le blocage de raccordement Python, mais échoué à la compilation du **test fourni par le modèle** : des guillemets HTML internes non échappés rendaient le `testCode` invalide, malgré trois réessais. C'était un défaut de contrat de génération, pas un échec prouvé du contrat source du provider.

Le schéma strict `sourceFamilyProgram` reçoit désormais **exactement** `moduleCode`, `runtimeFind` et `runtimeReplace`. L'algorithme du parseur et le hook réel sont générés par Qwen ; le Brain possède l'ancre runtime, les chemins, la transaction et la création du fichier de test. `_source_family_contract_test` construit une fixture `eps1/eps2` avec `repr` pour des littéraux Python valides, vérifie la syntaxe avec `ast.parse`, puis le validateur matérialise les trois fichiers et exécute ce test **en plus** de l'oracle indépendant sur les vrais bytes générés. Le modèle n'a aucune autorité de modification des tests, du provider, de ProviderBase ou des quatre manifests.

Un test de contrat compilé n'est pas un test de lecture : il reste obligatoire d'obtenir après FORCE une mutation de provider produite par Brain, matérialisée, relue, puis un flux terminal décodable du bon épisode avec audio sur le NuvioTV officiel et un sibling réellement compatible, avant propagation familiale.

Par ailleurs, l'enrichisseur de corpus natif conserve les lecteurs observés dans `nativeReaderObserved`, mais compte désormais dans `mediaVerified` seulement les lecteurs classés sains ; les échecs restent des observations exploitables par Learning. Une observation seule ne vaut pas un média validé.

## 2026-11-20 — Deux types de génération FORCE : évolution de profil ≠ nouvelle famille de protocole

Le chemin `requiresNewExecutableRepairProfile` était conçu pour `branch_body_edit` et `compile_recovery_program` : choix de combinaisons déjà installées, registre de profils hérités, clone AST rejeté et trois surfaces de raccordement. `catalogue_inline_token_episode_source_family_v1` n'est **pas** une évolution vN : il lui faut reconnaître une source `epsN`/jeton et devenir un Bloc nouveau. Un flag `requiresNewSourceFamilyLego` distinct dirige maintenant le materializer FORCE vers `edits` allowlistées et non `recoveryProgram`. Validation spécifique : module Python pur `scripts/brain_layers` contenant `parse_episode_source`, import et appel depuis fonction active `brain_repair_runtime.py`, test synthétique couvrant `eps1`/`eps2` et `lien:`, aucune dépendance réseau/process ni génération orpheline. Le test est exécuté transactionnellement après syntaxe et avant acceptation ; échec => retour aux bytes initiaux et correction modèle. Le rapport enregistre empreintes de code sans tokens ni URL média. Ce mécanisme crée la **possibilité de générer le prochain exécuteur**, mais ne fournit ni identité catalogue ni médias : validation officielle toujours obligatoire.

## 2026-11-20 — Meta Learning : préemption des anciens profils par une famille de contrat source typée

L'étape `build_brain_architecture_proposal.py` regroupait une absence de capacités source avec les autres `repair_strategy_exhaustion_cohort` et donnait au modèle FORCE un blueprint générique de nouvelle tentative de parcours de routes. Après le Learning [44810068036](https://github.com/niakw/NiakVIO/actions/runs/44810068036), la file génère une signature `sourceContractFamilyDeferredProviders` / `sourceContractFamilyExecutableStatus=new_family_required` et une autorité strictement `native-parent-and-independent-source-exact-current-js-diagnostic-only`. Le blueprint `catalogue_inline_token_episode_source_family_v1` n'apparaît que si cette signature, les compteurs exacts et les groupes différés concordent; il est inséré *avant* les anciennes recettes dans `strategyBlueprints` pour pouvoir être sélectionné par `brain_architecture_force_materializer.py`. Ses contraintes décrivent un Bloc familial Brain-owned, des négatifs déjà mémorisés, le mapping épisode/langue et un terminal média réellement vérifiable. `forcePromotionEligible=true` autorise seulement la **génération candidate de code Brain allowlisté**, jamais la promotion des JS, manifests ou un label `FULL OK` sans client. Tests positifs/hostiles dans `tests/brain_architecture_source_contract_blueprint_test.py` ; CI Oracle [44811248835](https://github.com/niakw/NiakVIO/actions/runs/44811248835) SUCCESS. Il reste à produire et tester le code par le modèle, pas seulement ce contrat.

## 2026-11-20 — Alignement guidance / file Learning : source-contract-familial non exécutable

La conversion LLM → guidance peut désormais signaler `new_family_required` sans ancienne recette. Mais `run_brain_learning_queue.py` lançait de manière indépendante `run_brain_learning_sandbox.py`, qui conservait l'accès aux profils historiques. Le cas Anime-Sama [44808663056](https://github.com/niakw/NiakVIO/actions/runs/44808663056) l'a démontré après une guidance filtrée à zéro : le Lab répétait `search_contract_inference_v1`. L'intégration `5b3a25ec` utilise la fonction existante d'attestation stricte sur le registre officiel Android TV et le runner indépendant, même fixture/run/SHA et digest JS actuel, toutes autorités fausses. Elle classe uniquement cette signature en famille `new_family_required`, n'initialise plus le Lab pour un cohort entièrement bloqué et n'exécute plus les profils génériques sur les bytes inadaptés. Dans la sortie, `resolved=false`, `finalLab=null`, aucune tentative/lecture et compteurs de reports exacts. Dès que les bytes provider changent, l'attestation doit être renouvelée : un ancien témoin ne bloque donc pas indéfiniment un candidat effectivement rematérialisé. Le mécanisme n'est pas encore le générateur source-famille : ne pas compter les reports comme correctifs.

## 2026-11-20 — Diagnostic advisor ≠ expérience exécutable ; arrêt des fallbacks incohérents

L'ancien prior de stratégie était figé et ne pouvait pas suivre un nouveau contrat de source ; ensuite le prompt compressé perdait le témoin ; ces deux défauts ont été corrigés (`154e80fa`, `7eefe860`). Le Learning `44803384555` a exposé une troisième rupture : dans `BrainPlanner.plan`, le filtre de mémoire négative calculait impérativement l'empreinte d'une expérience même lorsqu'une nouvelle hypothèse `catalogue_inline_token_episode` ne disposait pas encore d'un profil au schéma complet. L'erreur était traitée comme échec de modèle et déclenchait le filler NiakVIO générique. Le Brain `72e8823e` convertit **uniquement** ce cas source-pinné et advisor-only en proposition `abstain` ; les autres erreurs restent fail-closed. Dans NiakVIO `16e420dd`, le filler compare le ledger CI indépendant à la mémoire officielle native et aux bytes JS actuels. Si la famille source inline est réellement attestée et qu'aucun exécuteur familial n'existe, il **refuse de substituer un vieux profil généraliste**, supprime ses lignes précédentes dans ce seul groupe et demande `new_family_required`. Cela ne donne aucune capacité de lecture et ne remplace pas le générateur Bloc ; le contrat passe par génération Brain, compilation/bytes, replay NuvioTV, identité et non-régression avant publication.

## 2026-11-20 — Contradiction de source contre un prior historique trop confiant

La récupération du témoin `source_contract_witness` dans le prompt était nécessaire mais insuffisante : un prior de confiance >=0,90 fixait la stratégie et la couche dans `advisor_schema_for`, puis `BrainPlanner.plan` refusait toute divergence. Le Brain CI-validé `7eefe860` ajoute `source_contract_challenge` dans le JSON Schema advisor, un prompt challenger explicitement diagnostic et une exception correspondante dans la validation finale, **mais uniquement lorsque** `_source_contract_prompt_witness` trouve un parent Android TV officiel exact et une observation indépendante du contrat source attestée pour le même provider/fixture/run/SHA/digest. Une ligne standalone/forgée ne déverrouille rien. Ce challenger reste `advisor_only` (aucune mutation), ne certifie ni site, ni bonne œuvre/épisode, ni média terminal ; la génération/compilation du nouveau Bloc et sa validation sur octets rematérialisés restent distinctes.

## 2026-11-20 — Protection du témoin de contrat source dans le budget prompt

Le connecteur Brain `550a38d0` joignait déjà l'expérience catalogue/source indépendante aux bytes exacts NuvioTV. Mais le budget `build_prompt_payload` a été démontré en échec sur `44800473836` : réduction des observations génériques aux deux premières, excluant la source inline récente. Brain `154e80fa` conserve un champ de haut niveau `source_contract_witness` de taille bornée et d'origine strictement attestée, soumis aux autorités toujours fausses. La réduction du corpus ne peut effacer ce signal sans échec de budget explicite ; l'essai end-to-end NiakVIO est nécessaire pour qualifier le mécanisme. La classe `catalogue_inline_token_episode` ne prouve pas un film ou une lecture sur le client, et aucune propagation sibling n'est permise.

## 2026-11-20 — Contrat de lecture du registre source catalogue dans Brain

`automation/brain-catalogue-source-probe-history.json` est une source externe indépendante non autoritaire et non cliente. L'adaptateur Brain `550a38d0` ne lit une ligne qu'avec les indicateurs autoritaires tous faux, schéma strict, provider, fixture, digest actuel et scope manifests, run source natif et SHA du vrai client exact. La ligne doit correspondre à une observation officielle NuvioTV préalablement sélectionnée par son propre filtre exact-byte avec `appSelected`, `readerEvidenceComplete`, `nativeExtractionZeroObserved` et les signatures sources 404/200 HTML. Les champs transférés sont une liste bornée de trois hôtes et quatre classes HTTP, une classe de saison `catalogue_inline_token_episode`, un slug candidat non vérifié et des compteurs bornés. Même en présence de l'inline détecté sur le runner, **`sourceContractVerifiedOnOfficialTv=false`**, identités catalogue/épisode fausses, autorité de mutation fausse. Le Brain peut rechercher un changement de protocole mais ne doit ni copier le slug comme vérité, ni considérer un lien comme média.
## 2026-11-20 — RAG source-shape non autoritaire, oracle de migration des épisodes

L'implémentation upstream Anime-Sama FR [414c9bc8](https://github.com/yuzono/anime-extensions/commit/414c9bc8c8c2b904232264f279d9b4e814c4bde9) observe un changement de schéma vers des scripts HTML contenant `epsN`, `lien:`, `epsJeton`, `epsMeta`, `lecteursInfos` et `languesDispo`. Le Bloc NiakVIO actuel s'attend à des liens complets dans `episodes.js` ; le run NuvioTV 44781039914 reçoit des scripts 404 et du HTML en 2xx mais ne prouve pas encore un corps d'épisode inline actuel. L'oracle NiakVIO `scripts/brain_oracles/catalogue_inline_episode_source.py` classe ces schémas en lecture seule sur corps fournis localement, sans persister les contenus et sans pouvoir de mutation (CI 44790230908).

Brain `fadebb10` améliore `DocumentStore.search` : seuls les enums admis d'une observation officielle TV source-pinnée, sélectionnée et complète alimentent la requête RAG ; aucun texte, URL, cookie ni token arbitraire n'y entre. Les documents `docs/brain-oracle-*.md` obtiennent le rôle `source_contract_reference` ; un document doit lui-même citer le provider exact et la signature reconnue pour bénéficier d'un emplacement réservé parmi les quatre résultats. Les témoins falsifiés ou non sélectionnés ne bénéficient d'aucun transfert. RAG = hypothèse de contrat, **pas preuve de cause, mutation, publication ou lecture**. Le modèle Qwen exécuté lors de Learning 44790842551 employait encore le Brain antérieur `5d0e1448` et a choisi d'anciens profils sans amélioration terminale : nouvelle exécution exacte requise avant d'attribuer un gain à ce fix.

## 2026-11-20 — Routage mult-providers après ingestion native

Le replay officiel Android TV 44781039914 (source e7c7c920, Anime-Sama Mushoku S01E01) a prouvé 0 flux et zéro lecteur atteint malgré une sélection client et un contrôle QuickJS 1/1 corrects. Le feedback 44784359819 a effectivement importé les signatures script_http_missing et script_html_2xx dans le ledger et choisi llm_diagnose. Son plan est diagnostique seulement : modelExecuted=false.

Le connecteur Brain de feedback plafonnait à quatre premiers couples provider/fixture après une ingestion jusqu'à 96 observations. La correction Brain 5d0e1448 retient jusqu'à 96 enregistrements préfiltrés du même SHA/run, regroupe par type de média et forme de symptôme, puis sélectionne au plus 12 représentants vérifiés par l'adaptateur source/manifest/digest. Les compteurs de groupes et observations non routés restent explicites. Une signature commune n'est PAS une preuve de cause commune et ne donne pas autorité pour modifier d'autres providers. Le modèle n'est toujours pas exécuté dans ce pipeline de feedback ; la génération, la compilation et la validation native d'une réparation sont des portes supplémentaires.

## 2026-11-20 — Chaîne de preuves mult providers et discrimination script manquant/HTML

Le collecteur Android TV conserve un ensemble borné de 96 signatures uniques `sourceLogIndex + route provider/fixture/type + pattern`, ce qui empêche les retries d'un provider d'effacer les preuves des siblings. Le convertisseur Learning conserve jusqu'à 96 observations source-pinnées par rapport au lieu de 32. Les deux étapes transmettent des énumérations privées de tout URL, hostname, HTML et autorité réparation ; une cohorte synthétique de 60 providers est contrôlée par test.

Le routeur Brain `ba2ba1d` a deux voies distinctes de preuve TV complète, source-scopée et extraction à zéro : réponse HTTP 2xx qui contient du HTML, ou ressource JS 404/410 sans HTML prouvé. Dans ce deuxième cas `discriminate_missing_episode_script_resource`, aucune cause WAF/slug/domaine n'est devinée ; il faut une vérification en lecture seule et un représentant causal avant toute génération, puis vidéo/épisode/audio et non-régression sur le client officiel avant publication. `allowed_mutations=[]` ; le résultat `llm_diagnose` n'est pas en soi une exécution LLM ni une réparation.

## 2026-11-20 — Séparation de la panne repo transport et des ressources episodes.js au niveau Brain

Le lecteur de diagnostics natifs `engine_v2/scripts/diagnose-native-reader.mjs` sépare maintenant deux observations. Dans le chargement du dépôt, le message générique du parser n'autorise plus à lui seul une mutation Core/manifest si la *même* exécution client+fixture+host manifeste une erreur DNS sur une ressource indépendante. C'est un diagnostic **corrélé**, jamais une causalité DNS certaine ; un statut HTTP explicite du manifest (même sans fixture dans son marker) a priorité et reste dans l'analyse via une jointure locale fichier/client/hôte. Cette jointure ne persiste ni URL, ni domaine, ni réponse brute. Les permissions de proposition Core/manifest de l'agrégat sont dérivées des preuves effectivement admises, pas du seul état `evidenceComplete`.

Pour les ressources `episodes.js`, le parseur de séquence `PluginRuntime` enregistre uniquement `script_http_missing` (404/410) et `script_html_2xx` (HTTP 2xx avec `<!doctype html>` ou `<html>`) sur une route provider réellement active. Il n'enregistre ni lien source, ni contenu, ni hostname. L'artefact `*-brain.json` contient `sourceScriptShapeDiagnostics` diagnostic-only, et `scripts/ingest_brain_android_tv_emulator.py` conserve dans le ledger un unique ensemble borné `nativeSourceScriptShapePatterns` après attestation de l'identité, de la sélection TV, du source SHA et des flags non-authorité. Le routeur Brain-LLM `b4297b85` demande un diagnostic de **forme de source** dans cette situation avant de générer quelque mutation que ce soit. Le 200 HTML n'est pas prouvé WAF ; le 404 n'est pas prouvé slug erroné.

La correction de provenance Brain `b4297b85` refuse également d'extrapoler un candidat V31 reçu sur un SHA client, un run, une fixture, un type ou un SHA source différents du V29/V30 original. La preuve V31 antérieure reste un candidat avec télémétrie de décodage mais sans capture vidéo pertinente ; elle ne justifie ni promotion, ni fanout, ni quota. **0 réparation produit certifiée.**

## 2026-11-20 — Découplage télémétrie de décodage / pixels affichés et état positif V31

Le pipeline distingue désormais explicitement trois portes : `FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT` (2 streams), `FIELD_NATIVE_PLAYER` (lecteur officiel déclarant Played + résolution) et **pixels réellement visibles lors de ce Played** (screenshot in-player distinct). L'artefact V31 44753273273 est positif aux deux premières, mais ses 10 screenshots ne démontrent pas la troisième : `player-result` était pris sur `FIELD_NATIVE_PLAYER_ENTRY` avant le résultat et, de plus, le test ferme l'activité en finally avant l'émission du résultat. Le nouveau `FIELD_NATIVE_PLAYER_VISUAL_READY` est émis pendant l'activité uniquement pour un candidat isolé, avec hold borné, **avant** de manipuler l'overlay des pistes audio ; le watcher capte `player-visible`. Ni vidéo décodée, ni image de l'épisode ne doivent être affirmées à partir de ce seul marqueur : un véritable PNG non-login est nécessaire et l'identité doit être contrôlée séparément.

Le Brain, source exacte `69c45641` (CI 44766823824, sécurité 44766823941), importe un seul résultat V31 strictement lié à l'expérience V30 négative/restaurée, au run, au SHA source et JS, au contenu/fixture et au client TV. Il décide `verify_hls_receipt_dedupe_visual_audio_family_before_promotion`, sans rééditer V29/V30/V31 ni donner d'autorité publication. Pin/gitlink NiakVIO `61777e41` cohérents. La famille est non qualifiée tant que le replay TV baseline Mushoku [44765346840](https://github.com/niakw/NiakVIO/actions/runs/44765346840) n'a pas produit de preuve, après correction `eaddb9d8` du mismatch clé ADB cache invité/serveur. Les deux échecs de la première cohorte 44762494993 étaient ENV avant exécution, pas des providers cassés. Maintenir `validatedRepair=false`, `publicationAllowed=false`, `modelExecuted=false`.

## 2026-11-20 — V31 Core receipt-dedupe : validation du mécanisme et frontières

Le V30 gardait la réponse HLS `__nuvioCoreMediaProofV1` issue du GET réussi, mais `_crawlDirectMedia` pousse aussi les liens `.m3u8` extraits du HTML **avant** de les explorer. `_dedupeStreamRows` gardait historiquement la première ligne de même URL + headers ; la seconde, avec le corps HLS, disparaissait. `native_hls_root_receipt_dedupe_v31.py` applique V30 + remplace cette déduplication par un index de clé de lecture : elle conserve la ligne/metadata initiale, et ne la complète par le reçu que si URL identique, headers identiques, `kind=hls`, taille bornée et manifest `#EXTM3U` structurel. Aucun corps HLS signé n'est persisté ; le consommateur Core valide encore variants, segments et tracks, et le sanitizer enlève la preuve privée. NiakVIO n'applique ce code que dans un **ProviderBase workspace remat** ordonné par l'expérience Brain vérifiée, jamais dans un JS provider manuel ni dans les quatre manifests.

Chaîne fermée source-pinnée : négatif V29 exécuté → négatif V30 exécuté/restauré → Brain-LLM `9461b1ab` choisit le nouveau programme typé `native-hls-master-receipt-dedupe-v31` → `persist_brain_native_hls_dedupe_followup.py` sauvegarde la preuve parent et un fingerprint distinct → `prepare_native_candidate_remat.py` refuse source, runtime, run et baseline divergents → compilation ProviderBase V31 → asset officiel TV SHA256 vérifié → run TV [44753273273](https://github.com/niakw/NiakVIO/actions/runs/44753273273) → verdict nested `candidate_terminal_decode_observed` (2 flux, vidéo 864×488, 1 435 s, première image 2,733 s) → rollback de l'asset candidat. **Tous les droits de publication et validation restent à false** ; le mécanisme est prouvé pour un seul couple provider/fixture et doit être requalifié sur d'autres causes avant propagation. `modelExecuted=false` est explicitement conservé dans la provenance Brain.

Deux observateurs restent indépendants : le **lecteur officiel** a réussi, mais le `FIELD_NATIVE_TRANSPORT` après lecteur renvoie 403 sur un master HLS déjà consommé. L'analyse ne doit pas transformer ce second GET en échec du lecteur ni le succès du lecteur en preuve de validité du second GET. Dans la même trace, la liste UI `pm,at` ne prouve pas l'audio FR/JA malgré les tags `#EXT-X-MEDIA` présents ; le harness `native_player_diagnostics_codegen.py` a été durci au commit `26ed7a946` pour exiger noms de langue entiers ou tags ISO complets. À re-mesurer en vrai NuvioTV avant promotion. Les fixtures d'identité S00, la variété des backends et la cohérence audio HLS doivent rester des gates distincts.

## 2026-11-20 — V30 typed Core HLS root receipt is a Brain-generated *experiment*, not a provider patch

For signature `sameMediaRootSuccessThenForbidden` on a source-pinned official TV **pre-player** HLS root, the Brain first requires a *distinct* source-pinned V29 origin-priority candidate with `candidate_zero_stream`, `candidateExecutionObserved=true`, `candidateRestoredObserved=true`, no decoded video and no publication authority. `NiakVIO-Brain-LLM/src/niakvio_brain_llm/native_hls_receipt_experiments.py` deterministically emits `native-hls-master-receipt-v30` with fingerprint anchored to original provider JS SHA, original native run/source, official TV client SHA, exact fixture/type, and the prior V29 run/source/JS SHA. The Brain adapter also supplies already-persisted V30 fingerprints so the same failed experiment cannot loop. This is a typed Bloc program selection (`modelExecuted=false`), not an executed text-generation model.

`BRAIN - Android TV Emulator Feedback` persists the V30 follow-up **under** the V29 experiment, serialized by the existing evidence lock, then source-pinned dispatches `native-corpus-device-targeted.yml` as a **candidate-only** official-TV test. `scripts/prepare_native_candidate_remat.py` confirms unique original negative/baseline/current published JS SHA and fingerprint before passing a V30 context only to `scripts/materialize_provider_v3_one.py`. The latter compiles `scripts/provider_patches/native_hls_root_receipt_v1.py` into *isolated workspace* ProviderBase bytes, not a provider-specific override or production manifest. Real NuvioTV plugin assets must exactly hash-match the candidate. A native GET of a bounded, structurally recognized HLS master can hand off its ephemeral body as `__nuvioCoreMediaProofV1` for the **same URL**, avoiding duplicate signed-root fetch; Core HLS child playlist/rendition/segment validation, terminal output sanitizer, identity and playback remain independent strict gates. The body and signed media URLs are never written into Brain Learning memory or production manifests; private proof is removed on output.

Source-pinned [feedback 44710120792](https://github.com/niakw/NiakVIO/actions/runs/44710120792) SUCCESS persisted V30 fingerprint `fabdbf7a…918d3a4`. First native attempt [44710283667](https://github.com/niakw/NiakVIO/actions/runs/44710283667) failed before candidate compilation on a stale V29-only test message, fixed at `cb5861e`. New [native 44710894643](https://github.com/niakw/NiakVIO/actions/runs/44710894643), NiakVIO exact `69749eec`, passed isolated generation and test asset byte matching; emulator execution was still running when documented. Subsequent exact V30 runtime result/restore and **actual correctly identified decoded media/audio** determine whether Brain can learn success. A nonempty row or HTTP 200 is never success. No external signed playlist, cookie or full raw body is persisted; publication flags stay false. **0 accepted repaired providers** at this checkpoint.

## 2026-11-20 — Native negative candidate feedback across workflow_run chaining

Architecture (implemented, native recovery proof):
1. The `NATIVE - Device Corpus Tests` matrix still executes official player/PluginManager candidates as unprivileged read-only tests, including negative outcomes. After the matrix, the separate `brain-candidate-feedback` coordination job (limited `contents: read`, `actions: write`, no checkout of candidate code) verifies exactly one `native-candidate-tv-*` artifact and exact source SHA, then emits `workflow_dispatch` with immutable run ID + SHA even when native player proof failed. GitHub limits `workflow_run` nesting and documents that `workflow_dispatch` is triggerable by `GITHUB_TOKEN`; the old callback alone missed 44671941015.
2. `BRAIN - Android TV Emulator Feedback` accepts source-pinned explicit dispatch, validates upstream run metadata, checks out original candidate SHA, downloads exactly one bounded artifact and uses `persist_brain_native_candidate_verdict.py` to match rematerialization digest, runtime byte-check, result and restore marker against the causal experiment fingerprint. A bounded daily 03:17 UTC/push fallback looks for one unlearned/unrouted completed candidate, never replays it.
3. On a persisted negative, it resolves the unique *prior* official-TV evidence source/run/provider/fixture/baseline SHA, checks out original provider bytes separately, loads the CI-validated Brain from `automation/brain-pinned-source.json`, routes the combined sanitized evidence without running an LLM or repeating V29, and records `candidateBrainReroutes` (last 8). It rejects multiple routes, a newly generated old candidate, model execution, provider mutation or publication authority.
4. Runs [44699484216](https://github.com/niakw/NiakVIO/actions/runs/44699484216) and [44700219368](https://github.com/niakw/NiakVIO/actions/runs/44700219368) demonstrate the missing negative verdict becoming `candidate_zero_stream` and then `reuse_successful_hls_root_across_core_validation` for French-Manga, Core layer. This is only **diagnostic closure**, not Core mutation or video playback. `0` accepted provider repairs.

## 2026-11-19 — Stop Fast wave rotation without causal gain

After two completed waves, Fast Brain may continue solely on genuine new sandbox exploration frontier, an accepted durable program, or an executable untried Advisor fingerprint. A changed negative-memory file alone does not justify another expensive copy of the same profile. The bounded halt requires complete round audits; missing audits fail open for investigation rather than suppressing a potentially valid experiment. A halt transfers **visited** unresolved providers to independent Learning while unvisited siblings remain pending Repair. The execution evidence is still source-pinned, non-authoritative until independently decoded playback; this is an efficiency/correctness guard, not a repair or publication shortcut.

## 2026-11-18 — Quota-independent residential WAF transport and replay byte provenance

NiakVIO's existing WAF diagnostic action already connects GitHub Actions through an explicitly authorized private Tailscale residential exit, avoiding dependence on NiakGH-MacBridge or Desktop Commander remote-call quotas. This is a network-differential oracle only: 200/HTML in Chromium, libcurl or JVM OkHttp is not a usable media stream, and an interactive WAF challenge/timeout cannot be silently marked as an application-provider defect. Before provider mutation, classify `provider_zero_before_provider_network`, provider-owned transport challenge, terminal extraction and media/identity independently. The exit node does not authorize access or solve challenges.

A separate provenance risk existed when an old residential full-provider replay was carried into a new census after the provider bundle changed. Now the canonical targeted quick-yield wrapper computes the SHA-256 of the exact active Global/VF published JS bytes during execution and stores `provider_artifact_sha256` in each replay row. Sanitization retains `providerArtifactSha256` but not cookies, headers, URLs, private exit identifiers or response bodies. WAF census projection accepts current residential replay to reclassify/verify a provider only if the replay digest equals that census row's `providerArtifactSha256`; absent or stale digests are background evidence only. Brain-LLM repeats the same check against its exact published runtime bundle in `_provider_waf_observation` before making a causality claim. Browser/HTTP transport profile observations remain available independently as advisory diagnosis.

Source references: NiakVIO `b071d005`, `0ce71d67`, `fd3a9387` with tests `32ac4f75`, `b81e250e`, `746e6f75`; Brain `b882e829` and `42097c2b` (Brain CI `44412616852` successful). Representative live WAF reevaluation `44412766230` launched, but may still be in progress. Only subsequent decoded, content-correct, rematerialized current-byte provider replay counts as repair proof. This avoids a green transport workflow being mistaken for a repaired provider or passing a fixture.

## 2026-11-18 — Canonical FORCE admission requires decoded, type-correct media

A current-source Brain mutation is not accepted because it compiles, materializes, returns a stream URL, reaches HTTP 200/206 or makes `streamsPlayable` positive. The canonical V6 external FORCE sandbox now explicitly sets `NIAKVIO_REQUIRE_DECODE_PROOF=1` for `scripts/evaluate_brain_llm_force_candidates.py`. This invokes the immutable manifest-category fixture selection, evaluates baseline and candidate under identical movie/TV/anime facts, counts independently decoded terminal media controls, and refuses a candidate unless at least one fixture improves with no loss on the other fixtures. The existing result comparison and automatic identity gate remain additional required checks. Every accepted proposal still requires committed materialized JS bytes and the production non-regression/publication fixed point.

The guard is intentionally independent of provider-specific rules. Even when the Brain's own `provider_bloc` compiler approves a syntax-safe mutation, NiakVIO's canonical isolated execution owns actual playback proof. A source-pinned external artifact also remains subject to Brain code identity, source-provider drift, strict cohort, and non-authoritative memory rules. See Workflow Gate `44405351106`, Verify&Publish `44405351144` on NiakVIO `5754ff66883fea7355850635ec9ad45f92ab2118`; these are infrastructure validations, **not** Sekai or fleet-wide provider success.

## 2026-11-18 — Brain FORCE negative semantics and pinned cross-repository handoff

The Brain private-guided Sekai replay `44400985137` did use strict fixture observations and returned a source-pinned executable `provider_bloc` mutation, but the candidate was **not** an accepted repair: it erased all terminal stream-producing routes from its selected block. Brain's generic exact-unit compiler now guards this terminal-producer invariant (Brain `9808b08d` + regression `637cc853`), rather than modifying Sekai manually.

The canonical NiakVIO V6 import path must distinguish a Brain generator change from safe historical-documentation changes. Exact guidance SHA, requested cohort, immutable source SHA and sandbox media gates remain required. The FORCE artifact Brain SHA may differ from live Brain HEAD **only** if the artifact commit is a true Git ancestor of the freshly fetched live main and the complete intervening diff touches exclusively `MEMORY.md` or Markdown under `docs/`. Any runtime, source, policy, workflow, configuration or unrecognized drift remains stale/fail-closed, and successful import grants *no* publication authority. This prevents periodic Brain memory writes from falsely invalidating an otherwise identical pinned generator, without admitting a mutation generated by different code.

The canonical proof boundary remains candidate generated → isolated apply → provider runtime rematerialized → actual JS bytes executed → terminal decoded playable media → correct work/season/episode, subtitles/audio/header/language/quality and non-regression → signed publication and persisted learning. None of the current Sekai candidate evidence crosses this full boundary.

## 2026-11-16 — Accepted Brain repairs publish one Global+France fixed-point transaction

Fast Brain Repair selection, staging, materialization, replay and publication now share the same executable projection authority. Explicit France-only providers are staged from the Global+France union; targeted materialization retains the union ledger; accepted targets are finalized through `reconcile_targeted_provider_publication.py`; and the validated Fast Repair commit persists the provider bytes together with `provider_catalog.json`, Global/VF manifests, derived no-anime manifests, provenance and materialization state.

A Brain candidate is therefore not publishable merely because a working-tree replay succeeds. The exact provider bytes and the manifest/catalog projection that references them must reach the same publication fixed point. The Global manifest remains pure: France-only providers keep canonical authority in `provider_catalog.json` with `general=false`, `vf=true`.

Sharded census persistence separately treats `lastRepairAttempt` as monotonic control-plane history. Run 43789755892 proved the JSON merge (`preserved=true run=43789934091`); the human Markdown had still been copied from the pre-merge snapshot, so census publication now renders `PROVIDER_CENSUS_STATUS.md` from the merged canonical JSON instead of copying stale Markdown.

## 2026-11-16 — Targeted Brain staging owns the Global+France executable union

The Brain census and repair queue can contain France-only active identities, so the exact-byte staging boundary used by Fast Repair must resolve the same Global+France projection union. `stage_published.py` previously iterated only `manifest.json`; an explicit France-only target could therefore be selected by the Brain, stage zero candidates, and still return success because a target filter was present. Targeted staging now reuses the projection-union resolver, requires every requested identity to exist and be active Provider v3, normalizes France `../providers/...` paths to repository authority, and fails closed if any requested target is not actually materialized. The generic unfiltered staging default remains Global-scoped for compatibility, while the scheduled Availability workflow now opts into an explicit Global+France projection-union mode so France-only runtime evidence is not silently absent. This is a Brain pipeline correction; no provider-specific source or proof is fabricated.

## 2026-11-16 — Repair activity metadata is monotonic across source-pinned census publication

A source-pinned sharded census may finish after a newer canonical Repair/FORCE run has already persisted on `main`. Provider evidence from the source-pinned census remains valid, but its display/control-plane `lastRepairAttempt` snapshot is not allowed to move backwards. The persistence phase now compares numeric GitHub run IDs after rebasing on current `origin/main` and carries forward a strictly newer durable Repair attempt before publishing the census. Ambiguous non-numeric IDs are never guessed. This preserves Brain execution history without promoting provider proof, changing repair eligibility, or fabricating playback evidence.

## 2026-11-16 — Materialization identity presence is insufficient; exact current bytes own the ledger

The Global+France materialization ledger is executable authority and must match the current content-addressed bundle for every active identity. A row with the right provider ID but stale `file`, `sha256` or `providerDataSha256` is invalid authority, not harmless history. Reconciliation therefore has two operations: recover a missing active identity, or rebind an existing stale identity from the exact current NiakVIO-owned CONFIG bytes. Final release publication runs the complete union rebind after both Global and France-only minimizers reach fixed point. Historical diagnostics may be preserved, but they cannot override exact current byte identity.

## 2026-11-16 — Historical route ledgers are priors, not current-catalogue cardinality authority

A targeted Repair may execute after catalogue activation has changed while `provider-route-recovery-v5.json` still describes an older provider set. Historical route evidence must therefore never be required to enumerate every current active provider. The merged V6 report still has exact current active identity/cardinality for downstream scope validation, but an active identity missing from history is represented only as `catalogue-presence-only` with zero route/execution authority. The route applier must leave that provider's existing structured DATA untouched until a fresh targeted probe supplies an actual route row. This preserves fail-closed proof semantics while allowing one-provider Repair to operate across catalogue generations.

## 2026-11-16 — Every final Global byte rewrite must precede union audit with projection parity

The canonical release transaction has three separate points that can rotate Global content-addressed provider filenames: initial durable reapply, canonical Global materialization, and the final durable reapply/minimizer fixed-point pass after structured authority/type reconciliation. Each point must be followed by deterministic VF/no-anime projection synchronization before any Global+France union authority audit. Run 43780182607 exposed the missing third barrier when the final publication reconciler failed on `sekai`; the provider was only the first stale projection witness. The finalizer now syncs and checks projections immediately before `reconcile_active_provider_publication.py`. This is a publication-transaction invariant, not provider repair or playback authority.

## 2026-11-16 — Family-oracle reduction occurs before expensive advisor calls

Fast-Handoff Learning may opt the non-mutating Brain advisor into repair-family wave selection. One representative per repair family receives expensive model planning first; sibling providers stay pending and must later pass their own canonical materialization, identity, terminal media and non-regression proof. This is an efficiency/generalization boundary, not transitive repair authority.

## 2026-11-16 — ProviderBase is derived, never a Learning prerequisite

Targeted Brain Learning must reconstruct ProviderBase from the selected NiakVIO structured objects (catalogue + DATA + owned Bloc) without requiring external upstream discovery. The Fast-Handoff clean-reconstruction stage therefore runs in local-catalog-only mode for its exact provider cohort. External sources may supply bounded observations elsewhere, but absence from an upstream discovery pass cannot remove an already-selected NiakVIO object from ProviderBase generation. Canonical validation, materialization, exact-byte replay and publication remain downstream authorities.

## 2026-11-16 — Global rematerialization must resync projections before second union audit

- Finalizer run 43779626305 proved the first projection-sync fix: it passed the initial Global+France reconciliation, recovered the active materialization authority, and entered canonical Global Provider-v3 materialization. It then failed later on `neko-sama` because `materialize_provider_v3_all.py` rotated Global content-addressed filenames again while VF still held the immediately-prior filenames.
- Add a second deterministic projection sync/check immediately after canonical Global materialization and before the second Global+France authority reconciliation. The transaction-order regression test now requires both sync barriers.
- This generalizes the Purstream finding: every Global byte rewrite must re-establish derived projection parity before union authority checks. No provider-specific repair or proof relaxation is introduced.

## 2026-11-16 — Explicit Learning cohorts now enter causal-family fair handoff

- Run 43774049543 used an explicit 12-provider Learning cohort and passed clean ProviderBase reconstruction, but remained for hours in `Run adaptive Learning provider queue`. The queue already had one-oracle-per-family logic, 45–120 second fair-share slices and deferred siblings, yet `fair_handoff` was gated only by a non-empty Repair handoff list. A directly supplied explicit cohort therefore bypassed the very family frontier its metadata claimed to use.
- Treat either a canonical Repair handoff or an explicit provider cohort as family-handoff authority, unless a single provider is explicitly requested. The exact cohort remains the eligibility boundary; one evidence-strong representative per causal family executes first, siblings remain pending for independent Repair validation, and acceptance thresholds are unchanged.
- Regression tests now require the explicit-cohort boolean to activate the same family frontier/fair-share path. This is an orchestration fix: no provider route, stream logic, publication threshold or proof is fabricated. A fresh Learning run must demonstrate bounded execution and persisted family evidence.

## 2026-11-16 — Targeted publication preserves Global+France materialization authority

- Exact source before change: `463c3da9f10951aed9da462bafec4785acc62578`. `reconcile_targeted_provider_publication.py` finalized requested Global providers and then filtered `provider-v3-materialization.json` through `active_provider_ids()`, which is the legacy Global execution scope. That silently removed France-only materialization rows after the earlier union reconstruction.
- The publication reconciler now retains `projection_active_provider_ids()`, i.e. the executable Global+France union. Requested publication remains bounded to the explicitly targeted providers; the broader set is used only as retention authority for existing materialization rows. A repository regression test requires a non-empty France-only cohort and forbids a return to Global-only filtering.
- This is a pipeline/authority correction, not a provider-specific repair. ProviderBase remains derived automatically from structured NiakVIO authority. No provider source, route, activation state or proof is manually fabricated. Fresh release-finalizer and materialization validation remain required.

## 2026-11-16 — Release finalizer projection transaction ordering

- Exact source before change: `52120f8afd2028a28d05e39b576f9f46fb7ffd52`. The release finalizer could run `reapply_published_overrides.py`, rotate Global content-addressed filenames, and then immediately call the Global+France authority reconciler while VF still referenced the pre-reapply filename. Run 43776454236 failed this way on Purstream with `projection asset or enabled state mismatch`.
- ProviderBase remains derived from structured NiakVIO authority. The finalizer now synchronizes VF/no-anime projections immediately after the first Global reapply and checks the projection fixed point before any Global+France static/materialization audit. A dedicated transaction-order regression test prevents moving the union audit before projection synchronization.
- This is pipeline infrastructure only: no provider-specific source, route, manifest activation state or playback claim is changed. Fresh CI/finalizer evidence is required before calling the release path repaired.

## 2026-11-16 — One ProviderBase authority across Global + France

ProviderBase and its materialization ledger derive from the active identity union of `manifest.json` and `vf/manifest.json`; Global-only membership is not sufficient authority. Durable structured DATA covers the runtime-visible Global+France union (visible minus onboarding-pending identities). Canonical release order is: recover exact managed CONFIG into DATA -> rebuild canonical Global bytes -> rebind the ledger to the active Global+France union -> validate exact identity/file/SHA/cardinality -> audit DATA identity coverage. A Global materializer must never erase France-only authority after it has been recovered.

## 2026-11-16 — Provider host identity is not a repair-family identity

After coarse grouping by repair scope, capability and runtime topology, network refinement may split on observed behavioral shape (debug stage, HTTP method/status and normalized route shape) but not on the literal provider hostname. Hostname identity is provider-specific evidence; including it in the family key collapses shared Learning back into one-provider groups. Transport-owned/WAF classifications remain isolated by their explicit transport authority.

## 2026-11-16 — Provider topology participates in causal-family grouping

For provider-owned failures, a shared repair scope and capability label are insufficient to establish a reusable oracle. The batch-plan identity includes the known source runtime family so HTML/catalogue, API-oriented and other distinct provider mechanisms do not inherit one another's Learning result by default. Harness-owned failures remain keyed by the already-proved transport signature. Unknown topology remains a bounded shared bucket until better evidence exists. A family oracle still transfers strategy context only; each sibling needs independent materialized-byte and playback/identity validation.

## 2026-11-16 — Causal-family oracle quality is evidence-ranked

An explicit Learning cohort is an eligibility boundary, not an execution order. For each repair family, select a representative with the strongest current provider-side observation: prefer an observed failing provider that does not require route rediscovery, has successful/accessibile provider-server evidence, and has bounded host evidence. Do not choose a healthy sibling as the repair oracle solely because its transport is cleaner. Keep every non-selected sibling pending; oracle memory is reusable strategy context only, never publication authority.

## 2026-11-15 — Explicit Learning cohort now uses family oracles instead of serial sibling replay

- Current targeted Learning cohort contains 12 providers but only three causal groups in `provider-repair-batch-plan-latest.json`: 8 × `learning|mixed_embed_resolver`, 3 × `variant-coverage|mixed_embed_resolver`, 1 × `variant-coverage|html_scraper`.
- `run_brain_learning_queue.py` already had one-representative-per-family logic for automatic Fast-Handoff, but explicit cohorts deliberately disabled it and replayed every sibling. Treat the explicit cohort as the exact eligibility boundary instead: execute the family frontier, keep every sibling in `pendingProviders`, merge the oracle's sanitized experiment memory, then let canonical Repair/future Learning validate siblings independently. No family success grants provider publication.
- This changes Learning scheduling only. Provider bytes, manifests, validation gates, playback authority and family definitions are unchanged. Regression contracts require that explicit siblings are deferred rather than silently dropped. Fresh CI and the next Learning run must demonstrate the 12-provider cohort reduces to its causal frontier before this is considered validated.

## 2026-11-15 — Mandatory catalogue-union reconstruction contract

CORE Workflow Gate executes the catalogue-union reconstruction regression on every relevant main change. The parent repository's `brain-llm/` reference is advanced only to a Brain main SHA with its own CI and security inventory green. This keeps Brain evidence semantics and NiakVIO ProviderBase derivation reproducibly paired without granting the submodule publication authority.

## 2026-11-15 — ProviderBase derivation must consume the catalogue union

ProviderBase is derived from NiakVIO's structured provider object (DATA/capability/owned Bloc) and must not be manually authored as a prerequisite to Brain Learning. Clean reconstruction uses `provider_catalog.json` as the projection authority so Global and strict France-only providers enter the same baseline. Current provider or upstream JavaScript may contribute bounded static knowledge only; it is never the executable seed. A reconstruction stage that loses a catalogue-owned provider is a pipeline failure, not a provider repair failure.

## 2026-11-15 — Pinned external Brain source reference

The public `niakw/NiakVIO-Brain-LLM` repository is referenced through the Git submodule `brain-llm/`. The parent repository records an exact external commit; the initial pin is `ffe1444c74529c3641d065711bb5dc434f8dd013`. This is a source-inspection and reproducibility reference only. The existing in-tree runtime, integration boundaries and acceptance checks remain authoritative. Submodule initialization is explicit (`git submodule update --init brain-llm`); changing its pin does not by itself publish providers or change a client-visible release. No automatic submodule checkout or execution is added to workflows.

## 2026-11-14 — Current census causal queues outrank semantic depth; wrong content is an identity failure

Repair ownership is assigned from the current census before semantic depth. A provider in `authorityRediscoveryQueue` belongs to Domain Refresh even if an old replay reached CHAIN; a provider in the environment/transport queues belongs to harness/client analysis; only the disjoint Repair cohort may enter provider mutation/Learning. Queue overlap between authority and environment is an error. A later batch/execution plan must validate against the same causal queue that selected it so an authority-debt sibling cannot block unrelated Repair work through a generic queue-mismatch.

`provider_returned_wrong_content`, `wrong_content`, `content_identity_mismatch` and equivalent identity contradictions form the generic `content_identity_gap` family. This failure outranks CHAIN/terminal depth: reaching a player or playable media for the wrong title/season/episode is not terminal progress. The primary executor is `identity_alias_search_traversal_v1`, with bounded search/detail/API/episode traversal and existing playback/identity gates. Terminal extraction remains downstream and never repairs identity by itself.

This authority applies to the **current parent bytes** being diagnosed. A sandbox child that starts from a zero-stream parent, creates streams, and simultaneously introduces new identity contradictions is rejected negative evidence against that child implementation. Because those child bytes are discarded, the observation must not relabel the unchanged parent as `content_identity_gap` or force an identity Bloc on the next attempt. Cumulative composition may carry only non-regressive progress; genuine parent wrong-content remains classified normally from the parent observation itself.

For the terminal-media family, `media_response_shape_inference_v1` is intentionally stricter than generic runtime-response salvage: a captured structured response is reduced to objects whose explicit title/name/label matches the requested TMDB identity and whose explicit year, when present, matches the requested year. Explicitly labelled structured collections with no matching item produce no candidate. Unstructured HTML is not promoted by this Bloc merely because it contains media-looking URLs; another evidence-backed Bloc must establish the missing identity/request contract.

NiakVIO-Brain-LLM uses the same causal prior (`content-identity-gap` → provider layer → bind catalogue result to requested identity), bounded alias-first advisor experiment and guidance mapping. Model guidance is prior-only: it still requires compilation, materialization, execution of the exact resulting bytes, correct content identity, playable terminal media, non-regression and persisted experience before publication.
## 2026-11-14 — Disabled recovery requires terminal identity proof per declared lane

A disabled-provider recovery observation may be aggregate-health `healthy` while still lacking identity authority for one declared semantic lane. Aggregate stream or identity counters are therefore diagnostic only: they never authorize reactivation of a multi-lane provider.

The recovery disposition is now produced by `scripts/classify_disabled_recovery_disposition.py`. For every declared lane it requires at least one terminal stream with playback verified, payload verified, content identity `match` and no duration identity contradiction. Only complete per-lane coverage may set `currentDisabledHealthHealthy=true` and request `exact_playback_identity_replay`. Aggregate health with a missing identity lane becomes `identity_inconclusive_replay`: provider bytes remain unchanged, Brain mutation guidance remains absent unless an actual causal repair is found, and lifecycle reactivation remains fail-closed. The downstream reactivation transaction independently rechecks the same exact-byte/per-lane proof before moving any provider back to production.

## 2026-11-14 — Routine architecture validation and France-only lifecycle authority

A successful Learning experiment always validates the generated Brain architecture proposal artifact. Routine Learning may materialize that proposal only inside the ephemeral validation workspace and run the architecture contracts; it gains no PR or production-write authority. Review publication remains gated by an explicit manual `publish_proposal=true` dispatch plus the repository allow variable. Direct `main` promotion remains exclusive to the existing `architecture_force=true` transaction and its separate proof/replay gates. This closes the previous gap where routine Learning could generate architecture proposals that were never exercised by the validation job.

Provider lifecycle authority is the current catalogue union, not only `manifest.json`: Global rows plus strict catalog-owned `{general:false,vf:true}` France-only rows. Global persistence remains Global-only; exclusive French identities are updated through the catalog and VF projections. Bulk-pending onboarding is a separate non-executable state derived from `PROVENANCE.json`; pending rows remain physically under `provider-disabled/` but have no retention timestamps, live census/Repair authority, production version floor or runtime-ledger membership. Static knowledge must match the runtime-visible union after pending identities are removed, while `provider-v3-materialization.json` is deliberately narrower: it contains only the exact executable **active** Global+France union. Retained disabled providers remain available to Brain through static/lifecycle knowledge but are not executable materialization authority. A duplicate identity across Global and France-only fails closed, and no lifecycle/staging operation grants provider activation or playback authority.

## 2026-11-14 — Lifecycle precedence and exact targeted Learning dispatch

Census lifecycle authority outranks retained variant/completeness observations. The batch planner may retain historical evidence separately but never admit a provider marked DISABLED or listed in lifecycleDisabledQueue into automatic execution. The causal router independently denies stale groups violating this rule. Targeted Learning reconstructs the batch plan from its exact checked-out source, checks both census run ID and trigger SHA, and carries the normalized cohort to subsequent phases. Routine multi-target dispatches may drop only known lifecycle-disabled identities, with explicit diagnostics; unknown/out-of-scope targets, empty filtered cohorts, and explicitly disabled FORCE targets fail closed. No scheduling result grants activation or playback authority.

## 2026-10-11 — Negative-memory capacity and provider-fair Learning retention at 800 hubs

The negative-experiment registry is an authoritative executed-evidence ledger, not an endless retry counter. Live evidence showed its 1000-row cap saturated across 20 providers; a resolved FULL provider still consumed >100 rows while underrepresented repair targets retained only a few. Both production Repair and isolated Learning **must read the same bounded** `production.negativeExperimentMemory.maxEntries` budget (currently 16,000; upper safety cap 20,000) and perform provider-fair overflow selection **after** combining all relevant executed, fingerprinted evidence. Do not pre-truncate a newly merged Learning ledger by input order or simply keep the latest 1,000 rows. Keep the existing key (provider, version, failure, signature, profile, program/implementation/LLM fingerprints and experiment variant/generation) and exact executionObserved flag; preserve positive program memory separately.

`scripts/brain_negative_memory_retention.py` selects at least 12 per represented provider before using remaining capacity for the globally highest failed fingerprints. `scripts/brain_repair_runtime.py::repair_memory` and `scripts/run_brain_learning_queue.py::merge_phase_learning_state` / `merge_wave_experiment_entries` now share this overflow rule. Regression tests demonstrate a new provider survives a saturated hot-provider history and that 800 × 20 unique signatures fit. Memory scope is bounded and private; no direct provider mutation/publication is authorized. A green memory test is **not** a playable-media or provider repair proof. Later acceptance still requires Qwen-generated causal edit → schema/byte compilation → actual applied provider/manifest bytes → identity-correct terminal playback → nonregression → persisted experience. The 16-provider queue stays open until verified.

## 2026-10-10 — Self-architecture FORCE contract inventory and full-cohort Brain retention

The generated Brain architecture can add executable strategy Bloc at runtime. The synthetic transport exhaustion test must consequently consume the planner's exact `postExhaustionCandidateProfiles` inventory, reject repeated/unregistered profiles and allow at most `inventory.length + 1` replans to demonstrate convergence. A historical fixed 20-round bound caused FORCE `38066889059` to reject an otherwise structurally valid materialized strategy and spend extra 7B calls on futile test repair. Regression `68cea095` passed exact CORE Gate `38083389493`; it restores a **test invariant**, not provider-playback proof.

Private guidance has two independent cohort-preservation gates: `--stop-after-first-mutation` must be absent from full-cohort pages, and the deterministic FORCE preflight must compare `providerCount` to **actual requested page size**, never generated JSONL row count. A single generated candidate for a nine-provider page is not comprehensive coverage. Source-pinned guidance publication can tolerate strictly documentation-only Brain/main drift while rejecting any source/config/workflow/test drift; this preserves expensive negative observations but grants no publication or playback authority. Invalid `unit_id` in a Qwen edit now receives exact-current-`editable_units` feedback. All provider acceptance gates (model generation, compilation, source/manifest materialization, executed current bytes, identity and terminal playback, nonregression, persistence) are unchanged.

## 2026-10-10 — Fingerprinted LLM guidance after exhausted Learning (Brain-only)

Observed canonical Fast Repair `38064430286` on older SHA: 11 selected, zero accepted or compiled programs, with 9/11 plans lacking an executable probe (all 11 `llmAdvisorApplied=false`). The Learning planner had a categorical branch `(!experimentExhausted || !learningMode)` that suppressed ordinary Brain-LLM guidance precisely after Learning-generation exhaustion. The Brain's existing `llmAdvisorStrategyHint` already filters failed exact experiment fingerprints, enforces causal/provider identity and bounds a profile to three executed hypotheses; the blanket Learning exclusion discarded this safety-aware selector.

The executor selector now permits a **fingerprinted, genuinely untried** LLM proposal after generation exhaustion **only if no executable evolved strategy is already selected**. It rejects non-fingerprinted exhausted Learning advice, retained failed fingerprints, and exhausted executor families; accepted advice remains prior-only and is subject to real compilation, current-byte rematerialization, identity, playback and non-regression gates. Do not confuse this planner repair with an accepted provider program. The public Brain-LLM guidance branch previously covered 11/17 requested providers, and 7 of its provider/profile groups already have >=3 executed fingerprints in current memory; those need a genuinely new executable family through FORCE rather than repeated advice.

Real planner regression `tests/brain_exhausted_llm_novelty_test.py` replays fully exhausted installed graph families and verifies novel/failed/unfingerprinted/advisor-vs-evolved precedence. CORE Workflow Gate `38066575038` SUCCESS on exact SHA `0478d600`; job logs contain `Exhausted Learning LLM novelty/negative-memory replay passed`. Provider Non-Regression Gate `38066541768` SUCCESS on `58d5e1b8` (earlier SHA). Neither test claims terminal provider playback. Scope: Brain planning/orchestration; no manual provider changes.

## 2026-10-10 — Exact execution-context preflight before FORCE model generation

A Brain FORCE context selector must bind exact `new_strategy_id` guard lines, not substring-similar identifiers like `route_transition_graph_v1` and `route_transition_graph_v10`. Evolution prefers the **exhausted parent**; inspection prefers the named target. A unique exact executable guard is chosen deterministically, otherwise fuzzy context is bounded fallback only. Before any expensive model call for a new executable profile, run current Brain architecture contracts on the unmodified checkout. If the baseline fails, flag owner `baseline-brain-contract` and stop; Qwen must never be asked to repair a stale test assertion by mutating strategy code. A passing contract is necessary but never a substitute for source byte application, identity-matched terminal playback and non-regression. For a large provider cohort, iterate by causal failure family and preserve failures/successes with executable fingerprints; don't count a `vN` generation as a repaired provider.

## 2026-10-10 — GitHub Actions run-block size contract

Recognition/Repair workflow shell blocks must remain below GitHub's **21,000-character hard cap per `run` step**, with project budget at 20,500. The 2026-10-10 FORCE promotion run `38017039516` failed to dispatch provider replay after main promotion because a V6 evidence-persistence edit pushed the long `Persist Repair census state` step over that cap. Preserve long-lived behavior in versioned, executable and independently tested Brain scripts; keep only short invocation/ownership gates in YAML, and unit-test the maximum size. Invalid workflow dispatch is an infrastructure failure, never a provider repair failure.

## 2026-10-10 — Evidence-only retry for racing Repair producers

A Repair run that has already executed provider/runtime tests may lose a race at the final `main` push. The safe convergence rule is **not** to rebase stale published provider or census output without fresh execution. On a rejected evidence-only push, reset to latest main and persist only the run-unique Brain experiment report plus a non-authoritative provenance record (`publicationAllowed=false`, `currentBytePlaybackAuthority=false`, tested SHA retained), with at most three bounded attempts. An accepted provider candidate is never carried through this path. The next learning cycle can use the negative report as a prior, but FULL remains gated by new applied-byte playback proof.

## 2026-10-10 — Generated profile regression contracts and loop economics

Contract tests and architecture-deferred plans must be **data-driven from the Brain's actually installed strategy registry**; generated `terminal_transition_graph_vN` siblings are valid when registered and compiled. Each new sibling is replayed before a later fallback, and its failure must be execution-observed. Never hard-code an assumption that a given vN does not exist.

Autopilot/Fast Repair must distinguish `main` changes that can alter executed behavior (Brain source, provider bytes, strategy registries, negative/positive memory and semantic repairQueue) from pure metadata/census-history commits. When a stale Fast run accepted **zero** candidates, had already handed unresolved providers to Learning, and the remote-main change has **no executable, causal input or semantic census drift**, do not automatically replay the identical Fast cohort. Newly generated strategies and updated evidence still authorize ordinary fresh Repair. No status gains publication authority from this scheduling decision.

## 2026-10-10 — Strict laboratory playback versus durable accepted repair

A playable/identity-correct stream observed in the sandbox is **evidence** but not, by itself, a new repair. To become an executable candidate, a Brain-authored repair must first be accepted, compiled into persistent provider-owned DATA, and rematerialized on those exact bytes; it must then pass independent current-byte replay and non-regression. A healthy fixture with **zero accepted compiled repair program** must not be rematerialized from unchanged published bytes or reported as newly fixed. Route that positive laboratory observation to Brain Learning as an oracle for an actual reusable repair, without promotion authority. This is a global Repair pipeline contract, not a provider-specific exception.

## 2026-10-10 — Full-cohort executable replay before duplicate FORCE

Registered executable Repair profiles are capability assets. When `terminal_transition_graph_v2` is already installed, the planner must replay v2 with current-byte semantics and record its true executed outcome before another generated generation. Neither a stale regression test nor a single-provider FORCE should suppress processing of all 17 non-FULL providers. The two general paths — bounded Fast Brain and adaptive Learning — take exactly the census repairQueue, grouped by candidate replay, terminal extraction, regression, and network/transport evidence. Existing playable providers remain protected. A laboratory success is candidate evidence only, and WAF/network errors are classified separately from parser/provider implementation defects.

## 2026-10-10 — Observed provider frontier governs Brain exploration

The Brain cannot treat sending more HTTP 200 search requests to an already accessible provider as a new repair. Once the parent has one observed successful provider request, request-count-only child improvements must include a new observed provider-side frontier: search/catalogue to detail, episode, player/embed, then source/media. The initial provider request remains diagnostic progress. TMDB/infrastructure calls and unexecuted LLM labels have no progress authority. This is an exploration-chain selection rule, not a production acceptance shortcut: true FULL requires correct-title playable terminal media on current materialized bytes.
## 2026-10-09 — Preserve original-title query budget across generated Brain strategies

When TMDB returns localized and original titles, the generic Brain runtime must give each known title an opportunity to use the provider-owned search route **within a fixed global request budget**. Exhausting 12 search templates for the first localized title prevents original-title discovery and misclassifies a catalogue as `provider_network_zero_result`. The V7 runtime now reserves search slots for subsequent aliases, under the existing same-provider, TMDB identity and media terminal checks. A 200 catalogue search response alone is not a match: correct-title detail, player, terminal media and playback still determine success. Generated route-graph `v3+` enables this safe alias Bloc only when the planner's failure class is search/route discovery; other strategies retain their settings.

## 2026-10-09 — Generative strategy must preserve owned discovery/salvage inheritance

A newly model-authored route strategy is novel in its **new causal evidence and bounded exploration**, but novelty does not authorize deleting the current provider's observed/owned search and request inputs or a parent strategy's safe response salvage Bloc. `route_transition_graph_v3+` therefore merges current/learned route and request priors before speculative peer/generic routes and inherits the version-2 response salvage switch. The typed program compiler uses the same base-evidence invariant for future generated siblings. Old `route_transition_graph_v2` remains byte/behavior stable. All routes, bodies and streams still require per-provider ownership, title/media identity, terminal reachability and current-byte replay; a 200 search response with catalogue cards but no detail request is **lookup-only**, never a playable confirmation. The 4khdhub artifact `11642153694` (run `37983399735`) is the negative oracle.

## 2026-10-09 — Validate a new Brain executor before old exhausted siblings

The FORCE representative test must not bury a newly generated executable Repair profile beneath many already installed causal siblings. The forcePromotionEligible blueprint provides a preferred strategy ID, carried only in an explicit bounded FORCE replay. The planner accepts that hint **only when the profile belongs to the current failure family's registered strategy set** and has not been exhausted by an actual observed negative. Ordinary Repair/Fast production exploration has no preferred profile and follows the original ordering. This confirms new Brain generation is tested in executed source bytes; it does not grant publication authority or weaken identity-correct terminal playback requirements. Failure is retained as negative evidence, not retried unchanged.

## 2026-10-09 — Representative proof must exercise promoted architecture

A Brain-generated profile that passes code generation, compiler and four selection-gate checks is not validated until actual current-byte runtime exploration executes it. The FORCE publish workflow must hand off a representative provider via **mode=force**, not a one-wave **mode=repair**, and the canonical pipeline must propagate `--architecture-force` into the Brain runner. Three bounded exploratory waves are still constrained by time budget, same-provider media identity, non-regression and real terminal playable evidence. Strict negative-memory accounting requires `executionObserved=true` before suppressing an exhausted profile; a historical proposal alone cannot consume a legitimate experiment. Never promote a provider from a green architecture workflow or from `no_streams`.

## 2026-10-09 — Strategy identity and negative-learning invariance

`postExhaustionStrategyHint` must NOT invalidate previously executed negative memory for an existing versioned profile when a new unrelated strategy is added. The earlier whole-file `strategyImplementationFingerprint` included every sibling strategy and its selector set, so a successful Brain promotion of `route_transition_graph_v3` made exhausted `html_class_token_exact_v1`/v2 look fresh. This reset Learning and blocked selection of the new executable Brain strategy despite valid generated bytes. Derive a profile-scoped fingerprint from shared runtime plus the selected strategy guard/body, masking the selector registry and unrelated sibling branches. Honor legacy executed failures for the same profile even when their obsolete global fingerprint mismatches; introduce genuinely new capability as a **new versioned profile ID**. Unexecuted applicability failures are not authoritative negatives. The current Repair preflight and CORE Workflow Gate must test both fingerprint invariance and planner migration from observed old failures to the newly installed profile. Sandbox validation, terminal media identity and playable bytes remain independent mandatory gates.

## 2026-10-09 — FORCE dynamic post-exhaustion replay contract

A novel Qwen/Brain `recoveryProgram` was generated, materialized and promoted at `8904cc26` as `route_transition_graph_v3`; see exact artifact `11639134437` and program fingerprint `9bcd98df9bc2a498a3efda585577399b200eae15a1751b393364e87e8cb57fc3`. Live canonical Repair on those bytes then found a preflight **harness defect**, not a playable-provider failure: `brain_llm_advisor_execution_test.py` had assumed exactly 11 post-exhaustion strategies and failed after a new twelfth entered the planner. The convergence loop must derive its bound from the planner's actual unique candidate profiles plus a final exhaustion probe. Run this contract against the generated materialized/planner bytes *before* any architecture promotion and again on the applied promotion checkout; a green isolated materializer test alone must not authorize promotion if full Repair preflight would fail. No FULL state may be granted without a correct-title terminal stream on the published provider bytes.

## 2026-10-09 — Registry-scoped FORCE parent/child registration

A generated Repair strategy uses the adaptive runtime's `POST_EXHAUSTION_STRATEGY_PROFILES` selector, not every textual occurrence of a strategy identifier across the module. Existing strategy IDs legitimately also occur in route priorities and diagnostics. FORCE must require the **parent ID exactly once within that registry**, insert the new child exactly once within the same registry, preserve every other byte (including existing strategy priorities), and verify the independently generated child executor guard. Counting `source.count(parent_line)` across an entire module causes false ambiguity for legitimate parents and wastes model correction rounds on a deterministic pipeline defect. This class of Brain-owned registry/planner failure must stop model correction immediately with an ownership signal; it cannot be solved by asking Qwen to regenerate a recovery program. An executable profile still requires syntactic/materialized contract tests, exact applied artifact, title-matched terminal playback and non-regression before promotion.

## 2026-10-09 — Strategy replay provenance

Every generated typed `recoveryProgram` is compiled only from registered Bloc source identifiers and recorded with a deterministic SHA-256 fingerprint, selected program and `priorOnlyUntilAppliedPlayback=true` in the FORCE artifact. This preserves the exact model decision for negative memory/RAG and controlled future replay. A saved response may be reapplied only through the same deterministic materialization, four-gate validation and current-byte playback checks; older allowlisted edit artifacts remain re-testable under the strict legacy path. Presence in a report is never a promotion or successful provider repair.

## 2026-10-09 — Typed recovery Bloc generation for 7B FORCE

The Brain no longer relies on Qwen 7B correctly writing Python blocks under a strict raw `branchBody` schema. For novel Repair profiles, Qwen chooses a `recoveryProgram` (allowed observed route sources, direct/positive/peer routes, historical/current/peer request recipes, terminal-route filtering, causal transition mechanism, role ordering and bounded probe budgets). The generic Brain compiler produces the Python strategy branch from those choices, then the pre-existing deterministic materializer adds the three registration gates. A program using no new evidence source or mechanism relative to the exhausted parent is rejected. No candidate, provider bytes, secret, raw URL or arbitrary Python identifier can be supplied via this schema. A compiled strategy is an **experiment only** until the exact applied bytes replay on the correct title and yield verified playable terminal media without regressions. The old Python `branchBody` format is retained only for historical replay compatibility.

## 2026-10-09 — Durable and representative negative evidence

Fast Brain memory import between a stale run and its successor is permitted only for execution-observed negative signatures, after verifying that the source run belongs to the same repository/workflow, is an ancestor of the new main, and that provider/executor/source bytes are unchanged. Historical positive lab fixtures are **not** accepted as current provider proof. The 1000-entry negative memory budget first allocates a small per-provider floor, then retains the most severe remaining signatures globally, so new provider/failure families are not evicted before the Brain can learn. This changes the Brain retention pipeline, not any individual provider or Core publication authority.

## 2026-10-09 — Isolate new executable algorithm from the Brain selector

The Qwen FORCE model is given the exhausted parent executor's *algorithm body* as helper vocabulary whenever a unique parent/sibling boundary can be identified, instead of the surrounding `new_strategy_id` switch. It generates a novel algorithm; the Brain owns the distinct branch guard, Brain registry, JS planner and runtime registry. Nested model-authored guards may be eliminated only if AST proves they select **exclusively the new child** and have no fallback. Parent selector reads/writes, multi-child/multi-parent selectors, unexpected `else` and no-op algorithms still fail closed. Invalid model body text must not be fed back for repeated copying during correction. Synthetic tests prove selector isolation; actual recovery requires applied-byte current-content playable media.

> Schéma de composition Provider v3 et ownership GLOBAL/FAMILLE/PERSONNEL : [PROVIDER_FAMILY_ARCHITECTURE.md](PROVIDER_FAMILY_ARCHITECTURE.md).

# NiakVIO — Brain Repair Architecture

> **Status:** architecture contract for the production Repair/Learning control plane.  
> **Scope:** provider diagnosis, isolated mutation, Learning escalation, same-byte validation and return to the canonical census.  
> **Non-goal:** this document does not freeze a provider count, a census result or a run status.

## 2026-10-08 — FORCE: single runtime-edit model contract and deterministic wiring

The 7B architecture FORCE materializer must not ask Qwen to implement the same strategy in three large, unrelated languages/files. On a `requiresNewExecutableRepairProfile` blueprint:

1. The **model generates only `branchBody`**, a short executable Python algorithm using the bounded context around the exhausted parent. The Brain deterministically inserts this body under a *new* `elif new_strategy_id == child` immediately before the next uniquely anchored sibling; the model cannot change the parent guard or emit provider edits. Re-focused context must include the parent execution branch.
2. The Brain deterministically registers the new ID in `scripts/brain_repair_runtime.py`, the causal JS planner group in `engine_v2/scripts/plan-repairs.mjs`, and the adaptive runtime's *separate* `POST_EXHAUSTION_STRATEGY_PROFILES` selector set. The latter is a fourth executable gate inside the generated executor file; without it, the new branch is unreachable.
3. All three changed files and all four execution gates must pass syntax/structure tests, strict parent preservation, distinct child guard, **transactional rollback**, and an actual patch artifact containing the runtime executor. Every promoter must verify execution-profile installation again **after applying the Git patch**. No taxonomy-only or patch-without-executor success is accepted.
4. Materialized Brain architecture is **not** provider success. The strategy must be selected, execute against rematerialized current provider bytes, reach identity-matched terminal media and pass playback and non-regression. Only the canonical publication/census pipeline may promote a provider.

The 8 October 2026 failure `37834168084` showed a 7B corrective loop retrying the missing planner/registry wiring after contradictory three-surface correction instructions. Commits `1772d040` (pipeline) and `578487c8` (synthetic runtime-only regression) unify the generated edit contract. Current-SHA GitHub Workflow Gate, explicit FORCE and provider playback are independent acceptance gates; see `MEMORY.md` for their exact statuses.

## 2026-10-09 — Branch-body corrections must stay within the Brain pipeline

A Qwen branchBody may be wrapped in its own requested `if/elif new_strategy_id == child` despite the structured contract. The Brain validates the AST and extracts only a single exact-child body; it **never** copies or broadens an exhausted parent guard, accepts a second branch/else, or accepts a no-op implementation. Any other malformed algorithm must receive a bounded, targeted correction request **before** the normal bounded edit and materialized-test loop. A failure must be visible in Learning evidence; a model schema violation is not a provider failure. True acceptance still demands current-byte, correct-title terminal playback, not parser success.

## 2026-10-09 — Corrective sampling for rejected 7B executor bodies

FORCE starts at deterministic temperature zero. Real GitHub Learning run `37962219360` repeated an invalid selector-bearing executor body despite two bounded corrective calls. For new executable Repair profiles only, a **rejected** answer now uses temperature `0.2` to explore a different model-authored algorithm instead of deterministically repeating the rejected bytes. This is not a bypass: child-only guard unwrapping, AST rejection of selector access, parent preservation, four execution gates, materialized-contract tests, playback identity and exact Git artifact checks remain mandatory.

## 1. Objective

Brain Repair must scale from tens to hundreds of providers without turning each provider into a manual debugging session.

The system is successful only when it can:

- separate a provider defect from a harness, client, transport, WAF or domain-authority defect;
- choose a bounded repair hypothesis from current evidence and reusable experience;
- mutate provider-owned DATA/Bloc code only when evidence points to the provider layer;
- reject malformed or non-executable mutations before they contaminate canonical Repair;
- learn from real experiments without replaying the same failed method indefinitely;
- prove exact candidate bytes on current-byte execution before publication;
- preserve global Core contracts, including identity, media type, HLS integrity, presentation, branding, Stream Score and sanitizer;
- return every outcome to the census with an explicit evidence level.

The Brain is an **orchestrator of evidence and bounded experiments**, not an authority that can declare a provider healthy because a script completed.

## 2. Authority model

| Layer | Authority | May mutate provider bytes? |
| --- | --- | ---: |
| Current-byte census / Quick Yield | current published provider behavior | No |
| Route/Hub/Domain evidence | address and route observations | No, except dedicated domain transaction |
| Same-byte harness differential | execution-path ownership | No |
| Deterministic Repair planner | hypothesis selection | No |
| Brain Repair sandbox | provider-local experiment | Sandbox only |
| Brain LLM advisor | bounded mutation/strategy proposal | Isolated candidate only |
| Learning Lab | new strategy/evidence proposal | Proposal/sandbox only |
| Current-byte Retest | candidate acceptance evidence | No |
| Canonical publication/release gates | durable publication authority | Yes, only after required proof |

No LLM response, learned-memory row, route observation, browser reachability result or successful HTTP request is publication proof by itself.

## 3. Canonical execution graph

~~~text
CURRENT PUBLISHED BYTES
        |
        v
CURRENT-BYTE CENSUS / QUICK YIELD
        |
        +---- FULL/PARTIAL + no current completeness debt --> protect / no Repair
        |
        +---- multi-player/server/quality fan-out debt ------> Brain completeness Repair
        |
        v
symptom + current evidence
        |
        v
BRAIN TARGET SELECTION
        |
        v
EXACT STAGING
(provider SHA pinned)
        |
        v
DEEP BASELINE
        |
        +---- same-byte Nuvio request > 0
        |     but Deep worker request == 0
        |                |
        |                v
        |       HARNESS DIFFERENTIAL
        |       - no provider mutation
        |       - no negative provider memory
        |       - no provider Learning debt
        |       - repair harness first
        |
        v
provider-owned request observed / causal provider evidence
        |
        v
DETERMINISTIC PLAN
        |
        +---- reusable known strategy ----> bounded sandbox experiment
        |
        +---- external Brain LLM strategy/mutation
        |            |
        |            v
        |    isolated structural + apply + execution validation
        |
        +---- no executable causal method
                     |
                     v
             LEARNING DISPATCH GATE
             - exact provider cohort
             - materially new fingerprint only
             - repeats suppressed
                     |
                     v
                 LEARNING
                     |
                     v
             proposal / new strategy
                     |
                     +------> returns to deterministic Repair
~~~

After any accepted provider-local candidate:

~~~text
accepted sandbox candidate
        -> compile durable provider DATA/Bloc representation
        -> rematerialize canonical Provider v3
        -> current-byte Retest
        -> identity + playback + preservation/non-regression gates
        -> census update
        -> publication/release transaction when applicable
~~~

A sandbox win that cannot be compiled or reproduced from current bytes is **not** a repair.

## 4. Harness parity is a prerequisite

Historically two execution paths could disagree:

- current-byte census: audit_provider_quick_yield.py → nuvio_tv_probe_tmdb_ci.cjs;
- Deep Repair: health_check.mjs → provider_worker.cjs.

This difference is now explicit architecture, not hidden implementation detail.

### 4.1 TMDB bootstrap contract

The Deep worker receives TMDB authority only through private bootstrap environment names.

Required lifecycle:

~~~text
health_check
  -> child env: NIAKVIO_TMDB_BOOTSTRAP_*
  -> provider_worker consumes and removes bootstrap env
  -> canonical TMDB globals exist only for module/Core initialization
  -> Core captures private closure/capability
  -> provider module load completes
  -> canonical TMDB globals are removed
  -> getStreams executes with no raw credential visible
~~~

The credential must never appear in persisted diagnostics or provider runtime output.

### 4.2 Same-byte differential contract

When Deep reports zero provider-owned requests, audit_brain_harness_differential.py may replay the **same fixture against the same staged SHA** through the production-like Nuvio probe.

Only this exact comparison is valid:

~~~text
same provider bytes
+ same fixture
+ Nuvio probe provider requests > 0
+ Deep worker provider requests == 0
= HARNESS DIFFERENTIAL
~~~

Consequences are mandatory:

- repairScope = harness-compatibility;
- provider mutation profiles become empty;
- no provider-negative experiment memory is written;
- provider is excluded from deferredLearningProviders;
- provider is removed from subsequent Repair waves until the harness is reconciled.

Transport/Tailscale/WAF analysis starts only after an actual provider-owned request exists. no_provider_request_observed is never a transport diagnosis by itself.

### 4.3 Interactive challenge evidence is not limited to HTTP errors

A provider/client transport gate may answer HTTP 200. The probe must therefore treat
high-confidence interactive challenge evidence as transport/WAF evidence even when
the response status is successful. This includes explicit Cloudflare Turnstile
wiring observed in bounded HTML or provider-loaded JavaScript (`cf-turnstile-response`
or the Cloudflare Turnstile client path). Bodies remain ephemeral and are never
persisted.

Causal precedence remains strict: a terminal hard network failure (exception or
HTTP >= 400) outranks an incidental earlier challenge, but a later harmless 200
asset/fallback request must not erase an already-observed interactive challenge.

Repair consequence: do not ask Provider Repair/Brain to fabricate challenge tokens
or mutate provider extraction code merely because the final media URL is absent.
Route the case through the existing WAF/browser/session qualification first; only a
reproducible provider-layer defect after that boundary is eligible for mutation.

## 5. Provider Repair experiments

A provider enters mutation only after causal provider-layer evidence survives the harness boundary.

The planner may use:

- current request/response shape;
- current route/chain/terminal depth;
- capability strategy;
- sanitized historical successes/failures;
- positive program memory;
- current Learning priors;
- sanitized external Brain LLM guidance.

Historical memory is a **prior**, never acceptance authority.

### 5.1 Family-first scaling

Providers are grouped by causal family/signature for scheduling and transfer, for example:

- route/search gap;
- route-to-terminal gap;
- chain-terminal extraction gap;
- media/player extraction gap;
- candidate replay gap;
- provider transport gap;
- harness compatibility gap.

One representative case should validate a new generic strategy before expansion to the rest of its family. A full portfolio rerun is not a substitute for proving the strategy on one causal representative.

### 5.2 Negative experiment memory

A negative row is valid only when the intended experiment was actually executable or executed under the correct layer.

It must not be written for:

- same-byte harness differentials;
- a plan merely selected but never executable;
- provider-neutral staging drift;
- stale external LLM guidance;
- environment-only failures treated as provider defects;
- probe/audit infrastructure failures such as `invalid_probe_output`,
  `missing_tmdb_credential` or a harness `audit_error`.

Probe/audit infrastructure stages are classified outside provider Repair and are
neutral to provider technical/network failure streaks. One broken census bridge
must never turn an entire provider fleet into synthetic provider-code debt.

Variant/generation memory exists to stop identical retries, not to make every future method impossible.

### 5.3 Positive program memory is durable

A strictly accepted provider-local runtime program is not merely a historical
counter. When a sandbox experiment satisfies strict playable improvement and its
accepted program compiles into Provider v3 DATA, its sanitized executable
program is persisted in `automation/brain-positive-program-memory.json`.

Required invariants:

- positive program memory is prior-only and never publication authority;
- a same-provider positive program may survive diagnostic failure-label drift;
- it may be replayed in canonical Repair for that **same provider** after the
  ordinary deterministic family is exhausted;
- same-provider replay is bounded by its aggregate positive-program fingerprint;
- a failed exact fingerprint is remembered and cannot loop forever;
- it may never jump to another provider as an untrusted peer transfer;
- every replay must still pass current-byte playback, identity and
  non-regression gates;
- evidence-only commits and orchestration cleanups must never reset validated
  positive memory to an older or empty state.

`scripts/recover_brain_positive_program_memory.py` is the fail-safe for accidental
state loss. It only reconstructs rows from historical Brain reports that:

1. were accepted as `strict_playable_stream_improvement`;
2. improved playable count;
3. were recorded as compiled by the accepted-program pipeline; and
4. still compile under the current Provider v3 compiler.

Recovery is idempotent and does **not** make the historical route/media current
proof. It merely restores the bounded candidate program so current bytes can
retest it.

`tests/brain_positive_program_repository_continuity_test.py` requires the
committed memory to already be a superset of every currently recoverable strict
historical positive. A silent `entries: []` regression is therefore a CI
failure.

### Targeted recovery evidence is an epoch snapshot, not a one-run scratch file

`automation/provider-targeted-regression-recovery-latest.json` is a cumulative
provider-evidence snapshot for one `sourceCensusRunId`. An explicit targeted
run updates only the providers it actually probes and retains untouched provider
rows from the same census epoch. The retained rows are evidence, not fresh proof;
their original observations are preserved byte-for-byte.

Evidence is never carried across a census boundary. When `sourceCensusRunId`
changes, targeted recovery starts a new snapshot instead of merging the previous
epoch. Sharded full-cohort runs remain independently merged from their shard
artifacts and do not inherit the repository snapshot into each shard.

This invariant prevents a one-provider diagnostic run from turning the other
unresolved providers into synthetic `not-probed` rows and forcing Brain to
rediscover evidence that already exists.

### Response-shape evidence

Targeted recovery may persist a bounded structural summary for provider responses.
It never persists response bodies, cookies, headers, query secrets or response
values. JSON evidence is limited to validated schema-key names, top-level type
and coarse array-size buckets. HTML/JavaScript evidence is limited to bounded
element/function counts and a closed marker vocabulary such as `player`,
`download`, `episode`, `hls-literal` or `turnstile`.

The purpose is causal diagnosis: distinguish “request reached a JSON API but the
expected `episode/sourceUrls` shape changed” from “HTML page contains no player”
without giving the Brain raw private content. NiakVIO sanitizes this summary before
persistence and Brain re-sanitizes it on ingestion.

### 5.4 Dynamic multi-player/server completeness is Repair evidence

A provider is not complete merely because one returned stream is playable. Current
census must preserve bounded fan-out evidence from provider responses consumed by
the runtime:

- announced player/server candidates;
- hierarchical variants announced behind each consumed player/server response;
- player/server requests actually explored;
- distinct streams returned;
- declared quality heights and returned quality coverage.

The production-like quick census and Deep health use the same generic response
variant extractor. Provider-specific HTML/JSON remains provider-owned; the
observation layer records only bounded counts, hostnames and quality heights, not
raw response bodies or terminal URLs.

A current row may expose `variant_fanout_state` values including
`announced-not-explored`, `explored-not-resolved`, `returned-subset`,
`quality-gap`, and `fanout-observed`. A current dynamic gap is allowed to classify
a nominally `FULL OK`, `PARTIAL OK` or `CANDIDATE OK` provider as
`variant_coverage_gap` for Brain Repair. The same classification is projected
into the NiakVIO runtime planner's census prior. A targeted Learning sandbox that
temporarily returns `runtime_empty` or a transport failure cannot erase a current
sharded proof that the published provider is playable but incomplete; the
contradiction remains visible while completeness stays the causal Repair target.
Identity and media-safety contradictions still outrank completeness debt. This classification does not require a
hard-coded numeric cap to be found statically: static cap detection is a useful
prior, while current response fan-out is execution evidence.

The required Brain Repair loop is:

~~~text
current response announces N players/servers/variants
-> census measures explored requests + returned streams
-> Brain receives the same bounded fan-out row
-> if a subset is returned, classify variant_coverage_gap
-> Brain proposes the smallest provider-owned enumeration mutation
-> isolated materialization + playback + identity + completeness comparison
-> accept only on measurable fan-out gain with no regression
~~~

CoFlix is a representative validation case, not a provider-specific rule. The
same mechanism must cover any provider whose runtime truncates player, server,
quality, language, mirror or source enumeration.

### 5.5 Current provider-structure evidence is observation-only

A current provider page or API contract may be observed outside the provider's
existing runtime, for example when the provider has migrated to a new resolver and
the stale runtime can no longer reach the new structure. In that case Repair may
consume a bounded structured observation from
`automation/provider-current-structure-evidence.json`.

This channel is deliberately non-executable. It may contain only:

- the current origin hostname;
- normalized route paths and method/role labels;
- request key names, never request values;
- bounded player/server group counts and nested variant counts;
- bounded observed quality heights;
- bounded language labels.

It must never persist raw HTML, response bodies, cookies, headers, tokens, stream
URLs or query values. Both `proofAuthority` and `executionAuthority` remain
false. A route observed here may guide Brain diagnosis and mutation synthesis, but
it cannot become Provider DATA or publication authority without the ordinary
provider-owned execution, rematerialization, playback, identity and non-regression
gates.

This closes a specific Brain blind spot: if the current provider site exposes a
new player/server contract that the stale runtime never requests, current census
alone can only describe the stale path. Brain receives both facts and can repair
the provider-owned traversal rather than merely increasing a cap on obsolete
code.


The observation must also survive prompt construction. For provider FORCE,
current provider-structure evidence and current sharded fan-out evidence outrank
generic census prose in the bounded prompt. At minimum the model-visible
context must preserve the sanitized current origin, observed route path,
authority flags, bounded group/variant counts, and the current
announced/explored/returned gap. Prompt compaction must never silently drop
those fields while retaining only stale runtime source. If context pressure
requires further reduction, historical/retrieval prose is discarded first.

This is a Brain pipeline invariant, not a CoFlix exception. The same rule applies
whenever the runtime cannot observe the provider's current contract because the
old traversal never reaches it.


Canonical Repair V6 consumes the same observation channel, not only Learning.
The observation may influence sandbox hypothesis generation only:

- the current observed origin can outrank a stale provider runtime origin;
- observed route paths can enter the bounded direct-route hypothesis set;
- the indexed fan-out can raise the bounded player/embed exploration budget;
- an unknown HTTP method remains unknown. Repair must not fabricate a POST body
  or promote an observed route directly into Provider DATA.

When current structure exposes a route but leaves its request method unknown,
Repair may create a separate **contract probe**. A contract probe remains
experiment-only DATA: `proofAuthority=false`, `executionAuthority=false`,
`executable=false`. It carries only current origin, route, role and request-key
names. The adaptive sandbox may match it against bounded embedded JSON observed
on a current provider page and try only bounded GET, POST-form and POST-json
shapes after fixture identity fields agree.

Embedded provider-local values stay ephemeral. They may become durable only as a
causal binding when a replayable current response exposed the exact value and a
later successful request consumed it. Durable DATA stores
`{binding:<key>}`, never the literal provider-local value. This preserves the
UNKNOWN-method guard while allowing Repair to discover a changed request
contract without borrowing a peer method or hard-coding a provider-specific
guess.

A winning route/request program becomes persistent only from the request trace
that actually executed in an accepted current-byte candidate. Observation,
hypothesis, execution and proof remain distinct.

## 6. Brain LLM boundary

The LLM is useful for inventing a bounded method or mutation that deterministic Repair does not already know. It does not decide whether the repair is accepted.

For explicit Force:

1. LLM returns a bounded mutation/strategy, not a publication decision.
2. Mutation is checked against exact current source and intended provider scope.
3. Malformed, clipped, non-applicable or structurally invalid patches are rejected before canonical Repair.
4. Mutation is applied only in an isolated candidate workspace.
5. Provider bytes are rematerialized canonically.
6. Current-byte Retest and non-regression gates decide whether the candidate survives.

An empty Force artifact is not a successful Force repair.

### 6.1 FORCE executes current bytes, not repository migrations

Explicit FORCE is a provider-local current-byte recovery mode. It must **not**
replay historical repository upgrade/migration scripts before testing a provider.

Those migrations exist to evolve an older checkout toward the current
architecture. Re-running them inside FORCE is both unnecessary and unsafe: an
already-current Core/ProviderBase may legitimately no longer contain an old
anchor, and a global migration failure must never block a provider-local Force
candidate.

Therefore, in `run_provider_repair_pipeline_v6.py`:
- `mode=force` skips the historical migration list entirely;
- current source syntax/contracts are validated directly;
- provider-local Force candidates are isolated/rematerialized/retested;
- Core/architecture evolution remains outside Force.

### 6.1 Multiple advisor hypotheses

A provider may receive up to three distinct sanitized Brain-LLM advisor
experiment fingerprints for the same causal failure. They are **alternative
experiments**, never a combined patch.

Execution is strictly sequential and attributable:

~~~text
baseline + advisor A -> test
  failure -> record fingerprint A only
baseline + advisor B -> test
  failure -> record fingerprint B only
baseline + advisor C -> test
  success/failure -> attribute only to C
~~~

Fast Repair automatically expands its effective wave budget to the number of
distinct still-eligible advisor fingerprints in the selected portfolio, capped
at three. A provider must remain in the same Repair portfolio while an untried
advisor fingerprint exists; it may not be moved to Learning merely because the
first advisor experiment failed.

Only after all current advisor alternatives are failed, unavailable or
otherwise non-executable may that provider become Learning debt.

For a multi-provider portfolio, this happens concurrently by provider: the
14-provider cohort is not serialized into 14 independent runs. Each provider
advances through its own A/B/C sequence inside the same bounded portfolio run,
while validated reusable strategies may transfer across compatible provider
families in later waves.

## 6.2 Residential transport belongs to execution, not only diagnosis

When the integrated Repair WAF lane successfully activates a Tailscale residential
exit, that routing remains active through the **canonical provider FORCE/Repair
execution**. Qualifying a provider through the residential exit and then clearing
the exit before the real provider requests is a split-brain transport bug: WAF
evidence says the residential path is available while Deep Repair actually runs
from the GitHub-hosted address.

Required order:

~~~text
connect Tailscale -> select residential exit -> WAF/replay qualification
-> merge transport evidence -> canonical FORCE/Repair
-> clear residential exit -> final census merge
~~~

Cleanup is fail-safe (`always()`), but it must occur after canonical execution.

Targeted official-client experiments follow the same persistence rule as full Labs.
Their sanitized client logs are converted by `diagnose-native-reader.mjs` into
bounded `*brain.json` evidence. The trusted `LEARN - Native Reader Sync`
workflow imports completed main-branch targeted runs into
`brain-learning/proposals`. Incomplete evidence is retained only as diagnostic
context and cannot authorize provider mutation; complete healthy/failure routes
update reader backlog/learning memory with exact run provenance. This prevents a
real Android/TV/Desktop transport result from being observed once and then lost
before the next Brain decision.

### 6.3 Brain-generated runtime Blocs

When the provider layer is causal and no existing runtime Bloc is sufficient, the
Brain may request a new bounded `provider_bloc` mutation. This is **not arbitrary
code generation**.

The model may supply only:

- a bounded snake_case family identifier;
- one stable request-local `window_id` selected from exact current-byte source windows;
- one exact local `find` snippet that occurs once inside that selected window;
- one bounded `replace` snippet.

The model is **not** responsible for repository-global text uniqueness. Brain-LLM
deterministically resolves the selected occurrence against the complete current
provider-owned source, minimizes unchanged copied context and expands exact
unchanged surrounding bytes only when global uniqueness requires it.

NiakVIO owns the implementation. `apply_brain_llm_force_mutations.py` validates
the current runtime/override fingerprint, rejects Core ownership markers,
placeholders and newly introduced process/eval/import capabilities, then renders a
trusted Python Bloc template. The model never chooses the repository path and
never emits Python.

Generated Bloc persistence is immutable/content-addressed:

~~~text
provider evidence
-> exact source windows with stable window_id
-> provider_bloc family + window-local find/replace
-> Brain structural anchor compilation
-> deterministic trusted renderer
-> scripts/provider_patches/brain_runtime_<family>_<fingerprint>_v1.py
-> register in canonical patch_scripts
-> isolated materialization
-> current-byte Retest + identity/playback + non-regression
-> publication only after the normal Force acceptance ladder
~~~

The managed ownership id is stable per family. If a later current-byte repair
evolves the same family, NiakVIO creates a new content-addressed file and swaps
provider registration to it; the prior file remains immutable in history. During
materialization the new version may modify only the existing family-owned
STARTFIX/CLOSEFIX body, preserving its original restore source. This makes
creation and evolution transactional without allowing the LLM to rewrite the
renderer or escape provider ownership.

Current provider bytes and the provider override are part of the signed mutation
context. Any drift invalidates the mutation before sandbox application. A
generated Bloc is still only a **candidate**: its existence, syntax or successful
materialization is never proof that a provider is repaired.
### 6.4 Brain synthesis owns structural targeting

The provider repair **intelligence boundary is asymmetric by design**:

- **NiakVIO-Brain-LLM owns synthesis**: causal interpretation, mutation-surface
  selection, structural target selection and conversion of the intended local
  code change into a concrete provider-local mutation;
- **NiakVIO owns execution and proof**: current bytes, immutable/generated Bloc
  materialization, sandbox execution, Deep comparison, playable-media proof,
  identity validation, current-byte retest, non-regression, census and
  publication.

A rejected LLM candidate is **not** a reason to teach NiakVIO a provider-specific
repair. If a candidate is ambiguous, partial, malformed, syntax-invalid,
non-causal or behaviorally neutral, the default ownership is Brain-LLM. NiakVIO
may gain only generic executor/validator capabilities needed to prove arbitrary
future candidates.

#### Structured-anchor contract

The LLM must not be responsible for inventing a repository-global unique text
anchor from raw source. That is a compiler concern.

The target architecture is:

~~~text
exact current provider-owned source
  -> Brain deterministic source windows / structural regions with stable ids
  -> LLM selects one region and expresses the smallest semantic local change
  -> Brain deterministically resolves that occurrence on full current bytes
  -> Brain minimizes unchanged prefix/suffix
  -> Brain expands exact surrounding context only as needed for uniqueness
  -> syntax / ownership / no-op / capability validation
  -> concrete bounded mutation
  -> NiakVIO isolated execution and proof
~~~

Required invariants:

1. source regions are exact current-byte slices and have stable ids inside one
   request;
2. the model identifies the region it used; it does not guess a global
   occurrence;
3. a snippet unique inside the selected region may be deterministically expanded
   with unchanged surrounding bytes until it is unique in the full source;
4. unchanged prefix/suffix emitted by the model is minimized before structural
   validation, so a local expression repair is not rejected merely because the
   model copied the beginning of an enclosing function;
5. if the selected snippet is still ambiguous inside its own region, cannot be
   made globally unique inside the bounded anchor budget, or would cross
   ownership boundaries, the Brain must abstain/retry — never let NiakVIO guess;
6. NiakVIO receives only the compiled concrete mutation and remains free to
   reject it through the normal proof ladder.

#### FULL OK reference library and novel mechanism rule

Brain-LLM may consult sanitized implementation patterns extracted from current
FULL OK providers and their validated Blocs/scripts. These references are
**optional prior art only**:

- retain transferable structure (session/fetch, player/iframe traversal, parsing,
  decoding, terminal media extraction, etc.);
- strip provider-specific addressing and identity (URLs, hosts, routes, tokens,
  provider literals);
- never grant proof authority to a reference merely because its source provider
  is FULL OK;
- allow the model to adapt one pattern, combine several, ignore every reference,
  or synthesize a **new independent provider-local Bloc/script**.

A new mechanism is not an exceptional fallback. It is a normal Brain output when
the current provider's evidence does not fit existing patterns. The constraint is
not 'use what already exists'; the constraint is 'stay provider-local, bounded,
structurally valid and prove the result in NiakVIO'.
#### Failure ownership rule

~~~text
bad reasoning / wrong target / bad anchor / malformed edit / no-op
    => Brain-LLM

missing generic mutation primitive / sandbox validator / proof capability
    => NiakVIO infrastructure

provider candidate runs but does not improve real behavior
    => negative execution evidence returned to Brain

candidate improves and passes all gates
    => NiakVIO may persist/publish
~~~

This rule is mandatory for future Repair work. It prevents repeated patches to
the execution repository from masking a weak generator and keeps the system
scalable when the provider population grows.

## 7. Learning is slot-owned

Normal Learning remains slot-owned and review-only. The explicit architecture
FORCE lane reuses the same sandbox workflow implementation, but it is a distinct
operator-owned execution mode: `architecture_force=true`,
`publish_proposal=false`.

The ordinary Learning window remains:
- the scheduled/manual `.github/workflows/brain-learning-lab.yml` slot;
- its own bounded continuation mechanism for that same slot;
- the availability watchdog may only restore a missing scheduled Learning window.

Repair/FORCE/Fast Repair/Autopilot may consume persisted sanitized Learning
priors. When current executable provider methods are exhausted, FORCE may hand
the exact unresolved cohort to the guarded architecture FORCE lane. That handoff
must never request a proposal PR and never grants provider publication authority.
Explicit FORCE Learning is concurrency-keyed by its exact target cohort: a newer
run may replace stale work for the same cohort, while independent cohorts in the
same 15-provider cycle must remain able to complete without cancelling each other.

The causal fingerprint/dispatch ledger remains useful to the Learning slot for
deduplication:

~~~text
same provider
+ same causal signature
+ same strategy/profile/generation
+ same LLM experiment fingerprint
= same Learning debt fingerprint
= do not spend the Learning slot on the same method again
~~~

This separation is deliberate:
- production time stays FORCE/Repair-owned;
- a failed 14-provider cohort cannot silently consume the Learning budget;
- Learning remains a distinct architecture/evidence phase;
- FORCE can keep iterating through current executable mutations and deterministic
  alternatives without changing execution mode.

A changed signature, method, generation or LLM experiment may create new Learning
debt, but that debt waits for the next dedicated Learning slot.

## 8. Domain Refresh is not Repair

Domain movement belongs to CORE - Domain Refresh, not Brain provider mutation.

direct_authority has two distinct semantics:

- **explicit_current**: strong refreshable current/LKG terminal. It protects against stale or ambiguous hub cards but may be replaced by a fresh authoritative primary/current/active declaration or deterministic official redirect.
- **operator_pin**: immutable manual terminal. Automatic Domain Refresh may not replace it.

This distinction prevents a manually observed current domain from becoming permanently frozen while retaining a true manual lock when one is required.

When a domain rotates, the domain transaction may update only address-owned DATA and connected domain derivatives. It must not invent a new route contract or modify unrelated Core/provider behavior.

## 9. Core preservation

A provider Repair is never allowed to publish a bundle that lost a common Core Bloc.

Canonical Core order:

~~~text
STREAM_FACTS
→ STREAM_SANITIZER
→ STREAM_IDENTITY
→ MEDIA_TYPE
→ STREAM_PRESENTATION
→ PROVIDER_BRANDING
~~~

HLS Runtime Integrity and Stream Score remain separate common contracts integrated at their defined boundaries; provider-local repair must not duplicate or bypass them. Terminal sanitizer resolution precedes identity/presentation so any recovered player/media URL is revalidated for episode/content identity and its terminal audio facts are the ones presented to Nuvio.

The public term is **Bloc**. Legacy compatibility field names such as provider_lego_scripts may remain in serialized DATA until a dedicated schema migration, but they are not architectural terminology.

## 10. Acceptance ladder

“Functional” is not a boolean emitted by one test. Evidence advances through this ladder:

1. provider bundle loaded;
2. capability/route recognized;
3. TMDB/media identity resolved when required;
4. provider-owned request observed;
5. backend/search/content request succeeded;
6. chain/terminal/player reached;
7. stream extracted;
8. stream structurally valid;
9. stream playback-verified;
10. work/year/season/episode identity verified;
11. language/quality/technical facts normalized;
12. badges/presentation/Stream Score correct;
13. Native client playback/UX evidence where required;
14. non-regression and release integrity preserved.

Statuses such as ROUTE PROVEN and CHAIN REACHED are useful progress evidence. They are not synonyms for playable provider.

## 11. Write boundaries

| Artifact | Repair | Force | Learning | Domain Refresh |
| --- | ---: | ---: | ---: | ---: |
| Provider DATA/Bloc candidate | Sandbox | Isolated candidate | Proposal/sandbox | Domain-owned fields only |
| Common Core | No direct write | Guarded allowlisted architecture FORCE only | Proposal/PR only | No |
| Negative Repair memory | Valid executed provider experiment only | Valid isolated experiment only | Separate Learning memory | No |
| Learning dispatch ledger | After successful dispatch | After successful dispatch | Read/consume | No |
| Census | After canonical evidence | After canonical evidence | No direct healthy promotion | Domain metadata may be reprojected, not playback proof |
| main provider bytes | Gate-controlled only | Gate-controlled only | Never directly | Atomic domain transaction only |

## 12. Run discipline

Before any broad run:

1. confirm current main HEAD and active workflows;
2. verify no provider-input drift invalidates evidence;
3. verify relevant architecture tests are green;
4. select one representative provider per unresolved causal family;
5. run targeted evidence first;
6. inspect actual request/chain/stream result;
7. expand only after the generic fix is proven.

A long run that repeats the same fingerprint is a bug in orchestration, not “more confidence”.

Explicit FORCE is also **single-run bounded**:
- FORCE never self-dispatches another FORCE run;
- unvisited providers are persisted as unresolved evidence;
- a new FORCE run requires a materially changed executable method, mutation set,
  provider bytes, or explicit operator trigger;
- the Repair/FORCE workflow has no schedule. Scheduled Learning belongs only to
  the dedicated Learning workflow.

## 13. Primary implementation files

Control plane:

- scripts/run_provider_brain_repair.py
- scripts/run_adaptive_deep_repair.py
- scripts/brain_repair_runtime.py
- scripts/provider_learning_dispatch_gate.py
- scripts/run_provider_fast_repair.py

Harness:

- scripts/health_check.mjs
- scripts/provider_worker.cjs
- scripts/nuvio_tv_probe_tmdb_ci.cjs
- scripts/audit_brain_harness_differential.py

Workflows:

- .github/workflows/provider-recognition-repair-v6.yml
- .github/workflows/provider-fast-repair.yml
- .github/workflows/brain-learning-lab.yml
- .github/workflows/domain-refresh.yml

Durable sanitized state:

- automation/brain-repair-memory.json
- automation/brain-positive-program-memory.json
- automation/provider-repair-learn-handoff-v1.json
- automation/provider-learning-dispatch-ledger.json
- automation/provider-census-status.json

## 14. Completion criteria for the repairer

The repairer is considered operationally validated only after all of the following are observed on current code:

- same-byte harness differential tests pass;
- Deep TMDB init-only bootstrap contract passes;
- repeated Learning fingerprint is suppressed;
- a genuinely new fingerprint is dispatched only to its exact provider cohort;
- at least one formerly false no_provider_request_observed representative reaches real provider-owned network observation in Deep;
- at least one provider-local candidate, when needed, survives sandbox → canonical materialization → current-byte Retest;
- no already-green provider regresses;
- census and durable memory reflect the proven result;
- broad portfolio expansion occurs only after representative family proof;
- durable positive-program memory contains every strict historical positive that
  the current compiler can still recover;
- an exhausted same-provider Repair can replay an exact positive-program
  fingerprint without routing that replay through Learning first.

Until those runtime proofs exist, code-level architecture may be complete while provider repair remains **not yet fully validated**.

## FORCE ownership versus Learning slot

`mode=force` is the operator-owned recovery lane for providers that remain unresolved after ordinary Repair. Its contract is deliberately different from Learning:

- FORCE first evaluates current sanitized Brain-LLM provider-local mutations in isolated sandboxes.
- A mutation may be applied automatically only after current-byte improvement, identity/playback validation and the normal non-regression/publication gates.
- A FORCE execution may dispatch only the explicit `architecture_force=true` lane for exact unresolved architecture debt, always with `publish_proposal=false`; this remains FORCE-owned, not normal proposal Learning.
- If a bounded FORCE run must resume because providers were not visited, the continuation remains FORCE-owned and preserves proposal suppression.
- Normal Learning remains an independent scheduled/manual research slot. It may consume persisted debt, evolve hypotheses and open reviewable PRs, but it does not directly apply provider fixes to production.

This separation prevents a FORCE request from silently degrading into proposal-only Learning while preserving Learning as the long-horizon hypothesis/evolution lane.



## Local FORCE experiment farm

For large unresolved cohorts, GitHub Actions is the **final proof/publication lane**, not the high-volume hypothesis generator.

`scripts/local/run_force_experiment_farm.py` provides a resumable local sandbox:
- default scope = current census `repairQueue`;
- existing Brain-LLM guidance is tried first when available;
- additional deterministic experiments are generated and deduplicated by fingerprint;
- previously executed negative fingerprints are skipped;
- Quick screens every hypothesis;
- only Quick improvements receive a fresh-from-current-bytes Deep retest;
- each provider runs in its own detached worktree;
- default parallelism is 2 providers and can be raised explicitly;
- a Deep winner stops further experiments for that provider by default;
- `STATE.json` allows restart/resume without repeating completed fingerprints;
- `WINNING_GUIDANCE.json` contains only non-authoritative winning advisor rows;
- the farm never pushes, dispatches GitHub workflows, publishes provider bytes, or enters the Learning planner mode.

Typical current-cohort run:

~~~bash
python3 scripts/local/run_force_experiment_farm.py \
  --variants-per-provider 24 \
  --workers 2 \
  --deep-rounds 3
~~~

For a focused provider:

~~~bash
python3 scripts/local/run_force_experiment_farm.py \
  --provider mallumv \
  --variants-per-provider 64 \
  --workers 1
~~~

The local winner is **evidence, not publication authority**. FORCE/GitHub must still replay the winning experiment against current bytes and pass playback, identity and non-regression gates before persistence.


## Local FORCE evidence corpus

The local FORCE experiment farm is an evidence-generation lane, not a publication lane. Its aggregate results live under `automation/local-force-results/` and deliberately exclude raw provider responses, credentials, cookies, tokens, local filesystem paths and private conversation content.

The planner consumes persisted local FORCE candidate guidance only in Learning mode. Baseline-coincident local Deep candidates are marked ambiguous, confidence-capped and restricted to exact failure-class compatibility. They must be revalidated on current bytes before Repair can attribute causality.

Experiment scheduling is breadth-first by default: each provider receives a bounded batch before deeper variant exploration continues. This prevents early providers from monopolizing the experiment budget and makes the corpus representative enough to scale to hundreds of providers.

Authority remains: `local FORCE evidence -> Learning prior -> current-byte Repair/Deep/Retest -> production proof/persistence`.

## 2026-09-26 — Meta-learning and guarded architecture FORCE

The Brain no longer assumes that every future provider failure fits a fixed strategy list.

### Mandatory architecture layers

1. `causal_failure_taxonomy` — classify sanitized evidence into broad technical failure families.
2. `capability_gap_detector` — detect when the current provider/Core/Lab toolbox cannot discriminate or repair the observed case.
3. `meta_learning_gap_synthesis` — synthesize a genuinely new bounded strategy instead of recycling an exhausted profile.
4. `architecture_layer_synthesis` — decide whether the missing capability belongs to provider runtime, Core, harness/network, Learning, materialization/projection, client runtime, or a new layer.
5. `verification_contract_synthesis` — every new capability must carry causal evidence, identity/content safety, targeted proof and non-regression requirements.
6. `negative_memory_novelty_guard` — failed strategy/profile/fingerprint families cannot be silently relabelled as new work.
7. `force_architecture_promotion` — explicit FORCE may promote an executable architecture change only after allowlist validation, targeted tests and required CI.

`scripts/brain_meta_learning.py` is the provider-agnostic implementation. Known technical families include route/domain discovery, search/catalogue, session/WAF, network/TLS/DNS, API/schema, dynamic JS, player/embed, terminal media, token/crypto, identity, episodic mapping, pagination, rate/cache, runtime code, materialization/projection, stream metadata, media integrity and client/runtime divergence. Evidence outside this taxonomy is explicitly `unknown_new_failure`; it is not coerced into the closest known family.

Unknown failures can produce `novel_failure_gap_synthesis_v1`. If even the architectural layer is unknown, the Brain produces `novel_architecture_layer_synthesis_v1`.

### Explicit FORCE architecture lane

A FORCE Repair run that still has deferred architecture debt dispatches targeted Learning with `architecture_force=true`.

The Learning job reuses the already-pinned local Qwen runtime. `scripts/brain_architecture_force_materializer.py` accepts at most three bounded edits on allowlisted Brain/Core/Lab surfaces. It supports exact unique find/replace and isolated new Brain layer/test files. It rejects provider bundles, provider-disabled bytes, ProviderBase, manifests, provider overrides and provenance/publication surfaces. Plan validation is transactional and bounded: repeated anchors may be widened only from exact supplied source context, candidate-relative corrective edits are projected back onto the restored baseline, and invalid corrective plans receive at most two additional edit-validation rounds. Materialized syntax/contract correction is restricted to the file that actually failed; parser failures receive candidate/baseline-centered syntax-only guidance and at most three same-run correction rounds. Architecture novelty is durable across request/signature rotation: a strategy with retained negative execution evidence cannot be promoted again as the same `strategyId`. FORCE evolves it to a distinct next profile generation (for example `route_transition_graph_v1` -> `route_transition_graph_v2`) and promotion is rejected unless that new profile is wired end-to-end through the Repair registry, `engine_v2/scripts/plan-repairs.mjs`, and the adaptive runtime implementation. Taxonomy, metadata, comments, proposal JSON/Markdown, or other non-executable edits cannot satisfy that contract. Existing allowlisted files must use `replace`; `create` is reserved for genuinely absent Brain layer/test paths.

A FORCE architecture run must produce a real executable diff. Proposal-only JSON/Markdown is not eligible for auto-promotion. The structural patch is exported as an artifact, replayed on the exact source checkout and re-tested. FORCE then stages only the generated-edit allowlist plus architecture metadata, rejects provider/publication boundaries, requires a stale-SHA lease guard, and pushes one commit directly to `main` without creating a PR or repair branch. After a validated architecture promotion, exactly one current repairQueue representative is dispatched through canonical Repair before any cohort-wide retry. The resulting main SHA must still pass Workflow Gate, Verify/Publish and non-regression; a failed gate or failed representative replay is not a validated architecture/provider repair.

Provider publication authority remains false throughout the architecture lane. Normal scheduled/manual Learning keeps its review-only PR behavior.

## Durable route evidence hygiene

Targeted recovery persists only the minimum route shape required by Brain Repair. Hosts, HTTP method/status and bounded response-shape metadata are retained, but path values are normalized before they enter repository evidence.

Numeric segments are represented as `{id}`. Long/high-entropy, encoded-object or token-like segments are represented as `{opaque}`. Query strings and response bodies are never part of this durable evidence surface.

This preserves the causal route family needed for clustering and repair planning without turning `automation/` into a store for transient credentials or opaque provider payloads. The redaction layer is evidence-only and cannot promote or repair a provider.

## GitHub FORCE convergence contract

GitHub execution must converge the requested provider cohort rather than merely execute one bounded slice.

1. `NiakVIO-Brain-LLM/main` is the code authority. The `niakvio-guidance` branch is a cache/evidence surface, never a prerequisite for checking out current Brain code.
2. Cached guidance is usable only when its embedded `brainLlmSha` equals the exact current Brain pin and its NiakVIO source passes the existing drift classifier.
3. Explicit architecture/FORCE guidance receives the structural generation budget supported by current Brain (768 tokens, 180 s model timeout, single worker). Routine Learning retains its smaller budget.
4. The canonical Recognition FORCE lane remains bounded and may stop with `unvisitedProviders`. Fleet convergence is currently provided by an explicit Fast Repair cohort covering the complete current repairQueue; stale Fast runs requeue on current `main`, and unresolved providers enter targeted Learning/architecture FORCE. Do not claim Recognition auto-resume until a YAML-safe, tested implementation exists.
5. Delegation never grants publication authority. Each accepted mutation still requires current-byte materialization, Deep/Retest, playable media, identity safety and relevant non-regression before persistence.

## Generated provider Bloc receiver contract

NiakVIO accepts Brain-generated `provider_bloc` replacements up to 1800 characters, matching the Brain's bounded complete-function invention surface. This does not grant publication authority.

Every generated Bloc still requires: exact provider-owned find bytes, unique current-byte occurrence, capability/placeholder checks, immutable generated patch materialization, baseline/candidate provider health comparison, current-byte Retest, playable stream improvement and identity safety before persistence.

## External FORCE partial-winner contract

An external Brain FORCE batch is a set of independent provider hypotheses, not an all-or-nothing transaction.

- The published Brain artifact may contain mutations for only a subset of the requested repair cohort; Brain abstention is a valid bounded outcome.
- NiakVIO fails closed if the artifact contains no requested executable candidate, is stale/inconsistent, or includes an unexpected provider.
- Present candidates are evaluated independently in isolated current-byte sandboxes.
- A rejected or absent candidate never blocks another provider's validated winner.
- With `requireExternalForceMutations=true`, unresolved providers do not fall through to canonical Repair in the same run. This preserves attribution to the Brain hypothesis.
- Only accepted winners are applied/materialized/retested, and any persisted winner explicitly triggers a fresh current-byte census.

Upstream Brain mutation-surface precedence is also causal: when a provider already owns a registered runtime resolver, that provider-specific runtime is attempted before a generic generated Bloc. NiakVIO still owns all proof and publication authority regardless of which surface generated the candidate.


## Orchestrator ownership boundary — mandatory

The repair orchestrator must **not hand-author provider runtime fixes** while validating Brain Repair.

- Brain/LLM owns provider-local mutation synthesis, including new provider functions, helpers, parsers, request logic and terminal extractors.
- NiakVIO owns evidence collection, mutation reception, exact-byte application in an isolated sandbox, current-byte Deep/Retest, playable-media and identity validation, non-regression, census and publication.
- Direct human/assistant edits to `scripts/provider_patches/*`, provider JS, provider-specific override recipes or provider-local runtime tests are not valid substitutes for a Brain-produced repair candidate.
- Infrastructure fixes are allowed only when they repair the repair system itself: harness, evidence freshness, routing, mutation receiver, sandbox, validation, pagination, timeouts, causal classification, publication guards or Core-wide behavior proven to be generic.
- If investigation reveals a plausible provider-local code change, it becomes **evidence/context for Brain**, not an orchestrator-applied provider patch.
- A provider may be called repaired only after a Brain-authored candidate survives the normal isolated current-byte proof chain.

This boundary exists specifically so NiakVIO validates an intelligent repair system rather than silently replacing it with manual provider maintenance.
## Compiler invariant: exact unit identity beats model wrapper identity

When compact FORCE selects a complete provider `function_unit`, the exact current-byte unit id owns the target identity. For a generated `provider_bloc`, a small model may return a single complete function wrapper with a nearby/wrong helper name; Brain may recover only its syntax-valid body and re-envelope it under the exact selected declaration. This normalization does not weaken authored `provider_patch` / `provider_js` signature guards: explicit async/name/parameter drift on authored surfaces remains invalid.

Structural prompt selection must respect its hard unit budget. On route/chain/media-extraction gaps it reserves causal graph capacity and follows direct calls plus named callback references (for example `.then(parser)` / `.map(normalize)`) to expose second-hop player/parser/terminal helpers. These are mutation-context rules only; NiakVIO isolated sandbox, playable proof, identity safety and non-regression remain the acceptance authority.

## Generic repair learning over provider hand patches

Provider-specific debugging may reveal a causal mechanism, but a hand-written provider patch is not the terminal architecture. Reusable mechanisms must be promoted into Brain-owned repair capabilities and re-tested through current-byte gates.

- `html_class_token_exact_v1` handles permissive JavaScript CSS-class RegExp builders where a dynamic class is followed by `\\b`. Hyphen/underscore are non-word characters, so that boundary can confuse a requested class with a longer class token.
- The Learning-only profile rewrites only that unsafe class-token terminator. It contains no provider identifiers, domains, routes or fixture-specific selectors.
- It is eligible as a post-exhaustion strategy for route/search gaps and still requires sandbox health, identity, media/playback and non-regression proof before any publication.
- Provider-specific source edits are evidence for capability synthesis, not a substitute for Brain Repair.



## Dynamic provider fan-out / completeness evidence

A provider is not considered complete merely because one playable stream exists. The read-only worker derives bounded, redacted fan-out hints from response bodies actually consumed by provider code: candidate player/server count, candidate hostnames and advertised quality heights. Raw URLs, tokens and response bodies are never persisted by this diagnostic.

Deep health preserves four separate stages: **announced candidates**, **candidate requests explored**, **streams returned**, and **streams actually playable/identity-safe**. It emits a diagnostic `variant_fanout_state` such as `announced-not-explored`, `explored-not-resolved`, `quality-gap`, or `fanout-observed`. These states do not demote a provider by themselves; they are evidence for Brain completeness repair and FORCE validation.

This closes the previous blind spot where census FULL OK meant “at least one terminal stream works” while a provider could silently lose later servers, languages or HD/4K variants.


### Hierarchical player → variant completeness

Completeness is measured across stages rather than by a single stream or server count. A provider response may announce a small set of player/server hosts; responses actually consumed from those hosts may in turn announce many terminal variants. The harness records bounded/redacted counts only and derives `announced_variant_candidates` by taking the strongest candidate count per explored player host+route, then summing those distinct nested observations. Raw player URLs, tokens and response bodies are not persisted.

Provider-local runtimes remain responsible for their own server/HTML/JSON structure. Brain receives the generic evidence and may remove a proven bounded fan-out truncation from exact current provider-owned bytes. FORCE acceptance requires no runtime, malformed-request, identity or playable regression; a larger distinct returned-stream set is a verified completeness gain only when current hierarchical fan-out evidence exists and sampled playability remains positive.

Index-only player menus are also observable without provider-specific class names. When a consumed response contains bounded numeric player controls (for example a `role="menuitem"` carrying `data-i`, `data-index`, `data-player-index` or `data-server-index`) inside clear player/server/media context, the harness records only the distinct candidate count. Bare scalar attributes such as `data-src="1"` are never promoted to URLs/hosts. This lets provider-specific DOMs such as a two-server menu expose completeness debt to Brain while keeping the evidence surface generic and redacted.


### Sharded census → Brain fan-out repair authority

The fast/sharded census must preserve the same bounded multi-reader/server evidence used by Deep Health. The CI probe extracts only sanitized counts, hostnames and advertised quality heights from response clones; response bodies, credentials and terminal URLs are not persisted. Each provider/lane census row carries:

- `announced_player_candidates` and `announced_variant_candidates`;
- `announced_player_hosts` and `announced_quality_heights`;
- `explored_player_requests` and `explored_player_hosts`;
- `streams_returned` and `variant_fanout_state`.

Brain Repair consumes the current sharded ledger as dynamic completeness evidence. A provider that is otherwise FULL/PARTIAL/CANDIDATE OK may therefore become a `variant_coverage_gap` target when several players/servers/variants are announced but traversal or returned streams are a strict subset. Static runtime cap detection and dynamic fan-out evidence are complementary: either can put the provider into the explicit completeness cohort, while publication still requires current-byte playback, identity and non-regression proof.


When repeated current-byte completeness experiments fail, Brain must progress by **causal mechanism**, not by repeatedly raising the same cap. Executed negative memory is therefore part of the selection contract. For bounded source lists, a later progression may change only traversal order (for example a bidirectional source frontier: first, last, second, penultimate) while preserving source-count bounds, deadlines, routes, identity rules and the global stream cap. Such a reorder is still only a hypothesis: it must pass the same strict playable quality/language/host gain and identity/non-regression gate before publication.



### FORCE repeated replace anchoring

Architecture FORCE may receive a model replace whose `find` text appears more than once in a large executable Repair surface. This is not automatically a model failure when the exact bounded source snippet is unique and the active blueprint's `strategyId` / `evolvesFromStrategyId` identifies one occurrence unambiguously.

The materializer may then select only the uniquely nearest occurrence to that strategy anchor and widen the replace with unchanged real neighboring bytes until the final `find` is globally unique. Equal-distance or otherwise ambiguous matches remain fail-closed and return to the normal corrective loop. This resolver is Brain infrastructure only; it does not grant provider mutation authority or weaken current-byte Repair validation.

### Architecture FORCE concurrency ownership

Explicit Architecture FORCE is a proof transaction, not ordinary targeted Learning. Its concurrency key is separated from routine Autopilot/Learning by cohort. Routine targeted Learning may cancel stale routine work in its own cohort lane, but must never cancel an in-flight FORCE before proposal, materialization, promotion and representative replay. Multiple FORCE requests for the same cohort queue rather than canceling one another. Promotion still uses the existing current-main/rebase guards, so this separation does not weaken Git or publication safety.

### Strategy-block anchoring for evolved FORCE profiles

When FORCE evolves an exhausted executable Repair profile (for example `route_transition_graph_v1 -> route_transition_graph_v2`), generated replaces in the adaptive runtime may contain text repeated across adjacent strategy branches. The materializer may resolve such a replace only when the prior strategy's exact `if/elif new_strategy_id == <evolvesFromStrategyId>` block contains that find exactly once. It then widens unchanged surrounding bytes until the final replace anchor is globally unique.

Compact corrective payloads may omit part of the original source window. In that case the same exact prior-strategy block may be located in current repository bytes and used as the sole fallback. Generic nearest-occurrence selection is not sufficient authority; ties, missing blocks, or multiple matches inside the owned block remain fail-closed.

Architecture FORCE failures must preserve sanitized proposal/report artifacts even when executable materialization fails. This evidence has diagnostic authority only and cannot publish provider or production bytes.

### Additive three-surface contract for new Repair profiles

A blueprint with `requiresNewExecutableRepairProfile=true` is a single three-surface transaction. Qwen must see bounded source context from the Repair registry, planner and adaptive runtime simultaneously and must return one replace edit for each surface. The exhausted `evolvesFromStrategyId` remains executable and recorded as negative experience; the new strategy is added, never substituted by renaming the prior strategy. Generic compact fallbacks that prefer one edit are not valid for this class of evolution.

Corrections preserve the same three-surface authority even when the first transactional failure is syntax or a focused Brain contract. The correction must remain additive, use all mandatory surfaces, and pass syntax, Brain contracts and new-profile wiring validation before promotion.

### Additive parent-preserving Repair profile evolution

When Architecture FORCE evolves an exhausted executable Repair profile, the new strategy is additive. The exact parent runtime guard `new_strategy_id == "<evolvesFromStrategyId>"` must remain independently executable and unchanged in `scripts/adaptive_runtime/runtime_repair.py`; the new strategy must be added as a separate sibling branch while also being registered in the Repair registry and planner. A merged condition that routes both ids through one branch is rejected even if the new id is present on all required surfaces. Blueprint implementation validation runs before generic contract tests so corrective feedback describes the causal architecture violation directly.


### Blueprint-aware repeated anchors across all Repair surfaces

Architecture FORCE uses the same blueprint-aware repeated-find resolver across the Repair registry, planner and adaptive runtime. Runtime branches first bind to the exact `new_strategy_id == evolvesFromStrategyId` block. Registry/planner surfaces may bind a repeated model `find` only when one occurrence is uniquely nearest to the parent/new strategy id in current bytes. Ties or missing strategy anchors remain fail-closed. This keeps compact corrective prompts deterministic without permitting arbitrary nearest-text mutation.


### route_transition_graph_v2 — reusable manual oracle

When `route_transition_graph_v1` is exhausted, Brain may select `route_transition_graph_v2` as a distinct post-exhaustion executor. v2 is same-provider-first: it combines retained positive/current/historical request programs, compiles transition prefixes only from provider-owned observed route DATA, and enables runtime response salvage so successful HTML/JSON/text responses can yield terminal/player URLs without guessed provider-local routes. It is registered in the planner, Repair runtime registry and adaptive runtime; negative-memory fingerprint rotation controls selection. This oracle is Brain infrastructure and must still pass representative provider replay and normal acceptance proof before cohort use.


### Exploration-chain transport integrity

The adaptive bounded planner overlay must preserve the explicit production exploration-chain bit on both initial `update_plans()` and later `replan_observation()` calls. Dropping the bit is a control-plane failure: registered post-exhaustion strategies remain visible as candidates but are incorrectly deferred as Learning debt. Normal production stays fail-closed because the bit is derived from `NUVIO_BRAIN_EXPLORATION_CHAIN=1`; only callers that explicitly own a bounded exploration/replay transaction enable it.


### Durable profile-id exhaustion and generation priority

Post-exhaustion strategy memory is conservative across historical schema changes. A failed profile row without an implementation fingerprint still exhausts that profile id; a new implementation must use a new generation/id such as `*_v2`. This prevents code movement elsewhere from resurrecting old failed executors.

For the route-terminal family, newer explicit generations are ordered ahead of their exhausted parent generation. In particular `route_transition_graph_v2` is preferred over `route_transition_graph_v1`, and in `search_gap` follows the exact HTML-token strategy so the Brain can move from parser-local recovery directly into same-provider observed transition traversal without replaying the historical v1 strategy chain.

### Repair upstream client snapshot: exact tree lineage + pending native audit

Provider Repair preflight now uses check_nuvio_client_upstreams.py --paths-only to verify exact current upstream branch HEAD, ancestry and all changed path names from commit/tree objects. Rename detection is disabled; old and new paths are conservatively retained. Unknown branches/history or missing tree objects stay fail-closed.
Semantic paths without readable patches are recorded as semantic_review_unverified_files and classified contract_review_required, never safe_advance_available. Linear known upstream drift can be exercised by isolated Brain Repair, with native reader acceptance still required. Native Labs continue their full semantic content audit. This is a Brain/Core pipeline correction, not a provider mutation.

### Stalled Repair → Learning ownership

An unsuccessful Repair wave with `stalled` or `exhausted` experiment rotation must not become a silent `no_new_repair_experiment` with an empty Learning handoff. The Brain assigns the remaining non-harness-differential providers to `deferredLearningProviders`, preserving the exact stall reason and all negative fingerprints. Learning may synthesize a new executable strategy; it does not gain publication authority without compile/materialization/current-byte media proof. This escalation never manually mutates individual provider code.



## FORCE novelty reconciliation (2026-10-08)

Before invoking Qwen for an evolved Repair profile, Learning reconciles the identifier across the Brain registry, JS Repair planner, and adaptive Python runtime. An already installed profile must be replayed with current-byte evidence instead of regenerated by FORCE. A partially installed profile is not executable proof. Only failed installed strategies can advance to a fresh version; provider publication still requires correct-content terminal playback, identity, non-regression and rematerialized byte validation.

## Cross-pipeline negative evidence (2026-10-08)

Architecture FORCE novelty must reconcile actual canonical Repair negative execution entries with sandbox Learning memory before choosing an evolved strategy id. Source: `automation/brain-repair-memory.json`; scope only the currently deferred providers, versioned strategy profiles, observed executions and positive failure counts. Unexecuted proposals, unverified media, other providers and WAF-only observations cannot count as exhausted. Inspect the installed strategy across registry, JavaScript planner and Python runtime; replay a fully installed executable strategy before asking Qwen to create it again. If its actual execution has already failed, synthesize a causally new strategy version and require current-byte compilation, correct content, playable media, non-regression and persistence before any provider promotion. No direct manual provider changes are authorized by this mechanism.

## FORCE materializer: deterministic executable wiring (2026-10-08)

The Brain LLM may generate one meaningful Python runtime **sibling** executor edit for a novel versioned repair profile. The Brain materializer then deterministically wires that version into `scripts/brain_repair_runtime.py` (post-exhaustion registry) and `engine_v2/scripts/plan-repairs.mjs` (scope-qualified causal family). This is infrastructure scaffolding, not a replacement for Qwen's behavioral strategy generation and not a provider-specific fix.

Fail-closed requirements: an installed version must not be regenerated; old strategy guard must remain unchanged; target and parent IDs must differ and be versioned; only recognized repair scopes with a real planner parent can be wired; every exact find must be uniquely anchored and bounded; every edit must be allowlisted; the three-file Python/Node materialization must parse and pass focused tests transactionally, with byte-exact rollback after validation. Brain or repaired provider code can only be promoted after actual current-byte, correct-content, playable media and non-regression proof. A green scaffolding test never counts as a provider success.

## 2026-11-07 — Exact-source rejected-unit diversification and strict proof parity

A failed Brain-proposed **pure deletion** is an executed planning counterexample, not a new strategy. Brain-LLM now attaches only SHA-256 of the rejected exact current-source Bloc unit to its validation feedback, excludes that same source unit from both prompt and constrained wire on retries (regardless of transient unit-ID reordering), and refuses an injected rejected unit in the converter. It may select another complete current-byte unit or abstain, but cannot silently apply a destructive deletion.

Hosted proof remains isolated with `publicationAuthority=false` and requires actual generated/validated/materalized provider bytes, playback+positive content identity and a **new decoded fixture control** without loss of existing decoded controls. The deterministic evaluator, not the hosted job's report presentation, decides the repair acceptability. `unresolvedFixtures` is reported as remaining work, **not** a second contradictory all-fixtures acceptance gate. This proves at most a concrete provider fixture improvement, not all categories/hubs. Production promotion requires separate exact-SHA publication and family non-regression. Security CodeQL stale-alert retirement uses independently complete High/Critical inventories, never a truncated total-list sample.

## 2026-11-07 — Generic GraphQL response error observations (Brain first)

- A successful HTTP status is not a valid media terminal. AllAnime hosted evidence (42326911944, `live-context.json`) contained JSON content_lookup 200s with GraphQL `errors[]`, `data:null`, and `data.episode:null` while all five fixtures returned zero streams. Blind provider mutation without categorizing GraphQL failure led to Brain deletion/no-op/abstention, not playback.
- `scripts/response_structure.cjs` now adds optional `graphql` **enum-only** evidence: bounded error count, allowlisted `extensions.code`, error category, data state, and allowlisted null roots. Raw response messages/URL/headers/body and arbitrary extension values never leave the source classifier. Brain-LLM must separately validate and admit these fixed categories into both current and previous verification. This is generic network observation **infrastructure**, not an AllAnime-specific workaround or proof of a repaired provider.
- The acceptance bar remains generated/compiled/applied/materialized/current-byte replay plus decoded, identity-correct media improvement without lost previously playable fixtures. Static tests do not establish terminal playback.

## 2026-11-07 — Brain causal GraphQL lookup selection (proof pending)

The Brain-LLM FORCE model first sees runtime facts from an exact source SHA and observed network events. A HTTP-200 GraphQL response with `errors[]` and null data is **not** a valid episode/stream result; those fixed-enum facts must survive RAG/prompt compaction. Brain-LLM `_graphql_causal_source_functions` now prioritizes current declared search/query/lookup producers found in the same observed lookup failure above generic terminal validators, while excluding functions already proven non-improving by negative memory. Only function names present in exact current source may be selected. The model cannot invent GraphQL queries/hosts, copy sensitive error messages or weaken identity and decoded-media requirements.

A passing static/Brain CI is **not** a provider recovery. The representative hosted workflow on main executes the pinned Brain causal-selection regression and must generate, compile, apply and materialize an exact edit, replay it against the same work, then prove decoded playable media with correct TMDB/S00 identity and no regressions. Until then, retain the provider's prior census status and the 17-provider repair queue.

## 2026-11-07 — Representative repair portfolio selection (no provider override)

The main-only hosted Brain proof had repeatedly selected AllAnime on every workflow-source push, consuming CPU-Qwen budget without producing a materialized candidate. The provider selector now uses the authoritative `automation/provider-census-status.json` repair eligibility and immutable archived hosted proof summaries to choose **one** current representative with a stronger retained candidate/historical/route basis, while penalizing repeated non-executable/no-op generations. Explicit manual selection is still confined to a known non-disabled provider. WAF, external transport exceptions, disabled and authority-blocked states are not promoted or mutated. The selection is deterministic and writes only the runner's `TARGET_PROVIDER` environment variable, never provider code or census status. The first successfully decoded/identity-safe repaired candidate is still mandatory before fleet promotion or broader family expansion.

## 2026-11-07 — Replay-only candidate classification is not an executable mutation

Brain-LLM maps a census `CANDIDATE OK` (or any retained candidateProof) to `candidate_replay_gap`, with high-confidence strategy `same_provider_candidate_program_replay`. The Brain policy explicitly marks that strategy as `NO_MUTATION_STRATEGIES`. Its required work is **locate exact candidate bytes and replay them against the current provider/media identity and decoded playback gate**. A generic Qwen mutation workflow cannot satisfy that obligation and must never override the no-mutation policy. The evidence-based synthesis selector now excludes these replay-only candidates from its eligible list, logs how many require replay, and rejects manual attempts to route one into synthesis. It still preserves them in the 17-provider census queue and does not mark the candidate resolved. The existing Remat Test track owns candidate reproduction until a verified candidate can be materially transferred; unrelated route/chain/regression failures remain eligible for real Brain synthesis and strict sandbox proof.

## 2026-11-07 — Persisted no-op rotation and replay provenance boundary

The representative source-mutation selector now assigns stronger *negative proof weight* to a generated no-op or pure deletion: a single 3B failure must not repeatedly consume another full inference budget merely because the provider has a high historical score. Historical timeouts receive a lower penalty (model/infrastructure rather than provider causality). This is deterministic, provider-agnostic and reversible as new evidence is recorded. Its unit test covers the actual regression-then-no-op pattern and ensures explicit manual requests remain distinct from automation. Changes to the selector now trigger the main-only sandbox test.

The Remat Test lane explicitly emits `candidateReplayProvenance` and `candidateProgramReplayPerformed=false`. It does **not** execute a historical Brain candidate program: it reconstructs *current structured DATA* then runs a current-byte retest. A retained `CANDIDATE OK` label such as the historical `run 34309729426` is not an executable program or current terminal proof. The diagnostic records historical run labels, current strict retest result and the required next stage (exact-program recovery or Brain reconstruction); it never invents missing patches, promotes statuses or weakens the decoded identity gate.

## 2026-11-07 — Category-specific decoded sandbox repair fixtures

The Brain candidate evaluator must not reuse an anime-only cross-provider playback
fixture collection for a movie- or TV-only provider. Strict Force validation now
derives the immutable comparison fixture set from the enabled provider's
\`manifest.json\` supportedTypes and the audited \`health-config.json\` reference
fixtures that have known positive expected durations. Baseline and candidate
run the same fixed examples. At least one real fixture per declared supported
media type is required; unknown or missing categories fail closed.

A candidate cannot nominate its own easier tests. The decoder must see at least
one new verified duration- and identity-safe decoded media control, while all
previously working fixture controls must be preserved. The pre-existing
anime-only \`check_cross_provider_playback\` harness retains its independent
fixed Jujutsu Kaisen/Hell Mode contract. A multi-category provider's unresolved
fixtures remain explicit in proof reports; a generated, materialized patch is
not automatically counted as a playable provider.

Regression and hosted proof preflight both run
\`tests/brain_strict_fixture_category_test.py\`. Direct manual provider repairs
remain out of scope; Brain-owned orchestration and validation are the only
modified production-facing surfaces here.

The decoded probe projection must pass the verified fixture's expected duration to the media-control predicate. The standalone 24-minute anime default is **not** a film/TV duration policy. Other identity/media/short-preview checks remain unchanged.


## 2026-11-07 — Decoded-repair negative feedback and roadmap authority

- Brain-LLM `057d8d0`/`1f7096b` extends generic source-locality negative feedback to the **executed and rejected** `decoded_repair_no_new_fixture_control` outcome. This is a source-selection/learning correction, not a provider fix. The source unit is rotated only if execution and materialization were proved **and** sanitized baseline/candidate metrics and numeric reader fanout are unchanged.
- The numeric fanout projection includes announced player/variant counts, explored player requests and maximal playable height, excluding raw URLs, headers and media payloads. Increasing actual exploration prevents premature 'non-improving function' rotation; announced options alone are not decoded playback.
- Real 4KHDHub proof `42358985990` showed 16 announced players, 1 visited, 0 streams before and after a materialized regex edit; this was rejected as `decoded_repair_no_new_fixture_control`. Brain LLM CI on `1f7096b` and a fresh hosted proof using that Brain pin are separate necessary checks.
- The canonical execution/decision checklist, 17-item repair queue snapshot, blockers and model/transport/escalation criteria now live in [`BRAIN_REPAIR_ROADMAP.md`](BRAIN_REPAIR_ROADMAP.md). Check current census and SHA before treating any snapshot as live state. Security #2531 retirement workflow `42359913056` returned SUCCESS but actually logged `FIELD_CODEQL_STALE_2531_DEFERRED` because of source drift, not a verified alert dismissal.


## 2026-11-07 — Sandbox feedback projection must preserve causal fanout progress

The hosted sandbox `scripts/run_hosted_brain_repair_loop.py::verification_feedback`
correctly extracts the **last executed candidate row** from the evaluation,
but previously projected only playable/returned stream and identity/fixture
counters, omitting `variantCoverage`. Consequently, even though the executor
recorded the number of actual reader requests, Brain-LLM never received those
numbers as `previous_verification`; its locality rotation could treat real
reader traversal progress as an unchanged failure.

NiakVIO `80e328f` now carries four non-negative bounded integers for each
baseline/candidate: announced player count, announced variant count, actually
explored player requests and maximum playable height. It **does not** project
hostnames, reader URLs, tokens, headers or raw network bodies. Regression
`5402f16` asserts the before/after counts and proves sensitive values are
not copied. Workflow `06eaea5` includes the bridge and regression in the
hosted push paths; `tests/hosted_brain_repair_loop_test.py` and the matching
Brain-LLM `test_force_execution_feedback.py` are now both preflight checks.

This change only makes an independent negative experiment observable to the
next Brain inference. It does not make player fanout an acceptance criterion;
strict decoded, identity-safe terminal playback and no-regression remain
mandatory. Exact-new-source hosted proof, CI logs and artifacts are required
before any success statement. See `BRAIN_REPAIR_ROADMAP.md` for the live
checkpoint and decision gates.


## 2026-11-07 — Count genuinely new decoded controls, not changes in weak playable URLs

Strict Brain media improvement formerly required `old['streams_playable']==0` plus `new_controls>0`. A pre-existing playable-but-undecoded URL could therefore be made *genuinely decoded* by a model patch while the deterministic validator still rejected it because the weaker original playable count was nonzero. This was a harness/acceptance defect, not evidence that a provider fix should be hand-written.

NiakVIO `43f9e361` counts an accepted **candidate fixture improvement** when the candidate has *more identity-safe decoded media controls* than the baseline; it **does not** relax the existing guard rejecting any loss of decoded controls or regression in returned/playable stream counts. `tests/brain_strict_fixture_category_test.py` commit `06ea7688` checks playable-but-undecoded→decoded with unchanged URL/stream count; historical wrong fixture, wrong movie duration and missing decode controls continue to be rejected. A passing fixture unit test cannot prove real provider playback. See [roadmap](BRAIN_REPAIR_ROADMAP.md), run `42361530133` for real hosted proof, and the exact-SHA Core and non-regression gates.


## 2026-11-07 — Cross-repo business contract and current transport ownership

- The Brain preflight and its repair evaluator must use the **same actual manifest-category fixture contract**; `972b079` runs `NIAKVIO_REQUIRE_DECODE_PROOF=1` for both initial observation and recheck, and the deterministic evaluator still alone accepts real media. Using a movie provider with two generic 24-minute anime examples was invalid architecture, not proof of poor model quality.
- `fixture_summary` may project identity before stream decode, but `9fed39c` now requires exact **catalogue** TMDB, season, episode, label and expected duration. Forged fixture facts do not become trusted duration or decoded probes. Do not let the model or provider redefine its own acceptance oracle.
- The preflight `blocked` with zero playable media is routed to transport-differential evidence, not code synthesis (`fbca89a`); `provider_unreachable` alone does **not** establish an external WAF and must retain possible provider/runtime repair eligibility (`b5f86d`).
- Confirmed security triage from [audit](docs/NIAKVIO_BRAIN_METIER_SECURITE_QUALITE_AUDIT_2026-11-07.md): 377 high CodeQL open on NiakVIO at inventory, 376 non-current bundle snapshots, #2531 a maintained test-only incomplete URL denylist now strengthened to positive expected origin (`d5325feb`); not an authority to bulk delete cache-addressed providers. Brain-LLM CodeQL open **0** after stronger URL parsing, independent of unreachable Dependabot/secrets inventory. Publication and client media need their own exact-SHA proof.


### 2026-11-07 — Provenance des candidats et dette de replay

Le statut `CANDIDATE OK` peut seulement indiquer un run historique ; il ne garantit pas que son programme mutation exact existe encore et puisse être rejoué. Le nouveau module Brain `replay_inventory` confronte chaque candidate de la repairQueue au fichier de mutations archivé, au provider exact et à son SHA source, puis produit uniquement des statuts non autoritatifs : `missing_exact_replay_program`, `historical_program_needs_safe_rematerialization`, `source_matched_program_needs_live_replay`. Même le dernier statut exige une application/sandbox/décodage indépendant. Le workflow hosted archive ce constat avant l'inférence locale ; il ne reconstruit pas arbitrairement un patch manquant. Les deux anciens candidats référencés par `run 34309729426` n'ont pas de fichier exact dans le dépôt courant.


## 2026-11-07 — Contrat de mémoire Brain : génération vs exécution

Le registre Brain conserve deux natures de preuves qu'il ne faut plus confondre :

- **Tentative de génération** : `not_generated`, aucun fichier candidat exécutable ; `generationAttemptObserved=true`, `executionObserved=false`. Un échec répété à empreinte d'implémentation `strategyImplementationFingerprint` strictement identique bloque la même génération afin de ne pas boucler ; une ancienne tentative sans empreinte fiable ne doit pas épuiser un exécuteur nouveau.
- **Exécution effectivement éprouvée** : `rejected` après génération/retest, `exploration_progress_nonpublishable` ou `accepted` ; seule une observation réelle garde `executionObserved=true`. Les rejets identité/lecture restent bloquants même si la génération structurelle fonctionne.
- **Indisponibilité de profil** : `profile_unavailable` n'est pas une tentative exécutée. Les anciennes lignes contradictoires (`executionObserved=true` sans enfant) sont normalisées lors de la lecture de mémoire, de la synthèse Learning et de la fusion des phases.
- **Fusion de mémoire** : si un ancien enfant a été exécuté puis qu'une phase ne parvient plus à le générer, l'échec réellement exécuté conserve son autorité ; l'inverse n'autorise pas à inventer une exécution.

Responsables modifiés : `scripts/brain_repair_runtime.py`, `engine_v2/scripts/plan-repairs.mjs`, `engine_v2/scripts/learning-lab.mjs`, `scripts/run_brain_learning_queue.py`. Tests : `tests/brain_generation_attempt_memory_test.py`, `tests/brain_learning_queue_experiment_ledger_test.py`, `tests/brain_cross_phase_experiment_memory_test.py`. Ces tests ne prouvent ni la lecture réseau, ni la matérialisation publiée, ni la réparation autonome d'un provider.

L'oracle 4KHDHub en mémoire (`0/0 → 1/1` film/épisode sur HTML local) demeure **evidence-only**, jamais une autorisation de publication. Il faut toujours : plan Brain → candidat exact → bytes exécutés → retest réseau/identité/stream terminal → non-régression → publication/persistance vérifiées.


## 2026-11-07 — Learning mémoire multi-hubs : rétention bornée et équitable

- **Cause d'évolutivité constatée :** `engine_v2/config/brain-policy.json` plafonnait `learningLab.memoryMaxEntries` à **1000**, alors que `production.negativeExperimentMemory.maxEntries` autorise **16000**. Le dernier Learning avait exactement `memory=1000`. À grande échelle, le tri global par date aurait supprimé toute l'expérience de hubs peu actifs, en privilégiant les fournisseurs les plus souvent retestés. Cet état était un problème de réutilisation, pas une preuve de réparations.
- **Correctif générique :** le plafond Learning est aligné sur le plafond de production `16000`, toujours borné (1 à 20000), et `engine_v2/scripts/learning-lab.mjs` utilise `retainBoundedBrainExperiments` depuis `engine_v2/src/brain-negative-memory-retention.mjs`. L'algorithme choisit par round-robin jusqu'à 12 expériences par provider avant d'utiliser la capacité restante selon la pertinence globale ; aucune mutation ni autorité de playback.
- **Protection de la configuration :** `engine_v2/config/brain-self-evolution.json` empêche le mécanisme d'auto-ajustement de redescendre silencieusement sous 16000 entrées (plage 16000–20000). À réévaluer uniquement avec un benchmark de mémoire, stockage et coût.
- **Test de charge représentatif :** `engine_v2/tests/brain-negative-memory-retention.test.mjs` simule **800 providers, 12 expériences chacun**, plus 18000 observations d'un hub dominant. Il exige 16000 entrées exactement, 800 providers préservés et au moins 12 expériences par provider, résultat stable à la relecture ; il contrôle aussi les limites d'auto-évolution. Couverture branchée aux Workflow Gate, Fast Repair et Learning.
- **Limites de preuve :** ce test prouve la conservation de données de contrôle à l'échelle visée, **pas** la performance réelle des 800 providers, le bon décodage ni la vitesse CI sur 800 hubs. Mesurer coût CPU/GC, taille d'artefact, I/O et efficacité de replay sur un run réel avant de déclarer l'optimisation complète.


## 2026-11-07 — Learning cross-run : conserver la dernière exécution réelle

Le rapport `engine_v2/scripts/learning-lab.mjs` ne peut plus remplacer `lastOutcome=rejected`/`executionObserved=true` par `not_generated` ou `profile_unavailable` quand un run ultérieur ne produit aucun nouvel enfant du **même profil/fingerprint**. La fusion conserve alors les compteurs bornés et la dernière exécution réelle ; elle enregistre séparément `generationAttemptObserved=true` pour l'échec de génération ultérieur. Si le nouveau run exécute réellement un enfant, sa nouvelle décision (rejet/acceptation) est prise en compte.

L'oracle `engine_v2/tests/learning-lab-memory.test.mjs` couvre la conservation d'un rejet `required_category_playable_proof:anime` après `not_generated`, et le scénario inverse où un vrai rejet `required_category_playable_proof:movie` arrive après une ancienne génération infructueuse. Les scénarios restent des contrats de mémoire et de causalité, **pas** des validations de média terminal. Le même principe s'applique au `run_brain_learning_queue.py` et au pipeline Fast.


## 2026-11-07 — FORCE : recherche de nouveauté causale avant génération coûteuse

**Observation réelle de la boucle :** le run [Learning 42385368377](https://github.com/niakw/NiakVIO/actions/runs/42385368377) a consacré plusieurs tentatives Qwen 7B à `route_transition_graph_v25`, puis le validateur AST a rejeté ses copies de `v14/v15` dont seuls les budgets numériques changeaient. La validation a correctement refusé la publication ; le défaut de Brain était de recommencer des générations non nouvelles.

**Nouvelle architecture générique (Brain-only) :** `_novel_recovery_lego_menu` part du **vrai runtime installé** et indexe tous les AST des profils d'une même famille, pas seulement son parent. Il compile des assemblages bornés de Bloc existants (sources de recherche/direct/recipes, rôles terminaux, transitions internes et filtres) avec budgets fixes, compare les AST en ignorant les valeurs numériques et expose uniquement des programmes causalement distincts au modèle. Aucune URL, aucun domaine ni code spécifique à un provider n'est injecté.

Après un clone numérique et une correction du modèle également clonée, ou un timeout de correction, `_brain_lego_recovery_fallback` peut sélectionner une composition Brain distincte. Sa provenance est `typed-brain-causal-bloc-selection` et `priorOnlyUntilAppliedPlayback=true`. L'exécution reste gouvernée par les mêmes barrières : identifiant nouveau, garde du parent intacte, câblage sur trois surfaces, AST/syntaxe, tests de contrat, matérialisation, identité film/épisode, stream terminal lisible, non-régression et persistance. Si aucune composition nouvelle n'est trouvée, le pipeline **échoue fermé** : jamais de clonage volontaire ni de statut réparé artificiel.

**Régression représentative :** `tests/brain_architecture_force_materializer_test.py` inspecte les branches existantes du vrai `scripts/adaptive_runtime/runtime_repair.py`, dont les 24 versions `route_transition_graph_v1–v24`, vérifie six compositions non clonées et simule deux propositions Qwen rejetées. Aucun provider n'est modifié par le test. La CI est à lire au SHA exact avant qualification de ce nouvel algorithme ; une composition nouvelle ne démontre **aucune** amélioration média en soi.

### FORCE architecture: exact executable rebase and representative replay

A changed `main` can be provider-neutral and still invalidate generated Brain code. The FORCE promotion rebase guard now reads the **exact diff being promoted**, intersects its touched paths with the source-to-current drift, and rejects overlapping planner/runtime/executor changes. That case must requeue on the current SHA rather than attempt a stale `git apply`. Unrelated append-only observations can still be rebased, but never override provider/source/architecture conflict checks or executable-byte validation.

The automatically dispatched representative FORCE replay is **not equivalent** to an ordinary production experiment. If a newly promoted profile is in the installed causal candidate family, it takes precedence even if older base profile generations remain unexhausted. This early selection is available only to an explicit exploratory FORCE request, cannot select arbitrary profile names, cannot override a real executed-negative history, and cannot publish on a route or parsing witness alone. Without this, [run 42414140056](https://github.com/niakw/NiakVIO/actions/runs/42414140056) reached `allanime` but used `adaptive_runtime_recovery` instead of the promoted `terminal_transition_graph_v9`. The real negative report is retained as a test witness; regenerated code still needs materialization, exact bytes, episode identity and terminal media proof.

## 2026-11-10 — Representative reverse inputs across source topologies

A reusable failure-family strategy is not equivalent to one representative
provider: verify independent current-source network witnesses for HTML
catalogue/download, JSON/GraphQL API, player/embed and blocked transport.
Keep TMDB API calls out of provider-source response topology classifications;
HTTP challenges cannot certify the origin's content. Brain family selection
can preserve same causal mechanism SHA while scheduling additional topology
witnesses; the six-source read-only reverse workflow records independent
exact source SHA and sanitized real-network response shapes. No source
observation, model candidate, HTML marker, HTTP 200 or returned URL promotes a
provider: promotion still requires Brain-produced compile→apply→rematerialize→
independent terminal decoded media/episode/subtitles→non-regression and
persisted experience on executed bytes. No manual provider-specific patches.

### Brain strict fixture type ownership: canonical content vs client aliases

For provider-specific decoded repair gates, use the published manifest's
non-empty `canonicalSupportedTypes` when present, otherwise declared
`supportedTypes`; these are *different* notions. Nuvio may route an anime
series through `tv`, but this does not qualify a second general-TV content
catalogue. Immutable title/episode fixtures are selected per **canonical
semantic** category and validated against exact executed tests; no
type widening, synthetic S00 remapping, unverified URLs or alias-success
promotion. `scripts/provider_semantics.cjs` uses this contract already;
Brain's `strict_repair_fixture_contract` and reverse diagnostics must match.

### 2026-11-10 — Source bytes into the actual Deep Brain planner

The Deep adapter must call `update_plans(registry, health, "deep", stage=stage)` with its exact staged current provider bundle directory. The planner's bounded `structuralRepairEvidence` requires the current source hash and is diagnostic-only. A synthetic direct planner test cannot substitute for this Deep stage-to-planner link. Selecting a structural Bloc is not proof of repair; materialization, media decoding, episode/subtitle identity, safe replay and non-regression retain exclusive acceptance authority.

### 2026-11-10 — Canonical/adaptive Brain planner parity requirement

`run_adaptive_deep_repair.py` imports `scripts/adaptive_runtime/brain_repair_runtime.py` through the adaptive-first import order. Any canonical `brain_repair_runtime.update_plans` diagnostic input (including `stage` and its bounded `structuralRepairEvidence`) must be explicitly forwarded by this adaptive overlay into the *same* batch `items[].candidate` before the Node planner. The overlay may split/batch/defer transport errors but cannot silently drop evidence or change source authority. The integration test must invoke the adaptive planner function, not mock away its signature; blocked upstream responses remain negative controls. Terminal media decoding/identity/non-regression remain mandatory for repair acceptance.

### 2026-11-10 — Source-applicable post-exhaustion Bloc selection

A profile named in the post-exhaustion family catalogue does not imply it can rewrite current provider bytes. For the exact HTML CSS-class token Bloc, only the bounded, freshly computed `candidate.structuralRepairEvidence` from the staged source SHA may authorize selection. When absent, skip this executor and consider other strategies, not a fake `probe-targeted-repair` plan that runtime filters to zero candidates. Keep historical memory separate from current applicability. This is **selection validity**, not publication authority or a relaxation of identity/media requirements.

### 2026-11-10 — Post-exhaustion selection / test oracle parity

Do not restore unconditional `html_class_token_exact_v1` in the planner to satisfy a synthetic fixture. A current source-bound `structuralRepairEvidence` signal is necessary even after exhaustive failed strategies, and a missing source signature must instead select another causal strategy or declare Learning debt. The old tests `brain_llm_advisor_execution_test.py` and `brain_generation_attempt_memory_test.py` were incompatible with this newly required gate. Their positive cases now derive evidence from real retained provider-renderer bytes with the canonical analyzer; negative cases omit evidence and expect a different executor. No fixture proves media playback; generation, compilation, execution, decoded identity and non-regression must still pass independently.

### Availability / Brain fixture category authority — 2026-11-10

Explicit `canonicalSupportedTypes` from current provider manifest (and explicitly trusted independently live source variants) is stronger than provider description wording and Nuvio launch `supportedTypes`. Anime-only `anime,tv` transport aliases do NOT justify testing generic TV titles, even when a description says "TV episodes" or "séries". `scripts/provider_semantics.cjs::inferSupportedTypes` must select the exact canonical categories before `health_check.mjs` builds the rotated availability/deep fixtures. When no current canonical data exists, only then may the conservative description heuristic apply. The availability workflow runs a current-manifest 19-row canonical contract before probing. Neither a corrected fixture nor a single no-request result gives terminal playable-media or title/season/episode/subtitle identity proof; those checks remain mandatory for Brain repair and promotion.

### 2026-11-10 — Bounded causal attempt evidence across Deep → portfolio

Each Deep run's `repair-report.json.rounds[].attempts/rejected/exploration_progress` must reach the persisted portfolio status as a bounded `brain.attemptDiagnostics` array, including provider, round, phase, selected profile, status and *reason code* only. There must be no raw error messages (which may contain network URLs/headers), source text, patch bytes, request parameters or private context. This closes the diagnostic gap in which two different 0-accepted runs (no profile generated vs generated child rejected for playable proof) looked identical at the portfolio boundary. The trace is **evidence only**, never proof authority or permission to publish/override provider scripts.

### Availability-only second-title causal differential (2026-11-10)

The scheduled, diagnostic-only availability probe may spend one additional same-canonical-category real TMDB title ONLY after a first `no_provider_request_observed` without runtime error. This narrows "title-specific absence" vs "generic pre-network/Core gate" before Brain chooses provider network strategy. The retry does not widen `canonicalSupportedTypes`, does not alter Deep/Repair fixtures, does not grant playable-media authority and cannot promote published providers.

### Safe exact staged SHA lineage for Brain attempts (2026-11-10)

Deep records `parent_sha256` and `repair_sha256` on each generated attempt. Production Fast's `sanitized_brain_attempts` must preserve only valid full 64-hex values as `parentSha256` and `repairSha256` beside bounded profile/phase/status/reason; it must never upload raw unaccepted candidate JS. These IDs identify precisely which generated bytes were tested, do not prove playable media or permit publication, and are suitable for duplicate-attempt/negative-memory analysis.


### Runtime verification of zero-request ownership in the 6-topology reverse lab
`brain-multi-topology-reverse.yml` invokes the existing exact-staged-byte
`audit_brain_harness_differential.py` immediately after strict media-type
preflight. If and only if Deep's worker produced zero provider-origin requests
and the production-like Nuvio path *on the same compiled provider digest and
fixture* performs an owned request, label the case harness differential
(infrastructure). Otherwise keep ownership unproven; absence of network is
not a provider parse defect. Safe artifacts record categories, counts, SHA and
test invocation diagnostics without credentials or raw response bodies.
Preserve all six distinct provider families, never mark those probes as media
identity, provider repair, or production publication.


### Pinned cross-repository live Qwen replay with authenticated TMDB preflight
NiakVIO owns the TMDB secret context required to hydrate exact film/TV/anime
fixtures in its native runtime; the Brain repository's unauthenticated runner
cannot be assumed equivalent when Deep issues zero provider requests. A
least-privileged NiakVIO caller now executes the SHA-pinned Brain reusable
workflow, passing only TMDB metadata secrets while checking both exact
checkout refs. Neither repository uploads credentials, response bodies or raw
model patch input. A missing credential is an infrastructure error, not a
provider zero-request status. Publication remains disabled; even a model edit
must pass canonical source apply, materialized bytes, per-fixture baseline →
candidate → confirmation Deep with playable correct media identity, then
independent production acceptance.

### 2026-11-16 — Causal owner lanes serialize per lane, not globally

The causal execution plan assigns exactly one owner lane to each provider and rejects conflicting ownership before dispatch. Operational serialization must therefore protect a lane from duplicate in-flight work without turning an unrelated provider cohort into a global mutex. In particular, a targeted `DOMAIN_REFRESH` cohort may run beside a disjoint `FAST_REPAIR` cohort; a provider that actually needs fresh domain authority remains exclusively owned by Domain Refresh and cannot simultaneously enter Fast Repair. This changes orchestration throughput only: provider mutation, exact-byte materialization, playable-media/identity proof, non-regression and publication authority remain fail-closed.

### 2026-11-16 — Static knowledge scope is the Global+France runtime-visible union

Canonical `automation/provider-v3-static-knowledge.json` is keyed by the current Global+France projection union after onboarding-pending identities are removed. Consumers of that knowledge use `projection_runtime_visible_provider_ids/count`, not the legacy Global-only `runtime_visible_provider_ids/count`. Executable byte authority is deliberately narrower: `provider-v3-materialization.json` contains only the active Global+France union and uses `projection_active_provider_ids/count`. Global-only helpers remain valid only for workflows whose declared contract is the root Global manifest.

### 2026-11-16 — Exhausted Fast Repair handoff is Brain architecture debt

Fast Repair's explicit `provider-repair-learn-handoff-v1.json` row `owner=LEARN,status=pending,reason=brain-strategy-exhausted` is an architecture-debt authority alongside bounded negative experiment memory. Learning may promote only rows that still intersect the current census Repair set and current staged/provider evidence; ordinary `brain-unresolved`, completed, stale or non-current handoff rows must not be treated as exhausted. This authority is used to generate provider-local strategy blueprints after the existing strategy family is exhausted. It is not publication authority: generated edits still require compilation, exact-byte materialization, replay, playable media/identity proof and non-regression before promotion.

### 2026-11-16 — Provider-owned Bloc identity requirements are mode-specific

Provider-owned executable Blocs must satisfy the same identity input semantics as the ProviderBase runtime. A `catalog_search` plan consumes hydrated `title+mediaType`; `tmdb_direct` consumes direct `tmdbId+mediaType` without requiring a second metadata-preflight flag, while the existing minimum `external_id` contract consumes `tmdbId+mediaType` after its declared preflight. A generic tmdbId requirement must not reject catalogue-search Blocs after Core has performed the declared TMDB preflight. This predicate grants execution-plan authority only; it does not create route proof, media identity proof, playback proof or activation authority.

### 2026-11-16 — Projection publication snapshots identity authority before replacing bytes

Targeted projection reconciliation is a transaction over content-addressed provider bytes plus manifest/catalog, materialization and provenance. The canonical active Global+France identity set must be resolved while the pre-transaction disk projection still points to existing bytes, then held immutable for the transaction. Provider files may be replaced/unlinked while the new projection exists only in memory, but no scope/audit helper may re-read the stale disk manifest during that interval. Only after every requested provider reaches its minimized fixed point are the projection authorities written and later committed atomically.

### 2026-11-16 — Runtime-visible static authority is recovered from exact managed CONFIG bytes

Static Brain knowledge is the canonical Global+France **runtime-visible** union: active providers plus retained disabled providers, excluding onboarding-pending identities. When a durable static row is missing, NiakVIO may reconstruct that row only from the provider's current NiakVIO-owned managed CONFIG Bloc; this path performs no HTTP and executes no provider/upstream JavaScript. France-only identities remain catalog/projection-owned and are never inserted into the Global manifest. Executable materialization stays active-only. Projection publication must reconcile this static authority before its union audit and commit the resulting static knowledge in the same atomic transaction as the exact provider bytes and ledgers.

## 2026-11-19 — 600–1000+ provider execution model: family frontier before fan-out

Large-catalogue Repair is **breadth-first by causal family**, not provider-first. A current `provider-repair-batch-plan` defines causal/capability families. Until a transferable family skill is trusted, each Repair wave schedules one evidence-strong oracle for that family and leaves siblings pending. This prevents a 50-provider family from consuming 50 equivalent experiments before the Brain has learned whether the hypothesis is useful.

The provider-owned family key is intentionally narrower than runtime family membership: `repair scope + capability strategy + runtime/protocol family + causal issue signature + evidence-depth signature`. A timeout, a lookup-level zero-result and a chain-level terminal zero-result therefore remain separate oracles even when they all use the same runtime renderer. Harness/client families remain partitioned by transport signature instead. The batch plan owns this identity; execution plans must preserve its structured signatures rather than reconstructing a looser copy.

A family becomes eligible for fan-out only through the existing learned-skill transfer policy: validated skill evidence, trusted maturity, the configured confidence threshold and distinct-provider threshold. Fan-out grants no acceptance or publication authority. Every sibling still runs the normal sandbox, exact current-byte retest, content/episode identity, terminal media/playback and non-regression gates. Same-provider positive-program memory remains provider-local and cannot authorize peer transfer.

Unvisited siblings are not failures. Fast Repair publishes a separate sanitized `learningHandoffProviders` set containing only actually executed unresolved causal debt that belongs to Learning. `brainRemainingProviders` remains scheduling state and must not be promoted to Learning ownership when the family frontier deliberately deferred a sibling.

The scheduler fails open when the family plan is stale relative to the current census: it executes ordinary provider work rather than grouping providers under obsolete causal authority. Advisor experiment rotation may pin the current provider within its family so A/B/C causal attribution survives across waves.

A deterministic synthetic contract covers 1000 providers arranged as 20 families of 50: without trusted family skills, the first frontier is 20 providers; when one family strategy becomes trusted, that 50-provider family fans out while the other 19 families contribute one oracle each. This proves scheduler cardinality only; it does not substitute for native/playback validation.

The next horizontal-scaling boundary is worker isolation. `run_provider_brain_repair.py` already has deterministic shard selection and Learning already computes causal family waves, but shared Brain memory, accepted-program persistence and publication are serialized authorities. Future parallel workers must consume one immutable source/memory snapshot and emit provider-local/sanitized evidence; a deterministic barrier/reducer alone may merge memory, materialize accepted programs and publish. Direct concurrent writes to `brain-repair-memory.json`, `provider-overrides.json`, manifests or current provider bytes are forbidden.


## Contrat FORCE source-family reader-matrix-v2 (2026-11-24)

Le contrat précédent de génération de Python libre et l'interprétation epsN = épisode N sont supersédés pour le blueprint actif. Le modèle fournit un objet borné (slotPrefix, declarations, matrixAxis, slotOrder, valuePrefix), le Brain possède les chemins, les trois opérations, le code compilé et le test. La matrice lecteur × épisode est l'hypothèse issue de la référence indépendante ; le test distingue les deux axes et conserve les trous. Le raccordement est dans le classificateur read-only de réponse source, pas dans une fonction de lecture de fichier provider JS. La sortie publique reste un compteur de forme et quatre autorités fausses. Le compteur doit encore être propagé et attesté dans les observations historiques ; ni le compilateur ni son test ne prouvent une URL média, un épisode correct ou un décodage natif. La validation du vrai site, la génération de candidat et la qualification native restent des étapes séparées.

## 2026-11-30 — Role-attributed network evidence survives Deep → durable Brain → Learning
The network worker already emits bounded provider callsite **function names**, never raw stacks. Deep now consumes those ephemeral names only to classify two fixed Brain roles: `player_response_continuation` and `external_script_bootstrap`. Cross-phase evidence contains only bounded request counts, HTTP status buckets and response-kind enums for those roles. Arbitrary function names and all network values remain non-persistable.

For every actually executed accepted/rejected/nonpublishable-progress event, `brain_repair_runtime.persist_execution_frontier` re-sanitizes `network_execution` and `network_execution_delta` before writing `brain-repair-memory.json`. It also computes `causalExerciseObserved` from the strategy's registered execution boundary; `player_response_continuation_v1` requires at least one role-attributed continuation request and `external_player_script_request_bootstrap_v1` requires at least one role-attributed external-script bootstrap request. A generated child that ran but never exercised its intended mechanism is diagnostic/inconclusive evidence, not a transferable negative.

The Node Learning sanitizer preserves the same fixed fields with the same bounds. Thus Repair/Force failure memory can distinguish “executor ran and its own request failed” from “generic provider traversal produced the HTTP error”, without retaining private request material or granting playback/publication authority.
Exact-FORCE diagnostic backfill follows the same ownership rule: `sourceProfile` identifies the implementation whose missing telemetry may be replayed; the handoff `profile` is only a next-strategy recommendation. The replay uses a temporary Learning-memory view with the exact negative fingerprint masked, restores staged provider bytes afterward, and may update telemetry on the existing experiment row only when provider/profile/fingerprint/observation identity match. It never increments experiment counters or grants mutation/publication authority.


The Repair→Learning bridge remains narrow: Learning never bulk-merges production Repair memory. Once `exact_force_learning_followups` has independently admitted a same-parent FORCE frontier, it may seed one sanitized Repair experiment identified by provider, `sourceProfile`, parent artifact digest and source Repair run ID. The seed preserves the historical counters/verdict, adds no mutation authority, and is idempotent by the full experiment key. Diagnostic result extraction is likewise keyed to the replayed source profile rather than the recommended successor profile.

## 2026-11-30 — Complétude d'un backfill réseau par rôle causal
Le pont exact Repair → Learning ne considère pas un ancien agrégat réseau générique comme une preuve que le Bloc ciblé a réellement été exercé. Une expérience diagnostique est complète seulement si son résumé et son delta sont sanitizés et si le contrat d'exécution du profil permet de calculer `causalExerciseObserved` en booléen. Pour la continuation du lecteur, cette décision repose sur `playerContinuationRequestCount`, pas sur le nombre global de requêtes provider. Le backfill enrichit uniquement la ligne historique exacte et conserve ses compteurs, son verdict et ses timestamps. `false` est une information causale durable : Architecture doit alors chercher la capacité qui empêche le Bloc d'être exercé, et non inventer une variante numérique du même mécanisme. `true` autorise seulement le diagnostic de l'étape suivante ; ni l'un ni l'autre ne constitue une preuve de lecture ou une autorité de publication.

## 2026-11-30 — Classe causale du replay exact
Un replay diagnostique d'un `sourceProfile` admis par un FORCE exact-parent utilise la classe causale du handoff FORCE lorsque ce handoff concerne exactement le profil rejoué. La ligne négative Repair reste immuable et peut conserver une classe historique plus superficielle. Cette séparation évite de rejouer un Bloc de media extraction dans une famille planner `search_gap` obsolète, sans transformer le handoff en preuve ni en autorité de mutation. En cas de profil source différent ou de handoff absent, la classe historique reste le fallback fail-closed.

## 2026-11-30 — Autorité du successeur FORCE conditionnée à l'exercice du Bloc source
Un handoff FORCE exact-parent n'autorise son profil successeur que si la ligne d'expérience exacte du `sourceProfile` porte une télémétrie de rôle suffisante et que `strategy_causal_exercise_observed` vaut `true`. `false` ou inconnu invalide uniquement la préférence successeur issue de ce handoff ; la classe causale raffinée est conservée afin que le planner choisisse une autre capacité installée. Cette règle empêche un simple trafic provider global ou un `executionObserved=true` de faire croire qu'une continuation, un bootstrap de script ou un contrat de requête a réellement été exercé.

## 2026-11-30 — Trace causale interne non-réseau des Blocs
Lorsqu'un Bloc est invoqué mais ne produit aucune requête réseau attribuable, les agrégats réseau seuls ne permettent pas de distinguer un input vide, un parseur sans résultat ou un garde qui élimine les candidats avant exécution. Le worker expose donc un canal interne `__nuvioBrainCausalEvent` strictement diagnostique. Il n'accepte qu'une liste fermée d'événements, vérifie que la pile du fichier provider contient la fonction propriétaire attendue, borne chaque compteur et ne persiste jamais la pile. Pour `player_response_continuation_v1`, les compteurs couvrent invocation, documents vus, rows extraites, rejet d'origine, doublons fingerprint/URL et rows exécutées. La projection Health, Deep, Repair et Learning ne transporte que ces nombres ; aucune valeur réseau ou privée et aucune autorité de preuve/publication n'est ajoutée. Ce canal sert à choisir le prochain niveau de correction du Brain, jamais à accepter un provider.

## 2026-11-30 — Attribution pré-réseau du bootstrap externe de continuation
Quand une continuation est invoquée mais reçoit zéro document, le diagnostic ne doit pas sauter directement vers un nouveau profil. Le Bloc `player_response_continuation_v1` possède une copie diagnostique, comportementalement équivalente, du bootstrap de scripts externes afin de compter les étapes de production de documents avant la première requête de continuation. Les événements sont une enum fermée et bornée ; le worker exige le propriétaire `continuationExternalPlayerScriptBootstrap` dans la pile du fichier provider puis détruit la pile. Deep/Repair/Learning ne conservent que les compteurs. Cette instrumentation appartient au fingerprint de la continuation uniquement ; `external_player_script_request_bootstrap_v1` reste historiquement stable. Ces compteurs n’accordent jamais d’autorité de lecture ou de publication.

## 2026-11-30 — Alias/minified member-client request compiler
`bootstrapRows()` now treats bounded `<identifier>.get(...)` and `<identifier>.post(...)` calls as candidate request syntax so minified or `axios.create()`-style receivers do not depend on the literal variable name `axios`. This remains a static compiler, not a JS evaluator: `add()` still requires a statically resolved same-origin URL, the media-intent allow predicate and sensitive-action deny predicate; POST payloads must compile through the existing static body serializer. Because the helper is shared by scripted-request profiles, its implementation fingerprint legitimately refreshes those profiles together, while unrelated profiles stay stable.

## 2026-11-30 — Diagnostic de compilation statique des requêtes continuation
Quand des scripts externes sont récupérés et acceptés mais que `bootstrapRows()` ne produit aucune row, `player_response_continuation_v1` exécute en parallèle un classifieur diagnostique sans effet sur la mutation. Il compte uniquement des événements bornés : familles d'appels HTTP reconnues (fetch/member/ajax/xhr), échec de résolution statique URL, échec de sérialisation body, rejet par le filtre media-intent et candidat statique admissible. Aucune URL, valeur de body, host, token ou stack n'est persisté. Le vrai `bootstrapRows()` reste inchangé et conserve seul l'autorité d'exécution ; ces compteurs servent uniquement à choisir le prochain niveau de correction du Brain.

## 2026-11-30 — Diagnostic de la forme des URL non compilables
Le diagnostic de continuation sépare désormais un échec `jsStaticUrl` en causes bornées et sans valeur persistée : valeur d'expression non résolue, adresse refusée par les garde-fous, ou origine différente. Pour les seules valeurs non résolues, il classe la forme syntaxique dans une enum fermée : `identifier`, `member`, `template`, `concat`, `call`, `conditional`, `other`. Le vrai compilateur `bootstrapRows()` et `staticExpr()` restent inchangés ; ces compteurs n'autorisent ni mutation provider, ni preuve de lecture, ni publication.

## 2026-11-30 — Collecteur statique des déclarateurs minifiés
Le replay causal Shuttletv 257 a isolé les rejets `jsStaticUrl` : 38 valeurs URL non résolues, dont 34 expressions sont des identifiants simples et 4 des accès membre. Le compilateur partagé ne savait enregistrer que le premier déclarateur suivant `var/let/const`; les bundles minifiés de forme `const client={...}, route="/api/...";` perdaient donc `route` avant même `jsStaticUrl`. Le collecteur `jsStaticDeclarationRows()` découpe désormais au maximum 128 déclarations / 256 déclarateurs sur les virgules de niveau zéro, en respectant chaînes, parenthèses, objets et tableaux. Chaque RHS reste évaluée uniquement par `staticExpr()`; aucune exécution JavaScript ou résolution dynamique n'est ajoutée. Les filtres same-origin, media-intent, actions sensibles et sérialisation body restent inchangés.

## 2026-11-30 — Provenance bornée des identifiants URL non résolus
Lorsqu'une expression URL est un identifiant simple que `jsStaticUrl()` ne peut pas résoudre, la continuation ne doit plus confondre toutes les causes. Le diagnostic-only `continuationIdentifierBinding()` classe sans persister le nom ni sa valeur : identifiant déjà collecté mais RHS non évaluable, déclaration syntaxiquement visible mais manquée par le collecteur, ou aucune déclaration statique visible. Pour le cas collecté/non évaluable, seule la forme de la RHS est persistée dans une enum fermée (`identifier/member/template/concat/call/conditional/other`). Le vrai `jsStaticVars/staticExpr/bootstrapRows` reste inchangé. Ces compteurs n'accordent aucune autorité de mutation provider, lecture ou publication.

## 2026-11-30 — Bounded static conditional URL branch compilation
When request-call URL expressions reference a collected identifier whose RHS is a ternary that cannot itself be evaluated, the scripted-request compiler may compile at most two statically resolvable branch values. It does **not** evaluate the condition, execute page JavaScript, or persist branch values. Every resulting URL must independently pass the existing same-origin/address checks and the request row must pass sensitive-action/media-intent, method/body and global row bounds before execution. The capability is Brain-side and reusable across scripted-request families; it grants no playback/publication authority by itself.

## 2026-11-30 — Alignement du filtre d'intention avec les chemins player canoniques
Le compilateur statique de requêtes reconnaissait déjà les routes `api/ajax/source/stream/player/...`, tandis que les autres couches NiakVIO classent depuis longtemps les segments `watch/embed/play` comme chemins player. Cette divergence faisait rejeter avant exécution des requêtes same-origin pourtant issues du player. `bootstrapMediaIntent()` accepte désormais `watch`, `embed` et `play` uniquement comme segments bornés de chemin via `bootstrapPlayerPathIntent()`, après le deny-list sensible. Des faux positifs de sous-chaîne comme `/display` restent rejetés et une route sensible telle que `/account/watch/...` reste bloquée. Les garde-fous same-origin, méthodes GET/POST, body statique, actions sensibles et limites de requêtes restent inchangés.

## 2026-11-30 — Intent player-path : diagnostic avant mutation
L'expérience qui ajoutait directement `watch/embed/play` à `bootstrapMediaIntent()` est supersédée avant qualification produit : le CORE source-pinné est resté anormalement longtemps dans la batterie d'architecture après le correctif de syntaxe, alors que les gates verts comparables terminent en ~10–18 minutes. Surtout, aucun replay réel n'avait encore démontré que les 32 rejets d'intention Shuttletv appartenaient à ces segments. Le compilateur partagé revient donc à son filtre précédent. Seul `player_response_continuation_v1` classe désormais, sans exécution supplémentaire ni valeur persistée, les rejets d'intention en `sensitive`, `player_path` ou `other`. Une mutation du filtre ne redevient admissible que si un replay source-pinné prouve que `player_path` est une frontière réelle et sûre.

## 2026-11-30 — Évolution d'une primitive Repair existante depuis une preuve FORCE exacte
Le Brain ne doit pas créer un profil numérique supplémentaire lorsqu'un profil installé a réellement été exécuté et qu'un sous-goulot causal interne est démontré. Pour `player_response_continuation_v1`, une exécution Repair source-pinnée peut autoriser le contrat `bounded-player-path-intent-v1` uniquement si la dernière observation Repair du provider atteint le stage player, accepte du JavaScript provider-owned, n'a encore admis aucune row statique, et si les rejets d'intention sont dominés à au moins deux tiers par les segments bornés `watch/embed/play`, sans rejet sensible. Cette preuve autorise seulement l'évolution de la primitive Brain partagée; elle n'accorde aucune autorité de lecture, de publication ou de mutation provider.

Le matérialiseur FORCE compile ce blueprint de façon déterministe en trois edits maximum sur deux surfaces allowlistées : le générateur runtime partagé et son test de continuation. La deny-list des actions sensibles reste évaluée avant l'admission player-path; la compilation statique, same-origin, méthodes/body, déduplication, limites de rows, redirections manuelles, identité et validation terminale/native restent inchangées. Le garde de promotion exige les digests matérialisés exacts et refuse tout chemin supplémentaire. Une primitive déjà installée ferme cette dette jusqu'à une nouvelle observation Repair, afin d'éviter les réapplications et les variantes numériques inutiles.

## 2026-11-30 — FORCE exact : refus de substitution et fraîcheur par primitive
Un `forcePreferredRequested` est une expérience exacte, jamais un simple ordre de préférence. Si le planner conserve le nom demandé mais renvoie `forcePreferredSelected=false`, ou sélectionne un autre `postExhaustionStrategyProfile`, le runtime Repair ne génère désormais aucun enfant : le refus reste une preuve de planification et part en Learning, mais aucun substitut n'est exécuté sous la provenance du FORCE demandé.

La fraîcheur d'une évolution in-place est également évaluée par **provider + primitive**, et non par provider seul. Une exécution plus récente d'un autre profil ne peut plus effacer une preuve exacte `player_response_continuation_v1`; en revanche une observation plus récente de cette même primitive supersède bien l'ancienne et doit satisfaire de nouveau tous les compteurs causaux. Cela empêche les expériences voisines d'empoisonner la dette Architecture tout en conservant la règle fail-closed sur la primitive réellement visée.

## 2026-11-30 — Continuation external-row outcome attribution
After `bounded-player-path-intent-v1` admits previously rejected same-origin player-path rows, the next causal boundary is the response of those exact rows. `player_response_continuation_v1` therefore uses a continuation-local bootstrap executor with the same request semantics as the existing shared executor and emits only bounded counters: 2xx/3xx/4xx/5xx/other, network-error, and for 3xx only same-origin/cross-origin/invalid redirect class. No URL, Location value, header, body, token, cookie or stack is persisted. The shared executor and every non-continuation strategy remain byte/behavior stable; the new diagnostics belong only to the continuation strategy fingerprint and grant no proof/publication authority.

## 2026-11-30 — Continuation : exercice interne séparé de l'autorité du successeur

Une stratégie `player_response_continuation_v1` peut maintenant démontrer un exercice causal réel avant d'émettre elle-même une requête de continuation. L'exécution d'au moins une row externe bornée et role-attributed prouve que le Bloc a franchi son parseur et son ordonnanceur de requêtes ; elle doit donc être conservée comme `causalExerciseObserved=true`. Cela ne suffit toutefois pas à autoriser le Bloc successeur : le handoff suivant reste verrouillé tant qu'une vraie `playerContinuationRequestCount > 0` n'est pas observée.

Cette séparation empêche deux erreurs opposées : qualifier à tort un Bloc exercé comme inconclusif, puis tourner vers des profils sans rapport ; ou, inversement, prendre une simple row externe pour une preuve suffisante du contrat de continuation. Un exact FORCE dont le Bloc source est exercé mais le successeur non autorisé tient désormais le front interne et ne lance pas une nouvelle stratégie voisine pendant cette phase Learning.

Pour les rows externes qui échouent, la télémétrie reste diagnostique et bornée : code 4xx parmi 401/403/404/405/409/422/429/autre, GET/POST, classe de body none/json/form/raw/autre et présence/absence d'un cookie déjà acquis. Aucune URL, valeur de body, cookie, header ou token n'est persistée.

## 2026-12-01 — ProviderBase V36 : identité source épisodique après hop exact
Une lecture native peut être correcte tout en restant non certifiable si l'identité source n'atteint pas le validator. ProviderBase V36 n'invente aucune identité depuis la requête TMDB : il attache `provider-source-coordinate-v1` uniquement aux streams issus de `_spv22ResolveEpisodeHop()`, après un lien épisode same-origin portant exactement la saison/épisode demandés et seulement si un titre réellement observé dans la page/URL provider correspond exactement à un alias attendu. Sans titre source exact, les streams restent lisibles mais sans autorité d'identité.

Le worker accepte cette provenance seulement quand les bytes contiennent simultanément `NIAKVIO_PROVIDER_BASE_OWNED_V3` et `NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36`; l'autorité Mugiwara historique reste séparément supportée. Cette preuve provider ne remplace jamais la preuve native : la validation produit doit associer, sur le même SHA candidat, identité source exacte côté provider et décodage/segment réel côté client officiel.

## 2026-12-01 — DLE anime family: season-aware catalogue identity reaches terminal streams
The DLE episodic family (`search.php -> local news id -> manga_episodes_api.php -> player`) already observes independent provider-owned catalogue evidence before media extraction. The shared runtime now treats a visible `Saison/Season N` suffix as a bounded coordinate rather than title noise: a row carrying another explicit season is rejected before the episode API, while the requested season receives a deterministic score boost. After the exact episode key is selected from the provider JSON, the runtime may attach `provider-source-coordinate-v1` only when the visible provider title, with **the requested season suffix removed**, exactly equals one of the expected aliases. The retained `niakvioIdentitySourceTitle` is the provider-derived base title, never a request/TMDB label copied as source proof.

This mechanism is shared by the DLE family and does not authorize provider publication by itself. Streams still pass the worker allowlist (V3+V36 marker), content identity validator, terminal media checks and official-client decode. A mismatching season/title remains readable only without identity authority or fails before the family API when the catalogue exposes a conflicting season.

## 2026-12-01 — Jointure d'identité provider et lecture native sur les mêmes bytes
Les clients officiels Nuvio convertissent le résultat JavaScript vers leurs modèles natifs et ne transportent pas les champs privés `niakvioIdentity*`. Un verdict natif ne doit donc pas déclarer `identityUnknown` uniquement parce que ces champs disparaissent lors du mapping du DTO, ni modifier le modèle client de production pour y tunneliser de la télémétrie NiakVIO.

Pour un replay natif ciblé provider+fixture, NiakVIO produit désormais un sidecar test-only depuis les **mêmes bytes provider** : le worker sandbox courant exécute le bundle actif, applique le sanitizer d'identité existant, puis persiste uniquement le SHA-256 du bundle, le SHA-256 de chaque URL de stream et le verdict d'identité `match/unknown/contradiction` avec une raison bornée. Aucun URL, host, header, cookie ou body n'est conservé. En parallèle, l'instrumentation du client officiel émet uniquement le SHA-256 du code réellement installé par le PluginManager et le SHA-256 de l'URL de chaque row native.

Le gate joint alors provider + fixture + SHA NiakVIO + SHA bundle + SHA stream. Il exige sur le même stream : identité provider `match`, bytes PluginManager identiques, player officiel production réellement joué avec format vidéo décodé, puis preuve transport HLS distincte. Un mismatch de bundle/stream, une identité unknown/contradiction ou un transport terminal non vérifié ferme le gate. Le sidecar n'a jamais d'autorité de playback/publication seul ; le player natif n'a jamais d'autorité d'identité provider seul.

## 2026-12-01 — Front 404 continuation : topologie sanitizée avant mutation

Quand `player_response_continuation_v1` a réellement extrait et exécuté des rows mais que celles-ci échouent toutes en HTTP 404, le Brain ne doit pas conclure automatiquement à un défaut d'authentification, de méthode ou de session. Le diagnostic continuation classe désormais uniquement la **forme** du pathname 404 : route player racine nue, suffixe numérique, suffixe opaque/id-like, suffixe slug, suffixe multi-segment, player imbriqué ou autre. Un second axe compte seulement query présente/absente. Ces classes sont mutuellement exclusives et doivent totaliser les 404 exécutés.

Aucun host, pathname, query, identifiant, cookie, body ou token n'est persisté. Cette télémétrie reste sans autorité de lecture/publication. Elle sert à choisir le prochain niveau causal : une majorité de routes player racine nues suggère une perte de suffixe dynamique; des suffixes complets mais 404 orientent plutôt vers une branche statique erronée ou un contrat de route obsolète. Toute mutation de `staticExpr/jsStaticUrlCandidates` reste interdite jusqu'à ce verdict source-pinné.

## 2026-12-01 — FORCE representative : autorité du parent courant des manifests

Un FORCE source-pinné n'est current-byte que si les bytes provider réellement utilisés comme parent correspondent au provider actuellement projeté par les manifests du même checkout. Le garde représentatif résout donc le provider dans les quatre manifests de production, exige que toutes les occurrences convergent vers un seul fichier, calcule son SHA-256 puis le compare au `parentSha256` de l'attempt `generated` pour le provider et le profil exacts. L'absence de parent généré, plusieurs digests, une divergence de manifests, un fichier manquant ou un digest différent ferment le gate.

Cette règle est distincte du SHA Git du workflow : le bon commit et le bon profil ne suffisent pas si un rapport Repair réutilise des bytes provider rematérialisés/supersédés. Un résultat historique reste exploitable comme expérience négative, mais ne peut pas autoriser la prochaine mutation ou une conclusion produit sur les bytes courants.

## 2026-12-01 — FORCE inter-version : attestation historique ≠ preuve du parent courant
Une rematérialisation ProviderBase change légitimement le SHA-256 du provider et invalide toute preuve produit de l'ancien parent. Elle ne doit cependant pas rendre impossible l'expérience qui vérifie si une primitive Brain déjà causale reste applicable. Pour `player_response_continuation_v1`, une exécution historique source-générée du **même provider** ayant réellement atteint le player HTML peut donc autoriser une unique expérience sandbox sur un nouveau parent uniquement si ce parent porte l'autorité `published-exact-current-bytes`. Le plan expose `forcePlayerResponseContinuationBridgeScope=exact-parent|same-provider-rematerialized`.

Cette attestation ne transporte aucune preuve de lecture : elle ne prouve ni que le player existe encore, ni que les routes sont valides. Le nouveau replay doit tout redémontrer. La mémoire négative reste filtrée par parent courant ; dès qu'une implémentation a été exécutée négativement sur ce parent, elle est veto normalement. Le garde representative FORCE vérifie ensuite le SHA-256 contre le fichier unique projeté par les manifests. Provider différent, parent sandbox/non publié ou substitution de profil restent fail-closed.

## 2026-12-01 — Repair staging transporte l'autorité exacte du parent publié
`stage_published.py` est la frontière réellement utilisée par Fast Repair. Il copiait déjà les bytes référencés par les manifests et persistait leur SHA-256, mais omettait `published_exact_bytes=true`. `brain_repair_runtime._candidate_parent_identity()` recevait donc le bon digest avec une autorité vide, ce qui rendait impossible tout mécanisme fail-closed exigeant `published-exact-current-bytes`, notamment le premier replay après rematérialisation ProviderBase.

Le staging ciblé marque désormais explicitement ces copies comme bytes publiés exacts. Le test Global+France exécute le staging, vérifie le SHA-256 des copies et contrôle le passage complet jusqu'au planner : `parentArtifactSha256` exact + `parentAuthority=published-exact-current-bytes`. Cela ne donne aucune autorité de playback ou de publication au candidat Repair ; cela identifie uniquement les bytes parent réellement exécutés.


## 2026-12-01 — Learning script-player handoff and ten-target proof-first loop

The Fast Repair -> Learning interface is an *evidence transport*, never a proof or executable-program promotion. An exact-source Repair candidate that reaches HTML player responses with discovered same-origin external \`script[src]\` resources, a positive script-resource delta, and zero executed external-script bootstrap has a different causal signature from ordinary zero-result search. Its next hypothesis is the existing \`external_player_script_request_bootstrap_v1\` strategy, **not** indefinite generic document request mining or more search requests. The selector transports only allowlisted counters and origin-class enums and excludes identity regressions, cross-origin-only sources, already exercised script bootstrap, and unexecuted experiments. The Learning generator retains the proven player-reaching resolver and request recipes for an explicitly selected \`media_extraction_gap\` successor, not for untrusted/unsolicited strategy claims. Acceptance still requires generated child bytes, strict compilation, applied/rematerialized candidate parity, source-pinned nonregression and actual player/decoder proof; CI green or a stream URL is not sufficient. The Fast Repair workflow now has a persisted handoff route to the independent Learning registry with no publication authority, and cohorts are run in bounded groups of ten with distinct causal family hypotheses. See commits \`77e6794\`, \`6f0e810\`, \`4b35428\`, \`8a67e07\` and ten-target Learning run \`46684494178\`.

## FORCE readiness versus operational authority — 2026-12-07

The deterministic FORCE readiness contract must distinguish *classified plan coverage* from *unclassified evidence*. A live census row with NO PROOF, timeout and no evidence depth is not an executable provider transport diagnosis: the Brain must not fabricate a provider mutation. Missing plans for classified, executable failures and extra plans are contract regressions; unclassified rows are reported as blocked, not counted as plan success or accepted repairs. Contract-green CI does not imply operationally ready providers. The controlled typed program compiler does not demonstrate autonomous LLM hypothesis generation or native playback.

Both the ephemeral LLM advisor sanitizer and the external guidance import must reject non-finite and boolean confidence and threshold values before normalization. An invalid numerical model score must never become high-confidence prior evidence. All external guidance is prior-only, and proof/publication/mutation authority remains false.


### 2026-12-09 — Independent-source Learning scheduling across catalogue

The causal dispatch gate still owns eligibility and exact generated/executed fingerprints. Previously, a current-census `learning|mixed_embed_resolver|issue:network_zero_result` plan grouped unrelated providers into one oracle; 14 eligible sources could collapse to just four Learning executions despite no validated shared failure. The common `plan_learning_family_dispatch.py --isolate-unverified` option, enabled by fleet Autopilot via `ISOLATE_UNVERIFIED=true`, splits broad, unproven source family memberships into isolated scheduling keys, *unless* an exact validated family-skill prior supports propagation or an explicitly source-executed causal method narrows the family. It preserves one oracle per unvalidated source; a validated prior still opens up to 3 validation siblings then bounded trusted fanout. Strict maximum eight oracles per ordinary dispatch, with deferred sources retained rather than incorrectly reported repaired or exhausted.

The independent TestBench 48189240689 used the actual status/plan source census: old 4 coarse families / 4 oracles, new 14 independently eligible sources / 8 scheduled / 6 deferred; the live Autopilot 48189386171 subsequently dispatched 8 source-isolated Learning runs, 5 Fast Repair providers, 20 transport evidence providers, one rematerialization. `FULL OK`, `CHAIN REACHED`, streaming URL or completed workflow do not imply identity-correct decoded media. The 26 lifecycle-disabled providers cannot be enabled by scheduling or by a generic source fingerprint; only validated playback and lifecycle policy can change their state.

### Bounded multi-child Fast replay identity (2026-12-09)

Cross-wave Fast replay identity is `canonical provider ID + exact child SHA256`, not provider ID alone. After one sandbox-only baseline retest, a *distinct* generated/explored child can be replayed once only if carrying a source-executed, identity-safe player-script successor attestation. Duplicate child, third replay, missing successor, SHA drift, budget exhaustion or proof/publication authority claim remains rejected. This is a scheduler correction on `main` at `8e4311798c12e42987395a031e18560086654473`, with [Provider Non-Regression #48334174723](https://github.com/niakw/NiakVIO/actions/runs/48334174723) successful. It does not repair missing cross-workflow original request context or certify media.

### Exact source-observation recipe continuity (2026-12-09)

A SHA-pinned archived Fast child is not reproducible solely from published provider bytes plus historical committed Census and Brain experience. Source oracle #48337143417 failed for two independently recorded children with correct parent SHA/profile/round. The actual Deep generator consumes `brain_observed_request_recipes` from source-run response observations; these are not part of a published-only Learning baseline. This is a material missing input, and code evolution or additional structural observation context can also contribute. An unmatched child stays **non-executable as an exact historical replay**, never silently substituted.

The new source-executed Fast successor path transfers only sanitized `current-observation` request *templates*, bounded to 32 entries/48k serialized JSON, with URI authority restricted to normalized public origin and relative route templates, forbidden token/signature/cookie/session-style query/body keys, no sensitive headers or values, and no content-lossy normalization. These templates are carried inside the already SHA-bound Fast child handoff through common `sanitize_followup_metadata`, then injected in the Learning sandbox generator. No raw request, signed HLS URL, cookies, tokens, body values or network response are persisted. Both expected source child digest and newly generated bytes must match exactly; otherwise the parent is not restored and the next Brain plan must be based on current observations. This is generation-context continuity, not reader proof, identity authority, FORCE or production publication.

Independent code and synthetic integrity gates may prove the transfer works; real source exact-byte recovery and official Android TV playback must be separately demonstrated. The historical two-child red oracle is not superseded by synthetic tests.

### Source-executed child parent/plan authority (2026-12-09)

Deep appends an executed `runtime_repair` record into `brain_exploration_history` and removes the transient `runtime_repair` field from the selected child. A cross-wave replay mechanism MUST NOT require the removed field. It authorizes a successor only when the unique generated attempt's exact `parentSha256` matches the unique source-executed exploration event's `parent_sha256`, both rounds equal the child `brain_exploration_parent.round`, all child bytes match the source-executed SHA, residual identity contradictions are zero and proof/publication authority stays false. Tampered SHA and round fail closed.

The same executed child owns the `brain_repair_plan` snapshot which generated its bytes; after later rounds, the provider-level final summary may contain a newer unrelated plan. On source-executed parent/round/child parity, prefer this immutable child plan (source `failureClass`, `experimentVariant`, `experimentGeneration`, `targetCategories`, `negativeMemoryMatches`) to the last provider-summary plan, and apply the existing restrictive action/profile/parent digest/non-LLM/enum gates. A summary fallback remains valid only if independently exact-source matching. Transferred request templates remain sanitized and bounded; no raw network observations or publication rights. Neither this rule nor a synthetic workflow gate certifies native playback.

### Installed executed-family gate must match Brain executor inventory

A SHA-correlated Repair child can be lost yet again when the downstream Learning dispatch `valid_sources` includes only an earlier sibling of an installed generic strategy family. The 67movies source-fast artifact used `route_transition_graph_v2` and the installed adaptive runtime has `v1..v52`; the dispatch gate previously allowed only v1. The source selector now admits exactly the installed family range, not arbitrary future versions (v53/v99 or leading-zero v02). Generated+explored child SHA, executed source profile, player HTML evidence and all source safety and nonpublication checks remain required. This is a common scheduler repair, not a provider override. It is covered in the Fast preflight as well as CORE tests to fail before long network-intensive jobs.

### Generation-time authority versus mutable per-round candidate state

The Deep loop selects a generated child, strips `runtime_repair`, stores the immutable source record in `brain_exploration_history`, and retries further strategies. `_brain_matching` mutates the selected parent's `brain_repair_plan` and `brain_observed_request_recipes` before generating the next child. If this next child is rejected, the original source-executed JS remains while the *live candidate fields now belong to the unselected retry*. The Brain must capture its **generation-time** parent/profile/round-bound plan and sanitized source request templates as explicit fields of the executed history event **at selection time**, never infer them from current parent mutable fields or a provider-summary plan. A second round cannot supersede the first event without a separately executed, SHA-verified accepted child. A source event lacking safe context cannot fabricate it; exact reconstruction still fails closed.

A deterministic installed `postExhaustionStrategyProfile` may be essential to reconstruct the generated bytes: `_adaptive_runtime_options` chooses it ahead of baseline strategy ID. The previous unconditional ban made an executed `route_transition_graph_v2` child intrinsically unreplayable. Preserve exactly the installed profile when it equals the source-executed strategy (no arbitrary version, no LLM-applied or explicit FORCE profile), through `safe_source_generation_plan`, `sanitize_followup_metadata`, Fast handoff and `restore_exact_fast_player_parent`. Verify expected child SHA, returned JS bytes, parent/profile/round, sanitized recipe identity and sandbox-only status. No auto-application, provider/manifest change or media-certification authority follows from this metadata. Independent TestBench #48352032772 demonstrates old-red/new-green with a controlled JS script, **not** native TV media.

### Current-observation HTTP origin ownership (2026-12-09)

An arbitrary public HTML/JSON HTTP 200 cannot establish that its hostname is a source-owned provider endpoint. Evidence from real Fast #48347097188 shows successful public support/documentation sites (including Apple and Dublin Core) incorrectly incorporated as `current-observation` search/detail/player recipes while the provider had a declared official origin. This was then used by `_adaptive_runtime_options` to seed endpoint origins, resulting in iterative causal drift and unrelated film links. Correct **at the observation boundary**, not via a special-case banlist or hand-patched provider.

For provider-owned request recipe execution, explicitly derive origin authority from immutable staged manifest/canonical `baseUrl` and provider overrides official site/hub/API/fixed endpoint, matching exact host or its DNS descendants. Never derive new ownership from network `host`, successful status, a fixture link, provider logo or a prior unverified recipe. Preserve third-party media/player and infrastructure events as **diagnostic network observations** only; media candidate resolution has separate evidence and identity tests. Enforce the same bounded authority when extracting observed recipes, assembling generated runtime options, freezing source-executed experiment plan+recipe snapshots, handoff sanitation and Learning sandbox replay. If an unknown origin or a contaminated mixed list appears, fail closed for those request templates without altering the raw observation or granting proof. Do not confuse a declared hub with all domains of a CDN or cross-origin media link.

Tests: independent old-red/new-green TestBench #48357395896 using immutable Fast-shape observations, and Provider Non-Regression #48356997866 green on exact SHA `40ac869d`. Historical archive comparative unmatched-override counts (67movies 26/32, Frenchstream 20/32, Primewire 4/27, Shuttletv 23/32) are contamination *risk*, not a claim that every external origin is invalid media. The Brain now filters source-owned recipes; only a new source-pinned Fast+Learning run with the actual updated JS can establish whether it repairs a specific provider. Product repaired count remains **0** pending exact native playback/identity proof.

### HTML card conflict must suppress generic URL fallback

The common generated JS `contextualSearchUrls` ranks visibly labelled media search cards by user-requested work title and year. Previously, when labels explicitly contradicted title/year, the empty matched subset caused `recover()` to traverse `urls(html)`, which reintroduced the very wrong-movie URLs the label filter rejected. For followable media-route cards carrying an explicit year, record an identity contradiction when title/year does not match; if no matching cards survive, *do not* run generic URL fallback on this search document. For unlabeled generic `Watch now` links or navigation without title-card contradiction, preserve generic traversal. This changes only the search traversal selection, not native playback or publication authority. Independent executable old-RED/new-GREEN source-pinned TestBench #48358924479 demonstrates two generator strategies and wrong-title/year negatives; actual provider/current-byte/native tests remain necessary before promoting a repair.

### Bounded Fast campaign must retain visited-oracle Learning debt

When Fast exhausts its per-run time budget during a later wave, it must distinguish a provider previously executed on source-pinned current bytes from a genuinely unvisited sibling. Previously, `remainingProviders` contained six source-executed unresolved providers in 10/10 completed campaign #48353608684, but `deferredLearningProviders` and actual LEARN registry receipts mentioned only four; the other six kept stale `lastRepairRunId`. This dropped the evolving player-frontier hypotheses and encouraged redundant costly Fast campaigns.

At the final orchestrator boundary, map only **processed, unresolved, non-harness** providers to explicit `budgetLearningHandoffProviders`, retain unvisited providers in Fast resume only, and preserve the original source-executed wave/child evidence in the Learning handoff. Carry this subset through Fast summary as `brainBudgetLearningHandoffProviders`; annotate the durable LEARN reason `brain-unresolved` (existing enum) instead of falsely claiming `brain-strategy-exhausted`. Such status means *current trial budget ended*, NOT that the provider is broken, correct media decoded or the strategy is globally exhausted. It never grants publication rights, nor treats skipped WAF/environment/harness tests as negative provider experiments. Current-byte native replay remains independent and mandatory.

### Current-observation season/episode binding (2026-12-09)

The controlled Brain request observer `_abstract_observed_value` used **value-first** numeric template matching in order (TMDB, IMDB, year, season, episode, media type). A genuine Fast #48363153894 S01E01 observation generated the wrong reusable query `episode={season}` because `season=episode=1`. Replaying that same recipe against S02E05 would silently request episode 2. This was an **executable Brain generation input defect**, distinct from a reader identity filter or provider fault. The correct rule is to use the *observed query/body parameter role* before numeric fixture value comparisons. An explicitly named `episode` may map only to the fixture's matching episode value, never matching season by numerical coincidence. Likewise `season` and labelled path segments; if an unlabeled path segment matches multiple fixture coordinates and no response binding proves an ID, abstain. Safe pagination constants remain constants rather than accidental season placeholders. The match itself is not media authority, and any bound program still needs separate execution, identity and official-client replay.

Fixture normalization must preserve integer season/episode **0**, especially S00 specials; `raw or ""` drops valid zero. Exact independent old-red/new-green source-pinned TestBench #48368814375 verifies old wrong E02, new correct E05 and S00E01/S00E00, with no network media, playback, publication or provider-specific exceptions. Keep this helper in common Brain and include coordinate-varied fixtures in future generated-program and native client tests.

### Exact historical child oracle proved on real source Fast evidence (2026-12-09)

Independent TestBench #48369840184 staged published bytes for real 67movies and Primewire from the retained Fast #48363153894 handoffs, then invoked the production `restore_exact_fast_player_parent` with the exact source Fast commit history, frozen source-generation plans, safe owned request templates and expected child hashes. It passed **full SHA-256 identical reconstruction 2/2** and preserved sandbox-only, retest-required and no-proof/no-publication flags. This establishes real, source-pinned generation-context continuity for two distinct provider families. It does NOT prove that either source is still reachable, that the returned stream matches the requested film/episode or that any native frame was decoded.

Keep the next evidence boundary explicit: paired published-vs-reconstructed-child Node Deep fixture replays (source-pinned TestBench #48370389518) measure search/player/media depth and identity contradictions without exposing private URLs or response data; only a separate official NuvioTV replay of exact SHA and fixture can certify native playback. Do not treat 2/2 reconstructed children or a green test as 2 repaired providers.

### Current-byte *execution* evidence: exact historical children reached player, 0 media (2026-12-09)

Source-pinned independent real Node TestBench #48370389518 reconstructed 67movies and Primewire true SHA-identical Fast children in an ephemeral stage, then executed the **same 12 and 8 source health fixtures** against published parent and exact child respectively. The resulting evidence confirms both children progress to player-stage network observations absent in the published parent, but both yield zero returned/playable media. Their identity contradiction counts stay zero; there is no verified identity-positive stream or official-client decoded frame. This separates (1) SHA exactness, (2) executed source-route progression and (3) unproven terminal playback, and directs the next executor to **player-page request discovery/continuation** rather than repeating generic search.

The targeted Learning trigger on the corrected source is bounded to 67movies and Primewire, 18 minutes and no FORCE; no mutation/publication is justified until exact child regeneration, real terminal extraction, identity correctness, and native playback/nonregression are proven independently. A green pipeline workflow alone remains non-authoritative.

### Fast exact-child replay: historical override configuration is part of immutable Brain provenance (2026-12-09)

Learning can rewrite repository-root `provider-overrides.json` when building runtime profiles and normalizing terminal quarantine state. The exact Fast child therefore cannot be regenerated using that transient Learning config. Commit `06acf1de` extends the sourceFastSha Git snapshot replay to `provider-overrides.json` in addition to committed Census and Brain experience. Only the adaptive generator's implicit override read is pinned; state is restored after generation. Parent/child SHA, profile, round, provider and publication-safety checks remain strict. Real TestBench #48376679512 was RED (0/8) after complete Learning preparation; source-pinned #48377197959 is GREEN (8/8) on 67movies/Primewire, including actual clean ProviderBase staging. Exact bytes do not prove terminal media or Android TV playback, so newly certified functional repairs remain **0**.


### Exact source compiler pinning and V5-to-V5 causal frontier inheritance (2026-12-09)

Historical Fast children cannot be reproduced merely by replaying the source Census, Brain experience and provider overrides: changing the generator or the V5 wrapper hardener changes child bytes despite stable parent/profile/round. restore_exact_fast_player_parent now snapshots and executes the original Fast Git SHA's runtime_recovery_generator.py and adaptive_runtime_recovery_v5.py in an isolated historical source hierarchy, with immutable SHA validation and no provider publication. Real independent TestBench #48381593263 proved 8/8 byte-identical children again after current generator updates.

More importantly, composing a new Brain strategy against those children previously stripped their generated V5 runtime wrapper and silently lost the successful catalogue-to-player navigation. Compiled parent JS includes an embedded bounded JSON configuration and a revision marker: the V5 hardener renames the original V7 marker and substitutes its runtimeRevision after the checksum is computed. The generic inherited_compiled_player_frontier source layer now accepts only a validated pristine V7 marker or the finite known V7-to-V5 checksum/label transformation, never a bare unverified marker. It retains source search and direct paths, sanitized request recipes, bounded depth, and relevant runtime capabilities only for the same validated base origin. It does NOT retain a previous newStrategyId, inherit a playback proof or create publication authority; unowned origins, credential-bearing body keys and tampered JSON are rejected. Synthetic Brain Script Proof #48384164344 and real 8/8 TestBench #48384214131 confirm inheritance activates on both real Fast children. Primewire carries 14 historical search + 29 direct routes whereas its previously generated successor had 0 + 1.

Source-pinned real Deep #48384533465 tests 12 and 8 source-matched fixtures and explicitly fails if the new strategy loses a previously reached player stage. This is the definitive mechanism nonregression, separate from eventual media extraction and Android TV terminal decode; at this architectural checkpoint it was in-progress. Earlier #48382755432 revealed two real regression cases even though synthetic tests passed. No source-specific provider bypass or manifest change is permitted. Functional provider repairs remain zero until actual correct media and native playback are certified.

### Bounded native getStreams HTML → static reader script input (2026-12-09)

At source-pinned Deep #48388723212 the native provider returned source-owned player responses that Network/Health classified as HTML with declared scripts (67movies 10 HTML/20 resources, Primewire 3 HTML/6 resources) but no external script compile events. The static script parser itself was proven in synthetic tests, and worker event provenance was independently verified in #48389578335. A generic Brain repair must therefore bridge observed native reader *response bodies*, not merely route lists or recipe results.

Current `runtime_recovery_generator.py` on 2fe88082 takes a bounded transient clone of up to 3 response bodies (source-owned endpoint origins only, <131072 chars with HTML/plain MIME and literal script markup), while original `getStreams` invokes fetch. After native streams fail, `observedReaderScriptReplay` statically parses only source-owned script assets and bounded GET/POST candidates, feeding media candidates through the existing recursive verification and identity gates. No remote JS evaluation and no persistent raw response, URL, cookie, signed token or private headers. The previous recipe-HTML bridge 06cf43a6 independently covers replies produced by executable owned recipes, not native fetch. Two mechanisms share the source guard but have distinct causal entry points.

Synthetic two-profile differential #48389947233 confirms media test response and cross-origin exclusion; provider nonreg #48389947079 confirms no detected provider regression on this commit. This does **not** certify media for 67movies/Primewire. Independent Deep #48390506780 currently pending on the committed native bridge; its historical handoff was pinned by TestBench commit 7c13180 because changing latest handoff due to concurrent Fast Repair is not admissible provenance. Keep non-2xx, unexpected MIME, missing script, owner and coverage fingerprints as distinct negative diagnoses and never promote status from successful HTTP or a reader page.

### Current resolved-player HTML input provenance, quote-aware parser and remaining real gap (2026-12-09)

The source-attested 20-fixture Deep calls `req()`/`resolve()` for HTML containing actual `<script src>` resources; the browser/Node harness reports script metadata, but the generated runtime's external-script miner reports no accepted `src` or downloads. This is a *common Brain data-flow and parse-stage mismatch*, not proof that provider pages lack scripts. Counterexample: source-pinned #48408403372 showed req/resolve (not native getStreams) was the caller; #48409765806 remained real-media RED (0 streams, zero external scripts) despite the synthetically GREEN corrected generator.

The generic `0dc8b28a` source parser handles `>` inside quotes and routes `resolve` HTML to `documentRequestBootstrap` only with actual player navigation intent. Safety hardening `88068928` requires a Referer from the base provider or source-listed endpoint, and the script URL must be same-origin to the resulting reader HTML. No arbitrary foreign page, generic page, or untrusted Referer gains extraction authority; downloaded JavaScript is never executed by the Brain. Unit/controlled fixture CI #48409592203 GREEN and provider nonreg #48409592091 GREEN. However the real source-pinned #48409765806 compiles the successor for 67movies/Primewire, preserves player navigation 2/2, but has zero media and zero script loads: **this is not a certified provider fix**.

For the next diagnostic, instrument or correlate *safe structural quantities* on the exact `resolve` response bytes (`script` tags, bounded `src` attributes, same-origin counts, MIME and response/entry selection class), and compare with worker `response_structure` for that same request scope. Never persist HTML, URLs, Referer values, signed HLS, tokens or cookies; never suppress missing provenance to manufacture success. Only after a real requested episode/film, true media terminal verification and NuvioTV decode may a provider advance. The ten-provider batch #48403635668 is separate, in flight on older bytes, and must be reconciled by actual processed count after finality.

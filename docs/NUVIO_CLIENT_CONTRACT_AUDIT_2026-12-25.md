# Audit des contrats clients Nuvio — état au 25 décembre 2026

Ce dossier documente le blocage « contract_review_required » du gate
`CORE - Finalize Accepted Release`. Il ne vaut pas acceptation : aucune
référence cliente n'est avancée. Une revue source réelle des contrats a été
menée le 25 décembre 2026 sur les têtes courantes ; la ré-audit native du
lecteur reste bloquante pour les fichiers sémantiques sensibles.

## Source du constat

- Gate : étape `Validate current Nuvio métier ABI and projection authority` de
  `.github/workflows/release-finalize.yml`.
- Commande bloquante : `python3 scripts/check_nuvio_client_upstreams.py`.
- Rapport de référence : `health-output/nuvio-client-upstream-status.json`,
  généré le `2026-12-22T15:40:31Z` (schéma 4).
- Registre audité : `automation/nuvio-client-upstreams.json`.
  État de compatibilité : `sources.json` → `nuvio_client_compatibility.clients`.
- Politique du registre : tout changement de chemin de contrat dur ou de
  sémantique sensible (lecteur/player/dépendances) bloque la publication tant
  qu'une ré-audit du runtime n'a pas eu lieu.

## État des trois clients

| Client | Dépôt / branche | Révision auditée (`verified_ref`) | Référence acceptée | Tête amont observée | Fichiers changés | Fichiers de contrat dur | Fichiers sémantiques sensibles |
|---|---|---|---|---:|---:|---:|---:|
| nuvio-mobile | `NuvioMedia/NuvioMobile` / `cmp-rewrite` | `dd0e84704df5e4d746e28b9d6556305332ff3483` | `b66f7725ca08f0455e5097797253a2d7ac432f84` | `333093ab112a1663b9f27f40d461ab78e023ff0e` | 1097 | 15 | 20 |
| nuvio-desktop | `NuvioMedia/NuvioDesktop` / `Dev` | `c0eb7bfa7c74820bd189a63a48ae364af8bb3058` | `35bdb2a77ca86b4141588832a3fc3ca0c80bfc4d` | `7ecfd69ec14f379553d882564f7d67fc85024a0a` | 1342 | 26 | 19 |
| nuvio-tv | `NuvioMedia/NuvioTV` / `dev` | `67bbb3c3f3be2235e3abb7fda9c4670f97df8448` | `253eaf6d4de85932e08124ca9dc83eff060091b0` | `5c7b6165ffc98fde208905a6492c39da0a60442d` | 1116 | 11 | 98 |

Statut des trois lignes : `contract_review_required`.
Motifs identiques : `hard runtime contract paths changed` et
`player/dependency changes touched runtime-sensitive semantics`.
Statut d'historique : `ahead` (linéaire, pas de divergence).
`auto_advance_safe=false` pour les trois.

## Fichiers de contrat dur changés

Ce sont les chemins qui déclenchent le blocage (règles `contract_paths`).

### nuvio-mobile (15)

- `composeApp/src/androidMain/kotlin/com/nuvio/app/features/addons/AddonPlatform.android.kt`
- `composeApp/src/androidPlaystore/kotlin/com/nuvio/app/features/plugins/PluginRepository.android.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginMediaType.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginModels.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamFetchSupport.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamLinkCacheRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamModels.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamParser.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamsRepository.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/PluginRepository.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/PluginRuntime.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/network/FetchBridge.kt`
- `composeApp/src/iosAppStore/kotlin/com/nuvio/app/features/plugins/PluginRepository.ios.kt`
- `composeApp/src/iosMain/kotlin/com/nuvio/app/features/addons/AddonPlatform.ios.kt`

### nuvio-desktop (26)

- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginMediaType.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginModels.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/plugins/PluginRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/BadgeRegex.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/DeferredStreamBadges.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/PlaybackAvailability.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamAutoPlaySelector.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamBadgeChip.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamBadgePresentation.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamBadgeRules.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamBadgeSettingsRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamCard.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamClearKeys.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamFetchSupport.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamLinkCacheRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamModels.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamParser.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamSearchSessions.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamsRepository.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/StreamsScreen.kt`
- `composeApp/src/commonMain/kotlin/com/nuvio/app/features/streams/YouTubeStreamResolver.kt`
- `composeApp/src/desktopMain/kotlin/com/nuvio/app/features/addons/AddonPlatform.desktop.kt`
- `composeApp/src/desktopMain/kotlin/com/nuvio/app/features/plugins/runtime/PluginRuntime.desktop.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/PluginRepository.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/PluginRuntime.kt`
- `composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/network/FetchBridge.kt`

### nuvio-tv (11)

- `app/src/full/java/com/nuvio/tv/core/plugin/PluginManager.kt`
- `app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt`
- `app/src/full/java/com/nuvio/tv/core/plugin/cloudstream/ExternalExtensionLoader.kt`
- `app/src/full/java/com/nuvio/tv/core/plugin/cloudstream/ExternalRepoParser.kt`
- `app/src/main/java/com/nuvio/tv/data/remote/api/AddonApi.kt`
- `app/src/main/java/com/nuvio/tv/data/repository/StreamRepositoryImpl.kt`
- `app/src/main/java/com/nuvio/tv/domain/model/Plugin.kt`
- `app/src/main/java/com/nuvio/tv/domain/repository/StreamRepository.kt`
- `app/src/main/java/com/nuvio/tv/ui/screens/stream/StreamProviderGrouping.kt`
- `app/src/main/java/com/nuvio/tv/ui/screens/stream/StreamScreen.kt`
- `app/src/main/java/com/nuvio/tv/ui/screens/stream/StreamScreenViewModel.kt`

## Fichiers sémantiques sensibles

Les listes complètes sont dans `semantic_changed_files` du rapport pour chaque
client (20 Mobile, 19 Desktop, 98 TV). Les jetons surveillés dans
`automation/nuvio-client-upstreams.json` couvrent notamment les contrats
plugin/streams (`getStreams`, `PluginRuntimeResult`, `StreamItem`, `behaviorHints`)
et les couches lecteur (Media3, ExoPlayer, sous-titres, pistes audio).

## Revue source du 25 décembre 2026 (têtes courantes)

Rapport frais généré par `python3 scripts/check_nuvio_client_upstreams.py`
(`generated_at=2026-12-25T09:58:09Z`, fichier temporaire non versionné ; le
rapport de référence versionné du 22/12 reste inchangé). Les trois clients
restent `contract_review_required` avec `auto_advance_safe=false` :

| Client | Référence acceptée | Tête revue | Fichiers changés | Contrat dur | Sémantiques sensibles |
|---|---|---|---:|---:|---:|
| nuvio-mobile | `b66f7725ca08f0455e5097797253a2d7ac432f84` | `d1f88ea796741f3196017aa3026efc6de9c62970` | 1119 | 17 | 23 |
| nuvio-desktop | `35bdb2a77ca86b4141588832a3fc3ca0c80bfc4d` | `1d282e566d35438e20906bf5e71ac8cabef03797` | 1348 | 26 | 19 |
| nuvio-tv | `253eaf6d4de85932e08124ca9dc83eff060091b0` | `29184842c62eedffd60082ff250f060303b7492e` | 1136 | 11 | 100 |

### Constat par fichier de contrat dur

Tous les fichiers ci-dessous ont été comparés individuellement (`accepted_ref` →
tête amont) à partir des versions brutes GitHub. Sauf mention contraire, le
constat est **source-compatible additif** : aucun champ, argument ou résultat
existant du chemin provider/getStreams n'est supprimé ou renommé.

#### nuvio-mobile (17 fichiers, tous source-compatibles)

- `AddonPlatform.android.kt` : UA Nuvio par défaut si absent, en-têtes explicites conservés ; réponse limitée par `API_RESPONSE_MAX_BYTES`.
- `PluginRepository.android.kt` : ajout de `preload` no-op.
- `PluginMediaType.kt` (nouveau) : `jsPluginMediaType` mappe `tv`→`series` seulement si le manifeste déclare `series` et saison+épisode fournis ; les providers NiakVIO déclarent `tv`/`movie`/`anime`, donc pas d'impact.
- `PluginModels.kt` : `clearKeys` optionnel additif.
- `PluginRepository.kt` : ajout de `suspend fun preload(profileId: Int)`.
- `StreamFetchSupport.kt` : `manifestUrl` avec défaut vide et `addonLogo` ajoutés.
- `StreamLinkCacheRepository.kt` : champs de cache optionnels additifs.
- `StreamModels.kt` : champs Usenet (`nzbUrl`, `nzbServers`, `fileMustInclude`, `publishedAt`, `usenetSeason`, `usenetEpisode`) et `clearKeys` optionnels ; prédicats playables étendus à Usenet uniquement.
- `StreamParser.kt` : parse `nzbUrl`/`servers`/`fileMustInclude`, `subtitles` top-level et `behaviorHints.clearKeys` en plus.
- `StreamsRepository.kt` : ajout de la source Usenet et des badges différés ; ordre/auto-play addons inchangé hors Usenet.
- `PluginRepository.kt` (fullCommon) : `preload`, verrou de refresh par session et `jsPluginMediaType` ; `getStreams` et ses paramètres inchangés.
- `PluginSettingsDialog.kt` : delta UI de réglages plugin.
- `PluginRuntime.kt` (runtime fullCommon) : extraction `behaviorHints.clearKeys` ; signature positionnelle `getStreams(tmdbId, mediaType, season, episode)` inchangée.
- `FetchBridge.kt` : UA par défaut suffixé `appUserAgent` si absent ; en-têtes explicites conservés.
- `PluginRepository.ios.kt` : ajout de `preload` no-op.
- `PluginRuntime.ios.kt` : limite `maxStackSize` QuickJS à 256 Ko.
- `AddonPlatform.ios.kt` : UA par défaut `appUserAgent`.

#### nuvio-desktop (26 fichiers, tous source-compatibles)

- `PluginMediaType.kt` (nouveau) : même helper `jsPluginMediaType` que Mobile.
- `PluginModels.kt` : `clearKeys` optionnel additif.
- `PluginRepository.kt` : ajout de `suspend fun preload(profileId: Int)`.
- `BadgeRegex.kt` et `DeferredStreamBadges.kt` (nouveaux) : moteur de badges différé, sans ABI provider.
- `PlaybackAvailability.kt` : disponibilité Usenet ajoutée ; logique addons/plugins inchangée.
- `StreamAutoPlaySelector.kt` : candidats Usenet et lien `nuvio://` ajoutés ; sélection addon/debrid existante inchangée.
- `StreamBadgeChip.kt`, `StreamBadgePresentation.kt`, `StreamBadgeRules.kt`, `StreamBadgeSettingsRepository.kt`, `StreamCard.kt` : présentation/réglages de badges, sans ABI provider.
- `StreamClearKeys.kt` (nouveau) : normalisation `clearKeys` (hex/base64), sans ABI provider.
- `StreamFetchSupport.kt` : `manifestUrl` avec défaut vide et `addonLogo` ajoutés.
- `StreamLinkCacheRepository.kt` : champs de cache optionnels additifs.
- `StreamModels.kt` : champs Usenet et `clearKeys` optionnels additifs.
- `StreamParser.kt` : parsing additif (`nzbUrl`, `servers`, `fileMustInclude`, `subtitles`, `clearKeys`).
- `StreamSearchSessions.kt` : source Usenet ajoutée aux tâches ; tâches addons/plugins inchangées.
- `StreamsRepository.kt` : source Usenet et badges différés ; pas de changement de l'ABI `getStreams`.
- `StreamsScreen.kt` : delta UI (téléchargement/lecture), sans ABI provider.
- `YouTubeStreamResolver.kt` : bascule sur `AppFeaturePolicy.youTubeTrailerPlaybackEnabled`.
- `AddonPlatform.desktop.kt` : UA Nuvio par défaut si absent.
- `PluginRuntime.desktop.kt` : dispatcher plugin limité à `limitedParallelism(1)` ; changement d'exécution à observer nativement.
- `PluginRepository.kt` (fullCommon) : `preload`, refresh et `jsPluginMediaType` ; `getStreams` inchangé.
- `PluginRuntime.kt` (runtime fullCommon) : extraction `behaviorHints.clearKeys` ; signature positionnelle inchangée.
- `FetchBridge.kt` : UA par défaut suffixé `appUserAgent` si absent.

#### nuvio-tv (11 fichiers)

- `PluginManager.kt` : **source-compatible** ; durcissement du cycle de vie dépôts/scrapers (filtrage/pruning des orphelins et retirés du manifeste, doublon de dépôt, mutex, refresh startup, préservation de l'état désactivé, éviction du cache d'extension). Signatures existantes conservées ; `getStreams`/runtime plugin inchangés.
- `PluginRuntime.kt` : **source-compatible** ; UA `NuvioTV/<version>` et extraction `behaviorHints.clearKeys` ; signature positionnelle et globals `SCRAPER_ID`/`SCRAPER_SETTINGS`/`TMDB_API_KEY` inchangés.
- `ExternalExtensionLoader.kt` : **source-compatible** ; installation atomique via `.part`, UA version et `Cache-Control: no-cache`.
- `ExternalRepoParser.kt` : **source-compatible** ; UA version et `Cache-Control: no-cache`.
- `AddonApi.kt` : **source-compatible** ; ajout de `getMetaSchedule`.
- `StreamRepositoryImpl.kt` : **source-compatible** ; ajout Usenet, `clearKeys`, `declaredType`, `addonLogo` et paramètre optionnel `contentId` ; chemin plugin/getStreams inchangé.
- `Plugin.kt` : **source-compatible** ; `clearKeys` et `declaredType` additifs.
- `StreamRepository.kt` : **source-compatible** ; `contentId: String? = null` additif.
- `StreamProviderGrouping.kt` : **source-compatible** ; rang Usenet géré, groupement addons/plugins inchangé.
- `StreamScreen.kt` : **bloquant pour acceptation** ; changements UI/lecture (Usenet, `preparePlayback`, `clearKeys`) à ré-auditer nativement.
- `StreamScreenViewModel.kt` : **bloquant pour acceptation** ; changements de lecture/fallback/Usenet/clearKeys à ré-auditer nativement.

### Fichiers sémantiques sensibles lecteur

La revue source ne remplace pas la ré-audit native du lecteur exigée par la
politique. Les fichiers sémantiques sensibles changés sont : 23 Mobile (dont
17 fichiers lecteur : Media3/ExoPlayer, dataSource/sourceFactory, ClearKey DRM,
sous-titres/Libass, OkHttp/IPv4FirstDns), 19 Desktop (ExternalPlayer/mpv/vlc,
ExoPlayer, actions de lecture, `behaviorHints`/`StreamItem`) et 100 TV
(Media3/ExoPlayer, sous-titres et auto-sync, DRM ClearKey, networking de
lecture, `MediaItem`/`setMedia`, `behaviorHints`/`proxyHeaders`). Aucun Native
Lab lecteur n'a été exécuté dans cet environnement ; ces deltas restent donc
bloquants et `verified_ref`/`audit_note` ainsi que `contract_ref`/`accepted_ref`
ne sont pas modifiés.

### Conséquence sur les projections NiakVIO

Les contrats exécutables NiakVIO (`automation/platform-runtime-contracts.json`,
`automation/nuvio-tv-runtime-contract.json`, `scripts/runtime_contract_gate.py`)
ne sont pas modifiés : leurs `source_ref` restent épinglés aux révisions déjà
auditées, et les nouveaux détails de capacité (UA, `clearKeys`, Usenet) ne
seront propagés qu'après ré-audit complète et acceptation réelle.

## Ce que ce blocage ne signifie pas

- Ce n'est pas une régression de provider NiakVIO ni une preuve d'échec de
  lecture.
- `scripts/guard_nuvio_client_brain_compat.py` accepte un changement linéaire
  comme signal d'adaptation pour les mutations provider ; il ne vaut **pas**
  acceptation de release.
- `scripts/check_nuvio_client_upstreams.py --apply-safe-advance` n'avance
  `accepted_ref` que sans changement dur ni sémantique. Ce n'est pas le cas ici.

## Revue attendue avant de débloquer

1. Relancer le rapport sur les têtes amont du moment :
   `python3 scripts/check_nuvio_client_upstreams.py --output /tmp/nuvio-status.json`
   (les têtes peuvent avoir bougé depuis le 22/12).
2. Pour chaque client et chaque fichier de contrat dur listé ci-dessus, comparer
   l'ancienne et la nouvelle sémantique de l'ABI plugin/streams/addon, puis
   vérifier la projection NiakVIO correspondante :
   `automation/platform-runtime-contracts.json`,
   `automation/nuvio-tv-runtime-contract.json`, `scripts/runtime_contract_gate.py`,
   `scripts/nuvio_runtime_compatibility.py`,
   `scripts/validate_platform_runtime_policy.py` et
   `scripts/validate_nuvio_tv_runtime_policy.py`.
3. Pour les fichiers lecteur sémantiques sensibles, exiger la ré-audit native du
   lecteur (aucune preuve de lecture ne peut être déduite d'un run CI vert).
4. Après revue réelle seulement, mettre à jour dans
   `automation/nuvio-client-upstreams.json` : `verified_ref` (commit exact
   audité) et `audit_note` (date + constat), puis dans `sources.json` :
   `contract_ref` et `accepted_ref` (SHA de 40 caractères, identiques à la
   révision auditée). `validate_sources` exige `contract_ref == verified_ref`.
5. Régénérer le rapport et vérifier que les trois clients repassent `verified`
   avant de relancer `CORE - Finalize Accepted Release`.

Ne jamais accepter automatiquement un contrat upstream non audité pour obtenir
un gate vert.

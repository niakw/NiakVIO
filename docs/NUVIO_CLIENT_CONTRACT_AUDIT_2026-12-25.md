# Audit des contrats clients Nuvio — état au 25 décembre 2026

Ce dossier documente le blocage « contract_review_required » du gate
`CORE - Finalize Accepted Release`. Il ne vaut pas acceptation : aucune
référence cliente n'est avancée. La revue réelle des contrats reste à faire.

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

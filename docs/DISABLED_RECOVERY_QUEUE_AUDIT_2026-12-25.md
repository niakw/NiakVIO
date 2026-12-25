# Audit de la file des providers désactivés — 25 décembre 2026

Vue en lecture seule générée par `scripts/audit_disabled_recovery_queue.py`.
Aucune autorité de preuve, d'exécution, de mutation ou de publication.

## Résumé

- Entrées dans la file : 24 (éligibles déclarées : 24).
- `current_disabled_catalog` : 0.
- `historical_asset_only` : 24.
- `needs_repair_or_retire` : 0.
- Providers observés : 24 ; non observés : 0.
- Actifs désactivés valides (SHA identique) : 24 ; manquants : 0 ; SHA différents : 0.
- Présence : catalogue 0 ; manifeste global 0 ; manifeste VF 0.
- Cycle de vie : disabled 0 ; archived 24 ; absent 0.

## Causes du dernier census

| Cause | Entrées |
|---|---|
| provider_network_exception | 2 |
| provider_network_http_error | 7 |
| provider_network_zero_result | 7 |
| provider_waf_challenge | 5 |
| timeout | 3 |

## Décision par provider

| Provider | Classe | Cycle de vie | Observation | Blocage | Prochaine action |
|---|---|---|---|---|---|
| 4khdhub | historical_asset_only | archived | run 51833017810 : transport_inconclusive_replay | provider_network_zero_result×2 | review_observed_history_then_retire_or_reobserve |
| allwish | historical_asset_only | archived | run 51833020287 : observation_only_historical_asset | provider_network_zero_result×2 | review_observed_history_then_retire_or_reobserve |
| anime-ultime | historical_asset_only | archived | run 51833264708 : observation_only_historical_asset | provider_network_http_error | review_observed_history_then_retire_or_reobserve |
| animekai | historical_asset_only | archived | run 51832716231 : transport_inconclusive_replay | timeout | review_observed_history_then_retire_or_reobserve |
| animesalt | historical_asset_only | archived | run 51832716031 : transport_inconclusive_replay | provider_waf_challenge | review_observed_history_then_retire_or_reobserve |
| animesultra | historical_asset_only | archived | run 51833258657 : transport_inconclusive_replay | provider_network_zero_result | review_observed_history_then_retire_or_reobserve |
| animevostfr | historical_asset_only | archived | run 51833261691 : transport_inconclusive_replay | provider_network_zero_result | review_observed_history_then_retire_or_reobserve |
| chillflix | historical_asset_only | archived | run 51832716304 : observation_only_historical_asset | provider_waf_challenge×2 | review_observed_history_then_retire_or_reobserve |
| coflix | historical_asset_only | archived | run 51833022523 : transport_inconclusive_replay | timeout×2 | review_observed_history_then_retire_or_reobserve |
| flemmix | historical_asset_only | archived | run 51832716351 : observation_only_historical_asset | provider_waf_challenge×2 | review_observed_history_then_retire_or_reobserve |
| kehflix | historical_asset_only | archived | run 51832716263 : transport_inconclusive_replay | provider_network_http_error×3 | review_observed_history_then_retire_or_reobserve |
| moviebox | historical_asset_only | archived | run 51833024724 : observation_only_historical_asset | provider_network_zero_result×2 | review_observed_history_then_retire_or_reobserve |
| moviesmod | historical_asset_only | archived | run 51833026809 : transport_inconclusive_replay | provider_network_http_error×2 | review_observed_history_then_retire_or_reobserve |
| persianstremio | historical_asset_only | archived | run 51832716253 : transport_inconclusive_replay | provider_network_http_error×2 | review_observed_history_then_retire_or_reobserve |
| playimdb | historical_asset_only | archived | run 51833252464 : observation_only_historical_asset | provider_network_zero_result×2 | review_observed_history_then_retire_or_reobserve |
| uhdmovies | historical_asset_only | archived | run 51832716331 : transport_inconclusive_replay | provider_waf_challenge | review_observed_history_then_retire_or_reobserve |
| vidfast | historical_asset_only | archived | run 51833029073 : transport_inconclusive_replay | provider_network_http_error×2 | review_observed_history_then_retire_or_reobserve |
| vidlove | historical_asset_only | archived | run 51832718793 : transport_inconclusive_replay | provider_network_exception×2 | review_observed_history_then_retire_or_reobserve |
| vidrock | historical_asset_only | archived | run 51833255596 : observation_only_historical_asset | provider_network_zero_result×2 | review_observed_history_then_retire_or_reobserve |
| voiranime | historical_asset_only | archived | run 51832718741 : transport_inconclusive_replay | provider_network_exception | review_observed_history_then_retire_or_reobserve |
| voiranime-homes | historical_asset_only | archived | run 51832718734 : transport_inconclusive_replay | provider_network_http_error | review_observed_history_then_retire_or_reobserve |
| voiranime-rip | historical_asset_only | archived | run 51832718712 : transport_inconclusive_replay | provider_network_http_error | review_observed_history_then_retire_or_reobserve |
| vostfree | historical_asset_only | archived | run 51833249466 : transport_inconclusive_replay | provider_waf_challenge | review_observed_history_then_retire_or_reobserve |
| wookafr | historical_asset_only | archived | run 51844798169 : bounded_learning_repair | timeout×2 | review_observed_history_then_retire_or_reobserve |

## Sources

- File : `automation/provider-disabled-recovery-queue.json`, census `51781261299`.
- Catalogue, manifests et cycle de vie : `provider_catalog.json`, `manifest.json`, `vf/manifest.json`, `automation/provider-disabled-lifecycle.json`.
- Observations : `automation/disabled-recovery-observations.json`.
- Aucune entrée n'est modifiée par cet audit ; chaque décision reste une proposition de revue.

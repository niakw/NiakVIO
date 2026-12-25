# Plan de clôture — file historique des octets désactivés

Vue en lecture seule générée par `scripts/plan_disabled_recovery_historical_closure.py`.
Aucune suppression, réactivation, mutation ou publication n'est exécutée.
Aucune entrée ne demande de campagne Brain de masse (`brainLlmRequiredCount=0`).

## Résumé

- Entrées de la file historique : 24.
- Entrées avec observation enregistrée : 6.
- Entrées sans observation : 18.
- Décisions proposées : `keep_for_bounded_candidate_extraction_repair` 1, `observe_once_observation_only` 11, `retire_historical_asset` 12.
- Aucune suppression effectuée ; toute décision de retrait reste une proposition opérateur.

## Décision par provider

| Provider | Décision | Observation | Santé de base | Santé candidat | Cause census | Prochaine action | Brain |
|---|---|---|---|---|---|---|---|
| 4khdhub | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| allwish | retire_historical_asset | run 51816152141 : candidate_baseline_replay | no_streams | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| anime-ultime | retire_historical_asset | aucune | inconnue | non observé | provider_network_http_error | operator_review_retire_proposal_no_deletion | non requis |
| animekai | observe_once_observation_only | aucune | inconnue | non observé | timeout | dispatch_observation_only_historical_lab | non requis |
| animesalt | observe_once_observation_only | aucune | inconnue | non observé | provider_waf_challenge | dispatch_observation_only_historical_lab | non requis |
| animesultra | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result | operator_review_retire_proposal_no_deletion | non requis |
| animevostfr | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result | operator_review_retire_proposal_no_deletion | non requis |
| chillflix | observe_once_observation_only | aucune | inconnue | non observé | provider_waf_challenge×2 | dispatch_observation_only_historical_lab | non requis |
| coflix | retire_historical_asset | run 51826159844 : transport_inconclusive_replay | unavailable | non observé | timeout×2 | operator_review_retire_proposal_no_deletion | non requis |
| flemmix | observe_once_observation_only | aucune | inconnue | non observé | provider_waf_challenge×2 | dispatch_observation_only_historical_lab | non requis |
| kehflix | observe_once_observation_only | aucune | inconnue | non observé | provider_network_http_error×3 | dispatch_observation_only_historical_lab | non requis |
| moviebox | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| moviesmod | retire_historical_asset | run 51822928358 : transport_inconclusive_replay | blocked | non observé | provider_network_http_error×2 | operator_review_retire_proposal_no_deletion | non requis |
| persianstremio | observe_once_observation_only | aucune | inconnue | non observé | provider_network_http_error×2 | dispatch_observation_only_historical_lab | non requis |
| playimdb | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| uhdmovies | observe_once_observation_only | aucune | inconnue | non observé | provider_waf_challenge | dispatch_observation_only_historical_lab | non requis |
| vidfast | retire_historical_asset | run 51826160064 : transport_inconclusive_replay | blocked | non observé | provider_network_http_error×2 | operator_review_retire_proposal_no_deletion | non requis |
| vidlove | observe_once_observation_only | aucune | inconnue | non observé | provider_network_exception×2 | dispatch_observation_only_historical_lab | non requis |
| vidrock | retire_historical_asset | aucune | inconnue | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| voiranime | observe_once_observation_only | aucune | inconnue | non observé | provider_network_exception | dispatch_observation_only_historical_lab | non requis |
| voiranime-homes | observe_once_observation_only | aucune | inconnue | non observé | provider_network_http_error | dispatch_observation_only_historical_lab | non requis |
| voiranime-rip | observe_once_observation_only | aucune | inconnue | non observé | provider_network_http_error | dispatch_observation_only_historical_lab | non requis |
| vostfree | retire_historical_asset | run 51826159933 : transport_inconclusive_replay | provider_unreachable | non observé | provider_waf_challenge | operator_review_retire_proposal_no_deletion | non requis |
| wookafr | keep_for_bounded_candidate_extraction_repair | run 51826159881 : bounded_learning_repair | healthy | degraded (0 flux) | timeout×2 | rerun_bounded_candidate_repair_after_extraction_fix | non requis |

## Sources

- File : `automation/provider-disabled-recovery-queue.json`.
- Observations : `automation/disabled-recovery-observations.json`.
- Une observation seule (`observation_only=true`) mesure la santé sans reconstruction, Brain LLM, Learning ni autorité de publication.

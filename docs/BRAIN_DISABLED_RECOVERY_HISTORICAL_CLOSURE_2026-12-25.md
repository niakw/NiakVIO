# Plan de clôture — file historique des octets désactivés

Vue en lecture seule générée par `scripts/plan_disabled_recovery_historical_closure.py`.
Aucune suppression, réactivation, mutation ou publication n'est exécutée.
Aucune entrée ne demande de campagne Brain de masse (`brainLlmRequiredCount=0`).

## Résumé

- Entrées de la file historique : 24.
- Entrées avec observation enregistrée : 24.
- Entrées sans observation : 0.
- Décisions proposées : `keep_for_bounded_candidate_extraction_repair` 1, `retire_historical_asset` 23.
- Aucune suppression effectuée ; toute décision de retrait reste une proposition opérateur.

## Décision par provider

| Provider | Décision | Observation | Santé de base | Santé candidat | Cause census | Prochaine action | Brain |
|---|---|---|---|---|---|---|---|
| 4khdhub | retire_historical_asset | run 51833017810 : transport_inconclusive_replay | unavailable | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| allwish | retire_historical_asset | run 51833020287 : observation_only_historical_asset | no_streams | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| anime-ultime | retire_historical_asset | run 51833264708 : observation_only_historical_asset | degraded | non observé | provider_network_http_error | operator_review_retire_proposal_no_deletion | non requis |
| animekai | retire_historical_asset | run 51832716231 : transport_inconclusive_replay | provider_unreachable | non observé | timeout | operator_review_retire_proposal_no_deletion | non requis |
| animesalt | retire_historical_asset | run 51832716031 : transport_inconclusive_replay | provider_unreachable | non observé | provider_waf_challenge | operator_review_retire_proposal_no_deletion | non requis |
| animesultra | retire_historical_asset | run 51833258657 : transport_inconclusive_replay | provider_unreachable | non observé | provider_network_zero_result | operator_review_retire_proposal_no_deletion | non requis |
| animevostfr | retire_historical_asset | run 51833261691 : transport_inconclusive_replay | provider_unreachable | non observé | provider_network_zero_result | operator_review_retire_proposal_no_deletion | non requis |
| chillflix | retire_historical_asset | run 51832716304 : observation_only_historical_asset | no_streams | non observé | provider_waf_challenge×2 | operator_review_retire_proposal_no_deletion | non requis |
| coflix | retire_historical_asset | run 51833022523 : transport_inconclusive_replay | unavailable | non observé | timeout×2 | operator_review_retire_proposal_no_deletion | non requis |
| flemmix | retire_historical_asset | run 51832716351 : observation_only_historical_asset | no_streams | non observé | provider_waf_challenge×2 | operator_review_retire_proposal_no_deletion | non requis |
| kehflix | retire_historical_asset | run 51832716263 : transport_inconclusive_replay | blocked | non observé | provider_network_http_error×3 | operator_review_retire_proposal_no_deletion | non requis |
| moviebox | retire_historical_asset | run 51833024724 : observation_only_historical_asset | no_streams | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| moviesmod | retire_historical_asset | run 51833026809 : transport_inconclusive_replay | unavailable | non observé | provider_network_http_error×2 | operator_review_retire_proposal_no_deletion | non requis |
| persianstremio | retire_historical_asset | run 51832716253 : transport_inconclusive_replay | unavailable | non observé | provider_network_http_error×2 | operator_review_retire_proposal_no_deletion | non requis |
| playimdb | retire_historical_asset | run 51833252464 : observation_only_historical_asset | no_streams | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| uhdmovies | retire_historical_asset | run 51832716331 : transport_inconclusive_replay | unavailable | non observé | provider_waf_challenge | operator_review_retire_proposal_no_deletion | non requis |
| vidfast | retire_historical_asset | run 51833029073 : transport_inconclusive_replay | blocked | non observé | provider_network_http_error×2 | operator_review_retire_proposal_no_deletion | non requis |
| vidlove | retire_historical_asset | run 51832718793 : transport_inconclusive_replay | unavailable | non observé | provider_network_exception×2 | operator_review_retire_proposal_no_deletion | non requis |
| vidrock | retire_historical_asset | run 51833255596 : observation_only_historical_asset | no_streams | non observé | provider_network_zero_result×2 | operator_review_retire_proposal_no_deletion | non requis |
| voiranime | retire_historical_asset | run 51832718741 : transport_inconclusive_replay | provider_unreachable | non observé | provider_network_exception | operator_review_retire_proposal_no_deletion | non requis |
| voiranime-homes | retire_historical_asset | run 51832718734 : transport_inconclusive_replay | provider_unreachable | non observé | provider_network_http_error | operator_review_retire_proposal_no_deletion | non requis |
| voiranime-rip | retire_historical_asset | run 51832718712 : transport_inconclusive_replay | provider_unreachable | non observé | provider_network_http_error | operator_review_retire_proposal_no_deletion | non requis |
| vostfree | retire_historical_asset | run 51833249466 : transport_inconclusive_replay | provider_unreachable | non observé | provider_waf_challenge | operator_review_retire_proposal_no_deletion | non requis |
| wookafr | keep_for_bounded_candidate_extraction_repair | run 51836450594 : bounded_learning_repair | healthy | no_streams (0 flux) | timeout×2 | rerun_bounded_candidate_repair_after_extraction_fix | non requis |

## Sources

- File : `automation/provider-disabled-recovery-queue.json`.
- Observations : `automation/disabled-recovery-observations.json`.
- Une observation seule (`observation_only=true`) mesure la santé sans reconstruction, Brain LLM, Learning ni autorité de publication.

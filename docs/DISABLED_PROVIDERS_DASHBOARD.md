# Tableau de bord — providers désactivés

Vue en lecture seule générée par `scripts/build_disabled_providers_dashboard.py`.
Aucune autorité de preuve, d'exécution, de mutation ou de publication.

## Résumé

- Providers désactivés actuels : 2.
- Entrées dans la file d'observation des octets désactivés : 24.
- Providers avec une observation live enregistrée : 17.
- Providers désactivés actuels avec preuve de lecture : 0.

## Providers désactivés actuels

| Provider | État | Preuve | Santé de base | Santé candidat | Blocage | Learning | Prochain run |
|---|---|---|---|---|---|---|---|
| videasy | disabled | aucune preuve de lecture ; SHA fichier=171067a77cdd ; statut=live_unverified | inconnue | non observé | upstream_shutdown | non lancé | disabled_lifecycle_review_at_purge_after |
| hdfull | disabled | aucune preuve de lecture ; SHA fichier=3a76641949ba ; statut=pending_learning | inconnue | non observé | operator_secrets_required | non lancé | operator_supplies_github_secrets_then_onboarding_quick_lab |

## File d'observation des octets désactivés

| Provider | Statut file | Santé de base | Santé candidat | Dernière observation | Blocage | Learning | Prochain run |
|---|---|---|---|---|---|---|---|
| 4khdhub | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| allwish | éligible | no_streams | non observé | run 51816152141 : candidate_baseline_replay | repair_remained_on_disabled_baseline | non lancé | diagnose_baseline_replay_before_any_learning_repair |
| anime-ultime | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| animekai | éligible | provider_unreachable | non observé | run 51832716231 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| animesalt | éligible | provider_unreachable | non observé | run 51832716031 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| animesultra | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| animevostfr | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| chillflix | éligible | no_streams | non observé (observation seule) | run 51832716304 : observation_only_historical_asset | historical_observation_only | non lancé | prepare_historical_retire_or_keep_decision |
| coflix | éligible | unavailable | non observé | run 51826159844 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| flemmix | éligible | no_streams | non observé (observation seule) | run 51832716351 : observation_only_historical_asset | historical_observation_only | non lancé | prepare_historical_retire_or_keep_decision |
| kehflix | éligible | blocked | non observé | run 51832716263 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| moviebox | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| moviesmod | éligible | blocked | non observé | run 51822928358 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| persianstremio | éligible | unavailable | non observé | run 51832716253 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| playimdb | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| uhdmovies | éligible | unavailable | non observé | run 51832716331 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| vidfast | éligible | blocked | non observé | run 51826160064 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| vidlove | éligible | unavailable | non observé | run 51832718793 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| vidrock | éligible | DISABLED | non observé | aucune observation enregistrée | last_census_issue_requires_observation | non lancé | schedule_bounded_disabled_bytes_observation |
| voiranime | éligible | provider_unreachable | non observé | run 51832718741 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| voiranime-homes | éligible | provider_unreachable | non observé | run 51832718734 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| voiranime-rip | éligible | provider_unreachable | non observé | run 51832718712 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| vostfree | éligible | provider_unreachable | non observé | run 51826159933 : transport_inconclusive_replay | transport_inconclusive | non lancé | replay_observation_with_residential_transport |
| wookafr | éligible | healthy | degraded (0 flux) | run 51826159881 : bounded_learning_repair | reconstructed_candidate_not_playable | lancé | repair_candidate_stream_extraction_before_new_bounded_repair |

## Sources

- File de récupération : census `51781261299`.
- Observations live : `automation/disabled-recovery-observations.json`.
- Aucune activation, réparation ou publication n'est déclenchée par cette vue.

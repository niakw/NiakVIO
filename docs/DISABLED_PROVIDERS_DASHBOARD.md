# Tableau de bord — providers désactivés

Vue en lecture seule générée par `scripts/build_disabled_providers_dashboard.py`.
Aucune autorité de preuve, d'exécution, de mutation ou de publication.

## Résumé

- Providers désactivés actuels : 2.
- Entrées dans la file d'observation des octets désactivés : 24.
- Providers avec une observation live enregistrée : 3.
- Providers désactivés actuels avec preuve de lecture : 0.

## Providers désactivés actuels

| Provider | État | Preuve | Blocage | Prochain run |
|---|---|---|---|---|
| videasy | disabled | aucune preuve de lecture ; SHA fichier=171067a77cdd ; statut=live_unverified | upstream_shutdown | disabled_lifecycle_review_at_purge_after |
| hdfull | disabled | aucune preuve de lecture ; SHA fichier=3a76641949ba ; statut=pending_learning | operator_secrets_required | operator_supplies_github_secrets_then_onboarding_quick_lab |

## File d'observation des octets désactivés

| Provider | Statut file | Dernière observation | Blocage | Prochain run |
|---|---|---|---|---|
| 4khdhub | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| allwish | éligible | run 51816152141 : candidate_baseline_replay | repair_remained_on_disabled_baseline | diagnose_baseline_replay_before_any_learning_repair |
| anime-ultime | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| animekai | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| animesalt | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| animesultra | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| animevostfr | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| chillflix | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| coflix | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| flemmix | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| kehflix | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| moviebox | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| moviesmod | éligible | run 51818921062 : transport_inconclusive_replay | transport_inconclusive | replay_observation_with_residential_transport |
| persianstremio | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| playimdb | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| uhdmovies | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| vidfast | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| vidlove | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| vidrock | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| voiranime | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| voiranime-homes | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| voiranime-rip | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| vostfree | éligible | aucune observation enregistrée | last_census_issue_requires_observation | schedule_bounded_disabled_bytes_observation |
| wookafr | éligible | run 51815216819 : cross_fixture_payload_conflict | cross_fixture_duplicate_duration | repair_candidate_with_distinct_identity_bound_streams |

## Sources

- File de récupération : census `51781261299`.
- Observations live : `automation/disabled-recovery-observations.json`.
- Aucune activation, réparation ou publication n'est déclenchée par cette vue.

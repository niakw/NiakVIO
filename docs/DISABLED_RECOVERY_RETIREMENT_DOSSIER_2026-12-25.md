# Dossier de revue — retrait proposé de 23 actifs historiques

Vue en lecture seule générée par `scripts/build_disabled_recovery_retirement_dossier.py`.
Aucune suppression n'est effectuée. Chaque retrait reste une proposition à valider par l'opérateur.
Les octets archivés restent conservés pour une restauration réversible.

## Résumé

- Candidats au retrait proposé : 23.
- Exclu de ce lot : `wookafr`.
- Suppression effectuée : non.
- Réversible : oui, conservation des octets dans l'archive.

## Décision par provider

| Provider | Dernière observation | Santé | Cause census | Purge après | Asset | Archive |
|---|---|---|---|---|---|---|
| `4khdhub` | run 51833017810 : transport_inconclusive_replay | unavailable | provider_network_zero_result×2 | 2026-11-21 | `provider-disabled/4khdhub--nuvio--058e908353d2a4ca.js` | archived-provider-old |
| `allwish` | run 51833020287 : observation_only_historical_asset | no_streams | provider_network_zero_result×2 | 2026-11-21 | `provider-disabled/allwish--nuvio--1a55b42d0d48d4c9.js` | archived-provider-old |
| `anime-ultime` | run 51833264708 : observation_only_historical_asset | degraded | provider_network_http_error | 2026-11-21 | `provider-disabled/anime-ultime--nuvio--194ceccc97e8e190.js` | archived-provider-old |
| `animekai` | run 51832716231 : transport_inconclusive_replay | provider_unreachable | timeout | 2026-11-21 | `provider-disabled/animekai--nuvio--0b9bd954c4bdaaf2.js` | archived-provider-old |
| `animesalt` | run 51832716031 : transport_inconclusive_replay | provider_unreachable | provider_waf_challenge | 2026-11-21 | `provider-disabled/animesalt--nuvio--44aba458ef5b5f16.js` | archived-provider-old |
| `animesultra` | run 51833258657 : transport_inconclusive_replay | provider_unreachable | provider_network_zero_result | 2026-11-21 | `provider-disabled/animesultra--nuvio--05480abea4c9b5ef.js` | archived-provider-old |
| `animevostfr` | run 51833261691 : transport_inconclusive_replay | provider_unreachable | provider_network_zero_result | 2026-11-21 | `provider-disabled/animevostfr--nuvio--21f3cecf7f899d69.js` | archived-provider-old |
| `chillflix` | run 51832716304 : observation_only_historical_asset | no_streams | provider_waf_challenge×2 | 2026-11-23 | `provider-disabled/chillflix--nuvio--099c07b44004acb1.js` | archived-provider-old |
| `coflix` | run 51833022523 : transport_inconclusive_replay | unavailable | timeout×2 | 2026-11-21 | `provider-disabled/coflix--nuvio--529ffdd5019697e5.js` | archived-provider-old |
| `flemmix` | run 51832716351 : observation_only_historical_asset | no_streams | provider_waf_challenge×2 | 2026-11-21 | `provider-disabled/flemmix--nuvio--64cc62c9ee2e2259.js` | archived-provider-old |
| `kehflix` | run 51832716263 : transport_inconclusive_replay | blocked | provider_network_http_error×3 | 2026-11-21 | `provider-disabled/kehflix--nuvio--267a1fd010cfcbcd.js` | archived-provider-old |
| `moviebox` | run 51833024724 : observation_only_historical_asset | no_streams | provider_network_zero_result×2 | 2026-11-21 | `provider-disabled/moviebox--nuvio--003b4b9ac7533e08.js` | archived-provider-old |
| `moviesmod` | run 51833026809 : transport_inconclusive_replay | unavailable | provider_network_http_error×2 | 2026-11-21 | `provider-disabled/moviesmod--nuvio--1dd3cc8e0719e4ce.js` | archived-provider-old |
| `persianstremio` | run 51832716253 : transport_inconclusive_replay | unavailable | provider_network_http_error×2 | 2026-11-21 | `provider-disabled/persianstremio--nuvio--3d215d8223a9865c.js` | archived-provider-old |
| `playimdb` | run 51833252464 : observation_only_historical_asset | no_streams | provider_network_zero_result×2 | 2026-11-21 | `provider-disabled/playimdb--nuvio--29e453fba63f0d4e.js` | archived-provider-old |
| `uhdmovies` | run 51832716331 : transport_inconclusive_replay | unavailable | provider_waf_challenge | 2026-11-21 | `provider-disabled/uhdmovies--nuvio--2288620ddd544268.js` | archived-provider-old |
| `vidfast` | run 51833029073 : transport_inconclusive_replay | blocked | provider_network_http_error×2 | 2026-11-21 | `provider-disabled/vidfast--nuvio--1a686ba7ae9ea71a.js` | archived-provider-old |
| `vidlove` | run 51832718793 : transport_inconclusive_replay | unavailable | provider_network_exception×2 | 2026-11-21 | `provider-disabled/vidlove--nuvio--07c545c2905cda0f.js` | archived-provider-old |
| `vidrock` | run 51833255596 : observation_only_historical_asset | no_streams | provider_network_zero_result×2 | 2026-11-21 | `provider-disabled/vidrock--nuvio--4176371e61a1bcde.js` | archived-provider-old |
| `voiranime` | run 51832718741 : transport_inconclusive_replay | provider_unreachable | provider_network_exception | 2026-11-21 | `provider-disabled/voiranime--nuvio--1e28736b3a1005e6.js` | archived-provider-old |
| `voiranime-homes` | run 51832718734 : transport_inconclusive_replay | provider_unreachable | provider_network_http_error | 2026-11-21 | `provider-disabled/voiranime-homes--nuvio--17c1538d0c1a1849.js` | archived-provider-old |
| `voiranime-rip` | run 51832718712 : transport_inconclusive_replay | provider_unreachable | provider_network_http_error | 2026-11-21 | `provider-disabled/voiranime-rip--nuvio--4fd3c2513e079a78.js` | archived-provider-old |
| `vostfree` | run 51833249466 : transport_inconclusive_replay | provider_unreachable | provider_waf_challenge | 2026-11-21 | `provider-disabled/vostfree--nuvio--0e795114020104ae.js` | archived-provider-old |

## Procédure de retrait réversible (après validation opérateur)

1. Relire la décision, la preuve d'observation et la cause du census pour chaque entrée.
2. Conserver les octets et leur SHA-256 dans l'archive historique ; ne supprimer aucun fichier.
3. Mettre à jour le registre de cycle de vie avec la décision signée, sans réactivation ni publication.
4. Rejouer les contrôles de lecture seule (`audit_disabled_recovery_queue.py`, tests de cycle de vie).

## Sources

- Plan de clôture : `automation/disabled-recovery-historical-closure.json`.
- File : `automation/provider-disabled-recovery-queue.json`.
- Cycle de vie : `automation/provider-disabled-lifecycle.json`.

# NiakVIO — difficulté estimée par provider

Source census: `50370904475` / `7a5975887de14b695e42d21313b6433e362ebb4e`.
98 recensés; 82 testés à ce census; 1 FULL OK conservés; **0 nouvelle réparation fonctionnelle certifiée**.

Note 1/10 = facile; 10/10 = complexe/bloqué. Diagnostic interne uniquement, aucune autorisation de mutation/publication.
Les compteurs Repair sont des observations historiques, pas le nombre de tentatives indépendantes.

## Qualification prioritaire (dix cas)

| Provider | Note | État | Action |
|---|---:|---|---|
| castle | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| hindmoviez | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| kurage | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| mugiwarastream | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| neko-sama | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| purstream | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| webflix | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| french-manga | 5/10 | CANDIDATE OK | strict-playback-replay |
| fsharetv | 4/10 | CHAIN REACHED | strict-playback-replay |

## Catalogue complet

| Provider | Note | Confiance | Statut | Panne principale | Action |
|---|---:|---|---|---|---|
| meowtv | 1/10 | faible | FULL OK | none | monitor-only |
| castle | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams×2 | strict-playback-replay |
| hindmoviez | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams×2 | strict-playback-replay |
| kurage | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| mugiwarastream | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| neko-sama | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| purstream | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams×2 | strict-playback-replay |
| webflix | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| fsharetv | 4/10 | élevée | CHAIN REACHED | provider_network_zero_result | strict-playback-replay |
| 67movies | 5/10 | élevée | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| french-manga | 5/10 | élevée | CANDIDATE OK | timeout | strict-playback-replay |
| frenchstream | 5/10 | élevée | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| anidb | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result | player-continuation |
| flixhq | 6/10 | moyenne | CHAIN REACHED | timeout×2 | player-continuation |
| hianime | 6/10 | moyenne | CHAIN REACHED | timeout | player-continuation |
| moiflix | 6/10 | moyenne | CHAIN REACHED | provider_network_http_error×2 | player-continuation |
| nakios | 6/10 | moyenne | CHAIN REACHED | provider_network_http_error, provider_network_zero_result | player-continuation |
| primewire | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2 | player-continuation |
| rarefilmm | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result | player-continuation |
| reanime-to | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result | player-continuation |
| anime-sama | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| corsflix | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| documentary-area | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| film-a-revoir | 7/10 | moyenne | CHAIN REACHED | provider_waf_challenge | transport-differential |
| frembed | 7/10 | élevée | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| latestmovies | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| movish | 7/10 | moyenne | CHAIN REACHED | provider_network_http_error×2, timeout | player-continuation |
| neonflix | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result, timeout, provider_network_http_error | player-continuation |
| skstream | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error, provider_network_zero_result | backend-route-contract |
| vidlink | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2 | player-continuation |
| vuflix | 7/10 | moyenne | CHAIN REACHED | timeout×3 | player-continuation |
| zone-streaming | 7/10 | moyenne | CHAIN REACHED | timeout×2, provider_network_zero_result | player-continuation |
| anikototv | 8/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| anisama | 8/10 | moyenne | DISABLED | provider_returned_streams | disabled-rediscovery |
| boredflix | 8/10 | moyenne | CHAIN REACHED | timeout×2, provider_waf_challenge | transport-differential |
| fawesome | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| movix-fr | 8/10 | moyenne | CHAIN REACHED | timeout×2, provider_network_zero_result | player-continuation |
| papadustream | 8/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2, provider_waf_challenge | transport-differential |
| shuttletv | 8/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| stigstream | 8/10 | moyenne | CHAIN REACHED | provider_waf_challenge×3 | transport-differential |
| watchott | 8/10 | moyenne | ROUTE PROVEN | provider_network_http_error×2, provider_network_zero_result | backend-route-contract |
| youtitou | 8/10 | moyenne | NO PROOF | provider_network_zero_result | lookup-to-player |
| zone-telechargement | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| french-anime | 9/10 | moyenne | NO PROOF | provider_waf_challenge | transport-differential |
| kidraz | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| moviebite | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| neobam | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| overlook | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| pstream | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| vidrock | 9/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| 1jour1film0626 | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| 4khdhub | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| allwish | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| aniflix-uno | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| anime-ultime | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| animejlprovider | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| animekai | 10/10 | moyenne | DISABLED | provider_network_exception | disabled-rediscovery |
| animeonsen | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| animesalt | 10/10 | moyenne | DISABLED | provider_waf_challenge | disabled-rediscovery |
| animesama-co | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animesultra | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animevostfr | 10/10 | moyenne | DISABLED | provider_network_exception | disabled-rediscovery |
| arrowtv | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| chillflix | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| cinegram | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| cinemabz | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | provider_network_exception×3 | transport-differential |
| cinetimes | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| coflix | 10/10 | moyenne | DISABLED | provider_network_http_error×3 | disabled-rediscovery |
| dulourd | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| emnexmovies | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | provider_network_exception×3 | transport-differential |
| fexini | 10/10 | moyenne | NO PROOF | provider_waf_challenge×3 | transport-differential |
| flemmix | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| flixer | 10/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| franime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| fullanime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| hexa | 10/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| ihavenotv | 10/10 | moyenne | NO PROOF | provider_waf_challenge×2 | transport-differential |
| kehflix | 10/10 | moyenne | DISABLED | provider_network_http_error×3 | disabled-rediscovery |
| moviebox | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| movieshunt | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| moviesmod | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| persianstremio | 10/10 | moyenne | DISABLED | provider_network_http_error×2 | disabled-rediscovery |
| playimdb | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| rivestream-app | 10/10 | faible | HARNESS/ENV BLOCKED | provider_waf_challenge×3 | transport-differential |
| rivestream-ru | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | timeout×3 | transport-differential |
| showbox | 10/10 | faible | HARNESS/ENV BLOCKED | provider_waf_challenge×2 | transport-differential |
| uhdmovies | 10/10 | moyenne | DISABLED | provider_waf_challenge | disabled-rediscovery |
| videasy | 10/10 | moyenne | REGRESSION PROVIDER | provider_network_exception×2 | transport-differential |
| vidfast | 10/10 | moyenne | DISABLED | provider_network_http_error×2 | disabled-rediscovery |
| vidlove | 10/10 | moyenne | DISABLED | provider_network_exception×2 | disabled-rediscovery |
| voiranime | 10/10 | moyenne | DISABLED | provider_network_exception | disabled-rediscovery |
| voiranime-homes | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| voiranime-rip | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| voirserie | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| vostfree | 10/10 | moyenne | DISABLED | provider_waf_challenge | disabled-rediscovery |
| watch-cartoon-online | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| waveanime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| wookafr | 10/10 | moyenne | DISABLED | provider_network_http_error×2 | disabled-rediscovery |

## Mécanismes et critères de validation

**monitor-only** : Refresh saved proof on exact bytes and official native client; historical FULL OK is not a new repair.

**strict-playback-replay** : Pin parent and candidate, rematerialize and test two different works, all lanes, episode identity, HLS/audio/language/quality, and actual Android TV decoding.

**player-continuation** : Use positive player response and sanitized HTTP shape as the causal anchor; generate a new Brain continuation Bloc only on evidence gain; reject repeated failed fingerprints.

**backend-route-contract** : Compare backend, request roles, HTTP/TLS/WAF, cookies/headers and redirect timings; 2xx/route proof never implies terminal media.

**lookup-to-player** : Trace search, detail, source and player by role-attributed deltas; mutate only when next stage is reached and replay exact bytes.

**transport-differential** : Compare DNS/TLS/WAF/timeout, browser, residential transport and Android OkHttp; separate environment blocks without weakening checks.

**disabled-rediscovery** : Keep disabled pending current-byte, identity-safe, decoded media evidence across all declared lanes.

Aucun score ne prouve la lecture. Exiger mutation Brain, compilation, application, bytes rematérialisés, identité, épisodes, qualité, audio, sous-titres, lecteur natif et non-régression.

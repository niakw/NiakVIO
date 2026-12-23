# NiakVIO — difficulté estimée par provider

Source census: `51309765734` / `d852c9ad8f6229344ea8f409e4aa1451dec66f55`.
76 recensés; 21 testés à ce census; 41 FULL OK conservés; **0 nouvelle réparation fonctionnelle certifiée**.

Note 1/10 = facile; 10/10 = complexe/bloqué. Diagnostic interne uniquement, aucune autorisation de mutation/publication.
Les compteurs Repair sont des observations historiques, pas le nombre de tentatives indépendantes.

## Qualification prioritaire (dix cas)

| Provider | Note | État | Action |
|---|---:|---|---|
| french-manga | 5/10 | CANDIDATE OK | strict-playback-replay |

## Catalogue complet

| Provider | Note | Confiance | Statut | Panne principale | Action |
|---|---:|---|---|---|---|
| 67movies | 1/10 | faible | FULL OK | timeout | monitor-only |
| anidb | 1/10 | faible | FULL OK | none | monitor-only |
| anikototv | 1/10 | faible | FULL OK | none | monitor-only |
| anime-sama | 1/10 | faible | FULL OK | none | monitor-only |
| animesama-co | 1/10 | faible | FULL OK | none | monitor-only |
| anisama | 1/10 | faible | FULL OK | none | monitor-only |
| boredflix | 1/10 | faible | FULL OK | none | monitor-only |
| castle | 1/10 | faible | FULL OK | none | monitor-only |
| cinemabz | 1/10 | faible | FULL OK | none | monitor-only |
| corsflix | 1/10 | faible | FULL OK | none | monitor-only |
| flixhq | 1/10 | faible | FULL OK | none | monitor-only |
| frembed | 1/10 | faible | FULL OK | none | monitor-only |
| frenchstream | 1/10 | faible | FULL OK | provider_network_http_error | monitor-only |
| fsharetv | 1/10 | faible | FULL OK | none | monitor-only |
| hianime | 1/10 | faible | FULL OK | none | monitor-only |
| hindmoviez | 1/10 | faible | FULL OK | none | monitor-only |
| kurage | 1/10 | faible | FULL OK | none | monitor-only |
| latestmovies | 1/10 | faible | FULL OK | none | monitor-only |
| meowtv | 1/10 | faible | FULL OK | none | monitor-only |
| moviebite | 1/10 | faible | FULL OK | none | monitor-only |
| movieshunt | 1/10 | faible | FULL OK | none | monitor-only |
| movix-fr | 1/10 | faible | FULL OK | provider_network_zero_result | monitor-only |
| movy | 1/10 | faible | FULL OK | none | monitor-only |
| mugiwarastream | 1/10 | faible | FULL OK | none | monitor-only |
| nakios | 1/10 | faible | FULL OK | provider_zero_before_provider_network | monitor-only |
| neko-sama | 1/10 | faible | FULL OK | none | monitor-only |
| neonflix | 1/10 | faible | FULL OK | none | monitor-only |
| overlook | 1/10 | faible | FULL OK | none | monitor-only |
| papadustream | 1/10 | faible | FULL OK | none | monitor-only |
| primewire | 1/10 | faible | FULL OK | timeout | monitor-only |
| pstream | 1/10 | faible | FULL OK | provider_network_http_error, provider_network_zero_result | monitor-only |
| purstream | 1/10 | faible | FULL OK | none | monitor-only |
| rivestream-app | 1/10 | faible | FULL OK | none | monitor-only |
| rivestream-ru | 1/10 | faible | FULL OK | none | monitor-only |
| shuttletv | 1/10 | faible | FULL OK | timeout | monitor-only |
| skstream | 1/10 | faible | FULL OK | provider_network_zero_result | monitor-only |
| stigstream | 1/10 | faible | FULL OK | none | monitor-only |
| streamzo | 1/10 | faible | FULL OK | none | monitor-only |
| vidlink | 1/10 | faible | FULL OK | none | monitor-only |
| vuflix | 1/10 | faible | FULL OK | provider_network_http_error×2 | monitor-only |
| webflix | 1/10 | faible | FULL OK | none | monitor-only |
| french-manga | 5/10 | élevée | CANDIDATE OK | timeout | strict-playback-replay |
| moiflix | 6/10 | moyenne | CHAIN REACHED | provider_network_http_error×2 | player-continuation |
| documentary-area | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| movish | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2, provider_network_http_error | player-continuation |
| zone-streaming | 7/10 | moyenne | CHAIN REACHED | timeout×2, provider_network_zero_result | player-continuation |
| aniflix-uno | 8/10 | moyenne | NO PROOF | timeout | lookup-to-player |
| fawesome | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| rarefilmm | 8/10 | moyenne | NO PROOF | provider_network_zero_result | lookup-to-player |
| watchott | 8/10 | moyenne | ROUTE PROVEN | provider_network_http_error×2, provider_network_zero_result | backend-route-contract |
| youtitou | 8/10 | moyenne | NO PROOF | provider_network_zero_result | lookup-to-player |
| zone-telechargement | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| animejlprovider | 9/10 | moyenne | NO PROOF | timeout | lookup-to-player |
| kidraz | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| neobam | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| 1jour1film0626 | 10/10 | faible | HARNESS MISMATCH | timeout×2, provider_waf_challenge | transport-differential |
| animeonsen | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| arrowtv | 10/10 | moyenne | NO PROOF | timeout×3 | lookup-to-player |
| cinegram | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| cinetimes | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| dulourd | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| emnexmovies | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | provider_network_http_error×3 | transport-differential |
| fexini | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| film-a-revoir | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| flixer | 10/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| franime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| french-anime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| fullanime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| hexa | 10/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| ihavenotv | 10/10 | moyenne | NO PROOF | provider_waf_challenge×2 | transport-differential |
| reanime-to | 10/10 | faible | HARNESS/ENV BLOCKED | provider_waf_challenge | transport-differential |
| showbox | 10/10 | faible | HARNESS/ENV BLOCKED | provider_waf_challenge×2 | transport-differential |
| videasy | 10/10 | moyenne | REGRESSION PROVIDER | provider_network_exception×2 | transport-differential |
| voirserie | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| watch-cartoon-online | 10/10 | moyenne | NO PROOF | timeout×3 | lookup-to-player |
| waveanime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |

## Mécanismes et critères de validation

**monitor-only** : Refresh saved proof on exact bytes and official native client; historical FULL OK is not a new repair.

**strict-playback-replay** : Pin parent and candidate, rematerialize and test two different works, all lanes, episode identity, HLS/audio/language/quality, and actual Android TV decoding.

**player-continuation** : Use positive player response and sanitized HTTP shape as the causal anchor; generate a new Brain continuation Bloc only on evidence gain; reject repeated failed fingerprints.

**backend-route-contract** : Compare backend, request roles, HTTP/TLS/WAF, cookies/headers and redirect timings; 2xx/route proof never implies terminal media.

**lookup-to-player** : Trace search, detail, source and player by role-attributed deltas; mutate only when next stage is reached and replay exact bytes.

**transport-differential** : Compare DNS/TLS/WAF/timeout, browser, residential transport and Android OkHttp; separate environment blocks without weakening checks.

**disabled-rediscovery** : Keep disabled pending current-byte, identity-safe, decoded media evidence across all declared lanes.

Aucun score ne prouve la lecture. Exiger mutation Brain, compilation, application, bytes rematérialisés, identité, épisodes, qualité, audio, sous-titres, lecteur natif et non-régression.

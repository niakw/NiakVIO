# NiakVIO — difficulté estimée par provider

Source : census `46712582326` à `3a0b0564784356c4c2354217f979fbd10126606d`. **111 providers**, 87 testés dans ce census ; 6 FULL OK conservés ; **0 nouvelle réparation fonctionnelle certifiée**.

La note interne va de 1 à 10. C'est une estimation de difficulté, non une certitude ni une permission de publier. Les observations Repair historiques ne correspondent pas forcément au nombre de tentatives indépendantes. Les blocages réseau et de harness sont séparés des défauts de code provider.

## Lot de 10 — qualification prioritaire

| Provider | Note | État observé | Suite ciblée |
|---|---:|---|---|
| cinematheque-de-bretagne | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| kurage | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| neko-sama | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| purstream | 3/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| papadustream | 4/10 | PROOF REFRESH REQUIRED | strict-playback-replay |
| fsharetv | 4/10 | CHAIN REACHED | strict-playback-replay |
| french-manga | 4/10 | CANDIDATE OK | strict-playback-replay |
| zone-streaming | 6/10 | REGRESSION PROVIDER JS | strict-playback-replay |
| 67movies | 5/10 | NO PROOF | strict-playback-replay |
| frenchstream | 5/10 | NO PROOF | strict-playback-replay |

## Toutes les notes, par difficulté croissante

| Provider | Note | Confiance | Statut | Panne principale | Action |
|---|---:|---|---|---|---|
| castle | 1/10 | faible | FULL OK | none | monitor-only |
| hindmoviez | 1/10 | faible | FULL OK | none | monitor-only |
| internet-archive | 1/10 | faible | FULL OK | none | monitor-only |
| meowtv | 1/10 | faible | FULL OK | none | monitor-only |
| mugiwarastream | 1/10 | faible | FULL OK | none | monitor-only |
| webflix | 1/10 | faible | FULL OK | none | monitor-only |
| cinematheque-de-bretagne | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| kurage | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| neko-sama | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams | strict-playback-replay |
| purstream | 3/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams×2 | strict-playback-replay |
| french-manga | 4/10 | élevée | CANDIDATE OK | provider_returned_streams | strict-playback-replay |
| fsharetv | 4/10 | élevée | CHAIN REACHED | provider_network_zero_result | strict-playback-replay |
| papadustream | 4/10 | moyenne | PROOF REFRESH REQUIRED | provider_returned_streams×3 | strict-playback-replay |
| 67movies | 5/10 | élevée | NO PROOF | provider_network_zero_result×3 | strict-playback-replay |
| frenchstream | 5/10 | élevée | NO PROOF | provider_network_zero_result×3 | strict-playback-replay |
| nakios | 5/10 | moyenne | CHAIN REACHED | timeout, provider_network_zero_result | player-continuation |
| primewire | 5/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2 | player-continuation |
| anidb | 6/10 | moyenne | CHAIN REACHED | timeout | player-continuation |
| corsflix | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| film-a-revoir | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result | player-continuation |
| flixhq | 6/10 | moyenne | CHAIN REACHED | timeout×2 | player-continuation |
| hianime | 6/10 | moyenne | CHAIN REACHED | timeout | player-continuation |
| moiflix | 6/10 | moyenne | ROUTE PROVEN | provider_network_http_error×2 | backend-route-contract |
| rarefilmm | 6/10 | moyenne | CHAIN REACHED | provider_network_http_error | player-continuation |
| reanime-to | 6/10 | moyenne | CHAIN REACHED | timeout | player-continuation |
| showbox | 6/10 | moyenne | CHAIN REACHED | provider_network_http_error×2 | player-continuation |
| vidlink | 6/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2 | player-continuation |
| zone-streaming | 6/10 | moyenne | REGRESSION PROVIDER JS | provider_network_zero_result×2, provider_returned_streams | strict-playback-replay |
| anikototv | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| anime-sama | 7/10 | moyenne | REGRESSION PROVIDER | timeout | lookup-to-player |
| boredflix | 7/10 | moyenne | CHAIN REACHED | timeout×3 | player-continuation |
| cinemabz | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| documentary-area | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| frembed | 7/10 | élevée | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| latestmovies | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| movix-fr | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×2, timeout | player-continuation |
| neonflix | 7/10 | moyenne | CHAIN REACHED | provider_network_zero_result×3 | player-continuation |
| skstream | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error, provider_network_zero_result | backend-route-contract |
| vuflix | 7/10 | moyenne | CHAIN REACHED | timeout×3 | player-continuation |
| youtitou | 7/10 | moyenne | ROUTE PROVEN | provider_network_http_error | backend-route-contract |
| fawesome | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| movish | 8/10 | moyenne | CHAIN REACHED | provider_waf_challenge×3 | transport-differential |
| sadisflix | 8/10 | moyenne | DISABLED | provider_returned_streams, timeout | disabled-rediscovery |
| shuttletv | 8/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| stigstream | 8/10 | moyenne | CHAIN REACHED | provider_waf_challenge×3 | transport-differential |
| streamzo | 8/10 | faible | DISABLED | provider_returned_streams×3 | disabled-rediscovery |
| topcartoons | 8/10 | faible | DISABLED | provider_returned_streams×2 | disabled-rediscovery |
| voiranime-homes | 8/10 | moyenne | DISABLED | provider_returned_streams | disabled-rediscovery |
| watchott | 8/10 | moyenne | ROUTE PROVEN | provider_network_http_error×2, provider_network_zero_result | backend-route-contract |
| wookafr | 8/10 | moyenne | DISABLED | provider_network_http_error, provider_returned_streams | disabled-rediscovery |
| zone-telechargement | 8/10 | moyenne | NO PROOF | provider_network_zero_result×2 | lookup-to-player |
| anisama | 9/10 | moyenne | NO PROOF | timeout | lookup-to-player |
| desiflix | 9/10 | faible | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| flixer | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| french-anime | 9/10 | moyenne | NO PROOF | provider_waf_challenge | transport-differential |
| hexa | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| kidraz | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| moviebite | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| neobam | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| overlook | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| pstream | 9/10 | moyenne | NO PROOF | provider_network_zero_result×3 | lookup-to-player |
| vidrock | 9/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| 1jour1film0626 | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| 4khdhub | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| allanime | 10/10 | faible | DISABLED | provider_network_zero_result | disabled-rediscovery |
| allwish | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| aniflix-uno | 10/10 | moyenne | NO PROOF | provider_waf_challenge | transport-differential |
| anime-ultime | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| animejlprovider | 10/10 | moyenne | NO PROOF | provider_waf_challenge | transport-differential |
| animekai | 10/10 | moyenne | DISABLED | provider_network_exception | disabled-rediscovery |
| animeonsen | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| animesalt | 10/10 | moyenne | DISABLED | provider_waf_challenge | disabled-rediscovery |
| animesama-co | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animesultra | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animetsu | 10/10 | faible | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animevost-fr | 10/10 | faible | DISABLED | provider_network_zero_result | disabled-rediscovery |
| animevostfr | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| arrowtv | 10/10 | moyenne | NO PROOF | provider_waf_challenge×3 | transport-differential |
| chillflix | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| cinegram | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| cinetimes | 10/10 | moyenne | NO PROOF | provider_waf_challenge×2 | transport-differential |
| coflix | 10/10 | moyenne | DISABLED | provider_network_http_error×3 | disabled-rediscovery |
| dulourd | 10/10 | moyenne | NO PROOF | provider_waf_challenge×2 | transport-differential |
| emnexmovies | 10/10 | moyenne | NO PROOF | provider_network_http_error×3 | lookup-to-player |
| fexini | 10/10 | moyenne | NO PROOF | provider_waf_challenge×3 | transport-differential |
| flemmix | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| franime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| fullanime | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge | transport-differential |
| ihavenotv | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| kehflix | 10/10 | moyenne | DISABLED | provider_network_http_error×3 | disabled-rediscovery |
| mallumv | 10/10 | faible | DISABLED | provider_network_zero_result | disabled-rediscovery |
| moviebox | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| movieshunt | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| moviesmod | 10/10 | moyenne | DISABLED | provider_waf_challenge×2 | disabled-rediscovery |
| movy | 10/10 | faible | DISABLED | provider_network_http_error×3 | disabled-rediscovery |
| persianstremio | 10/10 | moyenne | DISABLED | provider_network_http_error×2 | disabled-rediscovery |
| playimdb | 10/10 | moyenne | DISABLED | provider_network_zero_result×2 | disabled-rediscovery |
| rivestream-app | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | provider_network_http_error×3 | transport-differential |
| rivestream-ru | 10/10 | moyenne | PROVIDER NETWORK BLOCKED | provider_network_exception×3 | transport-differential |
| sekai | 10/10 | faible | DISABLED | provider_network_http_error | disabled-rediscovery |
| uhdmovies | 10/10 | moyenne | DISABLED | provider_network_zero_result | disabled-rediscovery |
| videasy | 10/10 | moyenne | REGRESSION PROVIDER | provider_network_exception×2 | transport-differential |
| vidfast | 10/10 | moyenne | DISABLED | provider_network_http_error×2 | disabled-rediscovery |
| vidlove | 10/10 | moyenne | DISABLED | provider_network_exception×2 | disabled-rediscovery |
| voiranime | 10/10 | moyenne | DISABLED | provider_network_exception | disabled-rediscovery |
| voiranime-rip | 10/10 | moyenne | DISABLED | provider_network_http_error | disabled-rediscovery |
| voirserie | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×2 | transport-differential |
| vostfree | 10/10 | moyenne | DISABLED | provider_waf_challenge | disabled-rediscovery |
| watch-cartoon-online | 10/10 | faible | HARNESS MISMATCH | provider_waf_challenge×3 | transport-differential |
| waveanime | 10/10 | moyenne | NO PROOF | provider_waf_challenge | transport-differential |
| yflix | 10/10 | faible | DISABLED | provider_network_exception×2 | disabled-rediscovery |

## Stratégie par famille

**monitor-only** : Rafraîchir les preuves conservées sur les bytes exacts et le lecteur natif; ne pas compter une nouvelle réparation.

**strict-playback-replay** : Épingler parent/candidat et rematérialiser; vérifier identité film/épisode, deux œuvres minimum, toutes les lanes, pistes HLS, sous-titres et décodage Android TV.

**player-continuation** : Comparer le dernier document player 2xx aux appels réellement émis; demander au Brain un Bloc de continuation causal, interdire les empreintes déjà exécutées sans progrès.

**backend-route-contract** : Distinguer backend, endpoint, rôle HTTP, headers/redirect/cookies, WAF; une route ou un HTTP 200 ne valide jamais le lecteur.

**lookup-to-player** : Rejouer les rôles recherche→détail→source→player avec deltas; générer un Bloc seulement si nouvelle preuve au stade suivant puis valider média.

**transport-differential** : Comparer DNS/TLS/WAF/timeout et navigateur/OkHttp/réseau résidentiel, sans enregistrer cookies/tokens; classer comme environnement si reproduction incertaine.

**disabled-rediscovery** : Garder désactivé; nouvelle preuve source-pinned, identité et terminal sur toutes les lanes avant toute réactivation.

Les 6 FULL OK ne sont pas fraîchement revérifiés. Les autres n'entrent en production que sur des bytes exacts et revalidés : génération, compilation, application, rematérialisation, test ciblé, identité, client NuvioTV officiel, média décodé, puis non-régression. Un flux retourné ou un CI vert ne constituent pas une preuve terminale.

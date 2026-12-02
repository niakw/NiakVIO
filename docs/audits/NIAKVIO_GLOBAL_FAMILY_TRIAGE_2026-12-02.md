# NiakVIO — audit de toutes les familles et qualification native rapide

> **Périmètre produit rectifié le 2 décembre 2026** — Les cinémathèques et bibliothèques publiques ne sont pas des providers de streaming. Cinémathèque de Bretagne (France) et Internet Archive (Global) ont été retirés des quatre manifests et du catalogue, puis archivés par le commit [d3b2bfc5](https://github.com/niakw/NiakVIO/commit/d3b2bfc5a63dc728327397dd1aeb991a4b4c2be4). Les observations et le chiffre historique **111 / 6** ci-dessous concernent le census *antérieur* à cette correction ; ils ne sont plus l'inventaire actif. Aucun de ces deux établissements ne doit être repris dans les cohortes Repair/Learning ni compté comme FULL OK produit. Après retrait, le catalogue compte **130 identités dont 72 actives**, et le compteur FULL OK doit être recalculé par un nouveau census source-pinned (Internet Archive était l'un des six historiques). Tests du retrait : [46777610556](https://github.com/niakw/NiakVIO/actions/runs/46777610556) SUCCESS.


Date : 2026-12-02. Source immuable : census 46766520108 / SHA `f930b4e3be8875beafd0a301c866b226b3dcfffb`; plan de familles 46766520108; parent déclencheur `ab866f25550c09f9e72692a0d5c55a6faf26d04f`.

## Verdict observé, non extrapolé
- Inventaire actuel : **111 providers, 6 FULL OK historiques, 0 nouvellement certifié**, 5 PROOF REFRESH REQUIRED, 1 CANDIDATE OK, 21 CHAIN REACHED, 6 ROUTE PROVEN, 23 NO PROOF, 9 HARNESS MISMATCH, 1 PROVIDER JS BROKEN, 2 REGRESSION PROVIDER et 37 DISABLED.
- **28 groupes causaux** couvrent **66 providers distincts** restant à instruire, dans sept familles de traitement; les six FULL OK historiques ne deviennent pas fraîchement certifiés par ce recensement.
- Learning source-pinned `46763472574` (`d8190d3f`) : 10/10 providers traités, **0 proposition provider**, **0 reconstruction**, 1 candidat FrenchStream accepté provisoirement dans un sandbox, strict Lab TV/Desktop/Mobile sans média terminal; 3 cas avec `no_executable_mutation` (french-manga, anikototv, anime-sama). Ne pas confondre workflow SUCCESS et produit FULL OK.
- L'artefact Learning source est `niakvio-brain-learning-state` (id `15550747542`). Aucun des dix providers n'est prouvé réparé.
- Le census `46766520108` inclut des preuves d'extraction provisoires mais aucune nouvelle identité + décodage vidéo natif validée. Les classes HTTP/WAF/timeout sont des symptômes, pas des diagnoses provider.

## Classement complet des 28 lots
| # | Scope | Symptôme dominant | Profondeur | Providers de la famille | Traitement causal |
|---:|---|---|---|---|---|
| 1 | learning | network_zero_result | lookup | fawesome, film-a-revoir, flixer, frenchstream, hexa, kidraz, moviebite, neobam, overlook, pstream, zone-telechargement | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 2 | harness-compatibility | not-applicable | not-applicable | 1jour1film0626, arrowtv, cinegram, cinetimes, dulourd, fexini, franime, fullanime | Client ↔ Core/OkHttp ↔ transport differential; no provider mutation |
| 3 | learning | network_zero_result | chain | cinemabz, frembed, latestmovies, movix-fr, nakios, neonflix | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 4 | learning | timeout | chain | anisama, boredflix, hianime, zone-streaming | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 5 | harness-compatibility | not-applicable | not-applicable | aniflix-uno, animejlprovider, ihavenotv | Client ↔ Core/OkHttp ↔ transport differential; no provider mutation |
| 6 | learning | network_zero_result | chain | fsharetv, rarefilmm, vidlink | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 7 | learning | timeout | chain | anidb, flixhq, reanime-to | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 8 | harness-compatibility | not-applicable | not-applicable | animeonsen, waveanime | Client ↔ Core/OkHttp ↔ transport differential; no provider mutation |
| 9 | learning | network_http_error | lookup | documentary-area, watchott | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 10 | learning | network_http_error | chain | showbox, vuflix | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 11 | learning | network_http_error | lookup | skstream, youtitou | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 12 | learning | provider_network_zero_result | lookup | 67movies, shuttletv | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 13 | terminal-extraction | network_zero_result | chain | corsflix, primewire | Brain player continuation Bloc; require executed terminal media |
| 14 | transport | network_exception | none | rivestream-ru, videasy | DNS/TLS/WAF/HTTP error ownership before any provider mutation |
| 15 | candidate-replay | provider_returned_streams | lookup | french-manga | Strict same-byte replay + source identity + official reader |
| 16 | harness-compatibility | not-applicable | not-applicable | watch-cartoon-online | Client ↔ Core/OkHttp ↔ transport differential; no provider mutation |
| 17 | harness-compatibility | not-applicable | not-applicable | voirserie | Client ↔ Core/OkHttp ↔ transport differential; no provider mutation |
| 18 | learning | waf_challenge | chain | stigstream | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 19 | learning | provider_zero_before_provider_network | none | french-anime | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 20 | learning | timeout | lookup | anime-sama | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 21 | learning | waf_challenge | chain | movish | Brain causal hypotheses, rotated fingerprints, compilation and replay |
| 22 | route-to-terminal | network_http_error | lookup | moiflix | Brain route/episode target → terminal media with exact identity |
| 23 | route-to-terminal | network_http_error | none | anikototv | Brain route/episode target → terminal media with exact identity |
| 24 | transport | network_http_error | none | rivestream-app | DNS/TLS/WAF/HTTP error ownership before any provider mutation |
| 25 | transport | network_http_error | none | emnexmovies | DNS/TLS/WAF/HTTP error ownership before any provider mutation |
| 26 | variant-coverage | none | chain | meowtv | Source pinned audio/subtitles/language/quality variants + official reader |
| 27 | variant-coverage | none | lookup | hindmoviez | Source pinned audio/subtitles/language/quality variants + official reader |
| 28 | variant-coverage | provider_returned_streams | chain | papadustream | Source pinned audio/subtitles/language/quality variants + official reader |

## Lot de 10 — sélectionner le média plutôt que relancer Repair sans mutation
| Ordre | Provider | Statut | Voies déclarées | Stade observé | Rôle |
|---:|---|---|---|---|---|
| 1 | cinematheque-de-bretagne | PROOF REFRESH REQUIRED | movie | movie=chain_reached | Candidat de qualification, aucune lecture certifiée |
| 2 | french-manga | CANDIDATE OK | anime | anime=lookup_only | Candidat de qualification, aucune lecture certifiée |
| 3 | kurage | PROOF REFRESH REQUIRED | anime | anime=lookup_only | Candidat de qualification, aucune lecture certifiée |
| 4 | neko-sama | PROOF REFRESH REQUIRED | anime | anime=chain_reached | Candidat de qualification, aucune lecture certifiée |
| 5 | papadustream | PROOF REFRESH REQUIRED | anime/movie/tv | anime=lookup_only, movie=chain_reached, tv=lookup_only | Candidat de qualification, aucune lecture certifiée |
| 6 | purstream | PROOF REFRESH REQUIRED | movie/tv | movie=chain_reached, tv=chain_reached | Candidat de qualification, aucune lecture certifiée |
| 7 | fsharetv | CHAIN REACHED | movie | movie=chain_reached | Candidat de qualification, aucune lecture certifiée |
| 8 | zone-streaming | CHAIN REACHED | anime/movie/tv | anime=chain_reached, movie=chain_reached, tv=chain_reached | Candidat de qualification, aucune lecture certifiée |
| 9 | meowtv | FULL OK | anime/movie/tv | anime=chain_reached, movie=chain_reached, tv=chain_reached | Contrôle FULL OK historique |
| 10 | mugiwarastream | FULL OK | anime | anime=chain_reached | Contrôle FULL OK historique |

- **Retest de dix** : exact published bytes, chaque voie déclarée et identité, alloue sans modification de provider ni auto-repair. Ne prend pas le statut FULL OK comme résultat de l'essai.
- **Native TV de huit** : huit candidats non-FULL, maximum huit autorisé par le workflow. Client officiel, une fixture canonique à la fois, fallback borné, sidecar identité par SHA de flux, capture pendant Player Activity, inspecter frame réellement visible et non seulement `ready`/1920x1080.
- FshareTV : Quick positif `46710792051` reste provisoire ; Zone-Streaming : extraction observée avec timeout. Ne pas les placer au même niveau de certitude que les six premiers.
- Neko-Sama : `46747254012` contient 32 fixtures anime sans nouveau média vérifié; l'ancienne télémétrie READY ne prouve pas l'affichage.
- Nakios : `PROVIDER JS BROKEN` est une file distincte d'échec de compilation, **pas** un FULL OK facile à valider; analyser dans Brain/Core, ne pas promouvoir.
- Tout blocage natif doit séparer transport/WAF, disponibilité, contradiction d'identité, fixture, client et harness. Aucun bypass des quatre manifests ni publication automatique.
- Si une preuve native est réussie, exiger un second titre/épisode, langues/pistes audio/sous-titres, qualité réellement décodée et non-régression des autres voies avant une classification FULL OK. Un HTTP 200, une URL, une vidéo READY ou un Quick vert ne suffisent pas.

## Comptabilité et autorité
Le déclenchement CI ne prouve ni mutation ni validation; bilan initial : **0 nouvelle réparation FULL OK**. Les sorties run/artifacts doivent être reliées au SHA réel de cette publication et aux bytes natifs indépendants. Les expériences négatives sont conservées dans la mémoire Brain; ne pas relancer un même fingerprint épuisé. Les 4 manifests existants sont intouchés.

# Audit intégral des providers JS NiakVIO — causes et modifications Repair

> **Relevé : 16 décembre 2026.** Dépôt [`niakw/NiakVIO`](https://github.com/niakw/NiakVIO), révision de référence **`d7c5ce34951b69c4229e06d5e31dc7c3560cabbe`** (`main` avant publication du document). **129/129 bundles JS courants** référencés par `provider_catalog.json` ont été ouverts et analysés statiquement (objet `NIAKVIO_PROVIDER_MODEL`, stratégie, famille, API, correctifs `STARTFIX:PROVIDER`, entrée du module). Les autres versions sont inventoriées mais **ne sont pas toutes analysées individuellement**. Census `49887880231` (source SHA `6c7e9b94e5d8ec25f32a6f9afc0f6ae1b03317cf`), distinct de cette révision.

## 1. Résultat déterminant

Le problème de rendement n'est **pas** un simple manque de nouveaux providers ou de liens. La production conserve **71 activés** parmi **129** entrées, **58 désactivés**, et le dernier census examine **98** cas, dont **27 désactivés**. Le rapport source publie **5 FULL OK** et **8 PARTIAL OK** de *réponses média last-observed* ; il ne valide pas 13 lectures natives fraîches. Les cinq FULL diagnostiques Repair sont conservés sans source testée sur ce census et il n'y a **aucune réparation récente certifiée**.

Le dernier bilan Repair enregistré, **run `49675453121`**, a sélectionné **7** providers : **11 mutations générées**, **7 rejets attribués** (`required_category_playable_proof`), **4 progressions exploratoires**, **0 programme *accepté* compilé** et **0 réparation validée**. Ne pas en déduire « aucune mutation n'a compilé » : le compteur vient uniquement de `acceptedProgramCompiledProviders` dans `run_provider_fast_repair.py`.

La conséquence technique : il faut documenter et boucler une **mutation Brain réellement exécutée jusqu'au média**, sans baisser le seuil de preuve. Le nombre de profils/stratégies/commits ne représente pas ce résultat.

## 2. Inventaire de l'ensemble des JS, sans mélanger code courant et archives

| Emplacement | JS observés | Autorité |
|---|---:|---|
| `providers/` | 738 | bundles activés et anciennes versions |
| `provider-disabled/` | 822 | bundles désactivés et versions retenues |
| `provider-old/` | 1302 | archives (non-sources de production) |
| `provider-bases/` | 708 | bases générées/historisées, versionnées séparément |
| `upstream-lkg/` | 122 | archives amont |

**Total des JS des cinq répertoires : 3692.** Les sources actuellement choisies sont les 129 chemins de `provider_catalog.json`; le census en suit 98, tandis que les 31 autres sont désactivés. Le nom d'un `.js` historique ou un test d'un ancien SHA ne donne aucune autorité sur les octets de production.

Les bundles sont majoritairement **minifiés en une seule ligne**, incorporant un `ProviderBase` commun et des wrappers Core. La classification de 129 fichiers donne **33 runtimes providers spécifiques**, **3 `apiRecipe`** (la présence de runtime ou recipe se recoupe potentiellement), **31 familles `unknown`** et **59 providers actifs sans runtime provider spécialisé ni `apiRecipe`**, déclarés au travers du modèle générique. Ce dernier critère n'est **pas** à lui seul une panne, mais signale que le principal propriétaire de la réparation peut être le Brain, le modèle ou le ProviderBase.

**19** providers actifs classés `CHAIN REACHED` dans le dernier census n'ont ni correctif runtime spécifique `STARTFIX:PROVIDER.*.RUNTIME` ni `apiRecipe` dans les bundles lus. C'est un groupe prioritaire pour déterminer si le parser générique a un modèle de la réponse *réellement reçue*, avant de lancer de nouveaux profils heuristiques.

### Vérification des quatre manifests

| Projection | Version | Total | Activés | Désactivés | Incohérences réelles (ID normalisé) |
|---|---|---:|---:|---:|---:|
| `manifest.json` | `5.21.199` | 86 | 44 | 42 | **0** |
| `vf/manifest.json` | `5.21.199` | 62 | 34 | 28 | **0** |
| `no-anime/manifest.json` | `5.21.199` | 65 | 34 | 31 | **0** |
| `vf-no-anime/manifest.json` | `5.21.199` | 40 | 23 | 17 | **0** |

Jointure **insensible à la casse** sur `id`, puis contrôle exact de `filename` et `enabled` contre `provider_catalog.json` : aucune entrée absente, incohérente ou dupliquée. Les IDs tels que `CORSFLIX` et `HINDMOVIEZ` sont volontairement en majuscules et ne représentent pas des providers inconnus.

**Important sur no-anime :** `scripts/generate_language_manifests.py` décrit explicitement un filtre conservateur : exclusion des providers *anime-only* ou nommément orientés anime, **pas** de tous les providers mixtes `movie/tv/anime`. Voir sa fonction `excluded_from_no_anime`. Le maintien de types déclarés `anime` dans quelques fiches mixtes `no-anime` est donc conforme à la politique actuelle ; il ne prouve pas une anomalie de projection. Le contrat fonctionnel du client reste à valider séparément.

### Statuts du census et familles source

| Statut Repair | Effectif |
|---|---:|
| DISABLED HORS CENSUS | 31 |
| DISABLED | 27 |
| NO PROOF | 24 |
| CHAIN REACHED | 20 |
| HARNESS MISMATCH | 8 |
| ROUTE PROVEN | 6 |
| FULL OK | 5 |
| PROVIDER NETWORK BLOCKED | 2 |
| PARTIAL OK | 1 |
| CANDIDATE OK | 1 |
| PROOF REFRESH REQUIRED | 1 |
| HARNESS/ENV BLOCKED | 1 |
| REGRESSION PROVIDER | 1 |
| CLIENT TRANSPORT GAP | 1 |

| Famille source déclarée | Nombre |
|---|---:|
| `catalogue-html-embed` | 55 |
| `unknown` | 31 |
| `catalogue-html` | 19 |
| `tmdb-direct-api` | 6 |
| `catalogue-json-html-detail` | 5 |
| `catalogue-form-html` | 3 |
| `catalogue-form-html-embed` | 3 |
| `stremio-json` | 2 |
| `wordpress-search-episode` | 2 |
| `catalogue-episodes-js` | 1 |
| `signed-player-api` | 1 |
| `dle-full-story` | 1 |

| Stratégie déclarée | Nombre |
|---|---:|
| `mixed_embed_resolver` | 63 |
| `not classified` | 31 |
| `html_scraper` | 25 |
| `api_stream_resolver` | 4 |
| `direct_media` | 3 |
| `official_domain_hub` | 1 |
| `iframe_player` | 1 |
| `quarantined` | 1 |

Les champs structurés sont ceux du modèle de reconstruction et ont été confrontés à l'extraction des JS courants. Une stratégie `mixed_embed_resolver` ne prouve pas qu'elle atteint un fichier média ; une famille `unknown` est une absence de connaissance utilisable, pas une preuve de panne réseau.

## 3. Examen provider par provider — 71 JS actifs

Colonnes : fichier à la **révision auditée** ; `runtime` indique un bloc `PROVIDER.*.RUNTIME` présent, `API` une recette structurée ; « frais » renvoie exclusivement à `testedThisRun` du census, pas au contrôle statique. **Chaque provider dispose d'un diagnostic et d'un prochain propriétaire causal distinct.**

| Provider, JS exact | Famille / Stratégie | Runtime / API | Statut (census) et symptôme | Propriétaire → prochain essai |
|---|---|---|---|---|
| [`castle`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/castle--nuvio--3f3654a35740f41f.js) | `catalogue-json-html-detail` / `api_stream_resolver` | oui / non | **FULL OK** ; none ; frais=non | **Non-régression + lecteur** → replay 2 fixtures sur bytes actuels ; protéger |
| [`hindmoviez`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/hindmoviez--nuvio--af7cb9d6f094761d.js) | `catalogue-form-html` / `direct_media` | oui / non | **FULL OK** ; none ; frais=non | **Non-régression + lecteur** → replay 2 fixtures sur bytes actuels ; protéger |
| [`meowtv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/meowtv--nuvio--eebbd6b82ee1e2f0.js) | `tmdb-direct-api` / `api_stream_resolver` | non / non | **FULL OK** ; none ; frais=non | **Non-régression + lecteur** → replay 2 fixtures sur bytes actuels ; protéger |
| [`mugiwarastream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/mugiwarastream--nuvio--d59e7eeba7ef42fd.js) | `catalogue-json-html-detail` / `mixed_embed_resolver` | oui / non | **FULL OK** ; none ; frais=non | **Non-régression + lecteur** → replay 2 fixtures sur bytes actuels ; protéger |
| [`webflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/webflix--nuvio--58d4a4431416302d.js) | `tmdb-direct-api` / `api_stream_resolver` | oui / non | **FULL OK** ; none ; frais=non | **Non-régression + lecteur** → replay 2 fixtures sur bytes actuels ; protéger |
| [`french-manga`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/french-manga--nuvio--93606a9f3deb0cb8.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | **CANDIDATE OK** ; provider_network_http_error ; frais=oui | **Brain + rematérialisation** → candidate source-pinned → remat → retest |
| [`kurage`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/kurage--nuvio--38a83857fa20c510.js) | `catalogue-html` / `html_scraper` | oui / non | **PROOF REFRESH REQUIRED** ; provider_returned_streams ; frais=oui | **Preuve source/metadata** → preuves titre/S/E d'origine, pas nouveau crawler |
| [`purstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/purstream--nuvio--e3f9887bc1cf7fa4.js) | `tmdb-direct-api` / `official_domain_hub` | non / oui | **PARTIAL OK** ; provider_returned_streams ; frais=non | **Preuve source/metadata** → préserver la voie positive ; preuve identité manquante |
| [`anikototv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/anikototv--nuvio--f263795a836d15b1.js) | `tmdb-direct-api` / `mixed_embed_resolver` | oui / non | **ROUTE PROVEN** ; provider_network_http_error ; frais=oui | **Brain source/parsing** → route prouvée → détail → lecteur → terminal |
| [`anime-sama`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/anime-sama--nuvio--4af002af16a0e6e0.js) | `catalogue-episodes-js` / `mixed_embed_resolver` | oui / non | **ROUTE PROVEN** ; timeout ; frais=oui | **Brain source/parsing** → route prouvée → détail → lecteur → terminal |
| [`documentary-area`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/documentary-area--nuvio--f04dd76a303a4369.js) | `catalogue-html` / `html_scraper` | non / non | **ROUTE PROVEN** ; provider_network_http_error ; frais=oui | **Découverte/autorité** → route prouvée → détail → lecteur → terminal |
| [`neko-sama`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/neko-sama--nuvio--58e973da4e647d2d.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | **ROUTE PROVEN** ; provider_network_http_error ; frais=oui | **Brain source/parsing** → route prouvée → détail → lecteur → terminal |
| [`skstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/skstream--nuvio--7c648e04f4255718.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **ROUTE PROVEN** ; provider_network_http_error, provider_network_zero_result ; frais=oui | **Découverte/autorité** → route prouvée → détail → lecteur → terminal |
| [`watchott`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/watchott--nuvio--01dbbfead68f3f58.js) | `catalogue-html` / `html_scraper` | non / non | **ROUTE PROVEN** ; provider_network_http_error×2, provider_network_zero_result ; frais=oui | **Découverte/autorité** → route prouvée → détail → lecteur → terminal |
| [`boredflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/boredflix--nuvio--5b0957c0a8796eee.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; timeout×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`corsflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/corsflix--nuvio--df68f0ada179f0a8.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×3 ; frais=oui | **Brain player→terminal** → terminal source-pinned et mutation typée |
| [`flixhq`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/flixhq--nuvio--20575e15a7b31caa.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; timeout×2 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`frembed`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/frembed--nuvio--5c5b60217f987efc.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`fsharetv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/fsharetv--nuvio--46aeced455b69cd0.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; provider_network_zero_result ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`hianime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/hianime--nuvio--ba1af6c1492a90f7.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`latestmovies`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/latestmovies--nuvio--291f0fcc5579411b.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`moiflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/moiflix--nuvio--571c1820a3fd8766.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_http_error×2 ; frais=oui | **Brain player→terminal** → terminal source-pinned et mutation typée |
| [`movish`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/movish--nuvio--0e6c0dae1c60a290.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_http_error×2, provider_network_zero_result ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`movix-fr`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/movix-fr--nuvio--1207b21a0de09126.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`nakios`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/nakios--nuvio--62bc8c5f0855fadd.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×2 ; frais=oui | **Brain player→terminal** → terminal source-pinned et mutation typée |
| [`neonflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/neonflix--nuvio--936b45fad957116e.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; timeout×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`papadustream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/papadustream--nuvio--471e86815514d4fa.js) | `catalogue-html-embed` / `html_scraper` | oui / non | **CHAIN REACHED** ; provider_network_zero_result×2, provider_waf_challenge ; frais=oui | **Brain player→terminal** → terminal source-pinned et mutation typée |
| [`primewire`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/primewire--nuvio--dd3ee8f978cf5bfd.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×2 ; frais=oui | **Brain player→terminal** → terminal source-pinned et mutation typée |
| [`rarefilmm`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/rarefilmm--nuvio--653b5aa54d14f3bd.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; provider_network_zero_result ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`reanime-to`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/reanime-to--nuvio--87d80de80554ef18.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; timeout ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`stigstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/stigstream--nuvio--89803db59e335187.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; provider_waf_challenge×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`vidlink`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/vidlink--nuvio--2aa4a7a3988c10cb.js) | `catalogue-html` / `html_scraper` | non / non | **CHAIN REACHED** ; provider_network_zero_result×2 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`vuflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/vuflix--nuvio--f16f36a3b8a85ef7.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; timeout×3 ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`zone-streaming`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/zone-streaming--nuvio--1b57750e4be874a2.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **CHAIN REACHED** ; provider_network_zero_result×2, timeout ; frais=oui | **Découverte/autorité** → autorité fraîche puis player→média |
| [`videasy`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/videasy--nuvio--6785079328093f90.js) | `catalogue-html` / `html_scraper` | non / non | **REGRESSION PROVIDER** ; provider_network_exception×2 ; frais=oui | **Réseau/autorité** → same-fixture ancien/current + différentiel réseau |
| [`1jour1film0626`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/1jour1film0626--nuvio--0cc9a20935de9e91.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge×3 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`anidb`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/anidb--nuvio--46c24815a662c6f6.js) | `catalogue-html` / `html_scraper` | non / non | **CLIENT TRANSPORT GAP** ; provider_network_http_error ; frais=oui | **Harness/Core/Client** → reproduire Nuvio/OkHttp vs navigateur |
| [`animeonsen`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/animeonsen--nuvio--723185706b511b2e.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`cinegram`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/cinegram--nuvio--a936d708b24fdf14.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | **HARNESS MISMATCH** ; provider_waf_challenge ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`cinemabz`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/cinemabz--nuvio--e4c48769ec6252ba.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **PROVIDER NETWORK BLOCKED** ; provider_network_exception×3 ; frais=oui | **Réseau/autorité** → DNS/TLS/HTTP + domaine source actuel |
| [`cinetimes`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/cinetimes--nuvio--af569078bca55daf.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge×2 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`dulourd`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/dulourd--nuvio--8765dd83f3f20862.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge×2 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`emnexmovies`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/emnexmovies--nuvio--46e59e20e826e291.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **PROVIDER NETWORK BLOCKED** ; provider_network_exception×3 ; frais=oui | **Réseau/autorité** → DNS/TLS/HTTP + domaine source actuel |
| [`ihavenotv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/ihavenotv--nuvio--0cecfd1cbb2c617a.js) | `catalogue-html` / `html_scraper` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge×2 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`rivestream-app`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/rivestream-app--nuvio--f2f8bd864f1e67e7.js) | `catalogue-json-html-detail` / `html_scraper` | non / non | **HARNESS/ENV BLOCKED** ; provider_waf_challenge×3 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`watch-cartoon-online`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/watch-cartoon-online--nuvio--57690f5d4399c9fe.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge×3 ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`waveanime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/waveanime--nuvio--7575e797abc2ba52.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **HARNESS MISMATCH** ; provider_waf_challenge ; frais=non | **Harness/Core/Client** → discriminer WAF/harness/client sans patch JS |
| [`67movies`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/67movies--nuvio--e9b5d7053fb797cb.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Brain exploration** → nouvelle route/quête content-specific avant Repair |
| [`aniflix-uno`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/aniflix-uno--nuvio--80451df13c55f5ac.js) | `catalogue-html` / `html_scraper` | non / non | **NO PROOF** ; provider_waf_challenge ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`animejlprovider`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/animejlprovider--nuvio--7971de36c3a5f78a.js) | `catalogue-html` / `html_scraper` | non / non | **NO PROOF** ; provider_waf_challenge ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`arrowtv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/arrowtv--nuvio--eef993ba6b4bedcf.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`fawesome`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/fawesome--nuvio--3ccc1514bb6f547d.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×2 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`fexini`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/fexini--nuvio--97904d9fb92521d0.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`film-a-revoir`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/film-a-revoir--nuvio--286eee48110b9a0c.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`flixer`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/flixer--nuvio--dc9175ec5d225945.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`franime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/franime--nuvio--f0ac9909773fa6c2.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`french-anime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/french-anime--nuvio--6724faff4d264570.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge ; frais=oui | **Brain exploration** → nouvelle route/quête content-specific avant Repair |
| [`frenchstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/frenchstream--nuvio--1bd8205079d4d1d9.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Brain exploration** → nouvelle route/quête content-specific avant Repair |
| [`fullanime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/fullanime--nuvio--6602625011611292.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`hexa`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/hexa--nuvio--f3592e8a1a60e3f8.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`kidraz`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/kidraz--nuvio--10929465d3246620.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`moviebite`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/moviebite--nuvio--0fdfec6b9f3c3e0c.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`neobam`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/neobam--nuvio--761120a493bd73b3.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`overlook`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/overlook--nuvio--6c8de47a81ce35f1.js) | `catalogue-json-html-detail` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`pstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/pstream--nuvio--4cf986637a260041.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`rivestream-ru`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/rivestream-ru--nuvio--fcaa527be9dab2d2.js) | `catalogue-json-html-detail` / `html_scraper` | non / non | **NO PROOF** ; provider_network_exception×3 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`showbox`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/showbox--nuvio--af096a09dbfc090e.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge×2 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`shuttletv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/shuttletv--nuvio--9f27cc97ff20d75c.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×3 ; frais=oui | **Brain exploration** → nouvelle route/quête content-specific avant Repair |
| [`voirserie`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/voirserie--nuvio--4d96e2c737be3a25.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_waf_challenge×2 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`youtitou`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/youtitou--nuvio--cfdf9d62bdfa5db8.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |
| [`zone-telechargement`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/providers/zone-telechargement--nuvio--71c0f076e6850567.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | **NO PROOF** ; provider_network_zero_result×2 ; frais=oui | **Découverte/autorité** → nouvelle route/quête content-specific avant Repair |

## 4. Examen provider par provider — 58 JS désactivés

Ces fichiers doivent rester inactifs, en particulier les **31 désactivés hors census**. Les données historiques peuvent nourrir Learning, mais ni une ancienne réussite ni un domaine plausible ne donnent l'autorisation de les réactiver.

| Provider, JS exact | Famille / Stratégie | Runtime / API | Census | Décision |
|---|---|---|---|---|
| [`4khdhub`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/4khdhub--nuvio--c36aa30eaa709878.js) | `catalogue-html` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`7movies`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/7movies--nuvio--091b1bea5b39e579.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`aether`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/aether--nuvio--abad67fe8ba729c6.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`all-you-can-watch`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/all-you-can-watch--nuvio--0bf00884fa7723e0.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`allwish`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/allwish--nuvio--e067beed64be354d.js) | `catalogue-html-embed` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`anime-ultime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/anime-ultime--nuvio--a4c9aed162c187c4.js) | `catalogue-form-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animekai`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animekai--nuvio--345fa9166ae73ef5.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animeko`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animeko--nuvio--e4db011b1b7086e7.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animesalt`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animesalt--nuvio--d52f0307383a61cc.js) | `catalogue-html-embed` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animesama-co`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animesama-co--nuvio--5539a8514eec84ed.js) | `catalogue-form-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animesultra`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animesultra--nuvio--7fab3872ae437175.js) | `dle-full-story` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`animevostfr`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/animevostfr--nuvio--16f430998bd11e96.js) | `wordpress-search-episode` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`anisama`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/anisama--nuvio--cd8bc63c16f0fc6b.js) | `catalogue-html-embed` / `mixed_embed_resolver` | non / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`asiaflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/asiaflix--nuvio--20710bcb86621f65.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`bcine`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/bcine--nuvio--601aac600d644a2e.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`chillflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/chillflix-32ceb4b6c511b1cb.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`cineflux`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/cineflux--nuvio--2b9f299edc775700.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`cinejoy`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/cinejoy--nuvio--f7d127a537713b8d.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`cinestream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/cinestream--nuvio--2e7ed6b61ce3ee24.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`coflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/coflix--nuvio--b91ea1216034d130.js) | `catalogue-html` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`cpasmal`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/cpasmal--nuvio--12e43325b2ec4db6.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`dessinanime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/dessinanime--nuvio--562d8165346ccbb6.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`diostream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/diostream--nuvio--fa27bdcae92258a1.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`dotriv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/dotriv--nuvio--6b29ee86a380adf4.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`dpstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/dpstream--nuvio--e5e1c3b834afd449.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`flemmix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/flemmix--nuvio--f566b8ccafacb3aa.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`flickystream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/flickystream--nuvio--f28eae3a3924e7fd.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`flikhub`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/flikhub--nuvio--5d929df0daf11858.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`ilmiv`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/ilmiv--nuvio--63eaceb3f0d68de5.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`kehflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/kehflix--nuvio--88901229b69124f4.js) | `signed-player-api` / `html_scraper` | non / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`kickassanime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/kickassanime--nuvio--d3f4e6e47440d3f4.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`kisskh`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/kisskh--nuvio--aff51fafc3d2a599.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`kordoz`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/kordoz--nuvio--9660f32ce29b0a5b.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`moviebox`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/moviebox--nuvio--ad33248868d15bc2.js) | `stremio-json` / `quarantined` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`movieshunt`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/movieshunt--nuvio--0d724a8db0e3c095.js) | `catalogue-html` / `direct_media` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`moviesmod`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/moviesmod--nuvio--5f6249d3d8efc0ea.js) | `catalogue-form-html` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`myfluneo`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/myfluneo--nuvio--e797896f73a6295f.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`nakastream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/nakastream--nuvio--249d51a0d538dff0.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`nomorflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/nomorflix--nuvio--b3c20bbf4f91b2b0.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`openflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/openflix--nuvio--168a72db00c9a6a4.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`persianstremio`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/persianstremio--nuvio--9b47f3ce6c384c07.js) | `stremio-json` / `api_stream_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`playimdb`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/playimdb--nuvio--70748fe545c9681e.js) | `tmdb-direct-api` / `direct_media` | non / oui | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`rivestream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/rivestream--nuvio--9e9a9a7868a593f1.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`sflix`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/sflix--nuvio--d52e0d1ac3e00bea.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`svstream`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/svstream--nuvio--999c4d63bb54b17b.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`uhdmovies`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/uhdmovies--nuvio--2288620ddd544268.js) | `catalogue-form-html` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`vidfast`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/vidfast--nuvio--177fa2f62fb34e93.js) | `catalogue-html-embed` / `iframe_player` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`vidlove`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/vidlove--nuvio--90e05ff6c956501e.js) | `tmdb-direct-api` / `html_scraper` | non / oui | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`vidrock`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/vidrock--nuvio--5d90f291dc66d601.js) | `catalogue-html` / `html_scraper` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`vidsrc2`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/vidsrc2--nuvio--cd0631f6bcb6e8f2.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`voiranime`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/voiranime--nuvio--3a975c32e8632841.js) | `wordpress-search-episode` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`voiranime-homes`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/voiranime-homes--nuvio--3121af19024f1f37.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`voiranime-rip`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/voiranime-rip--nuvio--3053949c679b347d.js) | `catalogue-form-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`vostfree`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/vostfree--nuvio--0db9a4fe4e45088c.js) | `catalogue-html` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`willow`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/willow--nuvio--75040f38d5a519d5.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`wookafr`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/wookafr--nuvio--c9d61c4e59fd5794.js) | `catalogue-html-embed` / `mixed_embed_resolver` | oui / non | DISABLED | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`wowfilms0626`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/wowfilms0626--nuvio--ddbf05544a78c615.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |
| [`yablom`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/provider-disabled/yablom--nuvio--1c18dbc85a8d0c9c.js) | `unknown` / `not-classified` | non / non | désactivé hors census | OFF ; preuve route + terminal + identité + client avant toute réintégration |

## 5. Causes transversales et corrections du Brain réellement nécessaires

### P0.1 — Corriger la mesure du funnel, pas assouplir les conditions d'acceptation

- **Observation établie :** le Fast lit `acceptedProgramCompiledProviders`, puis ne rejoue immédiatement que `fixedInLabProviders ∪ acceptedProgramCompiledProviders`. Les **11 mutations générées** ne sont donc pas représentées par des compteurs de compilation/exécution détaillés. Le rejet `required_category_playable_proof` est légitime tant qu'aucun bon média n'a été validé.
- **Fichiers propriétaires :** [`scripts/run_provider_brain_repair.py`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/scripts/run_provider_brain_repair.py), [`scripts/brain_repair_runtime.py`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/scripts/brain_repair_runtime.py), [`scripts/run_provider_fast_repair.py`](https://github.com/niakw/NiakVIO/blob/d7c5ce34951b69c4229e06d5e31dc7c3560cabbe/scripts/run_provider_fast_repair.py).
- **Mutation requise :** journal d'événements par candidat `provider, fixture, parent SHA, généré SHA, stratégie/profile fingerprint, syntax-compiled, applied, materialized, worker executed, observed frontier, terminal streams, independent identity, selected, rejected reason`. Deux compteurs séparés : `syntaxCompiledCount` et `acceptedProgramCompiledCount`. Un candidat positif exploratoire doit être conservé sans être promu.
- **Test :** un candidat compile, atteint `player` et retourne 0 média : `syntaxCompiled=1`, `accepted=0`, Learning reçoit son SHA parent et une prochaine stratégie différente ; plus aucun « 0 compiled » ambigu.

### P0.2 — Router selon autorité / transport / parsing avant d'appeler Repair

- **Observation établie :** **51** en `authorityRediscoveryQueue` et seulement **13** dans `repairQueue`. `HARNESS MISMATCH` ≠ panne du JS. `CLIENT TRANSPORT GAP` (Anidb) ≠ parser HTML. La même erreur visible `no_streams` peut masquer DNS, WAF, erreur search, player ou absence de média.
- **Fichiers propriétaires :** `scripts/run_provider_repair_pipeline_v6.py`, qualification de domaine/route, `scripts/provider_worker.cjs`, probes natifs.
- **Mutation requise :** prérequis `current-source-route-receipt`, test `direct/OkHttp/browser/native`, diagnostic typé `network|WAF|search|detail|player|terminal|identity|decoder` avec `source SHA / fixture / request role`. Les 51 rediscover passent par la voie `authority`, sans mutation media automatique. Une route qualifiée avec terminal absent passe à la voie Brain *source parser*, et les transport gaps passent Core/client/harness.
- **Test :** un vrai exemple `REDISCOVER_SEARCH` produit `ROUTE PROVEN` sans flux ; un autre reste `environment blocked` sans faux patch provider.

### P0.3 — Brain source-specific, pas le même `mixed_embed_resolver` partout

- **Observation établie :** la large famille `catalogue-html-embed` et les providers `CHAIN REACHED` sans runtime spécialisé héritent souvent du même crawl de ProviderBase, alors que le chemin source réel varie. Répéter des variantes du même profil sans disposer de la structure de réponse ne peut garantir un média.
- **À construire :** un signal de **structure sanitisée de la réponse réellement consommée** (`JSON catalog -> detail`, `HTML iframe`, `JS liste épisodes`, `packed script`, `redirect`, `HLS manifest`). Le Brain sélectionne un programme Lego typé par famille, généré/compilé dans `scripts/compile_brain_accepted_program_v3.py`, puis évalué sur l'épisode exact, avant propagation aux siblings.
- **Tests :** trois représentants disjoints (`anime-sama` épisodes JS, `corsflix` HTML/embed, `purstream` API) ; deux œuvres/fixtures chacun + contrôle faux épisode ; garantie de sélection d'une stratégie différente après deux résultats structurellement identiques sans progrès.

### P0.4 — Corriger la continuité exploratoire Brain→Learning

- **Observation établie :** quatre progressions exploratoires du dernier Fast ne sont pas quatre réparations. Le pipeline a besoin de reconstituer le **programme réellement exécuté**, sa réponse source et son parent avant d'enchainer.
- **Fichiers propriétaires :** `scripts/provider_repair_learn_handoff_v1.py`, `scripts/brain_repair_runtime.py`, `automation/brain-repair-experience.json` et l'historique positif/négatif.
- **Mutation requise :** persister `frontier progress` et `candidate parent SHA`, séparer `transport_externally_blocked`, `parser_no_terminal`, `terminal_identity_gap`, `native_reader_gap`. Prochain choix par famille/signature et historique de programme, pas par provider et profil répété. Aucun rejet compilé ne doit être perdu lors du merge.
- **Test :** même cause rejouée deux fois sans preuve nouvelle → second profil refusé ; nouveau front de player confirmé → successeur différent réellement exécuté.

### P1.1 — Métadonnées d'origine, bonne œuvre, bon épisode ; puis lecteur réel

- **Observation établie :** Castle/Mugiwarastream/Webflix ont des FULL historiques ; Purstream PARTIAL, Kurage `PROOF REFRESH REQUIRED`, French-Manga `CANDIDATE OK`. Réextraire des URL si les flux existent mais que la métadonnée source est perdue gaspille le budget.
- **Fichiers propriétaires :** `scripts/provider_worker.cjs`, `CORE.STREAM_IDENTITY.V1`, `CORE.STREAM_SANITIZER.V6`, le pont de contexte catalogue/`__nuvioMediaContext`, les tests natifs NuvioTV officiels.
- **Mutation requise :** préserver uniquement les données d'identité **source-owned** : titre d'origine, année, catalogue item ID, saison, épisode et provenance de lecture, sans promouvoir le titre TMDB demandé en preuve indépendante. Transporter headers/référent HLS en runtime sans enregistrer cookies, tokens, URL signées ; comparer Node/Android à même fixture et même JS. La capture n'est qu'une preuve du lecteur, pas une preuve d'identité.
- **Test :** deux œuvres et deux épisodes sources disjoints ; faux épisode explicitement rejeté ; confirmation lecture Android TV avec décodage vidéo, puis audio/pistes/sous-titres lorsque déclarés.

### P1.2 — Rematérialisation et autorité des bytes, non-régression

- **Fichiers propriétaires :** `scripts/materialize_provider_v3_one.py`, `scripts/materialize_provider_v3_all.py`, `scripts/run_provider_repair_pipeline_v6.py`, génération des manifests, gate Core/Native.
- **Mutation requise :** preuve `model/source SHA -> candidate program SHA -> generated hash -> written bytes -> rebuilt bytes -> executed exact hash`, sans override caché. Conserver les **quatre manifests**, Global/VF, no-anime, bases auto-générées, politique des dix JS et aucune réintroduction de `native-hub46`.
- **Test :** différence source→rebuild bloquante, old historical bundle non crédité, non-régression d'un FULL OK (ex. Castle), nouveau média seulement promu s'il est rejoué sur l'octet publié et le client officiel.

## 6. Cohortes recommandées (avec hypothèses, pas des succès annoncés)

| Cohorte | Représentants | Rôle des tests |
|---|---|---|
| A — contrôles et identité | Castle, Purstream, Mugiwarastream, Webflix | bon contenu/source, lecture officielle, sortie du piège historique |
| B — anime épisodes | Anime-Sama, Neko-Sama, Anikototv, French-Manga | bon index S/E, lecteur exact, resolver et sortie terminale |
| C — HTML / embeds | Corsflix, Nakios, Frenchstream, Shuttletv, Primewire | structure de la réponse consommée → génération d'extracteur ciblé |
| D — harness / WAF | Anidb, 1jour1film0626, Cinegram, Animeonsen | attribuer l'écart de transport au bon propriétaire |
| E — anciennes preuves perdues | Papadustream, Kurage, Videasy | rejouer les mêmes fixtures auparavant positives, sans inventer régression JS |

N'activer une cohorte que si un candidat a une preuve de route/source courante. Maximum 10 providers simultanés par lot, parallélisme borné, artefacts isolés, mémoire fusionnée de façon déterministe. Une stratégie est propagée seulement après un représentant positif puis un sibling de même cause.

## 7. Definition of Done / verdict document

Pour déclarer un Repair fonctionnel : `observed -> diagnosed -> brainGenerated -> syntaxCompiled -> applied -> sameBytesMaterialized -> sourcePinnedExecuted -> terminalMedia -> sourceIdentityMatched -> officialAndroidTvDecoded -> nonRegression -> persisted`. Échec à une étape : nommer l'étape et **0 réparation** si aucun provider ne passe tous les critères. Les preuves historiques restent distinctes du SHA exécuté.

- Bundles JS catalogués et analysés statiquement : **129/129** à `d7c5ce34951b69c4229e06d5e31dc7c3560cabbe`.
- Manifests comparés : **4/4** ; sources manquantes : **0** (`aucune`).
- Runtimes provider spécifiques repérés dans l'inspection directe : **33** ; sans runtime spécifique ni recette parmi actifs : **59**.
- **0 mutation de JS provider, ProviderBase ou manifest réalisée par cet audit ; 0 nouveau test média ni lecture Android TV ; 0 nouvelle réparation validée.**


## 8. Exécution de l'audit — Brain source-first (16 décembre 2026)

Le relevé initial conserve sa valeur historique (24 NO PROOF, 20 CHAIN REACHED, 129 JS). Le census retenu `49905740587` requalifie **36/44** de ces IDs en NO PROOF ou CHAIN REACHED, et **8/44** vers des problèmes d'environnement, de harness ou de transport. Ces derniers ne doivent pas être marqués « réparés JS ».

Correctifs publiés : `8e3884e` + `7f9fd1b` (source HTML/JSON réel → classification Brain de la première étape manquante) ; `f3183e4` + `218f89a` (circuit de panne et isolation des échecs par provider) ; `e9a4821` + `4beb90d` (cohortes des 44 plutôt que répétition des mêmes 24) ; `3751715` + `cf4b054` (route actuelle du même run et SHA → Brain sandbox hors ancien `repairQueue`, jamais vers production directement). Le workflow `#49930332572` a créé huit vagues de sources, sans résultat natif final confirmé à la rédaction. Non-régression `#49930256422` réussie, **0 nouvelle réparation native certifiée**.

## Actualisation — audit-44 source→Brain, 17 décembre 2026

**État constaté, pas résultat fonctionnel inventé.** La campagne live [#49931396802](https://github.com/niakw/NiakVIO/actions/runs/49931396802) a exécuté ses quatre premiers lots de cinq providers, soit 20 sources tentées; 17 ont effectivement rejoint le sandbox Brain (4 + 5 + 3 + 5). Ces quatre lots ont produit **0 réparation acceptée, 0 programme accepté et compilé, 0 certification native**. Le quatrième lot est rouge: perte de deux contrôles auparavant positifs `papadustream:anime` et `papadustream:tv`. Les autres lots 05–08 n'étaient pas encore tous terminés lors de cette actualisation; ne pas en déduire 36/36 testés.

**Cause de pipeline vérifiée dans le code :** `--source-proof-report` du Fast ciblé permettait d'admettre un provider dans `run_provider_brain_repair.py` mais **n'injectait pas la preuve HTTP courante ni ses rôles** (`detail`, `episode`, `player`, `source`, `search`) dans `brain_repair_runtime._planner_result`. Lors du Deep, un autre jeu de fixtures pouvait revenir à 0 flux et la stratégie repartait sur `adaptive_runtime_recovery` sans cette information. La seconde génération `external_player_script_request_bootstrap_v1` sur Boredflix, Overlook, Rarefilmm et Corsflix a échoué à produire un gain terminal.

**Correction transversale proposée :** nouveau `scripts/brain_source_frontier.py`, injection dans la représentation Brain et dans son classificateur; uniquement **compteurs de rôles 2xx**, requêtes provider réussies, même run, même SHA, sans adresse ou headers conservés. Une route `player` passe en hypothèse `media_extraction_gap`, une route `detail/source` en `player_gap`; une route `search` seule n'est pas assimilée à du média. Le WAF, les faux IDs, les résultats sur un autre SHA et les réponses en erreur n'ouvrent aucune autorité. Toute réparation exige encore mutation Brain, compilation, bytes rematérialisés, identité TMDB/IMDb et média terminal puis lecteur officiel. **Le changement de classification ne compte aucune réparation par lui-même.**

**Accélération sûre :** quatre lots de cinq en parallèle (au lieu de deux), travailleurs isolés (4 par lot), verdict fail-soft par provider, aucun affaiblissement du test Papadustream ou du contrôle d'identité canonique. Les campagnes reprennent des providers déjà audités seulement lorsqu'un mécanisme réellement modifié le justifie. Les quatre manifests et JS publiés restent intacts.

### Première sélection de stratégie exécutable pour le même run

Une classification `player_gap` / `media_extraction_gap` ne suffit pas : dans les rapports exécutés, `allowedProfiles` conservait `adaptive_runtime_recovery`. Le Brain priorise désormais un **profil réellement installé** au premier passage, strictement guidé par les rôles HTTP same-run/SHA: `proven_route_terminal_traversal_v1` après 2xx detail/source; `player_media_extractor_v1` après 2xx player. Un essai négatif déjà attribué à ce même parent exclut le replay. Le contrat CI exige `allowedProfiles[0]` approprié; ceci ne vaut ni validation d'un média ni réparation acceptée. Aucun provider nommé n'est spécial-casé.


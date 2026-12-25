# Recovery des providers désactivés — observations du 25 décembre 2026

## Résumé

La file de recovery a traité les 24 providers désactivés éligibles en quatre
vagues, sur le commit `48913b92d4d7b75362872333ddd63e29648ac595` :

- Vague 1 (`09:45 UTC`) : `4khdhub`, `allwish`, `animesalt`, `coflix`, `flemmix`, `kehflix`.
- Vague 2 (`09:49 UTC`) : `moviebox`, `moviesmod`, `vidfast`, `vostfree`, `wookafr`, `playimdb`.
- Vague 3 (`09:52 UTC`) : `uhdmovies`, `vidrock`, `voiranime`, `animesultra`, `animevostfr`, `chillflix`.
- Vague 4 (`09:59 UTC`) : `persianstremio`, `voiranime-homes`, `voiranime-rip`, `anime-ultime`, `animekai`, `vidlove`.

Les 24 labs ont observé les bytes désactivés avec succès (étape 15), puis
terminé en `failure` avant toute guidance ou Learning. Aucun run n'a été
annulé, aucune réparation n'a été produite et aucune publication n'a eu lieu.
La file a continué correctement après chaque observation réussie et son dernier
run (`51767233118`) est vert. Les deux défauts techniques ci-dessous ont été
corrigés après ces vagues.

## Défauts techniques du lab

1. **Routage Brain sur le mauvais census (22 labs).** Les runs avec artefact
   Brain complet ont tous `routing-summary.json` à `targets=0`,
   `llm_needed=false`, `routing.jsonl` vide, et échouent à l'étape 27
   (`Synthesize disabled-provider guidance through Brain LLM`) dont l'assertion
   exige `targets == 1`. Cause reproduite localement : l'étape appelait
   `route_batch_from_checkout.py --niakvio-root .` alors que le census corrigé
   du provider désactivé est dans le checkout temporaire `$BRAIN_ROOT` créé par
   `prepare_disabled_recovery_brain_root.py`. Avec `--niakvio-root "$BRAIN_ROOT"`,
   le routage sélectionne bien `targets=1` pour les familles testées
   (`4khdhub`, `wookafr`, `animekai`, `moviesmod`, `coflix`, `allwish`,
   `anime-ultime`). Le workflow utilise désormais `$BRAIN_ROOT` et le test de
   contrat `tests/provider_disabled_recovery_stage_test.py` verrouille ce point.
2. **Reconstruction absente (2 labs, corrigée).** `kehflix` (`51765269501`) et
   `chillflix` (`51766099085`) ont observé puis échoué à l'étape 17
   (`Build clean Brain reconstruction stage`) : le manifeste reconstruit ne
   contenait aucun candidat (`candidate_count=0`). Cause : ces deux providers
   archivés le 22/12 ne figurent plus dans aucun manifeste upstream configuré
   (`gowaru` 42, `aio` 66, `yoru` 29) ni dans `provider_catalog.json`,
   `provider-lkg.json` ou les snapshots LKG. L'étape 17 utilise désormais
   `--disabled-recovery-stage staging-disabled-recovery` : si aucun candidat
   upstream, catalogue ou LKG n'existe, `discover_candidates.py` reconstruit le
   provider ciblé depuis les bytes exacts du staging d'observation, utilisés
   comme connaissance statique seulement. Le candidat obtenu est un seed propre
   NiakVIO (`new-niakvio-clean-seed`, `catalogue_disabled=true`,
   `repair_allowed=false`, `publication_allowed=false`) avec métadonnées
   structurées (`provider-overrides.json`, `provider-hubs.json`), sans réutiliser
   les bytes désactivés comme seed exécutable. Vérifié hors ligne et en ligne
   pour `kehflix` et `chillflix` : `candidate_count=1`, pipeline complète étape
   17 verte (profils runtime, quarantaine, validation des overrides).

Les 22 autres labs se sont arrêtés à l'étape 27 avant la génération de
`guidance.json` et avant l'étape 28 (`Run bounded Brain Learning recovery`).
Aucun de ces arrêts n'est une réparation provider.

## Classement des observations santé

Chaque observation porte sur un seul provider (8 fixtures maximum, movie/tv ou
anime selon le catalogue). Les statuts sont ceux du harnais Deep, pas une
preuve de lecture Native Lab.

| Provider | Statut | Constat | Stratégie reconstruite |
|---|---|---|---|
| `wookafr` | `healthy` | 2/5 sains, 2/2 jouables (movie + tv), score flux 72 | `mixed_embed_resolver` |
| `anime-ultime` | `healthy` | 1/3 sain, 1/1 jouable (anime), score flux 64 | `mixed_embed_resolver` |
| `allwish` | `no_streams` | 8/8 HTTP 200 sans flux | `mixed_embed_resolver` |
| `moviebox` | `no_streams` | 8/8 HTTP 200 sans flux (`vidsrcme.ru`) | `api_stream_resolver` |
| `playimdb` | `no_streams` | 8/8 HTTP 200 sans flux (`streamdata.vaplayer.ru`) | `direct_media` |
| `vidrock` | `no_streams` | 8/8 HTTP 200 sans flux (`vidrock.ru`) | `html_scraper` |
| `flemmix` | `no_streams` | 8/8 HTTP 200 sans flux (`flemmix.land`) | `mixed_embed_resolver` |
| `4khdhub` | `no_streams` | 4/8 HTTP 200 sans flux + 4/8 sans requête provider | `html_scraper` |
| `chillflix` | `no_streams` | 8/8 HTTP 200 sans flux (`chillflix.lol`) ; reconstruction 0 candidat | n/a |
| `animekai` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `animesalt` | `provider_unreachable` | 8/8 aucune requête provider observée | `html_scraper` |
| `animesultra` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `animevostfr` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `voiranime` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `voiranime-homes` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `voiranime-rip` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `vostfree` | `provider_unreachable` | 8/8 aucune requête provider observée | `mixed_embed_resolver` |
| `moviesmod` | `blocked` | 8/8 HTTP 403 (`moviesmod.ai.in`) | `html_scraper` |
| `vidfast` | `blocked` | 8/8 HTTP 403 (`vidfast.to`, `vidfast.vc`) | `mixed_embed_resolver` |
| `kehflix` | `blocked` | 8/8 HTTP 403 (`kehflix.com`) ; reconstruction 0 candidat | n/a |
| `uhdmovies` | `blocked` | 4/8 HTTP 403 (`uhdmovies.beauty`) + 4/8 sans requête provider | `html_scraper` |
| `coflix` | `unavailable` | 8/8 HTTP 404 (`coflix.red`) | `mixed_embed_resolver` |
| `persianstremio` | `unavailable` | 8/8 HTTP 402 (`persianstremio.vercel.app`) | `api_stream_resolver` |
| `vidlove` | `unavailable` | 8/8 erreur HTTP sans code sur `api.vidlove.cc` | `html_scraper` |

## Représentants par famille

| Famille | Providers | Représentant retenu | Raison |
|---|---|---|---|
| `healthy` | `wookafr`, `anime-ultime` | **`wookafr`** | Seul provider sain couvrant movie et tv, avec 2 flux jouables ; `anime-ultime` reste le témoin anime. La santé du harnais n'est pas une preuve native et l'identité des flux n'est pas vérifiée (`content_identity_gap`). |
| `no_streams` | `allwish`, `moviebox`, `playimdb`, `vidrock`, `flemmix`, `4khdhub`, `chillflix` | **`allwish`** | 8/8 HTTP 200 sans flux, sans mélange d'inaccessibilité, stratégie `mixed_embed_resolver` partagée par plusieurs membres ; `moviebox`, `playimdb`, `vidrock` et `flemmix` couvrent les autres stratégies. |
| `provider_unreachable` | `animekai`, `animesalt`, `animesultra`, `animevostfr`, `voiranime`, `voiranime-homes`, `voiranime-rip`, `vostfree` | **`animekai`** | 8/8 sans requête provider observée, candidat de reconstruction disponible, bon représentant du sous-groupe anime/VF. |
| `blocked` | `moviesmod`, `vidfast`, `kehflix`, `uhdmovies` | **`moviesmod`** | 8/8 HTTP 403 (`moviesmod.ai.in`), sans mélange d'échecs, candidat de reconstruction disponible (`html_scraper`). |
| `unavailable` | `coflix`, `persianstremio`, `vidlove` | **`coflix`** | 8/8 HTTP 404 homogène (`coflix.red`) ; `persianstremio` (402) et `vidlove` (erreur sans code) restent les variantes HTTP error de la même famille. |

## Prochaines étapes

1. Relancer le lab sur les représentants avec le routage corrigé
   (`--niakvio-root "$BRAIN_ROOT"`) pour obtenir une guidance et une disposition
   Brain réelles ; ne pas interpréter les `healthy` comme une activation
   automatique.
2. Pour `wookafr` et `anime-ultime`, demander une preuve d'identité et une
   lecture native avant toute réactivation.
3. Pour `kehflix` et `chillflix`, l'étape 17 les reconstruit maintenant depuis
   le staging d'observation exact ; ils peuvent être relancés dans le lab sans
   modifier les manifests upstream. Leur observation santé reste un constat
   (`blocked` 403 pour `kehflix`, `no_streams` pour `chillflix`), sans
   réactivation automatique.
4. Ne modifier ni les manifests de production ni les bytes providers à partir
   de ce seul rapport : autorité de preuve, de mutation et de publication
   restent `false`.

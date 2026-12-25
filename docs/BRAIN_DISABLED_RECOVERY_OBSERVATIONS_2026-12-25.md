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

## Suivi des 7 runs de recovery (`e7774f78a`)

Sept labs ciblés (`wookafr`, `allwish`, `animekai`, `moviesmod`, `coflix`,
`kehflix`, `chillflix`) sont allés au bout du pipeline le 25 décembre 2026.
Aucun n'a produit de réparation acceptée ni de publication.

| Provider | Santé de base | Guidance | Disposition | Learning |
|---|---|---|---|---|
| `wookafr` | `healthy`, 2 flux jouables, identité 0 | 1 ligne identité | réparation bornée | 2 tentatives, 0 flux jouable |
| `allwish` | `no_streams`, 100 | abstention | replay transport | non lancé |
| `animekai` | `provider_unreachable`, 0 | abstention | replay transport | non lancé |
| `moviesmod` | `blocked`, 30 | 1 ligne | réparation bornée | 0 accepté |
| `coflix` | `unavailable`, 15 | 1 ligne | réparation bornée | 0 accepté |
| `kehflix` | `blocked`, 30 | 1 ligne | réparation bornée | 3 tentatives |
| `chillflix` | `blocked`, 30 | abstention | replay transport | non lancé |

### Constats `wookafr`

- La santé a été mesurée sur les octets désactivés exacts
  `0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e`.
- Le Learning a tourné sur le seed reconstruit
  `209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a`
  (`gowaru:wookafr`, `new-niakvio-clean-seed`).
- Les deux flux dits jouables (`Inception` et `Breaking Bad S01E01`) ont la même
  durée HLS exacte (`3728.725 s`), sans identité vérifiée. Cela indique un même
  payload pour deux œuvres différentes.
- La guidance d'identité (`content-identity-gap`,
  `identity_alias_search_traversal_v1`) n'a pas été appliquée
  (`llmAdvisorApplied=false`) : la classe d'échec du seed reconstruit était
  `media_extraction_gap`, incompatible avec la guidance.

### Gardes ajoutées

1. **Transport inconclusif** : `blocked`, `unavailable`,
   `provider_unreachable` et l'absence de requête provider n'ouvrent pas le
   Learning ; la disposition devient `transport_inconclusive_replay`. La file
   Learning enregistre aussi `baseline_transport_inconclusive` sans mutation,
   même quand elle est appelée directement hors workflow.
2. **SHA santé/candidat** : si la santé de base et le candidat n'ont pas le même
   SHA, le Learning est fermé (`candidate_baseline_replay` ou
   `identity_inconclusive_replay`). La file Learning enregistre
   `baseline_candidate_mismatch` sans tentative de mutation. Le contrôle est
   fail-closed quand le SHA candidat ou le SHA santé manque.
3. **Payload dupliqué entre fixtures** : deux fixtures distinctes avec la même
   durée jouable déclenchent `cross_fixture_payload_conflict`. La file Learning
   enregistre `baseline_payload_conflict` sans mutation, la réactivation refuse
   la preuve (`duplicate playable payload duration across fixtures`) et le gate
   de promotion `10_content_identity_integrity` échoue. Aucun type n'est déclaré
   prouvé pour ce provider dans ce cas.
4. **Voie transport déterministe** : après l'observation des octets désactivés,
   un contrôle `classify_disabled_recovery_transport.py` classe les statuts
   `blocked`, `unavailable`, `provider_unreachable` et l'absence de requête
   avant tout appel au Brain. Dans ce cas, la reconstruction propre, le
   bootstrap LLM, la guidance Brain, le Learning et la preuve candidat sont
   sautés. La disposition `transport_inconclusive_replay` est écrite avec
   `brainLlmCalled=false` et `repairSkipped=true`.
5. **Preuve du candidat réparé** : après Learning, le workflow vérifie les
   octets exacts du candidat reconstruit. Le SHA des octets doit égaler le SHA
   de la santé candidat, le candidat doit venir d'une réparation acceptée et
   d'une reconstruction propre (pas des octets désactivés), et chaque type
   déclaré doit avoir une identité vérifiée avec des durées distinctes. Le
   verdict est écrit dans
   `brain-disabled-recovery/candidate-proof.json` sans autorité de mutation, de
   réactivation ou de publication.

### Vérifications réelles après gardes

Quatre runs ciblés sur `main` sont terminés `success`, avec l'étape
`Run bounded Brain Learning recovery` sautée et l'étape
`Prove recovery stayed non-publishing` réussie.

| Run | Provider | Santé | Disposition | Suppression |
|---|---|---|---|---|
| `51815216819` | `wookafr` | `healthy`, 100, 2 flux, identité 0 | `cross_fixture_payload_conflict` | payload + mismatch SHA |
| `51816152141` | `allwish` | `no_streams`, 100, 0 flux | `candidate_baseline_replay` | mismatch SHA |
| `51816753848` | `moviesmod` | `blocked`, 30, 0 flux | `transport_inconclusive_replay` | transport + mismatch SHA |
| `51818921062` | `moviesmod` | `blocked`, 30, 0 flux | `transport_inconclusive_replay` | voie transport déterministe, Brain non appelé |

- `wookafr` : `repairRequired=false`,
  `crossFixtureDuplicateDuration=true`,
  `guidanceSuppressedByPayloadConflict=true`,
  `guidanceSuppressedByBaselineMismatch=true` ; SHA santé
  `0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e` contre
  SHA candidat
  `209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a`.
- `allwish` : `repairRequired=false`,
  `guidanceSuppressedByBaselineMismatch=true` ; SHA santé
  `1a55b42d0d48d4c9915ab399bf9e3a90468a68a4767855c1a53db754e6acdcae` contre
  SHA candidat
  `171fbd344a9eb837d6e2e9a880a03878a06a2bfdbe8d989db6c09cb979a7db42`.
- `moviesmod` : `repairRequired=false`, `transportInconclusive=true`,
  `guidanceSuppressedByTransport=true`,
  `guidanceSuppressedByBaselineMismatch=true` ; SHA santé
  `1dd3cc8e0719e4ce65843cb334c31042b7881b3878a7270fac283b2a28e42ff8` contre
  SHA candidat
  `d0ff3fd08100bdf861f7dcf36cbef718712b305b08e6d6d85e80ead9f3c5dd7c`.
- Sur le run `51818921062`, l'étape 17 classe le transport et les étapes 18 à
  30 (reconstruction, bootstrap Brain LLM, guidance, Learning, preuve candidat)
  sont toutes `skipped`. L'artefact contient `transport-gate.json` et une
  disposition avec `brainLlmCalled=false`, `repairSkipped=true`,
  `brainGuidanceRows=0`, `repairRequired=false` et aucune sortie Learning.
- Source des runs : commit `0c4b964d0` pour `wookafr`, `08bc7d066` pour
  `allwish` et `moviesmod`, puis `f9bdbd609` pour la voie transport déterministe
  de `moviesmod`.

Pour `wookafr`, il faut maintenant une réparation réelle du candidat avec des
flux distincts par œuvre et une identité vérifiée, puis une nouvelle
observation. Le replay des octets désactivés exacts ne peut pas produire cette
preuve en l'état.

## Fixtures de non-régression sur artefacts réels

Quatre artefacts réels encore disponibles ont été téléchargés depuis GitHub
Actions et résumés sans URL ni secret dans
`tests/fixtures/disabled-recovery/real-artifacts/` :
`wookafr-51815216819.json`, `allwish-51816152141.json`,
`moviesmod-51816753848.json` et `moviesmod-51818921062.json`. Chaque fixture
porte le run, le commit source, l'identifiant et le digest de l'artefact, la
disposition et la guidance réelles, le gate transport réel quand il existe, les
références de candidat et une projection de la ligne santé contenant les
champs de décision. Le test
`tests/disabled_recovery_real_artifacts_regression_test.py` rejoue le
classificateur et le gate transport sur ces données et retrouve exactement les
dispositions enregistrées, sans autorité de mutation ou de publication.

## Règles d'intégrité partagées

Les règles de normalisation, de détection transport (`blocked`, `unavailable`,
`provider_unreachable`, `provider_http_blocked`, `provider_http_unavailable`,
absence de requête), de durée dupliquée entre œuvres, d'identité vérifiée par
type et de lecture des lignes santé sont désormais dans
`scripts/disabled_recovery_integrity_rules.py`. Les scripts de disposition, de
voie transport, de preuve candidat, de réactivation, de promotion et de file
Learning y délèguent ; leurs anciennes fonctions restent des enveloppes
compatibles et n'accordent aucune autorité de mutation ou de publication.

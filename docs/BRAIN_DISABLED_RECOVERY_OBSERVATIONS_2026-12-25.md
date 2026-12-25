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

## Audit de file, ingestion et preuve uniforme (second lot)

- **Audit de la file** : `scripts/audit_disabled_recovery_queue.py` produit
  `automation/disabled-recovery-queue-audit.json` et
  `docs/DISABLED_RECOVERY_QUEUE_AUDIT_2026-12-25.md`. Les 24 entrées sont des
  `historical_asset_only` : actif désactivé valide et SHA identique, absents du
  catalogue et des manifests actuels, tous `archived` dans le cycle de vie. Les
  causes du dernier census sont `provider_network_http_error` 7,
  `provider_network_zero_result` 7, `provider_waf_challenge` 5, `timeout` 3 et
  `provider_network_exception` 2. Aucune entrée ne demande de réparation ou de
  retrait immédiat ; l'audit est en lecture seule.
- **Ingestion automatique** : `scripts/ingest_disabled_recovery_artifact.py`
  lit un ZIP ou un répertoire d'artefact, exige la santé, la disposition et le
  marqueur de completion, refuse toute autorité vraie, et n'écrit qu'avec
  `--apply`. Il conserve les métadonnées d'artefact (id, digest) et distingue
  la voie transport de la voie Brain. Les observations réelles ci-dessous ont
  été ajoutées avec cet outil, puis le tableau de bord et l'audit de file ont
  été régénérés.
- **Preuve uniforme par run** :
  `scripts/build_disabled_recovery_outcome_proof.py` écrit
  `brain-disabled-recovery/outcome-proof.json` pour chaque run observé, avec
  `candidateProofVerified`, `candidateProofStatus`, les raisons, le statut
  santé, l'appel Brain et les compteurs de réparation acceptée. En voie
  transport, le statut vaut `not_applicable_transport` ; hors transport sans
  réparation acceptée, il vaut `not_verified` avec
  `candidate_proof_not_present`. Aucune autorité n'est accordée.
- **Santé des octets reconstruits** : après reconstruction propre et restauration
  du transport résidentiel, le workflow observe la santé des octets exacts du
  candidat avant de classifier la disposition et de lancer Learning. La santé
  des octets désactivés reste la référence de transport ; elle n'est plus
  confondue avec le SHA du candidat reconstruit.
- **Cinquième fixture réelle** : `moviesmod-51822928358.json` (artefact
  `17863330720`, digest `sha256:3b1f5885…`) est ajoutée aux fixtures de
  non-régression. Le test rejoue la voie transport pour les 5 artefacts.

### Vague d'observation transport du second lot

Trois runs déterministes sur `main` (commit `6367cf7196`) sont terminés
`success`, avec `brainLlmCalled=false`, `repairSkipped=true` et preuve de
sortie uniforme présente :

| Run | Provider | Santé | Disposition | Issue du run |
|---|---|---|---|---|
| `51826159844` | `coflix` | `unavailable` | `transport_inconclusive_replay` | `transport_inconclusive` |
| `51826159933` | `vostfree` | `provider_unreachable` | `transport_inconclusive_replay` | `transport_inconclusive` |
| `51826160064` | `vidfast` | `blocked` | `transport_inconclusive_replay` | `transport_inconclusive` |

Les artefacts ont été vérifiés par SHA-256, ingérés dans
`automation/disabled-recovery-observations.json`, puis le tableau de bord et
l'audit ont été régénérés (6 providers observés, 18 restants).

### Run `wookafr` `51826159881` : reconstruction observée, aucune réparation acceptée

Le run `51826159881` sur le commit `6367cf7196` est terminé `success`
(artefact `17864908438`, digest `sha256:8e40f957…`). Pour la première fois,
la santé a été mesurée sur les octets reconstruits exacts
`209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a` :

- Santé désactivée de référence : `healthy`, 2 flux jouables, identité 0
  (SHA `0e418d356676d6a08f45831a330cfdac39ecb29e5ae82dd38d36d4f1eaaa871e`).
- Santé du candidat reconstruit : `degraded`, score 100, 0 flux jouable,
  0 identité vérifiée ; 7 fixtures sur 8 en `no_streams` et 1 flux non jouable
  sur `Stranger Things S01E01` (`stream_not_playback_verified`).
- `crossFixtureDuplicateDuration=false`, `baselineCandidateMismatch=false`,
  `observedHealthSha256=learningCandidateSha256=2091246…`.
- Disposition : `bounded_learning_repair`, guidance Brain 1 ligne
  (`identity_alias_search_traversal_v1`), Learning lancé.
- Learning : 3 tentatives `adaptive_runtime_recovery` générées, 0 réparation
  acceptée ; le candidat final reste `2091246…`.
- Preuve candidat : `candidate_proof_rejected`
  (`accepted_repair_missing`, `health_not_healthy`,
  `health_not_conclusive`, `insufficient_playable_streams`,
  `missing_identity_verified_lanes`, `disabled_source_sha_mismatch`).
- Preuve uniforme : `outcome=brain_observed_no_accepted_repair`,
  `acceptedRepairs=0`, `candidateProofVerified=false`.

**Conclusion honnête** : `wookafr` n'est pas réparé. La boucle mesure et
apprend désormais sur les bons octets, mais le seed reconstruit n'extrait
aucun flux jouable (classe `media_extraction_gap`) ; une réparation réelle de
l'extraction reste nécessaire avant toute preuve positive. Le provider reste
désactivé, sans autorité de mutation ou de publication. L'observation
`51826159881` remplace la précédente dans le tableau de bord ; le run
historique `51815216819` reste dans les fixtures de non-régression.

### Corrections issues de ce run

- **Provenance du seed upstream** : un candidat `new-niakvio-clean-seed` issu
d'un manifeste upstream (`upstream_code_role=knowledge-only`,
`upstream_code_executed=false`, source différente de `disabled-recovery-v1`)
peut ne pas porter `disabled_recovery_source_sha256`. La preuve candidat ne
signale plus `disabled_source_sha_mismatch` dans ce cas précis ; le SHA de
base désactivé reste vérifié et les octets candidats doivent toujours différer.
Le test couvre ce cas et vérifie `upstreamStaticKnowledge=true`.
- **Ingestion** : une voie non-transport écrit `brainLlmCalled=false` dans le
gate pré-Brain ; l'ingestion considère désormais le Brain appelé dès que le
disposition non-transport existe, et lit `processedProviders` sous forme de
liste (schéma réel de `learning-queue-summary.json`). Le run `wookafr`
ingéré indique donc `brainLlmCalled=true` et `learningLaunched=true`.
- **Tests** : 9 observations au total, 6 providers observés
  (`allwish`, `coflix`, `moviesmod`, `vidfast`, `vostfree`, `wookafr`),
  18 non observés, 24 entrées historiques inchangées.

## Troisième lot : vérité des octets candidats, extraction, clôture et automatisation

- **Santé candidat séparée de la santé de base** : la preuve uniforme
  (`outcome-proof.json`), l'ingestion et le tableau de bord enregistrent
  désormais `candidateHealthObserved`, `candidateHealthStatus`,
  `candidateStreamsPlayable`, `candidateIdentityVerifiedStreams`,
  `candidateSha256` et `candidateProofVerified`. Pour le run `wookafr`
  `51826159881`, la santé de base reste `healthy` avec 2 flux (octets
  désactivés `0e418d35…`) tandis que le candidat reconstruit `20912463…` est
  `degraded` avec 0 flux jouable et 0 identité vérifiée. L'ancienne preuve
  uniforme ne montrait que la santé de base ; le tableau de bord affiche
  maintenant les deux colonnes et bloque sur
  `reconstructed_candidate_not_playable`.
- **Extraction `wookafr`** : le wrapper `wookafr_current_runtime_v2.py`
  retournait le premier flux `/wp-json/smp/v1/hls` avant d'interroger les
  serveurs `/play` alternatifs. Il collecte maintenant le flux direct ou sa
  variante master puis les seeds `/play` (priorité `lecteurvideo`), avec le test
  Node `tests/wookafr_current_runtime_resolve_seeds_test.py`. Une nouvelle
  observation bornée reste nécessaire pour obtenir une preuve positive réelle.
- **Arrêt Learning sans changement d'octets** :
  `scripts/run_brain_learning_queue.py` arrête les tentatives répétées quand un
  candidat généré a le même SHA que le parent ou un candidat précédent sans
  réparation acceptée (`no_candidate_byte_change`), avec rapport et compteurs
  dédiés ; test `tests/brain_learning_no_change_stop_test.py`.
- **Voie historique observation seule** : l'entrée
  `observation_only=true` du lab historique écrit une disposition
  `observation_only_historical_asset` sans reconstruction, sans Brain LLM et
  sans Learning (`brainLlmCalled=false`, `repairSkipped=true`). La file
  automatique transmet cette entrée pour les actifs historiques absents du
  catalogue. Test `tests/disabled_recovery_observation_only_test.py`.
- **Ingestion automatique avec digest** :
  `scripts/ingest_disabled_recovery_artifact.py` accepte
  `--expected-artifact-digest` et compare le SHA-256 du ZIP téléchargé avant
  toute écriture. Le workflow `disabled-recovery-artifact-ingest.yml` réagit à
  la fin réussie du lab, récupère l'artefact, vérifie le digest, ingère
  l'observation, régénère le tableau de bord et l'audit de file, puis pousse
  uniquement ces sorties sans toucher aux manifests, octets ou catalogue.
- **Sixième fixture réelle** : `wookafr-51826159881.json` (artefact
  `17864908438`, digest `sha256:8e40f957…`) contient la santé de base, la santé
  candidate, la disposition, la guidance, la preuve candidat et la preuve
  uniforme réelles. Le test de régression rejoue la disposition sur la santé
  candidate et vérifie la séparation des deux santés.
- **Plan de clôture historique** :
  `scripts/plan_disabled_recovery_historical_closure.py` produit
  `automation/disabled-recovery-historical-closure.json` et
  `docs/BRAIN_DISABLED_RECOVERY_HISTORICAL_CLOSURE_2026-12-25.md`. Après
  ingestion des observations réelles, les 24 entrées sont observées :
  23 retraits d'actifs historiques proposés, 1 candidat `wookafr` conservé
  pour réparation d'extraction, 0 observation seule restante ; aucune
  suppression, aucune réactivation et aucun Brain requis
  (`brainLlmRequiredCount=0`).

### Résultats réels du troisième lot

- **Observations** : `automation/disabled-recovery-observations.json` contient
  33 observations ingérées (24 providers observés sur 24, 0 non observé).
  Répartition : 22 `transport_inconclusive_replay`, 7
  `observation_only_historical_asset`, 1 `cross_fixture_payload_conflict`,
  1 `candidate_baseline_replay` et 1 `bounded_learning_repair` (l'ancien run
  `wookafr` `51826159881`). Toutes les observations
  `observation_only_historical_asset` ont `brainLlmCalled=false` et
  `repairSkipped=true`.
- **Tableau de bord** : `automation/disabled-providers-dashboard.json` indique
  `currentDisabledProviders=2`, `queueTotal=24`, `observedProviders=24` ; les
  colonnes santé de base et santé candidat restent séparées.
- **Ingestion automatique** : le workflow a poussé avec succès les observations
  `animesalt` (`51832716031`), `uhdmovies` (`51832716331`), `vidlove`
  (`51832718793`) et `chillflix` (`51832716304`). Le groupe de concurrence
  global faisait annuler les runs en attente quand plusieurs labs se
  terminaient ensemble : 12 artefacts terminés n'ont pas été ingérés par le
  workflow. Le workflow utilise maintenant un groupe de concurrence par run et
  une boucle de push avec rebase, rejeu idempotent de l'artefact et
  régénération des sorties. Les 12 artefacts manquants (dont `anime-ultime`,
  `animevostfr`, `animesultra`, `vidrock`, `playimdb`, `vostfree`, `vidfast`,
  `moviesmod`, `moviebox`, `coflix`, `allwish`, `4khdhub`) ont été ingérés
  localement après vérification SHA-256 ; le test de contrat du workflow passe.
- **Correction des drapeaux d'ingestion** : les drapeaux explicites
  `brainLlmCalled` et `repairSkipped` de la disposition sont désormais
  prioritaires sur le gate pré-Brain, et le workflow régénère aussi le plan de
  clôture. Les tests ciblés sont verts après régénération.
- **Automatisation vérifiée après correction** : le run d'ingestion
  `51834844405` déclenché par la fin du lab `wookafr` a utilisé le nouveau
  groupe de concurrence par run, vérifié le digest, ingéré l'observation,
  régénéré le tableau de bord, l'audit et le plan de clôture, puis poussé le
  commit `c9e799269`. Le run de lab `wookafr` `51832716147` est terminé
  `success` (artefact `17866424110`, digest
  `sha256:53754aae4d7c813685a17747b12f99cc1ac652286b49d50a7896fa8e82b1a9ea`).
  Santé de base : `healthy`, 2 flux jouables (SHA désactivé `0e418d35…`).
  Santé du candidat reconstruit : `no_streams`, 0 flux jouable, 0 identité
  vérifiée (SHA candidat `d26cb606…`). Le Brain a été appelé (1 ligne de
  guidance), Learning a produit 3 tentatives sans réparation acceptée, la
  preuve candidat est `candidate_proof_rejected` et la disposition reste
  `bounded_learning_repair`. La correction `/play` de l'extraction `wookafr`
  est couverte par le test Node, mais ce run réel ne produit toujours aucune
  réparation positive : le provider reste désactivé et aucune activation ou
  publication n'a eu lieu.

### Santé candidate positive réelle après correction du référent `uqload` (run `51844798169`)

Les runs réels intermédiaires `51836450594` (`b35d619dd`), `51839504931`
(`f39ef809c`) et `51842296618` (`9201bfc2b`) sont restés `no_streams`. Leurs
artefacts ont montré successivement que le maître `uqload` direct renvoyé avec
le référent de la page `wookafr` sert le leurre `/taunt/promo/index.m3u8`, que
le crawl séquentiel dépassait le délai de santé et jetait les lignes
partielles, puis que les lecteurs de la page et les vrais manifestes HLS
manquaient dans la résolution ciblée.

Le correctif `149c23acc` ajoute les lecteurs extraits de la page aux seeds,
suit la chaîne `lecteurvideo` → `uqload` avec le référent de la page embed et
ne retient comme flux immédiat que les manifestes HLS/DASH. Le run réel
`51844798169` termine `success` (artefact `17872295314`, digest
`sha256:1e69cb9fc605c56c293ca895e0e0bdbbb2f235e1e2feca87ff427e7ec73bfd41`).

- Santé de base : `healthy`, score 100, 2 flux jouables (`Breaking Bad` sur
  `strm5.uqload.vc`, `Inception` sur `strm8.uqload.vc`).
- Santé candidate : `healthy`, score 85, 2 flux jouables (`Breaking Bad` sur
  `strm1.uqload.vc`, `Inception` sur `strm8.uqload.vc`), 1 identité vérifiée
  (`Inception`), `Interstellar` dégradé non jouable. SHA candidat
  `69b9b797…`, classification `conclusive_success`.
- Preuve candidat : `candidate_proof_rejected` uniquement pour
  `accepted_repair_missing`, `insufficient_identity_verified_streams` et
  `missing_identity_verified_lanes` (`movie` vérifiée, `tv` manquante).
- Learning a été lancé sans réparation acceptée ; disposition
  `bounded_learning_repair`. L'ingestion automatique `c4d8fb584` a ajouté
  l'observation (37 observations), avec santé base/candidate `healthy/healthy`
  dans le tableau de bord, l'audit et la clôture.

Le provider reste désactivé ; aucune activation, mutation de production ou
publication automatique n'a eu lieu.

### Limite vérifiée pour l'identité TV

Le flux `Breaking Bad` de `strm1.uqload.vc` est jouable mais reste
`catalogue_id_unverified` : les pages série et épisode Wookafr (tous les miroirs
vérifiés) ne contiennent ni identifiant TMDB ni lien IMDb/TMDb exploitable, le
badge TMDb est sans `href`, les recherches `?s=tt0903747` et `?s=1396` ne
renvoient aucun résultat, et l'API SMP `resolve` ne fournit pas d'identifiant.
La lane `tv` de la preuve candidate ne peut donc pas être vérifiée sans
fabriquer une identité ou affaiblir la règle d'identité source. Un autre défaut
réel a été corrigé dans le wrapper : un fichier de sous-titres `.vtt` servi en
`application/octet-stream` était accepté comme flux vidéo sur `Interstellar` ;
les réponses binaires sans type média explicite ne sont plus retenues.

### Vérification réelle du correctif `.vtt` (run `51847602210`)

Le run réel `51847602210` sur `f8e49d9f4` termine `success` (artefact
`17873112570`, digest
`sha256:2837778ad73a0b5b4b5064132cd8aadd037faa841cd0e974a1b513e436e4a104`).

- Santé de base : `healthy`, score 100, 2 flux jouables.
- Santé candidate : `healthy`, score 100, 2 flux jouables ; `Interstellar`
  n'est plus compté comme flux (0 flux, `no_streams`), le faux sous-titre
  `application/octet-stream` est donc bien écarté. SHA candidat
  `149ef4a6…`, 1 identité vérifiée (`Inception`), classification
  `conclusive_success`.
- Preuve candidat : toujours `candidate_proof_rejected` pour
  `accepted_repair_missing`, `insufficient_identity_verified_streams` et
  `missing_identity_verified_lanes` (`movie` vérifiée, `tv` manquante).
- Learning a été lancé sans réparation acceptée ; disposition
  `bounded_learning_repair`. L'ingestion automatique `dd80b0d45` a ajouté
  l'observation (38 observations) et régénéré les sorties.

Le plan de clôture distingue désormais un candidat `healthy` non prouvé
(`keep_for_candidate_proof_review`) au lieu de proposer le retrait de l'actif.
Le provider reste désactivé ; aucune activation, mutation de production ou
publication automatique n'a eu lieu.

### Diagnostic de la réparation acceptée manquante (artefact `17873112570`)

L'artefact du run `51847602210` montre pourquoi `accepted_repair_missing`
reste présent : dans les deux tentatives, `repair-report.json` contient un seul
round avec `generated_candidates=0`, `attempts=[]`, `accepted=[]` et
`rejected=[]`, avec `final_counts={"healthy": 1}`. Le plan Brain est
`playback_context_gap` / `action=probe-targeted-repair` avec
`llmAdvisorApplied=false`. Le candidat étant déjà `healthy`, la boucle de
réparation n'a aucun candidat à générer ; la preuve exige pourtant un événement
de réparation acceptée lié au SHA candidat. La correction manuelle `.vtt` ne
doit pas être requalifiée en réparation Brain. Sans mutation réelle produite
par le pipeline sur un candidat non sain, la preuve reste rejetée ; la lane TV
reste aussi non vérifiée faute d'identifiant source.

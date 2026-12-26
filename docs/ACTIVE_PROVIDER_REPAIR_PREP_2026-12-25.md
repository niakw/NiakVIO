# Préparation des réparations actives et du diagnostic Brain — 25 décembre 2026

Ce document consigne les corrections de source et les sondes publiques bornées
du 25 décembre au soir. Aucun octet publié, manifeste ou catalogue n'a été
modifié. Aucune activation ni publication n'a eu lieu.

## Périmètre et point de départ

L'audit `docs/ACTIVE_PROVIDER_SAMPLE_AUDIT_2026-12-25.md` s'appuyait sur le
rapport de disponibilité du 25 décembre à 18:56 UTC (artefact `17866896290`).
Depuis, le rapport `availability-report.json` du 25 décembre à 22:18:54 UTC
donne `movieshunt`, `corsflix` et `flixer` en `no_streams`. Les causes ci-dessous
ont été vérifiées sur les sites publics et sur les wrappers locaux, sans secret,
sans contournement de blocage et sans exécuter de JavaScript amont.

## 1. Brain : le zéro-génération devient explicite

### Cause identifiée

Le plan `probe-targeted-repair` de `wookafr` avait `allowedProfiles` non vide,
mais `matching_profiles()` retournait `[]` :

- le résultat est `healthy` avec au moins un flux jouable ;
- `_adaptive_failure()` dans `scripts/adaptive_runtime/runtime_repair.py`
  n'acceptait la dette d'identité que si `identity_verified_streams == 0` et
  `identity_unverified_streams > 0`. Or `wookafr` avait 1 flux vérifié et
  1 flux non vérifié, donc l'exécuteur d'identité n'était jamais sélectionné ;
- `scripts/deep_repair_loop.py` itérait ensuite sur `profiles=[]` sans écrire
  aucune ligne d'échec, d'où `rounds[0].attempts=[]` et
  `generated_candidates=0` dans le rapport.

### Correction

- `scripts/adaptive_runtime/runtime_repair.py` : toute présence de flux
  `identity_unverified_streams > 0` reste réparable, même si d'autres flux
  sont déjà vérifiés. Les contradictions d'identité et les écarts de durée
  restent bloquants ; des compteurs absents restent non réparables.
- `scripts/deep_repair_loop.py` : nouvelle ligne diagnostique
  `status=no_matching_profile`, `reason=no_matching_runtime_profiles`, avec
  `parent_key`, `brain_plan`, compteurs de base et éventuel
  `runtime_layer_exhaustion`, quand aucun profil ne correspond.
- `scripts/run_brain_learning_queue.py` : la mémoire d'expérience reprend ce
  motif précis pour `profile_unavailable` au lieu du générique
  `planned_profile_not_applicable_to_current_bytes`.

Tests : `tests/brain_no_profile_diagnostic_test.py` passe, ainsi que
`tests/adaptive_runtime_repair_test.py`, `tests/brain_exploration_chain_test.py`,
`tests/brain_generation_failure_memory_test.py` et
`tests/brain_generation_attempt_memory_test.py`.

### Correction du sens de `generationAttemptObserved` pour `hexa`

Dans le document `docs/BRAIN_NEXT_REPAIR_PROOF_2026-12-25.md`, la conclusion
disait à tort « sans génération ni exécution observée ». Le code montre que
`generationAttemptObserved=false` signifie seulement qu'aucun résultat
`not_generated` n'a été enregistré (`run_brain_learning_queue.py` et
`brain_repair_runtime.py`). Le rejet `safety_gate:no_playable_proof` vient de
`_quick_compare_results()` après génération et retest d'un candidat. Le run
`hexa` prouve donc **0 réparation acceptée** et un candidat rejeté faute de
preuve jouable, pas une absence de génération. Ce point est corrigé dans le
document.

## 2. MoviesHunt

### Cause identifiée

- `movieshunt.run/search.html` redirige vers `movieshunt.cam` ; la page est un
  shell JavaScript. Le fallback `/lookup.php?q=...` répond en JSON avec les
  résultats.
- La page détail fournit l'IMDb `tt0133093`, le titre et l'année.
- La chaîne Abhilinks → HubCloud → `gamerxyt.com/hubcloud.php` → page TBOX
  termine dans un JSON échappé `"state":"ready","links":["https:\/\/..."]`.
- L'ancien wrapper ne lisait que des ancres HTML, donc il ne trouvait pas ce
  lien final ; il émettait aussi `star.server-7.workers.dev`, qui répond 403
  HTML et provoquait `stream_http_blocked`.

### Candidat wrapper local V2 (non câblé)

Le script candidat `scripts/provider_patches/movieshunt_runtime_v2.py` est créé
sans modifier `movieshunt_runtime_v1.py` ni `provider-overrides.json`. Il ajoute
`RESOLVER_V2` :

- `mhJsonLinks` lit les tableaux/chaînes JSON `links`/`link` ;
- `mhHubcloud` suit la page `hubcloud.php`, puis un lien imbriqué
  `hubcloud.*/drive|video/`, puis lit les ancres et le JSON final ;
- `mhDeadDirect` exclut `star.server-7.workers.dev` et les liens morts
  `pixeldrain.dev/u/...` ;
- `resolveV2` conserve l'identité source (`tmdb` + `imdb`) et filtre les flux
  morts avant retour ;
- `movieshunt.cam` est ajouté aux bases de recherche après `movieshunt.run`.

Tests : `tests/provider_movieshunt_runtime_contract_test.py` et le nouveau
`tests/provider_movieshunt_runtime_fixture_test.py` passent. Le fixture couvre
la chaîne lookup → Abhilinks → HubCloud → TBOX JSON et l'exclusion de
`star.server-7.workers.dev`.

### Sonde publique bornée du wrapper corrigé

Requête publique The Matrix (TMDB 603, IMDb `tt0133093`) :

- 4 flux retournés, tous avec identité `niakvioIdentityImdbId=tt0133093` et
  `niakvioIdentityTmdbId=603` ;
- hôtes directs observés : `hubcloud-download.pexigic4913492.workers.dev`,
  `holy-bonus-8aed.roxacob784.workers.dev`,
  `shiny-haze-7998.vepec461006995.workers.dev`, `files.jiomovies.workers.dev` ;
- premier flux : HTTP **206**, `Content-Type: video/x-matroska`, 1024 octets
  lus avec en-tête Matroska détecté ;
- aucun lien `star.server-7.workers.dev` ni `pixeldrain.dev/u/` retourné.

Portée : preuve de candidat au niveau wrapper V2 local. Les octets publiés
`providers/movieshunt--nuvio--74bede17228e0965.js` et le script actif
`movieshunt_runtime_v1.py` n'ont pas été remplacés. Le fixed-point publié reste
valide ; le candidat V2 n'est pas encore câblé dans les overrides.

## 3. Corsflix

### Cause identifiée

- `watch.corsflix.net/movies/603?streaming=true` répond avec l'identité.
- L'ancien wrapper utilisait `frembed.cv` : `frembed.cv/api/films` répond 403
  et redirige vers `frembed.blog` avec les anciens en-têtes.
- `frembed.blog/api/films?id=603&idType=tmdb` répond 200 avec les bons
  en-têtes, mais `link1`…`link7` sont désormais des chemins relatifs
  `/api/stream?type=movie&tmdb=603&server=linkN`.
- `server=link7` redirige vers `uqload.vc/embed-...` (200, lisible) ; `link1`
  redirige vers `playmogo.com` avec « Video not found ».
- L'ancien wrapper résolvait ces chemins sur l'ancienne base et ne suivait pas
  `/api/stream`.

### Candidat wrapper local V2 (non câblé)

Le script candidat `scripts/provider_patches/corsflix_runtime_v2.py` est créé
sans modifier `corsflix_runtime_v1.py` ni `provider-overrides.json`. Il ajoute
`RESOLVER_V2` et normalise la base :

- `frembed.cv` est remplacé par `https://frembed.blog` dans `apply()` ;
- `cHeaders` construit `Referer` et `Origin` depuis l'origine finale de la
  requête ;
- `cServerTarget` suit `/api/stream` avec les bons en-têtes, récupère l'URL de
  redirection finale et ignore les pages « Video not found » ;
- `resolveV2` passe l'URL d'embed finale à `mhResolveEmbedAll` et conserve les
  filtres d'identité de la page Corsflix ; aucun contournement de 403, login
  ou anti-bot n'est ajouté.

Tests : le nouveau `tests/provider_corsflix_runtime_contract_test.py` passe. Il
simule le nouveau schéma `/api/films`, `/api/stream`, vérifie `Referer` et
`Origin` sur `frembed.blog`, le rejet de `link1` mort et le retour d'un
manifeste HLS. Le fixture utilise Inception en données simulées.

### Sonde publique bornée du wrapper corrigé

Requête publique The Matrix (TMDB 603, test borné `max_players=3`,
`timeout_ms=2500`) :

- 2 lignes retournées, toutes deux sur `strm6.uqload.vc`, qualité 360p,
  langue VF, titre `Corsflix [VF] The Matrix` ;
- premier flux : HTTP **200**, `Content-Type: application/vnd.apple.mpegurl`,
  537 octets, corps `#EXTM3U` lisible ;
- l'identité de contenu n'est **pas** vérifiée par ce wrapper (pas de champ
  d'identité source prouvé) ;
- `link1`/Dood est bien ignoré et aucune requête vers `frembed.cv` n'est faite.

Portée : preuve de flux HLS candidat au niveau wrapper V2 local. Les octets
publiés `providers/corsflix--nuvio--2c09353cf992cca1.js` et le script actif
`corsflix_runtime_v1.py` n'ont pas été remplacés. Le fixed-point publié reste
valide ; le candidat V2 n'est pas encore câblé dans les overrides.

## 4. Flixer : bloqué faute de source publique prouvée

Inspection publique bornée de `flixer.gd/watch/movie/603` et des chunks
`assets/js/index-20320195.js`, `VideoPlayer-20320195.js`,
`PlayerEmbedPage-20320195.js`, `MoviesPage-20320195.js` :

- les routes de recherche `/?s=...` et `/search?q=...` renvoient une coque SPA
  sans résultats exploitables ;
- le miroir TMDB public `plsdontscrapemelove.flixer.gd/api/tmdb/...` fonctionne
  pour la recherche et l'identité, mais aucun endpoint public de sources
  vidéo n'a été trouvé dans les chunks inspectés ;
- `PlayerEmbedPage` est une iframe générique ; aucun flux, iframe ou manifeste
  n'est exposé dans le HTML statique.

Aucun patch Flixer n'est écrit et aucune activation n'est tentée. Le provider
reste `no_streams`. La prochaine hypothèse devra d'abord prouver un endpoint
public de sources sans login, sans jeton privé et sans contournement. Sinon le
cas reste un manque de données publiques à consigner, pas une réparation.

## 5. Entrée d'un provider à login ou secrets

`scripts/add_provider.py` ajoute `refuse_operator_credential_provider()` :

- `stage()` refuse avant toute écriture un provider dont la demande déclare un
  login, un compte obligatoire ou des secrets opérateur : drapeaux booléens
  (`requires_login`, `requiresLogin`, `requires_operator_credentials`, etc.),
  objets `access`/`auth`/`requires`, champs `login_url`/`auth_url`, URLs ou
  routes `/login`, `/signin`, `/sign-in`, `/connexion`, `/auth/login` ;
- `finalize()` refuse aussi avant activation si le rapport de lab révèle un
  motif `requires_login`, `login_required`, `requires_operator_credentials`,
  `secrets_required`, etc. ;
- le message impose « onboarding refused, history only » et aucun secret n'est
  demandé ni stocké.

Tests : `tests/provider_onboarding_credentials_refusal_test.py` passe, ainsi
que `tests/add_provider_workflow_test.py` et
`tests/provider_public_institution_scope_test.py`.

## État de publication

- Ajoutés dans cette préparation : les deux scripts candidats
  `scripts/provider_patches/movieshunt_runtime_v2.py` et
  `scripts/provider_patches/corsflix_runtime_v2.py`, les scripts Brain
  concernés, `scripts/add_provider.py`, les tests et la porte CI
  `.github/workflows/github-actions-gate.yml`.
- Inchangés : `manifest.json`, `no-anime/manifest.json`, `provider_catalog.json`,
  `provider-overrides.json`, `PROVENANCE.json`, les scripts actifs
  `movieshunt_runtime_v1.py` et `corsflix_runtime_v1.py`, les fichiers
  `providers/movieshunt--*.js`, `providers/corsflix--*.js`, et les catalogues
  publiés. Le fixed-point publié reste donc valide.
- Prochaine étape autorisée : rejouer un candidat exact issu de ces wrappers
  dans le pipeline borné, obtenir une preuve de lecture et d'identité complète,
  puis seulement publier selon le processus existant. Pour Flixer, d'abord
  trouver une source publique prouvée.

## Mise à jour du 26 décembre 2026

### Finalize : archivage immédiat des providers à login

- `scripts/add_provider.py` : `finalize()` archive le provider via
  `manage_provider_lifecycle.archive_onboarding_credential_provider()` dès que
  le lab révèle un motif de login/credentials ; il n'est plus laissé en attente.
- L'archivage déplace les octets vers `provider-old/`, retire le provider des
  manifestes, du catalogue, des projections statiques et des files pending ;
  l'opération est idempotente.
- Commit : `558adb42b fix(onboarding): archive credential providers revealed by lab`.
- Tests ciblés passés : `provider_onboarding_credentials_refusal_test.py`,
  `provider_onboarding_lab_login_archive_test.py`, `add_provider_workflow_test.py`.

### MoviesHunt V2 câblé et publié

- `provider-overrides.json` pointe désormais `provider_lego_scripts` vers
  `scripts/provider_patches/movieshunt_runtime_v2.py` (V1 conservé intact).
- Bundle publié : `providers/movieshunt--nuvio--971a3559552426fc.js` ;
  `manifest.json`, `no-anime/manifest.json`, `PROVENANCE.json` et
  `provider-v3-materialization.json` sont alignés sur ces octets exacts.
- Parcours V2 borné : liens HubCloud directs collectés sur toutes les options
  d'abord, pages TBOX suivies seulement en secours si aucun lien direct ;
  exclusion des liens morts `star.server-7.workers.dev` et `pixeldrain.dev/u/`.
- Preuve bornée exacte sur les octets publiés (fixture Sinners, TMDB `1233413`,
  IMDb `tt31193180`) : 6 exécutions, 1 succès complet avec 1 flux,
  `HTTP 206`, `video/x-matroska`, en-tête EBML, hôte
  `cdn.netflixprod.workers.dev`, identité `tt31193180`/`1233413`.
- Limite réelle observée : les autres liens HubCloud/Google Drive répondent
  `403` quota dépassé ou expirent, et le flux frais alterne `206`/`403` selon
  la cadence. Les runs sans flux sont donc normaux tant que le quota amont
  reste instable ; aucune preuve n'a été fabriquée.

### Autres problèmes signalés (diagnostic borné initial)

- **Zom 100 S1E2 (anime)** : TMDB `217766`, S1E2 « Bucket List of the Dead ».
  Sondes bornées des providers VF : `hianime` retourne 2 flux (dont 1 doublage
  français `language=fr`), `mugiwarastream` retourne 1 flux doublage français
  `language=fr` ; `anime-sama` trouve la page VF mais ses lecteurs échouent
  (403/401), et `franime`, `french-anime`, `animeonsen`, `waveanime`, `neko-sama`
  retournent 0 flux. Le problème client reste à reproduire côté sélection VF.
- **Spartacus S00E2** : le fixture du lab pour S00E1 attend « Past
  Transgressions » (saison 0 assimilée à *Gods of the Arena*). Les providers
  qui affichent « Blood and Sand » semblent résoudre la saison 1 au lieu de la
  saison 0 ; correction non appliquée sans preuve bornée par provider.
- **Lenteur générale** : non mesurée de façon fiable dans ce tour ; le coût
  des sondes média séquentielles et des limites réseau par provider reste la
  piste principale.

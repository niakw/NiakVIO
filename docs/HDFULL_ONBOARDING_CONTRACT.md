# Contrat d'onboarding — HDFull (pending)

HDFull est le premier provider général hub ajouté depuis l'Excel de candidats.
Il est volontairement en attente : aucune lecture n'est prouvée à ce jour.

## État actuel

- Catalogue : 75 providers ; HDFull est dans `manifest.json` et
  `no-anime/manifest.json` avec `enabled=false` et le fichier
  `provider-disabled/hdfull--nuvio--3a76641949ba4d9b.js`.
- Provenance : `activation_mode=onboarding_pending_learning`,
  `check_status=pending_learning`.
- Hub : `https://dominioshdfull.com/` ; endpoint direct observé :
  `https://hdfull.love/`. Le seul domaine joignable renvoie `/login` : le lab
  s'arrête en `runtime_empty`, sans média vérifié.
- HDFull est exclu de l'autorité statique, de la matérialisation, des planchers
  de version et du runtime tant qu'il reste pending (`onboarding_pending_learning`
  est traité comme `bulk_onboarding_pending` par
  `scripts/current_provider_scope.py`).
- Le bundle pending et sa preuve sont un fixed-point du minimizer ; le test
  `tests/provider_pending_minimizer_test.py` le vérifie pour tous les providers
  pending des quatre manifests.

## Ce qu'il faut pour changer d'état

1. **Accès autorisé** : un compte ou une session fournis par l'opérateur. Les
   identifiants ne doivent jamais être écrits dans le dépôt, un manifest ou un
   bundle. Ils passent uniquement par deux secrets GitHub du dépôt :
   `HDFULL_USERNAME` et `HDFULL_PASSWORD`. Le contrôle local
   `python3 scripts/check_hdfull_onboarding_preflight.py` vérifie l'état
   `disabled/pending_learning`, l'intégrité SHA des octets et la seule présence
   de ces secrets (booléens, sans valeur, sans réseau et sans login). Il reste
   bloqué tant que les deux secrets manquent et ne donne aucune autorité
   d'activation ou de publication.
2. **Preuve de lecture réelle** : une observation authentifiée qui identifie le
   bon catalogue, le bon épisode (identité canonique TMDB/IMDb via
   `scripts/canonical_media_identity.cjs`), puis un média terminal lisible.
   Un HTTP 200, une page de catalogue ou un flux compté ne suffisent pas.
   Aucune prétention de lecture n'est autorisée sans cette preuve.
3. **Activation séparée et prouvée** : l'activation n'est pas une édition
   manuelle des bundles générés. Elle passe par la transaction d'activation
   prévue (mise à jour `PROVENANCE.json`, `provider-overrides.json`, catalogue,
   manifests), puis par la rematérialisation canonique et les contrôles
   obligatoires :
   `reapply_published_overrides.py`, `finalize_provider_v3_minimizer.py`,
   `reconcile_provider_static_authority.py --apply`,
   `sync_release_versions.py`, `generate_language_manifests.py`,
   `generate_release_hashes.py`, `validate_release_integrity.py`.
4. **CI** : `Provider Non-Regression`, `Workflow Gate`, `Verify & Publish`,
   `Projection Reconcile` et `Provider Disabled Lifecycle` doivent rester verts.
   Le gate `CORE - Finalize Accepted Release` dépend du blocage externe Nuvio
   documenté dans `docs/NUVIO_CLIENT_CONTRACT_AUDIT_2026-12-25.md`.

## Commande de test isolée et critère de sortie

- **GitHub (lecture seule)** : lancer le workflow `PROVIDER - HDFull Preflight`
  (Actions → Run workflow). Il transmet uniquement `HDFULL_USERNAME` et
  `HDFULL_PASSWORD` au préflight, n'écrit aucun secret dans l'artefact et
  vérifie que les fichiers de production restent identiques.
- **Local** :
  `python3 tests/hdfull_onboarding_preflight_test.py && python3 scripts/check_hdfull_onboarding_preflight.py`.
- **Sans secrets** : le statut doit être `blocked_waiting_operator_secrets`
  avec `secrets_present=0/2`, `activation_allowed=false`,
  `login_attempted=false` et `publication_authority=false`. C'est le résultat
  attendu aujourd'hui : HDFull reste `disabled/pending_learning`.
- **Avec les deux secrets** : le statut passe à
  `ready_for_operator_authorized_onboarding_lab`, mais
  `activation_allowed=false` reste obligatoire. Le run suivant doit être un lab
  d'observation authentifié isolé qui prouve une lecture média réelle et
  l'identité canonique de l'œuvre ; l'activation reste une transaction séparée
  avec les contrôles obligatoires ci-dessous.
- **Arrêt fail-closed** : si le statut est
  `blocked_hdfull_pending_state_invalid`, si un SHA ne correspond pas, si un
  secret est manquant, ou si une autorité de mutation/publication est vraie,
  arrêter et restaurer l'état `disabled/pending_learning` sans tenter de login.

## Arrêt

Si l'accès authentifié ne peut pas être obtenu ou si la lecture reste nulle,
HDFull reste `disabled` / `onboarding_pending_learning`. Ne pas contourner le
login, ne pas créer de compte sur le site, ne pas activer sur simple preuve
d'URL ou de page.

Le même contrat s'applique si un deuxième provider hub de l'Excel est ajouté
plus tard : il entre en pending, sans autorité runtime, jusqu'à preuve de
lecture complète.

# Prochaine preuve Brain — un seul représentant (25 décembre 2026)

Ce document prépare le prochain essai de réparation Brain. Il n'est ni une
preuve de lecture ni une autorisation de publication. Le compteur produit
reste **0 réparation certifiée**. Les campagnes de masse restent suspendues
tant qu'un représentant n'a pas franchi la frontière terminale.

## État observé

- `main` = `d0122641c` (lifecycle bot), après le correctif pending/release
  `5.21.231` (`847867f7f`).
- Dernier census persisté : run `51705582306`, source `a9f3403cd54c7`.
  `hexa` et `flixer` y sont `NO PROOF` (`provider_network_zero_result×3`) et
  présents dans les files de réparation.
- Registre LEARN : `automation/provider-repair-learn-handoff-v1.json` conserve
  sept handoffs avec `preferredProfile` (`hexa`, `fsharetv`, `hianime`, `flixer`,
  `moviebite`, `neonflix`, `vidlink`) et `shuttletv` sans profil préféré.

## Représentant retenu : `hexa`

- Handoff : `owner=LEARN`, `status=pending`, `lastRepairRunId=50046709897`.
- Profil préféré : `external_player_script_request_bootstrap_v1`.
- Frontière : stage `player`, réponse joueur HTML avec 4 ressources script
  (`cross_origin` + `same_origin`), cause `media_extraction_gap`,
  `preferredReason=player_html_has_unfetched_same_origin_script_resources`.
- Point fort : un enfant source-pinned exact reconstructible existe déjà
  (`preferredSourceChildSha256=8f72a16df06d5d4aaeca122882fea8d613766ea3f3a44c543e8deb29eea9869f`).
- Bytes publiés courants : `providers/hexa--nuvio--458b6d401efa823d.js`,
  SHA-256 `458b6d401efa823d5eea247b8f1e00462d791bfaeb04c4baa9144f304e13c950`.

## Blocage corrigé le 25/12

Le workflow `.github/workflows/brain-executed-causal-learning-dispatch.yml`
(ajouté le 17/12, commit `eb8c47c6e`) exigeait l'ancien SHA de `50046709897`
(`sourceProviderArtifactSha256 == current_sha256(provider)`) et un lot complet
de 8. Or les bytes publiés ont changé depuis le 17/12 (`458b6d40…` pour Hexa
contre `f3592e8a…` enregistré dans le handoff), et `hianime`, `moviebite`,
`vidlink` ne sont plus dans les files éligibles (`shuttletv` n'a plus de
`preferredProfile`). Le workflow rejetait donc tout le lot et son déclencheur
`push` se relançait à chaque édition.

Il est maintenant **manuel uniquement** (`workflow_dispatch`, aucun `push`),
**un seul fournisseur** ciblé (défaut `hexa`, budget 1–60 minutes), et vérifie
les bytes publiés courants sans exiger l'ancien SHA. Il exige : fournisseur
présent dans le census courant (hors disabled), handoff `LEARN`/`pending`,
profil exécutable parmi `external_player_script_request_bootstrap_v1` et
`document_request_contract_mining_v2`, plan et census du même run. Le SHA
historique est seulement journalisé (`historical_source_sha=`).

## Une seule action admissible

Un dispatch manuel, budgété, sur le seul `hexa`, avec les bytes courants et
sans publication :

```bash
gh workflow run brain-executed-causal-learning-dispatch.yml \
  --repo niakw/NiakVIO --ref main \
  -f provider=hexa -f budget_minutes=25
```

Équivalent direct (mêmes gardes dans le Learning Lab) :

```bash
gh workflow run brain-learning-lab.yml --repo niakw/NiakVIO --ref main \
  -f target_provider=hexa \
  -f slot_remaining_minutes=25 \
  -f slot_phase=1 \
  -f architecture_force=false \
  -f publish_proposal=false
```

Un run réel a été dispatché le 25/12 après cette préparation (voir ci-dessous).

## Résultat du run réel `hexa` du 25 décembre (négatif)

- Dispatch borné : run `51854519249` (`brain-executed-causal-learning-dispatch.yml`)
  sur `289f68256`, terminé `success` ; Learning Lab lié : run `51854618523`,
  terminé `success`, artefact `17875067390`.
- Traitement : `processedThisRun=["hexa"]`, `pendingProviders=["hexa"]`,
  `retryProviders=["hexa"]` ; `targeted-lab-summary.json` a `providers=[]` et
  `providerId=hexa`.
- Mémoire d'expérience : profil `document_request_contract_mining_v6`,
  signature `3c32c0eb787131113c41fd84`, `attempts=2`, `successes=0`,
  `lastOutcome=rejected`, `lastReason=safety_gate:no_playable_proof`,
  `executionObserved=false`, `generationAttemptObserved=false`.
- Aucune réparation acceptée ni proposition de réparation pour `hexa` n'a été
  produite (`repair-proposal.json` ne contient pas `hexa`). Le run vert atteste
  l'exécution du workflow, pas une réparation.
- Précision du 25/12 sur les drapeaux : dans le code,
  `generationAttemptObserved=false` signifie seulement qu'aucun résultat
  `not_generated` n'a été enregistré ; ce n'est pas une preuve qu'aucun
  candidat n'a été généré. Le rejet `safety_gate:no_playable_proof` est produit
  par `_quick_compare_results()` après génération et retest d'un candidat
  (`scripts/run_adaptive_quick_repair.py`). Le run a donc généré et testé un
  candidat, puis l'a rejeté faute de preuve jouable ; il n'a pas produit de
  réparation acceptée. `executionObserved=false` ne doit pas non plus être lu
  comme une absence totale de test candidat.
- Conclusion : **0 réparation certifiée**, aucune réparation acceptée ni
  proposition de réparation. La première frontière bloquante est l'absence de
  preuve jouable après la stratégie ciblée (`safety_gate`). Ne pas relancer la
  même signature sans nouvelle hypothèse causale ni ouvrir de lot.
- Mise à jour du 25/12 au soir : la cause du zéro-génération sur `wookafr`
  (profils vides masqués) est corrigée et diagnostiquée ; voir
  `docs/ACTIVE_PROVIDER_REPAIR_PREP_2026-12-25.md`. Le compteur reste à
  **0 réparation certifiée** tant qu'aucune preuve terminale n'est obtenue.

## Critères de sortie

- **Succès** : un candidat nouveau généré, compilé, appliqué, rematérialisé et
  rejoué sur les bytes publiés courants, puis une preuve terminale sur le client
  officiel (média décodé, bonne identité, audio/sous-titres vérifiés). Cette
  preuve reste obligatoire avant toute publication.
- **Arrêt** : si la lecture reste négative, consigner `0 réparation` avec la
  première frontière causale bloquante et le fingerprint négatif. Au plus deux
  hypothèses nouvelles par signature, puis changer de représentant ou différer
  la famille.
- Ne jamais compter un workflow vert, un nombre de flux ou une génération comme
  une réparation certifiée.

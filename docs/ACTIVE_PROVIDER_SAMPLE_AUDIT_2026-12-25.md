# Audit ciblé de 5 providers actifs — 25 décembre 2026

Vue en lecture seule. Aucune mutation, désactivation, activation ou publication
n'est décidée par cet audit.

## Source

- Rapport de disponibilité : workflow `availability.yml`, run `51832196679`,
  terminé `success` le 25 décembre 2026 à 18:56 UTC.
- Artefact : `17866896290` (`health-results.json`, 73 providers actifs testés).
- Chaque provider retenu a été testé sur un seul fixture primaire ; la
  classification CI est `inconclusive`. Les compteurs d'identité vérifiée sont
  donc des observations, pas des preuves terminales.

## Échantillon retenu : les 5 cas actifs les plus dégradés

| Provider | Statut | Score | Fixture | Flux jouables | Payload vérifié | Identité vérifiée | Cause observée |
|---|---|---|---|---|---|---|---|
| `vuflix` | `unavailable` | 15 | Inception | 0 | 0 | 0 | `provider_http_unavailable` |
| `movieshunt` | `degraded` | 100 | The Matrix | 0 | 0 | 0 | `stream_http_blocked` (hôte `star.server-7.workers.dev`) |
| `corsflix` | `no_streams` | 85 | Inception | 0 | 0 | 0 | `content_lookup_completed_no_streams` |
| `flixer` | `no_streams` | 100 | Inception | 0 | 0 | 0 | `content_lookup_completed_no_streams` |
| `hexa` | `no_streams` | 100 | Inception | 0 | 0 | 0 | `content_lookup_completed_no_streams` |

## Lecture et prochaines actions proposées

1. **`movieshunt`** : le provider répond mais le flux est bloqué en HTTP
   (`stream_http_blocked`). C'est le cas le plus proche d'une réparation
   provider ciblée : vérifier l'hôte bloqué et la réponse, puis une seule
   hypothèse de réparation bornée.
2. **`vuflix`** : indisponibilité HTTP du provider (`provider_http_unavailable`).
   Recontrôler le domaine/transport avant toute réparation Brain ; aucune
   conclusion d'identité possible.
3. **`corsflix`** : la recherche aboutit mais ne retourne aucun flux
   (`content_lookup_completed_no_streams`). Candidat à une réparation
   d'extraction ciblée, sur un seul fixture représentatif.
4. **`flixer`** : même cause `no_streams` que `corsflix` ; traiter comme un
   sibling séparé, sans fanout avant un premier gain prouvé.
5. **`hexa`** : `no_streams` dans ce rapport, et le run Learning borné
   `51854618523` du 25 décembre s'est terminé sans réparation acceptée
   (`safety_gate:no_playable_proof`). Ne pas relancer la même signature sans
   nouvelle hypothèse causale.

## Limites

- Aucun de ces cinq providers n'a de flux jouable ni d'identité vérifiée dans
  cet échantillon.
- Aucun n'est désactivé automatiquement par ce rapport : les statuts sont
  inconclusifs et ne prouvent pas une panne définitive.
- Aucune campagne de masse n'est lancée. La prochaine étape utile est une
  seule expérience ciblée sur `movieshunt` ou `corsflix`, avec critère de sortie
  média + identité et arrêt explicite en cas d'échec.

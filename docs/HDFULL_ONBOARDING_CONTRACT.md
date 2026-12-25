# HDFull — provider archivé (exigence de login)

HDFull est **archivé** et n'est plus un provider courant. Il n'est ni utilisable
ni activable dans NiakVIO.

## Règle appliquée

Un provider qui exige un compte, un login ou des secrets opérateur pour être
utilisé est désactivé et placé immédiatement dans l'historique. Il ne doit
jamais demander de secrets à l'opérateur pour fonctionner.

## État final

- Cycle de vie : `archived-provider-old`, raison
  `disabled_requires_operator_credentials`.
- Octets : `provider-old/providers/hdfull--nuvio--3a76641949ba4d9b.js`.
- Base : `provider-old/provider-bases/hdfull--base--0dbbfcee1b39aaeb.js`.
- Catalogue, `manifest.json`, projections et listes d'autorité courante :
  HDFull est absent.
- Le domaine observé renvoyait `/login` et aucun média n'a été vérifié.
- Aucun workflow, script ou test ne demande ou ne transmet de secrets HDFull.
- Aucune activation, publication ou tentative de connexion n'est autorisée.

## Réversibilité

L'archive conserve les octets exacts pour l'histoire du projet. Une
réintégration éventuelle ne peut se faire qu'avec un accès public sans compte,
sans login et sans secret, puis avec une preuve de lecture réelle et les gates
de publication habituels.

# Blocage du contrat client Nuvio — décision au 25 décembre 2026

Décision : **maintenir le blocage** jusqu'à une ré-audit native du lecteur.
Date de revue : **8 janvier 2027**.

Cette décision ne remplace pas l'audit détaillé
`docs/NUVIO_CLIENT_CONTRACT_AUDIT_2026-12-25.md`. Elle fixe les références
épinglées qui bloquent et la prochaine date de revue. Aucune référence
`verified_ref`, `contract_ref` ou `accepted_ref` n'est avancée.

## Références épinglées qui bloquent

| Client | Référence auditée épinglée (`verified_ref` / `contract_ref`) | Référence acceptée (`accepted_ref`) | Tête observée | Contrat dur | Sémantique lecteur |
|---|---|---|---|---:|---:|
| `nuvio-mobile` | `dd0e84704df5e4d746e28b9d6556305332ff3483` | `b66f7725ca08f0455e5097797253a2d7ac432f84` | `d1f88ea796741f3196017aa3026efc6de9c62970` | 17 | 23 |
| `nuvio-desktop` | `c0eb7bfa7c74820bd189a63a48ae364af8bb3058` | `35bdb2a77ca86b4141588832a3fc3ca0c80bfc4d` | `1d282e566d35438e20906bf5e71ac8cabef03797` | 26 | 19 |
| `nuvio-tv` | `67bbb3c3f3be2235e3abb7fda9c4670f97df8448` | `253eaf6d4de85932e08124ca9dc83eff060091b0` | `29184842c62eedffd60082ff250f060303b7492e` | 11 | 100 |

## Constat

Le rapport frais généré le 25 décembre 2026 à 17:09:59Z par
`python3 scripts/check_nuvio_client_upstreams.py --no-fail` garde les trois
clients en `contract_review_required` avec `auto_advance_safe=false` et un
historique linéaire `ahead`.

Les trois clients ont des chemins de contrat dur modifiés et des fichiers
sémantiques lecteur modifiés depuis leur référence auditée épinglée. Aucune
ré-audit native du lecteur n'a été exécutée dans cet environnement. Le rapport
source et les listes complètes de fichiers restent dans
`docs/NUVIO_CLIENT_CONTRACT_AUDIT_2026-12-25.md`.

## Ce qui reste interdit pendant le blocage

- avancer `verified_ref` ou `contract_ref` sans ré-audit native ;
- avancer `accepted_ref` avec `auto_advance_safe` ;
- lancer `CORE - Finalize Accepted Release` avec
  `contract_review_required`.

## Conditions de sortie

1. Exécuter la ré-audit native du lecteur sur le runtime officiel et la tête
   exacte de chaque client.
2. Consigner le résultat dans le registre client et les notes d'audit.
3. Avancer les références seulement après cette ré-audit.
4. Régénérer le rapport et vérifier que les trois clients repassent `verified`.

## Revue

À la date du **8 janvier 2027**, régénérer le rapport frais et cette décision.
L'enregistrement machine est
`automation/nuvio-client-contract-review-decision.json`.

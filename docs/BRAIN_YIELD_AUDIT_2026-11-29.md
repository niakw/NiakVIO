# Brain — audit de rendement 2026-11-29

## Périmètre et résultat

Sources immuables : main `a99ddee7a03b479631207629491d0e2c8f932441`, mémoire `d5906630e589b5eaadc0c9e052cf830f2142208b`, census 46194220517, Fast 46192936549. Aucun téléchargement de média ni modification de provider. Le rapport agrégé est dans [brain-yield-audit-2026-11-29.json](../automation/brain-yield-audit-2026-11-29.json). Les lignes agrégées ne sont pas des exécutions indépendantes ; un compteur d'essais peut regrouper plusieurs observations. Les empreintes SHA-256 présentes ne prouvent pas à elles seules une exécution correcte.

- FULL OK : 6/111; dernière tentative : 0 réparation acceptée rapportée.
- Learning : 2749 lignes, 78 providers, 2403 lignes déclarées exécutées, 35 avec les deux empreintes, 47 avec détail de résultat. 2149 lignes exécutées sans verdict causal explicite.
- Profil générique : 1080 lignes exécutées. Ce volume ne vaut pas succès et n'établit pas des doublons exacts.
- Fast : 3 vagues, 3 vagues auditées sans progrès, 0 acceptation rapportée, 439.077 secondes. Le champ causalProgressObserved signifie que le tableau d'audit existe, pas qu'un progrès a eu lieu.

## Observations indépendantes

Fast 46192936549 a importé 2639 négatifs et exécuté trois profils distincts; zéro réparation. Learning 46195579819 a échoué sur un ancrage ambigu du registre d'architecture FORCE; ce run n'est pas une preuve d'échec fonctionnel d'une nouvelle mutation. Le run de sécurité 46197232314 a relevé 455 alertes ouvertes, dont 78 high/critical courantes (77 providers); CodeQL 46195579810 SUCCESS signifie analyse terminée, pas absence d'alerte.

## Contrat de mesure et benchmark

Reproduire sur les JSON source-pinnés : `node scripts/audit_brain_yield.mjs learning.json fast.json census.json`. Tester le contrat sans réseau : `node tests/brain_yield_audit_test.mjs`. Cette vérification synthétique mesure la fiabilité des compteurs, pas le taux de réparation du moteur. Le prochain benchmark de capacité doit employer des fixtures autorisées et déterministes (parseur, identité film/épisode, contexte de lecture, transport local et composition de Blocs), avec baseline immuable et test caché indépendant. Comparer chaque stratégie sur les mêmes données et publier les étapes généré/compilé/appliqué/exécuté/validé, temps et non-régression; garder les échecs d'environnement séparés. Une réparation réelle nécessite toujours la preuve actuelle prévue par le produit. Ne pas augmenter le budget ni propager des hypothèses avant d'avoir mesuré leur bénéfice causal.

## Priorités ouvertes

1. Traçabilité : rendre explicites les empreintes et résultats lors de nouvelles expériences ; ne pas reconstruire artificiellement les champs historiques manquants.
2. Composition : comparer A, B et A+B sur un oracle déterministe, sans changer les garde-fous. Le code contient déjà un mécanisme de composition déclarative et un carryover inter-vagues; leur présence ne prouve pas une amélioration.
3. Mesurer la génération de solutions nouvelles et isoler le coût de chaque étage ; distinguer les stratégies jamais exécutées et les échecs réellement exercés.
4. Qualifier la sécurité et les différences de clients; ne pas compter les scans verts ou les réponses HTTP comme preuve de lecture.

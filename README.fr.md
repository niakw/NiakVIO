<div align="center">
  <img src="assets/branding/niakvio-logo.svg" alt="NiakVIO" width="560">

  <p><a href="README.md">English</a> · <strong>Français</strong></p>
  <h3>Une seule couche providers maintenue pour Nuvio.</h3>
  <p>
    <kbd>Catalogue dynamique</kbd>
    <kbd>VO / VF</kbd>
    <kbd>TV · Mobile · Desktop</kbd>
    <kbd>Provider v3</kbd>
  </p>
  <p>Connaissance provider structurée, publication cache-safe et validation native sur les clients Nuvio officiels.</p>
</div>

<p align="center">
  <a href="#-installer-niakvio"><strong>Installer</strong></a> ·
  <a href="#-configuration-nuvio-recommandée"><strong>Setup</strong></a> ·
  <a href="#-comment-fonctionne-niakvio"><strong>Fonctionnement</strong></a> ·
  <a href="#-compatibilité-native"><strong>Labs natifs</strong></a> ·
  <a href="#-références-upstream--crédits"><strong>Upstreams</strong></a> ·
  <a href="#-sécurité-responsabilité--indépendance"><strong>Sécurité</strong></a>
</p>

---

## ⚡ Installer NiakVIO

> [!TIP]
> Pour la plupart des utilisateurs, commencez par le **manifest général**. Les autres projections utilisent la même couche providers maintenue avec une présentation plus ciblée.

### Recommandé — manifest général

```text
https://raw.githubusercontent.com/niakw/NiakVIO/refs/heads/main/manifest.json
```

<details>
<summary><strong>Autres projections</strong> — orientées français et/ou sans providers anime</summary>

<br>

**Manifest orienté français**

```text
https://raw.githubusercontent.com/niakw/NiakVIO/refs/heads/main/vf/manifest.json
```

**Manifest général sans providers orientés anime**

```text
https://raw.githubusercontent.com/niakw/NiakVIO/refs/heads/main/no-anime/manifest.json
```

**Manifest français sans providers orientés anime**

```text
https://raw.githubusercontent.com/niakw/NiakVIO/refs/heads/main/vf-no-anime/manifest.json
```

</details>

**Guide manifest :** [`docs/fr/how-to-add-manifest.md`](docs/fr/how-to-add-manifest.md)

**Mise à jour / actualisation / réinstallation / cache :** [`docs/fr/niakvio-update-reinstall-cache.md`](docs/fr/niakvio-update-reinstall-cache.md)

### Feed StreamBadge

```text
https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/stream-badges-fusion-v12.json
```

**Guide StreamBadge :** [`docs/fr/how-to-add-stream-badges.md`](docs/fr/how-to-add-stream-badges.md) · **Comprendre les badges techniques :** [`docs/fr/stream-badges-technical-guide.md`](docs/fr/stream-badges-technical-guide.md)

> [!NOTE]
> NiakVIO n’héberge aucune vidéo. Le projet maintient les métadonnées providers, la connaissance protocolaire structurée, les règles de compatibilité, les manifests et les bundles providers exécutés côté client.

> [!IMPORTANT]
> Les œuvres citées dans le code, les CI ou la documentation sont des **fixtures de test déterministes**, pas un catalogue. Voir [`TESTING_NOTICE.md`](TESTING_NOTICE.md) et [`DISCLAIMER.md`](DISCLAIMER.md).

---

## ✨ Pourquoi NiakVIO ?

NiakVIO est conçu pour la partie qui devient difficile avec le temps : **garder une grosse couche providers compréhensible quand les domaines, protocoles, clients et comportements de lecture évoluent**.

| | Ce qui reste explicite |
| --- | --- |
| **🔌 Catalogue** | Le catalogue visible est dérivé dynamiquement ; les états actif, disabled-lifecycle et pending non exécutable restent explicites au lieu d’être supprimés pour améliorer artificiellement un taux de réussite. |
| **🌍 Projections** | Les manifests général, francophone et sans anime viennent d’une seule couche maintenue. |
| **🧠 Connaissance** | Routes, sémantique des requêtes, identité média, domaines officiels et provenance vivent hors des bundles opaques publiés. |
| **🧩 Réparation** | Les défauts communs peuvent être traités au niveau Provider/Core/famille ; les changements incertains passent par des propositions Learning reviewables. |
| **🧪 Preuves natives** | TV Android, Mobile Android, Mobile iOS, macOS et Windows sont cinq frontières de compatibilité indépendantes. |
| **📦 Publication** | Versions providers, manifests, bundles adressés par contenu et métadonnées d’intégrité restent synchronisés. |
| **🛡️ Validation** | Zéro flux, mauvais média, média malformé et panne upstream d’un client restent des états distincts au lieu d’être maquillés en succès. |

<div align="center">
  <img src="assets/branding/how-it-works.png" alt="Fonctionnement de NiakVIO" width="820">
</div>

<details>
<summary><strong>NiakVIO vs un manifest provider brut</strong></summary>

<br>

Un provider ou manifest autonome peut très bien convenir. NiakVIO prend surtout son sens quand l’objectif devient un **gros catalogue providers mouvant qui doit rester maintenable sur plusieurs clients Nuvio**.

| Capacité | Provider / manifest brut | NiakVIO |
| --- | --- | --- |
| Installation | Un ou plusieurs manifests | Une couche maintenue avec plusieurs projections |
| Maintenance catalogue | Principalement manuelle | Scope actif/runtime dynamique + preuves historiques conservées |
| Source durable | Souvent le JS publié lui-même | ProviderBase v3 + DATA structurée + Bloc Provider/Core détenus |
| Connaissance routes | Souvent enfouie dans le code | Routes/requêtes/provenance structurées |
| Rotation domaines | Changement manuel/statique | Découverte hub officiel + refresh `official_site` borné |
| Types média | Type de lancement et capacité parfois mélangés | Capacité canonique séparée de la compatibilité transport Nuvio |
| Diagnostic | Souvent zéro flux / erreur générique | Preuves search, detail, episode, runtime, player, media et device |
| Réparation | Réécriture manuelle | Réparation famille/Core + propositions Learning reviewables |
| Couverture clients | Souvent extrapolée depuis un seul runtime | Cinq Labs natifs indépendants |
| Publication | Remplacement de fichier | Versions cache-safe + génération manifests + hashes d’intégrité |

</details>

---

## 🧩 Configuration Nuvio recommandée

<div align="center">
  <a href="https://github.com/NuvioMedia"><img src="assets/thanks/nuvio-bg.png" alt="Nuvio" width="150"></a>
  <p><strong>Gardez une stack simple : un outil par rôle.</strong></p>
</div>

| Providers | Métadonnées & catalogue | Sous-titres | Favoris & suivi |
| :---: | :---: | :---: | :---: |
| <img src="assets/branding/niakvio-mark.svg" alt="NiakVIO" width="52"><br>**NiakVIO** | <img src="assets/thanks/ultramax-bg.png" alt="Ultra MAX" width="52"><br>**Ultra MAX** | <img src="assets/thanks/subsense-bg.png" alt="SubSense" width="52"><br>**SubSense** | <img src="assets/thanks/simkl-bg.png" alt="SIMKL" width="52"><br>**SIMKL** |
| Une seule couche providers. | Découverte et rangées orientées métadonnées. | Addon dédié aux sous-titres. | Historique, favoris et tracking. |
| [Repository](https://github.com/niakw/NiakVIO) · [Manifest](https://raw.githubusercontent.com/niakw/NiakVIO/refs/heads/main/manifest.json) | [Ultra MAX](https://ultramax.vip) · [GitHub](https://github.com/PaRaN01a-hash/UltraMax) | [Configurer](https://subsense.nepiraw.com/configure) · [GitHub](https://github.com/NepiRaw/Stremio-SubSense) | [SIMKL](https://simkl.com) |

> [!TIP]
> **Stack cible simple :** 1 couche providers + 1 addon métadonnées/catalogue + 1 addon sous-titres + 1 service de suivi. Évitez d’empiler plusieurs packs providers qui se disputent le même rôle, sauf si vous les testez volontairement.

**Launcher Android TV facultatif — [NiakTV](https://github.com/niakw/NiakTV) :** un écran d’accueil Android TV personnalisable (Android TV 8+), conçu pour la télécommande, avec raccourcis d’applications, accès aux entrées HDMI, thèmes cinéma ou minimalistes, sans publicité ni télémétrie. Il peut afficher les reprises Nuvio lorsque l’application est installée et publie ces données, mais **NiakTV est indépendant et n’est pas nécessaire pour utiliser NiakVIO**. L’application est actuellement distribuée en APK de développement : consultez son [guide d’installation](https://github.com/niakw/NiakTV/blob/main/INSTALL.fr.md).

**Première installation ?** [`Installer Nuvio + NiakVIO pas à pas`](docs/fr/nuvio-installation.md)

---

## 🔄 Comment fonctionne NiakVIO

La surface publique reste simple ; la complexité est repoussée derrière des contrats explicites.

1. **La connaissance provider est normalisée** dans ProviderBase v3, DATA structurée et Bloc Provider/Core détenus.
2. **Le runtime est gaté et validé** sans transformer un zéro résultat en faux succès.
3. **Les bytes acceptés sont publiés atomiquement** avec manifests, versions et métadonnées d’intégrité synchronisés.

**Pour aller plus loin :** [`ARCHITECTURE.md`](ARCHITECTURE.md) · [`INSTALL.md`](INSTALL.md) · [`VALIDATION.md`](VALIDATION.md) · [`Roadmap Brain Repair`](BRAIN_REPAIR_ROADMAP.md) · [Audit métier et sécurité](docs/NIAKVIO_BRAIN_METIER_SECURITE_QUALITE_AUDIT_2026-11-07.md)

**Preuve de réparation :** actuellement aucune réparation de provider validée de bout en bout par le Brain. Les statuts historiques FULL/PARTIAL ne valent pas une relecture fraîche sur le code courant.

<details>
<summary><strong>Provider v3, DATA et contrats runtime</strong></summary>

<br>

Les bundles providers publiés sont reconstruits depuis :

```text
ProviderBase v3
+ DATA/connaissance statique provider structurée
+ Bloc PROVIDER.*
+ Bloc CORE.*
+ minimizer NiakVIO sécurisé
```

Les fichiers `providers/*.js` publiés sont des artefacts runtime adressés par contenu, **jamais des seeds de reconstruction**. Le JavaScript upstream/historique sert uniquement de connaissance et de provenance.

La source durable des routes est :

```text
provider.model.routeData
```

La reconnaissance conserve, lorsqu’ils sont connus, méthode, encodage/champs du body, `Referer`, `Origin`, type de réponse, placeholders, rôle, provenance et confiance. Une absence de route prouvée signifie **inconnu**, pas automatiquement mort ou quarantiné.

Règles runtime :

- gate capacité/type avant tout réseau provider ;
- enrichissement TMDB uniquement si le plan en a besoin ;
- identité scoped par œuvre/type/saison/épisode ;
- provider incompatible → `[]`, pas de recherche arbitraire ;
- Core ne traite les sorties qu’après présence de flux utiles ;
- zéro flux ne fabrique jamais un succès ;
- mauvais média = échec ;
- un flux cassé ne désactive jamais tout le provider.

</details>

<details>
<summary><strong>Types média — capacité sémantique vs transport Nuvio</strong></summary>

<br>

`canonicalSupportedTypes` décrit ce que le catalogue du provider sert réellement (`movie`, `tv`, `anime`). `supportedTypes` décrit comment Nuvio peut le lancer.

Un provider exclusivement anime peut donc légitimement exposer :

```json
{
  "canonicalSupportedTypes": ["anime"],
  "supportedTypes": ["anime", "tv"]
}
```

`tv` est l’alias de compatibilité de lancement épisodique de l’anime. NiakVIO ne synthétise pas `series` ; `movie` n’est exposé que si le provider déclare réellement une capacité canonique `movie`. Les alias de transport n’élargissent jamais la capacité sémantique.

Voir [`docs/media-type-transport-contract.md`](docs/media-type-transport-contract.md).

</details>

<details>
<summary><strong>CORE, Learning, Domain Refresh et publication</strong></summary>

<br>

- **Quick** — checks déterministes structure/runtime/unit/security/minimizer. Aucune réparation/reconstruction provider.
- **Deep** — observation réseau/hub plus large en lecture seule, health providers, projections, rapports et inventaires d’intégrité. Toujours aucune réparation/reconstruction Provider JS.
- **Learning** — chemin isolé d’évolution/réparation du code ; les changements proposés restent reviewables avant publication.
- **Domain Refresh** — maintenance volontairement limitée au DATA CONFIG `official_site` validé.

La publication est atomique et fail-closed. Tout changement des bytes providers publiés impose une synchronisation provider/manifest/cache/release, mais le bump n’est effectué qu’une fois la pile de validation acceptée.

`release-finalize.yml` finalise une génération acceptée au SHA exact. Une modification documentation, workflow ou harness n’impose **aucun bump provider/cache** tant que les bytes providers publiés restent identiques.

</details>

<details>
<summary><strong>Principaux workflows</strong></summary>

<br>

| Workflow | Responsabilité |
| --- | --- |
| `sync.yml` | **CORE - Verify & Publish** Quick/Deep |
| `release-finalize.yml` | finalisation de release acceptée au SHA exact |
| `provider-v3-reconstruct-routes.yml` | reconnaissance route-only / census `routeData` |
| `provider-v3-reconstruct-all.yml` | reconstruction complète Provider v3 + reverse byte proof |
| `brain-learning-lab.yml` | Learning sandbox + propositions reviewables |
| `domain-refresh.yml` | maintenance CONFIG `official_site` validée |
| `add-provider.yml` | onboarding provider structuré |
| `native-mobile-android-reader.yml` | preuves TV Android + Mobile Android |
| `native-mobile-ios-reader.yml` | preuves Mobile iOS |
| `native-desktop-reader-acceptance.yml` | preuves Desktop macOS + Windows |
| `native-corpus-device-targeted.yml` | diagnostics device/provider ciblés |
| `github-actions-gate.yml` | invariants sécurité workflows/repository |
| `codeql.yml` | CodeQL `security-extended` + audit dépendances production |
| `weekly-upstream-provider-discovery.yml` | découverte upstream read-only |
| `purge-actions-history.yml` | purge hebdomadaire de l’historique GitHub Actions obsolète |
| `brain-branch-maintenance.yml` | maintenance planifiée des branches de propositions Learning |

</details>

---

<!-- NIAKVIO_PROVIDER_RESULTS_START -->
## Providers actifs & résultats natifs vérifiés

<div align="center">

![PROVIDERS ACTIFS](https://img.shields.io/badge/PROVIDERS_ACTIFS-76-16a34a?style=for-the-badge)
![NATIFS VERIFIES](https://img.shields.io/badge/NATIFS_VERIFIES-13-2563eb?style=for-the-badge)
![PREUVES LECTEUR](https://img.shields.io/badge/PREUVES_LECTEUR-36-7c3aed?style=for-the-badge)
![DERNIERE PREUVE](https://img.shields.io/badge/DERNIERE_PREUVE-2026--12--08-334155?style=for-the-badge)

</div>

> **Ici, NiakVIO n'affiche que des succès natifs réellement conservés.** Une preuve signifie que le lecteur officiel Nuvio a atteint un état sain pour le **provider + fixture de test + device exacts**. L'absence de preuve n'est jamais maquillée en succès — et n'est pas non plus présentée comme un échec.

> **Cadre des œuvres citées :** les titres/épisodes du tableau sont des **fixtures de test**, pas un catalogue ni une offre de contenu. Les résultats décrivent uniquement une observation technique sanitizée. Voir [`TESTING_NOTICE.md`](TESTING_NOTICE.md) et [`DISCLAIMER.md`](DISCLAIMER.md).

**13 providers** disposent actuellement d'au moins une preuve lecteur native conservée, sur **18 cas de lecture distincts** et **1 plateforme native** déjà représentée. L'inventaire complet reste synchronisé automatiquement sur l'autorité Global + France.

### 📡 Couverture des lecteurs officiels

Cette vue distingue **support du lecteur** et **preuve positive conservée** : les cinq cibles natives sont suivies en permanence, même lorsqu'aucune preuve saine n'a encore été retenue pour l'une d'elles.

| Lecteur officiel | Preuves positives conservées | Providers avec preuve | Dernière preuve | État |
|---|---:|---:|---:|---|
| 📺 **TV** | **36** | **13** | `2026-12-08` | ✅ Couvert par une preuve native |
| 🤖 **Mobile Android** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |
| 🍎 **Mobile iOS** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |
| 🖥️ **Desktop macOS** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |
| 🪟 **Desktop Windows** | **0** | **0** | `—` | 🟡 Suivi actif · aucune preuve positive conservée |

### ✅ Lectures natives confirmées

| Provider | Fixtures de test réellement validées | Lecteurs officiels confirmés | Preuves | Dernière validation |
|---|---|---|---:|---:|
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/neko-sama.webp" width="42" alt="">&nbsp; **Neko-Sama** | 🎌 Attack On Titan 2013 S01E01 · Anime<br>🎌 Boruto Naruto Next Generations 2017 S01E01 · Anime<br>🎌 Chainsaw Man 2022 S01E01 · Anime<br>🎌 Demon Slayer Kimetsu No Yaiba 2019 S01E01 · Anime<br>🎌 High School Of The Dead 2010 S01E01 · Anime<br>🎌 Konosuba God S Blessing On This Wonderful World 2016 S01E01 · Anime<br>🎌 Tonikawa Over The Moon For You 2020 S01E01 · Anime | 📺 **TV** ✅ | **7** | `2026-12-08` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/kurage.webp" width="42" alt="">&nbsp; **Kurage** | 🎌 Chainsaw Man 2022 S01E01 · Anime<br>🎌 Dr Stone 2019 S01E01 · Anime<br>🎌 Jujutsu Kaisen 2020 S01E01 · Anime<br>🎌 My Hero Academia 2016 S01E01 · Anime<br>🎌 Tonikawa Over The Moon For You 2020 S01E01 · Anime | 📺 **TV** ✅ | **5** | `2026-12-08` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/french-manga.webp" width="42" alt="">&nbsp; **French-Manga** | 🎌 Chainsaw Man 2022 S01E01 · Anime<br>🎌 Demon Slayer Kimetsu No Yaiba 2019 S01E01 · Anime<br>🎌 Health Anime 95479 S1E1 · Anime<br>🎌 Sword Art Online 2012 S01E01 · Anime | 📺 **TV** ✅ | **4** | `2026-12-08` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/videasy.webp" width="42" alt="">&nbsp; **VidEasy** | 📺 Breaking Bad S01E01 · Série<br>🎌 Jujutsu Kaisen S01E01 · Anime<br>🎬 Sinners 2025 · Film<br>🎬 Sinners · Film | 📺 **TV** ✅ | **4** | `2026-08-23` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/castle.webp" width="42" alt="">&nbsp; **Castle** | 📺 Breaking Bad S01E01 · Série<br>🎌 Jujutsu Kaisen S01E01 · Anime<br>🎬 Sinners 2025 · Film | 📺 **TV** ✅ | **3** | `2026-08-23` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/hindmoviez.webp" width="42" alt="">&nbsp; **HindMoviez** | 📺 Breaking Bad S01E01 · Série<br>🎌 Jujutsu Kaisen S01E01 · Anime<br>🎬 Sinners 2025 · Film | 📺 **TV** ✅ | **3** | `2026-08-23` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/purstream.webp" width="42" alt="">&nbsp; **Purstream** | 📺 Breaking Bad S01E01 · Série<br>🎌 Jujutsu Kaisen S01E01 · Anime<br>🎬 Sinners 2025 · Film | 📺 **TV** ✅ | **3** | `2026-08-23` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/papadustream.webp" width="42" alt="">&nbsp; **Papadustream** | 🎬 Health Movie 157336 · Film<br>🎬 Joker 2019 · Film | 📺 **TV** ✅ | **2** | `2026-12-02` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anikototv.webp" width="42" alt="">&nbsp; **AnikotoTV** | 🎌 Jujutsu Kaisen S01E01 · Anime | 📺 **TV** ✅ | **1** | `2026-08-22` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anime-sama.webp" width="42" alt="">&nbsp; **Anime-Sama** | 🎌 Jujutsu Kaisen S01E01 · Anime | 📺 **TV** ✅ | **1** | `2026-08-23` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/animesama-co.webp" width="42" alt="">&nbsp; **AnimeSama.co (DLE Mirror)** | 🎌 Jujutsu Kaisen S01E01 · Anime | 📺 **TV** ✅ | **1** | `2026-08-22` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/hianime.webp" width="42" alt="">&nbsp; **HiAnime** | 🎌 Jujutsu Kaisen S01E01 · Anime | 📺 **TV** ✅ | **1** | `2026-08-22` |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/streamzo.webp" width="42" alt="">&nbsp; **StreamZo** | 🎬 Sinners 2025 · Film | 📺 **TV** ✅ | **1** | `2026-08-23` |

<details>
<summary><strong>🟢 Voir les 76 providers actifs</strong> — inventaire complet synchronisé au manifest</summary>

La liste ci-dessous décrit **l'état de publication**, pas une supposition sur la lecture. Les providers déjà prouvés natifs sont signalés ; les autres restent simplement actifs dans le manifest jusqu'à ce qu'une preuve positive soit conservée.

| Provider | Types publiés | État de confiance public |
|---|---|---|
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anikototv.webp" width="42" alt="">&nbsp; **AnikotoTV** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 1 validation lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anime-sama.webp" width="42" alt="">&nbsp; **Anime-Sama** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 1 validation lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/animesama-co.webp" width="42" alt="">&nbsp; **AnimeSama.co (DLE Mirror)** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 1 validation lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/castle.webp" width="42" alt="">&nbsp; **Castle** | 🎬 Film · 📺 Série | ✅ **Preuve native conservée** · 3 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/french-manga.webp" width="42" alt="">&nbsp; **French-Manga** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 4 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/hianime.webp" width="42" alt="">&nbsp; **HiAnime** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 1 validation lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/hindmoviez.webp" width="42" alt="">&nbsp; **HindMoviez** | 🎬 Film · 📺 Série | ✅ **Preuve native conservée** · 3 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/kurage.webp" width="42" alt="">&nbsp; **Kurage** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 5 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/neko-sama.webp" width="42" alt="">&nbsp; **Neko-Sama** | 🎌 Anime · 📺 Série | ✅ **Preuve native conservée** · 7 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/papadustream.webp" width="42" alt="">&nbsp; **Papadustream** | 🎬 Film · 📺 Série · 🎌 Anime | ✅ **Preuve native conservée** · 2 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/purstream.webp" width="42" alt="">&nbsp; **Purstream** | 🎬 Film · 📺 Série | ✅ **Preuve native conservée** · 3 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/streamzo.webp" width="42" alt="">&nbsp; **StreamZo** | 🎬 Film · 📺 Série · 🎌 Anime | ✅ **Preuve native conservée** · 1 validation lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/videasy.webp" width="42" alt="">&nbsp; **VidEasy** | 🎬 Film · 📺 Série | ✅ **Preuve native conservée** · 4 validations lecteur |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/1jour1film0626.webp" width="42" alt="">&nbsp; **1jour1film0626** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/67movies.webp" width="42" alt="">&nbsp; **67Movies** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anidb.webp" width="42" alt="">&nbsp; **AniDB** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/aniflix-uno.webp" width="42" alt="">&nbsp; **AniFlix** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/animejlprovider.webp" width="42" alt="">&nbsp; **AnimeJL** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/animeonsen.webp" width="42" alt="">&nbsp; **AnimeOnsen** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/anisama.webp" width="42" alt="">&nbsp; **Anisama** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/arrowtv.webp" width="42" alt="">&nbsp; **ArrowTV** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/boredflix.webp" width="42" alt="">&nbsp; **BoredFlix** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/cinegram.webp" width="42" alt="">&nbsp; **Cinegram** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/cinemabz.webp" width="42" alt="">&nbsp; **Cinema BZ** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/cinetimes.webp" width="42" alt="">&nbsp; **CineTimes** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/corsflix.webp" width="42" alt="">&nbsp; **CorsFlix** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/documentary-area.webp" width="42" alt="">&nbsp; **Documentary Area** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/dulourd.webp" width="42" alt="">&nbsp; **DuLourd** | 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/emnexmovies.webp" width="42" alt="">&nbsp; **EmnexMovies** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/fawesome.webp" width="42" alt="">&nbsp; **Fawesome** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/fexini.webp" width="42" alt="">&nbsp; **Fexini** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/film-a-revoir.webp" width="42" alt="">&nbsp; **Film à Revoir** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/flixer.webp" width="42" alt="">&nbsp; **Flixer** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/flixhq.webp" width="42" alt="">&nbsp; **FlixHQ** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/franime.webp" width="42" alt="">&nbsp; **FrAnime** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/frembed.webp" width="42" alt="">&nbsp; **Frembed** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/french-anime.webp" width="42" alt="">&nbsp; **French Anime** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/frenchstream.webp" width="42" alt="">&nbsp; **French-stream** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/fsharetv.webp" width="42" alt="">&nbsp; **FshareTV** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/fullanime.webp" width="42" alt="">&nbsp; **FullAnime** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/hexa.webp" width="42" alt="">&nbsp; **Hexa** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/ihavenotv.webp" width="42" alt="">&nbsp; **IHaveNoTV** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/kidraz.webp" width="42" alt="">&nbsp; **Kidraz** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/latestmovies.webp" width="42" alt="">&nbsp; **LatestMovies** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/meowtv.webp" width="42" alt="">&nbsp; **MeowTV** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/moiflix.webp" width="42" alt="">&nbsp; **Moiflix** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/moviebite.webp" width="42" alt="">&nbsp; **MovieBite** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/movieshunt.webp" width="42" alt="">&nbsp; **MoviesHunt** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/movish.webp" width="42" alt="">&nbsp; **Movish** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/movix-fr.webp" width="42" alt="">&nbsp; **Movix** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/movy.webp" width="42" alt="">&nbsp; **Movy** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/mugiwarastream.webp" width="42" alt="">&nbsp; **Mugiwara-no-Streaming** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/nakios.webp" width="42" alt="">&nbsp; **Nakios** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/neobam.webp" width="42" alt="">&nbsp; **Neobam** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/neonflix.webp" width="42" alt="">&nbsp; **Neonflix** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/overlook.webp" width="42" alt="">&nbsp; **Overlook** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/primewire.webp" width="42" alt="">&nbsp; **PrimeWire** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/pstream.webp" width="42" alt="">&nbsp; **PStream** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/rarefilmm.webp" width="42" alt="">&nbsp; **Rarefilmm** | 🎬 Film | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/reanime-to.webp" width="42" alt="">&nbsp; **Re:ANIME** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/rivestream-app.webp" width="42" alt="">&nbsp; **Rive / RiveStream** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/rivestream-ru.webp" width="42" alt="">&nbsp; **Rive alt RU** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/showbox.webp" width="42" alt="">&nbsp; **ShowBox** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/shuttletv.webp" width="42" alt="">&nbsp; **ShuttleTV** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/skstream.webp" width="42" alt="">&nbsp; **SKStream** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/stigstream.webp" width="42" alt="">&nbsp; **Stigstream** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/vidlink.webp" width="42" alt="">&nbsp; **VidLink** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/voirserie.webp" width="42" alt="">&nbsp; **VoirSerie** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/vuflix.webp" width="42" alt="">&nbsp; **Vuflix** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/watch-cartoon-online.webp" width="42" alt="">&nbsp; **Watch Cartoon Online** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/watchott.webp" width="42" alt="">&nbsp; **Watchott** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/waveanime.webp" width="42" alt="">&nbsp; **WaveAnime** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/webflix.webp" width="42" alt="">&nbsp; **Webflix** | 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/youtitou.webp" width="42" alt="">&nbsp; **YouTitou** | 🎌 Anime · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/zone-streaming.webp" width="42" alt="">&nbsp; **Zone-Streaming** | 🎬 Film · 📺 Série · 🎌 Anime | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |
| <img src="https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/72x32/zone-telechargement.webp" width="42" alt="">&nbsp; **Zone-Téléchargement** | 🎬 Film · 📺 Série | 🟢 **Actif dans le manifest** · prochaine preuve native conservée dès validation positive |

</details>

### Pourquoi ces résultats sont plus stricts qu'une simple liste de providers

| Contrôle | NiakVIO | Manifest/provider brut |
|---|---|---|
| Provider présent dans un manifest | ✅ | ✅ |
| Plusieurs upstreams comparés avant promotion | ✅ | Variable |
| Média final réellement atteint | ✅ | Non garanti |
| Lecteur officiel vérifié par plateforme | ✅ TV / Android / iOS / macOS / Windows | Non garanti |
| Identité œuvre / année / saison / épisode contrôlée | ✅ | Non garanti |
| HLS / DASH / média direct validé au-delà de l'extension URL | ✅ | Non garanti |
| Mauvais média jouable classé comme échec | ✅ | Non garanti |
| Repair Brain puis retest avant promotion | ✅ | Non |
| Dernier état sain + publication fail-closed | ✅ | Non garanti |
| Historique machine des preuves positives | ✅ | Variable |

**Lecture de la vitrine :** `✅` signifie *preuve positive conservée*, jamais simple détection d'URL. Les résultats affichés restent fixes tant qu'une nouvelle preuve native plus récente ne vient pas les compléter ; un run inconclusif ne détruit pas une preuve saine existante.

Source machine : [`automation/provider-device-results.json`](automation/provider-device-results.json) · Inventaire : [`provider_catalog.json`](provider_catalog.json) + [`manifest.json`](manifest.json) + [`vf/manifest.json`](vf/manifest.json) · Les prochains Deep/Brain/Labs enrichissent automatiquement cette vitrine uniquement avec des preuves positives qualifiées.
<!-- NIAKVIO_PROVIDER_RESULTS_END -->

---

## 🧪 Compatibilité native

> [!IMPORTANT]
> Une preuve Desktop ne vaut pas preuve Android/iOS/TV. **Chaque client/device officiel est une frontière de compatibilité indépendante.**

| Lab | Client officiel |
| --- | --- |
| **TV Android** | [NuvioTV](https://github.com/NuvioMedia/NuvioTV) |
| **Mobile Android** | [NuvioMobile](https://github.com/NuvioMedia/NuvioMobile) |
| **Mobile iOS** | [NuvioMobile](https://github.com/NuvioMedia/NuvioMobile) |
| **Desktop macOS** | [NuvioDesktop](https://github.com/NuvioMedia/NuvioDesktop) |
| **Desktop Windows** | [NuvioDesktop](https://github.com/NuvioMedia/NuvioDesktop) |

Les Labs consomment les clients officiels tels quels. Une erreur upstream de compilation, dépendance, packaging, runtime, player ou QuickJS reste visible au lieu d’être patchée dans NiakVIO uniquement pour fabriquer une CI verte.

<!-- NIAKVIO_NATIVE_ADAPTIVE_LAB_DOCS_V1 -->
<details>
<summary><strong>Scope d’acceptation native et échantillonnage adaptatif</strong></summary>

<br>

L’acceptation native dérive son dénominateur provider de `scripts/current_provider_scope.py:projection_active_provider_ids` : l’union exécutable active **Global + France-only**. Les lignes disabled-lifecycle et bulk-pending restent visibles comme état de maintenance/staging mais ne sont pas exécutées par les cinq Labs. `automation/evidence/hub-lab-matrix-46.json` reste une preuve historique. Les Labs natifs exécutent directement les projections de production réelles : `manifest.json` (Global) et `vf/manifest.json` (France). Les variantes `no-anime` restent des sous-ensembles fonctionnels publiés et sont validées sans doubler les coûteuses exécutions appareil.

Le corpus Lab ordinaire est adaptatif. `.github/triggers/rotating-popular-corpus.json` possède trois réserves globales récentes — **movie, TV et anime**. Une campagne native démarre avec **1 film + 1 épisode TV + 1 épisode anime**. Un provider/lane n’avance qu’après un résultat propre `0 streams`. Une preuve positive arrête la rotation ; une erreur runtime/load/timeout/transport/player/identité s’arrête et reste visible.

Les fixtures historiques de `.github/triggers/nuvio-client-lab.json` restent disponibles pour les diagnostics de régression ciblés, mais ne sont pas l’autorité d’échantillonnage global ordinaire.

</details>

---

## 📚 Références upstream & crédits

> [!NOTE]
> NiakVIO est indépendant. Les repositories upstream servent de **connaissance, preuve d’implémentation et provenance** — pas d’autorité de reconstruction NiakVIO.

| Projet | Apport utile | Rôle dans NiakVIO |
| --- | --- | --- |
| [<img src="assets/thanks/gowaru-bg.png" alt="Gowaru" width="110">](https://github.com/Gowaru/gowaru-nuvio-providers)<br>**[Gowaru](https://github.com/Gowaru/gowaru-nuvio-providers)** | Implémentations providers françaises et connaissance protocolaire locale. | **Référence / preuve** |
| [<img src="assets/thanks/yoru-bg.png" alt="Yoru" width="110">](https://github.com/yoruix/nuvio-providers)<br>**[Yoru](https://github.com/yoruix/nuvio-providers)** | Implémentations providers et conventions Nuvio utiles pour croiser runtime/interfaces. | **Référence / preuve** |
| [<img src="assets/thanks/deadlyrocket-bg.png" alt="All-in-One Nuvio" width="110">](https://github.com/NuvioPlugin/All-in-One-Nuvio)<br>**[All-in-One Nuvio](https://github.com/NuvioPlugin/All-in-One-Nuvio)** | Matériel international d’agrégation/référence. L’[ancien miroir D3adlyRocket](https://github.com/D3adlyRocket/All-in-One-Nuvio) reste utile pour la provenance historique. | **Référence / preuve + provenance historique** |

<details>
<summary><strong>Ce que signifie “connaissance upstream” ici</strong></summary>

<br>

NiakVIO peut utiliser les projets upstream pour apprendre ou vérifier la structure des endpoints, la sémantique des requêtes, le nommage provider, le comportement historique ou des conventions runtime. Cette connaissance est normalisée dans le modèle DATA / Provider/Core de NiakVIO avant publication.

L’objectif est de préserver **crédit et preuves** sans faire des bundles tiers publiés la source durable de vérité.

Voir [`UPSTREAMS.md`](UPSTREAMS.md).

</details>

---

## 🔐 Sécurité, responsabilité & indépendance

Le JavaScript provider est traité comme une entrée non fiable. NiakVIO utilise workers bornés, contrôles SSRF/réseau, sandboxing, vérifications d’identité, sanitization CI et publication fail-closed.

> [!CAUTION]
> NiakVIO est un projet communautaire indépendant, non affilié à Nuvio ni aux services tiers cités. Rien dans ce repository n’accorde de droits sur des médias/services tiers ni n’autorise le contournement d’une authentification, d’un paywall, d’un chiffrement ou d’un contrôle d’accès.

**Documents projet :** [`SECURITY.md`](SECURITY.md) · [`TESTING_NOTICE.md`](TESTING_NOTICE.md) · [`DISCLAIMER.md`](DISCLAIMER.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md) · [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) · [`LICENSE`](LICENSE) · [`NOTICE`](NOTICE)
## 🤝 Communauté et contributions

Les contributions et tests sont les bienvenus ! Rejoins les [Discussions GitHub](https://github.com/niakw/NiakVIO/discussions), consulte [CONTRIBUTING.md](CONTRIBUTING.md) et le dépôt [Brain-LLM](https://github.com/niakw/NiakVIO-Brain-LLM). Privilégie les bugs reproductibles, les tests et les preuves anonymisées.

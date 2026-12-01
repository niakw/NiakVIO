# Provider history & live classification — 132 current / historical archive

- Current manifest: **5.21.186**, providers: **132**.
- Historical snapshots are compared without cross-version fallback: **5.21.0 → 5.21.16 → 5.21.36 → current**.
- State legend: **🟢 positive**, **🟡 partial/degraded**, **🟠 LEARN debt**, **🔴 explicit failure**, **⚪ unknown/inconclusive**.
- A version/hash is not treated as green unless that exact snapshot has matching evidence.
- Live precedence for current: TV field evidence / current published-byte guard > reconstruction candidate > historical evidence.
- Desktop macOS field observation: **No provider returned a visible result on Desktop macOS in the user's current field test.**
- Non-regression policy: a known-good provider/lane is immutable until a replacement wins an A/B live check.

## Classification counts

- **LEARN**: 72
- **UNVERIFIED**: 44
- **CURRENT_RED**: 6
- **HISTORICAL_GREEN_UNRETESTED**: 3
- **CANDIDATE_GREEN**: 2
- **PROTECT**: 2
- **PARTIAL**: 1
- **PARTIAL_PROTECT**: 1
- **UPSTREAM_DRIFT**: 1

## Version regression watch

- Providers with at least one **🟢 historical snapshot** and a **🔴/🟠 current state**: **4**.
- `anikototv`, `kehflix`, `movieshunt`, `purstream`

## 132-current-provider matrix

| Provider | Types | Family | 5.21.0 state | 5.21.16 state | 5.21.36 state | Current state | Retained | 5.21.36 live | Current published/field | Class | Action |
|---|---|---|---|---|---|---|---:|---|---|---|---|
| 1jour1film0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `caec6c6a7d2bd4f3` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| 4khdhub | movie, tv | catalogue-html | 🔴 runtime-error · 1.0.37 / `4efd8276edad3398` | 🟡 provider-unreachable/playable-host · 1.0.46 / `e70dc206194911cc` | 🔴 no-streams · 1.0.60 / `18a059512a0cbd33` | 🔴 published-red · 1.0.105 / `c36aa30eaa709878` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| 67movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `d4923c727d1936d2` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| 7movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `091b1bea5b39e579` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| aether | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `abad67fe8ba729c6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| all-you-can-watch | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `0bf00884fa7723e0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| allwish | movie, tv | tmdb-direct-api | 🔴 runtime-error · 1.0.29 / `dd80ecdd13bc9c0f` | ⚪ provider-unreachable/inconclusive · 1.0.59 / `4840bc8a37b320d2` | 🟢 verified · 1.0.73 / `fae84d4c01870beb` | ⚪ current-untested · 1.0.115 / `e067beed64be354d` | 0 | movie:✓ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| anidb | anime | — | 🔴 runtime-error · 1.0.19 / `7d30eadae7b68fd3` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `89ff5c2b651efeb5` | 🔴 no-streams · 1.0.39 / `52a2a7f89dc7e84a` | 🟠 learn-debt · 1.0.75 / `4279cdbd53615dd2` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| aniflix-uno | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `0f00c5bfa30435e7` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anikototv ⚠️ | anime | — | 🟢 healthy · 1.0.56 / `08d395095a632a46` | 🟡 provider-unreachable/playable-host · 1.0.87 / `8aadc05c38391372` | 🔴 no-streams · 1.0.101 / `a7618bce82d44808` | 🟠 learn-debt · 1.0.194 / `489f2d5ab64b1a92` | 10 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anime-sama | anime | catalogue-episodes-js | 🔴 no-streams · 1.1.91 / `10e285fc12662f4d` | 🟡 provider-unreachable/playable-host · 1.1.122 / `c77fc61495dd1d49` | 🟡 partial · 1.1.140 / `24dc0903ba664a12` | 🟡 field-green/partial · 1.1.201 / `3c5d2f9a0af7c22b` | 10 | movie:0 anime:✓ | guard movie:0 anime:✓; field anime:✓ The Unwanted Undead Adventurer | **PARTIAL_PROTECT** | Freeze proven field lanes; LEARN only the bad lanes. |
| anime-ultime | anime | catalogue-form-html-embed | 🔴 no-streams · 0.0.28 / `bcfadc4b5a25574a` | ⚪ provider-unreachable/inconclusive · 0.0.58 / `9917da85493786d9` | 🔴 no-streams · 0.0.72 / `a97f953068636cc7` | 🟠 learn-debt · 0.0.114 / `a4c9aed162c187c4` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animejlprovider | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `2ac755280e571fbb` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animekai | anime | catalogue-html-embed | 🔴 no-streams · 1.0.28 / `a240cb19bce3a1ec` | ⚪ provider-unreachable/inconclusive · 1.0.59 / `f36ee061425c160d` | 🔴 no-streams · 1.0.78 / `29d0be2d7a992800` | 🟠 learn-debt · 1.0.120 / `345fa9166ae73ef5` | 0 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animeko | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e4db011b1b7086e7` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| animeonsen | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `d6fe1dffc63a236b` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animesalt | anime | catalogue-html-embed | 🔴 no-streams · 1.0.25 / `412e95313f655028` | ⚪ provider-unreachable/inconclusive · 1.0.32 / `4bee389bf085824a` | 🔴 no-streams · 1.0.46 / `f89d520cc66a908e` | 🟠 learn-debt · 1.0.92 / `d52f0307383a61cc` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animesama-co | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.37 / `21c48b781f50cc44` | 🟡 provider-unreachable/playable-host · 1.0.56 / `767e940fab243e49` | 🔴 no-streams · 1.0.74 / `f72d5dd0221bdd2b` | 🔴 published-red · 1.0.122 / `5539a8514eec84ed` | 0 | movie:0 anime:0 | guard movie:0 anime:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| animesultra | anime | dle-full-story | 🟡 blocked · 1.0.53 / `afc39c0d373675e5` | ⚪ provider-unreachable/inconclusive · 1.0.61 / `5d47d365269607fd` | 🔴 no-streams · 1.0.79 / `1ec689e62432d1a4` | 🟠 learn-debt · 1.0.123 / `7fab3872ae437175` | 0 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animevostfr | anime | wordpress-search-episode | 🔴 no-streams · 1.1.74 / `493f59d8056b0179` | 🟡 provider-unreachable/playable-host · 1.1.85 / `67e363cfbe37ba09` | 🔴 no-streams · 1.1.103 / `666957ed184dffbd` | 🟡 candidate-green · 1.1.153 / `16f430998bd11e96` | 0 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| anisama | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `aff3933d34d25021` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| arrowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `0a393b6f90f87e06` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| asiaflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `20710bcb86621f65` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| bcine | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `601aac600d644a2e` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| boredflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `f71a0fc0bc6fb212` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| castle | movie, tv | catalogue-json-html-detail | 🟢 healthy · 2.0.35 / `defbe2701a5eb904` | 🔴 unavailable · 2.0.65 / `e588cade899cccbf` | 🟢 verified · 2.0.79 / `f9f1396b0939f955` | 🟢 field-verified · 2.0.169 / `bf67aca5d5d3f8b2` | 10 | movie:✓ tv:✓ | field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| chillflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `32ceb4b6c511b1cb` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cineflux | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `2b9f299edc775700` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinegram | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `cafa511cf338cfa1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinejoy | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `f7d127a537713b8d` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinemabz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `dec8b0d9d8d4a849` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinematheque-de-bretagne | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `85cc08570b332993` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinestream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `2e7ed6b61ce3ee24` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinetimes | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `83dc0394684722fa` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| coflix | movie, tv, anime | catalogue-html | 🔴 no-streams · 1.0.48 / `d6d16a8e29693c08` | ⚪ provider-unreachable/inconclusive · 1.0.60 / `9b13b0c422060699` | 🔴 no-streams · 1.0.74 / `2a490577b4b8277f` | 🟠 learn-debt · 1.0.129 / `b91ea1216034d130` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| corsflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `5db4a802f8c8489f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cpasmal | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `12e43325b2ec4db6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dessinanime | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `562d8165346ccbb6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| diostream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `fa27bdcae92258a1` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| documentary-area | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `939fdbb9bbfdab14` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| dotriv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `6b29ee86a380adf4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dpstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e5e1c3b834afd449` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dulourd | tv, anime | — | 🔴 runtime-error · 1.0.33 / `fcae5579c3e28eb7` | 🔴 unavailable · 1.0.39 / `1ec680706e14cfc9` | 🔴 no-streams · 1.0.53 / `3ccd41283bb580c3` | 🟠 learn-debt · 1.0.45 / `32bd76e4d01b6b6c` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| emnexmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `85a3bb9fdab5c645` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fawesome | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `d4dad1628bc9ab8f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fexini | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `ee4f9d64eea68b2e` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| film-a-revoir | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `e6b9d3818a0f1205` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| flemmix | movie, tv | catalogue-html-embed | 🔴 runtime-error · 1.0.54 / `dedb61d806c7c1d6` | 🔴 no-streams · 1.0.64 / `18ea87541317477b` | 🔴 no-streams · 1.0.79 / `653c33fa401a00d2` | 🔴 published-red · 1.0.130 / `f566b8ccafacb3aa` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| flickystream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `f28eae3a3924e7fd` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flikhub | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `5d929df0daf11858` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flixer | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `c8ce8ece31fe351f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| flixhq | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `f0234f75b4ed6bd7` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| franime | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `9c2669d84e6f010d` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| frembed | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `9803de988a584b2f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-anime | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `02e6d5bf32928306` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-manga | anime | catalogue-html-embed | 🟢 healthy · 1.0.49 / `cbb3b26d43fea959` | 🟡 provider-unreachable/playable-host · 1.0.83 / `02c60e53f47b6927` | 🔴 no-streams · 1.0.101 / `21ccc21b1cd5e0fa` | 🟡 candidate-green · 1.0.191 / `208f46671beec8ab` | 10 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| frenchstream | movie, tv, anime | — | 🟡 provider-unreachable/playable-host · 2.0.51 / `afc63f94bce386c8` | 🟡 provider-unreachable/playable-host · 2.0.57 / `4651c83c32fff552` | 🔴 no-streams · 2.0.64 / `04d1ef06234fb56c` | 🟠 learn-debt · 2.0.58 / `8cf0bde2c7229dd7` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fsharetv | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `fb67a74dc3954ada` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fullanime | anime | wordpress-search-episode | ⚪ — | ⚪ provider-unreachable/inconclusive · 0.0.25 / `17d89747ed077f44` | 🔴 no-streams · 0.0.39 / `c7b21640de1416af` | 🟠 learn-debt · 1.0.0 / `2008c8d60e226900` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hexa | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `7076606523a62548` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hianime | anime | — | 🔴 runtime-error · 1.0.26 / `383d76e06c8b0d02` | 🟡 provider-unreachable/playable-host · 1.0.32 / `9942954b35d3ca9e` | 🔴 no-streams · 1.0.46 / `d0107f5b04a0c779` | 🟠 learn-debt · 1.0.38 / `c15e4ac7aa26203c` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hindmoviez | movie, tv | catalogue-form-html | 🟡 degraded · 1.0.34 / `a2fad478d23b3c67` | 🟡 degraded · 1.0.56 / `2afd92f17104b65c` | 🟡 partial · 1.0.70 / `3eb339d4e0b0bf13` | 🟡 published-partial · 1.0.176 / `21d949596c956ad6` | 10 | movie:✓ tv:0 | guard movie:✓ tv:0 | **PARTIAL** | Preserve green lanes; LEARN failing lanes. |
| ihavenotv | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `05308e108330a53f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| ilmiv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `63eaceb3f0d68de5` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| internet-archive | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.44 / `ce69b916c2ecc3e0` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kehflix ⚠️ | movie, tv, anime | signed-player-api | ⚪ — | ⚪ provider-unreachable/inconclusive · 1.0.17 / `bfdd46578802aeee` | 🟢 verified · 1.0.51 / `064f32ab58f1fbf2` | 🔴 published-red · 1.0.99 / `88901229b69124f4` | 0 | movie:✓ tv:✓ anime:✓ | guard movie:0 tv:0 anime:0 | **UPSTREAM_DRIFT** | P1 LEARN/upstream refresh; do not rewrite Core as a fake regression fix. |
| kickassanime | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `d3f4e6e47440d3f4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kidraz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `8c8b2b7d1e55a8b2` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| kisskh | movie, tv, anime | — | 🔴 unavailable · 1.0.27 / `41252044a6013e0a` | 🟡 blocked · 1.0.57 / `24a75c4977233d6a` | 🔴 no-streams · 1.0.71 / `f6bf3f106e465471` | ⚪ current-unverified · 1.0.63 / `aff51fafc3d2a599` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kordoz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `9660f32ce29b0a5b` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kurage | anime | catalogue-html | ⚪ provider-unreachable/inconclusive · 1.0.27 / `b5240f665eb9c297` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `6f2d4fa552dfc8ee` | 🔴 no-streams · 1.0.55 / `9ae58da956332c05` | 🟠 learn-debt · 1.0.104 / `24d65032ebf0e39d` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| latestmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `47e77a9310fb8cb9` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| meowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.39 / `36c7154fc69fb7cf` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| moiflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `332ef06c91afb580` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| moviebite | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `3f2706f9f118c77a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| moviebox | movie, tv | stremio-json | ⚪ provider-unreachable/inconclusive · 1.0.18 / `33507d0a8889b61b` | ⚪ provider-unreachable/inconclusive · 1.0.24 / `19a7b7bbaa035869` | 🔴 no-streams · 1.0.31 / `474398374977be95` | 🟠 learn-debt · 1.0.73 / `ad33248868d15bc2` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movieshunt ⚠️ | movie | catalogue-html | 🟢 healthy · 1.0.36 / `3aa3c567b2a014d9` | 🟡 provider-unreachable/playable-host · 1.0.51 / `ff486b0ec23ca8fc` | 🔴 no-streams · 1.0.64 / `e58b409178412c6e` | 🔴 published-red · 1.0.112 / `0d724a8db0e3c095` | 0 | movie:0 | guard movie:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| moviesmod | movie, tv | catalogue-form-html | 🔴 runtime-error · 1.0.28 / `edad1a7b333e5109` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `ee171333c7a3c3f6` | 🔴 no-streams · 1.0.50 / `64e71c321ffd0757` | 🟠 learn-debt · 1.0.95 / `5f6249d3d8efc0ea` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movish | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `751be5201e1180bc` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movix-fr | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.2 / `e808575080ab5052` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| mugiwarastream | anime | catalogue-json-html-detail | 🔴 no-streams · 1.0.60 / `7d28f3c2b7bc3578` | 🟡 provider-unreachable/playable-host · 1.0.71 / `7192e1a89082b113` | 🔴 no-streams · 1.0.89 / `d219aa0b1692c799` | ⚪ current-unverified · 1.0.184 / `829b33fb37210812` | 10 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| myfluneo | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e797896f73a6295f` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakastream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `249d51a0d538dff0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakios | movie, tv | — | 🔴 unavailable · 3.8.30 / `a3a2de68e774faf8` | ⚪ provider-unreachable/inconclusive · 3.8.60 / `536350077f8a008c` | 🔴 no-streams · 3.8.76 / `2ebb3b22239b585d` | 🟠 learn-debt · 3.8.67 / `c21205c4f90d14d2` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neko-sama | anime | catalogue-html-embed | ⚪ — | 🟡 provider-unreachable/playable-host · 0.0.17 / `55c80ba9eebb7a65` | 🔴 no-streams · 0.0.31 / `44eb233db734113d` | 🟠 learn-debt · 0.0.121 / `8ab74f99ef736bf8` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neobam | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `609e95e1f12c4dc8` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neonflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `475bfe80c6d69d14` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| nomorflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `b3c20bbf4f91b2b0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| openflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `168a72db00c9a6a4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| overlook | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `013601a6981118b1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| papadustream | movie, tv, anime | catalogue-html-embed | 🔴 no-streams · 1.0.35 / `2d48289559aafe27` | 🟡 provider-unreachable/playable-host · 1.0.42 / `a26d6b94f047d941` | 🔴 no-streams · 1.0.56 / `6b1f7cfe1671a9db` | ⚪ current-unverified · 1.0.147 / `9cd16dad410a7893` | 10 | movie:0 tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| persianstremio | movie, tv | stremio-json | 🟡 degraded · 1.4.36 / `7e31b6eedae47728` | 🟡 provider-unreachable/playable-host · 1.4.58 / `8c735f4b38215aea` | 🔴 no-streams · 1.4.72 / `5aad370c42f0bc9f` | 🟢 field-verified · 1.4.114 / `9b47f3ce6c384c07` | 0 | movie:0 tv:0 | guard movie:✓ tv:✓; field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| playimdb | movie, tv | tmdb-direct-api | 🟢 healthy · 2.0.38 / `4b88cfbf96960a88` | 🟡 provider-unreachable/playable-host · 2.0.70 / `e33f87f4a7e4f3d7` | 🔴 no-streams · 2.0.84 / `c7d08723d76d91ad` | ⚪ current-unverified · 2.0.126 / `70748fe545c9681e` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| primewire | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `7c445ab1ded1f64f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| pstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `2eeb73711e5b974a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| purstream ⚠️ | movie, tv | tmdb-direct-api | 🟢 healthy · 3.0.37 / `04678dffa0c674e9` | 🟡 provider-unreachable/playable-host · 3.0.59 / `0a77b4d442370ffd` | 🔴 no-streams · 3.0.73 / `27128980d2e66c10` | 🔴 published-red · 3.0.172 / `2b3d715865b7f620` | 10 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| rarefilmm | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `5cf411605398c428` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| reanime-to | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.45 / `1677ed4ec1511faf` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `9e9a9a7868a593f1` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| rivestream-app | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `54683f4f4f1413ab` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream-ru | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `1f38edcacd30f401` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| sadisflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `80121809ed3d3735` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| sflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `d52e0d1ac3e00bea` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| showbox | movie, tv | catalogue-html | 🔴 runtime-error · 1.0.27 / `c450d3154b1b69b9` | ⚪ provider-unreachable/inconclusive · 1.0.57 / `b4aee24095349027` | 🔴 no-streams · 1.0.71 / `d6f66e7e18942c9b` | 🟠 learn-debt · 1.0.63 / `94ea1c9531273701` | 10 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| shuttletv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.46 / `2b12ffba889e542d` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| skstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `7b9168ad7574f307` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| stigstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `78da156172372de4` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| svstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `999c4d63bb54b17b` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| uhdmovies | movie | catalogue-form-html | 🔴 no-streams · 1.0.17 / `faafa6b844017040` | ⚪ provider-unreachable/inconclusive · 1.0.49 / `41b2867bcc664c93` | 🔴 no-streams · 1.0.63 / `e6f0cc34b5ce7e9e` | 🔴 published-red · 1.0.111 / `2288620ddd544268` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| videasy | movie, tv | tmdb-direct-api | 🟢 healthy · 1.0.41 / `f9cb91b9df10ed43` | 🟡 provider-unreachable/playable-host · 1.0.71 / `51e53f85370dc234` | 🟡 partial · 1.0.85 / `5dc71b42b6b49e8a` | ⚪ current-untested · 1.0.162 / `bb42d26b9a8e7111` | 10 | movie:⚠ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| vidfast | movie, tv | catalogue-html-embed | 🟡 blocked · 1.0.21 / `3b6bb9c6bb0550a7` | 🟡 provider-unreachable/playable-host · 1.0.27 / `8c06edeea58a8ebb` | 🔴 no-streams · 1.0.41 / `ee6dbe52b16e6f16` | 🟠 learn-debt · 1.0.86 / `177fa2f62fb34e93` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vidlink | movie, tv | — | 🔴 no-streams · 1.0.19 / `9888346d4f502171` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `e886f51e981f1ab9` | 🔴 no-streams · 1.0.39 / `cf373568cce2fbf8` | 🟠 learn-debt · 1.0.75 / `e13917f4761b527f` | 10 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vidlove | movie, tv | tmdb-direct-api | 🟡 blocked · 1.0.30 / `f0abcd1a8ab6c822` | 🔴 no-streams · 1.0.60 / `efb1712141d044d6` | 🔴 no-streams · 1.0.74 / `849bb6600299c982` | ⚪ current-unverified · 1.0.116 / `90e05ff6c956501e` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vidrock | movie, tv | catalogue-html | 🔴 unavailable · 1.0.24 / `e4f457c7daea80f5` | ⚪ provider-unreachable/inconclusive · 1.0.55 / `8e310b567b0fe5a6` | 🔴 no-streams · 1.0.69 / `c8939c8fd386a8e5` | ⚪ current-unverified · 1.0.122 / `5d90f291dc66d601` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vidsrc2 | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `cd0631f6bcb6e8f2` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime | anime | wordpress-search-episode | 🔴 no-streams · 1.2.52 / `1aaecd3076ce5d80` | 🟡 provider-unreachable/playable-host · 1.2.69 / `9908ca75a64f9ab4` | 🔴 no-streams · 1.2.87 / `5d089315b3c068e4` | ⚪ current-unverified · 1.2.133 / `3a975c32e8632841` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime-homes | anime | catalogue-html-embed | 🔴 no-streams · 0.0.27 / `3bf64d238ad99eba` | 🟡 provider-unreachable/playable-host · 0.0.58 / `b40415f60370ad0b` | 🔴 no-streams · 0.0.72 / `b018e6aa40f1f817` | ⚪ current-unverified · 0.0.118 / `3121af19024f1f37` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime-rip | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.42 / `bfdd8bc581e9191d` | 🟡 provider-unreachable/playable-host · 1.0.61 / `4d13882f91995cea` | 🔴 no-streams · 1.0.79 / `f3d824fc948eed41` | ⚪ current-unverified · 1.0.125 / `3053949c679b347d` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voirserie | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `20594779ce4db345` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vostfree | anime | catalogue-html | 🟡 blocked · 1.1.70 / `1286c275654dac3a` | ⚪ provider-unreachable/inconclusive · 1.1.76 / `7a20c3198fde3b19` | 🔴 no-streams · 1.1.94 / `76c5fe1fbcad7173` | 🟠 learn-debt · 1.1.137 / `0db9a4fe4e45088c` | 0 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vuflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `6f41e55125e72064` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watch-cartoon-online | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `20fcaf35bda93172` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watchott | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.44 / `78e72360151324c1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| waveanime | anime | — | 🟡 blocked · 0.0.29 / `9cecd83337b76b03` | ⚪ provider-unreachable/inconclusive · 0.0.59 / `24af73f8c7f24ea7` | 🔴 no-streams · 0.0.73 / `d4015e062bfe0e83` | 🟠 learn-debt · 1.0.0 / `0b0a2903cd94831e` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| webflix | tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.2 / `d5059b7932457ae4` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| willow | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `75040f38d5a519d5` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| wookafr | movie, tv | catalogue-html-embed | 🔴 no-streams · 1.0.42 / `06c24d8c26c50df0` | 🔴 unavailable · 1.0.50 / `73c72bc655edc9ea` | 🟢 verified · 1.0.64 / `3c1ac476d5c5e692` | ⚪ current-untested · 1.0.153 / `c9d61c4e59fd5794` | 0 | movie:✓ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| wowfilms0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `ddbf05544a78c615` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| yablom | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `1c18dbc85a8d0c9c` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| youtitou | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `c8bdc7a6f9ffd18d` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| zone-streaming | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.0 / `93fb4fd846202088` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| zone-telechargement | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `40ef30872e8c2273` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |

## Interpretation

- **🟢** means positive evidence tied to that exact version, not merely that the provider file existed.
- **🟡** means useful but incomplete evidence: partial lane, degraded/blocked health, wrong-content, or candidate-only.
- **🔴** means the exact snapshot/report produced an explicit failure such as no streams/runtime error or a current published-byte guard failure.
- **⚪** means unknown/inconclusive; it must never be silently treated as broken or green.
- Rows marked **⚠️** are regression-watch providers: an earlier exact snapshot was green while the current state is red/LEARN debt.
- `PROTECT` / `PARTIAL_PROTECT`: preserve proven lanes and require A/B live proof before replacement.
- `LEARN`: bounded manual Repair is exhausted; route/data discovery belongs to LEARN unless a shared family fix is proven.

### Priority/VF providers

- **4khdhub** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **anime-sama** — 🟡 PARTIAL_PROTECT: Current TV field evidence is positive, but CI exposes at least one bad/zero lane. Action: Freeze proven field lanes; LEARN only the bad lanes.
- **flemmix** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **hindmoviez** — 🟡 PARTIAL: Current published bytes have at least one verified lane and at least one failing/contradictory lane. Action: Preserve green lanes; LEARN failing lanes.
- **kehflix** — 🔴 UPSTREAM_DRIFT: 5.21.36 was historically green, but replaying the old 5.21.36 bytes against today's backend also fails. Action: P1 LEARN/upstream refresh; do not rewrite Core as a fake regression fix.
- **movieshunt** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **persianstremio** — 🟢 PROTECT: Current published manifest has direct TV field evidence. Action: Immutable live baseline; A/B required before replacement.
- **purstream** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **uhdmovies** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.

<!-- NON_REGRESSION_V3_START -->
## V3 non-regression ledger

This section is generated from four exact states: **5.21.0 → 5.21.16 → 5.21.36 → current**.
Historical evidence is never filled from a newer snapshot. A historical green that becomes unknown is explicit revalidation debt, not a silent pass.
Historical `supportedTypes` are transport/invocation compatibility only; only normalized or explicit canonical semantic declarations can create a semantic regression floor.

- Hard/contract regressions: **4** — `anikototv`, `kehflix`, `movieshunt`, `purstream`
- Partial regressions: **0** — none
- Revalidation debt: **5** — `allwish`, `french-manga`, `playimdb`, `videasy`, `wookafr`
- Semantic/HLS contract regressions: **0** — none

### Guard semantics

- A provider that was green in an exact historical snapshot cannot become `unknown` without being put on the revalidation list.
- Every verified 5.21.36 lane becomes an explicit lane obligation until current/candidate proof supersedes it.
- A semantic lane becomes a blocking contract obligation only after historical verified-lane proof; unproved declaration drift remains visible as reclassification debt.
- Historical HLS loss remains a contract regression independently of transient network health.
- Historical bare `supportedTypes` never create a semantic floor because old releases mixed semantic types and transport aliases.
- The publication gate additionally unions the rolling accepted quick-yield baseline with these historical obligations, so future releases extend rather than reset the floor.
<!-- NON_REGRESSION_V3_END -->

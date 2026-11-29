# Provider history & live classification — 132 current / historical archive

- Current manifest: **5.21.184**, providers: **132**.
- Historical snapshots are compared without cross-version fallback: **5.21.0 → 5.21.16 → 5.21.36 → current**.
- State legend: **🟢 positive**, **🟡 partial/degraded**, **🟠 LEARN debt**, **🔴 explicit failure**, **⚪ unknown/inconclusive**.
- A version/hash is not treated as green unless that exact snapshot has matching evidence.
- Live precedence for current: TV field evidence / current published-byte guard > reconstruction candidate > historical evidence.
- Desktop macOS field observation: **No provider returned a visible result on Desktop macOS in the user's current field test.**
- Non-regression policy: a known-good provider/lane is immutable until a replacement wins an A/B live check.

## Classification counts

- **UNVERIFIED**: 98
- **LEARN**: 18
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
| 1jour1film0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `07b08d31035a01ec` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| 4khdhub | movie, tv | catalogue-html | 🔴 runtime-error · 1.0.37 / `4efd8276edad3398` | 🟡 provider-unreachable/playable-host · 1.0.46 / `e70dc206194911cc` | 🔴 no-streams · 1.0.60 / `18a059512a0cbd33` | 🔴 published-red · 1.0.105 / `c36aa30eaa709878` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| 67movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.43 / `f3e78ead7922f1e2` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| 7movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `091b1bea5b39e579` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| aether | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `abad67fe8ba729c6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| all-you-can-watch | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `0bf00884fa7723e0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| allwish | movie, tv | tmdb-direct-api | 🔴 runtime-error · 1.0.29 / `dd80ecdd13bc9c0f` | ⚪ provider-unreachable/inconclusive · 1.0.59 / `4840bc8a37b320d2` | 🟢 verified · 1.0.73 / `fae84d4c01870beb` | ⚪ current-untested · 1.0.115 / `e067beed64be354d` | 0 | movie:✓ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| anidb | anime | — | 🔴 runtime-error · 1.0.19 / `7d30eadae7b68fd3` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `89ff5c2b651efeb5` | 🔴 no-streams · 1.0.39 / `52a2a7f89dc7e84a` | ⚪ current-unverified · 1.0.73 / `54f5ed5e2adb31d4` | 10 | anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| aniflix-uno | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `0d77ee877bf91cd7` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| anikototv ⚠️ | anime | — | 🟢 healthy · 1.0.56 / `08d395095a632a46` | 🟡 provider-unreachable/playable-host · 1.0.87 / `8aadc05c38391372` | 🔴 no-streams · 1.0.101 / `a7618bce82d44808` | 🟠 learn-debt · 1.0.192 / `08e339d4ac0cf330` | 10 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anime-sama | anime | catalogue-episodes-js | 🔴 no-streams · 1.1.91 / `10e285fc12662f4d` | 🟡 provider-unreachable/playable-host · 1.1.122 / `c77fc61495dd1d49` | 🟡 partial · 1.1.140 / `24dc0903ba664a12` | 🟡 field-green/partial · 1.1.199 / `478cbfbaa246a9ed` | 10 | movie:0 anime:✓ | guard movie:0 anime:✓; field anime:✓ The Unwanted Undead Adventurer | **PARTIAL_PROTECT** | Freeze proven field lanes; LEARN only the bad lanes. |
| anime-ultime | anime | catalogue-form-html-embed | 🔴 no-streams · 0.0.28 / `bcfadc4b5a25574a` | ⚪ provider-unreachable/inconclusive · 0.0.58 / `9917da85493786d9` | 🔴 no-streams · 0.0.72 / `a97f953068636cc7` | 🟠 learn-debt · 0.0.114 / `a4c9aed162c187c4` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animejlprovider | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `4267c5a78b8fe228` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| animekai | anime | catalogue-html-embed | 🔴 no-streams · 1.0.28 / `a240cb19bce3a1ec` | ⚪ provider-unreachable/inconclusive · 1.0.59 / `f36ee061425c160d` | 🔴 no-streams · 1.0.78 / `29d0be2d7a992800` | 🟠 learn-debt · 1.0.120 / `345fa9166ae73ef5` | 0 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animeko | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e4db011b1b7086e7` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| animeonsen | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `43f50b5bae072c34` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| animesalt | anime | catalogue-html-embed | 🔴 no-streams · 1.0.25 / `412e95313f655028` | ⚪ provider-unreachable/inconclusive · 1.0.32 / `4bee389bf085824a` | 🔴 no-streams · 1.0.46 / `f89d520cc66a908e` | 🟠 learn-debt · 1.0.92 / `d52f0307383a61cc` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animesama-co | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.37 / `21c48b781f50cc44` | 🟡 provider-unreachable/playable-host · 1.0.56 / `767e940fab243e49` | 🔴 no-streams · 1.0.74 / `f72d5dd0221bdd2b` | 🔴 published-red · 1.0.122 / `5539a8514eec84ed` | 0 | movie:0 anime:0 | guard movie:0 anime:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| animesultra | anime | dle-full-story | 🟡 blocked · 1.0.53 / `afc39c0d373675e5` | ⚪ provider-unreachable/inconclusive · 1.0.61 / `5d47d365269607fd` | 🔴 no-streams · 1.0.79 / `1ec689e62432d1a4` | 🟠 learn-debt · 1.0.123 / `7fab3872ae437175` | 0 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animevostfr | anime | wordpress-search-episode | 🔴 no-streams · 1.1.74 / `493f59d8056b0179` | 🟡 provider-unreachable/playable-host · 1.1.85 / `67e363cfbe37ba09` | 🔴 no-streams · 1.1.103 / `666957ed184dffbd` | 🟡 candidate-green · 1.1.153 / `16f430998bd11e96` | 0 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| anisama | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `2f1cc40ad5d59301` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| arrowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `e880008d62b0f2d9` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| asiaflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `20710bcb86621f65` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| bcine | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `601aac600d644a2e` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| boredflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `c557d733f2d837d6` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| castle | movie, tv | catalogue-json-html-detail | 🟢 healthy · 2.0.35 / `defbe2701a5eb904` | 🔴 unavailable · 2.0.65 / `e588cade899cccbf` | 🟢 verified · 2.0.79 / `f9f1396b0939f955` | 🟢 field-verified · 2.0.167 / `693b2a3f8d7b993b` | 10 | movie:✓ tv:✓ | field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| chillflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `32ceb4b6c511b1cb` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cineflux | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `2b9f299edc775700` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinegram | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `40a30a726147a83d` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinejoy | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `f7d127a537713b8d` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinemabz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `de1864f497994bf7` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinematheque-de-bretagne | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `47a226aa83e11cb7` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinestream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `2e7ed6b61ce3ee24` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| cinetimes | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `cd69539d612c26e5` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| coflix | movie, tv, anime | catalogue-html | 🔴 no-streams · 1.0.48 / `d6d16a8e29693c08` | ⚪ provider-unreachable/inconclusive · 1.0.60 / `9b13b0c422060699` | 🔴 no-streams · 1.0.74 / `2a490577b4b8277f` | 🟠 learn-debt · 1.0.129 / `b91ea1216034d130` | 0 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| corsflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.43 / `8a061633312e36c1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cpasmal | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `12e43325b2ec4db6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dessinanime | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `562d8165346ccbb6` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| diostream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `fa27bdcae92258a1` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| documentary-area | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.43 / `e0d1a2cb7e7a4519` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dotriv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `6b29ee86a380adf4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dpstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e5e1c3b834afd449` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| dulourd | tv, anime | — | 🔴 runtime-error · 1.0.33 / `fcae5579c3e28eb7` | 🔴 unavailable · 1.0.39 / `1ec680706e14cfc9` | 🔴 no-streams · 1.0.53 / `3ccd41283bb580c3` | ⚪ current-unverified · 1.0.45 / `3b1f6291c389b77e` | 10 | tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| emnexmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `cb7434dff716bfe3` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| fawesome | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `5191ad75c127b8af` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| fexini | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `d4180ab67b4c395c` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| film-a-revoir | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `26c63ad4e882429d` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flemmix | movie, tv | catalogue-html-embed | 🔴 runtime-error · 1.0.54 / `dedb61d806c7c1d6` | 🔴 no-streams · 1.0.64 / `18ea87541317477b` | 🔴 no-streams · 1.0.79 / `653c33fa401a00d2` | 🔴 published-red · 1.0.130 / `f566b8ccafacb3aa` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| flickystream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `f28eae3a3924e7fd` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flikhub | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `5d929df0daf11858` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flixer | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `dcaa90656ad067b3` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| flixhq | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.43 / `9f6e2189e4591578` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| franime | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `4e50b58baf04b404` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| frembed | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `32292d31f2165f5e` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| french-anime | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `7dbdeb16e2cdb8f4` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| french-manga | anime | catalogue-html-embed | 🟢 healthy · 1.0.49 / `cbb3b26d43fea959` | 🟡 provider-unreachable/playable-host · 1.0.83 / `02c60e53f47b6927` | 🔴 no-streams · 1.0.101 / `21ccc21b1cd5e0fa` | 🟡 candidate-green · 1.0.189 / `419e88882512d514` | 10 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| frenchstream | movie, tv, anime | — | 🟡 provider-unreachable/playable-host · 2.0.51 / `afc63f94bce386c8` | 🟡 provider-unreachable/playable-host · 2.0.57 / `4651c83c32fff552` | 🔴 no-streams · 2.0.64 / `04d1ef06234fb56c` | 🟠 learn-debt · 2.0.58 / `e69fabddbafc87e6` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fsharetv | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `07fc92ebd8af9d46` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| fullanime | anime | wordpress-search-episode | ⚪ — | ⚪ provider-unreachable/inconclusive · 0.0.25 / `17d89747ed077f44` | 🔴 no-streams · 0.0.39 / `c7b21640de1416af` | ⚪ current-unverified · 1.0.0 / `c1a3490a1f334515` | 10 | tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| hexa | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `7322e327aee69ded` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| hianime | anime | — | 🔴 runtime-error · 1.0.26 / `383d76e06c8b0d02` | 🟡 provider-unreachable/playable-host · 1.0.32 / `9942954b35d3ca9e` | 🔴 no-streams · 1.0.46 / `d0107f5b04a0c779` | 🟠 learn-debt · 1.0.38 / `4e1655adc5fdd144` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hindmoviez | movie, tv | catalogue-form-html | 🟡 degraded · 1.0.34 / `a2fad478d23b3c67` | 🟡 degraded · 1.0.56 / `2afd92f17104b65c` | 🟡 partial · 1.0.70 / `3eb339d4e0b0bf13` | 🟡 published-partial · 1.0.174 / `76c8bc4a9f9f66cb` | 10 | movie:✓ tv:0 | guard movie:✓ tv:0 | **PARTIAL** | Preserve green lanes; LEARN failing lanes. |
| ihavenotv | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `718a7a758f899cf5` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| ilmiv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `63eaceb3f0d68de5` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| internet-archive | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `f609a3b750ca16aa` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kehflix ⚠️ | movie, tv, anime | signed-player-api | ⚪ — | ⚪ provider-unreachable/inconclusive · 1.0.17 / `bfdd46578802aeee` | 🟢 verified · 1.0.51 / `064f32ab58f1fbf2` | 🔴 published-red · 1.0.99 / `88901229b69124f4` | 0 | movie:✓ tv:✓ anime:✓ | guard movie:0 tv:0 anime:0 | **UPSTREAM_DRIFT** | P1 LEARN/upstream refresh; do not rewrite Core as a fake regression fix. |
| kickassanime | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `d3f4e6e47440d3f4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kidraz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `81a483e89ec2eef3` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kisskh | movie, tv, anime | — | 🔴 unavailable · 1.0.27 / `41252044a6013e0a` | 🟡 blocked · 1.0.57 / `24a75c4977233d6a` | 🔴 no-streams · 1.0.71 / `f6bf3f106e465471` | ⚪ current-unverified · 1.0.63 / `aff51fafc3d2a599` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kordoz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `9660f32ce29b0a5b` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| kurage | anime | catalogue-html | ⚪ provider-unreachable/inconclusive · 1.0.27 / `b5240f665eb9c297` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `6f2d4fa552dfc8ee` | 🔴 no-streams · 1.0.55 / `9ae58da956332c05` | ⚪ current-unverified · 1.0.102 / `653c37b0d4352c36` | 10 | anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| latestmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `b276187ca57b7ac2` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| meowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.37 / `4eb483a0c37c68aa` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| moiflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `4facc83345873e17` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| moviebite | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `0ca34f7c636a028e` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| moviebox | movie, tv | stremio-json | ⚪ provider-unreachable/inconclusive · 1.0.18 / `33507d0a8889b61b` | ⚪ provider-unreachable/inconclusive · 1.0.24 / `19a7b7bbaa035869` | 🔴 no-streams · 1.0.31 / `474398374977be95` | 🟠 learn-debt · 1.0.73 / `ad33248868d15bc2` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movieshunt ⚠️ | movie | catalogue-html | 🟢 healthy · 1.0.36 / `3aa3c567b2a014d9` | 🟡 provider-unreachable/playable-host · 1.0.51 / `ff486b0ec23ca8fc` | 🔴 no-streams · 1.0.64 / `e58b409178412c6e` | 🔴 published-red · 1.0.112 / `0d724a8db0e3c095` | 0 | movie:0 | guard movie:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| moviesmod | movie, tv | catalogue-form-html | 🔴 runtime-error · 1.0.28 / `edad1a7b333e5109` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `ee171333c7a3c3f6` | 🔴 no-streams · 1.0.50 / `64e71c321ffd0757` | 🟠 learn-debt · 1.0.95 / `5f6249d3d8efc0ea` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movish | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `27b47b4f53cfaa92` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| movix-fr | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.2 / `334d489a1d07b2b5` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| mugiwarastream | anime | catalogue-json-html-detail | 🔴 no-streams · 1.0.60 / `7d28f3c2b7bc3578` | 🟡 provider-unreachable/playable-host · 1.0.71 / `7192e1a89082b113` | 🔴 no-streams · 1.0.89 / `d219aa0b1692c799` | ⚪ current-unverified · 1.0.182 / `4ea3303849427adf` | 10 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| myfluneo | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `e797896f73a6295f` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakastream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `249d51a0d538dff0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakios | movie, tv | — | 🔴 unavailable · 3.8.30 / `a3a2de68e774faf8` | ⚪ provider-unreachable/inconclusive · 3.8.60 / `536350077f8a008c` | 🔴 no-streams · 3.8.76 / `2ebb3b22239b585d` | 🟠 learn-debt · 3.8.67 / `a7a36147b0fb4013` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neko-sama | anime | catalogue-html-embed | ⚪ — | 🟡 provider-unreachable/playable-host · 0.0.17 / `55c80ba9eebb7a65` | 🔴 no-streams · 0.0.31 / `44eb233db734113d` | ⚪ current-unverified · 0.0.119 / `4fe6e00c7303946e` | 10 | tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| neobam | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `d9260358a1348577` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| neonflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `daac838895380b4f` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nomorflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `b3c20bbf4f91b2b0` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| openflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `168a72db00c9a6a4` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| overlook | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `773e7a78b37887a8` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| papadustream | movie, tv, anime | catalogue-html-embed | 🔴 no-streams · 1.0.35 / `2d48289559aafe27` | 🟡 provider-unreachable/playable-host · 1.0.42 / `a26d6b94f047d941` | 🔴 no-streams · 1.0.56 / `6b1f7cfe1671a9db` | ⚪ current-unverified · 1.0.145 / `9a1a4908d4777b68` | 10 | movie:0 tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| persianstremio | movie, tv | stremio-json | 🟡 degraded · 1.4.36 / `7e31b6eedae47728` | 🟡 provider-unreachable/playable-host · 1.4.58 / `8c735f4b38215aea` | 🔴 no-streams · 1.4.72 / `5aad370c42f0bc9f` | 🟢 field-verified · 1.4.114 / `9b47f3ce6c384c07` | 0 | movie:0 tv:0 | guard movie:✓ tv:✓; field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| playimdb | movie, tv | tmdb-direct-api | 🟢 healthy · 2.0.38 / `4b88cfbf96960a88` | 🟡 provider-unreachable/playable-host · 2.0.70 / `e33f87f4a7e4f3d7` | 🔴 no-streams · 2.0.84 / `c7d08723d76d91ad` | ⚪ current-unverified · 2.0.126 / `70748fe545c9681e` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| primewire | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.43 / `81ee0287ce650b13` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| pstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `ac96c824edc42d81` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| purstream ⚠️ | movie, tv | tmdb-direct-api | 🟢 healthy · 3.0.37 / `04678dffa0c674e9` | 🟡 provider-unreachable/playable-host · 3.0.59 / `0a77b4d442370ffd` | 🔴 no-streams · 3.0.73 / `27128980d2e66c10` | 🔴 published-red · 3.0.170 / `155fa6af853c1b2c` | 10 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| rarefilmm | movie | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `b1b0d68ba7d04d00` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| reanime-to | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.43 / `944219e4a4f61e7a` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| rivestream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `9e9a9a7868a593f1` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| rivestream-app | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `4dd2721c83bd0c79` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| rivestream-ru | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `bf6ceaac652c0fbb` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| sadisflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `80121809ed3d3735` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| sflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `d52e0d1ac3e00bea` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| showbox | movie, tv | catalogue-html | 🔴 runtime-error · 1.0.27 / `c450d3154b1b69b9` | ⚪ provider-unreachable/inconclusive · 1.0.57 / `b4aee24095349027` | 🔴 no-streams · 1.0.71 / `d6f66e7e18942c9b` | ⚪ current-unverified · 1.0.63 / `e53636e104e48495` | 10 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| shuttletv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.43 / `689bc4f0aa921695` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| skstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `4ee75397cc51dd25` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| stigstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.1 / `3e631667bb11e6a8` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| svstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `999c4d63bb54b17b` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| uhdmovies | movie | catalogue-form-html | 🔴 no-streams · 1.0.17 / `faafa6b844017040` | ⚪ provider-unreachable/inconclusive · 1.0.49 / `41b2867bcc664c93` | 🔴 no-streams · 1.0.63 / `e6f0cc34b5ce7e9e` | 🔴 published-red · 1.0.111 / `2288620ddd544268` | 0 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| videasy | movie, tv | tmdb-direct-api | 🟢 healthy · 1.0.41 / `f9cb91b9df10ed43` | 🟡 provider-unreachable/playable-host · 1.0.71 / `51e53f85370dc234` | 🟡 partial · 1.0.85 / `5dc71b42b6b49e8a` | ⚪ current-untested · 1.0.160 / `1645390ea47e21c1` | 10 | movie:⚠ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| vidfast | movie, tv | catalogue-html-embed | 🟡 blocked · 1.0.21 / `3b6bb9c6bb0550a7` | 🟡 provider-unreachable/playable-host · 1.0.27 / `8c06edeea58a8ebb` | 🔴 no-streams · 1.0.41 / `ee6dbe52b16e6f16` | 🟠 learn-debt · 1.0.86 / `177fa2f62fb34e93` | 0 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vidlink | movie, tv | — | 🔴 no-streams · 1.0.19 / `9888346d4f502171` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `e886f51e981f1ab9` | 🔴 no-streams · 1.0.39 / `cf373568cce2fbf8` | ⚪ current-unverified · 1.0.73 / `354ecadb7790b29c` | 10 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vidlove | movie, tv | tmdb-direct-api | 🟡 blocked · 1.0.30 / `f0abcd1a8ab6c822` | 🔴 no-streams · 1.0.60 / `efb1712141d044d6` | 🔴 no-streams · 1.0.74 / `849bb6600299c982` | ⚪ current-unverified · 1.0.116 / `90e05ff6c956501e` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vidrock | movie, tv | catalogue-html | 🔴 unavailable · 1.0.24 / `e4f457c7daea80f5` | ⚪ provider-unreachable/inconclusive · 1.0.55 / `8e310b567b0fe5a6` | 🔴 no-streams · 1.0.69 / `c8939c8fd386a8e5` | ⚪ current-unverified · 1.0.122 / `5d90f291dc66d601` | 0 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vidsrc2 | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `cd0631f6bcb6e8f2` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime | anime | wordpress-search-episode | 🔴 no-streams · 1.2.52 / `1aaecd3076ce5d80` | 🟡 provider-unreachable/playable-host · 1.2.69 / `9908ca75a64f9ab4` | 🔴 no-streams · 1.2.87 / `5d089315b3c068e4` | ⚪ current-unverified · 1.2.133 / `3a975c32e8632841` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime-homes | anime | catalogue-html-embed | 🔴 no-streams · 0.0.27 / `3bf64d238ad99eba` | 🟡 provider-unreachable/playable-host · 0.0.58 / `b40415f60370ad0b` | 🔴 no-streams · 0.0.72 / `b018e6aa40f1f817` | ⚪ current-unverified · 0.0.118 / `3121af19024f1f37` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voiranime-rip | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.42 / `bfdd8bc581e9191d` | 🟡 provider-unreachable/playable-host · 1.0.61 / `4d13882f91995cea` | 🔴 no-streams · 1.0.79 / `f3d824fc948eed41` | ⚪ current-unverified · 1.0.125 / `3053949c679b347d` | 0 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voirserie | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `ca7f0ac1d251258c` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| vostfree | anime | catalogue-html | 🟡 blocked · 1.1.70 / `1286c275654dac3a` | ⚪ provider-unreachable/inconclusive · 1.1.76 / `7a20c3198fde3b19` | 🔴 no-streams · 1.1.94 / `76c5fe1fbcad7173` | 🟠 learn-debt · 1.1.137 / `0db9a4fe4e45088c` | 0 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vuflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `fea646281a37e0ce` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| watch-cartoon-online | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `911229a5c3559731` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| watchott | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.42 / `695076a5b462ed5e` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| waveanime | anime | — | 🟡 blocked · 0.0.29 / `9cecd83337b76b03` | ⚪ provider-unreachable/inconclusive · 0.0.59 / `24af73f8c7f24ea7` | 🔴 no-streams · 0.0.73 / `d4015e062bfe0e83` | ⚪ current-unverified · 1.0.0 / `d1c2e726190b41a9` | 10 | tv:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| webflix | tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.2 / `0b9f73e0ffe6ce27` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| willow | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `75040f38d5a519d5` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| wookafr | movie, tv | catalogue-html-embed | 🔴 no-streams · 1.0.42 / `06c24d8c26c50df0` | 🔴 unavailable · 1.0.50 / `73c72bc655edc9ea` | 🟢 verified · 1.0.64 / `3c1ac476d5c5e692` | ⚪ current-untested · 1.0.153 / `c9d61c4e59fd5794` | 0 | movie:✓ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| wowfilms0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `ddbf05544a78c615` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| yablom | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `1c18dbc85a8d0c9c` | 0 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| youtitou | anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `974b6549cf6002b2` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| zone-streaming | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.0 / `5cd6b770b73e4f44` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| zone-telechargement | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.1 / `38bd59c46d67afa9` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |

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

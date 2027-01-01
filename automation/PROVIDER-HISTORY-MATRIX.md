# Provider history & live classification — 66 current / historical archive

- Current manifest: **5.21.256**, providers: **66**.
- Historical snapshots are compared without cross-version fallback: **5.21.0 → 5.21.16 → 5.21.36 → current**.
- State legend: **🟢 positive**, **🟡 partial/degraded**, **🟠 LEARN debt**, **🔴 explicit failure**, **⚪ unknown/inconclusive**.
- A version/hash is not treated as green unless that exact snapshot has matching evidence.
- Live precedence for current: TV field evidence / current published-byte guard > reconstruction candidate > historical evidence.
- Desktop macOS field observation: **No provider returned a visible result on Desktop macOS in the user's current field test.**
- Non-regression policy: a known-good provider/lane is immutable until a replacement wins an A/B live check.

## Classification counts

- **LEARN**: 50
- **UNVERIFIED**: 7
- **CURRENT_RED**: 3
- **PARTIAL_PROTECT**: 2
- **CANDIDATE_GREEN**: 1
- **HISTORICAL_GREEN_UNRETESTED**: 1
- **PARTIAL**: 1
- **PROTECT**: 1

## Version regression watch

- Providers with at least one **🟢 historical snapshot** and a **🔴/🟠 current state**: **3**.
- `anikototv`, `movieshunt`, `purstream`

## 66-current-provider matrix

| Provider | Types | Family | 5.21.0 state | 5.21.16 state | 5.21.36 state | Current state | Retained | 5.21.36 live | Current published/field | Class | Action |
|---|---|---|---|---|---|---|---:|---|---|---|---|
| 1jour1film0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `c8910ae3fe8b6cda` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| 67movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.93 / `9ac61b7f0cf52eb0` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anidb | anime | — | 🔴 runtime-error · 1.0.19 / `7d30eadae7b68fd3` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `89ff5c2b651efeb5` | 🔴 no-streams · 1.0.39 / `52a2a7f89dc7e84a` | 🟠 learn-debt · 1.0.120 / `67a9fc05b64889d3` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| aniflix-uno | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `020907d3a18f1de5` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anikototv ⚠️ | anime | — | 🟢 healthy · 1.0.56 / `08d395095a632a46` | 🟡 provider-unreachable/playable-host · 1.0.87 / `8aadc05c38391372` | 🔴 no-streams · 1.0.101 / `a7618bce82d44808` | 🟠 learn-debt · 1.0.239 / `dc3c55fa8ee4c8d3` | 9 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anime-sama | anime | catalogue-episodes-js | 🔴 no-streams · 1.1.91 / `10e285fc12662f4d` | 🟡 provider-unreachable/playable-host · 1.1.122 / `c77fc61495dd1d49` | 🟡 partial · 1.1.140 / `24dc0903ba664a12` | 🟡 field-green/partial · 1.1.240 / `64ca9bfaff607765` | 9 | movie:0 anime:✓ | guard movie:0 anime:✓; field anime:✓ The Unwanted Undead Adventurer | **PARTIAL_PROTECT** | Freeze proven field lanes; LEARN only the bad lanes. |
| animejlprovider | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `820fef7e7a07d17f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animesama-co | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.37 / `21c48b781f50cc44` | 🟡 provider-unreachable/playable-host · 1.0.56 / `767e940fab243e49` | 🔴 no-streams · 1.0.74 / `f72d5dd0221bdd2b` | 🔴 published-red · 1.0.139 / `8e5ff2202301af4f` | 9 | movie:0 anime:0 | guard movie:0 anime:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| anisama | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.12 / `5ceb2c8b710bd96c` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| arrowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `d7ca947a97566092` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| boredflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `0852da4b0b2e8388` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| castle | movie, tv | catalogue-json-html-detail | 🟢 healthy · 2.0.35 / `defbe2701a5eb904` | 🔴 unavailable · 2.0.65 / `e588cade899cccbf` | 🟢 verified · 2.0.79 / `f9f1396b0939f955` | 🟢 field-verified · 2.0.212 / `74fcfccf6e054d25` | 9 | movie:✓ tv:✓ | field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| cinegram | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `d687413fc26871f4` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinemabz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.90 / `5576ebbfe5d173f9` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| corsflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.91 / `36fe7ac7b3c62d60` | 8 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| documentary-area | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.91 / `76c8030d4aa00e60` | 8 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| emnexmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `ce8e4aa5663a4050` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fawesome | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `521b9716f4615d55` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fexini | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `353586ef103eeb94` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| flixhq | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.91 / `2ff93def43d81a63` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| frembed | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.15 / `5490121fa52ca4ee` | 7 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-anime | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.17 / `32570b7b06640089` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-manga | anime | catalogue-html-embed | 🟢 healthy · 1.0.49 / `cbb3b26d43fea959` | 🟡 provider-unreachable/playable-host · 1.0.83 / `02c60e53f47b6927` | 🔴 no-streams · 1.0.101 / `21ccc21b1cd5e0fa` | 🟡 candidate-green · 1.0.223 / `c2d9d4fa34365035` | 9 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| frenchstream | movie, tv, anime | — | 🟡 provider-unreachable/playable-host · 2.0.51 / `afc63f94bce386c8` | 🟡 provider-unreachable/playable-host · 2.0.57 / `4651c83c32fff552` | 🔴 no-streams · 2.0.64 / `04d1ef06234fb56c` | 🟠 learn-debt · 2.0.73 / `62ca0d5b3fa5de75` | 9 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fsharetv | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.90 / `8f4bf6875b9c170d` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hexa | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `89d57208fb4a4255` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hianime | anime | — | 🔴 runtime-error · 1.0.26 / `383d76e06c8b0d02` | 🟡 provider-unreachable/playable-host · 1.0.32 / `9942954b35d3ca9e` | 🔴 no-streams · 1.0.46 / `d0107f5b04a0c779` | 🟠 learn-debt · 1.0.52 / `fc836b20b3d32a74` | 9 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hindmoviez | movie, tv | catalogue-form-html | 🟡 degraded · 1.0.34 / `a2fad478d23b3c67` | 🟡 degraded · 1.0.56 / `2afd92f17104b65c` | 🟡 partial · 1.0.70 / `3eb339d4e0b0bf13` | 🟡 published-partial · 1.0.219 / `9c6ab18a107b15ea` | 9 | movie:✓ tv:0 | guard movie:✓ tv:0 | **PARTIAL** | Preserve green lanes; LEARN failing lanes. |
| hollymoviehd | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.13 / `5fd3edfab472f2b4` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| ihavenotv | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `371c3a4dc31d2e72` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| kidraz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `c396afeee95d78b3` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| kurage | anime | catalogue-html | ⚪ provider-unreachable/inconclusive · 1.0.27 / `b5240f665eb9c297` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `6f2d4fa552dfc8ee` | 🔴 no-streams · 1.0.55 / `9ae58da956332c05` | 🟠 learn-debt · 1.0.148 / `1b9c17afbde2859e` | 9 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| latestmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `d80e5dbff72e24b6` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| meowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.84 / `1b40ab94a757ab9f` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| moiflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `2f85fdd53dfea647` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| moviebite | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `86fa7acc70fc0858` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movieshunt ⚠️ | movie | catalogue-html | 🟢 healthy · 1.0.36 / `3aa3c567b2a014d9` | 🟡 provider-unreachable/playable-host · 1.0.51 / `ff486b0ec23ca8fc` | 🔴 no-streams · 1.0.64 / `e58b409178412c6e` | 🔴 published-red · 1.0.149 / `d5d4622d8d8ba495` | 9 | movie:0 | guard movie:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| movish | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `1f312ece44281fab` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movix-fr | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.18 / `a37be0746b3824ee` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movy | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.41 / `ecd037fc951a7659` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| mugiwarastream | anime | catalogue-json-html-detail | 🔴 no-streams · 1.0.60 / `7d28f3c2b7bc3578` | 🟡 provider-unreachable/playable-host · 1.0.71 / `7192e1a89082b113` | 🔴 no-streams · 1.0.89 / `d219aa0b1692c799` | ⚪ current-unverified · 1.0.217 / `961ef07404c29076` | 9 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakios | movie, tv, anime | — | 🔴 unavailable · 3.8.30 / `a3a2de68e774faf8` | ⚪ provider-unreachable/inconclusive · 3.8.60 / `536350077f8a008c` | 🔴 no-streams · 3.8.76 / `2ebb3b22239b585d` | 🟠 learn-debt · 3.8.82 / `715f918e09d82f71` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neko-sama | anime | catalogue-html-embed | ⚪ — | 🟡 provider-unreachable/playable-host · 0.0.17 / `55c80ba9eebb7a65` | 🔴 no-streams · 0.0.31 / `44eb233db734113d` | 🟠 learn-debt · 0.0.163 / `9ffcfea5cb5046dc` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neonflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.90 / `9b22374d25c76ae8` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| nmovies | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.13 / `e8aebcb18146dd7e` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| overlook | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `bdd0a47b84717a16` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| papadustream | movie, tv, anime | catalogue-html-embed | 🔴 no-streams · 1.0.35 / `2d48289559aafe27` | 🟡 provider-unreachable/playable-host · 1.0.42 / `a26d6b94f047d941` | 🔴 no-streams · 1.0.56 / `6b1f7cfe1671a9db` | 🟠 learn-debt · 1.0.184 / `71c5ab77e2f85138` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| primewire | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.93 / `6f8e86a79f039fe6` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| pstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `f655bca4175c7433` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| purstream ⚠️ | movie, tv | tmdb-direct-api | 🟢 healthy · 3.0.37 / `04678dffa0c674e9` | 🟡 provider-unreachable/playable-host · 3.0.59 / `0a77b4d442370ffd` | 🔴 no-streams · 3.0.73 / `27128980d2e66c10` | 🔴 published-red · 3.0.205 / `3d33365519bd6e36` | 10 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| rarefilmm | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.89 / `e911d2de359c241b` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream-app | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.92 / `130a9d4911971ac2` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream-ru | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.92 / `14418fb4a0a2d180` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| shuttletv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.94 / `e2e1b02cdfe63a9f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| skstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.14 / `1ec0c31464b8ad76` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| stigstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.17 / `a43a5b5451c5ab29` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| streamzo | movie, tv, anime | catalogue-html | 🟢 healthy · 1.0.62 / `0e0695a6398a6732` | 🟡 provider-unreachable/playable-host · 1.0.75 / `664cd45915ac001c` | 🟡 partial · 1.0.89 / `3ab1767966d7a1bc` | 🟡 field-green/partial · 1.0.195 / `a90b68fd188b6974` | 8 | movie:✓ tv:⚠ anime:0 | guard movie:✓ tv:⚠ anime:0; field movie:✓ Interstellar | **PARTIAL_PROTECT** | P0 TV identity in LEARN; freeze movie path. |
| videasy | movie, tv | tmdb-direct-api | 🟢 healthy · 1.0.41 / `f9cb91b9df10ed43` | 🟡 provider-unreachable/playable-host · 1.0.71 / `51e53f85370dc234` | 🟡 partial · 1.0.85 / `5dc71b42b6b49e8a` | ⚪ current-untested · 1.0.187 / `171067a77cdd0e84` | 0 | movie:⚠ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| vidlink | movie, tv | — | 🔴 no-streams · 1.0.19 / `9888346d4f502171` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `e886f51e981f1ab9` | 🔴 no-streams · 1.0.39 / `cf373568cce2fbf8` | 🟠 learn-debt · 1.0.120 / `4a4f34fe30209dd8` | 9 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vidnest | movie, tv | — | 🔴 unavailable · 1.0.27 / `0768383ec686d0e2` | ⚪ provider-unreachable/inconclusive · 1.0.57 / `02f7b59ec9e66270` | 🔴 no-streams · 1.0.71 / `e7ccfaac2dbe4045` | ⚪ current-unverified · 1.0.75 / `7efb5c47f5114acd` | 8 | movie:0 tv:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| voirserie | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.16 / `922896a526f26f9f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vuflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.90 / `90a953d5a09cbca3` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watch-cartoon-online | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `a2db434b488add5e` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watchott | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.88 / `5df17169b7c1fcc1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| webflix | tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.17 / `66f3b6a46ae8c298` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| yeshd | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.13 / `34befd079fa23eb1` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |

## Interpretation

- **🟢** means positive evidence tied to that exact version, not merely that the provider file existed.
- **🟡** means useful but incomplete evidence: partial lane, degraded/blocked health, wrong-content, or candidate-only.
- **🔴** means the exact snapshot/report produced an explicit failure such as no streams/runtime error or a current published-byte guard failure.
- **⚪** means unknown/inconclusive; it must never be silently treated as broken or green.
- Rows marked **⚠️** are regression-watch providers: an earlier exact snapshot was green while the current state is red/LEARN debt.
- `PROTECT` / `PARTIAL_PROTECT`: preserve proven lanes and require A/B live proof before replacement.
- `LEARN`: bounded manual Repair is exhausted; route/data discovery belongs to LEARN unless a shared family fix is proven.

### Priority/VF providers

- **anime-sama** — 🟡 PARTIAL_PROTECT: Current TV field evidence is positive, but CI exposes at least one bad/zero lane. Action: Freeze proven field lanes; LEARN only the bad lanes.
- **hindmoviez** — 🟡 PARTIAL: Current published bytes have at least one verified lane and at least one failing/contradictory lane. Action: Preserve green lanes; LEARN failing lanes.
- **movieshunt** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **purstream** — 🔴 CURRENT_RED: Current published-byte guard returns no verified requested lane. Action: LEARN/diagnose; compare history before any Core change.
- **streamzo** — 🟡 PARTIAL_PROTECT: Movie is field/current green; TV wrong-content is reproduced by historical 5.21.36 bytes. Action: P0 TV identity in LEARN; freeze movie path.

<!-- NON_REGRESSION_V3_START -->
## V3 non-regression ledger

This section is generated from four exact states: **5.21.0 → 5.21.16 → 5.21.36 → current**.
Historical evidence is never filled from a newer snapshot. A historical green that becomes unknown is explicit revalidation debt, not a silent pass.
Historical `supportedTypes` are transport/invocation compatibility only; only normalized or explicit canonical semantic declarations can create a semantic regression floor.

- Hard/contract regressions: **3** — `anikototv`, `movieshunt`, `purstream`
- Partial regressions: **1** — `streamzo`
- Revalidation debt: **2** — `french-manga`, `videasy`
- Semantic/HLS contract regressions: **0** — none

### Guard semantics

- A provider that was green in an exact historical snapshot cannot become `unknown` without being put on the revalidation list.
- Every verified 5.21.36 lane becomes an explicit lane obligation until current/candidate proof supersedes it.
- A semantic lane becomes a blocking contract obligation only after historical verified-lane proof; unproved declaration drift remains visible as reclassification debt.
- Historical HLS loss remains a contract regression independently of transient network health.
- Historical bare `supportedTypes` never create a semantic floor because old releases mixed semantic types and transport aliases.
- The publication gate additionally unions the rolling accepted quick-yield baseline with these historical obligations, so future releases extend rather than reset the floor.
<!-- NON_REGRESSION_V3_END -->

# Provider history & live classification — 76 current / historical archive

- Current manifest: **5.21.225**, providers: **76**.
- Historical snapshots are compared without cross-version fallback: **5.21.0 → 5.21.16 → 5.21.36 → current**.
- State legend: **🟢 positive**, **🟡 partial/degraded**, **🟠 LEARN debt**, **🔴 explicit failure**, **⚪ unknown/inconclusive**.
- A version/hash is not treated as green unless that exact snapshot has matching evidence.
- Live precedence for current: TV field evidence / current published-byte guard > reconstruction candidate > historical evidence.
- Desktop macOS field observation: **No provider returned a visible result on Desktop macOS in the user's current field test.**
- Non-regression policy: a known-good provider/lane is immutable until a replacement wins an A/B live check.

## Classification counts

- **LEARN**: 64
- **CURRENT_RED**: 3
- **UNVERIFIED**: 3
- **PARTIAL_PROTECT**: 2
- **CANDIDATE_GREEN**: 1
- **HISTORICAL_GREEN_UNRETESTED**: 1
- **PARTIAL**: 1
- **PROTECT**: 1

## Version regression watch

- Providers with at least one **🟢 historical snapshot** and a **🔴/🟠 current state**: **3**.
- `anikototv`, `movieshunt`, `purstream`

## 76-current-provider matrix

| Provider | Types | Family | 5.21.0 state | 5.21.16 state | 5.21.36 state | Current state | Retained | 5.21.36 live | Current published/field | Class | Action |
|---|---|---|---|---|---|---|---:|---|---|---|---|
| 1jour1film0626 | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.6 / `d305e42c1ebc8779` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| 67movies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.69 / `88ba05c1b4fd3c76` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anidb | anime | — | 🔴 runtime-error · 1.0.19 / `7d30eadae7b68fd3` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `89ff5c2b651efeb5` | 🔴 no-streams · 1.0.39 / `52a2a7f89dc7e84a` | 🟠 learn-debt · 1.0.98 / `506ad111ee01eb10` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| aniflix-uno | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `58e844ce9caf8b71` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anikototv ⚠️ | anime | — | 🟢 healthy · 1.0.56 / `08d395095a632a46` | 🟡 provider-unreachable/playable-host · 1.0.87 / `8aadc05c38391372` | 🔴 no-streams · 1.0.101 / `a7618bce82d44808` | 🟠 learn-debt · 1.0.218 / `146024b6cf361bc7` | 10 | movie:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| anime-sama | anime | catalogue-episodes-js | 🔴 no-streams · 1.1.91 / `10e285fc12662f4d` | 🟡 provider-unreachable/playable-host · 1.1.122 / `c77fc61495dd1d49` | 🟡 partial · 1.1.140 / `24dc0903ba664a12` | 🟡 field-green/partial · 1.1.229 / `9b8c4d41b540b1ed` | 10 | movie:0 anime:✓ | guard movie:0 anime:✓; field anime:✓ The Unwanted Undead Adventurer | **PARTIAL_PROTECT** | Freeze proven field lanes; LEARN only the bad lanes. |
| animejlprovider | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `6a7212356579d857` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animeonsen | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `05384c9ba1241b6d` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| animesama-co | anime | catalogue-form-html-embed | 🔴 no-streams · 1.0.37 / `21c48b781f50cc44` | 🟡 provider-unreachable/playable-host · 1.0.56 / `767e940fab243e49` | 🔴 no-streams · 1.0.74 / `f72d5dd0221bdd2b` | 🔴 published-red · 1.0.129 / `2eee6504b5a716d3` | 9 | movie:0 anime:0 | guard movie:0 anime:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| anisama | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.2 / `032eae3b077713e6` | 6 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| arrowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `b71f424f2d0f858a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| boredflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `a14956f9776017d7` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| castle | movie, tv | catalogue-json-html-detail | 🟢 healthy · 2.0.35 / `defbe2701a5eb904` | 🔴 unavailable · 2.0.65 / `e588cade899cccbf` | 🟢 verified · 2.0.79 / `f9f1396b0939f955` | 🟢 field-verified · 2.0.191 / `ec913df609a75a8b` | 10 | movie:✓ tv:✓ | field movie:✓ Interstellar; tv:✓ House of the Dragon S1E1 | **PROTECT** | Immutable live baseline; A/B required before replacement. |
| cinegram | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `d15221a40a86a030` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinemabz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `1679d529bca2b4cb` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| cinetimes | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `db8171177c255faa` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| corsflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.69 / `bbaef536bdea5e91` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| documentary-area | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.69 / `676217e8d3565b15` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| dulourd | tv, anime | — | 🔴 runtime-error · 1.0.33 / `fcae5579c3e28eb7` | 🔴 unavailable · 1.0.39 / `1ec680706e14cfc9` | 🔴 no-streams · 1.0.53 / `3ccd41283bb580c3` | 🟠 learn-debt · 1.0.49 / `2c1e6422805c2203` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| emnexmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `dda5f9f9f915a623` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fawesome | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `61a0b7f6b032a1c9` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fexini | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `e1a6b941c7203294` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| film-a-revoir | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `d9cb5896c17bcb96` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| flixer | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `4d761c6ff807579e` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| flixhq | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.69 / `a5f64eb95f4c12dc` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| franime | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `0a1faa12abc7af65` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| frembed | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `90f5e75e5645f4f6` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-anime | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `7e8bf92ab7531335` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| french-manga | anime | catalogue-html-embed | 🟢 healthy · 1.0.49 / `cbb3b26d43fea959` | 🟡 provider-unreachable/playable-host · 1.0.83 / `02c60e53f47b6927` | 🔴 no-streams · 1.0.101 / `21ccc21b1cd5e0fa` | 🟡 candidate-green · 1.0.213 / `a03df5d82dac2128` | 10 | movie:0 anime:0 | — | **CANDIDATE_GREEN** | Keep candidate; A/B against published bytes before promotion. |
| frenchstream | movie, tv, anime | — | 🟡 provider-unreachable/playable-host · 2.0.51 / `afc63f94bce386c8` | 🟡 provider-unreachable/playable-host · 2.0.57 / `4651c83c32fff552` | 🔴 no-streams · 2.0.64 / `04d1ef06234fb56c` | 🟠 learn-debt · 2.0.63 / `3bb8d06d5ca25def` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fsharetv | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.68 / `7238652beb1c5fca` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| fullanime | anime | wordpress-search-episode | ⚪ — | ⚪ provider-unreachable/inconclusive · 0.0.25 / `17d89747ed077f44` | 🔴 no-streams · 0.0.39 / `c7b21640de1416af` | 🟠 learn-debt · 1.0.4 / `4644e09f8b77b98f` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hexa | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `b63387ff0d6ae59f` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hianime | anime | — | 🔴 runtime-error · 1.0.26 / `383d76e06c8b0d02` | 🟡 provider-unreachable/playable-host · 1.0.32 / `9942954b35d3ca9e` | 🔴 no-streams · 1.0.46 / `d0107f5b04a0c779` | 🟠 learn-debt · 1.0.42 / `ecb32d12e3de6a14` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| hindmoviez | movie, tv | catalogue-form-html | 🟡 degraded · 1.0.34 / `a2fad478d23b3c67` | 🟡 degraded · 1.0.56 / `2afd92f17104b65c` | 🟡 partial · 1.0.70 / `3eb339d4e0b0bf13` | 🟡 published-partial · 1.0.197 / `7b5e9fa719a67f7b` | 10 | movie:✓ tv:0 | guard movie:✓ tv:0 | **PARTIAL** | Preserve green lanes; LEARN failing lanes. |
| ihavenotv | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `dbaed3fa38faecfa` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| kidraz | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.6 / `407ee1cdcce2bdf4` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| kurage | anime | catalogue-html | ⚪ provider-unreachable/inconclusive · 1.0.27 / `b5240f665eb9c297` | ⚪ provider-unreachable/inconclusive · 1.0.36 / `6f2d4fa552dfc8ee` | 🔴 no-streams · 1.0.55 / `9ae58da956332c05` | 🟠 learn-debt · 1.0.127 / `43d2c2f2be1703d1` | 10 | anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| latestmovies | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `1c02cfa3309adc61` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| meowtv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.61 / `72239eee34fbc213` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| moiflix | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `f877b9a81cc06f6a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| moviebite | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `b8ab06bd2eff310a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movieshunt ⚠️ | movie | catalogue-html | 🟢 healthy · 1.0.36 / `3aa3c567b2a014d9` | 🟡 provider-unreachable/playable-host · 1.0.51 / `ff486b0ec23ca8fc` | 🔴 no-streams · 1.0.64 / `e58b409178412c6e` | 🔴 published-red · 1.0.127 / `8031d54685b31b69` | 10 | movie:0 | guard movie:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| movish | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `737f85e47b185a7e` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movix-fr | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.6 / `8f04de91045a2508` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| movy | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.19 / `7d028bfe2b3a5eed` | 9 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| mugiwarastream | anime | catalogue-json-html-detail | 🔴 no-streams · 1.0.60 / `7d28f3c2b7bc3578` | 🟡 provider-unreachable/playable-host · 1.0.71 / `7192e1a89082b113` | 🔴 no-streams · 1.0.89 / `d219aa0b1692c799` | ⚪ current-unverified · 1.0.207 / `88d7411303f0a125` | 10 | movie:0 anime:0 | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| nakios | movie, tv | — | 🔴 unavailable · 3.8.30 / `a3a2de68e774faf8` | ⚪ provider-unreachable/inconclusive · 3.8.60 / `536350077f8a008c` | 🔴 no-streams · 3.8.76 / `2ebb3b22239b585d` | 🟠 learn-debt · 3.8.71 / `ff27792a55acf12a` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neko-sama | anime | catalogue-html-embed | ⚪ — | 🟡 provider-unreachable/playable-host · 0.0.17 / `55c80ba9eebb7a65` | 🔴 no-streams · 0.0.31 / `44eb233db734113d` | 🟠 learn-debt · 0.0.151 / `7cf29e84ce14086a` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neobam | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `0a7656734e5871e6` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| neonflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `5053753563147be8` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| overlook | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `b7c26fd217741245` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| papadustream | movie, tv, anime | catalogue-html-embed | 🔴 no-streams · 1.0.35 / `2d48289559aafe27` | 🟡 provider-unreachable/playable-host · 1.0.42 / `a26d6b94f047d941` | 🔴 no-streams · 1.0.56 / `6b1f7cfe1671a9db` | 🟠 learn-debt · 1.0.172 / `33275be0b62cb0ed` | 10 | movie:0 tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| primewire | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.69 / `f301115bd9ef3cc5` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| pstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `8ba73561c62891d2` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| purstream ⚠️ | movie, tv | tmdb-direct-api | 🟢 healthy · 3.0.37 / `04678dffa0c674e9` | 🟡 provider-unreachable/playable-host · 3.0.59 / `0a77b4d442370ffd` | 🔴 no-streams · 3.0.73 / `27128980d2e66c10` | 🔴 published-red · 3.0.194 / `1c0d285b1e7b29a0` | 10 | movie:0 tv:0 | guard movie:0 tv:0 | **CURRENT_RED** | LEARN/diagnose; compare history before any Core change. |
| rarefilmm | movie | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `67e59218930e2294` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| reanime-to | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.68 / `bee5389ec343c4b3` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream-app | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `20c7aab7b837a7d2` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| rivestream-ru | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.67 / `7c0c0fe6f2936894` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| showbox | movie, tv | catalogue-html | 🔴 runtime-error · 1.0.27 / `c450d3154b1b69b9` | ⚪ provider-unreachable/inconclusive · 1.0.57 / `b4aee24095349027` | 🔴 no-streams · 1.0.71 / `d6f66e7e18942c9b` | 🟠 learn-debt · 1.0.67 / `cb67a849d9f8df1a` | 10 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| shuttletv | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.70 / `71fc836801da7922` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| skstream | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `3de335ff8ef2332a` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| stigstream | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `7a2cf2087b6c10e1` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| streamzo | movie, tv, anime | catalogue-html | 🟢 healthy · 1.0.62 / `0e0695a6398a6732` | 🟡 provider-unreachable/playable-host · 1.0.75 / `664cd45915ac001c` | 🟡 partial · 1.0.89 / `3ab1767966d7a1bc` | 🟡 field-green/partial · 1.0.184 / `6c440f19d3b82c2b` | 9 | movie:✓ tv:⚠ anime:0 | guard movie:✓ tv:⚠ anime:0; field movie:✓ Interstellar | **PARTIAL_PROTECT** | P0 TV identity in LEARN; freeze movie path. |
| videasy | movie, tv | tmdb-direct-api | 🟢 healthy · 1.0.41 / `f9cb91b9df10ed43` | 🟡 provider-unreachable/playable-host · 1.0.71 / `51e53f85370dc234` | 🟡 partial · 1.0.85 / `5dc71b42b6b49e8a` | ⚪ current-untested · 1.0.184 / `1d062ee5fe1f1e98` | 10 | movie:⚠ tv:✓ | — | **HISTORICAL_GREEN_UNRETESTED** | Retest published bytes before touching route/data. |
| vidlink | movie, tv | — | 🔴 no-streams · 1.0.19 / `9888346d4f502171` | ⚪ provider-unreachable/inconclusive · 1.0.25 / `e886f51e981f1ab9` | 🔴 no-streams · 1.0.39 / `cf373568cce2fbf8` | 🟠 learn-debt · 1.0.97 / `d2b3b384b1168e37` | 10 | movie:0 tv:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| voirserie | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `3a9f88eaf3a71bd4` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| vuflix | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `77306cbfd1889c34` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watch-cartoon-online | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `6d69af711c8a3ea2` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| watchott | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.66 / `876cb241980bb518` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| waveanime | anime | — | 🟡 blocked · 0.0.29 / `9cecd83337b76b03` | ⚪ provider-unreachable/inconclusive · 0.0.59 / `24af73f8c7f24ea7` | 🔴 no-streams · 0.0.73 / `d4015e062bfe0e83` | 🟠 learn-debt · 1.0.4 / `3fc78c8ea31ced60` | 10 | tv:0 anime:0 | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| webflix | tv | — | ⚪ — | ⚪ — | ⚪ — | ⚪ current-unverified · 1.0.6 / `3a26883a64b1f331` | 10 | — | — | **UNVERIFIED** | Continue portfolio sweep; route/data debt goes to LEARN after bounded attempts. |
| youtitou | anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `8a68d58d2931cab3` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| zone-streaming | movie, tv, anime | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.4 / `be2a88a0ed8df292` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |
| zone-telechargement | movie, tv | — | ⚪ — | ⚪ — | ⚪ — | 🟠 learn-debt · 1.0.5 / `baccd7613fd3f032` | 10 | — | — | **LEARN** | Do not spend manual Repair loops unless a shared family fix is proven. |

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

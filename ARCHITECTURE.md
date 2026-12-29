## 2026-12-29 — Clôture NiakVIO : retrait AnimeOnsen/DuLourd et Domain Refresh quotidien

AnimeOnsen et DuLourd sont retirés des quatre manifests et du catalogue courant, puis archivés dans `provider-old/providers` et `provider-old/provider-bases` (`automation/provider-disabled-lifecycle.json`, état `archived-provider-old`). Le catalogue courant compte 65 providers actifs (66 visibles avec le provider VIDEASY désactivé conservé) et le probe exact local couvre 65/65 providers actifs avec 0 échec ; les blocages des deux providers retirés restent documentés sans contournement (DASH/MPD pour AnimeOnsen, Cloudflare Turnstile 600010 pour DuLourd). Le Brain est régénéré sur ce périmètre actif (`automation/provider-brain-recovery-coverage.json`, `automation/provider-repair-batch-plan-latest.json`, `automation/provider-execution-plan-latest.json`, `automation/provider-authority-status.json`) : aucun provider archivé n'est retenu comme travail actif.
Le workflow `.github/workflows/domain-refresh.yml` conserve son unique planification quotidienne (`cron: '23 3 * * *'`), soit une exécution par jour, sous la garde transactionnelle existante.

---

## 2026-12-16 — Source-episode identity requires independent provenance and publication gating

Neko-Sama's HTML eplister source-coordinate V4 and Kurage's AniList/tRPC source-coordinate V2 are **family-level oracles**, not production-functional certification. `provider_worker.cjs` trusts `provider-source-coordinate-v1` only when the exact managed generator fix **and** new source-owned marker are present, and `nuvio_client_lab.cjs` still checks canonical source title, episode and independently observed coordinates. Any fixture-/request-derived title or season, opaque media path, conflicting episode number, unbound tRPC catalogue ID, forged marker, or untrusted origin must NOT acquire authority. Their generator tests/worker proof passed, but official decoded playback of the *new* JS bytes and independent correct-work identity remain separate requirements.

**Publication control gap observed:** `.github/workflows/provider-projection-reconcile.yml` auto-runs on `scripts/provider_patches/**`, and run #49920929693 published rebuilt Kurage and Neko-Sama JS under all four `5.21.200` manifests via commit `014eed2f` before the native exact-byte source-identity oracles were tested. Therefore source-generator correctness or green CI currently does not imply a source-identity repair has passed an Android TV official reader. Future architecture must gate auto-publication of identity-affecting provider-byte changes on an exact-source positive client/identity witness; do not bypass by relabeling already-published JS as a fresh sandbox candidate. The isolated candidate marker check correctly rejects a marker already present in published parent (`#49921828458`). The read-only replacement tests use the published bytes: [Neko #49922494360](https://github.com/niakw/NiakVIO/actions/runs/49922494360), [Kurage #49922647235](https://github.com/niakw/NiakVIO/actions/runs/49922647235). Both were incomplete at authoring; no FULL OK inferred.

---
## 2026-12-16 — Brain native READY is not an HLS or episode certificate

The native Brain memory (`scripts/ingest_brain_android_tv_emulator.py` → `automation/brain-android-tv-emulator-history.json`) now retains **three distinct diagnostic reader states**. `not_observed` means the source-pinned diagnostic has no sufficient reader observation. `player_ready_transport_unverified` means a unique exact-work official NuvioTV route observed `READY`, decoded video format, a selected supported Media3 audio track and positive provider extraction, with a matching diagnostic-only identity debt, **but no independent terminal HLS receipt or stable Node/native URL**. `hls_ready_identity_unverified` additionally requires the previously accepted exact native HLS media receipt or healthy correlated HLS child. All are non-certifying telemetry, not a proof of right film/episode, language, media-chain completion or automatic publication.

The official Kurage / Black Clover S01E01 source-pinned TV run [#49904898416](https://github.com/niakw/NiakVIO/actions/runs/49904898416) has one selected supported audio track, one reader `READY` and one native media stream. It **failed** the strict join (`stream_identity_unverified`: zero source identity matches, no exact Node/native URL hash). An exact-source read-only Brain reimport [#49918101993](https://github.com/niakw/NiakVIO/actions/runs/49918101993) reproduced and persisted `player_ready_transport_unverified` for the SAME fixture and provider JS bytes; no media replay, provider JS change, native certification, or output identity authority. Test `tests/native_tv_reader_stage_memory_test.py` rejects forged audio, wrong fixture/stream index, conflicting identity and missing player state. Subsequent Brain learning must synthesize **provider-owned independent title/season/episode evidence** from source responses and keep media-decoder and episode identity independent.

---
## 2026-12-15 — Native TV guest-session and provider execution are separate proofs

NuvioTV's official baselineprofile `NuvioUi.prepareHome()` drives the first-run account page through **Continue without account → Essential → Continue → Profile 1**, then observes home Library/Settings. Our targeted NiakVIO instrumented test previously only launched `MainActivity`, immediately emitted `FIELD_NATIVE_UI_LAUNCHED`, and probed PluginManager in parallel with a QR/account screen. The exact native MeowTV/Avatar #49513191665 artifact visibly remained on the QR sign-in error page (and a later screenshot showed launcher), while independent Node minimal/enriched had 2 exact-identity-positive source streams and official PluginManager Android TV returned 0. The backend zero is **genuine** and must not be relabeled as success or automatically blamed on login; screenshot-on-login invalidates claims of an end-user playback journey and makes that apparent Core/TV difference require context analysis.

In `scripts/augment_native_corpus_request_contract.py`, the generated **TV-only androidTest** now observes the real official first-run guest UI with bounded UiAutomator operations, follows the upstream UI order without changing official release app, and emits `FIELD_NATIVE_TV_ONBOARDING` with `home_observed`, `auth_blocked` or `unverified`, plus guest selection and post-state booleans. Any state other than `home_observed` is missing **user journey** proof. Even `home_observed` is no stream proof: real PluginManager result, media identity, terminal player and decoded video/audio/subtitle remain independently required. `watch_native_device_frontend.sh` records a real separate `onboarding` screenshot on an exact TV marker; no fabricated UI receipt. Tests: `tests/native_evidence_codegen_pipeline_test.py` and `tests/native_frontend_player_result_watcher_test.py`. Deterministic **Native Evidence Preflight #49523432548** on source c38c09bb passed; **Provider Non-Regression #49523432465** passed. That is compile/generation contract proof, not successful emulator guest navigation.

Native replays are independently source-pinned: `#49522508624` requested Zone-Streaming Queen's Gambit S01E01 (10 source-side HLS outputs on census #49517205939, old harness SHA 4aa8bdf2); `#49523885822` requested MeowTV Avatar on new guest-harness SHA ef44ff64, preserving current published provider JS and no candidate rematerialization. Neither is certified until its own exact post-run TV ledger/identity/media receipts are inspected; do not infer playback from network HTTP 200 or the launch of the workflow.

## 2026-12-15 — Learning-only hypothesis synthesis and bounded explicit scope

Fast Repair and targeted Learning have different ownership. Repair's durable `repairQueue` is not the whole source-discovery/Learning backlog: an explicit Learning cohort may be composed of currently classified `authorityRediscoveryQueue` providers that are not Repair-eligible. Previously `fill_brain_learning_guidance_gaps.py` passed the unchanged Repair queue to the deterministic synthesizer, so the four real source-qualified VidLink/Frembed/Re:Anime/Documentary Area Learning targets received `advanced=0` after negative-memory-filtered Qwen output even though new causal hypotheses were still needed.

The adapter now creates an **ephemeral, source-pinned planning view** containing only explicitly selected Repair members and Learning-only providers with `brainCheckRequired=true` and an eligible current census row. It refuses disabled/healthy, harness/environment, network-blocked, and WAF-only cases. The original Repair queue, catalog status and provider JS remain unchanged. Hypotheses are `priorOnly`: they grant no mutation, identity, playback, or publication authority. A surviving officially allowlisted Qwen proposal wins over generic gap filling; older deterministic meta-gap experiments can still rotate to a different executor after executed negative fingerprints. The 128-row synthesis bound applies to the **requested cohort**, not the whole 600–1 000+ queue; the exact scope test includes 1 000 unrelated siblings.

`early_fast_repair_preflight.sh` and the late Fast stale-source gate both exclude this Learning-only gap-fill script from Fast executable drift. A Learning advisor-only edit cannot justify replaying an identical zero-accepted Fast cohort; changes to actual Fast Brain code/provider bytes/causal source evidence retain their existing strict requeue guards. Tests: `brain_learning_guidance_gap_fill_test.py`, `brain_learning_guidance_executor_advance_test.py`, and `provider_fast_repair_separation_test.py`. No provider is declared functional until exact compiled/rematerialized candidate media is played in the official NuvioTV client with identity and decoding proof.

## 2026-12-14 — Direct MP4 sans MIME : signature binaire réelle, identité toujours bloquante

Le validateur natif de flux directs distinguent MIME `video/*` observé et signature ISO BMFF `ftyp` lue depuis les premiers octets de la MÊME requête HTTP post-lecteur (bornes 262144 corps, 64 préfixe transitoire, jamais exporté). Un `HTTP 200/206`, une extension `.mp4`, un nom de fichier ou un media hint ne suffisent jamais à attester le conteneur. Le gate exige les mêmes contrôles stricts de provenance des JS publiés, identité source-owned du travail, empreinte du flux terminal exact, et lecteur NuvioTV officiel sain; une preuve de conteneur seule ne valide aucun épisode. L'outil de comparaison inter-providers PixelCopy est uniquement diagnostique et orientera la prochaine collecte vers une preuve de saison/épisode *dans l'exécution native*, pas vers un raccordement opportuniste d'URL de sessions distinctes.

### Census media-positive observation history (2026-12-09)

Latest Census lane verdicts remain immutable test evidence. The separate per-lane source-pinned witness ledger stores the most recently recorded positive response despite later timeout. mediaLatestPositiveLanes and mediaEvidenceFresh capture only media-positive responses in the latest source Census; mediaPositiveLanes and mediaLastObservedWitnesses retain historical response evidence. Summary explicitly separates latest source-positive providers and historical-only positives. A PARTIAL OK media-response tier is diagnostic, NOT strict Repair, identity verification, publication, native decode or proof of current provider bytes. The archival seed is source-pinned to Git snapshot 37aa7c6c and never introduces a provider or an undeclared lane. The four production manifests own activation. See scripts/census_media_observation_history.py and its tests.

## 2026-12-09 — Bounded static conditional member resolution for player follow-up

The Brain's `player_response_continuation_v1` compiler now reuses the already installed single-declaration literal-member parser within bounded conditional branches. This allows source-owned `flag ? routes.api.media : routes["api"]["alt"]` shapes to yield at most two same-origin, media-intent requests without evaluating remote JavaScript. Unknown runtime members remain unresolved; URL origin/intent/sensitive-route gates and manual redirect handling remain authoritative. The executable fixture in `tests/brain_player_response_continuation_test.py` compares old and new profiles and rejects external/login destinations. This is a strategy capability, **not** a live provider fix nor native-playback proof.

## 2026-12-09 — Strict interpretation of script-continuation request counters

On real archived Learning 67movies #48196398345, `playerContinuationRequestCount=0` means **zero requests attributed to that principal function**, not no HTTP at all. The child issued four external script continuation row attempts, with two 404 and two network errors. A deeply nested player path without query was observed on the two 404s; unresolved conditional identifier expressions occurred separately. Treat their co-occurrence as a causal diagnostic question, NOT a proven provider route/URL root cause. The Brain's successor gate must continue to distinguish exercise from an independently reached continuation request; the executed rows remain in sanitized experiment memory as non-authoritative negative/progress. Any new URL-expression/parser strategy must be source-pinned, generated by Brain, compiled, rematerialized and validated on actual client media before publication.

## 2026-12-09 — Internal script execution is not permission to chain another Brain experiment

The real 67movies #48196398345 archive distinguishes `playerContinuationExternalRowExecutedCount=4` (internal capability exercised) from `playerContinuationRequestCount=0` (no role-attributed continuation request). `strategy_causal_exercise_observed` intentionally returns true for this intermediate proof, while the established `strategy_successor_handoff_authorized` returns false. Deep's source-pinned chained candidate selection now requires the latter for installed evolved profiles before treating a generic player HTML frontier as successor gain, preserving the distinct internal-only diagnostic instead of falsely debiting a non-execution or chaining it onward. No change to strict publication/promotion or native exact-content proof.

## 2026-12-09 — A generated Deep child must exercise its own Bloc before chained exploration

A real 67movies sandbox child on LEARN 48196398345 (`player_response_continuation_v1`) was selected as a safe new player-frontier despite 0 role-attributed player-continuation requests. The existing Brain contract `strategy_causal_exercise_observed` already detects false exercise, but it was only used in persisted negative memory, too late to stop exploratory propagation. Both Deep's `choose_repair_variant` and final selected `exploration_ok` call now use one shared guard with the strategy execution-proof registry and exact original before/after request telemetry. For registered evolved strategies, `False` and unknown fail closed to diagnostic rejection (never count as an executed causal improvement); true preserves existing safe exploration. Unregistered generic profiles keep their current behavior. No effect on production promotion/strict native identity gate, no provider-specific special casing.

## 2026-12-09 — Five-family bounded Learning on validated Brain advisor source

Current Brain f4147a98 fixes a plan ordering error that misclassified a successfully executed source-pinned Qwen non-provider diagnosis as an upstream-model failure. Independent TestBench 48267189240 confirmed old policy error vs new explicit non-executable abstention; Brain CI, security, CodeQL all passed. A single routine Learning trigger now targets five eligible providers selected for independent failure archetypes under bounded fair-share: 67movies, anime-sama, frenchstream, moiflix, nakios. A pass through this queue is NOT decoded playback nor proof of accepted repairs. This cohort can generate and execute isolated Brain children; only source-pinned compiled and materialized bytes plus correct-content native decoding and causal nonregression authorize later publication. No manifest/provider/Core source is modified by this trigger.

## 2026-12-09 — Activate source-pinned official native movie-positive per-work Brain routing

External Brain source 1b6cb9fb passes CI 48264906110, read-only security inventory 48264906122, CodeQL 48264907000. Source-pinned independent NiakVIO-TestBench 48265178933 used **real immutable** official NuvioTV ledger from NiakVIO ffa9d080 (native run 48256460354) and compared older Brain cf162b24 to new: earlier `movie:other` classifications/other-fixture request contamination vs two distinct correct nonmutating strategies, `reconcile_native_ready_conflicting_movie_identity` and `trace_native_short_movie_stream_and_provenance`, for the two Papadustream positive movie works. Actual native player stage and contrary content title are retained as independent facts, never full playback certification. Exact source/run/fixture now scopes causal request, and the adapter retains the exact two positive works ahead of generic global HTTP-only zeros despite four-row cap. PARTIAL OK does not suppress these negative proof debts. Brain gitlink and provenance pin updated atomically; provider JS, production manifests and ProviderBase unchanged. The feedback rerun must confirm the new strategies on actual production workflow before any certified product outcome. **0 provider repairs**.

## 2026-12-09 — Activate validated Brain read-only movie positive stage router

External Brain source cf162b24 has exact CI 48263672796, security 48263672868 and CodeQL 48263673756 successful. Independent NiakVIO-TestBench 48263841874 demonstrates old `movie:other` collision versus distinct source-positive `movie:reader_ready_identity_conflict`, `movie:native_extraction_short_media`, and negative `movie:extraction_zero`. NiakVIO's original official TV workflow 48256460354 was re-ingested without replay via feedback 48262628309 attempt 2 after restoring positive-first bounded history retention, so source-pin memory includes both true Papadustream movie extractions and their opposing identity/reader constraints. The Brain gitlink and provenance pin are updated atomically. Feedback router still reports `modelExecuted=false`, a read-only diagnosis plan; it does not generate/apply a mutation by itself. Zero product repairs certified; keep all four production manifests unchanged.

## 2026-12-09 — Official native movie-positive memory retention (Papadustream)

Full Android TV run 48256460354 yielded Papadustream two actual `FIELD_NATIVE_RESULT count=1` works: Deadpool 2016 (player `short_media`, identity hash unjoined) and health-movie-157336 (player READY, explicit strong-title contradiction); Zone-Streaming stayed source-native zero over 16 works. Independent native source archive inspected. `BRAIN - Android TV Emulator Feedback` 48262628309 succeeded, but its 10/provider bounded ledger retained only the READY-positive work: Deadpool had been evicted by the previous `family_priority` rule, which preferred every observed global PluginRuntime fetch class over source-owned positive extraction. The common bounded history retention now prioritizes native extraction positives (even unverified/contradictory), reader stages, and actual error families before generic global HTTP status hints. The synthetic fixture-saturated regression preserves both different positive works and historical DNS evidence in ten rows. No contradiction is disregarded, no source-identity or player certification is granted, and no production manifest/provider JS is mutated. Reingest of exact original native archive is required before claiming that the previously evicted Deadpool row has been restored in the published ledger.

## 2026-12-09 — Preserve late per-class response-shape witnesses under native saturation

The full-log scanner was still first-come within its 50-record output budget: 48 distinct 2xx shape hints could evict a late 403 player HTML shape, even if a generic 403 class survived. The common transient NuvioTV sanitizer now retains a bounded 6×8×8 enumeration of class/resource/shape witnesses and selects output round-robin by HTTP class, prioritizing typed prefix hints, while always reserving response-class and runtime-error witnesses. A negative saturation test with 64 diverse 2xx and an early untyped 403 followed by a late typed 403 must preserve the exact 4xx+player+HTML triple. All retained fields remain allowlisted enums, unattributed to providers, and nonauthoritative for media/playback/repair. The native run #48256460354 preceded the fix; it cannot establish that this revised scanner has observed a real site.

## 2026-12-09 — Prevent adjacent-provider QuickJS log attribution

The official NuvioTV PluginManager passes the exact scraper ID as repository-id:provider-id to PluginRuntime, which logs it as Plugin:repository-id:provider-id. Native diagnostics previously compared normalized substrings: names such as french-manga and french-manga-decoy could cross-own QuickJS results, violating provenance. The common sanitizer now requires case-insensitive exact equality of the final tagged provider ID, with negative tests for prefix/suffix and separator lookalikes. This is diagnostic attribution only, not a provider repair or terminal playback proof; the production manifests and provider JavaScript remain unchanged.

## 2026-12-09 — Bounded native HTTP diagnosis now preserves late observed classes

The transient official TV PluginRuntime sanitizer no longer emits only the first 50 network events or stops scanning after 100 QuickJS messages: both previously hid late 403/5xx and runtime errors and could cause Brain to misclassify mixed observed traffic as 2xx-only. It now scans the whole captured fixture log, reserving class/failure witnesses within 50 enum-only emitted events and recording total observations. Its class coverage applies only to the captured log, not all upstream traffic. A synthetic late-403/DNS-after-90-200-and-105-QuickJS regression protects the behavior. No provider JS, manifest, media proof or publication authority changes; old native observations are not retroactively upgraded.

## 2026-12-09 — Active Brain-native causal identity and lossless bounded evidence-family memory

**Production Brain source activation:** `brain-llm` gitlink and `automation/brain-pinned-source.json` are one atomic validated authority. The new Brain adapter projects the exact source-attested, official player `nativeReaderStage=hls_ready_identity_unverified` only with matching provider bytes, manifest, selected positive native extraction, real READY and all proof/publication/mutation flags false. `PARTIAL OK` / `healthy` source response must not skip the identity-proof stage: movies require independent provider-owned catalogue title/year + full duration; TV/anime require independent title, exact season+episode and same final stream. This diagnostic family is read-only and distinct from `extraction_zero`, client timeout and independent transport conflict. Independent real Neko-Sama/Purstream old-red/new-green NiakVIO-TestBench #48247690635, full external Brain CI #48247863555, security #48247863527 and CodeQL #48247863531 all passed before the validated gitlink was advanced.

**Memory protection against cohort expansion:** `automation/brain-android-tv-emulator-history.json` has 10 entries/provider as a bounded safety policy. A simple 10-most-recent rule lost Purstream's rare *source-pinned* `native_runtime fetch_error` witness once the six-reader replay cohort was imported. `ingest_brain_android_tv_emulator.retain_native_history_families` now deduplicates by exact provider+JS digest+native run+fixture+lane, orders by actual numeric run recency and retains distinct allowlisted causal signatures *before* filling additional same-family slots. Causal specificity includes source runtime errors, QuickJS states, native player READY/timeout, HLS receipt, source-script shape and native proof debt. Family grouping never changes provider JS, active manifests, stream/correct-work status or authority flags. For a provider exceeding the distinct-family cap, highest-priority causal anomalies are retained; record eviction is explicit and bounded, not fake success. The original source-checked Purstream/Lucifer fetch witness was reinserted from immutable Git history in place of a redundant generic zero, preserving 153 total history rows / ten Purstream rows. Negative tests: `tests/brain_native_causal_history_retention_test.py`.

**Executable final integration:** `BRAIN - Native Transport Memory Integration` [#48248931194](https://github.com/niakw/NiakVIO/actions/runs/48248931194) **SUCCESS** on the exact new Brain and recovered historical evidence. The workflow now triggers on native evidence changes, not merely a Brain pin change. Its real adapter/router test verifies that the old fetch error reaches the historical diagnostic without being mistaken for a failure of different current provider bytes. `BRAIN - Catalogue Source Memory Integration` [#48248097340](https://github.com/niakw/NiakVIO/actions/runs/48248097340) **SUCCESS**. The official TV evidence recovered 6/6 real runs and the native Learning branch imported 6/6, with no emulator reruns; 3/6 supplied a strict complete-evidence `readerBacklog` record. Neither native READY nor a green CI makes a certified film/episode playback. Production JS, generated ProviderBase and four manifests unchanged; newly certified repairs remain 0.

## 2026-12-09 — Closed-loop official TV replay receipts: source → diagnostic → Brain history → Learning

GitHub Actions `workflow_run` is not a reliable follow-on for native children dispatched via a workflow's `GITHUB_TOKEN`. Six completed official NuvioTV child runs originally produced sanitized artifacts **without entering either the main Brain diagnostic history or the Learning branch**. Two explicit recovery controllers restore continuity without rerunning Android, Node or any provider: `brain-native-positive-feedback-recovery.yml` and `brain-native-reader-learning-recovery.yml`. A bounded, source-owned request enumerates completed run IDs + exact expected provider/fixture/source; the controller rejects unknown run identity, dispatch-head confusion, inconsistent resolver attestation, missing native checkout, wrong artifact, duplicate requests or untrusted authority flags. The controllers dispatch their existing feedback/sync workflows **one at a time** and read back durable exact-run receipts before advancing. An Actions success alone is never a media-success verdict.

Main Brain feedback now accepts separate `native_run_id` and `native_event_head_sha` manual inputs while retaining isolated candidate inputs. It authenticates GitHub's event head, then adopts the exact source SHA actually selected by the native resolver, checks out those executed provider bytes and imports only sanitized `*-brain.json`. Its target is `automation/brain-android-tv-emulator-history.json` with `nativeRunId`, `sourceNiakvioSha`, provider digest/fixture and all proof/production flags false. The six provider/fixture runs and five distinct Zone-Streaming follow-up works are retained, 10 observed works total. A missing result remains missing until the ledger actually contains that matching row. This is diagnostic provenance, not native playback or catalog authority.

Native HLS **player readiness**, source media response and **independently proven work identity** are separate layers. `engine_v2/scripts/diagnose-native-reader.mjs` recognizes an exact official player READY + decoded-format and matching HLS media-child receipt even when signed URLs rotate across Node and Android sessions. `scripts/augment_sanitized_native_reader_receipt.py` can apply this *same generic rule* to downloaded old official logs, without making network/media requests, accepting only canonical NuvioTV event prefix, matching provider/fixture/lane/stream index, one healthy production player and one HLS child, and no contradictory independent transport. The Brain ingester stores `nativeReaderStage=hls_ready_identity_unverified` for Neko-Sama and Purstream. It does **not** prove requested title, season/episode, moving scene identity, player audio/subtitle UI, quality badge or permission to promote FULL/PARTIAL. An independent 403, empty extractor, timeout, malformed topology or fake log cannot obtain this flag. Strict negative tests execute in Native Evidence Preflight; independent source-pinned old/new NiakVIO-TestBench #48244117882 succeeded.

Learning persistence goes through the existing `native-reader-learning-sync.yml`, maintaining a single writer `brain-learning/proposals` branch with diagnostic-only `nativeReaderRepairMemory.readerLearningFailures` and `readerBacklog`, not provider production mutation. The branch's `engine_v2/learning/latest.json` grew to approximately 23MiB: GitHub's Contents API may return `encoding=none` for valid files larger than 1MiB. `recover_native_reader_learning_sync.py` resolves that file's **immutable Git blob SHA** with bounded size + exact SHA verification rather than treating a large valid memory as absent. Import must be observed in the branch's `readerLearningFailures.importedRunIds` before the controller marks an exact native run processed. This is the current scalable source of negative-learning continuity; arbitrary stale provider symptoms are never sufficient mutation authority.

Census `mediaResponseTier` remains independent: 5 media FULL + 8 media PARTIAL from last canonical source Census, versus 3/6 official native READY on selected works, 1 reader timeout and 2 zero extraction cases. No new exact-content-plus-decoded-media/audio certification is derived from these partial facts. The four manifests, no-anime product variants, provider JS and generated ProviderBase are untouched by this control-plane correction.

## 2026-12-09 — Official native diagnosis → Brain provenance: event HEAD is not executed provider bytes

An explicit official Android TV `workflow_dispatch` can select an immutable `inputs.source_sha` while GitHub records the newer workflow-definition branch revision as `run.head_sha`. This was already handled by `native-source-identity-replay.yml` for *child coordination*; critically, `brain-android-tv-emulator-feedback.yml` had a separate **unsafe downstream join** that checked out `tested-source` and passed `NATIVE_SOURCE_SHA` to `ingest_brain_android_tv_emulator.py` from that mutable event head. Six actual TV children demonstrated the mismatch across two selected source revisions and three distinct media lanes.

The corrected chain is: native child run/event verification → successful resolver log `FIELD_NATIVE_TARGET_SOURCE_ATTESTATION` → one matching official TV matrix provider/fixture → successful `Checkout exact Niakvio generation` → `scripts/resolve_native_reader_execution_source.py` resolves immutable executed source → `tested-source` checkout at that exact SHA → downstream Brain history and causal router use the same executed SHA. The helper uses `read_resolve_job_log` to follow allowlisted HTTPS redirect without forwarding credentials, rejects ambiguous/mismatched witnesses, and refuses candidate source reattribution when candidate source disagrees with event HEAD. Ordinary unpinned runs retain the existing head semantics. A matching checkout only establishes *source provenance*, never provider media identity or decoded frame/audio proof.

The causal regression is in `tests/native_reader_execution_source_test.py` and the real preflight `brain-native-evidence-preflight.yml` ([#48241402586](https://github.com/niakw/NiakVIO/actions/runs/48241402586) PASS). Independent old/new source-pinned NiakVIO-TestBench ([#48241627310](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48241627310) PASS) covers six real child work/source selections and 36 poisoning/invalidity countertests. `native-reader-learning-sync.yml` remains a separate memory writer; `automation/brain-android-tv-emulator-history.json` and Brain experiment state remain diagnostic and cannot promote `FULL OK`, `PARTIAL OK` or activate a provider without their independent media-response/proof contracts. No production manifest or provider JS is changed by this attribution repair.

## 2026-12-09 — Source-pinned child workflow is not its dispatch event HEAD

GitHub `workflow_dispatch` accepts a branch for its workflow-definition ref. Even when `source_sha` is an immutable NiakVIO commit passed as input, the child `run.head_sha` is the mutable branch HEAD at dispatch. The official `native-corpus-device-targeted.yml` resolves `inputs.source_sha` and materializes `matrix.sourceSha` in the Android TV job. Thus `head_sha==source_sha` is a false invariant after concurrent main commits. The exact-source proof is now an independently emitted, sanitized **resolver log witness**, checked with child workflow identity/event, successful selection step, exactly one provider/fixture TV job and exact source checkout; a success verdict additionally requires the real emulator step. A missing/mismatched witness fails closed even when a child workflow is green. Resolve logs are fetched through a strict HTTPS GitHub/Azure redirect policy without forwarding the token. This is only orchestration correctness; provider identity, decoded moving frames, audio/variants and publication authority are separate gates.

## 2026-12-09 — Bounded complete source-positive replay without repeated fixture probes

Use the explicit, exact-source proof request for two **non-overlapping** cohorts while actual official NuvioTV runs are queued: first five representative provider/lane tuples and next six retained positive media lanes. Source #48230449302 has eight manifest-active providers with eleven identity-pending movie/TV/anime lanes. The first run tests Nakios/Movie, Movix-FR/Movie, Zone-Streaming/TV, Neko-Sama/Anime and Papadustream/TV. A second 6-task run covers French-Manga/Anime, Kurage/Anime (direct MP4), Purstream/Movie+TV and Papadustream/Anime+Movie, at most two emulator jobs concurrently under the existing source-native workflow queue. `tests/source_pinned_native_identity_replay_test.py` asserts full eleven-lane coverage, no duplication, exact source fixture and independent TMDB metadata, and countertests tampering. Neither cohort is native certification until actual official-client reader, identity, terminal segments, frames and audio evidence validate each exact work. The native source-provenance workflow is a diagnostic scheduling owner, not a provider mutation or publication owner.

## 2026-12-09 — HLS-only native identity join was a false negative for direct video

Official NuvioTV can decode HLS or a progressive MP4/WebM; the old `gate_native_identity_playback_join.cjs` assumed all valid transport is HLS (`kind=hls`, `extm3u=true`) even after direct MP4 playback and title/episode identity. The corrected owner is the **Core/harness transport join**, not the provider. Accept `kind=direct` only with independent MIME `video/*` / `application/octet-stream` / `application/mp4`, exact stream correlation, identity provenance and a healthy actual native player; a bare HTTP 200/206, false MIME or missing source identity never passes. Separate verified HLS/direct joined counters; downstream real native temporal/content/audio certification remains independently mandatory. Synthetic tests validate both acceptance paths and fail-closed counterexamples; existing manifests and provider assets unchanged.

## 2026-12-09 — GitHub Actions startup_failure in new reusable native orchestrator

The first two source-pinned workflow runs **never created jobs** (`startup_failure`) even though the reusable workflow file was registered as active. This is a workflow graph/admission failure, **not** negative provider evidence. The coordinator now calls the *unchanged official targeted native workflow entry point* by GitHub REST `workflow_dispatch` with `return_run_details=true` (2026-03-10 API). The independent source-worklist compiler and exact-provider/fixture verification remain unchanged; each matrix slot starts one official native run, verifies returned run ID + exact source commit + `workflow_dispatch` event, polls until its real terminal conclusion, and only then releases a slot. `max-parallel: 2` now bounds actual concurrent native child workflows. A failed child remains failed, not reclassified as a provider repair. Production manifests and provider JS remain untouched.

## 2026-12-09 — Exact source-positive film/episode now drives independent official TV replay

The full source Census #48230449302 returned media on 8 manifest-enabled providers / 11 semantic lanes, but targeted Android TV normally rotated to *other* titles when `target_fixture` was empty. These non-matching works cannot confirm or refute the actual source-positive film/episode: a native zero on Nakios for other films should not be misclassified as the failure of its positive movie.

`scripts/compile_source_pinned_native_identity_replay.py` creates a **non-authoritative** exact (provider, lane, work) native worklist from the current status+source Census positive samples and the Brain's `identityProofFamilies`. It validates source run, observed stream, title, TMDB ID, media type, year, exact season/episode, and the canonical fixture; raw historical regression fixtures lacking slugs resolve only with a unique canonical identity. Missing metadata, stale source run, wrong content, disabled providers, zero results or ambiguous fixture identities fail closed.

The orchestration `.github/workflows/native-source-identity-replay.yml` invokes official NuvioTV via the existing `native-corpus-device-targeted.yml` reusable workflow for five *source-pinned* representative works, **at most two native cohorts concurrently** (Nakios movie / Movix-FR movie / Zone-Streaming TV / Neko-Sama anime / Papadustream TV). The reusable native workflow honors explicit source-pinned provider/fixture inputs even when the caller has a GitHub `push` event, and its concurrency key is separated by provider+fixture to avoid cancelling sibling native replays. Historical broad TV triggers, runtime manifests, client production playback gates, media identity and audio tests remain unchanged. The output worklist grants **no** identity/native proof, provider mutation or publication authority. A source-positive HLS URL is never itself functional certification.

`tests/source_pinned_native_identity_replay_test.py` exercises the **real persisted Census** plus source/status tampering, no-slug fixture resolution and isolated CLI production; it remains fail-closed when the original run is superseded. No provider JS, ProviderBase or four manifest files were modified.

## 2026-12-09 — Prevent concurrent producer oscillation between lifecycle and cultural archive policy

The `provider-v3-materialization.json.lifecycleReconciledArchivedProviders` field is **cumulative terminal archive provenance**. `manage_provider_lifecycle.reconcile_materialization_report` must **union** its prior list with newly removed rows, not overwrite it with only `removed`. Meanwhile `reconcile_excluded_provider_scope` keeps `automation/provider-disabled-lifecycle.json.updatedAt` monotonic: a historical product exclusion dated 2026-12-02 cannot roll a later Lifecycle state backward. The prior opposing writes generated alternating bot commits on `main` despite identical active provider hashes and disrupted long-running source-pinned Census persistence. `tests/provider_lifecycle_exclusion_fixed_point_test.py` executes the real lifecycle materialization reconciliation twice on a temporary copy of the active production ledger and checks idempotence, cumulative retired identities and monotonically valid dates. Both policy and lifecycle workflows run this gate; no relaxation of the full Census SHA/proof lease.

## 2026-12-09 — Fresh per-lane Brain triage and separate native identity proof family tasks

A fresh source-Census media response is an execution frontier, not a decoded playback guarantee. In `build_provider_repair_batch_plan.py`, use exact-run `testedThisRun` and explicit `latestLaneVerdicts` intersected with projected `mediaPositiveLanes` and `identityPendingLanes` to derive protected lanes. An active provider with a positive movie but failed TV cannot be grouped with entirely zero-media siblings for blanket repair: `mixed-lane-learning` is Brain-owned and **must not mutate production**. Source candidate rematerialization and environment-owned transport retain precedence. Each group carries positive/missing/identity-pending lanes, not a global binary "working/broken" simplification.

Independent `identityProofFamilies` in the same source-pinned batch plan aggregate current-run **active** source responses without independent identity, including those whose `brainCheckRequired=false`. Group by media lane, proof mode and runtime family: movies need independent provider-owned title/year plus complete native measured duration at approved tolerance; episodes need independent title and exact season/episode, where duration alone is insufficient. Every family is diagnostic-only, native-decoder proof remains separately mandatory, and neither grouping nor publisher can confer repair/proof authority. The markdown label `Strict Repair identity-proof source freshness` refers only to the strict status axis, not the functional media-response tiers.

## 2026-12-09 — Native proof-debt persistence contract: no cross-wave visual evidence loss

The official TV visual analysis feeds `FIELD_NATIVE_VISUAL_CROSS_CAPTURE` into `engine_v2/scripts/diagnose-native-reader.mjs`, which creates the sanitized visual receipt `nativeVisualCrossCaptureDiagnostics` and the nonmutating `nativeProofDebtTasks.crossCaptureVisualState`. The **durable owner** is `scripts/ingest_brain_android_tv_emulator.py::sanitize_native_proof_debt`: it preserves a bounded cross-capture fact only when joined to exactly one same-source official native visual receipt with identical provider/fixture/state, real bounded metrics and explicit **false** source-identity, native playback, provider mutation and publication authorities. Unknown or forged receipts degrade the visual fact to `not_observed`, preserving independent `stream_identity_unverified` tasks. Duplicate/conflicting markers never become a chosen "best" stream and a visual state is never a decoded media certification.

The `merge(...)` Brain memory path retains this evidence in the next wave, avoiding repeated attempts on the same initial black frame. The real source-pinned official NuvioTV artifact-to-visual-to-Brain-to-Python replay [#48206368643](https://github.com/niakw/NiakVIO/actions/runs/48206368643) passed with `cross_scene_persistable=true`, `next=source_episode_identity_coordinate`, `provider_repair_authority=false`. Until independent correct film/episode proof and terminal decode/audio are observed, **0 new provider repairs and 0 new full native playback certification** remain the honest acceptance result. No production provider asset or manifest changed.

## 2026-12-09 — Official TV evidence frontier: media source, frame visibility and identity debt

A native provider suite must not report a single "0" when its scoped fixture logs include positive provider media, official player terminal events, full media duration, in-player scene witnesses or independent identity conflicts. The source-owned native evidence is multi-axis:

1. **Provider delivery:** `playable` Node probe and exact materialized provider JS are transport/frontend candidates, not a decoded stream. A current or historical source-attested positive fixture can be scheduled first, but no older URL/proof/status is imported.
2. **Official player terminal:** real NuvioTV `FIELD_NATIVE_PLAYER`, in-player Media3 duration/video format, HLS roots/segments and reader diagnostics; a ready/200 event is not content identity. Independent network probes may encounter transient signed URL/403 divergence even if the official client rendered frames; preserve conflict as `unresolved_media`, do not infer provider fault or healthy.
3. **Visual progression:** exact source/fixture-scoped app-private PixelCopy and official in-player live screenshots. A black first PixelCopy frame followed by a visible video frame is `transition_into_visible_scene_unverified`; if the official live and surface images are both independently visible and differ at normalized bounded pixel grid points, retain `cross_capture_visible_change_candidate`, `changedFraction` and `meanDelta`. This remains **diagnostic only**: overlays, image differences and visual franchise appearance do NOT independently certify decoding continuity, audio or exact season/episode. Never persist pixels, URLs, cookies or headers in Brain outputs.
4. **Source content identity:** independently provider-owned original TMDB route or source title/season/episode coordinate, or movie title plus complete duration reference where safe; signed Node/native URL digests may differ. Unknown source identity must stay `stream_identity_unverified`, and the Brain should request `source_episode_identity_coordinate` instead of generating extractor patches because a stream already exists.

`scripts/native_tv_visual_probe.py` emits source-scoped `FIELD_NATIVE_VISUAL_CROSS_CAPTURE` after two separate trusted in-player frame receipts; `engine_v2/scripts/diagnose-native-reader.mjs` validates and de-duplicates the marker; `engine_v2/src/native-proof-debt.mjs` attaches `crossCaptureVisualState` to a non-mutating identity/proof debt. A real official NuvioTV French-Manga old-red/new-green replay [#48205066300](https://github.com/niakw/NiakVIO/actions/runs/48205066300) demonstrated the missing extra visual fact (`changed_fraction=0.9236`), and the real source-log-to-Brain replay [#48205658907](https://github.com/niakw/NiakVIO/actions/runs/48205658907) confirmed `next_tool=source_episode_identity_coordinate` and `provider_mutation_allowed=false`; neither run promotes native media to functional certified.

**Canonical fixture scheduling / history owner:** `scripts/select_native_target_fixtures.py` prioritizes exact-current Retest positive works, prior source-pinned Retest positive WORKS, strictly validated archived Retest positive WORKS, then independent rotating canonical fixtures; all returned work names must resolve by unique official canonical TMDB/lane/S/E identity. The archived ledger `automation/provider-retest-brain-evidence-history.json` is read-only diagnostics and can never authorize activation, media identity, provider code edits or publication. This specifically retrieves Nakios's `colony-2021` (The Colony, TMDB 760873) from a past source-attested positive retest and retains mandatory independent movie/TV witnesses; proven by actual seven-provider audit [#48205871858](https://github.com/niakw/NiakVIO/actions/runs/48205871858). Never infer "current playable" from historical source fixtures. The current media-positive cohort remains an ongoing native source-pinned replay, not an accepted set of new provider repairs.

## 2026-12-09 — Census persistence lease on display-only main changes

A full source Census no longer silently completes green without publication when its projection bot advances `main`. The new `scripts/validate_census_concurrent_publication.py` accepts only ancestry-preserving descendants with changes to Census Markdown, allowed media-display JSON fields or docs and **exactly equal canonical Census diagnostics/repair queues/source identity**. The original source SHA remains in evidence, while remote main is merely the publication parent. Any provider/runtime/script drift or current diagnosis change makes the persistence step fail with `published=false`, retaining a raw artifact but never claiming current certification. The test `tests/current_bytes_census_projection_lease_test.py` runs real Git commits for display-only and negative cases.

## 2026-12-09 — Distinguish repaired-provider diagnosis from media-response Census in UI

The primary status line of `render_provider_census_status_from_state.py` reports manifest-enabled **observed media-response** `FULL OK` / `PARTIAL OK` together with source-census-tested vs carried counts. Below it, the old complete `status` vocabulary is now explicitly titled *Repair diagnostic statuses*. This ordering prevents a zero strict-PARTIAL number from obscuring mixed-media and identity-pending providers. The tier is display-only, not a proof of native decoding, not an activation rule, and it does not change `brainQueue` or `repairQueue`.

Lifecycle proof authority is stricter: `reactivate_disabled_from_current_census.census_inputs` accepts only numeric run IDs with matching published full raw source and SHA. A decorated overlay (e.g. `-post-repair-candidate`) is an unpublishable full source for automatic lifecycle and must raise `CensusEvidenceNotPublished`; unattended wrong-content disable defers with zero mutations, while explicitly requested proofs fail. Missing/bad SHA remains a hard eligibility error. Negative tests exercise the production decorated-run condition.

## 2026-12-09 — Census source-media availability tiers vs. causal Repair statuses

The Census has two independent axes: the existing strict `status` is a *Repair diagnosis/publication* input, while `mediaResponseTier` is a *last-observed source media response* display. A retained explicit `playable_unverified` terminal response on at least one declared lane yields media-response **PARTIAL OK** even when independent title/S/E identity is pending or another lane failed. A FULL OK media-response tier still needs the strict FULL OK state and verified declared lanes. A disabled provider stays DISABLED; zero media is NO MEDIA OBSERVED. Neither tier implies current bytes, correct episode, decoded playback, activation or a successful Brain repair. The current-run/carried split remains mandatory.

`scripts/render_provider_census_status.py` owns the shared classifier and summary; `scripts/project_provider_census_media_status.py` projects it without modifying `status`, queues, manifests or `currentVerifiedLanes`; the state Markdown renders both axes. Tests cover identity pending, mixed-lane failure, carried evidence, disabled exclusions and manifest membership. Historical Census source state 48199218877-post-repair-candidate has 5 strict FULL OK and 7 other manifest-enabled last-observed media-positive providers, hence 5 FULL OK / 7 PARTIAL OK in the **media-response** display only; 1/12 is tested in the source Census run, 11/12 carried. The native NuvioTV scene observations remain separate and do not turn these 12 into certified playback.

## 2026-12-09 — Provider status separates media response, source identity and native playback

The canonical Census status is an aggregate *source-level* failure/preservation signal, not the sole indicator that a provider returns terminal media. A mixed provider (e.g. Nakios with movie media and an unproven TV lane) may retain a global repairable status while carrying a positive lane. The status projection persists `mediaPositiveLanes` and `identityPendingLanes` on each provider, plus a separate `mediaEvidence` summary and `mediaIdentityPendingQueue`. These fields are derived exclusively from declared canonical lane verdicts (`OK`, `playable_verified`, `playable_unverified`), cannot create verified/decoded authority and do not alter `repairQueue` or `currentVerifiedLanes`.

An exact case-insensitive ID union of **enabled rows in the four production manifests** controls product-enabled media counts. `FULL OK`/ `PARTIAL OK` indicate retained source-level media response plus source-identity match under the Node/network probe, **not video decoded by official NuvioTV**. `PROOF REFRESH REQUIRED` means media response exists without authoritative identity/native proof and should be routed to proof collection rather than re-generating extractor code. A full native certification requires an identity-safe requested title/season/episode, terminal playlist/segment and moving decoded video/audio in the official client. Stored positives tagged `testedThisRun=false` remain last-observed, never current-source proof. The status-only projection may edit only `automation/provider-census-status.json` and `PROVIDER_CENSUS_STATUS.md`, guarding all other bytes and preserving Census source identity. An independent source-pinned old-red/new-green replay proves mixed-lane retention without status promotion (TestBench #48200154368).

## 2026-12-02 — Native client-network causal deferral is now an executable Learning gate

In `scripts/run_brain_learning_queue.py`, an **attested current-byte** `nativeRuntimeContextCausalFrontier` entry (see `scripts/brain_oracles/native_runtime_context.py`) is checked in the actual per-provider Learning loop **before** any provider route refresh, Lab executor or profile mutation. The pure `defer_attested_native_network_context()` validates client-owned semantics, leaves `attemptCount` unchanged, returns `attempts=[]` / `providerMutationAttempted=false` / `resolved=false` and persists the provider under the distinct `clientRuntimeNetworkDeferredProviders` counter, never as a successful provider. The next tool/action remains a same-host official NuvioTV OkHttp/DNS/TLS request replay, with no inference about the failed destination from global `PluginRuntime` log events. Evidence cannot defer a sibling unless that sibling itself passes the source-SHA/digest/fixture/client-attestation gate. Test `tests/brain_native_runtime_context_test.py` and targeted native evidence preflight `46856764884` succeeded. The real Android TV media player still needs successful source-pinned decoding, picture/identity validation and non-regression for a new FULL OK.

## 2026-12-02 — Exact Node TMDB-bootstrap differential and native transport ownership (Brain-first)

The published provider/manifest remains unchanged. The verified chain on **Purstream / Interstellar TMDB 157336** is (a) canonical search + resolver API HTTP 200 returning the expected JSON identity and one direct-media field (`46854164088`), (b) identical provider JS and fixture run by the Node sidecar with TMDB secrets → 1 stream, without secrets → 0 streams (`46855167416` on `c282809bc`), (c) official NuvioTV on the same JS bytes and same work, despite `FIELD_NATIVE_TV_TMDB_CAPABILITY state=configured`, selected QuickJS route returns 0 and independent native ledger records `connection_error` (`46806425064`). This evidence isolates a **previous comparator harness zero** and a **different, still unresolved native client/network zero**. Do not equate TMDB configuration with successful on-device metadata hydration, do not infer the failing hostname from unattributed runtime errors, and do not claim decoded playback or the correct film from an API URL.

Architecture: `.github/workflows/brain-exact-tmdb-runtime-differential.yml` runs a bounded, independently source-pinned Node comparison without requiring Maven; `scripts/classify_provider_metadata_dependency.py` rejects different JS SHA/provider/fixture or any unsafe proof flags and stores only counts and hashes. The corresponding non-authoritative permanent record `automation/brain-runtime-context-evidence.json` is read by `scripts/brain_oracles/native_runtime_context.py`, which verifies that the **current active provider bytes** match the original digest and that the separate official-TV Brain ledger independently proves an app-selected extraction zero plus native `connection_error` on the same fixture. `scripts/run_brain_learning_queue.py` exposes this source-pinned causal frontier with `targetLayer=client_runtime_or_network` and an explicit `providerMutationEligible=false` policy; it does not change production manifests, Android client, ProviderBase, publication gates or validation authority. `tests/brain_native_runtime_context_test.py` covers poisoning/superseded bytes and `BRAIN - Native Evidence Preflight` `46856168119` succeeded.

Runtime infrastructure blockers are tracked separately: the earlier API differential `46854558602` stopped at Maven Central HTTP 429 before Node, while WAF residential run `46803880061` could not attest the selected exit node because it was offline; zero residential content proof was obtained. No alternative proxy / spoofed media evidence may be silently substituted. Current user-visible **FULL OK historical 5/99, new repairs 0**.

## 2026-12-02 — First-party native-zero diagnostic to pinned external Brain; no false provider repair

The validated causal chain is official TV PluginManager selected route -> source-pinned QuickJS call/zero -> transient sanitized global PluginRuntime fetch error category -> strict same-route diagnostic in engine_v2/scripts/diagnose-native-reader.mjs -> source-digest-bound canonical automation/brain-android-tv-emulator-history.json -> allowlisted niakvio_brain_llm adapter and routed client transport strategy. Global transport logs cannot establish provider ownership; both the NiakVIO Core diagnosis and external Brain emit zero provider mutation and zero playback/publication authority for these ambiguous failures.

Original five-provider source-pinned archive replay 46804616369 SUCCESS measured 36 native zero executions and 11 narrowly qualified unresolved-transport cases (Purstream 4, Mugiwarastream 2, French-Manga 2, Kurage 2, Neko-Sama 1). The external Brain 96c2196ee295a6ef2f74e4e1a001f9d3d298a4d3 is paired atomically with the NiakVIO validated pin and gitlink and passed its CI/security/CodeQL; production integration run 46805802246 SUCCESS on exact active Purstream JS and historical official client run 46796598068 demonstrated real request routing to discriminate_official_tv_fetch_transport_without_provider_mutation. It proves causal decision performance, NOT functional media playback.

The independent Anime-Sama source witness gate remains red because only an old exact-parent source probe is recorded (prior provider digest 478cbf..., active current filename version 3c5d2f9a...). Do not weaken the source-hash/manifest/fixture gate. Current source evidence must be separately recovered.

Native e.message diagnostic classification improved in 4ecb78f with regex-only DNS/TLS/connection/deadline enums; CI 46806050506 SUCCESS. The single native diagnostic trial requested source fixture health-movie-157336 and was rejected before emulator by run 46806168486 because it is not in the native client fixture registry. The proper native registry fixture interstellar refers to the same TMDB 157336 and lists PURSTREAM; requestVersion 62 launched a corrected official TV replay from main bcc96b88. All official Nuvio app runtime, DNS, HTTP and TLS policies remain unchanged; no WAF bypass, no arbitrary provider JS patches or manifest edits. Genuine terminal decoded correct media and language proof is still required.
## 2026-12-02 — Fail-closed promotion of unattributed native runtime errors into Brain memory

The native evidence chain is now `PluginRuntime global logcat` → `scripts/sanitize_native_plugin_console.py` (bounded enum-only, never raw URL/error) → `engine_v2/scripts/diagnose-native-reader.mjs` (only zero-native fixtures, client-runtime-unattributed) → `scripts/ingest_brain_android_tv_emulator.py` (exact fixture, single declared semantic lane, independently observed `nativeExtractionZeroObserved=true`, all publication/playback/mutation flags false) → `automation/brain-android-tv-emulator-history.json`. The current ledger schema retains three separate bounded diagnostic arrays: `nativeRuntimeUnattributedPhases`, `nativeRuntimeUnattributedCategories` and `nativeRuntimeUnattributedHttpClasses`. Previous history is re-sanitized through the same fixed allowlists to prevent stale or injected URLs/secret tokens and to prevent a global client exception from being treated as an owned provider failure. A source-pinned, current-byte official player/correct-content proof remains mandatory for certification. Synthetic source-contract and poisoning tests: `tests/brain_android_tv_emulator_ingest_test.py`; preflight `46797488131` on `b20cfc35` passed. No provider/ProviderBase/manifest changes or newly certified FULL OK.

## 2026-12-02 — Native proof cohorts are source-SHA isolated; historical QuickJS errors flow into canonical Brain memory

The targeted official NuvioTV workflow `.github/workflows/native-corpus-device-targeted.yml` now keys concurrency by `inputs.source_sha || github.sha` and device, rather than only mutable branch reference. This prevents a newer **read-only, exact-provider source-pinned** diagnostic suite from cancelling an older in-flight suite; each source/device cohort remains bounded and isolated. It does not grant playback evidence or authorize production publication.

The standard workflow `.github/workflows/brain-native-zero-family-replay.yml` independently validates the original official native run's repo/branch/workflow/SHA, fetches **only completed-run artifacts**, reconstructs same-provider/fixture QuickJS result type exclusively from its preceding observed call, and persists the redacted exact-source facts via `scripts/ingest_brain_android_tv_emulator.py`. Ingestion rechecks enabled canonical provider JS digests from an immutable checkout of the original source SHA and recomputes the ledger against current origin/main on bounded push retries. The successful durable run `46796869171` committed `e33db18d`: 18 rows across French-Manga, Neko-Sama and Kurage from NuvioTV `46790218034`, six of which regain `call,result` provenance. All fields retain zero proof/mutation/publication authority. This is a reusable Brain evidence path, **not** a functional provider fix or FULL OK count increase.

## 2026-12-02 — Native Node/TV causal differential and secure log-to-Brain provenance

- Exact official Android TV run `46790218034` on SHA `30576f26` showed three current-source anime providers with **Node positive / official PluginManager Android TV zero** on the exact same work and provider bytes: French-Manga (2 vs 0), Neko-Sama (1 vs 0), Kurage (1 vs 0). Do **not** attribute this to broken provider JS or publish a fix from a Node result. The five-way `46794440742` diagnostic (SHA `271893f7`) removed injected fixture metadata/synthetic TMDB fallback and limited to one empty settings profile: these three remained 2/1/1 positive in minimal Node; the alleged Node fixture-context cause is falsified for these representatives. A minimal Node worker is still not official Android parity.
- The transient Android `Plugin:<provider>` console logger has a two-event protocol: `Calling getStreams ... type=anime` followed by `getStreams returned: 0 streams` **without a type**. In the previous collector the return was `request_type=unknown`, causing `engine_v2/scripts/diagnose-native-reader.mjs` to discard the zero on its strict app-selected route join. `scripts/sanitize_native_plugin_console.py` now carries **only the observed provider-identified call media type** to the immediately following return/error and resets it thereafter. It never infers movie/episode/title from an arbitrary response, preserves provider isolation, and emits no original message/URL/headers/cookies.
- NuvioTV's official `PluginRuntime` also logs network/JS bridge errors under a **different tag** (not `Plugin:<provider>`). The same transient collector now emits only bounded enums for runtime phase, failure category and HTTP **status class**, with `owner=client_runtime_unattributed` and explicit `provider_mutation_allowed=false`; it never persists signed URLs, raw messages, auth data, private response bodies or stack traces. The native Brain parser admits only these strict values and only uses them as *diagnostic* observations for matching selected zero-native fixtures, **not** as evidence to mutate a provider, relax reader gates or publish. Continuous app logcat remains safely filtered to test-owned structured tags.
- Native Purstream official result on old SHA: 4/5 fixture executions returned production reader READY, HLS root/child and 720p frame-format diagnostics; the native identity sidecar remained `unknown`, no exact-stream join and no verified pixels. The exported post-test movie screenshot was wholly black and TV screenshot showed launcher, **not video**. `FIELD_NATIVE_PLAYER_LIVE_CAPTURE frames=2` happened four times, but export produced **0 in-player PNGs**. The pre-player-bound, bounded PNG collector now polls from `FIELD_NATIVE_PLAYER_BEGIN`, selects only installed or test-owned `FIELD_NATIVE_UI_LAUNCHED` package and validates PNG bytes before counting; reader-content and user-visible frame still require a NEW real native replay.
- Exact preflight `46795412780` on SHA `628f13bf` **SUCCESS** includes `tests/native_player_live_export_test.py`, `tests/native_quickjs_sanitization_test.py`, Node context contract, shell/JS syntax and targeted lab contract. Green preflight is **not** an Android decoding certificate or a provider repair. No provider/ProviderBase/four-manifest bytes are mutated, and all 5 historical FULL OK are carried, none freshly revalidated by these diagnostics.

## 2026-12-02 — Native TV screenshot extraction during active instrumentation

Official NuvioTV's UIAutomator emits `FIELD_NATIVE_PLAYER_LIVE_CAPTURE frames=N` while the real Player Activity is attached. The diagnostic runner must export those app-cache PNGs **before** `:app:connectedFullDebugAndroidTest` ends; relying solely on `adb run-as` after Gradle can lose the test target/cache on teardown. The bounded, provider-targeted `scripts/export_native_player_live_frames.sh` now watches the sanitized marker and copies only validated PNGs using the installed debug instrumentation target, with a second once-only best-effort attempt after Gradle that preserves already-exported images. No app, media URL, cookie, token or raw stack trace is persisted in the new diagnostic logs. The `FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT` count is computed only from files that exist. A stored screenshot remains a visual witness, **not** automatic proof of requested-title identity, decoded frames, correct episode, audio/subtitle or functional FULL OK. `tests/native_player_live_export_test.py` exercises early export, simulated uninstall survival and fail-closed cases with a synthetic ADB stub; real Android TV replay is still required.

## 2026-12-02 — Canonical ProviderBase metadata projection on product-scope retirement

`scripts/reconcile_excluded_provider_scope.py` must derive **all** ProviderBase-store metadata from `scripts/provider_base_store.py:provider_base_store_metadata()`, the same helper used by normal reconstruction and lifecycle. Never set only `provider_count`, `unique_base_count`, `clean_reconstructed` and `reconstruction_required` manually: `initial_reconstruction_scope` is a current mutable cardinality and must follow the exact active Global+VF union (72 after the public-institution retirement); historical initial scope remains separate. Current provider JS and canonical common ProviderBase JS are unchanged. `tests/provider_public_institution_scope_test.py` and the existing clean reconstruction contract must remain green on the same SHA.

## 2026-12-02 — Census source membership authority (full vs partial)

An 8-shard quick-yield run may collect current runtime providers only; rendering must not rehydrate any provider ID that has been removed from the Global/VF current runtime-visible catalogue. The shared `scripts/render_provider_census_status.py` receives the product-current `projection_runtime_visible_provider_ids()` set and filters all historical baseline carries against it. In a source-complete run (`source_ids == current catalogue ids`), final rows must exactly equal those source IDs and all be `testedThisRun=true`; otherwise the entire census rendering fails closed rather than falsely retaining old archived FULL OK. A partial run continues carrying only still-current unprobed providers. Historical evidence remains in history/Brain for diagnosis, but does not confer catalogue membership. It cannot grant functional playback or production publication.

## 2026-12-02 — Native Retest comparable-fixture selection

A Quick/Retest stream-positive lane may guide which exact canonical work NuvioTV probes first **only when current provider asset SHA256, source Retest identity, lane, TMDB id, season and episode agree**. The baseline independently rotated work is still executed next (one positive + one baseline per declared semantic lane). The selection resides in the shared `scripts/select_native_target_fixtures.py` and applies to targeted TV suites with no explicit fixture; it does not change manifests, the four production projections, runtime implementations, playback gates or publication policy. Results from disjoint fixtures are not valid client-parity comparisons. Public institutions excluded by the current policy cannot enter this selection through retained historical Retest artifacts.

## 2026-12-02 — Barrière de périmètre au niveau de la découverte (Brain-first)

La source de vérité `provider-exclusion-policy.json` s'applique désormais avant tout fetch de JS provider dans `scripts/discover_candidates.py`, à l'aide du même validateur que `scripts/add_provider.py`. Les identités nommées, dénominations publiques accentuées, types institutionnels et domaines officiels connus sont hors périmètre, y compris si un manifest externe ou un ancien LKG les déclare. La règle est réexaminée après l'observation statique du domaine, sur les baselines et LKG locaux, puis lors de l'admission finale des candidats Brain. Une demande explicite sur un ID exclu doit échouer avant ouverture du réseau. Les preuves historiques archivées subsistent comme données négatives, jamais comme source de réintégration ou Repair. La politique de lecture, les quatre manifests, les providers légitimes et les contrôles de saison/épisode restent inchangés.

## 2026-12-02 — Exclusion définitive des institutions patrimoniales

Le second mécanisme d'admission inspecte aussi le **nom officiel** : des expressions institutionnelles fortes (cinémathèque, bibliothèque, médiathèque, public/digital library, archives publiques du film), normalisées Unicode NFD pour couvrir les accents, excluent l'organisme même sous un nouvel identifiant ou domaine. Les termes génériques tels que « movie archive » ne sont pas seuls une preuve d'institution publique. Tests positifs/négatifs dans `tests/provider_public_institution_scope_test.py`.

Les bibliothèques publiques, cinémathèques, médiathèques et archives institutionnelles ne font pas partie des providers ciblés de films/séries/anime. provider-exclusion-policy.json est une autorité de périmètre produit explicite, distincte du Brain et des succès HTTP. Le réconciliateur retire les deux identités connues des quatre manifests, du catalogue, des hubs, du registre de langues et des données exécutables; il archive les versions JS et ProviderBase sous provider-old. Le validateur de catalogue et l'onboarding refusent toute réintégration de ces entités, identités ou domaines connus. La mémoire des essais historiques reste un oracle négatif, jamais un prétexte de publication.

## 2026-12-02 — Native result integrity: identity, terminal and visible pixels are separate contracts

Source-pinned official NuvioTV run `46768449197` revealed a common three-layer differential. A player may be READY with decoded dimensions while the **requested movie or episode is not identified**. On two providers, an independently invoked provider-worker returned a different stream URL hash from the stream selected in the official client for the exact same fixture, even though provider JS SHA matched. This is cross-execution nondeterminism, not evidence that the video content matched or differed; the strict sidecar join must remain fail-closed. A separate post-playback HTTP 403 can disagree with actual Media3 READY because the reader ran first, so do not equate transport side-probe failure with a provider runtime failure. `FIELD_NATIVE_PLAYER_LIVE_CAPTURE frames=2` and exported in-player frames `0` are distinct observations; frontend screenshots are diagnostic only and may show the launcher. Store only sanitized SHA/status/facts as in `automation/brain-native-identity-differential-2026-12-02.json`. To certify FULL OK require provider-owned source identity, same-work movie or season/episode, exact active JS, real terminal media/playlist and native decoded/displayed video plus audio/variant checks. Nothing in these findings authorizes disabling those gates or publishing providers.

## 2026-12-02 — Independent identity-unknown → Brain content_identity_gap (sandbox-only)

The current-byte Retest `46768449284` exposes transport-positive media on non-FULL providers with generic source labels and unknown independent content identity. The Brain planner now treats `insufficient_identity_metadata` as unknown, not as a contradictory episode; an explicitly `playable_unverified` fixture with independently positive media opens the `content_identity_gap` diagnosis rather than `healthy`. The historical `source_owned_identity_provenance_replay` prior maps to executable `identity_alias_search_traversal_v1` **only in bounded Learning**. Historical priors cannot mutate/publish providers in production. `PROOF REFRESH REQUIRED` remains non-actionable for automated provider rewrite; only exact source bytes plus actual media identity and native decoded frame can certify. Global, VF and both no-anime manifests remain unchanged.

## Current-parent replay of a learned native HLS receipt-dedupe capability

A successful historical candidate does not become proof for later provider bytes. The
native candidate rematerializer may, however, reuse the generic V31 HLS receipt-dedupe
mechanism as a **candidate-only learned skill** for the same provider when the current
published bytes still exhibit both structural prerequisites: first-wins playback-key
deduplication and the transient HLS-root receipt path. The historical V31 must have
been executed and restored with non-empty extraction, a healthy official-TV reader
and decoded-video telemetry. The target provider artifact and NiakVIO source SHA are
new fingerprint inputs, and a prior attempt for the same target blocks repetition.

Transfer verdicts are stored separately from the original experiment attempts. They
grant no proof, playback, mutation or publication authority. Exact staged bytes,
official-client execution, terminal reader evidence, identity, audio/subtitle facts,
pixels where required, and non-regression remain fresh gates on the new parent.

## Learning causal handoff: explicit subprocess contract

When Learning derives a causal successor from executed evidence, that successor must be
executed before broad exploratory siblings. The queue passes the preferred executor,
its causal failure class and the effective causal failure class as explicit sandbox
arguments. The sandbox validates and converts that bounded contract into planner
context, then strips the private flags before the ordinary Quick/Deep argparse path.
A planner-selected preferred executor (or its explicit negative-memory fallback)
locks the current sandbox attempt against broad profile injection. Environment
variables remain internal planner representation, not the queue-to-child transport
authority. This contract grants no proof, mutation acceptance or publication
authority; terminal media, identity, playback and non-regression gates remain final.

## 2026-11-19 — Archived native TV evidence replay feeds the Brain without an emulator rerun

`.github/workflows/brain-replay-archived-tv-evidence.yml` is an evidence-only, source-pinned bridge for a **completed official TV run**. It validates GitHub run provenance and immutable native source SHA, downloads an archived raw Android log into runner-temporary storage, executes the **current trusted** `engine_v2/scripts/diagnose-native-reader.mjs` (which accepts bounded HTTP reason tokens such as `200 OK`/`403 Forbidden`), verifies a sanitized causal signature, and reuses `scripts/ingest_brain_android_tv_emulator.py` to refresh the exact JS SHA/run/fixture receipt in `automation/brain-android-tv-emulator-history.json`. The Brain-LLM router runs **read-only** against the original source checkout, emits a bounded non-authoritative diagnostic artifact, and persists only sanitized history through the same serial evidence lock as live TV feedback. No raw media URL, headers, tokens or full log are uploaded/committed. Source and client SHAs remain separate.

[Replay 44600919814](https://github.com/niakw/NiakVIO/actions/runs/44600919814) passed on f093177: one archived French-Manga pre-player signed HLS master was fetched with HTTP 200 and then the **identical** URL failed HTTP 403; historical ledger at main commit 3d871b9e contains `sameMediaRootSuccessThenForbidden=true`. The Brain classified the **investigation** as Core-level but ran no LLM and produced no repair. The actual second-fetch owner, native returned media, correct decoded title/episode/audio and production user client remain unverified. This bridge accelerates evidence reuse, **not** stream certification. Preserve Global/VF and both no-anime manifests, automatic ProviderBase materialization and previous JS generations.

## 2026-11-19 — Distinguish targeted Android harness deadlines from official provider runtime failures

The native Android corpus normally keeps a 25-second per-provider timeout for throughput, but this is a **test-owned Future.get wall-clock cutoff**, not the official NuvioTV PluginManager scraper timeout. An emulator may fail at 25s while a later embed fallback finishes network I/O. Example: French-Manga/Jujutsu S01E01 native run 44561795894 selected an enabled provider, fetched TMDB/search/episode APIs (200), saw an initial iframe HTTP 522 after 20s, then an alternate embed 200 and HLS master playlist 200 approximately half a second after the harness reported a 25s timeout. A 200 playlist after cancellation does not by itself prove that a returned stream or decoded video reached the app.

For exactly scoped native Android/TV provider diagnosis the targeted workflow sets NIAKVIO_ANDROID_PROVIDER_TIMEOUT_MS=60000, and prepare_native_corpus_validation.py validates 5000..60000 before generating an instrumented Future.get. All ordinary declared-type corpus runs retain the 25000ms budget. Invalid overrides fail closed; no silent min-clamping, no universal all-provider extension. The selected actual provider remains active in the canonical manifest, no provider JS mutation, and no reader/identity proof is granted from the timeout change.

Required acceptance: source-pinned current official client and provider JS SHA, returned correct media (not a late orphaned HTTP request), actual player video dimensions/decoded frames and selected audio, correct film/S/E and protected stream headers, regression across normal 25s fixture. Diagnostic HLS response timing and a separate HTTP probe do not replace player success. Tests in tests/native_runtime_settlement_contract_test.py. The four production manifests including no-anime variants remain unchanged.

## 2026-11-19 — Three independent provenance axes in native TV and Brain diagnostics

A provider JS SHA256, a NiakVIO commit and the official Nuvio client commit are different source identities. Bind all three alongside the fixture and native run ID when examining a platform-specific network/playback fix. Never infer an old accepted NuvioTV commit contains fixes later merged in official dev, or infer a user-installed TV APK from an emulator checkout.

The native-corpus-device-targeted workflow resolves current official NuvioTV/Mobile/Desktop HEAD and supplies the SHA40 to diagnose-native-reader.mjs using --official-client-sha. That CLI fail-closes malformed hashes and emits only officialClientSha in the sanitized diagnosis. The Android-TV feedback sanitizer preserves the whitelisted hash, or empty for unknown historical data. Brain-LLM adapter receives it independently from sourceNiakvioSha and providerArtifactSha256. A client SHA is diagnostic, NOT playback or mutation authority; no private URLs, headers or tokens are stored.

Regressions are in engine_v2/tests/native-reader-diagnosis.test.mjs, tests/brain_android_tv_emulator_ingest_test.py and the Brain-LLM test_android_tv_emulator_memory.py. Final success still needs actual decoded video dimensions/audio and correct film/episode, not READY-only, one HLS URL, a separate 403 probe or a green harness. The four manifests, including no-anime variants, and production provider bytes are unaffected.

## 2026-11-19 — Native client HEAD freshness, HLS protocol differential and reader-format preservation

A targeted provider's official native test must execute a source-audited **latest official client HEAD**, not only `sources.json.nuvio_client_compatibility.clients.*.accepted_ref`. The accepted_ref identifies a previously accepted contract generation, not immutable truth about the current player. `.github/workflows/native-corpus-device-targeted.yml` first runs `scripts/check_nuvio_client_upstreams.py --paths-only --no-fail` then `scripts/resolve_nuvio_lab_heads.py`; it passes exact resolved current `desktop_sha/mobile_sha/tv_sha` through the matrix to the real cloned client. Unknown/unresolved upstream HEAD is a failure, not an accepted-ref fallback. Semantic/reader changes can be exercised by the version-adaptive harness, but never count as proof without source-pinned player revalidation.

NuvioTV upstream [PR 4672](https://github.com/NuvioMedia/NuvioTV/pull/4672) merged 2026-11-19 and conditionally retries HTTP/2 after a failed HTTP/1.1 403 for streams carrying proxyHeaders. That may address some HLS CDN behavior on TV and is not evidence of French-Manga success until same URL/headers/protocol and actual player decode are observed. An independent HTTP probe after the player may fail with 403 on an expiring token even when the player's own request path differs. Compare **production player request origin and outcomes** with the independent probe; never erase this distinction. UI visibility is a separate path through installed manifest scope, local scraper enabled state, media-type filtering and `StreamRepository`, not explained by the HLS retry.

The native reader enrichment must pass observed `video_width/video_height` fields from redacted `FIELD_NATIVE_PLAYER` through to `readerFailureClass` without fabricating formats. A TV `READY` plus missing/zero dimensions remains `playback_video_format_unverified` (no decoded playback authority); positive bounded dimensions may satisfy the format sub-gate but do not independently prove the correct work/episode or audio. Regression in `tests/native_corpus_suite_summary_test.py` covers both cases. On exact SHA `f805f95e`, CORE 44559240557 passed. Four canonical manifests and provider publication authority are unaffected.

## 2026-11-19 — Android TV primary Brain-driven emulator validation

The existing official NuvioTV Android API31 x86/1080p GitHub Actions emulator is the **primary Brain repair validation target**. On completed native runs, `.github/workflows/brain-android-tv-emulator-feedback.yml` ingests redacted source-pinned observations and checks out Brain-LLM to route them into a next-action artifact, but **does not** run a model or publish a patch by itself. All four manifests (Global, VF, Global no-anime, VF no-anime) remain; Desktop/Mobile/iOS Core/ProviderBase/Bloc compatibility is reused for targeted regression. Full data-flow, failure owner, privacy and decoded playback authority: `docs/BRAIN_ANDROID_TV_PRIMARY_VALIDATION.md`.

## 2026-11-19 — Android TV provider visibility: app eligibility before native proof

A positive provider stream from a direct `PluginManager.executeScraper` call does not imply that Android TV's actual stream UI can list the provider. The official NuvioTV stream repository first builds `PluginManager.enabledScrapers` from the persisted local `enabled` state plus the global plugins switch, then restricts it with `ScraperInfo.supportsType(mediaType)`. `downloadJsScrapers` retains an existing scraper's local `enabled` setting across manifest refreshes. The native harness previously bypassed this selection by invoking an installed scraper directly. It therefore could report a non-representative success where the UI would not select it.

`scripts/augment_native_provider_loading.py` now gates the official TV `executeScraper` call through `enabledScrapers.first().any { it.id == loadedScraper.id && it.supportsType(requestMediaType) }` and emits `FIELD_NATIVE_PROVIDER_APP_SELECTION` for eligible and excluded cases. Excluded providers yield no fabricated media. This is a harness instrumentation correction only; it does **not** alter official NuvioTV installed settings or production JS bytes. Existing native acceptance remains strict and requires actual decoded correct content/audio proof. Test: `tests/native_provider_loading_compat_test.py`. A source-pinned TV emulator rerun on the new harness must confirm generated Kotlin compiles and executes.

The 4 published manifest projections are distinct client installation choices. `manifest.json` and `vf/manifest.json` are authoritative runtime manifests, while `no-anime/manifest.json` and `vf-no-anime/manifest.json` remain intentional subsets for users. A provider absent from a chosen manifest cannot appear in that client merely because it is active in another manifest. Brain's user-report context includes all four currently active scopes but never assumes which manifest a user's device installed. The 2026-11-19 Mac/TV French-Manga and Sadisflix observations live in `automation/USER-PROVIDER-EVIDENCE-LEDGER.md` and `automation/user-client-provider-field-observations.json` as non-authoritative field evidence.

## 2026-11-19 — Learning disabled catalogue preservation without reactivation

Learning `staging/candidates.json` must preserve every canonical identity in `provider_catalog.json`, including disabled Global/VF records, even when the production JS has been archived under `provider-disabled/`. A cancelled or incomplete remote upstream refresh must not erase that local authoritative identity. Conversely, the stage must not reactivate a disabled provider or reuse archived JS as an executable seed.

`scripts/discover_candidates.py` resolves active source paths only under `providers/` and disabled source paths only for `enabled=false` canonical rows under `provider-disabled/`. The latter bytes are **static knowledge only**. Learning assembles a new NiakVIO-owned clean ProviderBase with `metadata.enabled=false`, `catalogue_disabled=true`, `repair_allowed=false`, `publication_allowed=false` and without LKG promotion. Missing or escaped paths abort instead of silently dropping canonical rows. The strict `engine_v2/scripts/validate-stage-against-catalog.mjs` preservation gate remains unchanged. No production manifests are modified. Acceptance requires the isolated reconstruction regression and the real full-catalogue Learning gate, not merely a matching count.

## 2026-11-19 — Retest → mémoire Brain par provider et SHA exact

Le Retest ciblé exécute uniquement les JS déjà publiés ; il conserve un artefact brut séparé, non commité, et exporte un reçu **sans URL de média, cookie, header ni corps réseau** dans `automation/provider-retest-brain-evidence-latest.json`. Le reçu comprend l'identité provider, le SHA-256 des bytes JS actifs, le SHA source/ID du Retest, le type et les coordonnées TMDB minimales du fixture, les compteurs de flux et uniquement des codes d'échec d'identité/durée autorisés. `proofAuthority=false`, `publicationAuthority=false`, `nativePlaybackAuthority=false` sont impératifs. Ce n'est pas une certification de lecture.

`scripts/merge_retest_brain_evidence_history.py` préserve ces diagnostics dans `automation/provider-retest-brain-evidence-history.json` au-delà du dernier provider ciblé, avec déduplication par provider/bundle/run/fixture et limite de dix observations par provider. La mémoire historique **ne peut jamais remplacer le census courant** ni autoriser une promotion. À l'ingestion, Brain-LLM distingue une observation courante liée au même census/JS des négatifs historiques ne concordant qu'avec des bytes JS identiques. Une modification du JS invalide leur réutilisation comme hypothèse exacte.

Pour les cas `playable_unverified` (French-Manga, Sadisflix) il est interdit de prendre l'étiquette Core dérivée de TMDB pour une preuve indépendante de l'identité. Si le HLS ne prouve pas sa durée complète et que les métadonnées sources ne prouvent pas le bon film/épisode, la route doit produire un diagnostic causal (source provider → provenance saison/épisode → Core → lecteur), **pas** un `FULL OK`. Les user-tests TV/Mobile/Desktop peuvent apporter un oracle additionnel, mais ne substituent pas les tests automatiques ni l'autorité du media terminal.

## 2026-11-19 — Autorité de preuve des sorties réseau résidentielles

Les Labs WAF et clients natifs exigent une attestation de route fail-closed : adresse IPv4 **globale** observée avant connexion Tailnet, sélection d'un exit Tailscale actif et adresse IPv4 globale différente après sélection. Une adresse privée, CGNAT, boucle locale ou de documentation n'est pas une preuve de sortie Internet publique. Le contrôle de transport ne prouve ni que le provider renvoie des flux, ni que le client les décode ou les lit.

Le diagnostic d'échec de l'attestation classe séparément les endpoints bornés (DNS, connexion, HTTP, TLS, certificat, timeout, résultat non-public) et ne publie ni adresse IP, ni réponse brute, ni identité du nœud résidentiel. L'échec d'attestation empêche le label résidentiel et toute qualification native correspondante ; il constitue un **blocage environnement/harness**, jamais une panne provider. Les changements de ce contrat sont implémentés dans `scripts/verify_waf_exit_route.py` et testés dans `tests/waf_exit_route_attestation_test.py`. Un run CI et une lecture native réels restent nécessaires après chaque modification.

## Oracle reverse-engineering shared renderer — 2026-11-10

The shared `anime_catalogue_runtime_common.py` renderer previously coerced
`season=0` to 1 and selected the first season/episode when exact provider
records were absent. The Brain learned from a *test-only* fixed-provider oracle
and the historical version `f43011bb`. The shared renderer now requires
well-formed explicit coordinates, selects exact provider detail records, and
tries a second structured search route after HTTP 200 with empty results.
`tests/brain_oracles/animevost_fr/test_reverse_chain.py` checks old/current/
reference semantics and `test_compiler_episode_bindings.py` checks the
accepted-program compiler. GitHub [Oracle #42738431259](https://github.com/niakw/NiakVIO/actions/runs/42738431259)
proved these **offline** properties. It did not prove an upstream playable media
response, independently correct subtitles or a Brain-generated autonomous repair.
See `MEMORY.md` for the terminal proof backlog and publication SHA status.

## 2026-11-17 — Positive production freshness is not negative lifecycle proof

A new content-addressed Core/ProviderBase generation invalidates the previous
`FULL OK` evidence until the *same published bytes* pass fresh exact-lane
playback and content identity checks. That is a **production proof debt**, not
proof that the provider or source stopped functioning. The production freshness
gate still rejects unverified bytes and prohibits a false `FULL OK` promotion.

The authority arbiter must keep the independently classified action
(`KEEP_BACKEND`, `REDISCOVER_SEARCH`, etc.) when a positive exact-byte
proof is absent, attach explicit `productionFreshnessAuthorized=false`, and
never synthesize `DISABLE_ARCHITECTURE_NONFUNCTIONAL` from absence alone.
Negative authority requires separate reliable evidence: an explicit manual or
operator shutdown, validated source withdrawal, or corroborated execution/domain
failure with the appropriate residential/MacBridge/native network oracle.

Historical automatic `auto_off_current_architecture_nonfunctional` and
`auto_off_current_architecture_regression` states remain **disabled, not
promoted**, but their seven-day purge deadline alone must not move the
reversible bytes into `provider-old/` while their independent negative
evidence is unresolved. Other proven/explicit lifecycle reasons retain
ordinary seven-day archival. Recovery requires provider-local, same-byte,
terminal playback + correct content identity and independent client proof,
followed by a canonical Global+France fixed-point release transaction.

This policy protects against a 75-to-9 active-union collapse observed in
manifest `5.21.152`; it does not claim the disabled cohort has been
recovered or that the five Native Labs passed. The canonical executable
owners are `classify_provider_authority.py`,
`provider_production_freshness.py`, `manage_provider_lifecycle.py`, and
their authority/lifecycle regression tests.

# Architecture NiakVIO — Provider v3

> [!IMPORTANT]
> **Source de vérité technique humaine.** Les états de run, branches temporaires et métriques de disponibilité ne sont pas des invariants d’architecture et ne doivent pas être figés ici.

## 🧭 Lecture rapide

| Couche | Autorité |
| --- | --- |
| **Provider Object** | identité, capacité canonique, DATA, routes/protocole, stratégie, preuves et provenance |
| **NiakVIO** | reconnaissance, composition, vérification, Learning et publication |
| **Clients Nuvio officiels** | surfaces d’exécution et de preuve par plateforme |
| **Publication** | bytes Provider v3 acceptés + projections + versions/hashes synchronisés |
| **Preuve native** | 5 Labs indépendants : TV Android, Mobile Android, Mobile iOS, macOS, Windows |

**Architecture des familles :** [briques communes / runtime personnel / replay familial](PROVIDER_FAMILY_ARCHITECTURE.md)

**Navigation :** [modèle](#1-modèle) · [source de vérité](#2-source-de-vérité-provider-v3) · [routes](#4-routes-et-protocoles) · [types média](#5-type-canonique--transport-nuvio) · [runtime](#6-contrat-runtime) · [CORE](#8-core--verify--publish) · [Learning](#9-learning) · [Domain Refresh](#10-domain-refresh) · [Native Labs](#11-cinq-native-labs) · [sécurité](#13-sécurité) · [invariants](#15-invariants-non-négociables) · [Brain Repair](BRAIN_REPAIR_ARCHITECTURE.md)

---

## 1. Modèle

NiakVIO sépare trois responsabilités :

- **Provider Object** : identité, capacité canonique, DATA, routes/protocole, stratégie, preuves et provenance ;
- **NiakVIO** : reconnaissance, composition, vérification, Learning et publication ;
- **clients Nuvio officiels** : surfaces d’exécution et de preuve par plateforme.

Le scope exécutable courant est dérivé de `scripts/current_provider_scope.py` et des manifests/catalogues publiés ; il ne doit pas être figé par un nombre dans l'architecture. Les providers hors scope courant restent archivés sous `provider-old/`. Un zéro flux, une route inconnue ou un stream cassé ne suffit jamais à déclarer un provider mort.

## 2. Source de vérité Provider v3

Un bundle publié est reconstruit depuis :

1. ProviderBase v3 propre ;
2. DATA structurée appartenant au provider ;
3. Bloc `PROVIDER.*` ;
4. Bloc `CORE.*` ;
5. minimizer NiakVIO conservateur avant hash.

Sources principales :

- `provider_catalog.json` ;
- `provider-bases/` ;
- `provider-overrides.json` ;
- `provider-type-policy.json` comme contrainte sémantique humaine **sparse et validation-only** pour des identités déjà présentes dans le catalogue courant ; il ne possède ni scope, ni activation, ni alias de transport, ni publication ;
- `automation/provider-v3-static-knowledge.json` ;
- `scripts/provider_patches/**` ;
- `scripts/provider_v3_minimizer.py`.

`providers/*.js` est une **sortie runtime adressée par contenu**, jamais une seed de reconstruction. Les bundles historiques/upstream servent uniquement de connaissance et de provenance.

Les projections de production ont des scopes distincts. `manifest.json` reste l’autorité catalogue **Global** ; `provider_catalog.json` peut porter une identité `{general:false,vf:true}` qui n’existe que dans la projection France. `visible_provider_ids()` décrit le catalogue Global visible, tandis que `pending_provider_ids()` identifie depuis `PROVENANCE.json` les imports `bulk_onboarding_pending` non activés. `runtime_visible_provider_ids()` est strictement `visible - pending` : actifs et disabled-lifecycle restent dans l’autorité runtime/ledgers, mais le staging pending n’entre ni dans l’exécution, ni dans le census live, ni dans les floors historiques. Le lifecycle raisonne sur l’union Global + France-only cataloguée pour disabled/re-enable/archive, puis retire les pending avant de réconcilier static knowledge/materialization. Un pending reste sous `provider-disabled/` sans `disabledAt`/`purgeAfter` jusqu’à une transaction d’activation séparée et prouvée. Le lifecycle **ne doit jamais réinjecter une ligne France-only dans Global**. Les collisions d’identité Global/France-only sont fail-closed. `vf/manifest.json` et `vf-no-anime/manifest.json` restent des projections dérivées, jamais une deuxième autorité indépendante.
### Projection Global partagée avec France

Une identité Global peut appartenir simultanément à la projection France lorsqu'elle déclare explicitement `vf=true` ou une langue de contenu `fr*`. Cela reste **une seule identité provider** : le catalogue porte `{general:true,vf:true}`, `manifest.json` conserve la ligne Global et `vf/manifest.json` projette les mêmes bytes avec un chemin relatif `../...`. Le staging/minimizer doit synchroniser le filename content-addressed dans les deux projections. Une identité `{general:false,vf:true}` reste, elle, France-only et ne doit jamais être injectée dans Global.

La capacité 60/60 est calculée sur les projections réelles, pas seulement sur le scope d'onboarding. Un nouveau Global partagé VF consomme donc une place et ses lanes dans **Global et France** avant la sélection des France-only. Les activations strictes et offline vérifient la capacité avant mutation ; aucun chemin ne doit compter un alias ou un second domaine du même provider comme une identité supplémentaire.

### Publication versionnée et Route Discovery partitionné

Toute première activation seed un floor de version provider `0.0.0`. Une identité déjà connue ne peut être réactivée qu'avec une version strictement supérieure à son floor retenu. Le registre couvre l'union runtime Global + France-only afin qu'une projection France ne contourne jamais la monotonie de version.

Route Discovery est proof-partitioned jusque dans le sharding : chaque shard produit une preuve indépendante. Les artefacts disponibles sont fusionnés même si un shard manque ou dépasse son budget ; les candidats inactifs du shard absent restent différés avec une raison explicite et ne gagnent aucune preuve par défaut. Cette règle évite qu'un domaine lent annule les preuves acquises par des dizaines d'autres candidats. Le nombre de shards peut évoluer pour borner le temps par groupe sans modifier les critères de qualification.


Le ProviderBase canonique porte `NIAKVIO_PROVIDER_BASE_OWNED_V3`.

## 3. Envelope et ownership

Forme attendue :

```text
/* BEGIN NIAKVIO_PROVIDER */
/* NIAKVIO_PROVIDER_ID:<id> */
/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */
<ProviderBase v3>

/* STARTFIX:PROVIDER.<ID>.CONFIG.V1 */
/* FIXDATA:PROVIDER.<ID>.CONFIG.V1:<payload> */
<DATA>
/* CLOSEFIX:PROVIDER.<ID>.CONFIG.V1 */

<Bloc PROVIDER.*>
/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */
<Bloc CORE.*>
/* END NIAKVIO_PROVIDER */
```

Les marqueurs canoniques sont `STARTFIX:<ID>` et `CLOSEFIX:<ID>`, avec `FIXDATA:<ID>` lorsque nécessaire. La frontière Core `NUVIO_GLOBAL_CORE_START_BOUNDARY_V1` est unique.

## 4. Routes et protocoles

La route durable appartient au Provider Object :

```text
provider.model.routeData
```

`provider.model.routes` et `provider.knowledge.recognizedContract.requests` sont des projections dérivées, pas de nouvelles sources de preuve.

La reconnaissance doit conserver quand ils sont connus : méthode HTTP, rôle, body/encodage, champs, `Referer`/`Origin`, type de réponse, placeholders, provenance et confiance. Elle peut analyser statiquement concaténations, variables et templates, sans exécuter le JavaScript provider.

Le workflow route-only est `.github/workflows/provider-v3-reconstruct-routes.yml`. Il ne doit ni exécuter le provider JS ni reconstruire les 46 bundles courants. Une absence de route reconnue reste un état **unknown**, pas une quarantaine automatique.

Les métriques d’un census précis restent dans les artifacts/rapports et dans `automation/provider-v3-architecture.json` lorsqu’une référence vérifiée est utile ; elles ne sont pas un invariant documentaire.

## 5. Type canonique ≠ transport Nuvio

> [!IMPORTANT]
> C’est un contrat central : **capacité sémantique** et **voie de lancement** ne sont pas la même chose.

### Capacité canonique

`canonicalSupportedTypes` décrit **ce que le catalogue du provider sert réellement** :

- `movie` ;
- `tv` ;
- `anime`.

Un provider anime-only reste donc :

```json
{"canonicalSupportedTypes":["anime"]}
```

### Compatibilité de lancement

`supportedTypes` décrit les voies par lesquelles Nuvio peut lancer ce provider.

Un provider anime-only peut exposer les alias de lancement épisodiques sans inventer de capacité movie :

```json
{"supportedTypes":["anime","tv"]}
```

Cela permet :

- namespace `anime` comme valeur canonique transmise à `getStreams` lorsque le client connaît l’œuvre comme anime ;
- alias de **sélection/lancement** `tv` pour les surfaces épisodiques qui arrivent sous une forme TV/series ; cet alias ne transforme jamais une requête anime canonique en `tv` dans le harness NiakVIO ;
- transport `movie` **uniquement** pour un provider qui déclare réellement une capacité canonique `movie` ; il ne doit jamais être ajouté artificiellement à un provider anime-only.

**Cela n’ajoute jamais une capacité canonique `movie` ou `tv`.** Le Core doit rejeter une œuvre non-anime sur un provider anime-only après classification autoritative, avant le réseau provider lorsque l’information nécessaire est déjà disponible.

Inversement, un provider canonique `movie + tv` ne devient pas anime-compatible par simple alias de transport.

`tv` est l’unique alias de sélection/lancement synthétique ajouté à un provider anime-only. `series`, `show` et `movie` ne sont jamais ajoutés comme aliases synthétiques. Le contrat runtime partagé accepte `movie|tv|anime` et conserve `anime` pour une œuvre canoniquement anime.

Le **transport provider** et le **namespace TMDB** sont deux axes distincts. ProviderBase reçoit et conserve `movie|tv|anime` (après éventuel `requestTypeAliases` explicite appliqué par le Core), tandis que l’identité TMDB reste strictement `movie|tv`. Une œuvre anime peut donc utiliser `tmdbNamespace=tv` pour ses métadonnées tout en envoyant `mediaType=anime` au provider. Le namespace TMDB ne doit jamais réécrire implicitement le transport provider.

## 6. Contrat runtime

Signature conceptuelle :

```text
getStreams(tmdbId, mediaType, season, episode)
```

Ordre logique :

```text
BEGIN PROVIDER
  gate launch/capacité
  résoudre l'identité/TMDB uniquement si le plan en a besoin
  exécuter le protocole provider
  si streams > 0
    appliquer identité, présentation, branding et sanitizer
  endif
END PROVIDER
```

Règles :

- gate capacité avant réseau provider ;
- pas d’appel TMDB gratuit quand le plan n’en a pas besoin ;
- cache TMDB scoped par œuvre/type ;
- saison/épisode conservés ;
- zéro flux ne fabrique rien ;
- mauvais média > zéro résultat en gravité ;
- erreur d’un stream ≠ désactivation globale du provider.

## 7. Reconstruction complète

La reconstruction courante de **tous les providers actifs du scope exact** appartient à `.github/workflows/provider-v3-reconstruct-all.yml`. Le scope vient de `scripts/current_provider_scope.py`. Elle travaille sur le SHA sélectionné et, lorsqu’un commit de reconstruction est demandé, **refuse toute écriture directe sur `main`** : la cible doit être une branche non-main explicite. Les providers historiques restent des connaissances archivées, jamais des sorties de la reconstruction courante.

La DATA statique et les ledgers peuvent conserver l’union **runtime-visible Global + France** (actifs + disabled-retained, pending exclus) afin de préserver l’expérience et permettre une réactivation sûre. En revanche, la **validation réseau live** et la restauration de candidats exécutables sont strictement bornées à `projection_active_provider_ids()`. Un provider disabled-retained sans tâche live conserve ses routes/recettes durables ; l’absence d’exécution dans un run actif ne peut jamais effacer sa connaissance historique.

Les migrations historiques du ProviderBase/Core sont des **planchers sémantiques**. Sur les octets courants elles doivent être au fixed-point : les relancer ne doit pas réécrire le générateur ou le Core pour les ramener vers une ancienne forme source. Les extensions compatibles restent autorisées, tandis que la disparition d’un invariant historique obligatoire reste fail-closed.

Le seul matérialiseur ProviderBase courant est `scripts/materialize_provider_base_v3_store.py`, sur l’union active **Global + France**. Les anciens points d’entrée de migration, notamment `materialize_provider_base_identity_only.py`, ne possèdent plus d’autorité autonome : ils doivent déléguer au matérialiseur canonique et ne peuvent ni recalculer un scope Global-only ni rejouer isolément une ancienne révision runtime.

Le matérialiseur peut normaliser la DATA structurée avant composition, mais ses migrations du **runtime commun** sont validation-only : si elles changent `provider_base_store.py`, le compositor Core partagé ou un Bloc runtime accepté, la matérialisation échoue. Une migration de source doit être revue et persistée séparément avant de pouvoir servir de base à Reconstruction, Non-Regression ou Repair.

Interdictions :

- seed depuis `providers/*.js` ;
- seed depuis un bundle upstream ;
- création automatique d’une branche workbench persistante ;
- reconstruction cachée dans Quick, Deep ou un Native Lab.

La preuve finale doit inclure la reconstruction reverse byte-identical via `scripts/verify_provider_v3_reverse_rebuild.py`.

La génération Provider v3 utilise un contrat canonique unique (`scripts/provider_materialization_generation.py`) sur les SHA-256 des bytes exécutables triés par identifiant. La preuve reverse reconstruit les bytes source, applique le même minimizer final que la publication, puis exige l’identité exacte des bundles content-addressed et de la génération publiée.

### Blocs communs et dérive de publication

Les sources des Blocs communs `CORE.*` sont des **inputs de build** au même titre que ProviderBase, DATA et Blocs `PROVIDER.*`.

- le fingerprint de publication est en **schéma v4** ;
- il hash les Blocs Core partagés et les hooks globaux référencés ;
- une modification d'un Bloc commun invalide automatiquement les bytes providers qui embarquent l'ancienne révision ;
- `.github/workflows/provider-projection-reconcile.yml` ne reconstruit que les providers réellement en dérive, prouve le fixed-point, puis publie atomiquement ;
- Brain/Repair ne peut jamais publier un provider amputé d'un Bloc commun : toute sortie acceptée repasse par la composition canonique et le fingerprint partagé.

Ainsi, un Repair provider-local ne peut pas « oublier » le garde-fou HLS, la présentation, le sanitizer, le branding ou le **Stream Score** lors d'une nouvelle matérialisation.

Les anciens comptes de plans/quarantaines restent des **snapshots historiques**, jamais une vérité opérationnelle courante.

## 8. CORE — Verify & Publish

Le workflow routine est `.github/workflows/sync.yml` : **CORE - Verify & Publish**.

| Mode | Rôle |
| --- | --- |
| **Quick** | structure Provider v3/Core, bytes publiés exacts, sécurité, minimizer, contrats média/type, cohérence des cinq Labs |
| **Deep** | Quick + observations réseau/hubs read-only, health, diagnostics, projections manifests, hashes et intégrité release |

**Quick/Deep ne réparent ni ne reconstruisent les providers et ne réalisent pas le bump release de routine.**

### HLS, validation média et faits techniques

Le chemin HLS commun est volontairement séparé en Blocs :

1. **HLS Runtime Integrity** reconnaît le master/media playlist et valide sa structure ;
2. sur runtime natif, son probe borné peut lire le master/variant via le bridge officiel sans dépendre d'un fetch navigateur ;
3. un VOD fini ou un faux media playlist statique dont la durée est anormalement courte est rejeté avant exposition au player — le contrat couvre explicitement le cas d'un placeholder d'environ **4,5 s** ; un segment MPEG-TS dont la PMT prouve une vidéo sans aucune piste audio est également rejeté, et une rendition `EXT-X-MEDIA:TYPE=AUDIO` annoncée mais invalide fait échouer le master ;
4. un master HLS exploitable enrichit le stream avec les faits prouvés : `RESOLUTION`, `AVERAGE-BANDWIDTH/BANDWIDTH`, `CODECS`, `FRAME-RATE`, `VIDEO-RANGE`, audio `LANGUAGE/CHANNELS` et sous-titres ;
5. le **sanitizer terminal v12** résout d'abord la ressource réellement remise au lecteur, préfère un master HLS prouvé à une rendition enfant lorsque le master conserve davantage de pistes audio, projette les `EXT-X-MEDIA:TYPE=AUDIO` terminales et conserve une preuve réseau bornée ; pour HLS, la preuve de débit provient d'échantillons de vrais segments média (jusqu'à deux) et non du manifeste ;
6. **Stream Identity** valide ensuite l'identité sur cette URL terminale : une page player opaque ne peut donc plus être validée avant d'être remplacée par un média terminal. Les champs UI réécrits/enrichis par Core/Stream Presentation ne sont jamais une autorité d’identité ; `sourceTitle/sourceDescription/sourceLabel/sourceName`, le nom de fichier terminal et les faits média observés priment. Une simple concordance `SxxExx`/numéro d’épisode ne prouve pas à elle seule la série, et un seul mot commun ne suffit pas à neutraliser un titre/fichier contradictoire ;
7. **Stream Presentation** transforme les faits du média terminal en qualité/titre, langues, description technique et `badgeIds` ; plusieurs langues audio prouvées gardent le scalaire portable `language=null` au lieu de fabriquer une langue unique ; `contentLanguage`/la langue catalogue d'un provider n'est jamais une preuve de piste audio pour une URL précise, donc un stream sans preuve audio garde `language=null` ;
8. **Stream Score**, Bloc Core externe final, combine les faits média et cette preuve réseau, supprime les données privées de probe puis préfixe au besoin un unique badge `S+`…`E` en tête de `badgeIds`.

Exemple contractuel : `RESOLUTION=1440x720` doit produire **720p**, et un placeholder `Inconnue/Unknown/N/A/Auto` ne doit jamais devenir un suffixe visible. Un flux HLS sans résolution prouvée garde le nom du provider et peut afficher seulement les faits certains, par exemple `HLS`.

Le catalogue StreamBadge public actuel est **v10** : les quatre snapshots Fusion/Dark/Light/Transparent sont versionnés ensemble et restent immuables après publication. Les huit badges Stream Score sont placés en premier dans l’ordre public. Les versions antérieures restent disponibles pour compatibilité.

### Multiplicité lecteurs / sources / qualités

Une œuvre peut légitimement produire plusieurs flux indépendants. NiakVIO traite donc comme dimensions de résultat distinctes : **lecteur**, **serveur/source**, **langue** et **qualité**.

- une page annonçant plusieurs lecteurs/serveurs doit être parcourue de manière bornée **avant** le cap final de résultats ; le premier lecteur fonctionnel n'autorise pas à ignorer les suivants ;
- un même lecteur peut exposer plusieurs médias/qualités ; chaque URL média réellement distincte reste une variante, avec sa qualité uniquement lorsqu'elle est explicitement observée ou mesurée ;
- deux rows partageant la même URL mais exigeant des headers de lecture différents (`Referer`, `Origin`, etc.) sont deux **identités de playback** et ne doivent pas être dédupliquées par URL seule ;
- le runtime ProviderBase et le Core terminal partagent un plafond borné de **40 identités de playback** ; la couverture précède ce cap, elle ne le remplace pas par un ancien plafond intermédiaire 8/12/16 ;
- le sanitizer Core valide les identités retenues de façon fail-closed ; une variante non testée n'est jamais une preuve positive ; de même, quand `drop_unprobed_hls_after_budget=true`, une row HLS au-delà du budget natif n'est pas exposée au player sur la seule base d'un enrichissement de manifeste ;
- pour HLS, les faits mesurés (résolution/variant effectivement sélectionné) priment sur une qualité annoncée par l'UI du site.
- le census Quick/TV et le Deep partagent le même contrat d’identité de durée pour les MP4 directs : lecture bornée de `mvhd` (head puis tail uniquement si nécessaire), comparaison à la durée attendue lorsqu’elle est disponible, et refus d’un média hors tolérance ; un `playable` réseau n’est donc pas automatiquement un contenu vérifié.
- lorsqu’un player expose une rendition enfant et un master multi-audio, le master terminal est conservé afin que les lecteurs Nuvio puissent énumérer eux-mêmes toutes les pistes natives ; `audioTracks` enrichi côté NiakVIO reste un fait de présentation/diagnostic, pas un substitut au média terminal.

Le contrat de non-régression est `tests/provider_stream_multiplicity_contract_test.py` et son test d'exécution Core est `tests/stream_output_sanitizer_multi_variant_test.py`.

### Finalisation d’une release acceptée

`.github/workflows/release-finalize.yml` est la transaction explicite de finalisation après acceptation de la pile de validation.

Contrat :

- en lancement manuel, l’entrée obligatoire est `expected_sha` ; sur push de son trigger permanent, le SHA d’événement joue le même rôle ;
- le checkout doit correspondre exactement au SHA accepté et une baseline de génération de release est exportée avant toute mutation ;
- les patches providers durables sont réappliqués sur le **scope actif courant dérivé dynamiquement** (`current_provider_scope.py`) ; aucun ancien décompte de providers n’est une autorité de release. Le minimizer NiakVIO est ensuite amené à son fixed-point et vérifié, les projections de manifests sont reconstruites et les générations non référencées sont prunées ;
- les versions provider/manifest/cache/release ne sont synchronisées qu’après stabilisation de cette génération exacte ;
- les manifests canoniques Global et France restent les transports natifs ; les hashes et l’intégrité de release sont ensuite reconstruits et validés ;
- les commits de génération et de pinning sont préparés localement, puis publiés atomiquement uniquement si `origin/main` pointe toujours sur le SHA de base accepté ; tout mouvement concurrent de `main` fait échouer la transaction ;
- une génération déjà finalisée peut rester un no-op ; aucune version provider/cache ne doit être inventée lorsque les bytes publiés n’ont pas changé.
- après publication atomique, le finalizer déclenche la pile permanente `release-candidate-validation.yml` avec le **SHA final exact** ; cette pile refuse de certifier si `main` ne pointe plus sur ce SHA, exécute CodeQL au SHA attendu, attend explicitement `SEC - Final Gate`, lance l’audit externe sur le SHA candidat lui-même (jamais sur un `main` mouvant), puis exécute les cinq Labs indépendants sur les manifests canoniques Global/VF épinglés à ce SHA. Une validation pré-finalizer, un scan sécurité non finalisé ou une preuve sur un autre SHA ne certifie jamais les bytes finalement publiés.

Le finalizer n’est ni une autorité de découverte, ni un moteur Learning, ni une reconstruction complète : sa rematérialisation éventuelle est strictement bornée aux patches durables et à la génération courante acceptée, dans la transaction atomique de release.

## 9. Learning

`.github/workflows/brain-learning-lab.yml` est le seul espace de Learning/réparation expérimentale :

- providers actifs et désactivés peuvent être observés ;
- les essais restent sandboxés ;
- les preuves doivent être sanitizées ;
- les mutations du Learning normal deviennent des propositions reviewables ;
- chaque expérience Learning réussie valide systématiquement l’artifact de proposition d’architecture et ses contrats, même lorsque zéro publication n’est demandée ;
- cette validation routine reste éphémère/review-only : l’ouverture ou le rafraîchissement d’une PR d’architecture exige explicitement `workflow_dispatch` + `publish_proposal=true` + `NIAKVIO_ALLOW_BRAIN_PROPOSAL_PR=true` ;
- l’exception `architecture_force=true` reste FORCE-owned : `publish_proposal=false`, aucun PR/branche FORCE, patch structurel allowlisté validé puis commit lease-guarded directement sur `main` ;
- `brain-learning/proposals` n’est pas une autorité de publication ;
- aucune mutation ne contourne les gates d’identité, sécurité, reconstruction et release.
- Repair → Learning est borné par une empreinte causale durable : même provider + même signature + même méthode déjà dispatchés ne relancent pas automatiquement Learning ; toute cohorte automatique est explicite et ciblée.
- un différentiel same-byte où le probe Nuvio observe une requête provider mais le worker Deep n’en observe aucune appartient au harness et est exclu de la mémoire négative/provider Learning.

Le contrat détaillé est défini dans [`BRAIN_REPAIR_ARCHITECTURE.md`](BRAIN_REPAIR_ARCHITECTURE.md).

Un échec appartenant au client Nuvio/OS ne doit jamais devenir une réparation Provider v3.

## 10. Domain Refresh

Le workflow `.github/workflows/domain-refresh.yml` est planifié **une fois par jour** par son cron unique `23 3 * * *`. Il reste une exception de maintenance d’adresse très bornée. Son autorité transactionnelle est `scripts/domain_refresh_transaction_v2.py` :

- les hubs/channels/redirects officiels servent à découvrir le terminal courant ; un hub reste une source d’adresse et ne devient jamais un backend d’exécution provider ;
- un provider peut posséder **plusieurs sources d’adresse ordonnées** : chaque source garde son propre type, resolver, priorité et rôle (`primary` / `supplementary` / `fallback`) ; `supplementary` est strictement discovery-only et ne peut ni supprimer un direct explicite ni devenir autorité de publication ; un fallback opérateur explicite reste autoritatif mais ne supplante jamais une source primaire encore exploitable uniquement parce que son score est supérieur ;
- les resolvers supportés couvrent notamment hub HTML/dynamique, catalogue d’adresses, redirect déterministe, Telegram chronologique et Telegram description ; les URLs présentes dans des ancres, du texte/HTML dynamique, des attributs/JS ou un meta-refresh restent des indices de découverte et passent les mêmes contrôles de marque/terminal ;
- un hub autoritatif peut apprendre de manière bornée un canal Telegram officiel qu’il référence : cette source est persistée comme **fallback pour le run suivant**, jamais promue en autorité de publication le jour même ; Telegram/hubs restent exclus des origines runtime ProviderBase ;
- `direct_authority=explicit_current` est un LKG fort mais **refreshable** lorsqu’une source officielle annonce explicitement un nouveau domaine principal/current/actif ou redirige déterministiquement vers lui ; seul `direct_authority=operator_pin` interdit une rotation automatique ;
- `official_site`, le registre `provider-hubs.json` et l’historique de domaines sont synchronisés avec la nouvelle autorité ;
- seules les substitutions/remplacements de domaine connectés à l’ancien terminal peuvent suivre la rotation ; une route/API métier indépendante reste inchangée ;
- le **CONFIG Provider complet** est reconstruit depuis la DATA structurée pour les providers modifiés ; l’ancien updater partiel `officialSite`-only n’est pas une autorité de publication ;
- ProviderBase, Bloc `PROVIDER.*` hors CONFIG et Bloc `CORE.*` doivent rester byte-identical ;
- le filename garde son namespace source-qualified et tourne uniquement par content hash lorsque les bytes CONFIG changent ;
- activation, projections, versions cache-safe, hashes et release integrity sont resynchronisés ;
- DNS/HTTP terminal est une observation postérieure à la résolution autoritative : un 403, anti-bot ou timeout CI ne rétablit pas silencieusement l’ancien domaine ;
- publication directe sur `main` n’est autorisée que pour cette transaction bornée, après CAS sur le SHA de base, puis Quick est relancé.

Le contrat est fail-closed sur rollback/cycle, terminal social/template, dérive d’activation et toute mutation hors CONFIG. Les preuves synthétiques A→B et d’ownership sont portées notamment par `tests/domain_refresh_workflow_test.py`, `tests/domain_refresh_transaction_guard_test.py` et `tests/provider_v3_workflow_ownership_test.py`.


### Sources d'adresse hétérogènes et fallbacks

Une identité provider peut déclarer plusieurs sources d'adresse ordonnées. Les hubs HTML publics utilisent un extracteur borné commun : liens `href`, URL absolues rendues dans le texte/une `div`, affectations JS usuelles (`url/currentUrl/target/destination`, `window.location`) et meta-refresh. Les agrégateurs publics de type Linktree/bio-link/status page entrent dans ce même modèle HTML ; leur lien sortant reste un candidat à valider, jamais une preuve de playback.

Un canal Telegram n'est automatique que lorsqu'il expose une preview web publique `/s/<channel>`, avec résolution par chronologie ou description. Un bot Telegram interactif, un canal privé/authentifié ou une source nécessitant une action utilisateur reste **preuve manuelle uniquement** et ne peut jamais devenir autorité de publication Domain Refresh. Une source `supplementary`/`reference`/`informational` reste un indice de découverte classé en fallback et n'est jamais autorité Domain Refresh. Une source fallback opérateur (`fallback` / `secondary` / `backup`) n'est consultée comme autorité que lorsque les sources primary n'ont produit aucun terminal exploitable.



Pour les providers sans hub/canal autoritaire, un domaine direct reste prioritaire tant qu'un probe borné le rejoint. Si **tous** les directs curatés échouent sans redirection exploitable, le cron `quick` peut ouvrir un seul fallback search borné. Un résultat search simple n'est jamais publié immédiatement : le terminal doit être réellement validé, correspondre au provider, puis être observé identique sur au moins deux runs consécutifs. Le premier run ne fait que persister `pending_confirmation`; le second peut produire `search_confirmed`. Un `operator_pin` n'est jamais supersédé par ce mécanisme.

L'inventaire historique de septembre peut donc servir de **prior de découverte** pour des hubs secondaires, mais une ancienne URL n'est jamais recopiée comme autorité courante sans revalidation ou redécouverte par une source actuelle.

## 11. Cinq Native Labs

Surface exacte :

| ID | Client |
| --- | --- |
| `TVAndroid` | NuvioTV |
| `MobileAndroid` | NuvioMobile |
| `MobileIOS` | NuvioMobile |
| `DesktopMACOS` | NuvioDesktop |
| `DesktopWindows` | NuvioDesktop |

Règles :

- chaque device est une preuve indépendante ;
- le dénominateur courant est l'union active **Global + France-only** (`projection_active_provider_ids`), jamais le seul manifest Global ni un ancien Hub-46 figé ;
- la matrice de routes est dérivée des projections courantes Global + France et de leurs `supportedTypes`, pas d’un nombre figé dans la documentation ;
- la régression épisodique `spartacus-s00e01` est additive au corpus adaptatif sur les cinq Labs : un succès S1/TV ordinaire ne peut pas la court-circuiter ;
- `canonicalSupportedTypes` porte la sémantique, `supportedTypes` la surface de lancement testée ;
- providers désactivés restent auditables ;
- les Labs utilisent les bytes NiakVIO candidats exacts ;
- **aucun Lab ne patch NuvioTV/NuvioMobile/NuvioDesktop pour contourner un bug upstream** ;
- un bug de compilation, packaging, runtime, QuickJS ou player upstream reste une preuve externe rouge ;
- le plumbing de test est autorisé uniquement s’il expose le chemin officiel sans changer le comportement production ni réparer le défaut observé ;
- la preuve multi-audio est causale et player-first : le player de production consomme d'abord le stream, puis un probe transport borné compte les renditions `EXT-X-MEDIA:TYPE=AUDIO` du master **et leurs identités `LANGUAGE`** ; lorsqu'un master prouve au moins deux pistes, le même Lab doit observer au moins deux pistes exposées par le player de production, et lorsqu'au moins deux langues distinctes sont annoncées le player doit préserver ces identités de langue ;
- Mobile Android et Desktop lisent cette cardinalité via `PlayerEngineController.getAudioTracks()`, iOS via `NuvioPlayerBridge.getAudioTrackCount()`, et TV via l'overlay utilisateur réel « Pistes audio » ; le harness ne patch jamais le code production Nuvio pour fabriquer cette preuve ;
- pour un **provider Mobile ciblé**, le Lab peut ajouter après la tentative production/Auto une comparaison diagnostique du **même row/URL/headers** forcée successivement sur `AndroidPlaybackEngine.ExoPlayer` puis `AndroidPlaybackEngine.Libmpv`. Elle enregistre moteur réellement actif, dimensions vidéo et pistes/langues audio/sous-titres, puis seulement le probe transport. Cette comparaison ne remplace jamais l'acceptation production et n'est pas autorité de panne provider lorsqu'une URL courte durée a déjà été consommée ;
- quand un Lab natif ciblé passe par l'exit Tailscale résidentiel, il doit attester indépendamment un changement réel d'IPv4 publique **et** la présence d'un exit actif avant de produire une preuve résidentielle. Avec `--accept-dns=false`, la résolution DNS du runner reste explicitement hors de cette attestation : aucune équivalence avec le résolveur du Mac/utilisateur n'est revendiquée ;
- un master multi-audio prouvé mais réduit à moins de deux pistes par le player est classé `client_runtime`, pas provider Repair.
- le sanitizer V12 compare jusqu'à 16 candidats média déjà découverts d'un même player indirect pour éviter qu'un master HLS multi-audio situé après plusieurs child playlists mono-audio soit perdu ; le plafond final reste 40 identités de lecture et la validation reste fail-closed.

Le trigger commun est `.github/triggers/full-native-lab-validation.json`.

### Contrat ABI officiel Nuvio

Le contrat Provider v3 doit être compatible avec les **sources officielles actuelles** de NuvioMobile, NuvioDesktop et NuvioTV, pas seulement avec un snapshot historique. Les SHAs audités sont centralisés dans `automation/nuvio-client-upstreams.json`, `automation/nuvio-client-compatibility-matrix.json`, `automation/platform-runtime-contracts.json`, `automation/nuvio-tv-runtime-contract.json` et `sources.json` ; `scripts/check_nuvio_client_upstreams.py` impose leur cohérence.

Invariants :

- l'appel reste `getStreams(tmdbId, mediaType, season, episode)` ;
- les runtimes officiels actuels exposent une capacité TMDB au host plugin : NuvioTV via son runtime natif, Mobile/Desktop via `__get_tmdb_api_key` et `TmdbSettingsRepository.effectiveApiKey()` ;
- cette capacité appartient au **runtime/Core** : une credential TMDB n'est jamais embarquée dans les bytes publiés du provider et une clé utilisateur n'est pas une précondition lorsque le build officiel fournit son fallback ;
- Core hydrate l'identité canonique TMDB ↔ IMDb dans sa frontière propre ; le seul `tmdbId` positionnel n'est jamais traité comme identité média complète ;
- l'ABI de résultat portable partagé est `title`, `name`, `url`, `quality`, `size`, `language`, `provider`, `type`, `seeders`, `peers`, `infoHash`, `headers`, `subtitles` ;
- `badgeIds`, `displayBadges`, `presentationFacts` et autres enrichissements NiakVIO restent additifs : une information critique de lecture ou visible par l'utilisateur doit également survivre dans l'ABI portable. Stream Presentation reflète donc le label dans `title/name` et la description technique dans `size` ;
- les sous-titres gardent leurs headers propres et les headers du média restent distincts ;
- Mobile/Desktop exécutent chaque provider dans un runtime QuickJS neuf lié à son `scraperId`; le cache de dernier lien conserve `addonName/addonId`, la sélection manuelle contourne cette réutilisation, et tout fallback automatique doit mettre à jour source et identité provider ensemble ;
- NuvioTV exécute également chaque scraper dans un QuickJS neuf ; son regroupement conserve `pluginSourceName`, un fallback automatique ne s'applique jamais à une source choisie manuellement, tout changement de source met à jour `currentAddonName`, et le refresh d'un lien expiré reste borné au même add-on ;
- une preuve NuvioMobile n'est pas une preuve NuvioDesktop ou NuvioTV : les cinq Labs restent indépendants.

Avant toute finalisation de release, `scripts/check_nuvio_client_upstreams.py` doit aussi revalider les **HEAD officiels courants**. Un drift contractuel ou sémantique non audité bloque la certification ; une vérification upstream réseau inconclusive bloque également le finalizer. La cohérence interne des SHA enregistrés dans NiakVIO n'est donc jamais suffisante à elle seule pour déclarer l'ABI courante.\n\nL'ancien `automation/platform-runtime-matrix.json` 5.20.27 est conservé uniquement comme **preuve historique**. Il n'a plus d'autorité sur le scope courant, `disabledPlatforms`, la quarantaine, Repair ou la publication. Toute nouvelle politique cross-platform autoritative doit provenir d'une observation de la release courante et des clients courants.

Gates : `scripts/runtime_contract_gate.py`, `scripts/validate_platform_runtime_policy.py`, `tests/platform_runtime_projection_authority_test.py`, `tests/nuvio_portable_stream_result_contract_test.py`.

## 12. Minimizer NiakVIO

> [!CAUTION]
> **Terser est interdit.** Le minimizer NiakVIO est volontairement conservateur.

`scripts/provider_v3_minimizer.py` est conservateur et pré-hash. Il doit préserver :

- enveloppe BEGIN/END ;
- `STARTFIX/CLOSEFIX/FIXDATA` ;
- frontière Core ;
- retours ligne nécessaires à l’ASI ;
- littéraux, regexp et templates sensibles ;
- identifiants et ordre d’exécution.

Pas de renommage, reorder, folding ou remplacement textuel global. Les providers à état lexical risqué peuvent rester byte-stables.

Gates :

- `tests/provider_v3_minimizer_contract_test.py` ;
- `tests/provider_v3_minimizer_preview_test.py` ;
- `tests/provider_v3_minimizer_published_test.py` ;
- `scripts/verify_provider_v3_reverse_rebuild.py`.

## 13. Sécurité

Provider JS est de l’entrée non fiable : sandbox, budgets mémoire/temps/réseau, SSRF/redirect guards, protocoles P2P interdits, sanitization des artifacts et fail-closed publication.

Le stripping HTML générique par regexp est interdit. Les findings CodeQL sur code NiakVIO doivent être corrigés ou justifiés ; les snapshots/bundles générés restent traités comme code non fiable même lorsqu’un finding est classé vendored/generated.

`.github/workflows/codeql.yml` produit une preuve locale `security-extended` au SHA exact, conserve le SARIF en artifact et gate les findings High/Critical. `.github/workflows/security-final-gate.yml` est l’autorité finale de release : il attend la matrice CodeQL complète du même SHA, rescane le périmètre Global+France publié, et bloque les High/Critical release-reachable. La release candidate attend explicitement ce Final Gate ainsi que l’audit externe pincé sur le même SHA avant de pouvoir devenir verte. Cette preuve complète le CodeQL Default Setup GitHub ; elle ne doit pas être désactivée pour masquer des alertes historiques.

Voir [`SECURITY.md`](SECURITY.md).

## 14. Branches et publication

- **`main` = production et unique cible d’écriture active pour le travail courant** ;
- ne pas créer de nouvelle branche workbench/clean pour les corrections en cours ;
- `brain-learning/proposals` reste un store passif de propositions Learning, sans autorité de publication directe et sans servir de branche d’implémentation ;
- aucune branche workbench historique ne doit être documentée comme active après sa suppression ;
- avant de supprimer un ancien ref, vérifier qu’aucun artifact/code/doc utile n’y reste unique ;
- la finalisation release s’effectue uniquement après acceptation de la pile de validation, via `release-finalize.yml` sur le SHA exact accepté ;
- documentation/workflow/harness seuls n’imposent pas de bump provider/cache tant que les bytes providers publiés restent identiques.

## 14.1 Frontière Brain-LLM / NiakVIO

> [!IMPORTANT]
> **NiakVIO n'est pas le générateur de réparation du Brain.** Il est l'exécuteur,
> le sandbox et l'autorité de preuve. Une proposition LLM mal structurée ne doit
> pas être compensée par une rustine provider-spécifique ajoutée à NiakVIO.

Répartition obligatoire :

- **NiakVIO-Brain-LLM** possède la compréhension causale, la sélection de la
  surface à modifier, la synthèse de la correction et la compilation de cette
  intention en mutation provider-locale structurellement valide ;
- **NiakVIO** possède les octets courants, la matérialisation Provider v3,
  l'exécution isolée, Deep/Retest, identité/média, non-régression, census et
  publication ;
- NiakVIO peut ajouter un **mécanisme générique de validation ou d'exécution**
  lorsqu'une capacité de sandbox manque réellement, mais il ne doit pas apprendre
  à deviner à la place du Brain quelle fonction, ancre ou transformation un
  provider particulier voulait modifier.

Conséquence : si une génération Brain échoue parce que son ancre est ambiguë,
partielle, syntaxiquement invalide, non causale ou sans effet, le correctif
primaire appartient au contrat de génération **Brain-LLM**. Le rôle de NiakVIO
est de rejeter proprement cette mutation et de retourner un feedback borné.

Le contrat de réparation attendu est donc :

~~~text
evidence actuelle
  -> Brain-LLM: famille causale + cible structurée + intention locale
  -> Brain-LLM déterministe: résolution/compilation en mutation exacte
  -> NiakVIO: sandbox + matérialisation + Deep + identité + current-byte retest
  -> publication seulement après preuve
~~~

### 14.2 Références éprouvées sans plafond de créativité

Les providers FULL OK et leurs Blocs/scripts validés constituent une bibliothèque
de **patterns transférables**, pas une whitelist de solutions.

- Brain-LLM peut s'en inspirer, combiner plusieurs patterns ou les ignorer ;
- les URLs, domaines, routes, identifiants provider et données opaques ne sont
  jamais des éléments transférables ;
- un **nouveau Bloc/script provider-local** que personne n'a encore implémenté
  est une sortie normale et first-class du Brain lorsque les preuves l'exigent ;
- NiakVIO ne privilégie ni l'ancien ni le nouveau : il juge uniquement le
  comportement réel via sandbox, Deep, identité, current-byte retest et
  non-régression.

Le système doit donc apprendre du code existant sans transformer l'historique
des providers en plafond architectural.
Cette frontière évite deux anti-patterns :

1. déplacer progressivement l'intelligence de réparation dans les workflows
   NiakVIO jusqu'à rendre le LLM décoratif ;
2. rendre NiakVIO dépendant de heuristiques spécifiques aux providers au lieu de
   faire évoluer le générateur générique qui devra fonctionner sur des centaines
   de providers.
## 15. Invariants non négociables

1. Le scope provider courant est dérivé des sources d'autorité (`current_provider_scope.py`, manifest/catalogue) et tous les providers visibles restent auditables dans le census ; aucun nombre historique n'est un invariant courant.
2. ProviderBase v3 + DATA + Blocs recréent les bundles sans seed JS publiée/upstream.
3. `provider.model.routeData` est la source route canonique.
4. Reconnaissance vide ≠ quarantaine.
5. `canonicalSupportedTypes` ≠ `supportedTypes`.
6. Anime canonique peut être lancé via `anime/tv` sans devenir movie/tv canonique ; aucun alias synthétique `series` ou `movie` n’est publié.
7. Gate capacité avant réseau provider.
8. Quick/Deep ne réparent ni ne reconstruisent et ne finalisent pas une release en routine.
9. `release-finalize.yml` ne modifie que la transaction release de bytes déjà acceptés.
10. Learning ne publie pas directement.
11. Domain Refresh ne modifie que l’autorité d’adresse et ses dérivées de domaine, puis reconstruit le CONFIG complet sans changer ProviderBase/Core ni les routes/API métier indépendantes.
12. Les cinq Labs restent séparés et observationnels.
13. Aucun Lab ne corrige un bug du repo Nuvio pour obtenir un vert.
14. Mauvais média jouable = échec.
15. Stream cassé ≠ provider globalement désactivé.
16. Terser interdit ; minimizer conservateur uniquement.
17. HTML stripping générique par regexp interdit.
18. Les métriques/run IDs historiques restent dans les rapports, pas dans les invariants.
19. Toute modification d'un Bloc Core partagé invalide les publications qui embarquent l'ancienne révision et doit passer par Projection Reconcile/fixed-point.
20. Un HLS court/placeholder prouvé ne doit jamais être exposé comme stream jouable.
21. Une qualité inconnue ne doit jamais apparaître dans le titre ; seule la meilleure qualité réellement prouvée peut suffixer le nom provider.
22. Stream Score est Core-global, provider-agnostic et evidence-gated : aucun grade sans preuve réseau suffisante ; le badge de score, lorsqu’il existe, reste le premier badge visible.
23. Le score réseau ne fabrique jamais des stalls : HLS mesure des segments réels et leur taux de succès ; les stalls/rebuffering du player ne comptent que si une télémétrie hôte réelle est fournie.
24. Une page multi-lecteurs/multi-sources doit être énumérée avant le cap final ; le premier résultat ne termine pas la découverte des variantes annoncées.
25. La déduplication terminale se fait par identité de playback (URL + headers requis), pas par URL seule ; les qualités explicites distinctes restent distinctes tant que leur média l'est.
26. La saison `0` est une coordonnée épisodique valide : aucun fallback implicite vers S1 n'est autorisé, et S00 doit être couvert par la régression native obligatoire.
27. Les cinq Labs couvrent l'union active Global + France-only ; un provider France-only actif ne peut pas rester hors certification Nuvio.

## Références

- `automation/provider-v3-architecture.json`
- `automation/provider-v3-static-knowledge.json`
- `provider-v3-materialization.json`
- `PROVENANCE.json`
- `provider-overrides.json`
- `.github/workflows/release-finalize.yml`
- `scripts/release_version_baseline.py`
- `scripts/materialize_provider_v3_all.py`
- `scripts/verify_provider_v3_reverse_rebuild.py`
- `scripts/provider_v3_minimizer.py`
- `tests/provider_v3_documentation_contract_test.py`
- `tests/native_five_lab_coverage_test.py`
- `tests/native_lab_observational_purity_test.py`


### Player facts → Stream Presentation: lossless technical boundary

`STREAM_FACTS` / the canonical stream contract must preserve any portable technical fact already known by the provider, player, HLS parser or Nuvio runtime. `STREAM_PRESENTATION` must not depend on every provider flattening those values manually.

The Core presentation input therefore accepts both flat fields and nested technical containers such as `mediaInfo`, `playerInfo`, `playbackInfo`, `probeInfo`, `technicalInfo`, `videoInfo`, `audioInfo`, `videoTracks`, `audioTracks`, `subtitleTracks` and HLS master subtitle tracks. Flat explicit facts win; nested data enriches only missing information.

The presentation layer normalizes these facts into one shared model before projection:

- exact video resolution plus quality (`1920x1080 (1080p)`), codec, frame rate, HDR/bit depth and bitrate;
- audio codec, channel layout, sample rate and one or more canonical international language tracks;
- subtitles with canonical language plus provenance (`Integrated`, `External`, or unknown) retained structurally;
- description and public badge ids derived from the same facts, so no provider-specific display path is needed.

Subtitle chips remain absent from runtime `badgeIds`; subtitle information stays in the description/track data. To avoid repetition, description groups subtitle languages by provenance, e.g. `💬 Int. Sub · French · English`.

Legacy labels such as `VF`, `VFF`, `VFQ`, `VO`, `VOSTFR` and `MULTI` are accepted only as input aliases/roles. Public language identity is a canonical international code (`fr`, `fr-ca`, `ja`, `ko`, `hi`, etc.) or null when a single audio language cannot be proven. Provider-manifest language fallback is allowed only when no stronger stream/player evidence exists.


**Selectable audio is a terminal-media property, not a rich plugin-metadata guarantee.** The official Nuvio provider-result ABI transports the portable stream fields and subtitles but does not transport NiakVIO's internal `audioTracks` array. Therefore a multi-audio HLS source must reach the client as the actual HLS master (or another terminal container that exposes all tracks); Core must not replace a proven multi-audio master with an earlier playable child rendition merely because that child validates first. Internal `audioTracks` remain useful facts for presentation/diagnostics, but they are not a substitute for preserving the media resource that the Nuvio player inspects. Native acceptance closes the loop: after the production player has consumed the media, a bounded post-player transport observation may establish the master's audio-rendition cardinality. If that evidence proves at least two audio tracks, a Lab cannot pass that stream while the production player exposes fewer than two selectable tracks.

**Final release certification is stricter than ordinary diagnostics.** An ordinary Native Lab may legitimately encounter no multi-audio title and remains diagnostic. Exact-final-SHA certification must, however, obtain at least one real transport-proven multi-audio witness on each of TV Android, Mobile Android, Mobile iOS, macOS and Windows; for that witness, the transport must expose at least two audio tracks **and at least two distinct `LANGUAGE` identities**, while the production player must expose at least two selectable tracks whose reported language identities cover those master languages. TV reads the actual labels of the production « Pistes audio » overlay; Android/Desktop use `getAudioTracks()`; iOS uses `getAudioTrackLang()`. `scripts/gate_native_multi_audio_coverage.cjs` owns TV/Android/Desktop certification and `scripts/gate_native_ios_multi_audio.py --require-witness` owns iOS. A release cannot be called five-platform certified when a platform lacks either the multi-track witness or the distinct-language parity witness.


Provider ownership and terminal playback provenance are separate. Nuvio groups a result under the scraper/provider that produced it; that remains the logical owner. When a provider resolves an external player/host, Core may append the proven terminal player host to the visible stream label (for example `Provider · player.example`) without reassigning ownership to that host. If no stronger player/host provenance exists but the raw result names a conflicting `sourceProvider`, that preserved source identity may be used as the visible provenance fallback (`Provider · sourceProvider`) while the portable `provider` remains the NiakVIO scraper. A bare terminal CDN host does not replace ownership. This prevents a recovered cross-host media URL from being presented as though it were served directly by the provider while preserving stable provider grouping.

**Final Native provenance certification closes this loop in the official clients.** Every sampled stream row must retain the portable `provider` equal to the scraper id actually executed by the Lab. A mismatch is blocking evidence owned by Core/client projection, never permission to rewrite the provider to the terminal host. In addition, each exact-final-SHA platform must observe at least one real V13 label carrying visible external provenance (`Provider · external-source`) so certification proves that the explanatory source survives the portable ABI. `scripts/gate_native_provider_provenance.cjs` owns this gate for TV Android, Mobile Android, Mobile iOS, macOS and Windows; raw CDN hostname alone is never accepted as provider identity.

Stream Score numeric 0-100 remains an internal scoring primitive. Runtime/client projection exposes the score state and grade letter/badge only; it must not expose `x/100` as user-facing metadata.


### Oracle réseau résidentiel indépendant — Tailscale prioritaire, MacBridge facultatif

NiakVIO ne conclut jamais qu'un provider, un domaine ou une route est cassé sur un **échec réseau GitHub-hosted seul**. Cela couvre DNS, timeout, TLS/route, `401/403/429`, challenge/anti-bot et zéro résultat après une vraie requête provider. La validation séparée du fournisseur, du terminal média et de l'identité reste obligatoire.

La lane `Provider WAF Browser Session Diagnostics` utilise **GitHub Actions + Tailscale + nœud résidentiel privé déjà autorisé**. Elle compare HTTP, navigateur ordinaire, profil client et replay provider sous deux origines réseau, sans dépendre des quotas de NiakGH MacBridge ni de Desktop Commander. Le run `44361421016` a démontré que la connexion Tailscale, la sélection de la sortie privée, les profils résidentiels et le replay de providers s'exécutent avec succès. Une connexion Tailscale réussie n'implique toutefois pas que chaque WAF accepte le client.

NiakGH MacBridge reste un **oracle secondaire facultatif** quand le runner Mac est accessible ou qu'une différence propre à la connexion Mac réelle doit être étudiée. L'épuisement de ses quotas ne bloque plus les comparaisons Tailscale. Si aucun oracle indépendant n'est disponible, l'état est `transport non qualifié` : on conserve le provider, on évite de lui attribuer une panne de code et on ne modifie ni domaine ni activation sur cette seule preuve GitHub.

Hiérarchie : exact-byte native playback > full provider replay résidentiel > profils navigateur/client via Tailscale > MacBridge browser/provider replay > MacBridge HTTP/DNS seed > GitHub-hosted HTTP seed. Les probes réseau ne prouvent ni le décodage terminal ni le bon épisode.

Les challenges CAPTCHA/Turnstile ou connexions nécessitant une autorisation ne sont pas résolus automatiquement, les cookies/jetons de clearance ne sont pas exportés, et aucune modification des protections d'un site n'est tentée. Un WAF qui persiste sous les deux sorties reste `external_access_blocked` ou `inconclusive` selon les preuves, et non « provider réparé ». Les tests déterministes (syntaxe, compilation, matérialisation, fixed-point) restent sur CI sans réseau résidentiel.

### WAF / client transport : ordre causal de preuve

La qualification WAF est automatique via la lane dédiée, avec profils browser/Nuvio-like,
Tailscale résidentiel puis full provider replay lorsqu'il est sélectionné.

L'ordre de preuve est impératif :

1. **full provider replay résidentiel** ;
2. **différentiel WAF / profils client** ;
3. **seed réseau ciblé / code HTTP isolé**.

Un `401/403/429` isolé ne suffit donc jamais à retirer un provider de la voie Repair.

- Si le full provider replay résidentiel termine identity-safe, sans WAF/timeout, mais
  reste en zero/error provider, le défaut revient à la voie Repair provider.
- Si le challenge persiste à la fois sur GitHub et résidentiel et qu'aucun replay plus
  fort ne contredit ce résultat, le défaut appartient à la voie transport/environnement.
- Si une cible devient joignable via un profil Nuvio-like mais qu'aucun full replay
  n'a encore isolé un défaut provider, le cas appartient à la voie client/Core transport.
- Seule une preuve playable + verified + identity-safe peut promouvoir le provider.

Cette hiérarchie évite qu'un simple WAF seed écrase une preuve runtime plus forte et
permet au système de rester causalement correct quand le catalogue contient plusieurs
centaines de providers.


## CORE.TELEMETRY.V1 — global telemetry boundary

`CORE.TELEMETRY.V1` is composed after `CORE.STREAM_SCORE.V1`, making it the outermost observer of the final `getStreams()` result. It is observational only: return values and thrown errors are preserved byte-for-byte/semantically, and telemetry failure is always ignored.

The runtime reads an optional host bridge at `globalThis.__NIAKVIO_TELEMETRY_V1__` with `endpoint`, stable `installId`, optional ephemeral `sessionId`, optional already-pseudonymized `accountPseudonym`, and optional `appVersion`. If no stable install identity or no endpoint is present, telemetry is a strict no-op. IP addresses are never used as identity. `localStorage` (`niakvio.installId.v1`) is only a fallback when the host does not provide the stable install identity.

The provider runtime sends only coarse operational facts to the VPS collector: provider id, canonical media type, success/failure, final stream count and latency. It must never emit stream URLs, request headers, auth/cookies/tokens, raw titles/search terms, raw account ids, or raw media/TMDB identifiers. Cross-reinstall dedupe requires host/account continuity; the provider runtime must not fake it from network identity.

The current collector/display surface is hosted on the same OVH-backed Eitty deployment: POST collection at `https://www.eittyweb.fr/niakvio-telemetry-collect.php`, aggregate read at `https://www.eittyweb.fr/niakvio-telemetry-data.php`, and the standalone dashboard at `https://www.eittyweb.fr/niakvio-telemetry.html`. Collector storage is outside the webroot in the persistent private Eitty state volume; install/session/account identifiers are HMAC-hashed server-side before persistence. The provider bundle still contains no hard-coded collector URL: the host bridge owns endpoint injection.


## État de publication et limites d'identité (10 novembre 2026)

Le finalizer [42754514677](https://github.com/niakw/NiakVIO/actions/runs/42754514677) a reconstruit et publié les 41 bundles avec la
révision `cross-client-player-page-identity-v20-url-path-consistency`,
les garde-fous des sous-titres et le refus d'un média épisodique dont l'URL
source contredit la requête. La version publiée est `5.21.141` (SHA final
`42eb982a99f39c7e43b452c24c429d0d52c4b0da`). Ne pas confondre cette
parité des octets avec la preuve d'un épisode réellement décodé ou de pistes
de sous-titres correctes sur Nuvio.

Le garde-fou `CORE - Verify & Publish` exécuté avant la publication finale
a échoué sur des empreintes de manifest obsolètes ; une vérification sur le
**main courant** est nécessaire pour qualifier le fixed point. Un provider
FULL historique dans le census n'est pas considéré fraîchement lu tant que
le dernier SHA et l'identité du média n'ont pas été rejoués.

Le diagnostic inverse Brain utilise deux oracles **conservés uniquement en
tests** (`animevost-fr` pour le repli saison/épisode et `4khdhub` pour
le parseur HTML à classes imbriquées). L'amélioration de la sélection du
Bloc, son application et sa matérialisation sont des étapes distinctes de
la validation réseau terminale. Le dernier cycle Fast Brain examinait 13
providers sans accepter de réparation. Ne pas promouvoir de simples flux
HTTP 200, une URL ou une réussite d'oracle comme lecture valide.

## CORE.STREAM_IDENTITY.V1 — preuves explicites S00

Un épisode spécial demandé par le client sous `season=0, episode>0` est un cas
d'identité **plus exigeant** qu'un épisode ordinaire. Un provider peut présenter
le même programme sous une saison événementielle ou renvoyer silencieusement
`S01E01`; une URL HLS opaque ne prouve ni l'œuvre ni les coordonnées de
l'épisode. Le Core doit donc refuser de publier ce résultat au client comme
`S00E01` sans preuve explicite des coordonnées demandées.

Le Bloc commun `scripts/provider_patches/global_stream_identity_v1.py`,
révision génératrice `cross-client-player-page-identity-v20-url-path-consistency`,
exige soit une paire saison/épisode structurée, soit un marqueur `S00E01`
explicite dans les champs de la ligne, soit des coordonnées `season=0&episode=1`
dans une URL source/lecteur corrélée. La vérification de contradiction des
identifiants d'œuvre et des épisodes continue à s'appliquer après cette preuve
positive. **Un libellé S00E01 affiché par le provider n'est pas une preuve
indépendante** : il peut être recopié de la requête alors que la vidéo CDN
opaque appartient à S03. Pour S00, le Core v19 exige une paire de coordonnées
structurée ou une URL source/lecteur (chemin ou paramètres) comportant le
marqueur exact ; le titre seul est rejeté. Une réponse sans preuves est
**rejetée** et n'est pas remplacée par une autre saison par défaut. Cette règle est limitée à la saison zéro et
n'altère pas la politique fail-open documentée pour les films et les épisodes
ordinaires quand une métadonnée annexe manque.

Les contrôles `tests/special_season_zero_identity_test.py` exécutent le Core
généré sur des fixtures positives/négatives, notamment Spartacus, un média
opaque et un lecteur à paramètres explicites. **Ces fixtures synthétiques ne
prouvent aucune lecture réseau réelle ni un épisode correct sur Nuvio.**
L'application du code commun aux **bundles publiés** est un étage distinct :
`tests/published_s00_identity_rollout_test.py` bloque la finalisation de
release après `reapply_published_overrides.py` si un seul provider référencé
dans le manifeste possède encore un Bloc d'identité ancien. Le statut du
source code et celui des bytes publiés doivent rester distincts dans le
census, les CI et la mémoire, et aucun provider ne doit être déclaré FULL
pour le seul motif que la révision v18 est présente.

La finalisation `release-finalize.yml` surveille désormais les modifications du
Core partagé, de ProviderBase et de l'applicateur de correctifs afin de
rematérialiser **les bundles publiés**, pas seulement d'exécuter les tests
unitaires de source. Le contrôle read-only `sync.yml` exécute aussi
`tests/published_s00_identity_rollout_test.py` sur les octets effectivement
référencés par le manifeste ; une révision Core obsolète sur un seul provider
fait échouer la vérification de publication. Ces portes attestent la parité
statique et les hashes, jamais l'identité de l'épisode effectivement décodé.

## Sous-titres épisodiques et oracle inverse Brain — 10 novembre 2026

Les sous-titres détachés d'une ligne média sont des **candidats propres à
l'épisode**, jamais un autre catalogue indépendant implicitement fiable. Le
Core `CORE.STREAM_IDENTITY.V1` filtre les sous-titres `subtitles`,
`extCaptions` et `captions` dont les coordonnées explicites saison/épisode ou
TMDB/IMDb contredisent la requête, **sans supprimer la ligne de stream valide**.
Pour une requête spéciale `S00E01`, les sous-titres détachés sans preuve
explicite `S00E01` sont également rejetés (fail-closed), comme les URLs média
opaques non corrélées. Les épisodes ordinaires restent conservateurs : une
piste opaque n'est pas proclamée exacte, mais n'est pas supprimée sans preuve
contradictoire. Le test `special_season_zero_identity_test.py` exerce cette
propriété avec un sous-titre S03 et un sous-titre S00.

Il faut distinguer les **sous-titres renvoyés dans le stream NiakVIO** des
sous-titres éventuellement trouvés après coup par un plugin séparé du client
(Nuvio recommande notamment SubSense). Le Core NiakVIO ne peut pas garantir
l'identité d'une piste ajoutée **après** son retour par une autre extension.
La validation réelle doit collecter l'origine de la piste (embedded / provider
/ extension), l'identité du média sélectionné, et des preuves de synchronisme
sans confondre disponibilité HLS et identité décodée.

Reverse engineering Brain : le runtime partagé
`scripts/provider_patches/anime_catalogue_runtime_common.py` a été exécuté
dans `tests/brain_oracles/animevost_fr/test_reverse_chain.py` contre une API
simulée ; le fichier témoin
`tests/brain_oracles/animevost_fr/provider_repaired_oracle.cjs` corrige
strictement S00 et les sous-titres dans les **tests uniquement**. Le Brain-LLM
reçoit désormais les signatures de risques statiques **du vrai renderer
partagé**, plutôt qu'un simple chemin de wrapper. Le compilateur
`compile_brain_accepted_program_v3.py` conserve les variables
`{binding:season}` et `{binding:episode}` sur les voies épisodiques, sans les
confondre avec un ID de provider. Ces tests n'ont **aucune autorité positive
de réparation** : un flux terminal correct, réellement décodé et persisté
reste à démontrer, et le Brain doit encore produire lui-même sa réparation.

## FORCE — intention explicite liée au planificateur Deep

La voie FORCE utilise une intention de stratégie explicitement validée pour un
seul provider et un périmètre d'exploration. Sa transmission suit la chaîne :

`workflow → canonical Repair → portfolio → Deep CLI → état local Brain → JSON
du planificateur Node → plan exécuté → replay et preuve terminale`.

Le binaire Python `run_adaptive_deep_repair.py` consomme
`--force-preferred-profile` puis appelle
`brain_repair_runtime.bind_explicit_deep_force_profile` immédiatement après
`reset_runtime_state`. Le planificateur doit lire la préférence liée au
processus et refuser les conflits d'environnement, le mode Learning ou la
disparition du mode exploratoire. L'environnement reste une entrée de
compatibilité, jamais une justification pour oublier la préférence CLI.

**La stratégie demandée ne doit jamais être déclarée sélectionnée par défaut.**
Le plan JavaScript doit renvoyer le profil réellement choisi et les indicateurs
`forcePreferredRequested` / `forcePreferredSelected`. Si la préférence a été
perdue, le Brain échoue fermé. Si une stratégie est rejetée par l'expérience
négative ou la sélection causale, ce rejet reste visible et n'autorise pas une
substitution silencieuse. Le garde-fou post-run sur la preuve de sélection
reste obligatoire, mais ne démontre ni génération compilée, ni application
aux octets exécutés, ni lecture média terminale.

Un témoin de régression terrain est le run FORCE 42495157046
(`route_transition_graph_v50` pour `4khdhub`) : entrée CLI correcte,
`allowedProfiles=[v50]`, `postExhaustionStrategyProfile=v50`, mais
`forcePreferredRequested=""` et `forcePreferredSelected=false`.
Le test `tests/brain_force_deep_cli_plan_handoff_test.py` reproduit ce défaut
de contexte, exécute le planificateur JavaScript et garantit le refus en cas
de perte de l'intention. Un Workflow Gate vert reste une preuve de contrat
technique, non une validation d'un provider.

## Brain Deep — un seul contrat de payload entre canonique et adaptateur

Le point d'entrée Deep place `scripts/adaptive_runtime/` **avant**
`scripts/` dans l'ordre d'import. `import brain_repair_runtime` résout donc
`scripts/adaptive_runtime/brain_repair_runtime.py`, pas le fichier canonique.
Cet adaptateur charge `scripts/brain_repair_runtime.py` sous `_BASE`, puis
encadre le transport Python → planificateur JavaScript en lots bornés avec
repli sur fichier pour les gros payloads.

**Règle d'architecture :** la définition des champs de contexte du Brain
(`mode`, `explorationChain`, `forcePreferredStrategy`, `policy`,
`learnedSkills`, `historicalSolutions`, `llmGuidance`,
`negativeMemory`) ne peut exister qu'à un endroit :
`scripts/brain_repair_runtime.py::_planner_base_payload`. L'adaptateur
l'appelle aussi bien pour les plans initiaux que pour la replanification des
parents exploratoires, sans redéfinir son propre dictionnaire partiel.

Un replay FORCE doit porter le profil explicitement demandé jusqu'au
planificateur. L'adaptateur vérifie que chaque plan retourné expose
`forcePreferredRequested` égal à ce profil. Le champ
`forcePreferredSelected` reste un fait causal du planificateur : **il ne doit
pas être forcé à `true`** quand la stratégie est refusée par la mémoire
négative ou une contrainte métier. Les divergences de transport, pertes
d'intention ou batches FORCE multi-provider échouent explicitement. Le retour
`deferred_retry` ne constitue jamais un succès de réparation.

Le témoin réel est le run [FORCE 42500072566](https://github.com/niakw/NiakVIO/actions/runs/42500072566) :
le profil `route_transition_graph_v50` a été exécuté, mais sa préférence
était absente du plan enregistré. Le test
`tests/brain_force_adaptive_planner_bridge_test.py` couvre cette frontière
**réelle** et exécute le vrai planificateur Node ; le Workflow Gate confirme le
contrat au SHA exact. Ni cette vérification ni la progression sandbox vers le
lecteur ne prouvent le média terminal, l'identité du contenu ou une publication.

### 10 novembre 2026 — Cohérence URL média/épisode (Core v20)

Une réponse peut déclarer `seasonNumber=0, episodeNumber=1`, mais contenir
une URL média réellement marquée `S03E01`. La métadonnée du catalogue n'est
pas une preuve supérieure au chemin du fichier ou du player. Le Core partagé
v20 refuse une contradiction explicite dans les chemins SxxEyy ou les paramètres
`season/episode` des URL de stream/source/player, également pour les
saisons ordinaires. Les URL opaques restent sans preuve positive du contenu.
La porte de publication exige cette fonction dans tous les bundles v20, et le
test Spartacus couvre les faux S00 structurés avec des URL S03 ainsi qu'un
faux S01 avec URL S02. Le décodage média réel et le sous-titrage synchronisé
restent à prouver après rematérialisation.


### Quality-sensitive media validation and observed HLS projection (2026-11-14)
Core validation uses a strict bounded candidate probe budget, but now
preserves the first provider mirror **plus** highest-claimed resolution
candidates rather than testing only the first N slots. A 1080p/4K claim
selects a candidate for testing; it never verifies media or identity.
For verified playable HLS master playlists, the actual selected child
variant height is fed back into the Core's title, quality and badges,
including fallbacks from advertised 4K to verified 1080p. Signed URLs
and headers remain byte-identical, untested streams remain unproven.
Runtime stream adapters also retain height/width/resolution metadata.
Quality recovery is distinct from provider repair, route refresh, TMDB
identity, network reachability and native device playback checks.


### Availability observations require TMDB identity parity (2026-11-14)
The scheduled `availability.yml` diagnostic must execute media requests with
the same TMDB metadata credential class used by NiakVIO's native and full Deep
harnesses. Without that identity bootstrap, a provider can never issue
a provider-owned network request; `provider_unreachable` on a credentialless
host is inconclusive, not a provider diagnosis. The availability health step
receives only existing GitHub TMDB secrets, fails closed when absent, and
observes the exact active **Global + France-only** projection union. Its durable
history/report covers the visible projection union while publication manifests
remain unchanged by the workflow. This report-only signal never grants activation,
disabling, playable-media or correct HD/4K proof.


### Deep 1080p / 4K gap oracle (2026-11-14)
The authenticated availability artifact records upstream announced heights, raw
returned heights and measured playable dimensions independently. Its 1-stream
budget is insufficient to pronounce absent 1080p/4K. A separate read-only Deep workflow derives up to eight representatives from the
**current active Global+France bytes**, one per published `sourceRuntimeFamily`,
while preserving movie/tv/anime and projection diversity. It tests a bounded,
quality-aware candidate set with current TMDB identity and media/duration
validation, and emits only source SHA, provider bundle digest, media-type
category, counts and quality-height tiers. Its positive
HD/4K signal requires both measured height and verified content identity, never
an advertised tag alone. This oracle cannot write provider code or alter the
manifest; Brain repair must still generate and replay an improvement.


### Complete bounded stream variant diagnostic (2026-11-14)
The default Deep candidate validator retains its early exit at a verified
720p stream to avoid cost in production/Learning. The independent read-only
HD/4K completeness lab sets `probe_all_selected_quality_variants=true`
and tests every quality-ranked candidate already inside the same strict
three-stream cap; no extra URLs outside the nominated candidates are probed.
The wider observation cannot grant publication or falsely report 4K without
validated terminal bytes, measured height and film/episode identity. This fixes
a diagnostic sampling bias, not the provider's video qualities by itself.


## WAF-limited bulk activation

Production onboarding has an explicit `bulk_offline_contract_live_unverified` path for cohorts whose live probes cannot be treated as authoritative from GitHub-hosted runners because provider WAF / anti-bot layers reject CI egress.

This path is intentionally weaker than `FULL OK` and cannot manufacture runtime evidence. Activation requires the exact post-rebuild Provider v3 bytes, minimizer fixed-point, Node syntax, provider identity/ownership contract, a valid declared public origin, and exact provenance hashes. Activated rows remain `live_unverified`, `strict_activation_eligible=false`, `runtime_evidence_eligible=false`, with `live_native_validation_pending`. Only a later WAF-capable/native replay may promote the provider to `FULL OK`.

`live_unverified` nevertheless carries **bounded execution authority** for the exact provider-owned route plan that passed the offline activation contract. Canonical rematerialization must preserve that plan so census/native replay executes the same logical provider instead of silently replacing it with a zero-route bundle. This preservation never upgrades `routeProofVersion`, `proofAuthority`, `runtime_evidence_eligible` or playback status; only later live/native evidence may do that. A rematerialization that turns such a provider into `gate_runtime_plan_missing` is therefore pipeline drift, not evidence that the provider itself broke.

Large onboarding waves are **proof-partitioned**, not all-or-nothing. Each candidate is independently evaluated against the same exact-byte offline contract. Eligible candidates may be published even when siblings are blocked; blocked identities remain non-active with explicit blocker evidence and continue through route discovery/Brain recovery. A wave with zero eligible providers still fails closed. This prevents one bad candidate from freezing dozens of unrelated valid integrations without weakening any per-provider proof gate.

Portfolio publication targets are **exactly 60 active Global and 60 active France providers**. Route-qualified continuation waves are capacity-bounded per projection: they first fill any movie/tv/anime coverage below 20 providers, then use workbook score/rank to fill the remaining slots to 60. Qualified overflow stays non-active standby knowledge instead of pushing a manifest above 60. France-only identities remain first-class catalog rows (`general=false, vf=true`) and must never leak into Global.

Proof-driven activation enforces the same boundary at the **mutation step**, not only during route-wave selection. `activate_bulk_proven_providers.py` may activate a staged identity only when the current pending census reports fresh `FULL OK`, `testedThisRun=true`, every declared lane is currently verified, no Brain check remains, and the exact `provider-disabled/` bytes match the census source SHA. It then consumes only a structured current onboarding rank/score and refuses any addition that would move Global or France above its target. A fully proven candidate with no structured current priority remains pending as `portfolio_priority_missing`; a proven candidate beyond projection capacity remains pending as `portfolio_projection_capacity_reached`. Neither state is provider failure authority, and neither causes automatic retirement of an already-active provider. This closes the path where a proof-valid bulk wave could otherwise bypass the 60/60 portfolio ceiling during publication.


### Invariant de publication : versions cache Global / VF

Toute génération client-visible est publiée atomiquement par `CORE - Finalize Accepted Release`. Le finalizer reconstruit d'abord l'autorité Provider v3 complète, exporte les baselines historiques de `manifest.json` **et** `vf/manifest.json`, puis `sync_release_versions.py` applique les invariants suivants :

- changement client-visible d'un provider existant → version provider strictement supérieure ;
- changement client-visible Global **ou VF-only** → version de release/manifest strictement supérieure ;
- provider France-only → version calculée depuis la baseline VF, sans fuite dans Global ;
- bytes provider content-addressed modifiés → nouveau filename/hash, jamais mutation silencieuse du même fichier ;
- toutes les projections (`manifest.json`, `vf/manifest.json`, no-anime, VF no-anime, catalogue/package/sources) sont resynchronisées sur la même version de release.

`CORE - Manifest Version Guard` contrôle également les commits directs : un changement de manifest ou de ligne provider sans bump correspondant échoue avant d'être considéré comme une publication valide. Une nouvelle génération de finalizer annule les générations supersédées ; chaque run reste néanmoins épinglé sur son SHA accepté et le drift-gate interdit la publication si des inputs exécutables ont changé entre-temps.


## Réactivation lifecycle depuis un census exact

Un provider \`disabled-retained\` désactivé uniquement par une décision automatique
\`auto_off_current_architecture_*\` peut être réactivé **sans Repair Brain** lorsque
le census canonique courant démontre que les mêmes bytes sont terminalement
lisibles et sans contradiction sur toutes ses lanes déclarées.

L'autorité est \`scripts/reactivate_disabled_from_current_census.py\`. Elle exige le
SHA source immuable du census, l'identité byte-identical de l'artefact
\`provider-disabled/\`, des verdicts \`OK\` et des lignes brutes
\`playable_verified\` pour chaque lane, l'absence de wrong-content/contradiction,
et une route authority observée couvrant les mêmes lanes. Le Provider patch et
le registry de domaine doivent être inchangés depuis le SHA testé. Les
désactivations manuelles, sécurité, shutdown ou autorité épuisée ne sont jamais
éligibles.

La transaction ne modifie pas le provider. Elle enregistre la preuve
\`current-census-exact-byte-terminal-v1\`, remet uniquement l'état d'activation à
vrai, puis le lifecycle déplace les mêmes bytes vers \`providers/\`. La
production-freshness reconnaît ensuite cette preuve exacte. Toute divergence de
bytes ou de DATA d'exécution annule l'autorité et impose une nouvelle validation.

Le Current Bytes Census doit dispatcher explicitement Provider Disabled
Lifecycle après la persistance : un push produit avec \`GITHUB_TOKEN\` ne
redéclenche pas de workflow \`push\` GitHub Actions.


### 2026-11-19 — Preserving no-anime and client transport authority

The release exposes four intentional consumer manifests: Global root, France vf/, Global no-anime/ and France vf-no-anime/. The two no-anime variants are supported features, not obsolete Hub46 aliases. Official Nuvio acceptance staging resolves relative provider bundle filenames from the actual manifest directory, exactly as a repository client should, and refuses paths outside providers/ and provider-disabled/. Explicit VF/no-anime selection is honored even if a historical native scope matrix exists. `manifest-hub46.json` and `native-hub46/manifest.json` are retired publication artifacts. Native Labs execute Global and VF independently; temporary union files may exist only outside the tracked release tree for diagnostics that require a single input.


## Cohérence HLS source × variante × pistes — 19 novembre 2026

Un master HLS n'est pas une qualité fixe. Les propriétés publiques d'une ligne NiakVIO
doivent décrire ce que le lecteur peut réellement sélectionner sans fusionner des faits
issus de variantes incompatibles. Le Core conserve désormais une matrice par
`#EXT-X-STREAM-INF` : URL de variante, résolution/qualité, bande passante,
`AUDIO` group, `SUBTITLES` group et langues réellement rattachées à ces groupes.

Quand plusieurs résolutions existent, `quality` devient `Adaptive`; le maximum
présent dans le master reste une capacité `hlsMasterMaxQuality`, jamais la qualité
garantie au démarrage. De même, `language=MULTI` n'est publié que si toutes les
variantes observées exposent le même ensemble multi-audio. Si les groupes diffèrent
(par exemple une variante Hindi seule et une autre Hindi/English/Français/Español),
la langue publique reste inconnue et la matrice garde la vérité par variante.

Les sous-titres HLS `TYPE=SUBTITLES` sont des pistes **intégrées au média**. Ils ne
sont jamais injectés dans `subtitles` / la liste des addons de sous-titres. Leur
métadonnée interne porte `source=integrated` et `sourceName=Intégré`; le client
doit les présenter comme source « Intégré » séparément des addons externes.


### Oracle résidentiel : ordre réseau et DNS du client natif — 19 novembre 2026

Ordre autoritatif : `bootstrap client/AVD -> baseline egress + snapshot DNS -> Tailscale connect -> restauration DNS pré-tailnet -> sélection/attestation exit -> client officiel -> preuve player -> nettoyage`. Le profil GitHub WAF est mesuré avant toute connexion Tailscale ; le profil résidentiel seulement après attestation. Une réussite HTTP/browser reste un diagnostic de transport, jamais une preuve de flux terminal ou de lecture.


### Autorité d'exécution diagnostique ≠ autorité de mutation — 19 novembre 2026

Un provider actif dans les projections canoniques Global/VF peut être exécuté en lecture seule par un oracle transport explicitement ciblé même lorsque `authorityRepairEligible=false`. Cette exécution sert uniquement à observer le comportement des bytes déjà publiés ; elle ne permet ni génération, ni application, ni matérialisation d'un patch. L'autorité de mutation Brain/Repair reste régie séparément par l'arbiter de domaine/lifecycle.

La sélection automatique des replays résidentiels reste limitée aux états transport/environnement autorisés. L'exception ne s'applique qu'au cohort explicitement nommé et aux identités actuellement actives ; une identité disabled, absente ou pending n'acquiert aucune autorité par simple nomination. Toute promotion fonctionnelle exige toujours une preuve terminale exacte.


## 2026-12-08 — Native TV content evidence: two independent, non-promoting diagnostic channels

The production Android TV NuvioTV proof chain remains `provider materialization → official client repository/provider load → exact requested TMDB work/season/episode → stream row → production player → terminal HLS/segment transport → actual decoded picture/audio/subtitle topology → noncircular media identity`. Neither the mere presence of a screen capture nor a matching URL checksum crosses the identity boundary.

1. **Visual reuse triage.** `scripts/native_tv_visual_probe.py` reads only already-produced official ADB `player-result` PNGs, requires a unique READY player terminal for the exact provider/fixture before attribution, and tests quantized-color similarity plus equal observed duration across different works. It emits `FIELD_NATIVE_VISUAL_REUSE_SUSPECT`, written into fixture logs by `run_native_corpus_tv_suite.sh` and ingested by `engine_v2/scripts/diagnose-native-reader.mjs` as `nativeVisualReuseDiagnostics`. UI leftovers, zero-stream screenshot directories, invalid PNGs and ambiguous attempts cannot be promoted. Visual resemblance is **suspicion only**, not a content-ID validator, frame-decode verifier, Repair mutation instruction, or publication gate.

2. **Node enriched/minimal URL-context differential.** `scripts/native_provider_identity_sidecar.cjs` runs the two existing read-only, SHA-pinned Node worker contexts. `scripts/native_identity_context_relation.cjs` compares exact transient URL digests in-memory, returns **only** bounded overlap counts, status enum and `proofAuthority=false`; it does not fetch another page or segment. `scripts/emit_native_node_context_marker.py` validates the sidecar's source SHA, provider/fixture, schema and authority before emitting `FIELD_NATIVE_NODE_CONTEXT_DIFF` into the native fixture log. The Brain exposes `nativeNodeContextDiagnostics`; no new automatic provider mutation, certified identity, or publication may result. Enriched/minimal context differences and expiring media signatures can both cause URL divergence; the diagnostic cannot identify the cause alone.

Both channels are complementary to — and strictly subordinate to — `gate_native_identity_playback_join.cjs`. They preserve privacy (no raw address, HLS query, token, cookie, host, or URL checksum in the **new** diagnostic reports), use bounded resources, and isolate diagnostic failure from provider failure. Independent source-pinned tests `48086508881` (stale-player frame attribution), `48095681199` and `48095918305` (Node context old-red/new-green with SHA-scoped bridge) validate the code only, not Android playback. For four real-provider TV family evidence consult `MEMORY.md` and archived native run `48079287382`; no new certified provider repair.


### Healthy player is not media identity: evidence-debt scheduling

An official Android TV `FIELD_NATIVE_PLAYER state=ready` and an observed `FIELD_NATIVE_RESULT count>0` may count as player/extraction reachability, but **never imply the returned work/episode is correct**. When the independent `FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN` is incomplete, `engine_v2/src/native-proof-debt.mjs` now produces bounded, non-publishing `nativeProofDebtTasks` for Brain reporting. Strategy selection uses only the strict join's observed blocking stage, the privacy-safe Node enriched/minimal context differential (if present), and the cross-work visual reuse diagnostic (if present). It prioritizes suspected cross-work collisions, never assumes URL nonoverlap proves different content, and returns conflicting attempts for provenance reconciliation. This is diagnostic acquisition, **not** a Repair strategy, provider mutation permission, a learning promotion, or media certification. `engine_v2/scripts/diagnose-native-reader.mjs` includes the explicit policy `proofDebtTaskProviderMutationAllowed=false` and `proofDebtTaskPublicationAuthority=false`; the original `priorities` and production join gate remain unchanged.

Source-pinned independent TestBench `48098103170` (old-red/new-green) validated stage-specific methods, budgeted family case separation and full Brain receipt after the initial negative `48097835512` detected a missing visual `fixtureA` field, then repaired. Neither is real NuvioTV post-fix media proof.

**2026-12-08 strict-source clarification:** In a real PixelCopy NuvioTV replay of Kurage and Neko-Sama, every Node enriched identity row was `unknown/insufficient_identity_metadata`, even where the official player decoded video and Node/native URL digests differed. The native join now checks the *Node-side source-identity statuses before URL overlap* when assigning its **blocking stage**: all-unknown source identity → `stream_identity_unverified` / `source_episode_identity_coordinate`; explicit unresolved source contradiction → `conflicting_evidence`; a confirmed source identity with non-matching native signed URLs → `node_native_stream_hash_unmatched` / context or final-media tracing. This changes diagnosis only, never the strict `exact_stream_join && transport_verified` gate or publication, provider mutation and native-playback authority. Zero provider repairs are certified by this classification. The raw URL and signed HLS parameters are not persisted; the Brain receives only bounded sanitized status counts and scoped evidence-debt tasks.

The context-differential marker also carries **bounded, privacy-sanitized counts** from the enriched and minimal Node modes, never stream URLs or hashes. When an official Android TV fixture returns zero native streams while enriched Node returns streams and minimal Node returns zero, Brain schedules `official_vs_node_request_context` before revisiting the provider extractor. This is diagnostic direction only, not success or a provider mutation.

**Canonical targeted fixture selection (2026-12-08):** The NuvioTV targeted workflow previously checked `targetFixture` only against the legacy `nuvio-client-lab.json` fixtures, rejecting valid global rotating movies at resolve time. It now reuses `rotating_corpus.fixture_by_slug` with a bounded slug syntax and strict lane membership; the *same* canonical fixture and runtime are then consumed by sidecar/restage/native runner. The three-provider Interstellar test no longer fails as a preflight fixture error. This behavior is proven old-red/new-green in independent NiakVIO-TestBench `48172763980`. An accepted target only establishes a valid test invocation, not correct film bytes or a functional reader.

**Rotating movie corpus remediation (2026-12-08):** The original global three-lane corpus has 32 movie, 32 series and 32 anime fixtures. All **32 movie rows lack `expectedDurationMinutes`**, although all 64 episodic entries carry a runtime. The title/duration fallback cannot be exercised on those movie fixtures. Root cause: `scripts/build_recent_global_lab_corpus.py` previously read `discover/movie` (which omits the detailed runtime) and never fetched `movie/{id}`, whereas it already fetched TV season/episode runtimes. The movie builder now validates the exact movie ID and release year from TMDB *details*, requires an integer duration of 60–360 minutes, and refuses an unverified runtime instead of manufacturing a value. An all-or-nothing backfill for the **existing** 32 IDs preserves ordering/other lanes and may run under a bounded main-only GitHub workflow using TMDB credentials if available. An empty credential or incomplete details are environment/metadata blockers, never provider failure; no edit to production manifests/providers or automatic provider activation is allowed. Tests also report the exact missing-runtime census before and after the backfill.

**TMDB metadata fallback — title + duration (2026-12-08):** When a provider has no usable TMDB ID/category of its own, the fixed test fixture remains the reference for the requested work. A *provider-owned* movie title (or genuinely descriptive source/filename, never just a TMDB-derived presentation description) and the duration **measured by the official NuvioTV production player** can jointly establish a fallback identity: absolute deviation from the known reference duration up to **10% = strong**, >10% and up to **20% = acceptable**. Unknown, incomplete, unbounded, or >20% duration never promotes; signed URL rotation remains subject to the exact selected-stream guard; a source declaring a contradictory category/year, an ambiguous same-title release, a wrong filename/episode, or an explicit source contradiction is refused. The existing native HLS/READY/video dimensions/transport join stays mandatory, and neither duration nor a URL alone proves terminal frame identity. For a TV series, title+duration identifies only a plausible show/episode candidate: a particular episode still requires independent season/episode coordinates. A source-correct season/episode with an explicit identity remains on the existing higher-authority path. Legacy sidecars with a bare `expected_title_alias` cannot be silently promoted by the new native gate. The Node offline lab also stops promoting **unknown identity from duration alone** (the legacy broad ratio default was 0.55–1.80). This is a shared identity-evidence fix, not a provider or manifests mutation.

**Timeout family (2026-12-08):** A source-unknown route with an exact `FIELD_NATIVE_PLAYER state=timeout failure_stage=timeout` and no healthy decoded sibling is a **native player/transport failure first**, not a bad film identity inferred from URL rotation. The strict gate emits `official_player_timeout`; the Brain schedules the nonpromoting `official_player_timeout_trace` for the official client’s transport and failure timing. Separate source-identity debts persist; no timeout promotes a stream or triggers automatic provider mutation.

On real client work, collect these tasks only as pointers to obtain *new* independent episode/film and terminal media observations and retest exactly the new source bytes; never use their presence to activate a provider.

The archived official-TV replay workflow also source-pins the **completed PixelCopy Kurage/Neko-Sama cohort** and may re-run the current strict join and Brain *diagnostic* over the exact original player logs plus sidecars, substituting only ephemeral copied log markers. It asserts eight missing-promotion outcomes and four source/context-specific next evidence choices. This proves interpretation of previously observed real-client evidence, **not** playback on updated JS/provider bytes.


### Official-TV player screenshot foreground ownership and adaptive evidence parity (2026-12-08)

The `FIELD_NATIVE_PLAYER state=ready` terminal marker, successful HLS transport, source URL hash join, and even a screenshot are **orthogonal evidence**. The official ADB run 48096224489 produced player-result PNGs for Purstream that contained a near-black frame, a Netflix logo, and an Android TV launcher for *The Wolf of Wall Street*, while ExoPlayer declared READY. These must not be interpreted as genuine decoded frames of the requested work. Neko-Sama separately reproduced 1500.149 seconds for two distinct anime works; one was `duration_conflict` with no video dimensions. This is diagnostic suspicion only.

The visual evidence chain is now: exact source-pinned fixture log + exact provider `FIELD_NATIVE_PLAYER` READY terminal + exact player-result PNG + a **bounded foreground observation after screencap**. `scripts/capture_native_device_frontend.sh` calls `scripts/native_tv_foreground_ownership.py` solely on the TV `player-result` phase; the helper makes one time-bounded `adb shell dumpsys activity activities` observation and logs only an enumerated owner (`official_app_foreground`, `foreign_app_foreground`, `unknown`). It never persists the raw activity name, launcher package, screenshot content, or any media URL; its post-capture timing is a diagnostic limitation rather than an ownership certificate. `scripts/native_tv_visual_probe.py` accepts this marker only when tied to the exact screenshot filename and fixture log; a known foreign app is `foreign_app_surface`, and missing/unknown witness is `foreground_unverified` — neither can produce a cross-work visual reuse hypothesis. Even an official-app foreground witness is **not content identity or decoder proof**; segment/frame and independent title/episode identity remain separate gates.

An adaptive TV fixture is a real official client execution, not lower-authority fallback evidence. `scripts/run_native_catalog_fallback_tv.sh` must emit the same privacy-safe `FIELD_NATIVE_NODE_CONTEXT_DIFF` from its source-attested `provider-identity.json` as `run_native_corpus_tv_suite.sh` emits for seeds. Cross-work visual marker fanout includes all existing canonical per-fixture logs from the current targeted provider job, not just `FIXTURES` from the seed loop; fail closed on missing/bad snapshots. Real archived Kurage 48096224489 demonstrated the prior gap: Black Clover and Dr Stone carried sidecars but lacked Node context log markers, while nonadaptive Super Dragon Ball Heroes retained it. The exact-source independent TestBench 48101909719 proved old-red/new-green with a real shell producer against bounded private sidecars.

The independent TestBench 48103816985 proves old-red/new-green for foreground selection on 12 representative images and a mocked `adb` activity observer, with neither client JavaScript nor actual media URL fetched. `.github/workflows/brain-native-evidence-preflight.yml` runs the new ownership and visual regression tests on source changes. The independent durable Brain proof-debt TestBench 48101219163 likewise confirms source-scoped identity investigations persist while never granting automatic provider mutation or publication. Historic archive replay 48100553311 proves 12 nonpromoting tasks across 11 real older TV fixtures; a later generation remains strictly bound to its own native SHA and run ID. **Zero new functional provider repairs**, and the four production manifests remain protected.


### Actual video pixels must be observed inside the production Player Activity

The `player-result` ADB screencap is a *post-terminal frontend snapshot*. The production TV test explicitly calls `activity.finish()` after collecting `LastPlaybackDiagnostics`; the asynchronous screenshot watcher may consume `FIELD_NATIVE_PLAYER` only after that exit. In a real NuvioTV run, some `player-result` PNGs were Android TV Launcher or another application's splash, despite READY/HLS 200. A post-capture package-owner witness can exclude known foreign frames, but cannot turn a later screenshot into a decoded video frame.

**Source-of-frame contract:** `scripts/native_tv_visual_probe.py` now considers cross-work visual resemblance exclusively on the two private `official-player-live-0.png` and `official-player-live-1.png` snapshots produced by UIAutomator *inside* the attached NuvioTV `MainActivity` before UI track testing and Activity finishing. It requires a unique exact-provider/fixture READY terminal, unique exact-fixture `FIELD_NATIVE_PLAYER_LIVE_CAPTURE frames=2 during_player=true proof_authority=false`, unique exact-fixture `FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT frames=2 source=inside_production_player proof_authority=false`, and both actual PNGs. Missing/bad/black captures never prove picture. Late `tv-*-player-result.png` may still be included as non-authoritative frontend diagnostics, but has **zero visual comparison authority**, even if post-screenshot foreground reports `official_app_foreground`. The output is still a nonpromoting *suspicion* only; a positive private in-player frame is not independently verified title, season, episode, continuous decode or audio tracks.

Actual source-pinned run 48096224489's private in-player captures were visually near-black (or a brief Netflix logo), **not sufficient decoded media identity**. The late post-terminal Neko-Sama similarity evidence from 48079287382 is superseded by this stricter source attribution. Independent exact-source TestBench `48105303887` passed old-red/new-green with 16 negative/positive source-attribution cases and full Brain ingestion, 0 provider mutations. The two-generation archived native Brain replay `48104502065` passed 19 source-pinned real fixtures: 11 from the older cohort and 8 from the newer, with exactly 2 absent adaptive Kurage context markers safely reconstructed from the old source's attested sidecars; all 19 remain unverified-content investigations, **0 certified repairs**.


### Separate native build environment nonexecution from provider identity and decoded frames

The 2026-12-08 official-TV run `48105659700` established that a Gradle classpath dependency fetch can return **Maven Central HTTP 429 before any NuvioTV APK/PluginManager/QuickJS provider invocation** (both Kurage fixtures). A missing `FIELD_NATIVE_PROVIDER_LOAD_RESULT` in this case cannot be called a mismatching provider digest, zero streams, source defect or failed TV player.

`scripts/native_gradle_environment_probe.py` reads only already-produced bounded Gradle and same-fixture TV logs; when it sees exact Gradle classpath HTTP 429 and **no native execution markers**, it appends a privacy-reviewed, route-scoped `FIELD_NATIVE_BUILD_BLOCK` enum. Both normal and adaptive TV runners call it before the unchanged strict `gate_native_identity_playback_join.cjs`. That gate continues to **exit nonzero** and reports `blocking_stage=environment_blocked_gradle_dependency_http_429`, never `complete=true`, `exact_provider_bytes=true` or media proof. On contradictory real provider events, the blocker is not accepted. The common `engine_v2/scripts/diagnose-native-reader.mjs` requires the typed marker and joined stage, writes `nativeBuildEnvironmentBlockDiagnostics` separately from provider failures; `engine_v2/src/native-proof-debt.mjs` emits no provider identity/Repair tasks for an unbuilt app. The Brain memory ingester writes these only into source/run-pinned bounded **`nativeBuildEnvironmentBlocks`**, not the ordinary reader rows or a publishing decision, with raw Gradle URL/artifact names omitted. The four manifests, providers and app runtime are not mutated by a compiler failure.

Infrastructure remedy: `.github/workflows/native-corpus-device-targeted.yml` now enables the Gradle dependency cache and caps concurrent matrix jobs at **2**, instead of issuing simultaneous uncached Maven classpath resolutions from every provider family. The independent TestBench [run 48150614728](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48150614728) independently reproduced old wrong attribution and validated exact new Brain/gate verdict using **both original official Kurage Gradle logs**. A successful current-byte Android TV retry is still needed before saying Maven 429 is solved in deployment.

Visual sampling is also subject to a temporal source contract. The official in-activity UIAutomator helper in `scripts/native_player_diagnostics_codegen.py` previously saved images at **t0 and t+800 ms** after the native player's diagnostics terminal, often showing black preroll or the static `NiakVIO native reader` label. The source now keeps the same two private filenames, screenshot app ownership, client route and strict downstream reader gates, but waits **4000 ms** before the second screenshot, with no seeking or fake decoder. The official [run 48105659700](https://github.com/niakw/NiakVIO/actions/runs/48105659700) already demonstrated in an older 800ms run that the second French-Manga private frame contains a visible scene candidate whereas its first is black. Independent TestBench [48151450709](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48151450709) passed old-red/new-green for the new generated Kotlin and real archived visual facts; neither the screenshot nor metadata `Played` proves correct film/episode or terminal decode. New media evidence must always come from source-pinned official NuvioTV, with independent identity/track verification and zero publication authority until proven.

**Still zero newly certified functional providers**, irrespective of these shared harness and Brain fixes.


### Media3 SurfaceView ground truth versus UIAutomator black-window screenshots

The 2026-12-08 official-TV NuvioTV artifact `48151879312` on **tested** source `11fcc48b45f8cb8fccffe9fe42c1fe1f1158d285` demonstrates two Kurage anime routes reaching native production `LastPlaybackDiagnostics=Played`, 640×360 and different durations, with actual visible in-player PNGs, but **no independent correct episode identity and no Node/native stream digest join**. Kurage's previous Gradle Maven Central HTTP 429 was environmental and no longer occurred in this exact run. Treat this as a route/reader witness and unresolved media identity, not a functional repair. Prior Neko-Sama/Purstream near-black UI PNGs alone cannot establish decoder failure.

Full-screen NuvioTV Media3 uses **`PlayerView` with `SurfaceView`**, whose actual video buffer can be absent or misleading in Android UIAutomator's window screenshot. Therefore `scripts/native_player_diagnostics_codegen.py` (the **test-only Kotlin source generator**, never a modification of official NuvioTV client or provider) adds a separate `PixelCopy.request` of the attached activity's actual nested production `PlayerView.videoSurfaceView` using API26+, a 640×360 bounded bitmap, callback + 1800ms timeout and exact fixture-scoped private filenames. Its two sample points coincide with the existing UIAutomator screenshot at t0 and t+4 seconds; no media URL modification, seeking, player substitution or forced resolution. It logs a typed, privacy-reviewed `FIELD_NATIVE_SURFACE_FRAME_CAPTURE` enum only. `PixelCopy` failure or absent SurfaceView yields a **nonexecution diagnostic**, not a broken provider or falsified zero stream.

The host `export_native_player_live_frames.sh` now exports the two *separate* `official-video-surface-0/1.png` files through exact official-app `adb run-as` / app-private external fallback; it fully validates bounded PNG structure/decompression, including legal highly compressed almost-black frames below the old 4096-byte heuristic. Export polls only once the real in-app PixelCopy marker exists and stays bounded. `scripts/native_tv_surface_ownership.py` requires exactly one original in-app capture (`frames=2,status=copied`), at least one successful app-private exporter receipt, matching valid PNG bytes and exact fixture. Normal and rotated TV scripts append the gate's source-scoped `FIELD_NATIVE_SURFACE_VISIBLE_ARTIFACT` marker. `scripts/native_tv_visual_probe.py` prioritizes the stronger `official_player_surface_pixelcopy` source when all facts join; otherwise retains the legacy `official_player_live` or `post_terminal_nonproof`. The current Brain's temporal evaluator compares aligned pixels only inside one official client activity, emits enum/fractions, and discards all pixel buffers from exported report JSON.

To avoid false shared-content accusations, the temporal evaluator requires changing visible pixels **within each distinct fixture** before two works with equal durations/color histograms can become merely `suspected_cross_work_visual_reuse`. `engine_v2/scripts/diagnose-native-reader.mjs` accepts strictly source-scoped `FIELD_NATIVE_VISUAL_TEMPORAL`, never secrets or false authorities; `engine_v2/src/native-proof-debt.mjs` selects `official_player_terminal_frame_probe` for a static official player before considering a provider URL repair. The Brain memory ingester persists strict temporal evidence state and nonauthoritative tool selection in a provider-byte/source/run-scoped ledger. No visual observation, PixelCopy success, HLS 200 or Media3 `READY` **establishes season/episode, language, real 1080p or 4K, validated audio/subtitles or terminal decoded media**; independent exact content, segment transport and client verification remain required.

Independent TestBench **successes**: [#48154292110](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48154292110) static-UI rejection, [#48154991385](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48154991385) actual archived source-pinned native screenshot→Brain→memory replay, [#48156341297](https://github.com/niakw/NiakVIO-TestBench/actions/runs/48156341297) PixelCopy source/authorized ADB/private PNG CRC old-red/new-green with historical official screenshot nonregression. Those are **host/synthetic and archived-source proofs**, not a successful official NuvioTV PixelCopy run. A new source-pinned official Android TV compile, two-frame buffer sample and identity gate are mandatory before qualification. The four production manifests/providers/ProviderBase remain unchanged. **Zero certified functional repairs.**


### Strict native evidence publication boundary

The provider README/results importer must not equate `evidenceComplete` and an official `player:healthy` observation with functional playback. New TV entries require the **same artifact's** provider+fixture+client `FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN` to attest exact provider bytes, matching stream, independent identity and successful transport; the collection gate must record positive media evidence and the in-player temporal probe must show a changing visible-scene candidate. Missing, contradictory or stale native witnesses are fail-closed. This is an evidence publication gate, not a provider mutation or a replacement for multiple verified decoding frames. Previously retained historical entries are not silently requalified by this change.


### Media-type-aware Brain identity-debt strategy (2026-12-08)

The strict native identity join emits \`request_type\` derived only from the actual official-client route, movie/tv/anime, or unknown if no native stream or ambiguous routing. Brain diagnoses the native request type and, for movies with \`stream_identity_unverified\`, selects \`provider_owned_movie_title_and_runtime\` instead of the episode-coordinate tool. Provider-owned means a real independent source-title witness; TMDB/request-injected labels and generic resolution labels do not establish title identity. The verified TMDB runtime, a native full-length duration within 10% or 20%, and the same exact content stream can subsequently be cross-checked, but none alone proves the movie or grants repair/publication authority. Missing/old type metadata retains the conservative legacy tool.


### Android TV movie evidence: source-pinned Brain/LLM handoff

The completed official native three-family replay (NiakVIO 48186586373, original device run 48172573874) diagnoses movie category only from same-log NuvioTV route events; it does not invent a title from TMDB. Even when the corpus reader report is incomplete, a single exact provider/fixture/client/type negative identity join can persist as non-promoting Learning memory if original execution and strict fail-closed provenance agree. NiakVIO-Brain-LLM's validated gitlink now imports that bounded debt with the same digest and manifest scope and routes it to a read-only \`verify_provider_owned_movie_title_runtime_provenance\` task, instead of episode coordinates or automatically patching provider JS. Source owned name/year, native media duration tolerance (10/20%), source-to-terminal stream binding and moving decoded video plus audio remain required prior to qualification. A ready player, HTTP 200 and a playback duration alone are insufficient. Unproven identities are never provider success or release authority.


### 2026-12-09 — Breadth without false family inheritance

Census-based causal scheduling now separates distinct unverified catalogue sources even if their runtime archetype, network symptom and generic resolver architecture match. The dispatch gate preserves executed experiment fingerprint deduplication and exhausted-profile memory, while the family planner's opt-in source isolation prevents a failed oracle on one provider from hiding unrelated sites. A validated transferable family skill continues to permit bounded sibling validation and eventual trusted fanout, but never automatic provider production publication without independent current-byte native media/identity proof. Autopilot 48189386171 demonstrated distinct Learning, Fast Repair, Remat and transport cohorts covering 34 distinct targets without modifying the disabled 26.

### Portfolio source-state ingestion and cross-stage script evidence (2026-12-09)

The 52-source exact-census GitHub-runner probe is persisted only as nonauthoritative bounded enum evidence, with 28 site-validated and 24 unresolved origin statuses. The validated Brain LLM adapter consumes this context via real request_from_checkout and compact prompt without copying URL/host/token/headers, never equating an HTTP response to native source identity, a decoded medium or provider mutation authority.

The common Brain causal selector now recognizes when one executed candidate both newly reaches an HTML player and independently fetches safe external script resources. A positive stage advance with an observed script receipt can therefore yield the distinct player_response_continuation_v1 diagnostic, provided the exact source/execution, origin, 2xx response shape, parent-child stage rank, identity contradictions and same-parent negative memory guards all pass. This was independently replayed on two original Frenchstream/Neobam Learning memories in TestBench 48193022698. It is not yet a new working provider until generated bytes compile, materialize, execute and pass real official NuvioTV correct-content terminal decoding/audio and sibling regression.

**Official Android TV zero-extraction status-family split (2026-12-09):** Brain 2264cb0b now preserves two independently observed NuvioTV request-class families instead of treating completed zero streams as one cause: Papadustream 2xx-only with one original fixture and Zone-Streaming mixed 2xx/4xx with five original TV fixtures. Both are *unattributed HTTP status observations*, not response-body validation, WAF proof, wrong-episode proof or mutation authority. Brain LLM CI #48254688386, security #48254688296, CodeQL #48254688929 and source-pinned independent TestBench #48254854896 passed on the updated Brain. The TestBench replayed six real saved native rows old-versus-new (without new emulator or provider network execution), requiring correct source run/manifest/provider hash and refusing inferred repairs. Next owner-level evidence must map each response to search/detail/episode/script/player/terminal stage with safe response-shape enums before Brain is allowed to generate a family candidate. No official correct-work decoding certification was added: 0 new provider repairs.

**Official Android TV response-hint pipeline (2026-12-09):** The native client PluginRuntime log includes the URL path, response length and first 300 characters; the NiakVIO transient sanitizer formerly kept only HTTP class. New source-owned harness classifies ephemeral request path to a closed resource-kind enum and response prefix to a closed response-shape enum; logs do NOT persist URL, host, token, body or hash. Native JS report validates the same enums, Brain ledger persists a bounded *same-event* tuple `(httpClass, resourceKindHint, responseShapeHint)` only for selected TV QuickJS-zero fixtures, external Brain adapter projectors source-pin and whitelist the tuples, and Brain routes 2xx-only versus mixed 2xx/4xx to distinct read-only investigative strategies. These remain global-client observations, not proof the provider owned the request, parsed valid content, decoded a video or earned mutation. Legacy fixture rows with no hints retain old status-only strategies. Brain 0147d069 CI #48256239484, CodeQL #48256239900 and security #48256239418 all SUCCESS; NiakVIO native evidence preflight #48256129754 SUCCESS on harness changes. This source update triggers a bounded two-provider (Papadustream and Zone-Streaming) native TV replay for new evidence, not presumed success.

**Brain native response-hint classification hardening (2026-12-09):** Brain 2af2f69a adds fail-closed tuple/HTTP type validation and uses the complete observed 2xx/4xx class family (including an unpaired 4xx) rather than the subset with path/prefix hints. It refuses 5xx and inconsistent/malformed tuples instead of silently treating them as successful 2xx extraction. Brain CI #48256986965, CodeQL #48256988209, security #48256986820 and independent old/new safe-HTTP-hint TestBench #48257232220 all succeeded on exact tested sources. The independent TestBench uses fake secret-bearing NuvioTV-format log lines, not newly observed Papadustream/Zone site bodies. Original source-pinned TV execution #48256460354 uses earlier NiakVIO 2dcff237 and awaits independent media/identity/source result validation. No provider JS or manifest changed; no new decoded-content repair certified.


### Canonical stream-work identity versus native playback (2026-12-17)

Cross-provider work identity must use **independently provider-owned catalogue IDs**, compared by namespace: TMDB movie/TV, IMDb, TVDB, AniList or MAL, with explicit S/E coordinates for episodes. A title (translated, alias or provider supplied), release year, media duration, display name, filename and signed media URL are **not universal work identifiers** and cannot promote `match`. Do not equate numerically identical IDs across different catalogues without an independently verified external-ID crosswalk. The new `scripts/canonical_media_identity.cjs` owns the bounded comparison contract. A provider-supplied ID must pass the managed worker's provenance gate; request-injected presentation IDs are not independently observed catalogue evidence. The current managed worker supports `tmdb-direct-route-v1`; general IMDb/other-ID provider proof requires an explicitly validated managed source-authority bridge before it can count as live evidence.

`scripts/native_provider_identity_sidecar.cjs` now records ID-backed status on source-pinned Node rows; the native join refuses title+duration promotion. Separately, `native_playback_verified` reports a genuine healthy decoded native reader with verified media transport, regardless of Node/native signed URL hash overlap. This is diagnostic native capability, **not** catalogue identity or publication authority. FULL identity proof remains conservative until the authoritative native/Node source correlation and correct-work evidence are demonstrated. Activity/activation eligibility must be evaluated separately from FULL identity certification and must never confuse missing ID metadata with a playback failure. These changes do not activate any provider or imply newly decoded media.

## 2026-12-17 — Budgeted source-owned named-reader recovery (Brain-only)

A curated terminal's publicly linked, inert Next.js app-layout script may enumerate named reader templates with separate TMDB and IMDb bindings. Generic Brain recovery invokes all top-level names with at most four concurrent workers; its nested resolver uses a configurable per-reader visit budget (default 12, 4–24 allowed), records budget-exhaustion events, and may deliberately increase that bound for an exhaustive Repair experiment. Budget exhaustion is **incomplete exploration**, not a failed player or a playable stream. This avoids treating a successful CI or an HTML iframe as media proof.

HLS/DASH candidates are followed to source-attested child playlists, initialization and first segment bytes; DASH/WebM Cluster signatures are permitted only as media after a separately recognized EBML init. MIME/200 alone is insufficient. New optional reader event counters are stack-attributed at the provider worker and propagated through sanitized Brain summary/delta memory without signed URLs or old-schema drift. Published provider bundles and Global/VF/no-anime manifests remain unchanged until functional replay and NuvioTV decoding are proven.

## 2026-12-17 — Preserve published Core request-token ownership during Brain install

The generated Brain adaptive wrapper must decorate the CommonJS exported getStreams if available **without overwriting globalThis.getStreams**. The preexisting global may be the Core's cross-entrypoint delegate and current request-token owner. Replacing it with the decorated export can synchronously re-enter the managed provider and abort its own pending Next.js script fetch with NUVIO_PROVIDER_SUPERSEDED. If no CommonJS export is decorated, Brain may decorate the global as fallback. This contract is generic across providers and preserves Core's actual stale-request cancellation. It is verified against the current published Corsflix JS plus the source-owned app-layout and by an isolated dual-owner Core fixture. Publication of a functional provider still requires a genuine source/stream/client replay.

## 2026-12-17 — One-shot census-qualified terminal-extraction Repair cohort

The Provider Repair Parallel Batch Proof workflow keeps offline planning on ordinary pushes and the older manual 44-provider audit. Only a deliberately changed trigger with mode terminal-family-current-census-closed-loop authorizes one bounded push-time Fast→current-source-proof→restore latest published JS→Brain→tests cohort, iff latest batch plan agrees on unique terminal-extraction/mixed_embed_resolver/network_zero_result/chain family and exact IDs in latest repairQueue, and census run IDs agree. The trigger must be a changed file of this commit; a later unrelated push cannot re-run it. Read-only permissions, no published provider/manifest mutation or certified playback, and only sanitized scalar/count/ID outcomes are uploaded for the one-off push. Distinct causal origins require separate evaluation and official NuvioTV playback proof.

For Brain-generated direct named-reader video, video/mp4 MIME, file extension or HTTP 206 without an observed MP4/EBML/Ogg/TS prefix is a false-positive transport result. Even this signature is not proof of actual film identity, decoder or audio/subtitles.

## 2026-12-17 — Movie identity on source-owned reader-host page, OFF readers are not Repair targets

Brain/Repair diagnoses and fixes reusable provider paths, site-specific player discovery/extraction, request-to-work binding, network/session/WAF and Nuvio compatibility. It NEVER attempts to repair a down external player service; such a reader is skipped. Media transport evidence must still be verified, but a working player/CDN does NOT need a separate film title, filename, duration or catalogue ID.

For a movie site with source-owned Next.js records, verify independently emitted TMDB ID and, when independently requested/resolved, IMDb ID against the movie PAGE THAT HOSTS READER CHOICE, before enumerating third-party hosts. Require actual same-origin movie route, Movie structured-data witness and server-serialized independent record, rejecting request-reflected path-only IDs, wrong works, IMDb contradictions, challenge pages and unrelated recommendation links. The proof authorizes only verified-transport reader rows from the matched page. Identity is propagated from that page via the generated Brain output; the managed provider worker accepts it only under source code provenance for source-owned-reader-page-tmdb-v1 and the Nuvio client matches exact same-namespace TMDB/IMDb. Native video decode, media origin/headers, quality/audio/subtitles and season/episode verification remain separate. This lane is movie-only; TV/anime S/E require independent episode-page coordinates.

Current published Corsflix Core contains request-supersession delegates that can abort late generic Brain reader enumeration. The reusable mechanism proves the movie page and enumerates named readers BEFORE invoking the legacy native wrapper, caches results within the call, preserves native rows first and does not disable stale-request cancellation. Source-pinned exact Corsflix published JS plus current real movie page/app/layout confirmed 18 attempted readers exactly once on matched page, 0 on wrong work, and one result only when deliberately mocked reachable MP4. Offline readers were not mutated, no external Next.js code executed. No new published provider bundle, four manifests changed, or official NuvioTV decoded frames certified.

### Exact TMDB-only source-page route and source-ID crosswalk (2026-12-17)

For supported streaming movie sites, generic Brain tries a same-origin ID-only /movies/<TMDB> detail URL before any title-slug fallback. Source navigation never authorizes film identity: the returned server-emitted movie record (and independently known TMDB→IMDb crosswalk, when available) must still match. Resolve TMDB external ID evidence before accepting that page so a contradictory IMDb is not silently overridden. If TMDB provides no title or IMDb, the already-verified page can supply the IMDb used to build the site's own IMDb-addressed named reader templates. This is a site access/dataflow repair only, not a third-party reader repair. Real current Corsflix short routes /movies/969681 and /movies/634649 return HTTP 200 with correct source-owned movie records. Current published parent+Brain source-pinned replay: with only TMDB request and no TMDB metadata, 18 named reader attempts; wrong independently crosswalked IMDb, zero reader attempts. All terminal reader positives in this replay are mocked; zero Android TV decode.

### Bounded fairness across independently named reader hosts and Deep Repair network capacity (2026-12-17)

The Brain source-owner movie-page match is performed once before reader host exploration. Generic recovery must GET every named reader's initial document before opening deeply nested third-party iframes, reuse the observed response even if the host is OFF (no redundant retries of the same root), and select promising direct video/source transport tags ahead of dense unrelated iframe trees. A source tag or 200 is only a scheduling hint: media proof still requires real bounded transport bytes and HLS/DASH segment checks; stream work identity remains tied only to the independently matched source-owned movie page. Deterministic output retains original reader ordering and per-reader recursion budgets, even when execution order is optimized.

Deep Repair's exact V5 compiler must understand both the original and the seeded resolver shapes to preserve extension-only media probing; a generated JS candidate passing standalone tests is insufficient if the real adaptive_runtime_recovery_v5 patcher cannot compile/apply it. The exact current Corsflix parent and current origin options were compiled via _apply_adaptive and tested in provider_worker. With 30 total permitted network requests, the original 20-distinct-host cap is saturated by the streaming page and 18 hoster origins, leaving too little room for CDN children. The bounded source_owned_reader_budget helper grants up to min(maxFetches,36) distinct domains ONLY when the candidate's managed patch_profile explicitly declares source-owned movie reader discovery; all other source families retain the prior cap. This does not alter total requests, response bytes, timeouts, redirects, SSRF/DNS checks or any player availability.

Source-pinned real HTTP comparison reached 20 distinct domains on 22 requests with cap20, and 26 distinct domains on 30 requests with cap30; BOTH returned zero verified streams. A bounded mock with 18 readers, early dense iframe trees and a late valid MP4 confirms OLD Brain failed and NEW produced the one genuine binary-verified mock reader. Zero native NuvioTV playback certified, production providers/manifests unchanged.

### Strictly scoped source-owned movie-reader worker request quota (2026-12-18)

The current source-owning site may advertise 18 named reader hosts and nested third-party iframe/player chains. Deep Repair's default 30 worker requests was demonstrably insufficient: the real Corsflix parent+generic Brain performed 72 requests with 42 rejected on a known movie, despite finding the site's proper movie page and all 18 reader names. The boundedFetchesForCandidate gate returns max(configured,128) **only** for attested managed adaptive_runtime_recovery patch options declaring movie, scripted_request_mining and 1–3 clean HTTPS source_reader_origins; unrelated/invalid profiles keep their original 20/30 ceilings. The health checker uses that limit in the actual worker and the independently preexisting capped distinct-host selector (36). Total response bytes, per-response bytes, timeout, DNS/private-host/WAF checks and playable-media plus catalogue identity gates remain untouched. Two live worker replays on the current JS produced 0 budget denials at 128 and 18 named reader attempts each, but 0 verified playable media, so this is a harness-capacity fix and NOT a certified provider repair.

### Read-only exact published-provider FFmpeg decoder witness (2026-12-18)

A live provider can be genuinely **terminal-decodable** without being certified under the independent work-ID or official Android TV policy. TestBench's generic `provider_real_hls_decoder_witness.py` runs the manifest-selected published JS in the actual `provider_worker.cjs`, holds signed HLS URLs and Referer only in process memory, calls real FFprobe and FFmpeg for bounded video+audio decoding, validates per-episode source coordinates and distinct ephemeral CDN host/path tuples, and tests nonexistent episodes. Report explicitly distinguishes `realDecodedEpisodes`, `negativeControlsPassed`, `distinctMediaHostPaths`, `catalogueContentIdentityVerified=false`, and `officialNuvioTvDecoded=false`. Store the sanitized read-only JSON receipt separately from durable Repair acceptance and native certification.

For current Neko-Sama Dr. STONE S01E01/S01E02, 2/2 real 720p H.264+AAC stereo FFmpeg decodes (49 frames each, 2.1 s), 1/1 missing-episode negative, 0 budget denials, and distinct transport endpoints. This is a valuable **positive capability signal** for source-owned episode-player retrieval, not proof the returned video is the requested TMDB work nor Android TV native decoding. No stream URL, token or response body is persisted.

### Exact URL assertions in Brain tests and release CodeQL gate (2026-12-18)

CodeQL `py/incomplete-url-substring-sanitization` High findings on synthetic URL membership checks must be repaired in the test itself by comparing parsed HTTPS scheme, exact hostname and path, not ignored or dismissed. The generated Core/Brain runtime retains all its own host and media validation. Independent TestBench workflow #50228627459 physically decoded two Neko-Sama Dr. STONE episode video/audio samples and supplied a source-byte-pinned, sanitized read-only JSON receipt. This is native FFmpeg decoding on a GitHub runner, NOT official NuvioTV Android TV decoding, independent content-ID verification, or a repair acceptance.

### Current-byte external decoder attestation as an execution-policy input (2026-12-18)

A provider's failed hosted census does NOT always mean its JS extractor is broken: compare with independently source-pinned real-media decoding on the exact current manifest-selected JS. The Brain batch-plan generator validates the read-only FFmpeg witness by source-byte SHA256, active lane, 14-day freshness, 2+ distinct HLS transport endpoints with actual video+audio decoded, explicit missing-episode negative and false native/identity/Repair/publish flags. Where the **same current JS bytes** decode independently yet the census says no media, assign a separate `harness-compatibility | source-pinned-ffmpeg-vs-census` family; never mix with a sibling's ordinary terminal-extraction failure. The Brain Repair batch executor revalidates the witness before suppressing automatic mutation on those bytes. The explicit architecture-FORCE path remains, and stale/missing/changed proofs restore normal Repair. This neither changes census status nor certifies the work or official NuvioTV playback.

Current source-pinned 98-provider census: Neko-Sama isolated as diagnostic-only, Anime-Sama remains an eligible terminal Repair; all 66 unresolved providers and 5 dynamic variant-debt cases preserved, 31 family groups vs 30 before. Store sanitized report under `automation/brain-source-pinned-ffmpeg-decoder-witness-2026-12-18.json` and the regenerated `automation/provider-repair-batch-plan-latest.json`, with previous plan historical snapshot untouched.

### Bounded named-reader traversal selects explicit player edges (2026-12-18)

A provider-owned film page that matches TMDB/IMDb authorizes inspection of its named reader routes, not every linked article. Inside the named-reader subgraph only, generic Brain resolve now uses namedReaderEvidenceUrls: structural iframe/video/source/embed attributes, player UI anchors, literal player/media assignments, and directly advertised media; general url extraction remains for other provider families. An unowned link without player evidence cannot consume that reader's 12-route budget simply because its URL includes /video/. All current SSRF guards, request recipes, source page work identity, native Core request ownership and terminal binary/manifest segment checks remain intact.

The generic new event source_owned_named_reader_unowned_links_ignored records one bounded causal occurrence per affected reader page, sanitized count/delta without URLs or host names. Source-pinned exact Corsflix published JS plus current actual movie HTML and layout, with mock reader replies: 22 irrelevant docs/0 iframe/0 streams before; 0 docs/iframe reached/1 mock byte-signature stream after; 18 readers tried both times. This is a generated Brain regression only, not a decoded film or a new certified provider. Four manifests and provider JS bytes remain unchanged.

# NiakVIO Brain architecture evolution

Review-only self-evolution proposal generated from sanitized Learning evidence.

- Proposals: 1
- Policy changed: false
- Human merge required: true

## method_exhaustion

Priority: high

2 repeatedly failing repair profile(s) show that known methods are not solving the provider.

Recommendation:
Propose a genuinely different repair/evidence capability or compose existing capabilities differently; do not widen an arbitrary retry counter.

Targets: scripts/run_brain_learning_sandbox.py, tests/brain_*

## New strategy blueprints

### representative_native_transport_alignment_v1 — harness-compatibility|mixed_embed_resolver|harness:native-policy-reachable

Providers: 1jour1film0626, arrowtv, cinegram, cinetimes, dulourd, fexini, franime, fullanime

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

### representative_native_transport_alignment_v1 — harness-compatibility|html_scraper|harness:native-policy-reachable

Providers: aniflix-uno, animejlprovider, ihavenotv

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

### browser_session_transport_bridge_v1 — harness-compatibility|mixed_embed_resolver|harness:browser-profile-only

Providers: animeonsen, waveanime

Trigger: a real browser session reaches provider content while direct/native-like fetch remains challenged or inconclusive

Method: isolate the minimal browser-only requirement (JavaScript execution, cookie/session continuity, redirect or fetch semantics) and prototype an opt-in provider-domain browser-backed transport bridge with strict domain/session isolation and platform capability gates

Acceptance: same provider route succeeds through the bounded bridge; cookies/session remain provider-scoped; no provider-code mutation; playback proof required before status promotion

### representative_native_transport_alignment_v1 — harness-compatibility|mixed_embed_resolver|harness:residential-exit-native-reachable

Providers: film-a-revoir, voirserie

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

### representative_native_transport_alignment_v1 — harness-compatibility|mixed_embed_resolver|harness:native-policy-inconclusive

Providers: watch-cartoon-online

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

### player_script_request_bootstrap_v1 — known-family-exhaustion|media_extraction_gap|document_request_contract_mining_v2

Providers: shuttletv

Trigger: Three distinct executable children of document_request_contract_mining_v2 were execution-negatively exercised without terminal media. Successful player documents are still reached, so another route/recipe permutation is no longer the right hypothesis.

Method: add a distinct bounded player-script request-bootstrap executor: statically inspect successful player HTML/JS for fetch, XHR, axios or ajax request programs; resolve only literal or statically-resolvable provider-owned request targets and safe bindings; replay them with the existing provider session/header context; then pass successful responses through the existing media/identity validators. Never execute arbitrary page script, persist response bodies/tokens, or grant playback/publication authority from request discovery alone.

Acceptance: new capability is causally distinguishable from existing families; bounded executable implementation exists; targeted test proves progress or resolution; identity/content safety is preserved; green-lane non-regression passes

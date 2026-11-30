# NiakVIO Brain architecture evolution

Review-only self-evolution proposal generated from sanitized Learning evidence.

- Proposals: 1
- Policy changed: false
- Human merge required: true

## method_exhaustion

Priority: high

5 repeatedly failing repair profile(s) show that known methods are not solving the provider.

Recommendation:
Propose a genuinely different repair/evidence capability or compose existing capabilities differently; do not widen an arbitrary retry counter.

Targets: scripts/run_brain_learning_sandbox.py, tests/brain_*

## New strategy blueprints

### player_response_continuation_v1 — existing-primitive-evolution|media_extraction_gap|player_response_continuation_v1|bounded-player-path-intent-v1

Providers: shuttletv

Trigger: Exact-parent player_response_continuation_v1 execution reached provider-owned player scripts but the existing media-intent primitive rejected a dominant bounded player-path family before any request row could be admitted.

Method: evolve the shared media-intent primitive in-place: after the existing sensitive-action deny-list, admit only bounded path segments watch/embed/play. Preserve static URL compilation, same-origin enforcement, GET/POST and body validation, request dedupe, row bounds, manual redirects, identity validation and all terminal/native playback gates. Do not execute page JavaScript and do not persist URLs, headers, bodies or tokens.

Acceptance: player-path requests become bounded static candidates; rows are extracted and executed only under existing safety gates; provider-owned response documents or terminal media advance the frontier; identity is not contradicted; native decoded playback remains required for product success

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

### representative_native_transport_alignment_v1 — harness-compatibility|mixed_embed_resolver|harness:native-policy-inconclusive

Providers: watch-cartoon-online

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

### representative_native_transport_alignment_v1 — harness-compatibility|mixed_embed_resolver|harness:residential-exit-native-reachable

Providers: voirserie

Trigger: GitHub Node/browser transport is challenged or diverges before provider-code breakage is established

Method: use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation

Acceptance: harness/client divergence classified; browser or native transport reachability is not promoted to playback; provider JS mutation remains forbidden without implementation evidence

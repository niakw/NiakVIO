#!/usr/bin/env python3
import base64
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (ROOT / ".github/workflows/native-corpus-device-targeted.yml").read_text(encoding="utf-8")
tv_suite=(ROOT / "scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
# A broad targeted TV run must exercise more than one fixture per canonical
# lane without making global/default runs expensive. Explicit fixture requests
# remain exact and are never silently widened.
assert 'NATIVE_ROTATING_PER_LANE=1' in tv_suite
assert 'NATIVE_ROTATING_PER_LANE=2' in tv_suite
assert 'NIAKVIO_TARGET_FIXTURES:-' in tv_suite
assert 'NIAKVIO_TARGET_FIXTURE:-' in tv_suite
assert '--count-per-lane "$NATIVE_ROTATING_PER_LANE"' in tv_suite
assert '3 * NATIVE_ROTATING_PER_LANE' in tv_suite
assert 'TARGETED_CANONICAL_FILTER=1' in tv_suite

assert "FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT client=tv" in tv_suite
exporter=(ROOT / "scripts/export_native_player_live_frames.sh").read_text(encoding="utf-8")
assert 'adb exec-out run-as "$package" cat' in exporter
assert "official-player-live-${frame}.png" in exporter
assert 'signature == b\'\\x89PNG\\r\\n\\x1a\\n\'' in exporter
assert tv_suite.index("player-live-export.log") < tv_suite.index(":app:connectedFullDebugAndroidTest")
assert tv_suite.index("FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT") < tv_suite.index("FIELD_NATIVE_EVIDENCE_INSTRUMENTED")
assert "native-evidence/${{ matrix.device }}/**" in workflow
# Native Purstream #49447486947 and Mugi #49435518896 finished their
# official test but hung for hours in an emulator-runner stdout pipe. Keep
# broad corpus budgets, cap only exact single-provider/fixture TV work.
assert "timeout-minutes: ${{ matrix.device == 'tv' && matrix.provider != 'declared-type' && matrix.fixture != 'all' && 55 || 220 }}" in workflow


required = (
    "Resolve latest official client HEADs (audit contract drift first)",
    "scripts/check_nuvio_client_upstreams.py",
    "--clients nuvio-tv nuvio-mobile nuvio-desktop",
    "--paths-only --no-fail",
    "scripts/resolve_nuvio_lab_heads.py",
    "health-output/native-target-current-client-drift.json",
    "health-output/native-target-current-client-heads.json",
    "latest_official_head=true accepted_ref_only_for_audit=true",
    "steps.heads.outputs.tv_sha",
    "steps.heads.outputs.mobile_sha",
    "steps.heads.outputs.desktop_sha",
    "target_providers:",
    "target_fixture:",
    "residential_exit:",
    "source_sha:",
    "brain_candidate_experiment_json:",
    ".github/triggers/native-residential-transport-targeted.json",
    "id-token: write",
    "TS_OAUTH_CLIENT_ID: ${{ secrets.TS_OAUTH_CLIENT_ID }}",
    "TS_AUDIENCE: ${{ secrets.TS_AUDIENCE }}",
    "TS_EXIT_NODE: ${{ secrets.TS_EXIT_NODE }}",
    "TS_TAG_NAME: ${{ secrets.TS_TAG_NAME }}",
    "tailscale/github-action@064b10558093f38325e838ddea35486bdc6b1d5c",
    "Snapshot pre-Tailscale DNS policy and baseline egress",
    "scripts/preserve_runner_dns.py snapshot",
    "Restore pre-Tailscale DNS policy before native runtime",
    "scripts/preserve_runner_dns.py restore",
    "Select and attest residential exit immediately before native runtime",
    "scripts/verify_waf_exit_route.py baseline",
    "scripts/verify_waf_exit_route.py verify",
    "tests/waf_exit_route_attestation_test.py",
    'scripts/verify_waf_exit_route.py select --exit-node "$TS_EXIT_NODE" --attempts 3',
    "FIELD_NATIVE_RESIDENTIAL_EXIT active=true egress_attested=true",
    "FIELD_NATIVE_RESIDENTIAL_DNS tailscale_accept_dns=false action_override_restored=true resolver_equivalence=runner_pre_tailnet",
    "native-target-provider-scope.json",
    "Enable targeted Mobile same-source engine differential",
    "NIAKVIO_NATIVE_COMPARE_ENGINES=1",
    "FIELD_NATIVE_ENGINE_COMPARE_MODE enabled=true",
    "NIAKVIO_NATIVE_PLAYER_GATE_BLOCKING=1",
    "FIELD_NATIVE_PLAYER_GATE_MODE blocking=true requirement=production_playback_verified",
    "native_manifest_projection import active_provider_manifest",
    '"manifest": "manifest.json"',
    '"manifest": "vf/manifest.json"',
    '--manifest "$NIAKVIO_TARGET_MANIFEST"',
    "NIAKVIO_PROVIDER_SCOPE_MATRIX=",
    "NIAKVIO_TARGET_PROVIDER=",
    "NIAKVIO_TARGET_FIXTURE: ${{ matrix.fixture }}",
    'target_fixture = str(payload.get("targetFixture") or "").strip()',
    'raise SystemExit(f"unknown native target fixture: {target_fixture}")',
    'if residential and not providers:',
    'raise SystemExit("residential native transport proof requires explicit target provider(s)")',
    "targeted native provider cohort is capped at 8",
    "native-corpus-${{ matrix.device }}-${{ matrix.provider }}-${{ matrix.projection }}-${{ matrix.fixture }}-${{ github.run_id }}",
    "inputs.device == 'all' && inputs.target_providers == '' && inputs.target_fixture == ''",
    "Diagnose sanitized targeted native evidence for Brain",
    "engine_v2/scripts/diagnose-native-reader.mjs",
    "FIELD_NATIVE_TARGETED_BRAIN_DIAGNOSIS",
    "${{ matrix.device }}-native-corpus-*-brain.json",
    "retention-days: 8",
)
# The official targeted resolver must admit GLOBAL rotating fixtures, not
# just the 17 legacy regression fixtures. The old implementation rejected
# interstellar-2014 even though sidecar and reader already accepted it.
assert 'from rotating_corpus import fixture_by_slug' in workflow
assert 'canonical_target = fixture_by_slug(target_fixture)' in workflow
assert 'FIELD_NATIVE_TARGET_FIXTURE_AUTHORITY state=canonical' in workflow
assert 'fixture_slugs = set()' not in workflow
assert 'nuvio-client-lab.json").read_text' not in workflow[workflow.index('if target_fixture:'):workflow.index('from native_manifest_projection import active_provider_manifest')]
import sys
sys.path.insert(0,str(ROOT / "scripts"))
from rotating_corpus import fixture_by_slug
for slug in ("interstellar-2014", "interstellar", "breaking-bad-s01e01", "jujutsu-kaisen-s01e01"):
    record=fixture_by_slug(slug)
    assert record["tmdbId"] and record["lane"] in ("movie","tv","anime")
assert fixture_by_slug("interstellar-2014")["expectedDurationMinutes"]==169
try:
    fixture_by_slug("unrecognized-test-film-2025")
    raise AssertionError("missing fixture must be rejected")
except KeyError:
    pass

for needle in required:
    assert needle in workflow, needle

assert "steps.resolve.outputs.tv_sha" not in workflow
assert "steps.resolve.outputs.desktop_sha" not in workflow
assert 'ref = str((clients.get(key) or {}).get("accepted_ref") or "")' not in workflow
assert workflow.index("Resolve latest official client HEADs") < workflow.index("Resolve selected devices and manifests")
assert "no stale fallback" not in workflow or "latest official" in workflow

dns_snapshot = workflow.index("Snapshot pre-Tailscale DNS policy and baseline egress")
connect = workflow.index("Connect native client host to Tailscale")
dns_restore = workflow.index("Restore pre-Tailscale DNS policy before native runtime")
exit_node = workflow.index("Select and attest residential exit immediately before native runtime")
prepare = workflow.index("Checkout accepted official client and stage corpus once")
mobile_snapshot = workflow.index("Create Mobile AVD snapshot on cache miss")
tv_snapshot = workflow.index("Create TV AVD snapshot on cache miss")
desktop_runtime = workflow.index("Execute focused provider in official macOS Desktop runtime")
mobile_runtime = workflow.index("Execute six works across every provider in isolated Mobile emulator")
tv_runtime = workflow.index("Execute six works across every provider in isolated Android TV emulator")
assert prepare < mobile_snapshot < dns_snapshot < connect < dns_restore < exit_node
assert prepare < tv_snapshot < dns_snapshot < connect < dns_restore < exit_node
assert exit_node < desktop_runtime < mobile_runtime < tv_runtime

assert "continue-on-error: true" not in workflow[connect:exit_node], "native residential connection must fail closed"
connect_block = workflow[connect:dns_restore]
attest_block = workflow[exit_node:desktop_runtime]
assert "timeout-minutes: 4" in connect_block, "Tailscale connect must be wall-clock bounded"
assert "timeout-minutes: 2" in attest_block, "residential egress attestation must be wall-clock bounded"
assert "matrix.residential == true" in workflow
assert "matrix.device == 'mobile' && matrix.provider != 'declared-type'" in workflow
assert "manifest-hub46.json" not in workflow
assert "native-hub46/manifest.json" not in workflow
# TV now prepares the official TMDB BuildConfig capability before the
# usual Desktop/Mobile/TV staging; all four calls must preserve the same
# canonical Global/VF projection, not a retired hub46 route.
assert workflow.count('--manifest "$NIAKVIO_TARGET_MANIFEST"') == 6  # Four canonical stage calls + two isolated candidate byte checks
assert 'prepare_native_tv_tmdb_contract.py --repo-root niakvio --client-root nuvio-tv' in workflow
assert "matrix.manifest" in workflow and "matrix.projection" in workflow
# Bounded TV-only diagnostic runtime guard for meowtv targeted runs. It is
# exact-diff audited, never applies to candidate rematerialization, and is not
# a human-UX/playback/production authority.
apply_guard = workflow.index("Apply bounded native TV POST fetch timeout guard")
set_up_gradle = workflow.index("Set up Gradle runtime")
assert prepare < apply_guard < set_up_gradle
assert workflow.index("Apply bounded native TV POST fetch timeout guard") < tv_runtime
guard_block = workflow[apply_guard:set_up_gradle]
assert "matrix.device == 'tv' && matrix.provider == 'meowtv'" in guard_block
assert "matrix.candidateRematerialize != true" in guard_block
assert "python3 niakvio/scripts/apply_native_tv_post_fetch_timeout_guard.py nuvio-tv" in guard_block
assert "python3 niakvio/tests/native_tv_post_fetch_timeout_guard_test.py" in workflow
assert "python3 niakvio/tests/native_tv_post_fetch_timeout_guard_test.py" in workflow[workflow.index("Fail fast on native TV sidecar and generated Kotlin contracts"):apply_guard]
assert "Prime Android adb server" in workflow
assert "prime_android_lab_adb.sh" in workflow
# A cached guest's adb authorized key must match the already-running host
# daemon. The fresh runner used to start ADB before restoring ~/.android/adb*;
# it then booted successfully but remained "adb: device unauthorized" for
# ten minutes (native run 44762494993, both isolated TV jobs).
for device in ("Mobile", "TV"):
    cache = workflow.index(f"Restore {device} AVD snapshot and matching debug signing key")
    rebind = workflow.index(f"Rebind {device} adb authorization after AVD cache restore")
    create = workflow.index(f"Create {device} AVD snapshot on cache miss")
    assert cache < rebind < create
    block = workflow[rebind:create]
    assert "bash niakvio/scripts/prime_android_lab_adb.sh" in block
    assert "guest_auth_bypass=false" in block
assert workflow.count("FIELD_NATIVE_ADB_AUTH_REBOUND client=") == 2
assert workflow.count("bash niakvio/scripts/prime_android_lab_adb.sh") == 3
assert "adb disable-verity" not in workflow
assert "adb root" not in workflow
assert "avd-v6-${{ runner.os }}-mobile-api35-google_apis-x86_64-pixel_2" in workflow
assert "avd-v6-${{ runner.os }}-tv-api31-android-tv-x86-tv_1080p" in workflow
assert "~/.android/adb*" in workflow
assert "~/.android/debug.keystore" in workflow
assert "avd-v5-" not in workflow
assert "avd-v2-" not in workflow
assert "harden_nuvio_mobile_device_test.py" not in workflow
assert "prepare_native_corpus_client.py mobile" in workflow
assert "matrix.device == 'desktop' && 'macos-15' || 'ubuntu-latest'" in workflow
assert "git -C nuvio-desktop lfs pull" in workflow
assert "native_desktop_upstream_test_compat.py nuvio-desktop" in workflow
assert ":composeApp:buildMacosPlayerBridge" in workflow
assert ":composeApp:prepareMacosPlayerRuntime" in workflow
assert "run_native_corpus_desktop_suite.sh" in workflow
assert 'test "$(uname -s)" = "Darwin"' in workflow
assert 'restage_native_corpus_client.py desktop --fixture "$fixture"' not in workflow
assert '--provider "$NIAKVIO_TARGET_PROVIDER" --manifest "$NIAKVIO_TARGET_MANIFEST"' in workflow
assert '"fixture": target_fixture or "all"' in workflow
connect_tailnet = workflow.index("Connect native client host to Tailscale")
setup_jdk = workflow.index("Set up JDK")
checkout_client = workflow.index("Checkout accepted official client and stage corpus once")
setup_gradle = workflow.index("Set up Gradle runtime")
attest_exit = workflow.index("Select and attest residential exit immediately before native runtime")
desktop_runtime = workflow.index("Execute focused provider in official macOS Desktop runtime")
clear_exit = workflow.index("Clear native residential exit and transient network state")
brain_diag = workflow.index("Diagnose sanitized targeted native evidence for Brain")
upload = workflow.index("Upload sanitized native corpus logs")
assert setup_jdk < checkout_client < setup_gradle < dns_snapshot < connect_tailnet < dns_restore < attest_exit < desktop_runtime < clear_exit
assert clear_exit < brain_diag < upload
assert workflow.count("Connect native client host to Tailscale") == 1
assert "verify_waf_exit_route.py clear || true" in workflow
assert workflow.count("verify_waf_exit_route.py baseline") == 1
assert workflow.index("verify_waf_exit_route.py baseline") < connect_tailnet
assert 'rm -f "${NIAKVIO_NATIVE_DNS_STATE:-}" "${NIAKVIO_NATIVE_EGRESS_STATE:-}"' in workflow
assert "for attempt in 1 2 3 4 5" not in workflow

# Transient candidate runs must never contaminate the published-device evidence.
helper = (ROOT / "scripts/prepare_native_candidate_remat.py").read_text(encoding="utf-8")
for needle in (
    "NIAKVIO_PROVIDER_NATIVE_PLAYER_HEDGE_V27",
    "NIAKVIO_HLS_TS_WRAPPED_AAC_RENDITION_V20",
    "NIAKVIO_PROVIDER_NATIVE_FETCH_CAPABILITY_GATE_V28",
    "NIAKVIO_PROVIDER_NATIVE_BLOCKING_ORIGIN_PRIORITY_EXPERIMENT_V29",
    "NIAKVIO_PROVIDER_NATIVE_BLOCKING_ORIGIN_PRIORITY_EXPERIMENT_V29",
    "requiredCoreMarker",
    "unsupported source-owned native candidate marker",
    "candidate did not materialize required source-owned Core marker",
    "candidateJsSha256",
    "publishedBaselineJsSha256",
    "officialTvTestAssetByteMatched",
    "productionPlaybackVerified",
    "publicationAllowed",
    "generatedByBrain",
    "sha256(asset) != candidate_sha",
    "NIAKVIO_PROVIDER_SCOPE_MATRIX",
    "app/src/androidTest/assets/niakvio/p000.js",
    "candidate staging scope must contain exactly the requested provider",
):
    assert needle in helper, needle
assert "candidate_rematerialize:" in workflow
assert "candidate_required_marker:" in workflow
assert "source_sha:" in workflow
assert "brain_candidate_experiment_json:" in workflow
assert "candidateRequiredMarker" in workflow
assert "candidate marker without isolated candidate materialization" in workflow
assert "Brain candidate experiment exceeds bounded input" in workflow
assert "Brain candidate experiment requires isolated V29, V30 or V31 materialization" in workflow
assert "NIAKVIO_PROVIDER_NATIVE_HLS_ROOT_RECEIPT_V30" in workflow
assert "NIAKVIO_PROVIDER_NATIVE_HLS_RECEIPT_DEDUPE_V31" in workflow
assert "NIAKVIO_PROVIDER_NATIVE_HLS_RECEIPT_DEDUPE_V31" in helper
assert 'ref: ${{ inputs.source_sha || github.sha }}' in workflow
assert 'ref: ${{ matrix.sourceSha }}' in workflow
assert 'NIAKVIO_SOURCE_SHA: ${{ matrix.sourceSha }}' in workflow
assert '--brain-experiment-json "$NIAKVIO_BRAIN_CANDIDATE_EXPERIMENT_JSON"' in workflow
assert '--source-sha "$NIAKVIO_SOURCE_SHA"' in workflow
assert workflow.count('--required-marker "$NIAKVIO_CANDIDATE_REQUIRED_MARKER"') == 2
assert workflow.count('NIAKVIO_CANDIDATE_REQUIRED_MARKER: ${{ matrix.candidateRequiredMarker }}') == 2
assert "candidateRematerialize" in workflow
assert "candidate native replay requires TV, one active provider and an exact fixture" in workflow
assert "matrix.candidateRematerialize == true" in workflow
assert "scripts/prepare_native_candidate_remat.py --verify-staging" in workflow
assert workflow.index("Rematerialize isolated ProviderBase candidate for official TV test") < workflow.index("Checkout accepted official client and stage corpus once")
assert workflow.index("Checkout accepted official client and stage corpus once") < workflow.index("Verify candidate bytes in official TV instrumentation assets")
assert "always() && matrix.candidateRematerialize != true" in workflow
assert "name: native-candidate-" in workflow
assert 'NIAKVIO_MANIFEST_URL=https://raw.githubusercontent.com/${GITHUB_REPOSITORY}/${NIAKVIO_SOURCE_SHA}/${NIAKVIO_TARGET_MANIFEST}' in workflow
assert 'NIAKVIO_ALLOW_LOCAL_MANIFEST=0' in workflow
assert "published_manifest_https=true" in workflow
assert "candidate_asset_local=true playback_authority=false" in workflow
assert "niakvio/automation/native-candidate-remat-proof.json" in workflow
assert workflow.count("name: native-corpus-${{ matrix.device }}-") == 1
assert "native-hub46" not in workflow

# Staging alone is not execution: the official manager downloads the published
# repository bytes. Candidate runs instead require a separate SHA-attested
# real-PluginRuntime oracle, explicitly denied production playback authority.
assert "NIAKVIO_NATIVE_CANDIDATE_SHA256=$CANDIDATE_SHA" in workflow
assert 'proof["officialTvTestAssetByteMatched"] is True' in workflow
assert workflow.index("Verify candidate bytes in official TV instrumentation assets") < workflow.index("Set up Gradle runtime")
tv_suite = (ROOT / "scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
tv_loader = (ROOT / "scripts/augment_native_provider_loading.py").read_text(encoding="utf-8")
for needle in (
    "--candidate-execution-sha256",
    "NIAKVIO_NATIVE_CANDIDATE_SHA256",
    "FIELD_NATIVE_CANDIDATE_ORACLE_FAILED",
    "FIELD_NATIVE_CANDIDATE_ORACLE_OBSERVED",
    "FIELD_NATIVE_CANDIDATE_RESTORED",
    "official_plugin_manager=true",
    "production_playback_authority=false",
):
    assert needle in tv_suite, needle
for needle in (
    "candidate_execution_sha256",
    "native local candidate oracle requires TV and exact SHA256",
    "FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK",
    "FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT",
    "officialPluginManager.executeScraper(loadedScraper",
    "candidateStore.saveScraperCode(",
    "candidateStore.getScraperCode(",
    "candidateStore.deleteScraperCode(",
    "FIELD_NATIVE_CANDIDATE_RESTORE_FAILED",
    "restoredCode != previousCode",
    "kotlinx.coroutines.NonCancellable",
    "runtime=official_plugin_manager",
    "authority=diagnostic_only",
):
    assert needle in tv_loader, needle

# Targeted TV current-byte identity proof is a sidecar, never a private field
# tunneled through the official Nuvio LocalScraperResult model.
for needle in (
    'IDENTITY_SIDECAR="${NIAKVIO}/scripts/native_provider_identity_sidecar.cjs"',
    'IDENTITY_PLAYBACK_GATE="${NIAKVIO}/scripts/gate_native_identity_playback_join.cjs"',
    '--source-sha "$SOURCE_SHA"',
    'identity_join_failures=$IDENTITY_JOIN_FAILURES',
    'gate=production_player_plus_exact_identity_join',
):
    assert needle in tv_suite, needle
for needle in (
    'code_sha256=$codeSha256',
    'java.security.MessageDigest.getInstance("SHA-256")',
):
    assert needle in tv_loader, needle

sidecar_path = ROOT / "scripts/native_provider_identity_sidecar.cjs"
assert "select_native_target_fixtures.py" in tv_suite
assert "python3 niakvio/tests/native_target_fixture_selection_test.py" in workflow
assert "TMDB_API_KEY: ${{ secrets.TMDB_API_KEY }}" in workflow
assert 'TARGETED_CANONICAL_FILTER=1' in tv_suite
assert "canonicalFixture(root,fixtureSlug)" in sidecar_path.read_text(encoding="utf-8")
assert "canonicalFixture(root,fixtureSlug)" in (ROOT / "scripts/analyze_native_corpus_results.cjs").read_text(encoding="utf-8")
# The last native TV run spent 24 minutes compiling only to discover that
# the identity sidecar was syntactically invalid before it could run.
syntax = subprocess.run(["node", "--check", str(sidecar_path)], cwd=ROOT,
                        capture_output=True, text=True, timeout=15)
assert syntax.returncode == 0, syntax.stderr
sidecar_source = sidecar_path.read_text(encoding="utf-8")
join_source = (ROOT / "scripts/gate_native_identity_playback_join.cjs").read_text(encoding="utf-8")
for needle in (
    "current-byte-provider-identity-sidecar",
    "providerArtifactSha256",
    "streamSha256",
    "compareCatalogueIdentity(stream,fixture)",
    "rawAddressRetained:false",
    "nativePlaybackAuthority:false",
):
    assert needle in sidecar_source, needle
for forbidden in ("streamUrl", "rawUrl", "mediaUrl"):
    assert forbidden not in sidecar_source, forbidden
for needle in (
    "official TV loaded provider digest does not match identity sidecar",
    "exact_stream_join=",
    "transport_verified=",
    "raw_address_retained=false",
):
    assert needle in join_source, needle

def b64(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")

provider = "french-manga"
fixture = "jujutsu-kaisen-s01e01"
source_sha = "1" * 40
provider_sha = "2" * 64
stream_sha = "3" * 64
base_sidecar = {
    "schemaVersion": 1,
    "authority": "current-byte-provider-identity-sidecar",
    "sourceNiakvioSha": source_sha,
    "provider": provider,
    "fixture": fixture,
    "providerArtifactSha256": provider_sha,
    "expectedMediaType":"anime",
    "workerOk": True,
    "streamCount": 1,
    "rows": [{"index": 0, "streamSha256": stream_sha, "status": "match", "reason": "matching_catalogue_id",
              "catalogueIdVerified": True, "catalogueNamespace": "tmdb"}],
    "proofAuthority": False,
    "publicationAuthority": False,
    "nativePlaybackAuthority": False,
    "rawAddressRetained": False,
    "headersRetained": False,
    "bodyRetained": False,
}
def native_log(*, loaded_sha=provider_sha, row_sha=stream_sha, transport_status=200, extm3u=True,
               resource_sha=None):
    resource = f" stream_resource_sha256={resource_sha}" if resource_sha else ""
    return "\n".join([
        f"FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture={fixture} provider64={b64(provider)} "
        f"manifest_enabled=true runtime_enabled=true code_sha256={loaded_sha} metadata_match=true",
        f"FIELD_NATIVE_ROW client=tv fixture={fixture} provider64={b64(provider)} request_type=anime index=0 "
        f"stream_sha256={row_sha}{resource} title64={b64('Jujutsu Kaisen')}",
        f"FIELD_NATIVE_PLAYER client=tv fixture={fixture} provider64={b64(provider)} request_type=anime index=0 "
        "state=ready engine=nuvio-tv-production production_surface=true diagnostic_played=true "
        "failure_stage=none http_status=0 video_width=864 video_height=488 audio_track_count=-1",
        f"FIELD_NATIVE_TRANSPORT client=tv fixture={fixture} provider64={b64(provider)} request_type=anime index=0 "
        f"state={'ok' if transport_status == 200 else 'dead'} kind=hls status={transport_status} extm3u={'true' if extm3u else 'false'}",
        "",
    ])

def run_join(sidecar, log):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        side = root / "identity.json"
        native = root / "native.log"
        side.write_text(json.dumps(sidecar), encoding="utf-8")
        native.write_text(log, encoding="utf-8")
        return subprocess.run([
            "node", str(ROOT / "scripts/gate_native_identity_playback_join.cjs"),
            "--sidecar", str(side), "--log", str(native), "--client", "tv",
            "--provider", provider, "--fixture", fixture, "--source-sha", source_sha,
        ], cwd=ROOT, text=True, capture_output=True)

good = run_join(base_sidecar, native_log())
assert good.returncode == 0, good.stdout + good.stderr
assert "exact_provider_bytes=true" in good.stdout and "exact_stream_join=true" in good.stdout
assert "native_playback_verified=true" in good.stdout
assert "transport_verified=true" in good.stdout and "complete=true" in good.stdout
assert "hash_correlations=1" in good.stdout and "identity_unknown_hash_correlations=0" in good.stdout
assert "healthy_player_hash_correlations=1" in good.stdout
assert "hls_chain_hash_correlations=1" in good.stdout and "blocking_stage=none" in good.stdout

bad_bundle = run_join(base_sidecar, native_log(loaded_sha="4" * 64))
assert bad_bundle.returncode != 0
assert "loaded_provider_digest" in (bad_bundle.stderr + bad_bundle.stdout).replace(" ", "_")

bad_stream = run_join(base_sidecar, native_log(row_sha="5" * 64))
assert bad_stream.returncode != 0 and "exact_stream_join=false" in bad_stream.stdout
assert "hash_correlations=0" in bad_stream.stdout
assert "blocking_stage=node_native_stream_hash_unmatched" in bad_stream.stdout

unknown_sidecar = {**base_sidecar, "rows": [{**base_sidecar["rows"][0], "status": "unknown", "reason": "insufficient_identity_metadata", "catalogueIdVerified": False}]}
unknown = run_join(unknown_sidecar, native_log())
assert unknown.returncode != 0 and "exact_stream_join=false" in unknown.stdout
assert "hash_correlations=1" in unknown.stdout
assert "identity_unknown_hash_correlations=1" in unknown.stdout
assert "healthy_player_hash_correlations=1" in unknown.stdout
assert "hls_chain_hash_correlations=1" in unknown.stdout
assert "blocking_stage=stream_identity_unverified" in unknown.stdout
assert "node_source_identity_unknown=1" in unknown.stdout
assert "complete=false" in unknown.stdout

# A source-unknown returned stream with a rotated native URL must be diagnosed
# as missing SOURCE identity, not as content mismatch or an extractor failure.
unknown_rotated = run_join(unknown_sidecar, native_log(row_sha="5" * 64))
assert unknown_rotated.returncode != 0
assert "hash_correlations=0" in unknown_rotated.stdout
assert "node_source_identity_unknown=1" in unknown_rotated.stdout
assert "blocking_stage=stream_identity_unverified" in unknown_rotated.stdout
# A signed URL rotating between Node and official TV is NOT a failed reader.
assert "native_playback_verified=true" in unknown_rotated.stdout
assert "complete=false" in unknown_rotated.stdout

# Signed provider URLs rotate their query token between Node and native
# sessions. A matching stable origin+path digest joins the exact same source
# resource while the independent Node source-catalogue identity is positive;
# a different resource digest or unknown identity never joins.
resource_key = "7" * 64
resource_sidecar = {**base_sidecar, "rows": [{
    **base_sidecar["rows"][0], "streamResourceSha256": resource_key}]}
signed_rotated = run_join(resource_sidecar,
                          native_log(row_sha="5" * 64, resource_sha=resource_key))
assert signed_rotated.returncode == 0, signed_rotated.stdout + signed_rotated.stderr
assert "stream_join_scope=origin_path" in signed_rotated.stdout
assert "exact_stream_join=true" in signed_rotated.stdout
assert "identity_matches=1" in signed_rotated.stdout
assert "transport_verified=true" in signed_rotated.stdout and "complete=true" in signed_rotated.stdout
assert "hash_correlations=0" in signed_rotated.stdout
assert "signed_resource_correlations=1" in signed_rotated.stdout
assert "blocking_stage=none" in signed_rotated.stdout

wrong_resource = run_join(resource_sidecar,
                          native_log(row_sha="5" * 64, resource_sha="8" * 64))
assert wrong_resource.returncode != 0
assert "complete=false" in wrong_resource.stdout
assert "blocking_stage=node_native_stream_hash_unmatched" in wrong_resource.stdout

missing_native_resource = run_join(resource_sidecar, native_log(row_sha="5" * 64))
assert missing_native_resource.returncode != 0
assert "blocking_stage=node_native_stream_hash_unmatched" in missing_native_resource.stdout

resource_unknown = {**base_sidecar, "rows": [{
    **base_sidecar["rows"][0], "streamResourceSha256": resource_key,
    "status": "unknown", "reason": "insufficient_identity_metadata",
    "catalogueIdVerified": False}]}
unknown_resource = run_join(resource_unknown,
                            native_log(row_sha="5" * 64, resource_sha=resource_key))
assert unknown_resource.returncode != 0
assert "complete=false" in unknown_resource.stdout
assert "blocking_stage=stream_identity_unverified" in unknown_resource.stdout

bad_resource_sidecar = {**base_sidecar, "rows": [{
    **base_sidecar["rows"][0], "streamResourceSha256": "not-a-digest"}]}
bad_resource = run_join(bad_resource_sidecar,
                        native_log(row_sha="5" * 64, resource_sha=resource_key))
assert bad_resource.returncode == 2
assert "reason=invalid_sidecar_identity_row" in bad_resource.stderr

resource_transport_dead = run_join(
    resource_sidecar, native_log(row_sha="5" * 64, resource_sha=resource_key,
                                 transport_status=403, extm3u=False))
assert resource_transport_dead.returncode != 0
assert "complete=false" in resource_transport_dead.stdout
assert "blocking_stage=terminal_transport_unverified" in resource_transport_dead.stdout

transport_dead = run_join(base_sidecar, native_log(transport_status=403, extm3u=False))
assert transport_dead.returncode != 0
assert "exact_stream_join=true" in transport_dead.stdout
assert "transport_verified=false" in transport_dead.stdout and "complete=false" in transport_dead.stdout
assert "hash_correlations=1" in transport_dead.stdout
assert "hls_chain_hash_correlations=0" in transport_dead.stdout
assert "blocking_stage=terminal_transport_unverified" in transport_dead.stdout

contradiction_sidecar = {**base_sidecar, "rows": [{**base_sidecar["rows"][0], "status": "contradiction", "catalogueIdVerified": False}]}
contradiction = run_join(contradiction_sidecar, native_log())
assert contradiction.returncode != 0
assert "identity_conflict_hash_correlations=1" in contradiction.stdout
assert "node_source_identity_conflicts=1" in contradiction.stdout
assert "blocking_stage=conflicting_evidence" in contradiction.stdout

# A direct file returning HTTP 200 is a useful diagnostic but never a
# substitute for a terminal decoded frame or an HLS media-playlist chain.
direct_observation = run_join(base_sidecar, native_log().replace(
    "state=ok kind=hls status=200 extm3u=true",
    "state=ok kind=direct status=200 extm3u=false",
))
assert direct_observation.returncode != 0
assert "direct_2xx_hash_correlations=1" in direct_observation.stdout
assert "transport_verified=false" in direct_observation.stdout
assert "blocking_stage=terminal_transport_unverified" in direct_observation.stdout

# A reader error keeps the same hash correlation without becoming a verified
# media path. No URL/fingerprint enters the diagnostic output.
reader_timeout = run_join(base_sidecar, native_log().replace(
    "state=ready engine=nuvio-tv-production production_surface=true diagnostic_played=true",
    "state=timeout engine=nuvio-tv-production production_surface=true diagnostic_played=false",
).replace("failure_stage=none", "failure_stage=timeout"))
assert reader_timeout.returncode != 0
assert "hash_correlations=1" in reader_timeout.stdout
assert "healthy_player_hash_correlations=0" in reader_timeout.stdout
assert "official_player_timeouts=1" in reader_timeout.stdout
assert "native_playback_verified=false" in reader_timeout.stdout
assert "blocking_stage=official_player_timeout" in reader_timeout.stdout
# An actual player timeout takes precedence over missing independent source
# metadata only when no positively decoded sibling route was observed.
unknown_player_timeout = run_join(unknown_sidecar, native_log().replace(
    "state=ready engine=nuvio-tv-production production_surface=true diagnostic_played=true",
    "state=timeout engine=nuvio-tv-production production_surface=true diagnostic_played=false",
).replace("failure_stage=none", "failure_stage=timeout"))
assert unknown_player_timeout.returncode != 0
assert "node_source_identity_unknown=1" in unknown_player_timeout.stdout
assert "blocking_stage=official_player_timeout" in unknown_player_timeout.stdout
assert "complete=false" in unknown_player_timeout.stdout
for secret in ("https://", "token=", stream_sha, provider_sha):
    assert secret not in (good.stdout+unknown.stdout+direct_observation.stdout+reader_timeout.stdout)

# Signed provider URLs can rotate both query and path tokens between Node and
# native sessions (papadustream /hls/p/<ts>/<token>/.../<imdb>/<s>/<e>/... and
# movix /e2/<ts>/.../<token>?...). The shared resource digest must normalize
# only ephemeral token segments while preserving route/episode identity.
digest_probe = subprocess.run([
    "node", "-e",
    "const {canonicalResourcePath,streamResourceSha256}=require('./scripts/native_provider_identity_sidecar.cjs');"
    "const papa1='https://www.example.test/hls/p/1798924352/ONspoi24Mf0_e7yXBAK18w/s2/serial/tt0903747/1/1/playlist.m3u8';"
    "const papa2='https://www.example.test/hls/p/1798924355/KrOD7r3CKHF8G4jR7lGmyA/s2/serial/tt0903747/1/1/playlist.m3u8';"
    "const papaNext='https://www.example.test/hls/p/1798924355/KrOD7r3CKHF8G4jR7lGmyA/s2/serial/tt0903747/1/2/playlist.m3u8';"
    "const movix1='https://94.131.217.39/e2/1798967429/1798924229/1798926029/135.148.52/16276/20261227/I8JA0wurTtrBmPyf8?token=AAA';"
    "const movix2='https://94.131.217.39/e2/1798967438/1798924238/1798926038/135.148.52/16276/20261227/96A2gR4VJht-5LWSU?token=BBB';"
    "const movixOther='https://cdn2.example.test/e2/1798967438/1798924238/1798926038/135.148.52/16276/20261227/96A2gR4VJht-5LWSU?token=BBB';"
    "console.log(JSON.stringify({"
    "papaSame:streamResourceSha256(papa1)===streamResourceSha256(papa2),"
    "papaNext:streamResourceSha256(papa1)===streamResourceSha256(papaNext),"
    "papaPath:canonicalResourcePath(new URL(papa1).pathname),"
    "movixSame:streamResourceSha256(movix1)===streamResourceSha256(movix2),"
    "movixOther:streamResourceSha256(movix1)===streamResourceSha256(movixOther),"
    "shortNumbers:streamResourceSha256('https://www.example.test/hls/p/1/2/playlist.m3u8')"
    "!==streamResourceSha256('https://www.example.test/hls/p/2/1/playlist.m3u8')}));"
], cwd=ROOT, text=True, capture_output=True, check=True)
digest = json.loads(digest_probe.stdout)
assert digest["papaSame"] is True
assert digest["papaNext"] is False
assert digest["papaPath"] == "/hls/p/~signed/~signed/s2/serial/tt0903747/1/1/playlist.m3u8"
assert digest["movixSame"] is True and digest["movixOther"] is False
assert digest["shortNumbers"] is True


# Old logs lacking a canonical route/index must remain insufficient proof.
legacy = run_join(base_sidecar, native_log().replace("request_type=anime ", ""))
assert legacy.returncode != 0 and "invalid_native_route/index" in legacy.stderr
missing_index = run_join(base_sidecar, native_log().replace(
    "request_type=anime index=0 state=", "request_type=anime state="))
assert missing_index.returncode != 0 and "invalid_native_route/index" in missing_index.stderr


# Errors now enter the persisted fixture log. Malformed JSON errors can
# embed attacker-controlled snippets in Node exception strings; verify that
# the *actual CLI* emits only allowlisted enums, not raw payload snippets.
with tempfile.TemporaryDirectory() as td:
    raw_side=Path(td)/"malformed-sidecar.json"
    native=Path(td)/"native.log"
    raw_side.write_text('{"url":"https://private.example/?token=NEVER_LOG", BROKEN}',encoding="utf-8")
    native.write_text(native_log(),encoding="utf-8")
    malformed=subprocess.run([
        "node",str(ROOT/"scripts/gate_native_identity_playback_join.cjs"),
        "--sidecar",str(raw_side),"--log",str(native),"--client","tv",
        "--provider",provider,"--fixture",fixture,"--source-sha",source_sha,
    ],text=True,capture_output=True)
    assert malformed.returncode==2
    assert "reason=gate_exception" in malformed.stderr
    for secret in ("NEVER_LOG","private.example","token=","https://"):
        assert secret not in malformed.stderr+malformed.stdout,secret

# The two new source-positive episode-identity family oracles must remain
# isolated single-provider/single-fixture TV replays. A valid marker in the
# already published parent would be an exact-repeat, not an experiment.
import importlib.util
spec = importlib.util.spec_from_file_location(
    "native_candidate_exact_scope", ROOT / "scripts/prepare_native_candidate_remat.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
for marker, provider_id, source_work in (
    ("NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4", "neko-sama", "dr-stone-2019-s01e01"),
    ("NIAKVIO_KURAGE_SOURCE_COORDINATE_V2", "kurage", "black-clover-2017-s01e01"),
):
    assert marker in helper and marker in workflow
    assert "source_episode_oracles[candidate_marker]" in workflow
    mod.validate_source_episode_oracle_scope(marker, provider_id, source_work, "published-old-v1")
    for other_provider, other_work, baseline in (
        ("wrong-provider", source_work, "published-old-v1"),
        (provider_id, "wrong-episode", "published-old-v1"),
        (provider_id, source_work, "header " + marker),
    ):
        try:
            mod.validate_source_episode_oracle_scope(
                marker, other_provider, other_work, baseline)
        except ValueError:
            pass
        else:
            raise AssertionError("unscoped or repeated native source-episode oracle accepted")
assert "not candidate_rematerialize or brain_candidate_experiment" in workflow
assert "source-episode oracle requires exact previous-native-positive work" in workflow
print("FIELD_NATIVE_SOURCE_EPISODE_ORACLE_BOUNDARY "
      "families=2 wrong_provider_fixture_or_repeated_bytes_rejected=true "
      "isolated_tv=true published_media_certifications=0")
print("native targeted residential transport workflow contract passed")

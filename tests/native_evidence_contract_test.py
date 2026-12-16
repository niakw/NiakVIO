#!/usr/bin/env python3
"""Architecture contract for native human-UX playback evidence.

This test intentionally focuses on invariants that must never regress: official Nuvio
repository/provider loading, production player entry points, observational evidence,
ordinary OS privileges and fail-closed Brain learning. Detailed codegen behavior has
its own dedicated tests.
"""
import json
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def text(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


request_contract = text("scripts/augment_native_corpus_request_contract.py")
provider_loading = text("scripts/augment_native_provider_loading.py")
repository_http = text("scripts/instrument_native_repository_http_evidence.py")
client_instrumenter = text("scripts/instrument_native_client_evidence.py")
desktop_instrumenter = text("scripts/instrument_native_desktop_evidence.py")
resolver = text("scripts/resolve_native_repository.sh")
client_head_resolver = text("scripts/resolve_nuvio_lab_heads.py")
reader_runtime_scope = text("scripts/scope_native_reader_learning_runtime.py")
android_player = text("scripts/native_player_diagnostics_codegen.py")
desktop_player = text("scripts/augment_native_desktop_player.py")
ios_player = text("scripts/prepare_native_ios_reader_acceptance.py")
native_corpus = text("scripts/prepare_native_corpus_validation.py")
android_transport = text("scripts/configure_native_android_lab_transport.py")
tv_suite = text("scripts/run_native_corpus_tv_suite.sh")
mobile_suite = text("scripts/run_native_corpus_mobile_suite.sh")
desktop_suite = text("scripts/run_native_corpus_desktop_suite.sh")
completeness = text("scripts/native_evidence_completeness.cjs")
diagnosis = text("engine_v2/scripts/diagnose-native-reader.mjs")
reader_gate = text("scripts/gate_native_reader_result.cjs")
coverage_gate = text("scripts/gate_native_reader_coverage.cjs")
player_reach_gate = text("scripts/gate_native_player_reached.cjs")
mobile_android_workflow = text(".github/workflows/native-mobile-android-reader.yml")
tv_workflow = mobile_android_workflow
mobile_ios_workflow = text(".github/workflows/native-mobile-ios-reader.yml")
desktop_workflow = text(".github/workflows/native-desktop-reader-acceptance.yml")
learning_sync = text(".github/workflows/native-reader-learning-sync.yml")

# Canonical media route traversal remains explicit. Native acceptance runs only
# the declared fixture route; cross-type capability discovery belongs to Learning/Deep.
for required in (
    'CANONICAL = {"movie", "tv", "anime"}',
    "ProviderRequestRoute",
    'listOf<String>(fixtureMediaType).filter {{ it in declared }}',
    'ProviderRequestRoute(type)',
    "FIELD_NATIVE_PROVIDER_BEGIN",
    "FIELD_NATIVE_PLAYER_BEGIN",
    "request_type=$requestMediaType route_mode=$routeMode",
):
    assert required in request_contract, required

# Real Nuvio repository/provider APIs are used. Profile/plugin state is warm and not
# reset to manufacture another environment.
for required in (
    "manager.addRepository(repositoryManifestUrl)",
    "officialPluginManager.executeScraper(loadedScraper",
    "PluginRepository.initialize()",
    "PluginRepository.addRepository(repositoryManifestUrl)",
    "PluginRepository.executeScraper(loadedScraper",
    "FIELD_NATIVE_REPOSITORY_LOAD_BEGIN",
    "FIELD_NATIVE_PROVIDER_LOAD_RESULT",
):
    assert required in provider_loading, required
assert "PluginRepository.clearLocalState()" not in provider_loading
assert "PluginRuntime.executePlugin(" not in provider_loading

# Production Nuvio source must not be patched merely to gain richer HTTP evidence.
# Historical instrumentation entry points remain as audited no-op shims so stale
# workflow references cannot silently reintroduce runtime mutation.
for shim in (repository_http, client_instrumenter, desktop_instrumenter):
    assert "disabled_by_human_ux_policy" in shim
    assert "runtime_mutation=false" in shim
    assert "audit_checkout" in shim
    for forbidden in (
        "write_text(",
        "write_bytes(",
        "addInterceptor",
        "FIELD_NATIVE_HTTP_REQUEST client=",
        "FIELD_NATIVE_REPOSITORY_HTTP_REQUEST client=",
    ):
        assert forbidden not in shim, forbidden

# Staging may expose a generated content-addressed NiakVIO repository, but may never
# elevate Nuvio or bypass the OS to reach it.
for required in (
    "content-addressed",
    "candidate-${content_key}",
    "manifest + every provider",
    "local_server_not_ready_unprivileged",
    "observational=true privileged=false",
):
    assert required in resolver, required
for forbidden in ("sudo -n", "sudo ", "--add-opens", "ALL-UNNAMED"):
    assert forbidden not in resolver, forbidden
    assert forbidden not in desktop_suite, forbidden
assert "root_execution_forbidden" in desktop_suite

# Labs resolve the latest official client branch HEAD. Accepted/contract refs remain
# audit context only; an unresolved HEAD may never silently fall back to stale code.
for required in (
    "latest official HEAD is unresolved",
    "refusing stale fallback",
    "current_head",
    "accepted_ref",
    "contract_ref",
    "latest-official-head-for-labs",
):
    assert required in client_head_resolver, required
for workflow in (tv_workflow, mobile_android_workflow, mobile_ios_workflow, desktop_workflow):
    assert "check_nuvio_client_upstreams.py" in workflow
    assert "resolve_nuvio_lab_heads.py" in workflow
    assert "workflow_dispatch:" in workflow
    assert "\n  push:" in workflow
    assert "\n  pull_request:" not in workflow
    assert "get('accepted_ref') or '')" not in workflow
assert "Checkout latest official NuvioTV HEAD" in tv_workflow
assert "Checkout latest official NuvioMobile HEAD" in mobile_android_workflow
assert "Checkout exact official NuvioMobile HEAD" in mobile_ios_workflow
assert "Checkout latest official NuvioDesktop HEAD" in desktop_workflow

# Reader repair memory is historical but only influences the exact client revision
# fingerprint that produced it. Legacy/unscoped memory is never recycled after drift.
for required in (
    "exact-runtime-fingerprint-only",
    "legacyUnscopedExcluded",
    "runtimeFingerprint",
    "entry_fingerprint(row) == fingerprint",
):
    assert required in reader_runtime_scope, required
# Native Labs are independent evidence producers. They do not run Brain repair,
# merge cross-client state, or mutate provider code. Sanitized diagnoses may be
# imported automatically only from the trusted same-repository main Device Corpus
# workflow, or manually by exact run id. The Learning branch stays fail-closed.
for workflow in (tv_workflow, mobile_android_workflow, mobile_ios_workflow, desktop_workflow):
    assert "brain-reader-repair" not in workflow
    assert "build_native_reader_brain_repair.py" not in workflow
    assert "compare_native_reader_brain_repair.py" not in workflow
assert "workflow_run:" in learning_sync
assert 'workflows: ["NATIVE - Device Corpus Tests"]' in learning_sync
assert "github.event.workflow_run.head_repository.full_name == github.repository" in learning_sync
assert "github.event.workflow_run.head_branch == 'main'" in learning_sync
assert "github.event.workflow_run.conclusion != 'cancelled'" in learning_sync
assert "github.event.workflow_run.conclusion != 'skipped'" in learning_sync
assert "permissions: {}" in learning_sync
assert "productionWritesAllowed===true||x.publicationAllowed===true" in learning_sync
assert "workflow_dispatch:" in learning_sync
assert "Exact completed native reader run ID to import manually" in learning_sync
assert '"native-tv-full-$RUN_ID"' in learning_sync
assert '"native-mobile-android-full-$RUN_ID"' in learning_sync
assert '"native-mobile-ios-full-$RUN_ID"' in learning_sync
assert '"native-desktop-full-*-$RUN_ID"' in learning_sync

# Android may not gain a test-only transport capability.
assert "validate_manifest" in android_transport
assert "mode=production-policy" in android_transport
assert "modified=false" in android_transport
assert 'usesCleartextTraffic\", \"true\"' not in android_transport
assert "android.permission.INTERNET" not in android_transport

# Component diagnostics invoke production player entry points and may supplement
# diagnosis, but the policy prevents them from being counted as human-UX acceptance.
for required in (
    "Screen.Player.createRoute",
    "NuvioNavHost",
    "LastPlaybackDiagnostics",
    "PlatformPlayerSurface",
    "nuvio-tv-production",
    "nuvio-mobile-production",
    "forcedEngine: AndroidPlaybackEngine? = null",
    "playbackEngine = forcedEngine",
    "FIELD_NATIVE_ENGINE_COMPARE client=mobile",
    "AndroidPlaybackEngine.ExoPlayer",
    "AndroidPlaybackEngine.Libmpv",
):
    assert required in android_player, required
for forbidden in (
    "ExoPlayer.Builder",
    "PlayerPlaybackNetworking.createDataSourceFactory",
    "PlatformPlaybackDataSourceFactory.create",
):
    assert forbidden not in android_player, forbidden

# Multi-audio proof is test-owned and consumes only production player APIs/UI.
# It never patches Nuvio production code: Mobile/Desktop use PlayerEngineController,
# iOS uses the official bridge and TV observes the actual Audio Tracks overlay.
for required in (
    "PlayerEngineController",
    "getAudioTracks()",
    "audio_track_count=",
    "audio_track_languages64=",
    "UiDevice.getInstance(instrumentation)",
    "R.string.cd_audio_tracks",
    'By.clazz("android.widget.RadioButton")',
    "track.contentDescription",
):
    assert required in android_player, required
for required in (
    "PlayerEngineController",
    "getAudioTracks()",
    "audio_track_count=",
    "audio_track_languages64=",
):
    assert required in desktop_player, required
for required in (
    "getAudioTrackCount()",
    "getAudioTrackLang(index)",
    "audioTrackCount",
    "audioTrackLanguages",
    "masterAudioTrackLanguages",
    "FIELD_NATIVE_IOS_ROW",
    "logicalProvider",
    "is StreamRowObservation -> json.encodeToString(payload)",
    "host = hostOnly(row.url)",
):
    assert required in ios_player, required
assert "logical_provider64=" in native_corpus
assert "hlsTrackTopology" in native_corpus
assert "audioVariantMatrix" in native_corpus
assert "subtitleVariantMatrix" in native_corpus
assert "subtitleTrackCount" in native_corpus
assert "subtitleTrackLanguages" in native_corpus
assert "LANGUAGE" in native_corpus
assert 'startsWith("#EXT-X-MEDIA", ignoreCase = true)' in native_corpus
assert "TYPE" in native_corpus and "AUDIO" in native_corpus
assert 'androidx.test.uiautomator:uiautomator:2.3.0' in native_corpus

assert "PlatformPlayerSurface(" in desktop_player
assert "production_surface=true" in desktop_player
for player_source in (android_player, desktop_player):
    assert "(snapshot.videoWidth > 0 && snapshot.videoHeight > 0)" in player_source
    assert "snapshot.positionMs > 0L || snapshot.durationMs > 0L" not in player_source
assert "probeDesktopProductionPlayer" in desktop_player
assert "sourceHeaders = headers.orEmpty()" in desktop_player
assert "DEFAULT_PR_STREAM_LIMIT = 2" in desktop_player
assert "NIAKVIO_PR_STREAM_LIMIT" in desktop_player
for forbidden in (
    "NativePlayerController(",
    "NativePlayerHost(",
    "controller.attach(",
    "decoderPriority = 1",
    "nvidiaRtxSuperResolutionEnabled = false",
):
    assert forbidden not in desktop_player, forbidden

# The production player is always the first media consumer in component diagnostics.
# Transport diagnostics are post-observation only and cannot consume/expire a signed
# URL before the production player attempts it.
assert android_player.index("val reader = probeNativePlayer(row.url, row.headers, row.type") < android_player.index("val transport = probeTransport(row.url, row.headers)")
assert desktop_player.index("val reader = probeDesktopProductionPlayer(row.url, row.headers, row.type") < desktop_player.index("val transport = probeTransport(row.url, row.headers)")

# Suites may retain historical shim calls, but those calls are now explicit audited
# no-ops. Repository/provider/player/frontend evidence comes from test-owned code,
# official Nuvio behavior and external capture rather than runtime source patching.
for suite, client in ((tv_suite, "tv"), (mobile_suite, "mobile")):
    for required in (
        "instrument_native_client_evidence.py",
        "instrument_native_repository_http_evidence.py",
        "augment_native_provider_loading_compat.py",
        "gate_native_reader_coverage.cjs",
        "gate_native_reader_result.cjs",
        "gate_native_player_reached.cjs",
        "official_repository_loading=true",
        f"FIELD_NATIVE_EVIDENCE_INSTRUMENTED client={client}",
    ):
        assert required in suite, (client, required)
for required in (
    "instrument_native_desktop_evidence.py",
    "instrument_native_repository_http_evidence.py",
    "augment_native_desktop_player.py",
    "gate_native_reader_coverage.cjs",
    "gate_native_reader_result.cjs",
    "gate_native_player_reached.cjs",
    "official_repository_loading=true",
    "privilege=ordinary-user",
):
    assert required in desktop_suite, required

# Smoke acceptance is allowed to keep ordinary provider/evidence/player outcomes as
# diagnostics, but it must never claim success from an entry/setup attempt. Only a
# terminal FIELD_NATIVE_PLAYER row from the production surface can satisfy reach only
# when it proves ready/ended playback; errors/timeouts/short-media remain diagnostic.
for required in (
    "FIELD_NATIVE_PLAYER ",
    "-production$",
    "player_setup",
    "NO_LAUNCH_INTENT",
    "production_player_never_reached",
    "FIELD_NATIVE_PLAYER_REACH_GATE",
    "production_playback_never_verified",
    "playback_verified=",
    "production_surface",
):
    assert required in player_reach_gate, required
assert "FIELD_NATIVE_PLAYER_BEGIN" not in player_reach_gate

# MeowTV #49523885822 official TV QR screenshot + logcat witness:
# guest_selected=true while the actual home stayed invisible. This is a
# client onboarding/harness attribution, never a provider JS repair verdict.
with tempfile.TemporaryDirectory(prefix="tv-guest-owner-") as directory:
    witness = Path(directory) / "native-tv.log"
    corpus = [
        "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=health-movie-19995 providers=1",
        "FIELD_NATIVE_RESULT client=tv fixture=health-movie-19995 provider64=TUVPV1RW request_type=movie count=0",
        "FIELD_NATIVE_CORPUS_END client=tv fixture=health-movie-19995 errors=0",
    ]
    def check_tv_guest(marker):
        events = ([marker] if marker else []) + corpus
        witness.write_text(
            "\n".join("I/NiakvioCorpus( 8444): " + x for x in events) + "\n",
            encoding="utf-8",
        )
        return subprocess.run(
            ["node", str(ROOT / "scripts/gate_native_player_reached.cjs"), str(witness)],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
            env={**__import__("os").environ, "NIAKVIO_NATIVE_PLAYER_GATE_BLOCKING": "1"},
        )
    blocked = check_tv_guest(
        "FIELD_NATIVE_TV_ONBOARDING client=tv state=auth_blocked "
        "guest_prompt=true guest_selected=true home_visible=false auth_still_visible=true "
        "official_client=true test_only=true provider_mutation_allowed=false playback_authority=false"
    )
    assert blocked.returncode == 7, (blocked.stdout, blocked.stderr)
    assert "reason=official_tv_onboarding_unready owner=lab_infra" in blocked.stderr
    assert "provider_failure_authority=false" in blocked.stderr
    for marker in (
        None,
        "FIELD_NATIVE_TV_ONBOARDING client=tv state=home_observed home_visible=true "
        "auth_still_visible=false official_client=true test_only=true",
        "FIELD_NATIVE_TV_ONBOARDING client=mobile state=auth_blocked home_visible=false "
        "auth_still_visible=true official_client=true test_only=true",
        "FIELD_NATIVE_TV_ONBOARDING client=tv state=auth_blocked home_visible=false "
        "auth_still_visible=true official_client=false test_only=true",
    ):
        result = check_tv_guest(marker)
        assert result.returncode == 4, (marker, result.stdout, result.stderr)
        assert "reason=production_player_never_reached" in result.stderr
        assert "owner=brain" in result.stderr
    contradiction = check_tv_guest(
        "FIELD_NATIVE_TV_ONBOARDING client=tv state=home_observed home_visible=false "
        "auth_still_visible=true official_client=true test_only=true"
    )
    assert contradiction.returncode == 7 and "owner=lab_infra" in contradiction.stderr
print("NATIVE_TV_AUTH_ATTRIBUTION_OK real_meow_shape=true controls=5 playback=false")

for suite in (tv_suite, mobile_suite, desktop_suite):
    assert "soft_failures=" in suite
    assert "NIAKVIO_BRAIN_NONBLOCKING=1" in suite
assert "gate=production_player_plus_exact_identity_join" in tv_suite
for suite in (mobile_suite, desktop_suite):
    assert "gate=production_player_reached" in suite

# Coverage is fail-closed and PR component proof checks two returned streams; deep/
# manual diagnostic paths remain exhaustive. This is not human-UX acceptance by itself.
assert "NIAKVIO_PR_STREAM_LIMIT" in coverage_gate
assert "DEFAULT_PR_STREAM_LIMIT = 2" in coverage_gate
assert "streamCoverageSatisfied" in coverage_gate
assert "return observed >= expected && observed <= returned;" in coverage_gate
assert "return observed === expected;" in coverage_gate
for workflow in (tv_workflow, mobile_android_workflow, desktop_workflow):
    assert "NIAKVIO_PRIMARY_STREAM_SCOPE: all" in workflow
assert 'NIAKVIO_TARGET_PROVIDER: declared-type' in tv_workflow
assert 'NIAKVIO_TARGET_PROVIDER: declared-type' in mobile_android_workflow
assert 'NIAKVIO_TARGET_PROVIDER: declared-type' in desktop_workflow

# Evidence completeness and Brain learning remain fail-closed outside the smoke. The
# native-reader smoke may suppress the diagnostic process exit only; it does not turn
# incomplete evidence into usable learning or permit provider mutation.
for required in (
    "missing_repository_load:",
    "provider_route_terminal:",
    "player_terminal:",
    "http_terminal:",
    "missing_frontend_phase:",
    "multi_audio_player_observation_missing:",
    "multi_audio_player_ui_observation_empty:",
    "multi_audio_player_collapsed:",
    "integrated_subtitle_ui_observation_empty:",
    "multiAudioVerified",
):
    assert required in completeness, required
for required in (
    "evidenceComplete",
    "evidenceUsable: evidence.complete",
    "learningAllowed: providerLearningAllowed",
    "repairPlanningAllowed: providerLearningAllowed",
    "providerMutationRequiresCrossClientConsensus: true",
    "harnessObservationReaderFailures",
    "clientRuntimeFailureLearningAllowed: false",
    "providerLoadJsMutationAllowed: false",
    "const nonblockingSmoke = process.env.NIAKVIO_BRAIN_NONBLOCKING === '1'",
    "if (!evidence.complete && !nonblockingSmoke) process.exitCode = 2",
    "nonblockingSmoke,",
):
    assert required in diagnosis, required
assert "FIELD_NATIVE_CAPABILITY_PROBE_REJECTED" in reader_gate

# TRANSPORT_HELPERS is a Python RAW string emitting Kotlin triple-quoted
# Regex strings. Double escaping wrongly matches literal backslashes, not
# HLS audio/quality declarations. Execute the generated patterns on real shapes.
assert "TRANSPORT_HELPERS = r'''" in native_corpus
transport_source = native_corpus.split("TRANSPORT_HELPERS = r'''", 1)[1].split("\n'''", 1)[0]
attribute_regex = re.search(
    r'val match = Regex\(\s*"""(.*?)""",\s*RegexOption\.IGNORE_CASE',
    transport_source, re.DOTALL,
)
assert attribute_regex is not None
for key, value, example in (
    ("TYPE", "AUDIO", 'TYPE=AUDIO,GROUP-ID="audio",LANGUAGE="fr"'),
    ("GROUP-ID", "audio", 'TYPE=AUDIO,GROUP-ID="audio",LANGUAGE="fr"'),
    ("LANGUAGE", "fr", 'TYPE=AUDIO,GROUP-ID="audio",LANGUAGE="fr"'),
    ("LANGUAGE", "en", 'TYPE=AUDIO,GROUP-ID="audio",LANGUAGE="en"'),
    ("TYPE", "SUBTITLES", 'TYPE=SUBTITLES,GROUP-ID="subs",LANGUAGE="fr"'),
):
    candidate = attribute_regex.group(1).replace("${key}", re.escape(key))
    match = re.search(candidate, example, re.IGNORECASE)
    assert match, (key, example, candidate)
    parsed = match.group(1) or match.group(2)
    assert parsed == value, (key, parsed, value)
height_regex = re.search(
    r'val height = Regex\("""(.*?)""", RegexOption\.IGNORE_CASE\)',
    transport_source,
)
assert height_regex is not None
for text, expected in (
    ('BANDWIDTH=2200000,RESOLUTION=1280x720,AUDIO="audio"', 720),
    ('BANDWIDTH=4600000,RESOLUTION = 1920x1080,AUDIO="audio"', 1080),
    ('BANDWIDTH=14000000,RESOLUTION=3840x2160,AUDIO="audio"', 2160),
):
    match = re.search(height_regex.group(1), text, re.IGNORECASE)
    assert match and int(match.group(1)) == expected, (text, height_regex.group(1))
assert r'\\s*${key}' not in attribute_regex.group(1)
assert r'RESOLUTION\\s*' not in height_regex.group(1)

# A 200 OK for the multivariant manifest alone is *not* terminal
# transport health. The generated native client must reject master->master
# and reserve media-playlist success for the actual first variant.
for required in (
    'private fun hlsPlaylistKind(body: String): String',
    'it.startsWith("#EXT-X-STREAM-INF:", ignoreCase = true)',
    'it.startsWith("#EXTINF:", ignoreCase = true)',
    'chainReason = "child_unexpected_multivariant"',
    'chainState = "dead"',
    'chainReason = "child_http_unverified"',
    'chainReason = "child_probe_unverified"',
    'rootPlaylistKind = rootKind',
    'childPlaylistKind = childKind',
    'hlsChainReason = chainReason',
):
    assert required in transport_source, required
assert transport_source.index("val child = firstVariant(body, url)") < transport_source.index('chainReason = "media_playlist_child"')
assert 'if (duration == null && body.contains("#EXT-X-STREAM-INF"' not in transport_source

# Synthetic fail-closed regression: real Android TV logcat adds a PID/tag prefix
# to official FIELD_NATIVE_* events. A matching provider digest must be readable,
# but a mismatched digest may never gain playback authority.
with tempfile.TemporaryDirectory() as native_join_tmp:
    join_root = Path(native_join_tmp)
    join_sidecar = join_root / "identity.json"
    join_log = join_root / "native.log"
    source_sha = "a" * 40
    provider_sha = "b" * 64
    stream_sha = "c" * 64
    fixture = "s01e01"
    provider_b64 = "ZnJlbmNoLW1hbmdh"
    join_sidecar.write_text(json.dumps({
        "schemaVersion": 1,
        "authority": "current-byte-provider-identity-sidecar",
        "sourceNiakvioSha": source_sha,
        "provider": "french-manga",
        "fixture": fixture,
        "providerArtifactSha256": provider_sha,
        "expectedMediaType":"anime",
        "rows": [{"streamSha256": stream_sha, "status": "match", "reason": "matching_catalogue_id",
                  "catalogueIdVerified": True, "catalogueNamespace":"tmdb"}],
        "proofAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
        "rawAddressRetained": False,
    }), encoding="utf-8")
    fields = f"client=tv fixture={fixture} provider64={provider_b64}"
    synthetic_events = [
        f"FIELD_NATIVE_PROVIDER_LOAD_RESULT {fields} metadata_match=true code_sha256={provider_sha}",
        f"FIELD_NATIVE_ROW {fields} request_type=anime index=0 stream_sha256={stream_sha}",
        f"FIELD_NATIVE_PLAYER {fields} request_type=anime index=0 state=ready engine=exoplayer production_surface=true diagnostic_played=true video_width=1920 video_height=1080 failure_stage=none",
        f"FIELD_NATIVE_TRANSPORT {fields} request_type=anime index=0 state=ok kind=hls status=200 extm3u=true",
    ]
    command = [
        "node", str(ROOT / "scripts/gate_native_identity_playback_join.cjs"),
        "--sidecar", str(join_sidecar), "--log", str(join_log),
        "--source-sha", source_sha, "--provider", "french-manga",
        "--fixture", fixture, "--client", "tv",
    ]
    for logcat_prefix in ("", "I/NiakvioCorpus( 5296): "):
        join_log.write_text("\n".join(logcat_prefix + event for event in synthetic_events) + "\n", encoding="utf-8")
        checked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert checked.returncode == 0, (logcat_prefix, checked.stdout, checked.stderr)
        assert "exact_provider_bytes=true" in checked.stdout, checked.stdout
        assert "complete=true" in checked.stdout, checked.stdout

    # A failed HLS HTTP response or direct-file response cannot masquerade
    # as a verified HLS transport solely by carrying extm3u=true. An actual
    # independently identified, decoded direct file is tested below.
    for wrong_transport in (
        'state=ok kind=hls status=503 extm3u=true',
        'state=ok kind=direct status=200 extm3u=true',
    ):
        changed = list(synthetic_events)
        changed[3] = changed[3].replace('state=ok kind=hls status=200 extm3u=true', wrong_transport)
        join_log.write_text("\n".join(changed) + "\n", encoding="utf-8")
        refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert refused.returncode != 0, (wrong_transport, refused.stdout, refused.stderr)
        assert "blocking_stage=terminal_transport_unverified" in refused.stdout, refused.stdout

    # Direct MP4 with independent provider-owned work identity and a healthy
    # native decoder is not excluded merely for lacking a HLS playlist.
    import base64
    direct_events = list(synthetic_events)
    direct_events[3] = direct_events[3].replace(
        "state=ok kind=hls status=200 extm3u=true",
        "state=ok kind=direct status=206 extm3u=false content_type64="
        + base64.urlsafe_b64encode(b"video/mp4").decode().rstrip("="),
    )
    join_log.write_text("\n".join(direct_events) + "\n", encoding="utf-8")
    direct_verified = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert direct_verified.returncode == 0, (direct_verified.stdout, direct_verified.stderr)
    assert "verified_direct_media_joins=1" in direct_verified.stdout, direct_verified.stdout
    assert "transport_verified=true" in direct_verified.stdout, direct_verified.stdout

    # A MIME-less direct 206 response is not proof by itself. A real bounded
    # MP4 ftyp box, read during that same post-player HTTP request, is the
    # only additional permitted direct-media witness. Independent source
    # identity and the exact native stream join still have to succeed.
    for signature, accepted in (("mp4_ftyp", True), ("none", False),
                                ("html", False), ("mpegts", False)):
        changed = list(synthetic_events)
        changed[3] = changed[3].replace(
            "state=ok kind=hls status=200 extm3u=true",
            f"state=ok kind=direct status=206 extm3u=false media_signature={signature}",
        )
        join_log.write_text("\n".join(changed) + "\n", encoding="utf-8")
        checked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert (checked.returncode == 0) == accepted, (signature, checked.stdout, checked.stderr)
        assert ("verified_direct_media_joins=1" in checked.stdout) == accepted
        if accepted:
            changed[1] = changed[1].replace(stream_sha, "d" * 64)
            join_log.write_text("\n".join(changed) + "\n", encoding="utf-8")
            wrong_join = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
            assert wrong_join.returncode != 0
            assert "blocking_stage=node_native_stream_hash_unmatched" in wrong_join.stdout

    assert "private fun directContainerSignature(prefix: ByteArray): String" in transport_source
    assert 'String(prefix, 4, 4, Charsets.US_ASCII) != "ftyp"' in transport_source
    assert "mediaSignature = directContainerSignature(response.magicPrefix)" in transport_source
    assert "media_signature=${transport.mediaSignature}" in android_player
    assert "media_signature" in (ROOT / "scripts/gate_native_identity_playback_join.cjs").read_text(encoding="utf-8")

    # Partial-content HLS can legitimately be healthy when its playlist was verified.
    partial = list(synthetic_events)
    partial[3] = partial[3].replace('status=200', 'status=206')
    join_log.write_text("\n".join(partial) + "\n", encoding="utf-8")
    checked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert checked.returncode == 0, (checked.stdout, checked.stderr)

    # Actual Kurage/Neko official TV cohort: Node source rows can all be
    # unknown while Android plays a distinct signed URL. Diagnose missing
    # source coordinates FIRST; never mistake that for content identity.
    original_source = json.loads(join_sidecar.read_text(encoding="utf-8"))
    positive_source = original_source["rows"][0]
    for observed_hash in (stream_sha, "d" * 64):
        missing_identity = {**positive_source, "status": "unknown", "reason": "insufficient_identity_metadata", "catalogueIdVerified": False}
        join_sidecar.write_text(json.dumps({**original_source, "rows": [missing_identity]}), encoding="utf-8")
        events = [event.replace(stream_sha, observed_hash) if i == 1 else event
                  for i, event in enumerate(synthetic_events)]
        join_log.write_text("\n".join(events) + "\n", encoding="utf-8")
        refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert refused.returncode != 0, (refused.stdout, refused.stderr)
        assert "blocking_stage=stream_identity_unverified" in refused.stdout, refused.stdout
        assert "node_source_identity_unknown=1" in refused.stdout, refused.stdout
        assert "node_source_identity_matches=0" in refused.stdout, refused.stdout

    # A known source identity with a different final URL is not promoted, and
    # is still assigned to the separate cross-runtime context investigation.
    join_sidecar.write_text(json.dumps(original_source), encoding="utf-8")
    rotated = list(synthetic_events)
    rotated[1] = rotated[1].replace(stream_sha, "d" * 64)
    join_log.write_text("\n".join(rotated) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "blocking_stage=node_native_stream_hash_unmatched" in refused.stdout, refused.stdout
    assert "node_source_identity_matches=1" in refused.stdout, refused.stdout

    # An explicit source contradiction must not be routed into mere URL rotation.
    inconsistent = {**positive_source, "status": "contradiction", "catalogueIdVerified": False}
    join_sidecar.write_text(json.dumps({**original_source, "rows": [inconsistent]}), encoding="utf-8")
    join_log.write_text("\n".join(rotated) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "blocking_stage=conflicting_evidence" in refused.stdout, refused.stdout

    # Bounded sidecars: a large synthetic payload cannot inflate telemetry.
    join_sidecar.write_text(json.dumps({**original_source, "rows": [positive_source] * 41}), encoding="utf-8")
    join_log.write_text("\n".join(synthetic_events) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "invalid_sidecar_rows" in refused.stderr, refused.stderr
    join_sidecar.write_text(json.dumps(original_source), encoding="utf-8")

    # Real Kurage Darling in the Franxx failure shape: one returned native
    # stream, explicitly timed-out official player and missing source identity.
    # The *native reader* failure must precede URL/identity investigation.
    unknown_timeout = {**original_source, "rows": [{**positive_source,
        "status": "unknown", "reason": "insufficient_identity_metadata", "catalogueIdVerified": False}]}
    join_sidecar.write_text(json.dumps(unknown_timeout), encoding="utf-8")
    timeout_events = [event.replace(
        "state=ready engine=exoplayer production_surface=true diagnostic_played=true",
        "state=timeout engine=exoplayer production_surface=true diagnostic_played=false"
    ).replace("failure_stage=none", "failure_stage=timeout")
        if i == 2 else event for i, event in enumerate(synthetic_events)]
    join_log.write_text("\n".join(timeout_events) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, (refused.stdout, refused.stderr)
    assert "blocking_stage=official_player_timeout" in refused.stdout, refused.stdout
    assert "official_player_timeouts=1" in refused.stdout, refused.stdout
    assert "complete=false" in refused.stdout, refused.stdout
    join_sidecar.write_text(json.dumps(original_source), encoding="utf-8")

    # Route/index identities cannot be joined across movie, TV and anime.
    for event_index in (1, 2, 3):
        crossed = list(synthetic_events)
        crossed[event_index] = crossed[event_index].replace("request_type=anime", "request_type=tv")
        join_log.write_text("\n".join(crossed) + "\n", encoding="utf-8")
        refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert refused.returncode != 0, (event_index, refused.stdout, refused.stderr)
        assert "complete=false" in refused.stdout, refused.stdout

    for malformed in ("", "index=-1", "index=0x0", "index=0.5"):
        changed = list(synthetic_events)
        changed[3] = changed[3].replace("index=0", malformed)
        join_log.write_text("\n".join(changed) + "\n", encoding="utf-8")
        refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert refused.returncode != 0, refused.stdout
        assert "invalid_native_route/index" in refused.stderr, refused.stderr

    conflicting = synthetic_events + [synthetic_events[1].replace(stream_sha, "d" * 64)]
    join_log.write_text("\n".join(conflicting) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "conflicting_native_evidence" in refused.stderr, refused.stderr

    duplicated = synthetic_events + [synthetic_events[1]]
    join_log.write_text("\n".join(duplicated) + "\n", encoding="utf-8")
    checked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert checked.returncode == 0, checked.stderr

    conflicting_digest = synthetic_events + [synthetic_events[0].replace(provider_sha, "d" * 64)]
    join_log.write_text("\n".join(conflicting_digest) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "conflicting_loaded_provider_digest" in refused.stderr, refused.stderr

    missing_route = list(synthetic_events)
    missing_route[2] = missing_route[2].replace("request_type=anime", "")
    join_log.write_text("\n".join(missing_route) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "invalid_native_route/index" in refused.stderr, refused.stderr

    # A later identity match must not erase a conflicting verdict for the
    # same stream digest. This is independent of native route isolation.
    original_sidecar = json.loads(join_sidecar.read_text(encoding="utf-8"))
    positive = original_sidecar["rows"][0]
    negative = {**positive, "status": "contradiction", "catalogueIdVerified": False}
    uncertain = {**positive, "status": "unknown", "catalogueIdVerified": False}
    join_log.write_text("\n".join(synthetic_events) + "\n", encoding="utf-8")
    for identity_rows, expected in (
        ([negative, positive], False),
        ([positive, negative], False),
        ([negative, positive, positive], False),
        ([uncertain, positive], False),
        ([positive, positive], True),
        ([positive, {**positive, "reason": "another-observation"}], False),
        ([{**uncertain, "streamSha256": "e" * 64}, positive], True),
        ([{**positive, "status": "invalid"}, positive], False),
        ([{**positive, "streamSha256": "invalid"}, positive], False),
        ([], False),
    ):
        join_sidecar.write_text(json.dumps({**original_sidecar, "rows": identity_rows}), encoding="utf-8")
        checked = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
        assert (checked.returncode == 0) == expected, (identity_rows, checked.stdout, checked.stderr)
    join_sidecar.write_text(json.dumps(original_sidecar), encoding="utf-8")

    # A legitimate logcat prefix is not license to accept mismatched bytes.
    wrong_digest = synthetic_events[0].replace(provider_sha, "d" * 64)
    join_log.write_text("\n".join(
        "I/NiakvioCorpus( 5296): " + (wrong_digest if i == 0 else event)
        for i, event in enumerate(synthetic_events)
    ) + "\n", encoding="utf-8")
    refused = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=15)
    assert refused.returncode != 0, refused.stdout
    assert "loaded_provider_digest_mismatch" in refused.stderr, refused.stderr

print("full native human UX evidence contract tests passed")

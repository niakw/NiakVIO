#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = load("native_player_diagnostics_codegen", "scripts/native_player_diagnostics_codegen.py")
finalizer = load("finalize_native_android_reader_source", "scripts/finalize_native_android_reader_source.py")
PLAYER_REACH_GATE = ROOT / "scripts/gate_native_player_reached.cjs"


def source(client: str) -> str:
    return f'''package example\n\nimport android.util.Log\nimport androidx.test.platform.app.InstrumentationRegistry\nimport org.junit.Test\n\nclass Sample {{\n    private fun b64(v: Any?) = ""\n    private fun hostOnly(v: String) = ""\n    private fun probeTransport(url: String, headers: Map<String,String>?) = TODO()\n\n    @Test\n    fun run() {{\n        val fixtureSlug = "sinners"\n        val provider = object {{ val id = "MOVIESDRIVE" }}\n        val rows = emptyList<dynamic>()\n                rows.firstOrNull()?.let {{ row ->\n                    val probe = probeTransport(row.url, row.headers)\n                    emit("FIELD_NATIVE_TRANSPORT client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} state=${{probe.state}} kind=${{probe.kind}} status=${{probe.status}} content_type64=${{b64(probe.contentType)}} extm3u=${{probe.extm3u}} audio_track_count=${{probe.audioTrackCount}} audio_track_languages64=${{b64(probe.audioTrackLanguages)}} subtitle_track_count=${{probe.subtitleTrackCount}} subtitle_track_languages64=${{b64(probe.subtitleTrackLanguages)}} audio_variant_matrix64=${{b64(probe.audioVariantMatrix)}} subtitle_variant_matrix64=${{b64(probe.subtitleVariantMatrix)}} variant_heights64=${{b64(probe.variantHeights)}} variant_codecs64=${{b64(probe.variantCodecs)}} duration_seconds=${{probe.durationSeconds ?: 0.0}} host64=${{b64(probe.host)}} media_hint64=${{b64(probe.mediaHint)}}")\n                }}\n    }}\n    private fun emit(v: String) {{}}\n}}\n'''


tv_generated = mod.augment_android_test(source("tv"), client="tv", expected_duration_minutes=137, max_player_probes=3)
tv = finalizer.finalize_source(tv_generated, "tv")
assert "com.nuvio.tv.MainActivity" in tv
assert "NuvioNavHost" in tv
assert "Screen.Player.createRoute" in tv
assert "LastPlaybackDiagnostics" in tv
assert "PlayerSettingsDataStore" in tv
assert "nuvio-tv-production" in tv
assert "durationOverlong" in tv
assert "durationSeconds / expected > 1.8" in tv
assert 'durationOverlong -> NativePlayerProbe("duration_conflict"' in tv
assert '"duration_identity_upper"' in tv
assert "rows.take(3)" in tv
assert "probeNativePlayer(row.url, row.headers, row.type, 137, fixtureSlug)" in tv
assert "probeNativePlayer(row.url, row.headers, row.type, 137)" not in tv
assert "__PLAYER_LIVE_CAPTURE_ENABLED__" not in tv
assert "if (false && result.state == \"ready\")" in tv
assert "captureTvPlayerLiveFrames(instrumentation, context, fixtureSlug, activity)" in tv
assert "FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv" in tv
assert "device.takeScreenshot(file)" in tv
# PlayerView uses an independent SurfaceView layer. Verify the generated
# official Kotlin records app-private PixelCopy bytes rather than assuming a
# black Android window screencap proves a broken movie or decoder.
for witness in (
    'findTvOfficialPlayerSurface(', 'androidx.media3.ui.PlayerView',
    'root.videoSurfaceView', 'android.view.SurfaceView',
    'android.view.PixelCopy.request(', 'android.view.PixelCopy.SUCCESS',
    'Bitmap.createBitmap(', '640, 360',
    'niakvio-native-surface-${fixtureSlug}-${frame}.png',
    'surface_unavailable', 'pixelcopy_timeout', 'pixelcopy_failed',
    'getExternalFilesDir("niakvio-native-tests")',
    'FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv',
    'source=official_player_surface_pixelcopy',
    'proof_authority=false publication_authority=false',
):
    assert witness in tv, witness
assert tv.index('copyTvProductionVideoSurface(') < tv.index('activity?.finish()')
assert "for (frame in 0..1)" in tv
# A second video witness at +800 ms still catches the splash/black preroll
# in source-pinned Purstream and Neko official-client runs. Keep 2 frames and
# the identical app-private export contract, but move the second far enough
# past buffering to make persistent black frames causally informative.
assert "Thread.sleep(4000L)" in tv
assert "Thread.sleep(800L)" not in tv
assert tv.index("Thread.sleep(4000L)") < tv.index("device.takeScreenshot(file)")
assert tv.index("captureTvPlayerLiveFrames(instrumentation, context, fixtureSlug, activity)") < tv.index("val audioTracks = probeTvAudioTracks")
assert tv.index("captureTvPlayerLiveFrames(instrumentation, context, fixtureSlug, activity)") < tv.index("activity?.finish()")
assert "ExoPlayer.Builder" not in tv
assert "PlayerPlaybackNetworking.createDataSourceFactory" not in tv
assert "FIELD_NATIVE_PLAYER_ENTRY client=tv" in tv
assert "FIELD_NATIVE_PLAYER_BEGIN client=tv" not in tv
assert "entry=nuvio-production-player" in tv
assert "production_surface=true" in tv
assert "UiDevice.getInstance(instrumentation)" in tv
assert "R.string.cd_audio_tracks" in tv
assert 'By.clazz("android.widget.RadioButton")' in tv
assert "val audioTracks = probeTvAudioTracks" in tv
# Media3 is inspected in the SAME attached official PlayerView, separately
# from Compose UI visibility and independently fetched HLS playlist topology.
for marker in (
    'findTvAttachedPlayerView(', 'view?.player',
    'player.isCommandAvailable(androidx.media3.common.Player.COMMAND_GET_TRACKS)',
    'player.currentTracks.groups',
    'androidx.media3.common.C.TRACK_TYPE_AUDIO',
    'androidx.media3.common.C.TRACK_TYPE_TEXT',
    'group.isTrackSelected(track)', 'group.isTrackSupported(track)',
    'media3_track_state=${acceptedReader.media3TrackState}',
    'media3_audio_selected=${acceptedReader.media3AudioSelected}',
    'media3_text_selected=${acceptedReader.media3TextSelected}',
    'media3_audio_languages64=${b64(acceptedReader.media3AudioLanguages)}',
    'media3_text_languages64=${b64(acceptedReader.media3TextLanguages)}',
):
    assert marker in tv, marker
assert tv.index('val media3Tracks = probeTvAttachedMedia3Tracks') < tv.index(
    'val audioTracks = probeTvAudioTracks'
)
assert tv.index('val media3Tracks = probeTvAttachedMedia3Tracks') < tv.index(
    'val subtitleTracks = probeTvIntegratedSubtitleTracks'
)
assert 'player.setTrackSelectionParameters(' not in tv
assert 'ExoPlayer.Builder' not in tv
assert "track.contentDescription" in tv
assert "findTvControlButton" in tv
assert "device.pressKeyCode(android.view.KeyEvent.KEYCODE_MEDIA_AUDIO_TRACK)" in tv
assert "device.pressKeyCode(android.view.KeyEvent.KEYCODE_CAPTIONS)" in tv
assert "device.pressDPadCenter()" not in tv
assert 'clickTvControlSameLabel(device, label, button, "audio")' in tv
assert 'clickTvControlSameLabel(device, controlLabel, button, "subtitle")' in tv
# The official player BACK event dismisses Compose audio overlay asynchronously.
# Verify the real UI has settled before sending CAPTIONS to its player route.
assert 'if (titleVisible) {' in tv
assert 'val backSent = device.pressBack()' in tv
assert 'var dismissed = device.wait(Until.gone(By.text(audioTitle)), 2200L)' in tv
assert 'escapeSent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_ESCAPE)' in tv
assert 'device.wait(Until.gone(By.text(audioTitle)), 1800L)' in tv
assert 'val dismissed = backSent &&' not in tv
assert 'Until.gone(By.text(audioTitle)), 2200L' in tv
assert 'FIELD_NATIVE_TV_TRACK_TRANSITION from=audio to=subtitle' in tv
assert 'if (overlayConfirmed) device.pressBack()' in tv
assert 'val subtitleOverlayTitle = context.getString(R.string.subtitle_dialog_title)' in tv
assert 'if (device.wait(Until.findObject(By.text(subtitleOverlayTitle)), 1200L) == null)' in tv
assert '!titleVisible -> "overlay_unconfirmed"' in tv
assert '!overlayConfirmed -> "overlay_unconfirmed"' in tv
assert "visibleTvLanguageNodes" in tv
assert "visibleTvBuiltInSourceNodes" in tv
assert 'By.clazz("android.widget.RadioButton")' in tv
assert "Regex.escape(builtIn)" in tv
assert "FIELD_NATIVE_TV_SUBTITLE_A11Y exact_rows=" in tv
assert "var internalNodes = visibleTvBuiltInSourceNodes(device, builtIn)" in tv
assert 'By.text(java.util.regex.Pattern.compile(".+"))' in tv
assert "maxOf(radioRows.size, languages.size)" in tv
assert "visibleLanguages.first().second.click()" not in tv
assert "private fun tvClickableLanguageCard(" in tv
assert "FIELD_NATIVE_TV_SUBTITLE_SOURCE_AGGREGATE languages_tested=" in tv
assert "val cardSelected = selectedCard?.let {" in tv
assert "val cardChecked = selectedCard?.let {" in tv
assert "it.isChecked" in tv
assert "val languageSelected = clickSucceeded && (cardSelected || cardChecked)" in tv
assert "card_selected=${cardSelected} card_checked=${cardChecked}" in tv
assert "val sourceCandidates = if (" in tv
assert "device.wait(Until.hasObject(By.text(builtIn)), 900L)" in tv
assert "val sourceNodes = if (languageSelected) sourceCandidates else emptyList()" in tv
assert "candidate_source_rows=${sourceCandidates.size.coerceAtMost(128)}" in tv
assert "confirmedSourceRows += sourceCandidates.size" not in tv
assert "confirmedSourceRows += sourceNodes.size.coerceAtMost(64)" in tv
assert 'count = if (overlayConfirmed) confirmedSourceRows else -1' in tv
assert "Compose TV exposes Role.RadioButton inconsistently" in tv
assert "device.wait(Until.findObject(By.desc(label)), 500L)" in tv
assert "androidx.test.uiautomator.UiObject2?" in tv
assert 'Until.hasObject(By.clazz("android.widget.RadioButton")), 1200L' in tv
assert "Until.hasObject(By.text(builtIn)), 2500L" not in tv
assert "normalizeTvVisibleLanguage" in tv
assert "Locale.getAvailableLocales()" in tv
assert "locale.getDisplayLanguage(java.util.Locale.ENGLISH)" in tv
# Full-match language labels only: two-letter UI fragments (PM, AT) are not
# audio track proof. Preserve recognized ISO tags and full localized names.
assert "matchEntire(raw)" in tv
assert "val isoCodes = locales.asSequence()" in tv
assert "return code.takeIf { it in isoCodes }" in tv
assert "surface.length < 3" in tv
assert "names.any { it == surface }" in tv
assert "locale.isO3Language.equals(code" in tv
assert 'Regex("""(?i)(?:^|[^a-z])' not in tv
assert "containsMatchIn(lowered)" not in tv
assert "audio_track_count=${acceptedReader.audioTrackCount}" in tv
assert "subtitle_track_count=${acceptedReader.subtitleTrackCount}" in tv
assert "video_height=${acceptedReader.videoHeight}" in tv
assert "diagnostic_first_frame_ms=${acceptedReader.diagnosticFirstFrameMs}" in tv
assert "diagnostic_played=${acceptedReader.diagnosticPlayed}" in tv
assert "diagnostic_late_format=${acceptedReader.diagnosticLateFormat}" in tv
assert "initialDiagnostics.videoResolution.isNullOrBlank()" in tv
assert "withTimeoutOrNull(0L)" in tv
assert "__PLAYER_VISIBLE_HOLD_MS__" not in tv
assert "FIELD_NATIVE_PLAYER_VISUAL_READY client=tv" in tv
assert tv.index("FIELD_NATIVE_PLAYER_VISUAL_READY client=tv") < tv.index(
    "val audioTracks = probeTvAudioTracks(instrumentation, context)"
)
assert "Thread.sleep(0L)" in tv
# Targeted TV capture is a pure observational witness, never a proof gate.
old_target = os.environ.get("NIAKVIO_TARGET_PROVIDER")
try:
    os.environ["NIAKVIO_TARGET_PROVIDER"] = "neko-sama"
    targeted_tv = finalizer.finalize_source(
        mod.augment_android_test(source("tv"), client="tv", expected_duration_minutes=25),
        "tv",
    )
    assert 'if (true && result.state == "ready")' in targeted_tv
    assert "official-player-live" not in targeted_tv  # file is copied by shell
    assert "niakvio-native-player-${fixtureSlug}-${frame}.png" in targeted_tv
    assert "proof_authority=false" in targeted_tv
    assert "file.length() >= 4096L" in targeted_tv
    assert 'getExternalFilesDir("niakvio-native-tests")' in targeted_tv
    assert "file.copyTo(java.io.File(externalDir, file.name), overwrite = true)" in targeted_tv
finally:
    if old_target is None:
        os.environ.pop("NIAKVIO_TARGET_PROVIDER", None)
    else:
        os.environ["NIAKVIO_TARGET_PROVIDER"] = old_target

assert "diagnosticFirstFrameMs = diagnostics.firstFrameMs" in tv
# The bounded late-format second observation belongs only to the exact-byte
# native candidate oracle. Normal cohorts must not pay a per-provider wait.
old_candidate_sha = os.environ.get("NIAKVIO_NATIVE_CANDIDATE_SHA256")
try:
    os.environ["NIAKVIO_NATIVE_CANDIDATE_SHA256"] = "a1" * 32
    tv_candidate = finalizer.finalize_source(
        mod.augment_android_test(source("tv"), client="tv", expected_duration_minutes=137), "tv"
    )
    assert "withTimeoutOrNull(4500L)" in tv_candidate
    assert "Thread.sleep(2400L)" in tv_candidate
    assert "FIELD_NATIVE_PLAYER_VISUAL_READY client=tv" in tv_candidate
    assert "__PLAYER_VISIBLE_HOLD_MS__" not in tv_candidate
    assert "diagnosticLateFormat = diagnostics !== initialDiagnostics" in tv_candidate
    assert 'row.result.startsWith("Error", ignoreCase = true)' in tv_candidate
finally:
    if old_candidate_sha is None:
        os.environ.pop("NIAKVIO_NATIVE_CANDIDATE_SHA256", None)
    else:
        os.environ["NIAKVIO_NATIVE_CANDIDATE_SHA256"] = old_candidate_sha
assert 'diagnosticPlayed = diagnostics.result.startsWith("Played", ignoreCase = true)' in tv
assert "R.string.cd_subtitles" in tv
assert "R.string.subtitle_built_in" in tv
assert "diagnostics.videoResolution" in tv
# Kotlin triple-quoted regex is raw; a double backslash matches a literal
# "\d" instead of 1920x1080. Assert both the immediate and late-format readers.
assert tv.count(r'Regex("""(\d{2,5})x(\d{2,5})""")') == 2
assert r'Regex("""(\\d{2,5})x(\\d{2,5})""")' not in tv
assert "audio_track_count=${transport.audioTrackCount}" in tv
assert "subtitle_variant_matrix64=${b64(transport.subtitleVariantMatrix)}" in tv
assert "variant_codecs64=${b64(transport.variantCodecs)}" in tv

# Production Nuvio receives the provider output. Any sanitation/normalization after
# that belongs to Nuvio itself and is deliberately not reimplemented by the lab.
assert "headers = headers" in tv
assert 'playbackHeaders["Range"]' not in tv
assert "--add-opens" not in tv
assert "usesCleartextTraffic" not in tv

reader_call = tv.index("val reader = probeNativePlayer(row.url, row.headers, row.type, 137, fixtureSlug)")
transport_call = tv.index("val transport = probeTransport(row.url, row.headers)")
assert reader_call < transport_call

mobile_generated = mod.augment_android_test(source("mobile"), client="mobile", expected_duration_minutes=137, max_player_probes=2)
mobile = finalizer.finalize_source(mobile_generated, "mobile")
mobile_compare_generated = mod.augment_android_test(
    source("mobile"),
    client="mobile",
    expected_duration_minutes=137,
    max_player_probes=1,
    compare_engines=True,
)
mobile_compare = finalizer.finalize_source(mobile_compare_generated, "mobile")
assert "com.nuvio.app.MainActivity" in mobile
assert "PlatformPlayerSurface" in mobile
assert "nuvio-mobile-production" in mobile
assert "production_surface=true" in mobile
assert "forcedEngine: AndroidPlaybackEngine? = null" in mobile
assert "playbackEngine = forcedEngine" in mobile
assert "FIELD_NATIVE_ENGINE_COMPARE" not in mobile
assert "rows.take(2)" in mobile
assert "probeNativePlayer(row.url, row.headers, row.type, 137)" in mobile
assert "ExoPlayer.Builder" not in mobile
assert "PlatformPlaybackDataSourceFactory.create" not in mobile
assert "sourceHeaders = headers.orEmpty()" in mobile
assert "Auto mode intentionally emits null" in mobile
assert 'Intent().setClassName(' in mobile
assert "queryIntentActivities(launcherQuery, 0)" in mobile
assert "launchActivity.activityInfo.packageName," in mobile
assert "launchActivity.activityInfo.name," in mobile
assert "MainActivity::class.java.packageName," not in mobile
assert "context.packageName," not in mobile
assert '"com.nuviodebug.com",\n                MainActivity::class.java.name' not in mobile
assert "MainActivity::class.java.name" in mobile
assert "Intent(context, MainActivity::class.java)" not in mobile
assert "getLaunchIntentForPackage(context.packageName)" not in mobile
assert "PlayerEngineController" in mobile
assert "controllerRef.set(controller)" in mobile
assert "getAudioTracks()" in mobile
assert "getSubtitleTracks()" in mobile
assert "controllerRef.get()?.playbackEngine?.name" in mobile
assert "snapshot?.videoHeight" in mobile
assert "audio_track_count=${acceptedReader.audioTrackCount}" in mobile
assert "subtitle_track_count=${acceptedReader.subtitleTrackCount}" in mobile
assert "video_height=${acceptedReader.videoHeight}" in mobile
assert "audio_track_languages64=${b64(acceptedReader.audioTrackLanguages)}" in mobile
assert "fallbackReader" in mobile
assert "AndroidPlaybackEngine.Libmpv" in mobile
assert "acceptedReader = fallbackReader?.takeIf" in mobile
assert "audio_track_count=${transport.audioTrackCount}" in mobile
assert "audio_track_languages64=${b64(transport.audioTrackLanguages)}" in mobile
assert "FIELD_NATIVE_PLAYER_ENTRY client=mobile" in mobile
assert "FIELD_NATIVE_PLAYER_BEGIN client=mobile" not in mobile
assert mobile.index("val reader = probeNativePlayer(row.url, row.headers, row.type, 137)") < mobile.index("val transport = probeTransport(row.url, row.headers)")
assert "FIELD_NATIVE_ENGINE_COMPARE client=mobile" in mobile_compare
assert "AndroidPlaybackEngine.ExoPlayer" in mobile_compare
assert "AndroidPlaybackEngine.Libmpv" in mobile_compare
assert "same_source=true" in mobile_compare
assert "comparison_order=post_auto" in mobile_compare
auto_call = mobile_compare.index("val reader = probeNativePlayer(row.url, row.headers, row.type, 137)")
exo_call = mobile_compare.index("val exoReader = probeNativePlayer(")
libmpv_call = mobile_compare.index("val libmpvReader = probeNativePlayer(")
compare_emit = mobile_compare.index("FIELD_NATIVE_ENGINE_COMPARE client=mobile")
compare_transport = mobile_compare.index("val transport = probeTransport(row.url, row.headers)")
assert auto_call < exo_call < libmpv_call < compare_emit < compare_transport


def complete_reach_evidence(lines: list[str]) -> list[str]:
    player = next((line for line in lines if line.startswith("FIELD_NATIVE_PLAYER ")), "")
    parsed = dict(
        token.split("=", 1)
        for token in player.split()[1:]
        if "=" in token
    )
    client = parsed.get("client", "test")
    fixture = parsed.get("fixture", "sinners")
    provider = parsed.get("provider64", parsed.get("provider", "x"))
    request_type = parsed.get("request_type", "movie")
    return [
        f"FIELD_NATIVE_CORPUS_BEGIN client={client} fixture={fixture} providers=1",
        f"FIELD_NATIVE_RESULT client={client} fixture={fixture} provider64={provider} request_type={request_type} route_mode=declared state=ok count=0",
        *lines,
        f"FIELD_NATIVE_CORPUS_END client={client} fixture={fixture} providers=1",
    ]


def reach_gate(lines: list[str], *, blocking: bool = False, complete: bool = True):
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "reader.log"
        evidence = complete_reach_evidence(lines) if complete else lines
        log.write_text("\n".join(evidence) + "\n", encoding="utf-8")
        env = os.environ.copy()
        if blocking:
            env["NIAKVIO_NATIVE_PLAYER_GATE_BLOCKING"] = "1"
        else:
            env.pop("NIAKVIO_NATIVE_PLAYER_GATE_BLOCKING", None)
        return subprocess.run(
            ["node", str(PLAYER_REACH_GATE), str(log)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            env=env,
        )


# A setup attempt is not a reader reach, even if a terminal FIELD_NATIVE_PLAYER row
# exists. With a structurally complete corpus it remains negative evidence owned by
# the Brain rather than a Lab-infrastructure failure. Strict callers can explicitly
# restore exit 4.
no_launch_lines = [
    "FIELD_NATIVE_PLAYER client=mobile fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=error engine=nuvio-mobile http_status=0 failure_stage=player_setup error_code=NO_LAUNCH_INTENT"
]

# The fail-closed corpus rule remains independently enforced: an isolated player row
# is incomplete evidence and must never be downgraded to ordinary Brain evidence.
incomplete_no_launch = reach_gate(no_launch_lines, complete=False)
assert incomplete_no_launch.returncode == 5, (incomplete_no_launch.stdout, incomplete_no_launch.stderr)
assert "incomplete_native_evidence" in incomplete_no_launch.stderr
assert "blocking=true" in incomplete_no_launch.stderr
assert "owner=lab_infra" in incomplete_no_launch.stderr

no_launch = reach_gate(no_launch_lines)
assert no_launch.returncode == 0, (no_launch.stdout, no_launch.stderr)
assert "production_player_never_reached" in no_launch.stderr
assert "setup_rejected=1" in no_launch.stderr
assert "blocking=false" in no_launch.stderr
assert "owner=brain" in no_launch.stderr

strict_no_launch = reach_gate(no_launch_lines, blocking=True)
assert strict_no_launch.returncode == 4, (strict_no_launch.stdout, strict_no_launch.stderr)
assert "blocking=true" in strict_no_launch.stderr
assert "owner=brain" in strict_no_launch.stderr

setup_only = reach_gate([
    "FIELD_NATIVE_PLAYER client=mobile fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=error engine=nuvio-mobile-production http_status=0 failure_stage=player_setup error_code=WRONG_ACTIVITY"
])
assert setup_only.returncode == 0, (setup_only.stdout, setup_only.stderr)
assert "setup_rejected=1" in setup_only.stderr
assert "blocking=false" in setup_only.stderr
assert "owner=brain" in setup_only.stderr

real_player_error = reach_gate([
    "FIELD_NATIVE_PLAYER client=tv fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=error engine=nuvio-tv-production production_surface=true http_status=0 failure_stage=player error_code=HTTP_403"
])
assert real_player_error.returncode == 0, (real_player_error.stdout, real_player_error.stderr)
assert "production_playback_never_verified" in real_player_error.stderr
assert "production=1" in real_player_error.stderr
assert "playback_verified=0" in real_player_error.stderr
assert "playback_failed=1" in real_player_error.stderr

strict_player_error = reach_gate([
    "FIELD_NATIVE_PLAYER client=tv fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=error engine=nuvio-tv-production production_surface=true http_status=403 failure_stage=player error_code=HTTP_403"
], blocking=True)
assert strict_player_error.returncode == 4, (strict_player_error.stdout, strict_player_error.stderr)
assert "production_playback_never_verified" in strict_player_error.stderr

mobile_real_engine = reach_gate([
    "FIELD_NATIVE_PLAYER client=mobile fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=ready engine=ExoPlayer production_surface=true http_status=0 failure_stage=none video_width=1920 video_height=1080"
], blocking=True)
assert mobile_real_engine.returncode == 0, (mobile_real_engine.stdout, mobile_real_engine.stderr)
assert "playback_verified=1" in mobile_real_engine.stdout
assert "verified_clients=mobile:1" in mobile_real_engine.stdout

# A READY/23-minute metadata snapshot was observed for French-Manga on
# Android TV even though direct HLS transport answered 403 and no video
# dimensions were recorded. A nonzero duration is NOT video-track proof.
# Do not turn this native failure into a fake player/media FULL.
tv_ready_unproven = reach_gate([
    "FIELD_NATIVE_PLAYER client=tv fixture=jujutsu-kaisen-s01e01 "
    "provider64=x request_type=anime route_mode=declared index=0 "
    "state=ready engine=nuvio-tv-production production_surface=true "
    "http_status=0 failure_stage=none duration_seconds=1435.007 "
    "video_width=0 video_height=0 audio_track_count=0 "
    "diagnostic_first_frame_ms=500 diagnostic_played=true"
], blocking=True)
assert tv_ready_unproven.returncode == 4, (
    tv_ready_unproven.stdout, tv_ready_unproven.stderr,
)
assert "production_playback_never_verified" in tv_ready_unproven.stderr
assert "playback_verified=0" in tv_ready_unproven.stderr

tv_ready_partial = reach_gate([
    "FIELD_NATIVE_PLAYER client=tv fixture=jujutsu-kaisen-s01e01 "
    "provider64=x request_type=anime route_mode=declared index=0 "
    "state=ready engine=nuvio-tv-production production_surface=true "
    "http_status=0 failure_stage=none duration_seconds=1435.007 "
    "video_width=0 video_height=0 audio_track_count=0"
])
assert tv_ready_partial.returncode == 0
assert "production_playback_never_verified" in tv_ready_partial.stderr

short_media = reach_gate([
    "FIELD_NATIVE_PLAYER client=desktop fixture=sinners provider64=x request_type=movie route_mode=declared index=0 state=short_media engine=nuvio-desktop-production production_surface=true http_status=0 failure_stage=duration_identity"
], blocking=True)
assert short_media.returncode == 4, (short_media.stdout, short_media.stderr)
assert "production_playback_never_verified" in short_media.stderr

rows = [{"id": "A"}, {"id": "MOVIESDRIVE"}, {"id": "B"}]
assert [row["id"] for row in mod.filter_staged_providers(rows, "moviesdrive")] == ["MOVIESDRIVE"]
assert mod.filter_staged_providers(rows, "") == rows
try:
    mod.filter_staged_providers(rows, "missing")
except ValueError:
    pass
else:
    raise AssertionError("unknown targeted provider must fail closed")

# Real NuvioTV can render a typed Media3 error in Compose while the
# persisted diagnostics flow remains Pending; no generic timeout may erase
# a visible official parser failure.
for required in (
    "private fun visibleTvPlayerError(",
    'UiDevice.getInstance(instrumentation)',
    'By.textContains(code)',
    '"ERROR_CODE_PARSING_MANIFEST_MALFORMED" to "parser"',
    '"ERROR_CODE_IO_BAD_HTTP_STATUS" to "http_response"',
    '"NuvioTVVisiblePlayerError"',
    'if (visible != null)',
    '"READER_TIMEOUT"',
    'hls_chain_reason=${transport.hlsChainReason}',
):
    assert required in tv, required
assert tv.index('val visible = runCatching { visibleTvPlayerError(instrumentation) }') < tv.index('NativePlayerProbe("timeout", "nuvio-tv-production"')

# Official TV Purstream #49397488870: HLS offered 2 fr/en audio and 2 fr/en
# subtitle tracks, but the Compose UI observer found 0 / unknown. Emit only
# enum/counters from the actual official UI, never raw node strings or guessed
# counts taken from HLS. These markers are diagnostic, NOT playback proof.
for kind, states in (
    ("audio", ("control_missing", "rows_observed", "empty_after_click", "observer_exception")),
    ("subtitle", ("control_missing", "source_rows_observed", "source_rows_absent", "observer_exception")),
):
    assert f"FIELD_NATIVE_TV_TRACK_UI observer={kind}" in tv
    for state in states:
        # Fixed states are direct enum tokens; dynamic states are Kotlin
        # conditional string literal branches, never raw UI text.
        if state in {"rows_observed", "empty_after_click", "source_rows_observed", "source_rows_absent"}:
            assert f'"{state}"' in tv, (kind, state)
        else:
            assert f"state={state}" in tv, (kind, state)
assert 'radio_rows=${radioRows.size.coerceAtMost(128)}' in tv
assert 'source_rows=${confirmedSourceRows.coerceAtMost(128)}' in tv
assert 'language_rows=${languages.size.coerceAtMost(128)}' in tv
assert 'proof_authority=false' in tv
assert "FIELD_NATIVE_TV_TRACK_UI" not in mobile

print("native player diagnostics codegen tests passed")

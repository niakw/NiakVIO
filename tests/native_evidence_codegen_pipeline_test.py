#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from current_provider_scope import visible_provider_count

PINNED_MANIFEST_URL = (
    "https://raw.githubusercontent.com/niakw/NiakVIO/"
    "0123456789abcdef0123456789abcdef01234567/manifest.json"
)


def load(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


corpus = load("native_corpus_validation", "scripts/prepare_native_corpus_validation.py")
reader = load("native_player_diag_codegen", "scripts/native_player_diagnostics_codegen.py")
reader_finalizer = load("native_reader_source_finalizer", "scripts/finalize_native_android_reader_source.py")
contract = load("native_request_contract", "scripts/augment_native_corpus_request_contract.py")
provider_loading = load("native_provider_loading", "scripts/augment_native_provider_loading.py")
desktop_player = load("native_desktop_player", "scripts/augment_native_desktop_player.py")

manifest = ROOT / "manifest.json"
providers = corpus.manifest_providers()
assert len(providers) == visible_provider_count(), len(providers)
selected = []
seen_selected: set[str] = set()
for wanted in ("movieshunt", "purstream", "anime-sama"):
    row = next((p for p in providers if str(p["id"]).casefold() == wanted), None)
    if row is not None and wanted not in seen_selected:
        selected.append({**row, "asset": f"p{len(selected):03d}.js"})
        seen_selected.add(wanted)
for row in providers:
    if len(selected) >= 2:
        break
    key = str(row["id"]).casefold()
    if key in seen_selected:
        continue
    selected.append({**row, "asset": f"p{len(selected):03d}.js"})
    seen_selected.add(key)
assert len(selected) >= 2

with tempfile.TemporaryDirectory() as tmp_raw:
    tmp = Path(tmp_raw)

    movie = corpus.fixture_by_slug("sinners-2025")
    tv_source = reader.augment_android_test(
        corpus.android_test(movie, selected, "tv"),
        client="tv",
        expected_duration_minutes=movie.get("expectedDurationMinutes"),
        max_player_probes=4,
    )
    tv_source = reader_finalizer.finalize_source(tv_source, "tv")
    tv_path = tmp / "Tv.kt"
    tv_path.write_text(tv_source, encoding="utf-8")
    contract.augment(tv_path, "tv", "sinners-2025", manifest)
    provider_loading.augment(tv_path, "tv", manifest, PINNED_MANIFEST_URL, "")
    tv_out = tv_path.read_text(encoding="utf-8")
    for required in (
        "FIELD_NATIVE_UI_LAUNCHED client=tv",
        "FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv",
        "FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv",
        "officialPluginManager.executeScraper(loadedScraper",
        "FIELD_NATIVE_PLAYER_ENTRY client=tv",
        "FIELD_NATIVE_PLAYER_BEGIN client=tv",
        "request_type=$requestMediaType route_mode=$routeMode index=$index",
        "Screen.Player.createRoute",
        "NuvioNavHost",
        "LastPlaybackDiagnostics",
        "nuvio-tv-production",
        "UiDevice.getInstance(instrumentation)",
        'By.clazz("android.widget.RadioButton")',
        "FIELD_NATIVE_TV_TRACK_UI observer=audio",
        "FIELD_NATIVE_TV_TRACK_UI observer=subtitle",
        "title_visible=",
        "default_visible=",
        "ui_default_only",
        "FIELD_NATIVE_TV_SUBTITLE_LANGUAGE_ACTIVATION index=",
        "FIELD_NATIVE_TV_SUBTITLE_SOURCE_AGGREGATE languages_tested=",
        "private fun tvClickableLanguageCard(",
        "requestedLanguages.forEachIndexed",
        "runCatching { it.isSelected }",
        'stage=${stage} cause=${cause}',
        'runCatching { node.text }.getOrNull()',
        "proof_authority=false",
        "logical_provider64=${b64(row.provider)}",
        "audio_track_count=${acceptedReader.audioTrackCount}",
        "audio_track_languages64=${b64(acceptedReader.audioTrackLanguages)}",
        "audio_track_count=${transport.audioTrackCount}",
        "audio_track_languages64=${b64(transport.audioTrackLanguages)}",
        "subtitle_track_count=${acceptedReader.subtitleTrackCount}",
        "video_height=${acceptedReader.videoHeight}",
        "subtitle_variant_matrix64=${b64(transport.subtitleVariantMatrix)}",
    ):
        assert required in tv_out, required
    # Official upstream NuvioTV baselineprofile.NuvioUi.prepareHome already
    # requires guest sign-in bypass before a TV playback journey. A fresh
    # client otherwise stays on the QR/error screen while the instrumented
    # provider worker records an unattributed zero. Observe real home state
    # before any published-provider execution; never invent playback success.
    assert "private fun prepareTvGuestSession(instrumentation: android.app.Instrumentation)" in tv_out
    assert "private fun tvGuestHomeVisible(" in tv_out
    # Actual #49528111043 on-screen home has collapsed icon-only sidebar.
    # Upstream NuvioTV MainActivity uses Role.Tab + contentDescription
    # even with no visible Library / Settings text.
    assert 'androidx.test.uiautomator.By.desc("Home")' in tv_out
    assert 'androidx.test.uiautomator.By.desc("Search")' in tv_out
    assert 'androidx.test.uiautomator.By.desc("Settings")' in tv_out
    assert 'homeTab && (searchTab || settingsTab)' in tv_out
    # A direct UiObject2.click was reported as selected while the official
    # client visibly remained on the QR screen in MeowTV #49523885822.
    # Require focus-navigation/center selection and real disappearance.
    assert "private fun tvGuestFocusOn(" in tv_out
    assert "private fun tvGuestFocusAndSelect(" in tv_out
    assert "androidx.test.uiautomator.By.focused(true)" in tv_out
    assert "device.pressDPadCenter()" in tv_out
    assert "device.pressDPadRight()" in tv_out
    assert "device.pressDPadDown()" in tv_out
    assert "guestSelected = tvGuestFocusAndSelect(device, guestLabel)" in tv_out
    assert "guestSelected = try { guest.click(); true }" not in tv_out
    assert "return tvGuestNode(device, label) == null || tvGuestHomeVisible(device)" in tv_out
    assert "selection_mode=dpad_focus_verified" in tv_out
    assert 'val guestLabel = "Continue without account"' in tv_out
    assert 'listOf("Continue for now", "Essential", "Continue", "Profile 1")' in tv_out
    assert "private fun canonicalResourcePath(path: String): String" in tv_out
    assert 'Regex("[^/]+").replace(path)' in tv_out
    assert '"~signed"' in tv_out
    assert "prepareTvGuestSession(instrumentation)" in tv_out
    assert "FIELD_NATIVE_TV_ONBOARDING client=tv state=" in tv_out
    assert "auth_still_visible=" in tv_out
    assert "test_only=true provider_mutation_allowed=false playback_authority=false" in tv_out
    assert "FIELD_NATIVE_TV_ONBOARDING client=mobile" not in tv_out
    assert "private fun sha256(value: String): String" in tv_out
    assert '.joinToString("") { "%02x".format(it.toInt() and 0xff) }' in tv_out
    assert "stream_sha256=${sha256(row.url)}" in tv_out
    assert "code_sha256=$codeSha256" in tv_out
    assert "entryPoint.pluginDataStore().getScraperCode(scraper.id).orEmpty()" in tv_out
    assert "digest(installedCode.toByteArray(Charsets.UTF_8))" in tv_out
    assert "digest(scraper.code.toByteArray(Charsets.UTF_8))" not in tv_out
    assert "loadedTypes == declaredTypes && installedCode.isNotBlank()" in tv_out
    assert tv_out.count("FIELD_NATIVE_PLAYER_ENTRY client=tv") == 1
    assert tv_out.count("FIELD_NATIVE_PLAYER_BEGIN client=tv") == 1
    assert "providers.chunked(1)" in tv_out
    assert "providers.chunked(6)" not in tv_out
    assert "async(Dispatchers.IO)" in tv_out
    assert "providerJobs.awaitAll()" in tv_out
    assert "synchronized(niakvioPlayerProbeLock)" in tv_out
    assert "ExoPlayer.Builder" not in tv_out
    assert "PluginRuntime.executePlugin(" not in tv_out

    # Adaptive catalogue fallback is provider-yield discovery, not a second
    # production-player campaign. A hostile media URL must not abort traversal
    # of the remaining clean-zero providers. The request-contract augmenter owns
    # this runtime switch and must compile the probe loop to zero iterations.
    adaptive_path = tmp / "TvAdaptive.kt"
    adaptive_path.write_text(tv_source, encoding="utf-8")
    previous_disable = os.environ.get("NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES")
    os.environ["NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES"] = "1"
    try:
        contract.augment(adaptive_path, "tv", "sinners-2025", manifest)
    finally:
        if previous_disable is None:
            os.environ.pop("NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES", None)
        else:
            os.environ["NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES"] = previous_disable
    adaptive_out = adaptive_path.read_text(encoding="utf-8")
    assert "rows.take(0).forEachIndexed" in adaptive_out
    assert "providers.chunked(1)" in adaptive_out
    assert "providers.chunked(6)" not in adaptive_out

    # This first corpus intentionally generates 4 reader probes. A focused
    # adaptive runner restages the production Kotlin with --player-probes 1
    # BEFORE the request-contract augmenter enables the single targeted read.
    # Reusing tv_source would preserve rows.take(4) and falsely fail the CI
    # even though the actual targeted runner uses rows.take(1).
    assert "rows.take(4).forEachIndexed" in tv_source
    targeted_adaptive_path = tmp / "TvTargetedAdaptive.kt"
    targeted_source = reader.augment_android_test(
        corpus.android_test(movie, selected, "tv"),
        client="tv",
        expected_duration_minutes=movie.get("expectedDurationMinutes"),
        max_player_probes=1,
    )
    targeted_source = reader_finalizer.finalize_source(targeted_source, "tv")
    targeted_adaptive_path.write_text(targeted_source, encoding="utf-8")
    previous_disable = os.environ.get("NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES")
    os.environ["NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES"] = "0"
    try:
        contract.augment(targeted_adaptive_path, "tv", "sinners-2025", manifest)
    finally:
        if previous_disable is None:
            os.environ.pop("NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES", None)
        else:
            os.environ["NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES"] = previous_disable
    targeted_adaptive_out = targeted_adaptive_path.read_text(encoding="utf-8")
    assert "rows.take(1).forEachIndexed" in targeted_adaptive_out
    assert "rows.take(0).forEachIndexed" not in targeted_adaptive_out
    assert "probeNativePlayer(row.url, row.headers," in targeted_adaptive_out
    assert "FIELD_NATIVE_PLAYER_BEGIN client=tv" in targeted_adaptive_out


    anime = corpus.fixture_by_slug("jujutsu-kaisen-s01e01")
    mobile_source = reader.augment_android_test(
        corpus.android_test(anime, selected, "mobile"),
        client="mobile",
        expected_duration_minutes=anime.get("expectedDurationMinutes"),
        max_player_probes=4,
    )
    mobile_source = reader_finalizer.finalize_source(mobile_source, "mobile")
    mobile_path = tmp / "Mobile.kt"
    mobile_path.write_text(mobile_source, encoding="utf-8")
    contract.augment(mobile_path, "mobile", "jujutsu-kaisen-s01e01", manifest)
    provider_loading.augment(mobile_path, "mobile", manifest, PINNED_MANIFEST_URL, "")
    mobile_out = mobile_path.read_text(encoding="utf-8")
    for required in (
        "if (logicalFixtureMediaType !in declared) return emptyList<ProviderRequestRoute>()",
        "val runtimeMediaType = logicalFixtureMediaType",
        "return listOf<ProviderRequestRoute>(ProviderRequestRoute(runtimeMediaType))",
        "FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=mobile",
        "PluginRepository.executeScraper(loadedScraper",
        "PlatformPlayerSurface",
        "sourceHeaders = headers.orEmpty()",
        "nuvio-mobile-production",
        "FIELD_NATIVE_PLAYER_ENTRY client=mobile",
        "FIELD_NATIVE_PLAYER_BEGIN client=mobile",
        'Intent().setClassName(',
        '"com.nuviodebug.com"',
        'MainActivity::class.java.name',
        "PlayerEngineController",
        "getAudioTracks()",
        "getSubtitleTracks()",
        "logical_provider64=${b64(row.provider)}",
        "audio_track_count=${acceptedReader.audioTrackCount}",
        "audio_track_languages64=${b64(acceptedReader.audioTrackLanguages)}",
        "audio_track_count=${transport.audioTrackCount}",
        "subtitle_track_count=${acceptedReader.subtitleTrackCount}",
        "video_height=${acceptedReader.videoHeight}",
        "audio_variant_matrix64=${b64(transport.audioVariantMatrix)}",
        "variant_codecs64=${b64(transport.variantCodecs)}",
    ):
        assert required in mobile_out, required
    assert mobile_out.count("FIELD_NATIVE_PLAYER_ENTRY client=mobile") == 1
    assert mobile_out.count("FIELD_NATIVE_PLAYER_BEGIN client=mobile") == 1
    assert "providers.chunked(1)" in mobile_out
    assert "providers.chunked(6)" not in mobile_out
    assert "async(Dispatchers.IO)" in mobile_out
    assert "providerJobs.awaitAll()" in mobile_out
    assert "synchronized(niakvioPlayerProbeLock)" in mobile_out
    assert 'getLaunchIntentForPackage("com.nuviodebug.com")' not in mobile_out
    assert 'listOf("anime", "tv").map' not in mobile_out
    assert 'if (logicalFixtureMediaType == "anime") "tv"' not in mobile_out
    assert '"capability_probe"' not in mobile_out
    assert "ExoPlayer.Builder" not in mobile_out
    assert "PluginRepository.clearLocalState()" not in mobile_out
    assert "PluginRuntime.executePlugin(" not in mobile_out

    original_event = os.environ.pop("GITHUB_EVENT_NAME", None)
    try:
        for platform in ("macos", "windows"):
            desktop_path = tmp / f"Desktop-{platform}.kt"
            desktop_path.write_text(corpus.desktop_test(anime, selected), encoding="utf-8")
            contract.augment(desktop_path, "desktop", "jujutsu-kaisen-s01e01", manifest)
            provider_loading.augment(desktop_path, "desktop", manifest, PINNED_MANIFEST_URL, platform)
            desktop_player.augment(desktop_path, int(anime.get("expectedDurationMinutes") or 0), "all")
            completed = subprocess.run(
                [sys.executable, str(ROOT / "scripts/complete_native_desktop_frontend_phases.py"), str(desktop_path)],
                cwd=ROOT,
                text=True,
                capture_output=True,
            )
            assert completed.returncode == 0, completed.stdout + completed.stderr
            desktop_out = desktop_path.read_text(encoding="utf-8")
            for required in (
                "PluginRepository.executeScraper(loadedScraper",
                "PlatformPlayerSurface(",
                "probeDesktopProductionPlayer",
                "engine=nuvio-desktop-production",
                "sourceHeaders = headers.orEmpty()",
                'captureDesktopPhase("player-start"',
                'captureDesktopPhase("player-result"',
                "PlayerEngineController",
                "getAudioTracks()",
                "getSubtitleTracks()",
                "logical_provider64=${b64(row.provider)}",
                "audio_track_count=${reader.audioTrackCount}",
                "audio_track_languages64=${b64(reader.audioTrackLanguages)}",
                "subtitle_track_count=${reader.subtitleTrackCount}",
                "video_height=${reader.videoHeight}",
                "audio_track_count=${transport.audioTrackCount}",
                "audio_track_languages64=${b64(transport.audioTrackLanguages)}",
                "subtitle_variant_matrix64=${b64(transport.subtitleVariantMatrix)}",
            ):
                assert required in desktop_out, f"{platform}:{required}"
            assert "NativePlayerController(" not in desktop_out
            assert "controller.attach(" not in desktop_out
            assert "rows.take(" not in desktop_out
            assert "providers.chunked(1)" in desktop_out
            assert "providers.chunked(6)" not in desktop_out
            assert "async(Dispatchers.IO)" in desktop_out
            assert "providerJobs.awaitAll()" in desktop_out
            assert "synchronized(desktopPlayerProbeLock)" in desktop_out
            assert '.joinToString("") { "%02x".format(it.toInt() and 0xff) }' in desktop_out
            assert "25000L" in desktop_out
    finally:
        if original_event is not None:
            os.environ["GITHUB_EVENT_NAME"] = original_event


print("native evidence production-player codegen pipeline tests passed")

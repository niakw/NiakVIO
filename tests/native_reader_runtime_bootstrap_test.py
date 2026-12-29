#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from augment_native_corpus_request_contract import kotlin_map  # noqa: E402
from augment_native_provider_loading import insert_imports, platform_set_literal, repository_helpers, tv_helpers  # noqa: E402
from native_player_diagnostics_codegen import TV_IMPORTS  # noqa: E402
from nuvio_tv_test_bootstrap import enable_tv_tests  # noqa: E402

request_contract = (SCRIPTS / "augment_native_corpus_request_contract.py").read_text(encoding="utf-8")
provider_loading = (SCRIPTS / "augment_native_provider_loading.py").read_text(encoding="utf-8")
mobile_suite = (SCRIPTS / "run_native_corpus_mobile_suite.sh").read_text(encoding="utf-8")
desktop_suite = (SCRIPTS / "run_native_corpus_desktop_suite.sh").read_text(encoding="utf-8")
desktop_player = (SCRIPTS / "augment_native_desktop_player.py").read_text(encoding="utf-8")
desktop_workflow = (ROOT / ".github/workflows/native-desktop-reader-acceptance.yml").read_text(encoding="utf-8")
tv_bootstrap = (SCRIPTS / "nuvio_tv_test_bootstrap.py").read_text(encoding="utf-8")
shared_bootstrap = (SCRIPTS / "native_client_test_bootstrap.py").read_text(encoding="utf-8")
reader_acceptance = (SCRIPTS / "prepare_native_reader_acceptance.py").read_text(encoding="utf-8")
corpus_client = (SCRIPTS / "prepare_native_corpus_client.py").read_text(encoding="utf-8")
native_policy = json.loads((ROOT / "automation/native-human-ux-policy.json").read_text(encoding="utf-8"))
tv_allowed_gradle = set(native_policy["allowed_gradle_additions"]["tv"])
assert 'androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")' in tv_allowed_gradle
assert any(
    row.get("id") == "tv-uiautomator-audit-whitelist-drift" and row.get("status") == "resolved"
    for row in native_policy["job_blocker_memory"]["entries"]
)

# NuvioTV's androidTest compiler must not infer nested map Pair types through
# Kotlin's generic infix `to`; the real run previously failed before the corpus
# with "Cannot infer type for type parameter T".
generated_map = kotlin_map({"provider-a": ["movie", "tv"], "provider-b": ["anime"]})
assert "mapOf<String, Set<String>>" in generated_map
assert "Pair<String, Set<String>>" in generated_map
assert " to setOf" not in generated_map
assert "Pair<String, Set<String>>" in request_contract

# The same compiler-family failure can happen in any generated empty generic.
# Keep both the literal and owning property explicitly typed so TV/Mobile/Desktop
# cannot regress when a platform happens to have zero excluded providers.
assert platform_set_literal([]) == "emptySet<String>()"
assert platform_set_literal(["provider-a"]) == 'setOf<String>("provider-a")'
tv_empty = tv_helpers("https://raw.githubusercontent.com/niakw/NiakVIO/0123456789012345678901234567890123456789/manifest.json", [])
mobile_empty = repository_helpers("mobile", "https://raw.githubusercontent.com/niakw/NiakVIO/0123456789012345678901234567890123456789/manifest.json", [])
assert "private val platformExcludedProviders: Set<String> = emptySet<String>()" in tv_empty
assert "private val platformExcludedProviders: Set<String> = emptySet<String>()" in mobile_empty
assert 'return "emptySet()"' not in provider_loading
assert "private val platformExcludedProviders =" not in provider_loading
assert "emptyMap<String, com.nuvio.tv.domain.model.ScraperInfo>()" in provider_loading
assert "emptyMap<String, PluginScraper>()" in provider_loading

# Player and repository augmentation are two layers of one generated diagnostic TV
# test. Repository loading owns their shared Hilt/Flow imports; the player layer must
# never emit a second copy (the official Kotlin compiler rejects duplicates).
layered_tv_imports = insert_imports(
    "import androidx.test.platform.app.InstrumentationRegistry\n" + TV_IMPORTS,
    "tv",
)
for shared_import in (
    "import dagger.hilt.EntryPoint\n",
    "import dagger.hilt.InstallIn\n",
    "import dagger.hilt.android.EntryPointAccessors\n",
    "import dagger.hilt.components.SingletonComponent\n",
    "import kotlinx.coroutines.flow.first\n",
):
    assert shared_import not in TV_IMPORTS, shared_import
    assert layered_tv_imports.count(shared_import) == 1, shared_import

# The historical TV bootstrap entry point is now only a compatibility wrapper. The
# actual implementation is centralized in native_client_test_bootstrap.py so policy
# audits have one place to police diagnostic test plumbing. Never restore runtime or
# network mutation logic to this wrapper just to satisfy this test.
assert 'from native_client_test_bootstrap import enable_tv_tests' in tv_bootstrap
assert '__all__ = ["enable_tv_tests"]' in tv_bootstrap
for forbidden in (
    "write_text(",
    "defaultConfig",
    "AndroidManifest.xml",
    "android.permission.INTERNET",
    "usesCleartextTraffic",
    "networkSecurityConfig",
    "ExoPlayer.Builder",
):
    assert forbidden not in tv_bootstrap, f"tv-wrapper:{forbidden}"

# Diagnostic instrumentation bootstrap remains structural/version-agnostic and may
# add only test plumbing. It may create the Mobile *device-test* manifest needed to
# mirror the upstream Sentry auto-init flag, but must never mutate a production/main
# Android manifest or manufacture production playback/networking capabilities.
assert 'versionName = "0.8.4-beta"' not in shared_bootstrap
assert "defaultConfig" in shared_bootstrap
assert "testInstrumentationRunner" in shared_bootstrap
assert "runtime_mutation=false" in shared_bootstrap
assert 'composeApp/src/androidDeviceTest/AndroidManifest.xml' in shared_bootstrap
assert 'androidApp/src/main/AndroidManifest.xml' not in shared_bootstrap
assert 'composeApp/src/androidMain/AndroidManifest.xml' not in shared_bootstrap
assert 'app/src/main/AndroidManifest.xml' not in shared_bootstrap
for forbidden in (
    "android.permission.INTERNET",
    "usesCleartextTraffic",
    "networkSecurityConfig",
    "cleartextTrafficPermitted",
    "PlayerPlaybackNetworking",
    "PlatformPlaybackDataSourceFactory",
    "ExoPlayer.Builder",
    "setDefaultRequestProperties",
):
    assert forbidden not in shared_bootstrap, f"shared-bootstrap:{forbidden}"
assert "enable_tv_tests(repo)" in reader_acceptance
assert "enable_tv_tests(tv)" in corpus_client
assert "corpus.enable_tv_tests" not in reader_acceptance
assert "corpus.enable_tv_tests" not in corpus_client
with tempfile.TemporaryDirectory(prefix="niakvio-tv-bootstrap-") as tmp:
    repo = Path(tmp)
    build = repo / "app/build.gradle.kts"
    build.parent.mkdir(parents=True)
    build.write_text(
        '''android {\n    defaultConfig {\n        applicationId = "com.nuvio.tv"\n        versionCode = 9999\n        versionName = "9.99.0-future"\n    }\n    buildTypes {\n        debug {\n            signingConfig = signingConfigs.getByName("release")\n        }\n    }\n}\n''',
        encoding="utf-8",
    )
    enable_tv_tests(repo)
    first = build.read_text(encoding="utf-8")
    debug_entrypoint = repo / "app/src/debug/java/com/nuvio/tv/core/plugin/NiakvioPluginManagerEntryPoint.kt"
    assert debug_entrypoint.is_file()
    first_entrypoint = debug_entrypoint.read_text(encoding="utf-8")
    enable_tv_tests(repo)
    second = build.read_text(encoding="utf-8")
    second_entrypoint = debug_entrypoint.read_text(encoding="utf-8")
    assert second == first
    assert second_entrypoint == first_entrypoint
    assert first_entrypoint.count("interface NiakvioPluginManagerEntryPoint") == 1
    assert "@InstallIn(SingletonComponent::class)" in first_entrypoint
    assert "fun pluginManager(): PluginManager" in first_entrypoint
    assert "fun pluginRuntime(): PluginRuntime" in first_entrypoint
    assert "fun pluginDataStore(): PluginDataStore" in first_entrypoint
    assert "import com.nuvio.tv.data.local.PluginDataStore" in first_entrypoint
    assert "probeOfficialTvPromiseBridge(entryPoint.pluginRuntime())" in tv_empty
    assert "fun pluginRuntime(): PluginRuntime" in first_entrypoint
    assert first.count('testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"') == 1
    assert first.count('androidTestImplementation("androidx.test.ext:junit:1.3.0")') == 1
    assert first.count('androidTestImplementation("androidx.test:runner:1.7.0")') == 1
    # Generated TV diagnostics imports UiDevice, By and Until. A missing
    # UIAutomator test-only dependency blocked native Android run 44307300810.
    assert 'import androidx.test.uiautomator.UiDevice' in TV_IMPORTS
    assert first.count('androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")') == 1
    assert second.count('androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")') == 1
    assert 'signingConfigs.getByName("debug")' in first
    assert 'versionName = "9.99.0-future"' in first

# NuvioTV now selects the release keystore through a prCi conditional on debug.
# Hosted CI must still bootstrap the standard debug config without changing runtime
# or build-type behavior beyond signing configuration.
with tempfile.TemporaryDirectory(prefix="niakvio-tv-bootstrap-prci-") as tmp:
    repo = Path(tmp)
    build = repo / "app/build.gradle.kts"
    build.parent.mkdir(parents=True)
    build.write_text(
        '''android {\n    defaultConfig {\n        applicationId = "com.nuvio.tv"\n    }\n    buildTypes {\n        debug {\n            signingConfig = signingConfigs.getByName(if (prCi) "debug" else "release")\n        }\n    }\n}\n''',
        encoding="utf-8",
    )
    enable_tv_tests(repo)
    prepared = build.read_text(encoding="utf-8")
    assert 'signingConfig = signingConfigs.getByName("debug")' in prepared
    assert 'if (prCi)' not in prepared
    enable_tv_tests(repo)
    assert build.read_text(encoding="utf-8") == prepared

# Hilt must strip the test APK's nested declarations without losing the
# debug-only runtime accessor, even after synthetic async probes are generated.
from finalize_native_tv_test_entrypoint import finalize as finalize_tv_entrypoints  # noqa: E402
with tempfile.TemporaryDirectory(prefix="niakvio-tv-hilt-finalize-") as tmp:
    fixture_source = Path(tmp) / "NativeTvTest.kt"
    fixture_source.write_text(
        "import dagger.hilt.EntryPoint\n"
        "import dagger.hilt.InstallIn\n"
        "import dagger.hilt.android.EntryPointAccessors\n"
        "import dagger.hilt.components.SingletonComponent\n"
        + tv_empty
        + """
    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface NiakvioPlayerSettingsEntryPoint {
        fun playerSettingsDataStore(): PlayerSettingsDataStore
    }
    val settingsRef = NiakvioPlayerSettingsEntryPoint::class.java
""", encoding="utf-8")
    finalize_tv_entrypoints(fixture_source)
    finalized_source = fixture_source.read_text("utf-8")
    assert "interface NiakvioPluginManagerEntryPoint" not in finalized_source
    assert "interface NiakvioPlayerSettingsEntryPoint" not in finalized_source
    assert "fun pluginRuntime(): com.nuvio.tv.core.plugin.PluginRuntime" not in finalized_source
    assert "fun pluginDataStore(): com.nuvio.tv.data.local.PluginDataStore" not in finalized_source
    assert "probeOfficialTvPromiseBridge(entryPoint.pluginRuntime())" in finalized_source
    assert "import dagger.hilt.android.EntryPointAccessors" in finalized_source
    assert "@EntryPoint" not in finalized_source

# Mobile device diagnostics execute from composeApp, but the official launcher is the
# androidApp fullDebug APK whose debug application id is com.nuviodebug.com.
assert 'packageName: String = "com.nuviodebug.com"' in request_contract
assert ":androidApp:installFullDebug" in mobile_suite
assert "adb shell pm path com.nuviodebug.com" in mobile_suite
assert "FIELD_NATIVE_MOBILE_APP_INSTALLED" in mobile_suite

# Desktop diagnostic evidence must run under the same ordinary JVM/module policy and
# composition-local contract as the real NuvioDesktop UI. A direct component probe is
# diagnostic-only; it must not relax JVM privileges or count as human-UX acceptance.
for forbidden in (
    "--add-opens=java.desktop/java.awt.peer=ALL-UNNAMED",
    "--add-opens=java.desktop/sun.awt=ALL-UNNAMED",
    "MACOS_JAVA_OPENS",
    "JAVA_TOOL_OPTIONS",
):
    assert forbidden not in desktop_workflow, forbidden
assert "root_execution_forbidden" in desktop_suite
assert "privilege=ordinary-user" in desktop_suite
assert "import com.nuvio.app.core.ui.NuvioTheme" in desktop_player
assert "NuvioTheme {" in desktop_player
assert "desktopThrowableChain" in desktop_player
assert "exception_chain64=${{b64(reader.exceptionChain)}}" in desktop_player

# Verify test-only Hilt EntryPoint de-dup matches the generated Promise-control accessor.
from finalize_native_tv_test_entrypoint import finalize as finalize_tv_hilt
from native_client_test_bootstrap import TV_DEBUG_ENTRYPOINT

assert "fun pluginRuntime(): PluginRuntime" in TV_DEBUG_ENTRYPOINT
with tempfile.TemporaryDirectory(prefix="niakvio-tv-hilt-regression-") as temp:
    source = Path(temp) / "GeneratedNativeCorpus.kt"
    nested_settings = """
    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface NiakvioPlayerSettingsEntryPoint {
        fun playerSettingsDataStore(): PlayerSettingsDataStore
    }
"""
    generated = (
        "package com.nuvio.tv.core.plugin\n"
        "import dagger.hilt.EntryPoint\n"
        "import dagger.hilt.InstallIn\n"
        "import dagger.hilt.components.SingletonComponent\n"
        "import dagger.hilt.android.EntryPointAccessors\n"
        "class GeneratedNativeCorpus {\n"
        + tv_helpers("https://raw.githubusercontent.com/niakw/NiakVIO/main/manifest.json", [])
        + nested_settings
        + "    val playerAccessor = NiakvioPlayerSettingsEntryPoint::class.java\n"
        + "}\n"
    )
    source.write_text(generated, encoding="utf-8")
    finalize_tv_hilt(source)
    cleaned = source.read_text(encoding="utf-8")
    assert "interface NiakvioPluginManagerEntryPoint" not in cleaned
    assert "interface NiakvioPlayerSettingsEntryPoint" not in cleaned
    assert "NiakvioPluginManagerEntryPoint::class.java" in cleaned
    assert "NiakvioPlayerSettingsEntryPoint::class.java" in cleaned
    assert "probeOfficialTvPromiseBridge(entryPoint.pluginRuntime())" in cleaned
    assert "FIELD_NATIVE_TV_PROMISE_CONTROL" in cleaned
    assert "import dagger.hilt.android.EntryPointAccessors" in cleaned
    assert "import dagger.hilt.EntryPoint" not in cleaned
    assert "@InstallIn(SingletonComponent::class)" not in cleaned
    # Fail closed if generated code actually loses the test-only Hilt import.
    # A broken fixture's escaped newlines must never be papered over.
    source.write_text(
        generated.replace("import dagger.hilt.android.EntryPointAccessors" + chr(10), ""),
        encoding="utf-8",
    )
    try:
        finalize_tv_hilt(source)
    except SystemExit as error:
        assert "EntryPointAccessors import" in str(error)
    else:
        raise AssertionError("missing TV Hilt accessor import was silently accepted")
    # Reject a downgraded generated accessor: controls must be test-owned and
    # compile against the exact debug-only Hilt bridge, never an old method set.
    source.write_text(
        generated.replace(
            "        fun pluginRuntime(): com.nuvio.tv.core.plugin.PluginRuntime\n", ""
        ),
        encoding="utf-8",
    )
    try:
        finalize_tv_hilt(source)
    except SystemExit:
        pass
    else:
        raise AssertionError("old TV Hilt entrypoint was silently accepted")


print(
    "native reader runtime bootstrap contract passed: "
    "tv_explicit_pairs=true generated_empty_generics_typed=true tv_single_owner_hilt_imports=true "
    "tv_wrapper_non_mutating=true tv_version_agnostic_diagnostic_bootstrap=true "
    "tv_debug_hilt_accessor=true mobile_real_app=true desktop_ordinary_jvm_policy=true "
    "desktop_production_theme=true desktop_unwrapped_errors=true"
)

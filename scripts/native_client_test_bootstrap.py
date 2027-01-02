#!/usr/bin/env python3
"""Minimal test-only bootstrap for official Nuvio client checkouts.

This module may enable an upstream project's instrumentation source set, test
runner, test dependencies, and behavior-neutral packaging required for the
instrumentation APK to start. For TV it may also select a debug signing
configuration required to install the debug APK on the emulator. It must never
change production Android manifests, networking policy, player code, stream
headers, storage, DNS, proxying, decoder settings, or any other runtime
behaviour.
"""
from __future__ import annotations

from pathlib import Path

MOBILE_RUNNER = 'instrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"'
MOBILE_EXT_JUNIT = 'implementation("androidx.test.ext:junit:1.3.0")'
MOBILE_TEST_RUNNER = 'implementation("androidx.test:runner:1.7.0")'
MOBILE_LIBCXX_PICK_FIRST = 'pickFirsts.add("lib/*/libc++_shared.so")'
MOBILE_HOST_TEST_ANCHORS = (
    "        withHostTest { isIncludeAndroidResources = true }\n\n        compilerOptions {",
    "        withHostTest {}\n\n        compilerOptions {",
)
MOBILE_DEVICE_TEST_MANIFEST = '''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <application android:name="com.nuvio.app.NuvioApplication">
        <!--
          The official androidApp manifest disables Sentry auto-init because the
          application initializes Sentry itself after settings/config are loaded.
          The standalone instrumentation APK does not inherit androidApp's manifest,
          so mirror that one metadata bit in the test APK only. This prevents the
          SentryInitProvider in com.nuvio.app.test from requiring a DSN before any
          instrumentation test can start; production/main manifests remain untouched.
        -->
        <meta-data
            android:name="io.sentry.auto-init"
            android:value="false" />
        <!--
          The Mobile production player probe must launch the real MainActivity in
          the instrumentation process to attach PlatformPlayerSurface. The library
          test APK does not inherit androidApp's activity declaration, so mirror
          that official entry point in the test manifest only.
        -->
        <activity
            android:name="com.nuvio.app.MainActivity"
            android:configChanges="screenSize|smallestScreenSize|screenLayout|orientation"
            android:exported="true"
            android:supportsPictureInPicture="true"
            android:theme="@style/Theme.Nuvio.Splash">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''
TV_RUNNER = 'testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"'
TV_EXT_JUNIT = 'androidTestImplementation("androidx.test.ext:junit:1.3.0")'
TV_TEST_RUNNER = 'androidTestImplementation("androidx.test:runner:1.7.0")'
TV_UIAUTOMATOR = 'androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")'
TV_DEBUG_ENTRYPOINT = '''package com.nuvio.tv.core.plugin

import com.nuvio.tv.data.local.PlayerSettingsDataStore
import com.nuvio.tv.data.local.PluginDataStore
import dagger.hilt.EntryPoint
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/** Test-build-only accessors aggregated into the real debug SingletonComponent. */
@EntryPoint
@InstallIn(SingletonComponent::class)
interface NiakvioPluginManagerEntryPoint {
    fun pluginManager(): PluginManager
    fun pluginRuntime(): PluginRuntime
    fun pluginDataStore(): PluginDataStore
}

@EntryPoint
@InstallIn(SingletonComponent::class)
interface NiakvioPlayerSettingsEntryPoint {
    fun playerSettingsDataStore(): PlayerSettingsDataStore
}
'''


def _mobile_compilation_anchor(text: str) -> str:
    matches = [anchor for anchor in MOBILE_HOST_TEST_ANCHORS if text.count(anchor) == 1]
    if len(matches) != 1:
        counts = ",".join(str(text.count(anchor)) for anchor in MOBILE_HOST_TEST_ANCHORS)
        raise SystemExit(f"mobile device-test compilation anchor matches={len(matches)} counts={counts}")
    return matches[0]


def enable_mobile_device_tests(repo: Path) -> None:
    """Enable only the Android device-test source set in NuvioMobile."""
    repo = Path(repo)
    build = repo / "composeApp/build.gradle.kts"
    text = build.read_text(encoding="utf-8")

    if "withDeviceTest {" not in text:
        compilation_needle = _mobile_compilation_anchor(text)
        host_test_line = compilation_needle.split("\n\n", 1)[0]
        compilation_replacement = f'''{host_test_line}
        withDeviceTest {{
            instrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
            execution = "HOST"
        }}

        compilerOptions {{'''
        text = text.replace(compilation_needle, compilation_replacement, 1)

    if "val androidDeviceTest by getting {" not in text:
        source_needle = "        commonMain.dependencies {"
        source_replacement = '''        val androidDeviceTest by getting {
            dependencies {
                implementation("junit:junit:4.13.2")
                implementation("androidx.test.ext:junit:1.3.0")
                implementation("androidx.test:runner:1.7.0")
            }
        }
        commonMain.dependencies {'''
        if text.count(source_needle) != 1:
            raise SystemExit(
                f"mobile device-test dependency anchor count={text.count(source_needle)}"
            )
        text = text.replace(source_needle, source_replacement, 1)

    # The generated instrumentation APK merges duplicate copies of libc++ from
    # upstream native dependencies. Selecting one identical runtime copy is
    # packaging-only test plumbing: it does not alter the application/player,
    # provider, networking, Android permissions, or OS policy.
    if MOBILE_LIBCXX_PICK_FIRST not in text:
        compiler_needle = "        compilerOptions {"
        packaging_replacement = '''        packaging {
            jniLibs {
                pickFirsts.add("lib/*/libc++_shared.so")
            }
        }

        compilerOptions {'''
        if text.count(compiler_needle) != 1:
            raise SystemExit(
                f"mobile device-test packaging anchor count={text.count(compiler_needle)}"
            )
        text = text.replace(compiler_needle, packaging_replacement, 1)

    if text.count(MOBILE_LIBCXX_PICK_FIRST) != 1:
        raise SystemExit(
            f"mobile device-test libc++ packaging rule count={text.count(MOBILE_LIBCXX_PICK_FIRST)}"
        )

    build.write_text(text, encoding="utf-8")

    # NuvioMobile's official androidApp manifest already declares
    # io.sentry.auto-init=false. The androidDeviceTest APK is a separate package
    # (com.nuvio.app.test) and does not inherit that application manifest, so
    # SentryInitProvider otherwise starts before the runner and aborts on the
    # intentionally absent Lab DSN. Mirror the official setting in the device-test
    # source set only; never mutate androidMain/androidApp production manifests.
    test_manifest = repo / "composeApp/src/androidDeviceTest/AndroidManifest.xml"
    test_manifest.parent.mkdir(parents=True, exist_ok=True)
    if test_manifest.exists():
        existing = test_manifest.read_text(encoding="utf-8")
        if existing != MOBILE_DEVICE_TEST_MANIFEST:
            raise SystemExit(
                f"unexpected existing mobile device-test manifest content: {test_manifest}"
            )
    else:
        test_manifest.write_text(MOBILE_DEVICE_TEST_MANIFEST, encoding="utf-8")

    print(
        "FIELD_NATIVE_TEST_BOOTSTRAP client=mobile scope=test-only "
        "libcxx_pick_first=true sentry_auto_init=false runtime_mutation=false"
    )


def enable_tv_tests(repo: Path) -> None:
    """Enable NuvioTV instrumentation without touching production runtime code."""
    repo = Path(repo)
    build = repo / "app/build.gradle.kts"
    text = build.read_text(encoding="utf-8")

    # Hosted CI does not possess the official release signing key. Switching the
    # debug variant back to the standard debug keystore is packaging-only test plumbing.
    release_signing = '        debug {\n            signingConfig = signingConfigs.getByName("release")'
    conditional_release_signing = (
        '        debug {\n'
        '            signingConfig = signingConfigs.getByName(if (prCi) "debug" else "release")'
    )
    debug_signing = '        debug {\n            signingConfig = signingConfigs.getByName("debug")'
    if release_signing in text:
        text = text.replace(release_signing, debug_signing, 1)
    elif conditional_release_signing in text:
        text = text.replace(conditional_release_signing, debug_signing, 1)
    elif debug_signing not in text:
        raise SystemExit("NuvioTV debug signing contract missing")

    if TV_RUNNER not in text:
        default_config = "    defaultConfig {\n"
        if text.count(default_config) != 1:
            raise SystemExit(
                f"NuvioTV defaultConfig structural anchor count={text.count(default_config)}"
            )
        text = text.replace(default_config, default_config + f"        {TV_RUNNER}\n", 1)

    missing_dependencies = [
        dependency for dependency in (TV_EXT_JUNIT, TV_TEST_RUNNER, TV_UIAUTOMATOR) if dependency not in text
    ]
    if missing_dependencies:
        text = text.rstrip() + "\n\n\ndependencies {\n"
        text += "\n".join(f"    {dependency}" for dependency in missing_dependencies)
        text += "\n}\n"

    build.write_text(text, encoding="utf-8")

    # Hilt aggregates EntryPoints when compiling the target APK, not afterwards
    # when androidTest is compiled. Materialize both accessors in debug-only source
    # so they are part of the real debug SingletonComponent without changing main/release.
    entrypoint = repo / "app/src/debug/java/com/nuvio/tv/core/plugin/NiakvioPluginManagerEntryPoint.kt"
    entrypoint.parent.mkdir(parents=True, exist_ok=True)
    if entrypoint.exists() and entrypoint.read_text(encoding="utf-8") != TV_DEBUG_ENTRYPOINT:
        raise SystemExit(f"unexpected existing TV debug entrypoint content: {entrypoint}")
    entrypoint.write_text(TV_DEBUG_ENTRYPOINT, encoding="utf-8")

    print(
        "FIELD_NATIVE_TEST_BOOTSTRAP client=tv scope=test-only runtime_mutation=false "
        "hilt_debug_entrypoints=plugin_manager,player_settings"
    )

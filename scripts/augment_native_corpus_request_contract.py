#!/usr/bin/env python3
"""Augment generated native-corpus tests with the real Nuvio media-type contract.

Canonical provider identity is strictly movie|tv|anime, while Nuvio transport
metadata may additionally expose aliases such as series. The lab still traverses every
staged provider (including manifest-disabled rows), but executes only canonical media routes.

Canonical native acceptance selects providers with the logical fixture media type
and passes that same canonical movie|tv|anime value into the published Nuvio provider.
Any provider-specific transport alias belongs to the provider/Core structured contract,
not to the Lab harness. Cross-type capability discovery belongs to Learning/Deep, not
to this acceptance layer.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
CORPUS = ROOT / ".github/triggers/nuvio-client-lab.json"
CANONICAL = {"movie", "tv", "anime"}
TRANSPORT = CANONICAL | {"series"}

from native_media_type_contract import canonical_media_type, fixture_media_type  # noqa: E402
from rotating_corpus import fixture_by_slug as rotating_fixture_by_slug  # noqa: E402


def canonical_type(value: object) -> str:
    try:
        return canonical_media_type(value)
    except ValueError as error:
        raise SystemExit(str(error)) from error


def fixture(slug: str) -> dict:
    try:
        row = rotating_fixture_by_slug(slug)
    except KeyError as error:
        raise SystemExit(str(error)) from error
    return {key: value for key, value in row.items() if key not in {"slug", "lane"}}


def manifest_types(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[str]] = {}
    seen: set[str] = set()
    for row in data.get("scrapers", []):
        if not isinstance(row, dict):
            continue
        provider_id = str(row.get("id") or "").strip()
        if not provider_id:
            continue
        key = provider_id.casefold()
        if key in seen:
            raise SystemExit(f"duplicate provider id in canonical manifest: {provider_id}")
        seen.add(key)
        raw_supported = row.get("supportedTypes")
        if not isinstance(raw_supported, list) or not raw_supported:
            raise SystemExit(
                f"provider {provider_id}: supportedTypes must be a non-empty transport list"
            )
        supported: list[str] = []
        for raw in raw_supported:
            typ = str(raw or "").strip().lower()
            if typ not in TRANSPORT:
                raise SystemExit(f"provider {provider_id}: invalid transport supportedType {typ!r}")
            if typ not in supported:
                supported.append(typ)

        raw_canonical = row.get("canonicalSupportedTypes")
        if isinstance(raw_canonical, list) and raw_canonical:
            canonical_source = raw_canonical
        else:
            canonical_source = [value for value in supported if value in CANONICAL]
        types: list[str] = []
        for raw in canonical_source:
            typ = str(raw or "").strip().lower()
            if typ not in CANONICAL:
                raise SystemExit(f"provider {provider_id}: non-canonical canonicalSupportedType {typ!r}")
            if typ not in types:
                types.append(typ)
        if not types:
            raise SystemExit(f"provider {provider_id}: canonicalSupportedTypes must not be empty")
        out[key] = types
    if not out:
        raise SystemExit(f"manifest contains no providers: {path}")
    return out


def manifest_transport_types(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[str]] = {}
    for row in data.get("scrapers", []):
        if not isinstance(row, dict):
            continue
        provider_id = str(row.get("id") or "").strip()
        if not provider_id:
            continue
        raw_supported = row.get("supportedTypes")
        if not isinstance(raw_supported, list) or not raw_supported:
            raise SystemExit(f"provider {provider_id}: supportedTypes must be a non-empty transport list")
        values: list[str] = []
        for raw in raw_supported:
            typ = str(raw or "").strip().lower()
            if typ not in TRANSPORT:
                raise SystemExit(f"provider {provider_id}: invalid transport supportedType {typ!r}")
            if typ not in values:
                values.append(typ)
        out[provider_id.casefold()] = values
    return out


def kotlin_map(values: dict[str, list[str]]) -> str:
    rows = []
    for provider_id, types in values.items():
        items = ", ".join(json.dumps(value) for value in types)
        rows.append(
            f"        Pair<String, Set<String>>({json.dumps(provider_id)}, setOf<String>({items}))"
        )
    # NuvioTV's androidTest Kotlin compiler has failed to infer the generic T of
    # the infix `to` helper in this generated nested map. Keep the complete Pair
    # type explicit so TV and Mobile consume one deterministic request contract.
    return "mapOf<String, Set<String>>(\n" + ",\n".join(rows) + "\n    )"


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"request-contract anchor {label!r} count={count}")
    return text.replace(old, new, 1)


def augment(path: Path, client: str, slug: str, manifest: Path) -> None:
    text = path.read_text(encoding="utf-8")
    if "FIELD_NATIVE_PROVIDER_SKIPPED" in text:
        print(f"FIELD_NATIVE_REQUEST_CONTRACT already=true client={client} fixture={slug} path={path}")
        return

    f = fixture(slug)
    resolved_fixture_media_type = fixture_media_type(f)
    types = manifest_types(manifest)
    transport_types = manifest_transport_types(manifest)

    provider_list = re.search(r"(    private val providers = listOf\(\n.*?\n    \)\n)", text, flags=re.S)
    if not provider_list:
        raise SystemExit("request-contract provider list anchor missing")
    helpers = f'''\n    data class ProviderRequestRoute(val mediaType: String)\n\n    private val declaredTypesByProvider: Map<String, Set<String>> = {kotlin_map(types)}\n\n    private val transportTypesByProvider: Map<String, Set<String>> = {kotlin_map(transport_types)}\n\n    private val logicalFixtureMediaType: String = {json.dumps(resolved_fixture_media_type)}\n\n    private fun requestRoutesFor(providerId: String, fixtureMediaType: String): List<ProviderRequestRoute> {{\n        val declared: Set<String> = declaredTypesByProvider[providerId.lowercase()] ?: emptySet<String>()\n        if (logicalFixtureMediaType !in declared) return emptyList<ProviderRequestRoute>()\n        val runtimeMediaType = logicalFixtureMediaType\n        return listOf<ProviderRequestRoute>(ProviderRequestRoute(runtimeMediaType))\n    }}\n'''
    text = text[: provider_list.end()] + helpers + text[provider_list.end() :]

    if client in {"tv", "mobile"}:
        test_anchor = "    @Test\n"
        if client == "mobile":
            # composeApp device tests run under a test package, while the real
            # official debug application is produced by androidApp and overrides
            # its applicationId to com.nuviodebug.com. Android package visibility
            # may hide that separate app from getLaunchIntentForPackage(), so a
            # known exported launcher component is the authoritative fallback.
            launch_helper = '''    private fun launchClientUi() {\n        val instrumentation = InstrumentationRegistry.getInstrumentation()\n        val context = instrumentation.targetContext\n        var packageName: String = "com.nuviodebug.com"\n        var intent: android.content.Intent? = context.packageManager.getLaunchIntentForPackage(packageName)\n        if (intent == null) {\n            intent = android.content.Intent(android.content.Intent.ACTION_MAIN).apply {\n                addCategory(android.content.Intent.CATEGORY_LAUNCHER)\n                setClassName(packageName, "com.nuvio.app.MainActivity")\n            }\n        }\n        val launchIntent: android.content.Intent = intent\n        try {\n            launchIntent.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TOP)\n            context.startActivity(launchIntent)\n        } catch (error: Throwable) {\n            val instrumentationPackage: String = context.packageName\n            packageName = if (instrumentationPackage.endsWith(".test")) instrumentationPackage.removeSuffix(".test") else instrumentationPackage\n            val fallbackIntent: android.content.Intent? = context.packageManager.getLaunchIntentForPackage(packageName)\n            if (fallbackIntent == null) {\n                emit("FIELD_NATIVE_UI_LAUNCH_ERROR client=mobile package64=${b64(packageName)} reason=start_failed error64=${b64(error.message ?: error.javaClass.simpleName)}")\n                return\n            }\n            try {\n                fallbackIntent.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TOP)\n                context.startActivity(fallbackIntent)\n            } catch (fallbackError: Throwable) {\n                emit("FIELD_NATIVE_UI_LAUNCH_ERROR client=mobile package64=${b64(packageName)} reason=fallback_start_failed error64=${b64(fallbackError.message ?: fallbackError.javaClass.simpleName)}")\n                return\n            }\n        }\n        Thread.sleep(1200L)\n        emit("FIELD_NATIVE_UI_LAUNCHED client=mobile package64=${b64(packageName)}")\n    }\n\n'''
        else:
            launch_helper = '''    private fun launchClientUi() {\n        val instrumentation = InstrumentationRegistry.getInstrumentation()\n        val context = instrumentation.targetContext\n        val instrumentationPackage: String = context.packageName\n        val packageName: String = if (instrumentationPackage.endsWith(".test")) instrumentationPackage.removeSuffix(".test") else instrumentationPackage\n        val intent: android.content.Intent? = context.packageManager.getLaunchIntentForPackage(packageName)\n        if (intent == null) {\n            emit("FIELD_NATIVE_UI_LAUNCH_ERROR client=tv package64=${b64(packageName)} reason=no_launch_intent")\n            return\n        }\n        intent.addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK or android.content.Intent.FLAG_ACTIVITY_CLEAR_TOP)\n        context.startActivity(intent)\n        Thread.sleep(1200L)\n        emit("FIELD_NATIVE_UI_LAUNCHED client=tv package64=${b64(packageName)}")\n    }\n\n'''
        if client == "tv":
            # Official NuvioTV's baselineprofile NuvioUi.prepareHome() already
            # selects "Continue without account" before running a TV journey.
            # The NiakVIO instrumentation used to launch MainActivity and
            # leave the visible app on its auth/QR error screen throughout an
            # apparently provider-owned zero-result. Restore the official
            # test-only guest journey; never change production app code.
            end_of_launcher = "    }\n\n"
            if launch_helper.count(end_of_launcher) != 1:
                raise SystemExit("TV onboarding launcher contract changed")
            launch_helper = launch_helper.replace(
                end_of_launcher,
                "        prepareTvGuestSession(instrumentation)\n    }\n\n", 1,
            )
            launch_helper += '''    private fun tvGuestNode(
        device: androidx.test.uiautomator.UiDevice, label: String
    ): androidx.test.uiautomator.UiObject2? = try {
        device.findObject(androidx.test.uiautomator.By.text(label))
    } catch (_: Throwable) {
        null
    }

    private fun tvGuestHomeVisible(device: androidx.test.uiautomator.UiDevice): Boolean {
        // Official NuvioTV 491acc553 MainActivity.LegacySidebarButton
        // places contentDescription=label on a role=Tab even when the sidebar
        // is icon-only. D-pad replay #49528111043 displayed the populated
        // home, but text-only Library/Settings reported home_visible=false.
        // Require TWO independent exact nav semantics, not a generic heading.
        val homeTab = try {
            device.findObject(androidx.test.uiautomator.By.desc("Home")) != null
        } catch (_: Throwable) { false }
        val searchTab = try {
            device.findObject(androidx.test.uiautomator.By.desc("Search")) != null
        } catch (_: Throwable) { false }
        val settingsTab = try {
            device.findObject(androidx.test.uiautomator.By.desc("Settings")) != null
        } catch (_: Throwable) { false }
        val originalLabels = tvGuestNode(device, "Library") != null ||
            tvGuestNode(device, "Settings") != null
        return (homeTab && (searchTab || settingsTab)) || originalLabels
    }

    private fun tvGuestFocusOn(
        device: androidx.test.uiautomator.UiDevice, label: String
    ): Boolean {
        val target = tvGuestNode(device, label) ?: return false
        val focused = try {
            device.findObject(androidx.test.uiautomator.By.focused(true))
        } catch (_: Throwable) { null } ?: return false
        if (focused.text == label || focused.contentDescription == label) return true
        // Nuvio's Compose TV buttons focus a clickable parent, while
        // UiAutomator exposes the button text as its child.
        return try {
            val controlBounds = focused.visibleBounds
            val labelBounds = target.visibleBounds
            !controlBounds.isEmpty && !labelBounds.isEmpty &&
                controlBounds.contains(labelBounds.centerX(), labelBounds.centerY())
        } catch (_: Throwable) { false }
    }

    private fun tvGuestFocusAndSelect(
        device: androidx.test.uiautomator.UiDevice, label: String,
        requireGone: Boolean = true
    ): Boolean {
        if (tvGuestNode(device, label) == null) return false
        // Mirror official NuvioUi.focusAndSelect: real TV D-pad navigation
        // before any direct-click fallback. Direct UiObject2.click() can
        // return without activating an unfocused Compose TV button.
        repeat(14) { step ->
            if (tvGuestFocusOn(device, label)) {
                val pressed = try { device.pressDPadCenter() } catch (_: Throwable) { false }
                if (pressed) {
                    device.waitForIdle()
                    Thread.sleep(800L)
                    if (!requireGone) return true
                    val deadline = System.currentTimeMillis() + 2_500L
                    while (System.currentTimeMillis() < deadline) {
                        if (tvGuestNode(device, label) == null || tvGuestHomeVisible(device)) return true
                        Thread.sleep(200L)
                    }
                }
            }
            try {
                if (step % 2 == 0) device.pressDPadDown() else device.pressDPadRight()
                device.waitForIdle()
            } catch (_: Throwable) {}
            Thread.sleep(200L)
        }
        // Official emulator fallback: attempt one direct selection only
        // after focus navigation, but never call it successful without
        // observing the target label disappear.
        val target = tvGuestNode(device, label)
        if (target != null) {
            try { target.click() } catch (_: Throwable) {}
            Thread.sleep(1_200L)
        }
        return tvGuestNode(device, label) == null || tvGuestHomeVisible(device)
    }

    private fun prepareTvGuestSession(instrumentation: android.app.Instrumentation) {
        val device = androidx.test.uiautomator.UiDevice.getInstance(instrumentation)
        // Exact strings and D-pad selection are sourced from the official
        // NuvioTV baselineprofile.NuvioUi.prepareHome().
        val guestLabel = "Continue without account"
        var guestPrompt = false
        var guestSelected = false
        var homeVisible = false
        val startDeadline = System.currentTimeMillis() + 15_000L
        while (System.currentTimeMillis() < startDeadline) {
            if (tvGuestHomeVisible(device)) {
                homeVisible = true
                break
            }
            val guest = tvGuestNode(device, guestLabel)
            if (guest != null) {
                guestPrompt = true
                // The MeowTV 49523885822 artifact proved that click()
                // returned true while the QR screen remained visible.
                // A selected guest state now REQUIRES an observed transition.
                guestSelected = tvGuestFocusAndSelect(device, guestLabel)
                break
            }
            Thread.sleep(250L)
        }
        if (guestSelected) {
            // Complete optional official first-run selections. Do not select
            // unrelated UI labels or infer a usable session from a keypress.
            // Real TV artifacts show the post-guest "Set up add-ons" page:
            // "Continue for now" must be selected before home exists.
            for (label in listOf("Continue for now", "Essential", "Continue", "Profile 1")) {
                val deadline = System.currentTimeMillis() + 4_000L
                while (System.currentTimeMillis() < deadline) {
                    if (tvGuestHomeVisible(device)) {
                        homeVisible = true
                        break
                    }
                    val control = tvGuestNode(device, label)
                    if (control != null) {
                        tvGuestFocusAndSelect(device, label, requireGone = label != "Essential")
                        break
                    }
                    Thread.sleep(250L)
                }
                if (homeVisible) break
            }
        }
        if (!homeVisible) {
            val deadline = System.currentTimeMillis() + 5_000L
            while (System.currentTimeMillis() < deadline && !tvGuestHomeVisible(device)) {
                Thread.sleep(250L)
            }
            homeVisible = tvGuestHomeVisible(device)
        }
        val authStillVisible = tvGuestNode(device, guestLabel) != null
        val state = when {
            homeVisible -> "home_observed"
            authStillVisible -> "auth_blocked"
            else -> "unverified"
        }
        emit(
            "FIELD_NATIVE_TV_ONBOARDING client=tv state=" + state +
            " guest_prompt=" + guestPrompt +
            " guest_selected=" + guestSelected +
            " home_visible=" + homeVisible +
            " auth_still_visible=" + authStillVisible +
            " selection_mode=dpad_focus_verified" +
            " official_client=true test_only=true provider_mutation_allowed=false playback_authority=false"
        )
    }

'''
        text = replace_once(text, test_anchor, launch_helper + test_anchor, "android test")
        begin = f'        emit("FIELD_NATIVE_CORPUS_BEGIN client={client} fixture=$fixtureSlug title64=${{b64(title)}} providers=${{providers.size}}")'
        text = replace_once(text, begin, f"        launchClientUi()\n{begin}", "ui launch")

    # Legacy static-contract markers retained for audit continuity; runtime code
    # below keeps canonical selection and runtime request identity aligned:
    # listOf<String>(fixtureMediaType).filter {{ it in declared }}
    # ProviderRequestRoute(type)
    # QuickJS/JNI is not safe under parallel provider execution in the native
    # clients. The full Labs proved this with macOS SIGBUS and Windows access
    # violations inside QuickJS while several providers were in flight. Keep the
    # generated coroutine shape, but serialize providers so every JS runtime has
    # exclusive process-local execution and still retains its own hard timeout.
    loop = "        for (providerBatch in providers.chunked(6)) {\n            val providerJobs = providerBatch.map { provider ->\n                async(Dispatchers.IO) {\n                    val started = System.currentTimeMillis()"
    replacement = f'''        for (providerBatch in providers.chunked(1)) {{\n            val providerJobs = providerBatch.map {{ provider ->\n                async(Dispatchers.IO) {{\n                    val logoProbe = probeLogo(provider.logo, providers.size == 1)\n                    emit("FIELD_NATIVE_ADDON_LOGO client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} configured=${{provider.logo.isNotBlank()}} state=${{logoProbe.state}} status=${{logoProbe.status}} content_type64=${{b64(logoProbe.contentType)}} host64=${{b64(logoProbe.host)}}")\n                    val requestRoutes = requestRoutesFor(provider.id, mediaType)\n                    if (requestRoutes.isEmpty()) {{\n                        emit("FIELD_NATIVE_PROVIDER_SKIPPED client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} enabled=${{provider.enabled}} requested_type=$logicalFixtureMediaType runtime_type=$mediaType declared_types64=${{b64(declaredTypesByProvider[provider.id.lowercase()].orEmpty().sorted().joinToString(","))}} reason=unsupported_type")\n                        return@async\n                    }}\n                    for (requestRoute in requestRoutes) {{\n                        val requestMediaType = requestRoute.mediaType\n                        val routeMode = "declared"\n                        val started = System.currentTimeMillis()\n                        emit("FIELD_NATIVE_PROVIDER_BEGIN client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} enabled=${{provider.enabled}} logical_type=$logicalFixtureMediaType request_type=$requestMediaType route_mode=$routeMode declared_types64=${{b64(declaredTypesByProvider[provider.id.lowercase()].orEmpty().sorted().joinToString(","))}}")'''
    text = replace_once(text, loop, replacement, "provider loop")
    text = replace_once(text, "                    mediaType = mediaType,", "                    mediaType = requestMediaType,", "runtime media type")

    markers = [
        "FIELD_NATIVE_RESULT",
        "FIELD_NATIVE_ROW",
        "FIELD_NATIVE_TRANSPORT",
        "FIELD_NATIVE_PLAYER",
        "FIELD_NATIVE_ERROR",
        "FIELD_NATIVE_PHASE_DIAGNOSTIC",
    ]
    for marker in markers:
        needle = f"{marker} client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}}"
        if needle in text:
            text = text.replace(needle, needle + " request_type=$requestMediaType route_mode=$routeMode")

    reader_needle = "                    val reader = probeNativePlayer(row.url, row.headers,"
    if reader_needle in text:
        text = text.replace(
            reader_needle,
            f'                    emit("FIELD_NATIVE_PLAYER_BEGIN client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} request_type=$requestMediaType route_mode=$routeMode index=$index")\n' + reader_needle,
        )

    # Adaptive catalogue rotations exist to resample clean zero-stream provider
    # routes. Production-player smoke is already collected on the primary corpus.
    # Do not let one hostile/buggy media URL abort an otherwise valid adaptive
    # provider traversal (the TV evidence showed exactly this on The 100/StreamZo).
    disable_player = os.environ.get("NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES", "").strip() == "1"
    if disable_player and client in {"tv", "mobile"}:
        text, disabled_count = re.subn(
            r"rows\.take\(\d+\)\.forEachIndexed",
            "rows.take(0).forEachIndexed",
            text,
            count=1,
        )
        if disabled_count != 1:
            raise SystemExit(f"adaptive player-disable anchor count={disabled_count} client={client}")

    end_anchor = '                }\n            }\n            providerJobs.awaitAll()\n        }\n        emit("FIELD_NATIVE_CORPUS_END client=' + client
    text = replace_once(
        text,
        end_anchor,
        '                    }\n                }\n            }\n            providerJobs.awaitAll()\n        }\n        emit("FIELD_NATIVE_CORPUS_END client=' + client,
        "nested request loop close",
    )

    path.write_text(text, encoding="utf-8")
    print(
        f"FIELD_NATIVE_REQUEST_CONTRACT client={client} fixture={slug} media_type={resolved_fixture_media_type} "
        f"canonical_selection=true runtime_media_type=canonical providers={len(types)} provider_batch_size=1 "
        f"player_probes_disabled={str(disable_player).lower()} path={path}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("client", choices=("tv", "mobile", "desktop"))
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    manifest = Path(args.manifest)
    if not manifest.is_absolute():
        manifest = (ROOT / manifest).resolve()
    augment(Path(args.source).resolve(), args.client, args.fixture, manifest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
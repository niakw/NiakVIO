#!/usr/bin/env python3
"""Augment Android native-corpus tests with production Nuvio playback observation.

The generated lab never constructs a parallel Media3 player. TV launches NuvioTV's
real Player screen and reads LastPlaybackDiagnostics written by PlayerRuntimeController.
Mobile renders NuvioMobile's real PlatformPlayerSurface inside its real MainActivity,
therefore preserving production header sanitation, player settings and ExoPlayer→libmpv
fallback. Independent transport diagnostics run only after the player observation.
"""
from __future__ import annotations

import os
from typing import Iterable

ANDROID_IMPORT_ANCHOR = "import android.util.Log\n"
TEST_ANCHOR = "    @Test\n"

COMMON_IMPORTS = """import android.content.Intent
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicReference
"""

# Shared TV Hilt/repository imports are owned by augment_native_provider_loading.py.
# Keeping them out of this player-only layer prevents two independent augmenters
# from emitting the same Kotlin imports into the final native corpus source.
TV_IMPORTS = """import androidx.activity.compose.setContent
import androidx.navigation.compose.rememberNavController
import androidx.test.uiautomator.By
import androidx.test.uiautomator.UiDevice
import androidx.test.uiautomator.Until
import com.nuvio.tv.MainActivity
import com.nuvio.tv.R
import com.nuvio.tv.core.player.LastPlaybackDiagnostics
import com.nuvio.tv.data.local.PlayerSettingsDataStore
import com.nuvio.tv.ui.navigation.NuvioNavHost
import com.nuvio.tv.ui.navigation.Screen
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
"""

MOBILE_IMPORTS = """import androidx.activity.compose.setContent
import com.nuvio.app.MainActivity
import com.nuvio.app.features.player.AndroidPlaybackEngine
import com.nuvio.app.features.player.PlatformPlayerSurface
import com.nuvio.app.features.player.PlayerEngineController
import com.nuvio.app.features.player.PlayerPlaybackSnapshot
import com.nuvio.app.features.player.PlayerResizeMode
"""

PROBE_MODEL = r'''
    data class NativePlayerProbe(
        val state: String,
        val engine: String,
        val errorClass: String,
        val errorCode: String,
        val httpStatus: Int,
        val failureStage: String,
        val host: String,
        val durationSeconds: Double?,
        val exceptionChain: String = "",
        val responseHeaderNames: String = "",
        val loadBytes: Long = 0L,
        val loadDurationMs: Long = 0L,
        val mediaDataType: Int = -1,
        val trackType: Int = -1,
        val audioTrackCount: Int = -1,
        val audioTrackLanguages: String = "",
        val subtitleTrackCount: Int = -1,
        val subtitleTrackLanguages: String = "",
        val subtitleTrackLabels: String = "",
        // From the same attached official player, NOT a source/work/UX certificate.
        val media3TrackState: String = "not_observed",
        val media3AudioFormats: Int = -1,
        val media3AudioSupported: Int = -1,
        val media3AudioSelected: Int = -1,
        val media3AudioLanguages: String = "",
        val media3TextFormats: Int = -1,
        val media3TextSupported: Int = -1,
        val media3TextSelected: Int = -1,
        val media3TextLanguages: String = "",
        val videoWidth: Int = 0,
        val videoHeight: Int = 0,
        // Official LastPlaybackDiagnostics may report synthetic first-frame on
        // tunneled READY. This marker is observational, never decode proof.
        val diagnosticFirstFrameMs: Long = -1L,
        val diagnosticPlayed: Boolean = false,
        val diagnosticLateFormat: Boolean = false,
    )

    private val niakvioPlayerProbeLock = Any()

    private fun sanitizeDiag(raw: String?): String = raw.orEmpty()
        .replace(Regex("https?://\\S+", RegexOption.IGNORE_CASE), "<url>")
        .replace(Regex("(?i)(authorization|cookie|token|secret)\\s*[:=]\\s*\\S+"), "$1=<redacted>")
        .replace(Regex("\\s+"), " ")
        .take(420)
'''

TV_HELPERS = PROBE_MODEL + r'''
    @EntryPoint
    @InstallIn(SingletonComponent::class)
    interface NiakvioPlayerSettingsEntryPoint {
        fun playerSettingsDataStore(): PlayerSettingsDataStore
    }

    private data class TvAudioTrackProbe(
        val count: Int = -1,
        val languages: String = "",
    )

    private fun normalizeTvVisibleLanguage(label: String?): String? {
        val raw = label?.trim().orEmpty()
        if (raw.isBlank()) return null
        val locales = java.util.Locale.getAvailableLocales()
        val isoCodes = locales.asSequence().map { it.language.lowercase(java.util.Locale.US) }
            .filter { it.length == 2 }.distinct().toSet()
        // An unanchored match over every visible accessibility label used to
        // report "pm,at" from unrelated playback controls as audio tracks.
        // Accept tags only when the *entire* label is a recognized ISO tag.
        val direct = Regex("""(?i)^[a-z]{2,3}(?:[-_][a-z]{2})?$""")
            .matchEntire(raw)?.value?.replace('_', '-')?.lowercase(java.util.Locale.US)
        if (direct != null) {
            val code = direct.substringBefore('-')
            if (code.length == 2) return code.takeIf { it in isoCodes }
            return locales.firstOrNull { locale ->
                runCatching { locale.isO3Language.equals(code, ignoreCase = true) }
                    .getOrDefault(false)
            }?.language?.lowercase(java.util.Locale.US)?.takeIf { it in isoCodes }
        }

        // Exact, localized names may have a non-language codec qualifier:
        // "Français (stéréo)", "日本語 · AAC", "English - Stereo".
        // Reject words embedded elsewhere in a generic UI control.
        val surface = raw.substringBefore('(').substringBefore('—')
            .substringBefore(" - ").substringBefore(" · ")
            .trim().lowercase(java.util.Locale.ROOT)
        if (surface.length < 3) return null
        return isoCodes.asSequence().mapNotNull { code ->
            val locale = java.util.Locale.forLanguageTag(code)
            val names = sequenceOf(
                locale.getDisplayLanguage(java.util.Locale.getDefault()),
                locale.getDisplayLanguage(java.util.Locale.ENGLISH),
                locale.getDisplayLanguage(locale),
            ).map { it.trim().lowercase(java.util.Locale.ROOT) }
                .filter { it.length >= 3 }.distinct()
            if (names.any { it == surface }) code else null
        }.firstOrNull()
    }

    private fun findTvControlButton(
        device: UiDevice,
        label: String,
    ): androidx.test.uiautomator.UiObject2? {
        // A blind D-pad center may pause the player or activate an unrelated
        // focused control. Fallback clicks are allowed by exact label only.
        return device.wait(Until.findObject(By.desc(label)), 500L)
    }

    // The playing Compose UI may recompose between finding and clicking a
    // control. Retry one time by the SAME accessibility description only.
    private fun clickTvControlSameLabel(
        device: UiDevice,
        label: String,
        initial: androidx.test.uiautomator.UiObject2,
        observer: String,
    ) {
        try {
            initial.click()
        } catch (error: Throwable) {
            if (error.javaClass.simpleName != "StaleObjectException") throw error
            val refreshed = device.wait(Until.findObject(By.desc(label)), 600L)
                ?: throw error
            refreshed.click()
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_UI observer=${observer} state=control-click-retried proof_authority=false")
        }
    }

    private fun visibleTvLanguageNodes(
        device: UiDevice,
    ): List<Pair<String, androidx.test.uiautomator.UiObject2>> {
        return device.findObjects(By.text(java.util.regex.Pattern.compile(".+")))
            .mapNotNull { node ->
                // Compose recomposes while the UIAutomator tree is traversed.
                // One stale node is not evidence that the whole UI lacks tracks.
                val visible = runCatching { node.text }.getOrNull()
                normalizeTvVisibleLanguage(visible)?.let { language -> language to node }
            }
            .distinctBy { it.first }
    }

    // Clicking Compose Text is not proof that its parent language Card was
    // activated. Resolve only the clickable ancestor of the SAME visible
    // language node, never an arbitrary focused control or D-pad center.
    private fun tvClickableLanguageCard(
        node: androidx.test.uiautomator.UiObject2,
    ): androidx.test.uiautomator.UiObject2? {
        var current: androidx.test.uiautomator.UiObject2? = node
        repeat(5) {
            val candidate = current ?: return null
            if (runCatching { candidate.isClickable }.getOrDefault(false)) return candidate
            current = runCatching { candidate.parent }.getOrNull()
        }
        return null
    }

    // The official NuvioTV SubtitleOptionCard is a clickable Compose Card
    // with Role.RadioButton. Its nested Built-in SourceChip can appear as an
    // exact Text node or as merged accessibility text on the clickable Card.
    // Read visible UI semantics only; never infer subtitle rows from HLS.
    private fun visibleTvBuiltInSourceNodes(
        device: UiDevice,
        builtIn: String,
    ): List<androidx.test.uiautomator.UiObject2> {
        val direct = device.findObjects(By.text(builtIn))
        val label = Regex("""(?iu)(?<!\p{L})${Regex.escape(builtIn)}(?!\p{L})""")
        val merged = device.findObjects(By.clazz("android.widget.RadioButton"))
            .filter { node ->
                sequenceOf(
                    runCatching { node.text }.getOrNull(),
                    runCatching { node.contentDescription }.getOrNull(),
                ).filterNotNull().any { label.containsMatchIn(it) }
            }
        android.util.Log.i("NiakvioCorpus",
            "FIELD_NATIVE_TV_SUBTITLE_A11Y exact_rows=${direct.size.coerceAtMost(128)} merged_rows=${merged.size.coerceAtMost(128)} proof_authority=false")
        return if (merged.isNotEmpty()) merged else direct
    }

    private fun probeTvAudioTracks(
        instrumentation: android.app.Instrumentation,
        context: android.content.Context,
    ): TvAudioTrackProbe {
        var stage = "resolve-device"
        return try {
            val device = UiDevice.getInstance(instrumentation)
            // NuvioTV's official PlayerScreen handles MEDIA_AUDIO_TRACK on key UP,
            // even while the normal controls are hidden. The shortcut is safer
            // than blindly pressing D-pad center on an unknown focused button.
            stage = "open-media-key"
            val audioTitle = context.getString(R.string.audio_dialog_title)
            val audioKeySent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_MEDIA_AUDIO_TRACK)
            val shortcutTitleVisible = audioKeySent &&
                device.wait(Until.hasObject(By.text(audioTitle)), 2800L)
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_NAV observer=audio route=media_key key_sent=${audioKeySent} title_visible=${shortcutTitleVisible} proof_authority=false")
            if (!shortcutTitleVisible) {
                stage = "find-control"
                val label = context.getString(R.string.cd_audio_tracks)
                val button = findTvControlButton(device, label)
                if (button == null) {
                    android.util.Log.i("NiakvioCorpus",
                        "FIELD_NATIVE_TV_TRACK_UI observer=audio state=control_missing radio_rows=0 language_rows=0 proof_authority=false")
                    return TvAudioTrackProbe()
                }
                stage = "open-overlay"
                clickTvControlSameLabel(device, label, button, "audio")
            }
            stage = "await-overlay"
            device.wait(Until.hasObject(By.text(audioTitle)), 2000L)
            device.waitForIdle()
            device.wait(Until.hasObject(By.clazz("android.widget.RadioButton")), 1200L)
            Thread.sleep(500L)
            stage = "read-rows"
            val radioRows = device.findObjects(By.clazz("android.widget.RadioButton"))
            val semanticLanguages = radioRows.mapNotNull { track ->
                sequenceOf(track.text, track.contentDescription)
                    .mapNotNull(::normalizeTvVisibleLanguage)
                    .firstOrNull()
            }
            // Compose TV exposes Role.RadioButton inconsistently through UiAutomator.
            // The production overlay always renders the track language as Text, so
            // visible language rows are the authoritative fallback when the role
            // semantics are absent from the Android accessibility class tree.
            val visibleLanguages = visibleTvLanguageNodes(device).map { it.first }
            val languages = (semanticLanguages + visibleLanguages).distinct()
            val count = if (radioRows.isNotEmpty()) {
                maxOf(radioRows.size, languages.size)
            } else {
                languages.size
            }
            // Distinguish the official overlay's empty-track default state
            // from UiAutomator failing to observe an overlay at all.
            // Neither state may borrow track authority from the HLS master.
            stage = "observe-overlay"
            val titleVisible = device.hasObject(By.text(context.getString(R.string.audio_dialog_title)))
            val defaultVisible = device.hasObject(By.text(context.getString(R.string.audio_lang_default)))
            // A failed overlay click must not borrow unrelated TV text/radio
            // rows or navigate back out of the production player.
            val state = when {
                !titleVisible -> "overlay_unconfirmed"
                count > 0 -> "rows_observed"
                defaultVisible -> "ui_default_only"
                else -> "empty_after_click"
            }
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_UI observer=audio state=${state} title_visible=${titleVisible} default_visible=${defaultVisible} radio_rows=${radioRows.size.coerceAtMost(128)} language_rows=${languages.size.coerceAtMost(128)} proof_authority=false")
            stage = "close-overlay"
            if (titleVisible) {
                // In the official PlayerScreen, BACK dispatches an asynchronous
                // OnDismissTransientOverlay event. Pressing CAPTIONS immediately
                // afterwards may be consumed while showAudioOverlay is still
                // true. Wait for the REAL audio title to disappear before
                // probing subtitles; never synthesize track rows or UI state.
                val backSent = device.pressBack()
                // UiDevice.pressBack() returns false on real Android TV even
                // when the official PlayerScreen handles the asynchronous
                // BACK release. Observe dismissal, never infer it from the
                // key-injection boolean (#49875844548).
                var dismissed = device.wait(Until.gone(By.text(audioTitle)), 2200L)
                var escapeSent = false
                if (!dismissed && device.hasObject(By.text(audioTitle))) {
                    // Exact official PlayerScreen supports KEYCODE_ESCAPE as a
                    // second BACK route. Only send it while the real audio
                    // overlay is visible, not on a stale/unknown player screen.
                    escapeSent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_ESCAPE)
                    dismissed = device.wait(Until.gone(By.text(audioTitle)), 1800L)
                }
                device.waitForIdle()
                android.util.Log.i("NiakvioCorpus",
                    "FIELD_NATIVE_TV_TRACK_TRANSITION from=audio to=subtitle back_sent=${backSent} escape_sent=${escapeSent} audio_dismissed=${dismissed} proof_authority=false")
            }
            TvAudioTrackProbe(
                if (titleVisible) count else 0,
                if (titleVisible) languages.joinToString(",") else "",
            )
        } catch (error: Throwable) {
            val cause = when (error.javaClass.simpleName) {
                "StaleObjectException" -> "stale-ui-object"
                "UiObjectNotFoundException" -> "ui-object-missing"
                else -> "observer-error"
            }
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_UI observer=audio state=observer_exception stage=${stage} cause=${cause} radio_rows=0 language_rows=0 proof_authority=false")
            TvAudioTrackProbe()
        }
    }

    private data class TvSubtitleTrackProbe(
        val count: Int = -1,
        val languages: String = "",
        val labels: String = "",
    )

    private fun probeTvIntegratedSubtitleTracks(
        instrumentation: android.app.Instrumentation,
        context: android.content.Context,
    ): TvSubtitleTrackProbe {
        var stage = "resolve-device"
        return try {
            val device = UiDevice.getInstance(instrumentation)
            // NuvioTV's PlayerScreen handles KEYCODE_CAPTIONS independently
            // of the visibility of the bottom playback controls.
            stage = "open-media-key"
            val subtitleOverlayTitle = context.getString(R.string.subtitle_dialog_title)
            // Read only the live UI: distinguish an audio-overlay dismissal
            // race from missing subtitle controls in the official client.
            val audioOverlayStillVisible = device.hasObject(
                By.text(context.getString(R.string.audio_dialog_title))
            )
            val subtitleKeySent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_CAPTIONS)
            val shortcutTitleVisible = subtitleKeySent &&
                device.wait(Until.hasObject(By.text(subtitleOverlayTitle)), 2800L)
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_NAV observer=subtitle route=media_key key_sent=${subtitleKeySent} title_visible=${shortcutTitleVisible} audio_overlay_visible=${audioOverlayStillVisible} proof_authority=false")
            if (!shortcutTitleVisible) {
                stage = "find-control"
                val controlLabel = context.getString(R.string.cd_subtitles)
                val button = findTvControlButton(device, controlLabel)
                if (button == null) {
                    android.util.Log.i("NiakvioCorpus",
                        "FIELD_NATIVE_TV_TRACK_UI observer=subtitle state=control_missing source_rows=0 language_rows=0 proof_authority=false")
                    return TvSubtitleTrackProbe()
                }
                stage = "open-overlay"
                clickTvControlSameLabel(device, controlLabel, button, "subtitle")
            }
            stage = "await-overlay"
            // An unconfirmed shortcut/click must never authorize selection of
            // a language from unrelated UI nodes or press Back blindly.
            // The official NuvioTV SubtitleSelectionOverlay renders this title.
            if (device.wait(Until.findObject(By.text(subtitleOverlayTitle)), 1200L) == null) {
                android.util.Log.i("NiakvioCorpus",
                    "FIELD_NATIVE_TV_TRACK_UI observer=subtitle state=overlay_unconfirmed title_visible=false source_rows=0 language_rows=0 proof_authority=false")
                return TvSubtitleTrackProbe()
            }
            device.waitForIdle()
            val builtIn = context.getString(R.string.subtitle_built_in)
            Thread.sleep(500L)

            // This NuvioTV screen has TWO rails. Language labels alone do
            // not expose a source: choosing the OFF rail initially hides all
            // option cards. Clicking the Text child did not prove the actual
            // Compose LanguageCard activated in Purstream #49493273856.
            // Inspect each visibly available language (bounded to 6) through
            // its own clickable ancestor; credit a source ONLY if that same
            // language's production RadioButton reports selected afterwards.
            stage = "read-subtitle-rows"
            var internalNodes = visibleTvBuiltInSourceNodes(device, builtIn)
            var visibleLanguages = visibleTvLanguageNodes(device)
            val requestedLanguages = visibleLanguages.map { it.first }.distinct().take(6)
            var confirmedSourceRows = 0
            var selectedLanguagesWithRows = 0
            requestedLanguages.forEachIndexed { index, language ->
                stage = "select-language-card"
                var clickSucceeded = false
                var resolvedCard = false
                repeat(2) { attempt ->
                    if (clickSucceeded) return@repeat
                    val target = visibleTvLanguageNodes(device)
                        .firstOrNull { it.first == language }?.second
                    val card = target?.let(::tvClickableLanguageCard)
                    if (card != null) {
                        resolvedCard = true
                        clickSucceeded = runCatching { card.click() }.isSuccess
                    }
                    if (!clickSucceeded && attempt == 0) Thread.sleep(120L)
                }
                stage = "await-language-options"
                if (clickSucceeded) {
                    device.waitForIdle()
                    Thread.sleep(250L)
                }
                val selectedCard = visibleTvLanguageNodes(device)
                    .firstOrNull { it.first == language }?.second
                    ?.let(::tvClickableLanguageCard)
                // Compose Role.RadioButton may expose accessibility
                // "checked" rather than "selected" depending on Android TV
                // semantic merging. Both must belong to this exact clicked
                // card; neither alone supplies subtitle source/media proof.
                val cardSelected = selectedCard?.let {
                    runCatching { it.isSelected }.getOrDefault(false)
                } == true
                val cardChecked = selectedCard?.let {
                    runCatching { it.isChecked }.getOrDefault(false)
                } == true
                val languageSelected = clickSucceeded && (cardSelected || cardChecked)
                stage = "read-language-source-rows"
                // Real Purstream #49875844548 clicked both Compose language
                // Cards successfully but UiAutomator reported selected=false
                // for both. Do not equate inaccessible selection semantics
                // with absence of the right-hand Built-in source rail.
                // Inspect ONLY this official overlay after the click, and
                // retain the strict selected-card gate for credited sources.
                val sourceCandidates = if (
                    clickSucceeded && device.hasObject(By.text(subtitleOverlayTitle))
                ) {
                    device.wait(Until.hasObject(By.text(builtIn)), 900L)
                    visibleTvBuiltInSourceNodes(device, builtIn)
                } else emptyList()
                val sourceNodes = if (languageSelected) sourceCandidates else emptyList()
                // Log only bounded booleans/counts, never media text or URLs.
                android.util.Log.i("NiakvioCorpus",
                    "FIELD_NATIVE_TV_SUBTITLE_LANGUAGE_ACTIVATION index=${index} clickable=${resolvedCard} clicked=${clickSucceeded} selected=${languageSelected} card_selected=${cardSelected} card_checked=${cardChecked} candidate_source_rows=${sourceCandidates.size.coerceAtMost(128)} source_rows=${sourceNodes.size.coerceAtMost(128)} proof_authority=false")
                if (languageSelected && sourceNodes.isNotEmpty()) {
                    confirmedSourceRows += sourceNodes.size.coerceAtMost(64)
                    selectedLanguagesWithRows++
                }
            }
            stage = "observe-source-rows"
            internalNodes = emptyList()
            visibleLanguages = visibleTvLanguageNodes(device)
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_SUBTITLE_SOURCE_AGGREGATE languages_tested=${requestedLanguages.size} languages_with_sources=${selectedLanguagesWithRows} source_rows=${confirmedSourceRows.coerceAtMost(128)} proof_authority=false")
            stage = "observe-source-rows"
            val languages = visibleLanguages.map { it.first }.distinct()
            val overlayConfirmed = device.hasObject(By.text(subtitleOverlayTitle))
            val state = when {
                !overlayConfirmed -> "overlay_unconfirmed"
                confirmedSourceRows > 0 -> "source_rows_observed"
                else -> "source_rows_absent"
            }
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_UI observer=subtitle state=${state} source_rows=${confirmedSourceRows.coerceAtMost(128)} language_rows=${languages.size.coerceAtMost(128)} proof_authority=false")
            stage = "close-overlay"
            if (overlayConfirmed) device.pressBack()
            TvSubtitleTrackProbe(
                count = if (overlayConfirmed) confirmedSourceRows else -1,
                languages = if (overlayConfirmed) languages.joinToString(",") else "",
                labels = if (overlayConfirmed) languages.joinToString(" | ") else "",
            )
        } catch (error: Throwable) {
            val cause = when (error.javaClass.simpleName) {
                "StaleObjectException" -> "stale-ui-object"
                "UiObjectNotFoundException" -> "ui-object-missing"
                else -> "observer-error"
            }
            android.util.Log.i("NiakvioCorpus",
                "FIELD_NATIVE_TV_TRACK_UI observer=subtitle state=observer_exception stage=${stage} cause=${cause} source_rows=0 language_rows=0 proof_authority=false")
            TvSubtitleTrackProbe()
        }
    }

    private fun visibleTvPlayerError(
        instrumentation: android.app.Instrumentation,
    ): Pair<String, String>? {
        // DataStore can remain Pending while the production Compose player
        // already renders a typed terminal Media3 error. Observe only exact
        // public error-code enums: never read or persist URL/headers/UI text.
        val ui = UiDevice.getInstance(instrumentation)
        val allowed = listOf(
            "ERROR_CODE_PARSING_MANIFEST_MALFORMED" to "parser",
            "ERROR_CODE_PARSING_CONTAINER_MALFORMED" to "parser",
            "ERROR_CODE_IO_BAD_HTTP_STATUS" to "http_response",
            "ERROR_CODE_DECODER_INIT_FAILED" to "decoder",
        )
        for ((code, stage) in allowed) {
            val found = runCatching { ui.findObject(By.textContains(code)) }.getOrNull()
            if (found != null) return code to stage
        }
        return null
    }

    // Read-only observation of the SAME PlayerView as the official video surface.
    // No extra player, track switching or network request is permitted.
    private data class TvMedia3TrackProbe(
        val state: String,
        val audioFormats: Int = -1,
        val audioSupported: Int = -1,
        val audioSelected: Int = -1,
        val audioLanguages: String = "",
        val textFormats: Int = -1,
        val textSupported: Int = -1,
        val textSelected: Int = -1,
        val textLanguages: String = "",
    )

    private fun findTvAttachedPlayerView(root: android.view.View?): androidx.media3.ui.PlayerView? {
        if (root is androidx.media3.ui.PlayerView) return root
        if (root is android.view.ViewGroup) {
            for (index in 0 until root.childCount) {
                val found = findTvAttachedPlayerView(root.getChildAt(index))
                if (found != null) return found
            }
        }
        return null
    }

    private fun probeTvAttachedMedia3Tracks(
        instrumentation: android.app.Instrumentation,
        activity: MainActivity?,
    ): TvMedia3TrackProbe {
        if (activity == null) return TvMedia3TrackProbe("activity_missing")
        val witness = java.util.concurrent.atomic.AtomicReference(
            TvMedia3TrackProbe("view_missing")
        )
        return try {
            instrumentation.runOnMainSync {
                val view = findTvAttachedPlayerView(activity.window.decorView)
                val player = view?.player
                when {
                    view == null -> witness.set(TvMedia3TrackProbe("view_missing"))
                    player == null -> witness.set(TvMedia3TrackProbe("player_detached"))
                    !player.isCommandAvailable(androidx.media3.common.Player.COMMAND_GET_TRACKS) ->
                        witness.set(TvMedia3TrackProbe("command_unavailable"))
                    else -> {
                        val groups = player.currentTracks.groups
                        when {
                            groups.isEmpty() -> witness.set(TvMedia3TrackProbe("tracks_pending"))
                            groups.size > 32 || groups.any { it.length > 64 } ->
                                witness.set(TvMedia3TrackProbe("bounds_exceeded"))
                            else -> {
                                var audioFormats = 0
                                var audioSupported = 0
                                var audioSelected = 0
                                var textFormats = 0
                                var textSupported = 0
                                var textSelected = 0
                                val audioLanguages = java.util.TreeSet<String>()
                                val textLanguages = java.util.TreeSet<String>()
                                for (group in groups) {
                                    val audio = group.type == androidx.media3.common.C.TRACK_TYPE_AUDIO
                                    val text = group.type == androidx.media3.common.C.TRACK_TYPE_TEXT
                                    if (!audio && !text) continue
                                    for (track in 0 until group.length) {
                                        val lang = group.getTrackFormat(track).language
                                            ?.trim()?.lowercase(java.util.Locale.US)
                                            ?.replace('_', '-')?.substringBefore('-')
                                            ?.takeIf { it != "und" && Regex("^[a-z]{2,3}$").matches(it) }
                                        if (audio) {
                                            audioFormats++
                                            if (group.isTrackSupported(track)) audioSupported++
                                            if (group.isTrackSelected(track)) audioSelected++
                                            if (lang != null) audioLanguages.add(lang)
                                        } else {
                                            textFormats++
                                            if (group.isTrackSupported(track)) textSupported++
                                            if (group.isTrackSelected(track)) textSelected++
                                            if (lang != null) textLanguages.add(lang)
                                        }
                                    }
                                }
                                witness.set(TvMedia3TrackProbe(
                                    "observed", audioFormats, audioSupported, audioSelected,
                                    audioLanguages.joinToString(","), textFormats,
                                    textSupported, textSelected, textLanguages.joinToString(",")
                                ))
                            }
                        }
                    }
                }
            }
            witness.get()
        } catch (_: Throwable) {
            TvMedia3TrackProbe("observer_exception")
        }
    }

    // PixelCopy targets Media3's *real* SurfaceView rather than the window
    // compositor. UIAutomator screenshot may omit a SurfaceView layer entirely:
    // black screenshots alone cannot convict a provider or decoder.
    // The bitmap stays in the test APK's private cache / private external files;
    // a source-scoped host exporter keeps just a bounded visual diagnostic.
    @androidx.annotation.OptIn(androidx.media3.common.util.UnstableApi::class)
    private fun findTvOfficialPlayerSurface(root: android.view.View?): android.view.SurfaceView? {
        if (root == null) return null
        if (root is androidx.media3.ui.PlayerView) {
            val video = root.videoSurfaceView
            if (video is android.view.SurfaceView) return video
        }
        if (root is android.view.ViewGroup) {
            for (index in 0 until root.childCount) {
                val found = findTvOfficialPlayerSurface(root.getChildAt(index))
                if (found != null) return found
            }
        }
        return null
    }

    private fun copyTvProductionVideoSurface(
        instrumentation: android.app.Instrumentation,
        context: android.content.Context,
        activity: MainActivity?,
        fixtureSlug: String,
        frame: Int,
    ): String {
        if (activity == null || android.os.Build.VERSION.SDK_INT < 26) return "surface_unavailable"
        val ref = java.util.concurrent.atomic.AtomicReference<android.view.SurfaceView?>()
        val found = runCatching {
            instrumentation.runOnMainSync {
                ref.set(findTvOfficialPlayerSurface(activity.window.decorView))
            }
            ref.get()
        }.getOrNull() ?: return "surface_unavailable"
        if (!found.holder.surface.isValid) return "surface_unavailable"
        // This is a bounded pixel witness, not a second media player or a
        // seek. PixelCopy copies the currently displayed official video buffer.
        val bitmap = android.graphics.Bitmap.createBitmap(
            640, 360, android.graphics.Bitmap.Config.ARGB_8888
        )
        val latch = java.util.concurrent.CountDownLatch(1)
        val state = java.util.concurrent.atomic.AtomicInteger(-1)
        val destination = java.io.File(
            context.cacheDir, "niakvio-native-surface-${fixtureSlug}-${frame}.png"
        )
        try {
            android.view.PixelCopy.request(
                found, bitmap,
                { result -> state.set(result); latch.countDown() },
                android.os.Handler(android.os.Looper.getMainLooper()),
            )
            if (!latch.await(1800L, java.util.concurrent.TimeUnit.MILLISECONDS)) {
                destination.delete()
                return "pixelcopy_timeout"
            }
            if (state.get() != android.view.PixelCopy.SUCCESS) {
                destination.delete()
                return "pixelcopy_failed"
            }
            val saved = runCatching {
                destination.outputStream().use { output ->
                    bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, output)
                }
            }.getOrDefault(false)
            if (!saved || !destination.isFile || destination.length() < 96L) {
                destination.delete()
                return "png_invalid"
            }
            // Host pulls app-scoped private bytes while the official client
            // remains installed. No public image location is ever used.
            runCatching {
                val dir = context.getExternalFilesDir("niakvio-native-tests")
                if (dir != null) {
                    destination.copyTo(java.io.File(dir, destination.name), overwrite = true)
                }
            }
            return "copied"
        } catch (_: Throwable) {
            destination.delete()
            return "pixelcopy_failed"
        } finally {
            bitmap.recycle()
        }
    }

    private data class TvPlayerFrameCapture(
        val windowFrames: Int,
        val surfaceFrames: Int,
        val surfaceStatus: String,
    )

    // UIAutomator records the REAL visible TV frame while Nuvio's production
    // Player Activity is still attached. The earlier post-test capture ran
    // after activity.finish() and showed only Android TV Launcher/splash.
    // These are visual witnesses, not automatic decoded-media certification.
    private fun captureTvPlayerLiveFrames(
        instrumentation: android.app.Instrumentation,
        context: android.content.Context,
        fixtureSlug: String,
        activity: MainActivity?,
    ): TvPlayerFrameCapture {
        if (!Regex("^[a-z0-9][a-z0-9-]{0,80}$").matches(fixtureSlug))
            return TvPlayerFrameCapture(0, 0, "invalid_scope")
        val device = UiDevice.getInstance(instrumentation)
        var captured = 0
        var copiedSurface = 0
        var surfaceState = "surface_unavailable"
        for (frame in 0..1) {
            // The first PNG can catch the player splash/black preroll.
            // Observe a later *same attached activity* frame, without media
            // seek or player substitution. A second nonblack image is still
            // only a visual diagnostic until title/episode identity is proven.
            if (frame == 1) runCatching { Thread.sleep(4000L) }
            val file = java.io.File(context.cacheDir, "niakvio-native-player-${fixtureSlug}-${frame}.png")
            val result = runCatching { device.takeScreenshot(file) }.getOrDefault(false)
            if (result && file.isFile && file.length() >= 4096L) {
                captured++
                // The official TV package can reject adb run-as even though
                // UIAutomator wrote the app-private cache PNG successfully.
                // Keep a second copy ONLY in this app's private external test
                // files directory (not public Downloads or a user gallery).
                // The host exporter polls this path while Gradle is running.
                runCatching {
                    val externalDir = context.getExternalFilesDir("niakvio-native-tests")
                    if (externalDir != null) {
                        file.copyTo(java.io.File(externalDir, file.name), overwrite = true)
                    }
                }
            } else {
                runCatching { file.delete() }
            }
            val copied = copyTvProductionVideoSurface(
                instrumentation, context, activity, fixtureSlug, frame
            )
            if (copied == "copied") copiedSurface++
            surfaceState = copied
        }
        return TvPlayerFrameCapture(captured, copiedSurface, surfaceState)
    }

    private fun probeNativePlayer(
        url: String,
        headers: Map<String, String>?,
        streamType: String?,
        expectedDurationMinutes: Int,
        fixtureSlug: String,
    ): NativePlayerProbe = synchronized(niakvioPlayerProbeLock) {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val host = hostOnly(url)
        var activity: MainActivity? = null
        return try {
            val store = EntryPointAccessors.fromApplication(
                context.applicationContext,
                NiakvioPlayerSettingsEntryPoint::class.java,
            ).playerSettingsDataStore()
            val baseline = runBlocking { store.lastPlaybackDiagnostics.first().timestampMs }
            val intent = context.packageManager.getLaunchIntentForPackage(context.packageName)
                ?: return NativePlayerProbe("error", "nuvio-tv", "MainActivity", "NO_LAUNCH_INTENT", 0, "player_setup", host, null)
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
            activity = instrumentation.startActivitySync(intent) as? MainActivity
                ?: return NativePlayerProbe("error", "nuvio-tv", "MainActivity", "WRONG_ACTIVITY", 0, "player_setup", host, null)
            val route = Screen.Player.createRoute(
                streamUrl = url,
                title = "NiakVIO native reader",
                streamName = "NiakVIO native reader",
                headers = headers,
                contentType = streamType,
                autoPlayNav = true,
            )
            instrumentation.runOnMainSync {
                activity?.setContent {
                    val navController = rememberNavController()
                    NuvioNavHost(navController = navController, startDestination = route)
                }
            }
            val initialDiagnostics = runBlocking {
                withTimeout(__PLAYER_TIMEOUT_MS__L) {
                    store.lastPlaybackDiagnostics.first { row ->
                        row.timestampMs > baseline && row.result != "Pending"
                    }
                }
            }
            // A first Played event can arrive before NuvioTV publishes its
            // video format. Candidate-only wait for a later *official*
            // LastPlaybackDiagnostics update, never fabricate dimensions or
            // treat the synthetic READY first-frame hint as decoded media.
            val diagnostics = if (
                __PLAYER_FORMAT_SETTLE_MS__L > 0L &&
                initialDiagnostics.result.startsWith("Played", ignoreCase = true) &&
                initialDiagnostics.videoResolution.isNullOrBlank()
            ) {
                runBlocking {
                    kotlinx.coroutines.withTimeoutOrNull(__PLAYER_FORMAT_SETTLE_MS__L) {
                        store.lastPlaybackDiagnostics.first { row ->
                            row.timestampMs > baseline &&
                                (Regex("""(\d{2,5})x(\d{2,5})""")
                                    .containsMatchIn(row.videoResolution.orEmpty()) ||
                                 row.result.startsWith("Error", ignoreCase = true))
                        }
                    }
                } ?: initialDiagnostics
            } else initialDiagnostics
            val durationSeconds = diagnostics.durationMs.takeIf { it > 0L }?.div(1000.0)
            val dimensions = Regex("""(\d{2,5})x(\d{2,5})""")
                .find(diagnostics.videoResolution.orEmpty())
            val videoWidth = dimensions?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 0
            val videoHeight = dimensions?.groupValues?.getOrNull(2)?.toIntOrNull() ?: 0
            val expected = expectedDurationMinutes.takeIf { it > 0 }?.times(60.0)
            val shortMedia = durationSeconds != null && (
                durationSeconds < 60.0 || (expected != null && durationSeconds / expected < 0.55)
            )
            // A 100-minute timeline for a 24-minute episode is not verified
            // episode playback, even when LastPlaybackDiagnostics says Played.
            // This is a conservative identity/telemetry conflict, not proof
            // of wrong content or provider ownership without terminal media.
            val durationOverlong = durationSeconds != null && expected != null &&
                durationSeconds / expected > 1.8
            val result = when {
                shortMedia -> NativePlayerProbe("short_media", "nuvio-tv-production", "", "", 0, "duration_identity", diagnostics.host.ifBlank { host }, durationSeconds)
                durationOverlong -> NativePlayerProbe("duration_conflict", "nuvio-tv-production", "", "", 0, "duration_identity_upper", diagnostics.host.ifBlank { host }, durationSeconds)
                diagnostics.result.startsWith("Played", ignoreCase = true) || diagnostics.firstFrameMs >= 0L ->
                    NativePlayerProbe("ready", "nuvio-tv-production", "", "", 0, "none", diagnostics.host.ifBlank { host }, durationSeconds)
                diagnostics.result.startsWith("Error", ignoreCase = true) ->
                    NativePlayerProbe("error", "nuvio-tv-production", "PlayerRuntimeController", sanitizeDiag(diagnostics.result), 0, "player", diagnostics.host.ifBlank { host }, durationSeconds)
                else -> NativePlayerProbe("error", "nuvio-tv-production", "PlayerRuntimeController", sanitizeDiag(diagnostics.result), 0, "player", diagnostics.host.ifBlank { host }, durationSeconds)
            }
            if (result.state == "ready" || result.state == "short_media") {
                // Capture BEFORE audio/subtitle UI probes (which can close the
                // Player) and, crucially, before the finally/activity.finish().
                // Even two valid PNGs do not assert correct content or pixels.
                if (__PLAYER_LIVE_CAPTURE_ENABLED__ && result.state == "ready") {
                    val capture = captureTvPlayerLiveFrames(instrumentation, context, fixtureSlug, activity)
                    Log.i("NiakvioCorpus",
                        "FIELD_NATIVE_PLAYER_LIVE_CAPTURE client=tv fixture=${fixtureSlug} frames=${capture.windowFrames} during_player=true proof_authority=false")
                    Log.i("NiakvioCorpus",
                        "FIELD_NATIVE_SURFACE_FRAME_CAPTURE client=tv fixture=${fixtureSlug} frames=${capture.surfaceFrames} source=official_player_surface_pixelcopy status=${capture.surfaceStatus} during_player=true proof_authority=false publication_authority=false")
                }
                // Candidate-only still-playing hold remains independent of
                // the visual witnesses, and can never promote playback proof.
                if (__PLAYER_VISIBLE_HOLD_MS__L > 0L &&
                    result.state == "ready" && videoWidth > 0 &&
                    videoHeight > 0 &&
                    diagnostics.result.startsWith("Played", ignoreCase = true)) {
                    Log.i("NiakvioCorpus",
                        "FIELD_NATIVE_PLAYER_VISUAL_READY client=tv video_width=${videoWidth} video_height=${videoHeight} proof_authority=false")
                    runCatching { Thread.sleep(__PLAYER_VISIBLE_HOLD_MS__L) }
                }
                // Sample attached Media3 tracks BEFORE interacting with Compose menus.
                val media3Tracks = probeTvAttachedMedia3Tracks(instrumentation, activity)
                val audioTracks = probeTvAudioTracks(instrumentation, context)
                val subtitleTracks = probeTvIntegratedSubtitleTracks(instrumentation, context)
                result.copy(
                    audioTrackCount = audioTracks.count,
                    audioTrackLanguages = audioTracks.languages,
                    subtitleTrackCount = subtitleTracks.count,
                    subtitleTrackLanguages = subtitleTracks.languages,
                    subtitleTrackLabels = subtitleTracks.labels,
                    media3TrackState = media3Tracks.state,
                    media3AudioFormats = media3Tracks.audioFormats,
                    media3AudioSupported = media3Tracks.audioSupported,
                    media3AudioSelected = media3Tracks.audioSelected,
                    media3AudioLanguages = media3Tracks.audioLanguages,
                    media3TextFormats = media3Tracks.textFormats,
                    media3TextSupported = media3Tracks.textSupported,
                    media3TextSelected = media3Tracks.textSelected,
                    media3TextLanguages = media3Tracks.textLanguages,
                    videoWidth = videoWidth,
                    videoHeight = videoHeight,
                    diagnosticFirstFrameMs = diagnostics.firstFrameMs,
                    diagnosticPlayed = diagnostics.result.startsWith("Played", ignoreCase = true),
                    diagnosticLateFormat = diagnostics !== initialDiagnostics,
                )
            } else result
        } catch (error: kotlinx.coroutines.TimeoutCancellationException) {
            val visible = runCatching { visibleTvPlayerError(instrumentation) }.getOrNull()
            if (visible != null) {
                NativePlayerProbe(
                    "error", "nuvio-tv-production", "NuvioTVVisiblePlayerError",
                    visible.first, 0, visible.second, host, null,
                )
            } else {
                NativePlayerProbe("timeout", "nuvio-tv-production", error::class.qualifiedName.orEmpty(), "READER_TIMEOUT", 0, "timeout", host, null)
            }
        } catch (error: Throwable) {
            NativePlayerProbe("error", "nuvio-tv-production", error::class.qualifiedName.orEmpty(), sanitizeDiag(error.message), 0, "player_setup", host, null)
        } finally {
            runCatching { instrumentation.runOnMainSync { activity?.finish() } }
        }
    }
'''

MOBILE_HELPERS = PROBE_MODEL + r'''
    private fun probeNativePlayer(
        url: String,
        headers: Map<String, String>?,
        streamType: String?,
        expectedDurationMinutes: Int,
        forcedEngine: AndroidPlaybackEngine? = null,
    ): NativePlayerProbe = synchronized(niakvioPlayerProbeLock) {
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        val context = instrumentation.targetContext
        val host = hostOnly(url)
        val terminal = CountDownLatch(1)
        val snapshotRef = AtomicReference<PlayerPlaybackSnapshot?>(null)
        val controllerRef = AtomicReference<PlayerEngineController?>(null)
        val errorRef = AtomicReference<String?>(null)
        val terminalStateRef = AtomicReference<String?>(null)
        var activity: MainActivity? = null
        return try {
            // Resolve the installed production launcher by activity class, not by the
            // Kotlin namespace/targetContext package. Official build variants may keep
            // com.nuvio.app.MainActivity while using a different applicationId.
            val launcherQuery = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
            val launcherActivities = context.packageManager.queryIntentActivities(launcherQuery, 0)
            val ownPackage = context.packageName
            val foregroundPackage = runCatching {
                instrumentation.uiAutomation.rootInActiveWindow?.packageName?.toString()
            }.getOrNull()?.takeIf { it.isNotBlank() }
                ?: runCatching {
                    instrumentation.uiAutomation.windows.firstOrNull { it.isActive }?.root?.packageName?.toString()
                }.getOrNull()?.takeIf { it.isNotBlank() }
                ?: context.applicationInfo.packageName.removeSuffix(".test")
            val launchActivity = launcherActivities
                .firstOrNull { info -> info.activityInfo?.name == MainActivity::class.java.name }
                ?: launcherActivities
                    .firstOrNull { info -> info.activityInfo?.applicationInfo?.sourceDir == context.applicationInfo.sourceDir }
                ?: runCatching {
                    android.content.pm.ResolveInfo().apply {
                        activityInfo = context.packageManager.getActivityInfo(
                            android.content.ComponentName(ownPackage, MainActivity::class.java.name),
                            0,
                        )
                    }
                }.getOrNull()
                ?: runCatching {
                    android.content.pm.ResolveInfo().apply {
                        activityInfo = android.content.pm.ActivityInfo().apply {
                            packageName = foregroundPackage
                            name = MainActivity::class.java.name
                        }
                    }
                }.getOrNull()
                ?: return NativePlayerProbe("error", "nuvio-mobile", "MainActivity", "NO_LAUNCH_ACTIVITY", 0, "player_setup", host, null)
            val intent = Intent().setClassName(
                launchActivity.activityInfo.packageName,
                launchActivity.activityInfo.name,
            )
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK)
            activity = instrumentation.startActivitySync(intent) as? MainActivity
                ?: return NativePlayerProbe("error", "nuvio-mobile", "MainActivity", "WRONG_ACTIVITY", 0, "player_setup", host, null)
            instrumentation.runOnMainSync {
                activity?.setContent {
                    // Real NuvioMobile production player entry. Its own code performs
                    // header sanitation, settings lookup and Auto engine fallback.
                    PlatformPlayerSurface(
                        sourceUrl = url,
                        sourceHeaders = headers.orEmpty(),
                        sourceResponseHeaders = emptyMap(),
                        externalSubtitles = emptyList(),
                        streamType = streamType,
                        useYoutubeChunkedPlayback = false,
                        playWhenReady = true,
                        initialPositionMs = 0L,
                        initialPositionRequestKey = "niakvio-native-reader",
                        resizeMode = PlayerResizeMode.Fit,
                        playbackEngine = forcedEngine,
                        useNativeController = true,
                        onInitialPositionHandled = { _, _ -> },
                        onControllerReady = { controller -> controllerRef.set(controller) },
                        onSnapshot = { snapshot ->
                            snapshotRef.set(snapshot)
                            if ((snapshot.isEnded || (!snapshot.isLoading && (snapshot.isPlaying || snapshot.positionMs > 0L || (snapshot.videoWidth > 0 && snapshot.videoHeight > 0)))) &&
                                terminalStateRef.compareAndSet(null, "success")
                            ) {
                                terminal.countDown()
                            }
                        },
                        onError = { message ->
                            // Auto mode intentionally emits null while switching from
                            // ExoPlayer to libmpv; do not terminate until Nuvio itself
                            // reports a final error or a playable snapshot.
                            if (!message.isNullOrBlank() && terminalStateRef.compareAndSet(null, "error")) {
                                errorRef.set(message)
                                terminal.countDown()
                            }
                        },
                    )
                }
            }
            terminal.await(__PLAYER_TIMEOUT_MS__L, TimeUnit.MILLISECONDS)
            val terminalState = terminalStateRef.get()
            val error = errorRef.get()
            var snapshot = snapshotRef.get()
            var audioTracks = runCatching { controllerRef.get()?.getAudioTracks().orEmpty() }
                .getOrDefault(emptyList())
            var subtitleTracks = runCatching { controllerRef.get()?.getSubtitleTracks().orEmpty() }
                .getOrDefault(emptyList())
            if (terminalState == "success" && audioTracks.isEmpty()) {
                // ExoPlayer can expose video dimensions before its HLS audio
                // playlist media tracks materialize in currentTracks. Wait a
                // short bounded time; the production Libmpv fallback handles
                // engines that never expose audio groups for this source.
                for (attempt in 0 until 16) {
                    if (audioTracks.isNotEmpty()) break
                    Thread.sleep(125L)
                    snapshot = snapshotRef.get() ?: snapshot
                    audioTracks = runCatching { controllerRef.get()?.getAudioTracks().orEmpty() }
                        .getOrDefault(emptyList())
                    if (subtitleTracks.isEmpty()) {
                        subtitleTracks = runCatching { controllerRef.get()?.getSubtitleTracks().orEmpty() }
                            .getOrDefault(emptyList())
                    }
                }
            }
            val audioLanguages = audioTracks.mapNotNull { track ->
                track.language?.trim()?.takeIf { it.isNotBlank() && !it.equals("und", ignoreCase = true) }
            }.distinct().joinToString(",")
            val subtitleLanguages = subtitleTracks.mapNotNull { track ->
                track.language?.trim()?.takeIf { it.isNotBlank() && !it.equals("und", ignoreCase = true) }
            }.distinct().joinToString(",")
            val subtitleLabels = subtitleTracks.mapNotNull { track ->
                track.label.trim().takeIf { it.isNotBlank() }
            }.distinct().joinToString(" | ")
            if (terminalState == "error" && !error.isNullOrBlank()) {
                return NativePlayerProbe("error", "nuvio-mobile-production", "PlatformPlayerSurface", sanitizeDiag(error), 0, "player", host, null)
            }
            val durationSeconds = snapshot?.durationMs?.takeIf { it > 0L }?.div(1000.0)
            val expected = expectedDurationMinutes.takeIf { it > 0 }?.times(60.0)
            val shortMedia = durationSeconds != null && (
                durationSeconds < 60.0 || (expected != null && durationSeconds / expected < 0.55)
            )
            val durationOverlong = durationSeconds != null && expected != null &&
                durationSeconds / expected > 1.8
            val result = when {
                terminalState == "success" && shortMedia -> NativePlayerProbe("short_media", "nuvio-mobile-production", "", "", 0, "duration_identity", host, durationSeconds)
                terminalState == "success" && durationOverlong -> NativePlayerProbe("duration_conflict", "nuvio-mobile-production", "", "", 0, "duration_identity_upper", host, durationSeconds)
                terminalState == "success" && snapshot?.isEnded == true -> NativePlayerProbe("ended", "nuvio-mobile-production", "", "", 0, "none", host, durationSeconds)
                terminalState == "success" && snapshot != null && !snapshot.isLoading && (snapshot.isPlaying || snapshot.positionMs > 0L || (snapshot.videoWidth > 0 && snapshot.videoHeight > 0)) ->
                    NativePlayerProbe("ready", "nuvio-mobile-production", "", "", 0, "none", host, durationSeconds)
                else -> NativePlayerProbe("timeout", "nuvio-mobile-production", "PlatformPlayerSurface", "READER_TIMEOUT", 0, "timeout", host, durationSeconds)
            }
            result.copy(
                engine = controllerRef.get()?.playbackEngine?.name ?: result.engine,
                audioTrackCount = audioTracks.size,
                audioTrackLanguages = audioLanguages,
                subtitleTrackCount = subtitleTracks.size,
                subtitleTrackLanguages = subtitleLanguages,
                subtitleTrackLabels = subtitleLabels,
                videoWidth = snapshot?.videoWidth ?: 0,
                videoHeight = snapshot?.videoHeight ?: 0,
            )
        } catch (error: Throwable) {
            val chain = generateSequence(error) { it.cause }
                .take(6)
                .joinToString(" -> ") { cause ->
                    cause::class.qualifiedName.orEmpty() + ":" + sanitizeDiag(cause.message)
                }
            NativePlayerProbe(
                "error",
                "nuvio-mobile-production",
                error::class.qualifiedName.orEmpty(),
                sanitizeDiag(error.message),
                0,
                "player_setup",
                host,
                null,
                chain,
            )
        } finally {
            runCatching { instrumentation.runOnMainSync { activity?.finish() } }
        }
    }
'''

OLD_ANDROID_PROBE_BLOCK = '''                rows.firstOrNull()?.let { row ->
                    val probe = probeTransport(row.url, row.headers)
                    emit("FIELD_NATIVE_TRANSPORT client=__CLIENT__ fixture=$fixtureSlug provider64=${b64(provider.id)} state=${probe.state} kind=${probe.kind} status=${probe.status} content_type64=${b64(probe.contentType)} extm3u=${probe.extm3u} audio_track_count=${probe.audioTrackCount} audio_track_languages64=${b64(probe.audioTrackLanguages)} subtitle_track_count=${probe.subtitleTrackCount} subtitle_track_languages64=${b64(probe.subtitleTrackLanguages)} audio_variant_matrix64=${b64(probe.audioVariantMatrix)} subtitle_variant_matrix64=${b64(probe.subtitleVariantMatrix)} variant_heights64=${b64(probe.variantHeights)} variant_codecs64=${b64(probe.variantCodecs)} duration_seconds=${probe.durationSeconds ?: 0.0} host64=${b64(probe.host)} media_hint64=${b64(probe.mediaHint)}")
                }
'''


MOBILE_ENGINE_COMPARE_BLOCK = '''                    // Targeted diagnostic only: after the normal production/Auto
                    // attempt, replay the exact same row through each official Android
                    // engine. This never replaces acceptance and remains non-authoritative
                    // for short-lived/single-use URLs consumed by the first playback.
                    val exoReader = probeNativePlayer(
                        row.url, row.headers, row.type, __EXPECTED_MINUTES__,
                        AndroidPlaybackEngine.ExoPlayer,
                    )
                    val libmpvReader = probeNativePlayer(
                        row.url, row.headers, row.type, __EXPECTED_MINUTES__,
                        AndroidPlaybackEngine.Libmpv,
                    )
                    emit("FIELD_NATIVE_ENGINE_COMPARE client=mobile fixture=$fixtureSlug provider64=${b64(provider.id)} index=$index same_source=true comparison_order=post_auto exo_state=${exoReader.state} exo_engine=${exoReader.engine} exo_video_width=${exoReader.videoWidth} exo_video_height=${exoReader.videoHeight} exo_audio_track_count=${exoReader.audioTrackCount} exo_audio_track_languages64=${b64(exoReader.audioTrackLanguages)} exo_subtitle_track_count=${exoReader.subtitleTrackCount} exo_subtitle_track_languages64=${b64(exoReader.subtitleTrackLanguages)} libmpv_state=${libmpvReader.state} libmpv_engine=${libmpvReader.engine} libmpv_video_width=${libmpvReader.videoWidth} libmpv_video_height=${libmpvReader.videoHeight} libmpv_audio_track_count=${libmpvReader.audioTrackCount} libmpv_audio_track_languages64=${b64(libmpvReader.audioTrackLanguages)} libmpv_subtitle_track_count=${libmpvReader.subtitleTrackCount} libmpv_subtitle_track_languages64=${b64(libmpvReader.subtitleTrackLanguages)}")
'''

NEW_ANDROID_PROBE_BLOCK = '''                rows.take(__MAX_PROBES__).forEachIndexed { index, row ->
                    // Human UX contract: Nuvio's production player is the first
                    // consumer. A diagnostic GET before playback can consume a
                    // signed/one-shot URL and manufacture a false failure.
                    emit("FIELD_NATIVE_PLAYER_BEGIN client=__CLIENT__ fixture=$fixtureSlug provider64=${b64(provider.id)} index=$index entry=nuvio-production-player")
                    val reader = probeNativePlayer(row.url, row.headers, row.type, __EXPECTED_MINUTES__)
                    emit("FIELD_NATIVE_PLAYER client=__CLIENT__ fixture=$fixtureSlug provider64=${b64(provider.id)} index=$index state=${reader.state} engine=${reader.engine} production_surface=true advertised_quality64=${b64(row.quality)} http_status=${reader.httpStatus} failure_stage=${reader.failureStage} duration_seconds=${reader.durationSeconds ?: 0.0} video_width=${reader.videoWidth} video_height=${reader.videoHeight} diagnostic_first_frame_ms=${reader.diagnosticFirstFrameMs} diagnostic_played=${reader.diagnosticPlayed} diagnostic_late_format=${reader.diagnosticLateFormat} host64=${b64(reader.host)} error_class64=${b64(reader.errorClass)} error_code64=${b64(reader.errorCode)} exception_chain64=${b64(reader.exceptionChain)} response_header_names64=${b64(reader.responseHeaderNames)} load_bytes=${reader.loadBytes} load_duration_ms=${reader.loadDurationMs} media_data_type=${reader.mediaDataType} track_type=${reader.trackType} audio_track_count=${reader.audioTrackCount} audio_track_languages64=${b64(reader.audioTrackLanguages)} subtitle_track_count=${reader.subtitleTrackCount} subtitle_track_languages64=${b64(reader.subtitleTrackLanguages)} subtitle_track_labels64=${b64(reader.subtitleTrackLabels)}")
__ENGINE_COMPARE_BLOCK__                    val transport = probeTransport(row.url, row.headers)
                    emit("FIELD_NATIVE_TRANSPORT client=__CLIENT__ fixture=$fixtureSlug provider64=${b64(provider.id)} index=$index state=${transport.state} kind=${transport.kind} status=${transport.status} content_type64=${b64(transport.contentType)} media_signature=${transport.mediaSignature} extm3u=${transport.extm3u} hls_root_kind=${transport.rootPlaylistKind} hls_child_kind=${transport.childPlaylistKind} hls_chain_reason=${transport.hlsChainReason} audio_track_count=${transport.audioTrackCount} audio_track_languages64=${b64(transport.audioTrackLanguages)} subtitle_track_count=${transport.subtitleTrackCount} subtitle_track_languages64=${b64(transport.subtitleTrackLanguages)} audio_variant_matrix64=${b64(transport.audioVariantMatrix)} subtitle_variant_matrix64=${b64(transport.subtitleVariantMatrix)} variant_heights64=${b64(transport.variantHeights)} variant_codecs64=${b64(transport.variantCodecs)} duration_seconds=${transport.durationSeconds ?: 0.0} host64=${b64(transport.host)} media_hint64=${b64(transport.mediaHint)}")
                }
'''


def augment_android_test(
    source: str,
    *,
    client: str,
    expected_duration_minutes: int | float | None = None,
    max_player_probes: int = 1,
    compare_engines: bool = False,
) -> str:
    if client not in {"mobile", "tv"}:
        raise ValueError(f"unsupported Android client: {client}")
    max_player_probes = max(1, min(int(max_player_probes or 1), 4))
    expected = max(0, int(expected_duration_minutes or 0))
    if "FIELD_NATIVE_PLAYER " in source:
        return source
    if source.count(ANDROID_IMPORT_ANCHOR) != 1:
        raise ValueError("android import anchor missing or ambiguous")
    imports = COMMON_IMPORTS + (TV_IMPORTS if client == "tv" else MOBILE_IMPORTS)
    source = source.replace(ANDROID_IMPORT_ANCHOR, ANDROID_IMPORT_ANCHOR + imports, 1)
    helpers = (TV_HELPERS if client == "tv" else MOBILE_HELPERS).replace("__PLAYER_TIMEOUT_MS__", "25000")
    # Only an isolated SHA-attested official TV candidate pays the bounded
    # format-settlement wait; broad provider cohorts remain fast and unchanged.
    settle_ms = "4500" if (client == "tv" and os.environ.get("NIAKVIO_NATIVE_CANDIDATE_SHA256")) else "0"
    helpers = helpers.replace("__PLAYER_FORMAT_SETTLE_MS__", settle_ms)
    visible_hold_ms = "2400" if (client == "tv" and os.environ.get("NIAKVIO_NATIVE_CANDIDATE_SHA256")) else "0"
    helpers = helpers.replace("__PLAYER_VISIBLE_HOLD_MS__", visible_hold_ms)
    # Only explicit TV provider-targeting captures frames; full catalogues
    # never multiply screenshots across 600+ providers by default.
    targeted_id = str(os.environ.get("NIAKVIO_TARGET_PROVIDER") or "").strip().casefold()
    live_capture = client == "tv" and bool(targeted_id) and targeted_id not in {"all", "fixture", "declared-type"}
    helpers = helpers.replace("__PLAYER_LIVE_CAPTURE_ENABLED__", "true" if live_capture else "false")
    if source.count(TEST_ANCHOR) != 1:
        raise ValueError("test anchor missing or ambiguous")
    source = source.replace(TEST_ANCHOR, helpers + "\n" + TEST_ANCHOR, 1)
    old = OLD_ANDROID_PROBE_BLOCK.replace("__CLIENT__", client)
    if source.count(old) != 1:
        raise ValueError(f"transport probe anchor missing for {client}: count={source.count(old)}")
    engine_compare = (
        MOBILE_ENGINE_COMPARE_BLOCK.replace("__EXPECTED_MINUTES__", str(expected))
        if client == "mobile" and compare_engines
        else ""
    )
    new = (
        NEW_ANDROID_PROBE_BLOCK.replace("__CLIENT__", client)
        .replace("__MAX_PROBES__", str(max_player_probes))
        .replace("__EXPECTED_MINUTES__", str(expected))
        .replace("__ENGINE_COMPARE_BLOCK__", engine_compare)
    )
    auto_reader_line = (
        "val reader = probeNativePlayer(row.url, row.headers, row.type, "
        + str(expected) + ")"
    )
    if new.count(auto_reader_line) != 1:
        raise ValueError(f"auto mobile reader anchor missing or ambiguous for {client}")
    if client == "mobile":
        accepted_reader_block = (
            "\n"
            "                    val fallbackReader = if (reader.state == \"ready\" && reader.audioTrackCount == 0) {\n"
            "                        probeNativePlayer(row.url, row.headers, row.type, "
            + str(expected)
            + ", AndroidPlaybackEngine.Libmpv)\n"
            "                    } else null\n"
            "                    val acceptedReader = fallbackReader?.takeIf { it.state == \"ready\" && it.audioTrackCount > 0 } ?: reader"
        )
    else:
        accepted_reader_block = "\n                    val acceptedReader = reader"
    new = new.replace(auto_reader_line, auto_reader_line + accepted_reader_block, 1)
    emit_start = new.index('emit("FIELD_NATIVE_PLAYER ')
    emit_end = new.index("\n", emit_start)
    emit_line = new[emit_start:emit_end].replace("reader.", "acceptedReader.")
    new = new[:emit_start] + emit_line + new[emit_end:]
    if client == "tv":
        # Native screenshots are keyed to the exact corpus fixture. Mobile
        # keeps its separate official PlatformPlayerSurface probe unchanged.
        new = new.replace(
            "probeNativePlayer(row.url, row.headers, row.type, " + str(expected) + ")",
            "probeNativePlayer(row.url, row.headers, row.type, " + str(expected) + ", fixtureSlug)",
        )
        # Attach observations to the already-scoped official FIELD_NATIVE_PLAYER,
        # not to a standalone UI log that might be attributed to another source.
        new = new.replace(
            " subtitle_track_labels64=${b64(acceptedReader.subtitleTrackLabels)}",
            " subtitle_track_labels64=${b64(acceptedReader.subtitleTrackLabels)}"
            " media3_track_state=${acceptedReader.media3TrackState}"
            " media3_audio_formats=${acceptedReader.media3AudioFormats}"
            " media3_audio_supported=${acceptedReader.media3AudioSupported}"
            " media3_audio_selected=${acceptedReader.media3AudioSelected}"
            " media3_audio_languages64=${b64(acceptedReader.media3AudioLanguages)}"
            " media3_text_formats=${acceptedReader.media3TextFormats}"
            " media3_text_supported=${acceptedReader.media3TextSupported}"
            " media3_text_selected=${acceptedReader.media3TextSelected}"
            " media3_text_languages64=${b64(acceptedReader.media3TextLanguages)}",
        )
    return source.replace(old, new, 1)


def filter_staged_providers(providers: Iterable[dict], provider: str | None) -> list[dict]:
    rows = list(providers)
    wanted = str(provider or "").strip().casefold()
    if not wanted:
        return rows
    filtered = [row for row in rows if str(row.get("id") or "").strip().casefold() == wanted]
    if not filtered:
        available = ", ".join(str(row.get("id") or "") for row in rows[:40])
        raise ValueError(f"unknown provider {provider!r}; available sample: {available}")
    return filtered

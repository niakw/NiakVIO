#!/usr/bin/env python3
"""Fail-closed navigation contract for the generated NuvioTV track observer.

This is generated-source analysis, not a native Android/Media3 proof.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "generated_native_tv_track_observer", ROOT / "scripts/native_player_diagnostics_codegen.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
tv = mod.TV_HELPERS

def block(start: str, end: str) -> str:
    first = tv.index(start)
    last = tv.index(end, first + len(start))
    return tv[first:last]

audio = block("private fun probeTvAudioTracks(", "private data class TvSubtitleTrackProbe(")
subtitle = block("private fun probeTvIntegratedSubtitleTracks(", "private fun visibleTvPlayerError(")
click = block("private fun clickTvControlSameLabel(", "private fun visibleTvLanguageNodes(")
finder = block("private fun findTvControlButton(", "private fun clickTvControlSameLabel(")
source_rows = block("private fun visibleTvBuiltInSourceNodes(", "private fun probeTvAudioTracks(")

# NuvioTV official 7834d932 exposes Built-in SourceChip under SubtitleOptionCard
# Role.RadioButton. Require direct Text or actual merged Card semantics.
assert "By.text(builtIn)" in source_rows
assert 'By.clazz("android.widget.RadioButton")' in source_rows
assert "node.contentDescription" in source_rows
assert "Regex.escape(builtIn)" in source_rows
assert "label.containsMatchIn(it)" in source_rows
assert "return if (merged.isNotEmpty()) merged else direct" in source_rows
assert "FIELD_NATIVE_TV_SUBTITLE_A11Y exact_rows=" in source_rows
assert tv.count("visibleTvBuiltInSourceNodes(device, builtIn)") >= 2
assert "transport.subtitleTrackCount" not in source_rows
assert "media3TextSupported" not in source_rows

# NuvioTV official 7834d932 (the SHA in Purstream #49483091874) handles
# KEYCODE_MEDIA_AUDIO_TRACK and KEYCODE_CAPTIONS in PlayerScreen.onPreviewKeyEvent.
# Exercise that production path before the exact-label UI fallback.
assert "device.pressDPadCenter()" not in finder
assert "By.desc(label)" in finder
assert "device.pressKeyCode(android.view.KeyEvent.KEYCODE_MEDIA_AUDIO_TRACK)" in audio
assert "device.pressKeyCode(android.view.KeyEvent.KEYCODE_CAPTIONS)" in subtitle
assert audio.index("KEYCODE_MEDIA_AUDIO_TRACK") < audio.index("findTvControlButton(device, label)")
assert subtitle.index("KEYCODE_CAPTIONS") < subtitle.index("findTvControlButton(device, controlLabel)")
assert 'if (!shortcutTitleVisible) {' in audio
assert 'if (!shortcutTitleVisible) {' in subtitle
assert "device.wait(Until.hasObject(By.text(audioTitle)), 2000L)" in audio
assert "FIELD_NATIVE_TV_TRACK_NAV observer=audio route=media_key" in audio
assert "FIELD_NATIVE_TV_TRACK_NAV observer=subtitle route=media_key" in subtitle

# Observed real-run signature on THREE published Purstream executions:
# audio=overlay_unconfirmed, followed by subtitle=open-overlay stale-ui-object.
# Never back out of the player unless the overlay was visibly confirmed.
assert audio.count("device.pressBack()") == 1
assert "if (titleVisible) {" in audio
assert "val backSent = device.pressBack()" in audio
assert "device.wait(Until.gone(By.text(audioTitle)), 2200L)" in audio
assert "if (!dismissed && device.hasObject(By.text(audioTitle)))" in audio
assert "escapeSent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_ESCAPE)" in audio
assert "device.wait(Until.gone(By.text(audioTitle)), 1800L)" in audio
assert audio.index("val backSent = device.pressBack()") < audio.index("var dismissed = device.wait")
assert audio.index("var dismissed = device.wait") < audio.index("escapeSent = device.pressKeyCode")
# A false key-injection result MUST NOT skip checking the actual UI transition.
assert "val dismissed = backSent &&" not in audio
assert "audio_dismissed=${dismissed}" in audio
assert "device.waitForIdle()" in audio
assert "FIELD_NATIVE_TV_TRACK_TRANSITION from=audio to=subtitle" in audio
assert audio.index("val backSent = device.pressBack()") < audio.index("Until.gone(By.text(audioTitle))") < audio.index("TvAudioTrackProbe(\n                if (titleVisible)")
# Real published Purstream 49855672367: audio rows=2 were confirmed,
# CAPTIONS was sent immediately, subtitle title/control stayed missing.
# Make the causal observation explicit and non-authoritative.
assert "val audioOverlayStillVisible = device.hasObject(" in subtitle
assert "audio_overlay_visible=${audioOverlayStillVisible}" in subtitle
assert subtitle.index("audioOverlayStillVisible =") < subtitle.index("val subtitleKeySent = device.pressKeyCode(android.view.KeyEvent.KEYCODE_CAPTIONS)")
assert 'if (titleVisible) count else 0' in audio
assert 'if (titleVisible) languages.joinToString(",") else ""' in audio
assert '!titleVisible -> "overlay_unconfirmed"' in audio
assert audio.index('!titleVisible -> "overlay_unconfirmed"') < audio.index('count > 0 -> "rows_observed"')
assert 'clickTvControlSameLabel(device, label, button, "audio")' in audio

# Only the same exact control can be clicked after a stale Compose node.
assert 'error.javaClass.simpleName != "StaleObjectException"' in click
assert 'Until.findObject(By.desc(label)), 600L' in click
assert click.count('refreshed.click()') == 1
assert 'state=control-click-retried proof_authority=false' in click
assert 'clickTvControlSameLabel(device, controlLabel, button, "subtitle")' in subtitle
assert subtitle.count("device.pressBack()") == 1
assert "if (overlayConfirmed) device.pressBack()" in subtitle
assert 'val subtitleOverlayTitle = context.getString(R.string.subtitle_dialog_title)' in subtitle
assert 'Until.findObject(By.text(subtitleOverlayTitle)), 1200L' in subtitle
assert 'state=overlay_unconfirmed title_visible=false source_rows=0' in subtitle
assert subtitle.index('subtitleOverlayTitle = ') < subtitle.index('var internalNodes = ')
assert "private fun tvClickableLanguageCard(" in tv
assert "candidate.isClickable" in tv
assert "candidate.parent" in tv
assert "card.click()" in subtitle
assert "val cardSelected = selectedCard?.let {" in subtitle
assert "it.isSelected" in subtitle
assert "val cardChecked = selectedCard?.let {" in subtitle
assert "it.isChecked" in subtitle
assert "val languageSelected = clickSucceeded && (cardSelected || cardChecked)" in subtitle
assert "card_selected=${cardSelected} card_checked=${cardChecked}" in subtitle
# Only the exact clicked language's accessibility role can establish selection.
assert subtitle.index("val selectedCard = visibleTvLanguageNodes") < subtitle.index("val cardChecked =")
assert "val sourceCandidates = if (" in subtitle
assert "clickSucceeded && device.hasObject(By.text(subtitleOverlayTitle))" in subtitle
assert "device.wait(Until.hasObject(By.text(builtIn)), 900L)" in subtitle
assert "val sourceNodes = if (languageSelected) sourceCandidates else emptyList()" in subtitle
assert "candidate_source_rows=${sourceCandidates.size.coerceAtMost(128)}" in subtitle
assert subtitle.index("val sourceCandidates = if (") < subtitle.index("val sourceNodes = if (languageSelected)")
# Unselected/mismatched UI candidates remain non-authoritative.
assert "confirmedSourceRows += sourceCandidates.size" not in subtitle
assert "runCatching { it.isSelected }" in subtitle
assert "requestedLanguages = visibleLanguages.map { it.first }.distinct().take(6)" in subtitle
assert "FIELD_NATIVE_TV_SUBTITLE_LANGUAGE_ACTIVATION index=" in subtitle
assert "FIELD_NATIVE_TV_SUBTITLE_SOURCE_AGGREGATE languages_tested=" in subtitle
assert "confirmedSourceRows += sourceNodes.size.coerceAtMost(64)" in subtitle
assert "visibleLanguages.first().second.click()" not in subtitle
assert subtitle.index("if (languageSelected && sourceNodes.isNotEmpty())") < subtitle.index('state = when {')

assert 'val overlayConfirmed = device.hasObject(By.text(subtitleOverlayTitle))' in subtitle
assert '!overlayConfirmed -> "overlay_unconfirmed"' in subtitle
assert 'count = if (overlayConfirmed) confirmedSourceRows else -1' in subtitle
assert 'if (overlayConfirmed) languages.joinToString(",") else ""' in subtitle
assert "transport.audioTrackCount" not in audio
assert "transport.subtitleTrackCount" not in subtitle
assert "setTrackSelectionParameters(" not in audio + subtitle

print(
    "TV_TRACK_UI_NAVIGATION_GUARD_OK same_control_retried=true "
    "unconfirmed_overlay_back_prevented=true no_tracks_inferred=true "
    "official_client_compile_pending=true playback_certifications=0"
)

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

# Observed real-run signature on THREE published Purstream executions:
# audio=overlay_unconfirmed, followed by subtitle=open-overlay stale-ui-object.
# Never back out of the player unless the overlay was visibly confirmed.
assert audio.count("device.pressBack()") == 1
assert "if (titleVisible) device.pressBack()" in audio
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
assert 'val overlayConfirmed = device.hasObject(By.text(subtitleOverlayTitle))' in subtitle
assert '!overlayConfirmed -> "overlay_unconfirmed"' in subtitle
assert 'count = if (overlayConfirmed) internalNodes.size else -1' in subtitle
assert 'if (overlayConfirmed) languages.joinToString(",") else ""' in subtitle
assert "transport.audioTrackCount" not in audio
assert "transport.subtitleTrackCount" not in subtitle
assert "setTrackSelectionParameters(" not in audio + subtitle

print(
    "TV_TRACK_UI_NAVIGATION_GUARD_OK same_control_retried=true "
    "unconfirmed_overlay_back_prevented=true no_tracks_inferred=true "
    "official_client_compile_pending=true playback_certifications=0"
)

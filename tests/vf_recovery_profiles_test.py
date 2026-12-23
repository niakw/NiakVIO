#!/usr/bin/env python3
"""VF provider publication profiles use current Provider Lego and Core options."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "provider-overrides.json"
text = CONFIG.read_text(encoding="utf-8")
config = json.loads(text)
patches = config["provider_patches"]

RETIRED = (
    "scripts/provider_patches/nuvio_tv_target_media_v4.py",
    "scripts/provider_patches/nuvio_tv_target_media_v3.py",
    "scripts/provider_patches/vf_catalogue_recovery.py",
    "scripts/provider_patches/hls_master_audio_preserver_v1.py",
    "scripts/provider_patches/nuvio_tv_direct_media_v2.py",
    "scripts/provider_patches/nuvio_tv_playable_first_v1.py",
    "scripts/provider_patches/frenchstream_raw_tv_fallback.py",
    "scripts/provider_patches/coflix_exact_catalogue.py",
)
for path in RETIRED:
    assert path not in text, path
    assert not (ROOT / path).exists(), path


def provider_row(provider_id: str) -> dict:
    row = patches[provider_id]
    for script in row.get("provider_lego_scripts") or []:
        assert (ROOT / script).is_file(), (provider_id, script)
    assert row.get("provider_lego_scripts"), provider_id
    return row


streamzo = provider_row("streamzo")
assert streamzo["published_types"] == ["movie", "tv", "anime"]
assert "scripts/provider_patches/streamzo_runtime_v1.py" in streamzo["provider_lego_scripts"]
streamzo_core = streamzo["core_options"]
catalogue = streamzo_core["catalogue_alias_recovery"]
assert catalogue.get("authoritative") is True
assert "/{slug}" in catalogue.get("direct_paths", [])
assert "/series/{slug}" in catalogue.get("direct_paths", [])
assert streamzo_core["desktop_runtime_compat"]["normalize_missing_episodes"] is True
assert streamzo_core["hls_runtime_integrity"]["probe_all_urls"] is True
assert "fstream.top" in streamzo_core["stream_sanitizer"]["blocked_hosts"]
assert streamzo["capability"] == "mixed_embed_resolver"

coflix = provider_row("coflix")
coflix_script = "scripts/provider_patches/coflix_runtime_v1.py"
assert coflix_script in coflix["provider_lego_scripts"]
coflix_options = coflix["provider_lego_options"][coflix_script]
official_host = (urlparse(coflix["official_site"]).hostname or "").casefold()
assert urlparse(coflix_options["base"]).hostname == official_host
coflix_sanitizer = coflix["core_options"]["stream_sanitizer"]
assert {"fstream.top", "/wp-admin/", "/wp-json/"}.issubset(
    set(coflix_sanitizer.get("blocked_hosts", [])) | set(coflix_sanitizer.get("blocked_path_patterns", []))
)
assert int(coflix_sanitizer.get("max_probes") or 0) == 40
assert coflix["core_options"]["desktop_runtime_compat"]["normalize_missing_episodes"] is True
assert coflix["manifest_overrides"]["enabled"] is False
assert coflix["manifest_overrides"]["supportsExternalPlayer"] is False

frenchstream = provider_row("frenchstream")
fs_script = "scripts/provider_patches/frenchstream_runtime_v4.py"
assert frenchstream["provider_lego_scripts"] == [fs_script]
assert urlparse(frenchstream["provider_lego_options"][fs_script]["base"]).hostname == (
    urlparse(frenchstream["official_site"]).hostname
)
assert frenchstream["manifest_overrides"].get("disabledPlatforms") == []
assert frenchstream["published_types"] == ["movie", "tv", "anime"]

flemmix = provider_row("flemmix")
flemmix_script = "scripts/provider_patches/flemmix_runtime_v1.py"
assert flemmix["provider_lego_scripts"] == [flemmix_script]
assert urlparse(flemmix["provider_lego_options"][flemmix_script]["base"]).hostname == (
    urlparse(flemmix["official_site"]).hostname
)
assert "fstream.top" in flemmix["core_options"]["stream_sanitizer"]["blocked_hosts"]
assert flemmix["published_types"] == ["movie", "tv"]
assert flemmix["manifest_overrides"]["enabled"] is False

print("VF terminal recovery profile tests passed")

#!/usr/bin/env python3
"""Current provider hardening uses ProviderBase DATA, Provider Lego and Core."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
overrides = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
policy = json.loads((ROOT / "provider-type-policy.json").read_text(encoding="utf-8"))["providers"]
manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["scrapers"]
vf_manifest = json.loads((ROOT / "vf/manifest.json").read_text(encoding="utf-8"))["scrapers"]
by_id = {str(row.get("id") or "").casefold(): row for row in [*manifest, *vf_manifest]}
patches = overrides["provider_patches"]
serialized_config = json.dumps(overrides)

RETIRED = (
    "scripts/provider_patches/nuvio_tv_playable_first_v1.py",
    "scripts/provider_patches/toflix_explicit_vf_v1.py",
    "scripts/provider_patches/toflix_explicit_vf_v2.py",
    "scripts/provider_patches/toflix_official_endpoint.py",
    "scripts/provider_patches/nuvio_tv_target_media_v4.py",
    "scripts/provider_patches/vf_catalogue_recovery.py",
    "scripts/provider_patches/hls_master_audio_preserver_v1.py",
    "scripts/provider_patches/papadustream_anime_tv_v1.py",
    "scripts/provider_patches/animezey_stream_host_v1.py",
    "scripts/provider_patches/french_manga_player_capture_v1.py",
)
for path in RETIRED:
    assert not (ROOT / path).exists(), path
    assert path not in serialized_config, path

# Media identity/presentation is Core/capability safety, never a Purstream-only
# exception. Provider-specific Purstream media repair scripts are forbidden from
# the active provider chain.
purstream_scripts = [str(value) for value in patches["purstream"].get("patch_scripts", [])]
assert not [path for path in purstream_scripts if "/purstream_" in path], purstream_scripts
purstream_options = patches["purstream"].get("patch_script_options", {})
assert not [path for path in purstream_options if "/purstream_" in str(path)], purstream_options
assert patches["purstream"]["core_options"]["hls_runtime_integrity"]["inspect_master_facts"] is True

runtime_safety_source = (ROOT / "scripts/provider_patches/runtime_capability_media_safety_v4.py").read_text(
    encoding="utf-8"
)
assert "field-safety-v10-short-vod-and-correlated-player" in runtime_safety_source
assert "field-safety-v7-stream-scoped-p2p-vod-duration" not in runtime_safety_source

# Papadustream uses the shared API runtime Lego and semantic type policy.
papa = patches["papadustream"]
papa_script = "scripts/provider_patches/papadustream_api_runtime_v2.py"
assert papa["provider_lego_scripts"] == [papa_script]
assert (ROOT / papa_script).is_file()
assert papa["published_types"] == ["movie", "tv", "anime"]
assert policy["papadustream"]["supportedTypes"] == ["movie", "tv", "anime"]
assert by_id["papadustream"]["supportedTypes"] == ["movie", "tv", "anime"]

# StreamZo catalogue/identity recovery is Core-owned. Provider-local streamzo_*
# legacy patch chains are retired; the current Provider Lego stays declarative.
streamzo = patches["streamzo"]
streamzo_scripts = [str(value) for value in streamzo.get("provider_lego_scripts", [])]
assert streamzo_scripts == ["scripts/provider_patches/streamzo_runtime_v1.py"]
assert (ROOT / streamzo_scripts[0]).is_file()
assert not streamzo.get("patch_scripts")
streamzo_legacy_patch_entries = [
    path
    for key in ("patch_scripts", "patch_script_options")
    for path in streamzo.get(key, [])
    if "/streamzo_" in str(path)
]
assert not streamzo_legacy_patch_entries
streamzo_capability = overrides["provider_capabilities"]["streamzo"]
assert streamzo_capability["strategy"] == "mixed_embed_resolver"
assert streamzo_capability.get("request_type_aliases") == {"anime": "tv"}
catalogue_opts = streamzo["core_options"]["catalogue_alias_recovery"]
assert catalogue_opts.get("authoritative") is True
assert "/{slug}" in catalogue_opts.get("direct_paths", [])
assert "/series/{slug}" in catalogue_opts.get("direct_paths", [])
assert "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2" in (
    ROOT / "scripts/provider_patches/global_catalogue_alias_recovery_v2.py"
).read_text(encoding="utf-8")

# Current runtime safety provider count follows the active capability contract.
assert int(overrides["runtime_capability_media_safety"]["hls_capability_provider_count"]) > 0

print("Nuvio TV provider hardening policy tests passed")

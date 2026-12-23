#!/usr/bin/env python3
"""Regression guard: Vidzy decoding belongs to current provider/Core runtimes.

The retired target-media V4 patch that embedded hostname-keyed decoders must
not return. Published bundles keep HLS validation in the current Core layer.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = ROOT / "scripts/provider_patches/nuvio_tv_target_media_v4.py"
assert not RETIRED.exists()
overrides = (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
assert "nuvio_tv_target_media_v4.py" not in overrides

provenance = json.loads((ROOT / "PROVENANCE.json").read_text(encoding="utf-8"))
published = (ROOT / provenance["providers"]["streamzo"]["published_filename"]).read_text(
    encoding="utf-8", errors="ignore"
)
assert "NUVIO_HLS_RUNTIME_INTEGRITY_V1" in published
assert "NUVIO_TV_TARGET_MEDIA_V4" not in published
assert "NUVIO_HLS_MASTER_AUDIO_PRESERVER_V1" not in published

for folder in ("providers", "provider-bases"):
    for path in (ROOT / folder).glob("*.js"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "NUVIO_TV_TARGET_MEDIA_V4" not in text, path.name

print("Vidzy/target-media retirement and current HLS ownership test passed")

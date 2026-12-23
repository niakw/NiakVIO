#!/usr/bin/env python3
"""Playback context and HLS handoff are owned by current shared Core layers.

The historical target-media V4 patch module is retired and must not reappear
in provider configuration or published bytes.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "provider_patches"))
PATCH = ROOT / "scripts/provider_patches/nuvio_tv_target_media_v4.py"
assert not PATCH.exists()
assert "nuvio_tv_target_media_v4.py" not in (ROOT / "provider-overrides.json").read_text(encoding="utf-8")

for folder in ("providers", "provider-bases"):
    for path in (ROOT / folder).glob("*.js"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert "NUVIO_TV_TARGET_MEDIA_V4" not in text, path.name


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


enrichment = load("global_media_enrichment_v1", SCRIPTS / "provider_patches/global_media_enrichment_v1.py")
safety = load("runtime_capability_media_safety_v4", SCRIPTS / "provider_patches/runtime_capability_media_safety_v4.py")
hls = load("hls_runtime_integrity_v1", SCRIPTS / "provider_patches/hls_runtime_integrity_v1.py")

source = (
    'module.exports={getStreams:async function(){return [{'
    'name:"Fixture",title:"Fixture",url:"https://player.example/watch"}]}};\n'
)
patched = enrichment.apply(source)
patched = safety.apply(patched, context={"provider_id": "streamzo"})
patched = hls.apply(patched, options={"probe_all_urls": True}, context={"provider_id": "streamzo"})
assert "scoped-playback-context-v11-hls-proof-handoff" in patched
assert "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1" in patched
assert "NUVIO_HLS_RUNTIME_INTEGRITY_V1" in patched
assert "NUVIO_TV_TARGET_MEDIA_V4" not in patched

print("NuvioTV playback context/HLS ownership retirement test passed")

#!/usr/bin/env python3
"""Movix recovery is owned by the current ProviderBase/Lego adapter.

The retired global VF catalogue recovery module must stay absent. The current
Movix FR adapter uses fixed provider endpoints and never discovers routes at
runtime.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

RETIRED = ROOT / "scripts/provider_patches/vf_catalogue_recovery.py"
assert not RETIRED.exists()
config = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
for provider_id in ("movix", "movix-fr"):
    row = config["provider_patches"].get(provider_id) or {}
    serialized = json.dumps(row)
    assert "vf_catalogue_recovery.py" not in serialized, provider_id
    assert "nuvio_tv_target_media_v4.py" not in serialized, provider_id

movix_fr = config["provider_patches"]["movix-fr"]
adapter = "scripts/provider_patches/movix_fr_runtime_v1.py"
assert adapter in movix_fr.get("provider_lego_scripts", [])
options = movix_fr["provider_lego_options"][adapter]

spec = importlib.util.spec_from_file_location("movix_fr_runtime_v1", ROOT / adapter)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
patched = module.apply("module.exports={getStreams:async()=>[]};\n", options=options)
assert module.MARKER in patched
assert "/api/films?id=" in patched and "/api/series?id=" in patched
assert "api.movix.fun" not in patched
assert module.apply(patched, options=options) == patched

print("movix fixed adapter tests passed: retired VF recovery module absent")

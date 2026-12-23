#!/usr/bin/env python3
"""Identity hardening now lives in the shared Core catalogue recovery layer."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

RETIRED = ROOT / "scripts/provider_patches/vf_catalogue_recovery.py"
CURRENT = ROOT / "scripts/provider_patches/global_catalogue_alias_recovery_v2.py"
assert not RETIRED.exists()
assert "vf_catalogue_recovery.py" not in (ROOT / "provider-overrides.json").read_text(encoding="utf-8")

spec = importlib.util.spec_from_file_location("global_catalogue_alias_recovery_v2", CURRENT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

options = {
    "base_url": "https://catalogue.test",
    "provider_name": "Fixture",
    "types": ["movie", "tv"],
    "search_paths": ["/?s={query}"],
    "direct_paths": ["/{slug}"],
    "max_aliases": 4,
    "max_candidates": 4,
    "max_players": 4,
    "timeout_ms": 4000,
    "budget_ms": 10000,
}
patched = module.apply("async function getStreams(){return []}\n", options)
assert "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2" in patched
assert "__nuvioMediaContext" in patched
assert "tmdbMetadata" in patched
assert "api.themoviedb.org" not in patched
assert "TMDB_API_KEY" not in patched
assert module.apply(patched, options) == patched

print("VF catalogue identity hardening retirement and shared Core test passed")

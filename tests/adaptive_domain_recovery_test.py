#!/usr/bin/env python3
"""Regression guard: adaptive domain runtime patching stays retired.

Provider v3 reconstructs domains from persisted DATA and the ProviderBase
materializer. Current published bundles must never contain the historical
wrapper or execute its removed patch module.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = ROOT / "scripts" / "provider_patches" / "adaptive_domain_recovery.py"
MARKER = "NUVIO_ADAPTIVE_DOMAIN_RECOVERY_V1"

assert not RETIRED.exists(), "adaptive domain recovery patch must stay retired"
overrides = (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
assert "adaptive_domain_recovery.py" not in overrides

for folder in ("providers", "provider-bases"):
    for path in (ROOT / folder).glob("*.js"):
        assert MARKER not in path.read_text(encoding="utf-8", errors="ignore"), path.name

base_store = (ROOT / "scripts" / "provider_base_store.py").read_text(encoding="utf-8")
assert "scripts/provider_patches/adaptive_domain_recovery.py" in base_store
assert "CLEAN_RECONSTRUCTION_EXCLUDED_PATCH_SCRIPTS" in base_store

print("adaptive domain recovery retirement test passed")

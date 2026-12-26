#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PATCH = ROOT / "scripts" / "provider_patches" / "global_media_type_resolution_v1.py"

spec = importlib.util.spec_from_file_location("core_provider_budget_contract", PATCH)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

from provider_patch_blocks import decode_managed_data

BASE = '''
async function getStreams() { return []; }
module.exports = { getStreams };
'''

# Current provider contract: one 25s Core provider budget, aligned with the 25s
# provider timeout configured for the real Nuvio clients. Core must not silently
# restore the historical 60s default or the removed timer-shim inflation above
# the configured budget.
rendered = mod.apply(BASE, options={"semantic_types": ["movie", "tv", "anime"]})
data = decode_managed_data(rendered, "CORE.MEDIA_TYPE_RESOLUTION.V1")
assert data["providerTimeoutMs"] == 25_000, data
assert data["tvProviderTimeoutMs"] == 25_000, data
assert data["providerTimeoutMs"] == data["tvProviderTimeoutMs"], data
assert data["fetchSliceMs"] == 12_000, data
assert data["maxHardFailures"] == 3, data
assert data["revision"] == "tmdb-data-contract-launch-gate-v35-canonical-anime-provider-abi", data

# Explicit smaller budgets remain available to deterministic cancellation unit
# tests and controlled diagnostics; the consolidation changes the canonical
# default, not the cancellation mechanism itself.
explicit = mod.apply(
    BASE,
    options={
        "semantic_types": ["movie"],
        "provider_timeout_ms": 10_000,
        "tv_provider_timeout_ms": 10_000,
    },
)
explicit_data = decode_managed_data(explicit, "CORE.MEDIA_TYPE_RESOLUTION.V1")
assert explicit_data["providerTimeoutMs"] == 10_000, explicit_data
assert explicit_data["tvProviderTimeoutMs"] == 10_000, explicit_data

# The generated JS fallback must agree with the serialized configuration. This
# prevents a future partial edit from reintroducing a hidden 60s default, the
# old 30s authority, or timer-shim budget inflation above the configured 25s.
assert (
    "function providerBudgetMs(){return tvRuntime()?Number(c.tvProviderTimeoutMs||25000):Number(c.providerTimeoutMs||25000)}"
    in rendered
)
assert "Number(c.tvProviderTimeoutMs||60000)" not in rendered
assert "Number(c.providerTimeoutMs||60000)" not in rendered
assert "__nuvioClientPluginTimeoutMs" not in rendered
assert "||30000" not in rendered

print("Core provider execution budget contract passed")

#!/usr/bin/env python3
"""Offline contract for bounded TMDB metadata timeout and failure tracing."""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
probe = (ROOT / "scripts" / "nuvio_tv_probe_tmdb_ci.cjs").read_text(encoding="utf-8")
for needle in (
    "NIAKVIO_TMDB_METADATA_TIMEOUT_MS",
    "FIELD_TMDB_PROBE_TIMEOUT",
    "FIELD_TMDB_METADATA_FAILURE",
    "AbortSignal.timeout(effectiveTimeoutMs)",
    "fetch_failed",
    "tmdb_metadata:",
    "configured_timeout_ms",
    "failure_count",
    "last_failure",
):
    assert needle in probe, f"probe missing TMDB timeout/trace contract: {needle}"
metadata_host = re.search(r"const TMDB_METADATA_HOST = '([^']+)';", probe)
assert metadata_host and metadata_host.group(1) == "api.themoviedb.org"
assert "effectiveInit = { ...baseInit, signal: AbortSignal.timeout(effectiveTimeoutMs) }" in probe

SCRIPT = ROOT / "scripts" / "audit_provider_quick_yield.py"
spec = importlib.util.spec_from_file_location("quick_yield_tmdb_trace", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

raw = {
    "tmdb_metadata": {
        "host": "api.themoviedb.org",
        "configured_timeout_ms": 15000,
        "attempts": 3,
        "failure_count": 3,
        "last_failure": {
            "event": "fetch_failed",
            "host": "api.themoviedb.org",
            "error": "TimeoutError",
            "error_code": "UND_ERR_CONNECT_TIMEOUT",
            "status": 0,
            "timeout_ms": 15000,
            "duration_ms": 45000,
        },
    },
}
diag = mod._tmdb_metadata_diagnostic(raw)
assert diag["configuredTimeoutMs"] == 15000, diag
assert diag["attempts"] == 3 and diag["failureCount"] == 3, diag
assert diag["lastFailure"]["error"] == "TimeoutError", diag
assert diag["lastFailure"]["errorCode"] == "UND_ERR_CONNECT_TIMEOUT", diag
assert diag["lastFailure"]["timeoutMs"] == 15000, diag

fallback = mod._tmdb_metadata_diagnostic({
    "fetches": [{
        "url": "https://api.themoviedb.org/3/movie/1?api_key=<redacted>",
        "status": 0,
        "error": "TimeoutError",
        "duration_ms": 15000,
    }],
})
assert fallback["attempts"] == 1 and fallback["failureCount"] == 1, fallback
assert fallback["lastFailure"]["error"] == "TimeoutError", fallback

compact = mod._compact_sample({
    "fixture_title": "secret title",
    "status": "no_streams",
    "debug_stage": "provider_zero_before_provider_network",
    "debug_progress_stage": "none",
    "debug_tmdb_metadata": diag,
})
assert compact["debug_tmdb_metadata"]["failureCount"] == 3, compact

print("WAF TMDB metadata timeout and failure trace contract passed")

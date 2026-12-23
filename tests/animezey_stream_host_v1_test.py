#!/usr/bin/env python3
"""Regression guard: AnimeZey stream-host wrapper stays retired."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = ROOT / "scripts/provider_patches/animezey_stream_host_v1.py"
MARKER = "NUVIO_ANIMEZEY_STREAM_HOST_V1"
assert not RETIRED.exists()
overrides = (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
assert "animezey_stream_host_v1.py" not in overrides
assert MARKER not in overrides

for folder in ("providers", "provider-bases"):
    for path in (ROOT / folder).glob("*.js"):
        assert MARKER not in path.read_text(encoding="utf-8", errors="ignore"), path.name

for manifest_path in ("manifest.json", "vf/manifest.json"):
    manifest = json.loads((ROOT / manifest_path).read_text(encoding="utf-8"))
    assert "animezey" not in {
        str(row.get("id") or "").casefold()
        for row in manifest.get("scrapers") or []
        if isinstance(row, dict)
    }, manifest_path

print("AnimeZey stream host wrapper retirement test passed")

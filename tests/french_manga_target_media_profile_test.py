#!/usr/bin/env python3
"""French-Manga publication profile follows current Core + Provider Lego data."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
overrides_text = (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
config = json.loads(overrides_text)
row = config["provider_patches"]["french-manga"]
serialized = json.dumps(row)
for retired in (
    "scripts/provider_patches/french_manga_player_capture_v1.py",
    "scripts/provider_patches/nuvio_tv_target_media_v4.py",
    "scripts/provider_patches/nuvio_tv_direct_media_v2.py",
):
    assert retired not in serialized
    assert not (ROOT / retired).exists()

assert row["provider_lego_scripts"] == ["scripts/provider_patches/french_manga_dle_runtime_v1.py"]
options = row["provider_lego_options"]["scripts/provider_patches/french_manga_dle_runtime_v1.py"]
assert options["base"].rstrip("/") == row["official_site"].rstrip("/")
catalogue = row["core_options"]["catalogue_alias_recovery"]
assert "/{slug}" in catalogue.get("direct_paths", [])
assert catalogue.get("search_paths")
sanitizer = row["core_options"]["stream_sanitizer"]
assert "fstream.top" in sanitizer.get("blocked_hosts", [])
assert row["published_types"] == ["anime"]

provenance = json.loads((ROOT / "PROVENANCE.json").read_text(encoding="utf-8"))
published = (ROOT / provenance["providers"]["french-manga"]["published_filename"]).read_text(
    encoding="utf-8", errors="ignore"
)
assert "NIAKVIO_FRENCH_MANGA_SEARCH_ITEM_V2" in published
assert "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2" in published
assert "NUVIO_HLS_RUNTIME_INTEGRITY_V1" in published
assert "NUVIO_TV_TARGET_MEDIA_V4" not in published
assert "NUVIO_FRENCH_MANGA_PLAYER_CAPTURE_V1" not in published

print("French-Manga current profile test passed")

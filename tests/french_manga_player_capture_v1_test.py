#!/usr/bin/env python3
"""French-Manga current runtime profile replaces the retired capture patch."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RETIRED = ROOT / "scripts/provider_patches/french_manga_player_capture_v1.py"
RETIRED_TARGET = ROOT / "scripts/provider_patches/nuvio_tv_target_media_v4.py"
assert not RETIRED.exists()
assert not RETIRED_TARGET.exists()

config = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
row = config["provider_patches"]["french-manga"]
serialized = json.dumps(row)
assert "french_manga_player_capture_v1.py" not in serialized
assert "nuvio_tv_target_media_v4.py" not in serialized
assert "scripts/provider_patches/french_manga_dle_runtime_v1.py" in row["provider_lego_scripts"]

provenance = json.loads((ROOT / "PROVENANCE.json").read_text(encoding="utf-8"))
published = (ROOT / provenance["providers"]["french-manga"]["published_filename"]).read_text(
    encoding="utf-8", errors="ignore"
)
assert "NIAKVIO_FRENCH_MANGA_SEARCH_ITEM_V2" in published
assert "NUVIO_FRENCH_MANGA_PLAYER_CAPTURE_V1" not in published
assert "NUVIO_TV_TARGET_MEDIA_V4" not in published

print("French-Manga current DLE runtime profile test passed")

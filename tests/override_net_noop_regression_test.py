#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS / "provider_patches"))


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
row = config["provider_patches"]["french-manga"]
serialized = json.dumps(row)
for retired in (
    "scripts/provider_patches/nuvio_tv_target_media_v4.py",
    "scripts/provider_patches/french_manga_player_capture_v1.py",
    "scripts/provider_patches/nuvio_tv_direct_media_v2.py",
):
    assert retired not in serialized

adapter = "scripts/provider_patches/french_manga_dle_runtime_v1.py"
assert row["provider_lego_scripts"] == [adapter]
options = row["provider_lego_options"][adapter]
module = load("french_manga_dle_runtime_v1", ROOT / adapter)
source = "async function getStreams(){return []};\nmodule.exports={getStreams};\n"
first = module.apply(source, options=options)
assert first != source
assert module.SEARCH_ITEM_MARKER in first
assert module.MANAGED_FIX_ID in first
second = module.apply(first, options=options)
assert second == first

provenance = json.loads((ROOT / "PROVENANCE.json").read_text(encoding="utf-8"))
published = (ROOT / provenance["providers"]["french-manga"]["published_filename"]).read_text(
    encoding="utf-8", errors="ignore"
)
for marker in (
    "NIAKVIO_FRENCH_MANGA_SEARCH_ITEM_V2",
    "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2",
    "NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1",
    "NUVIO_HLS_RUNTIME_INTEGRITY_V1",
    "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1",
):
    assert marker in published, marker
for retired_marker in (
    "NUVIO_FRENCH_MANGA_PLAYER_CAPTURE_V1",
    "NUVIO_TV_TARGET_MEDIA_V4",
    "NUVIO_TV_DIRECT_MEDIA_V2",
    "NUVIO_HLS_MASTER_AUDIO_PRESERVER_V1",
):
    assert retired_marker not in published, retired_marker

print("override net-noop and French-Manga current profile regression test passed")

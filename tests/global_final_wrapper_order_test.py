#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location(
    "apply_provider_overrides_final_order",
    ROOT / "scripts" / "apply_provider_overrides.py",
)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

CATALOGUE = "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2"
MEDIA = "NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1"
SAFETY = "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1"
HLS = "NUVIO_HLS_RUNTIME_INTEGRITY_V1"


def assert_final_order(text: str, label: str) -> None:
    positions = {marker: text.find(marker) for marker in (CATALOGUE, MEDIA, SAFETY, HLS)}
    missing = [marker for marker, position in positions.items() if position < 0]
    assert not missing, f"{label}: missing final wrappers: {missing}"
    assert positions[CATALOGUE] < positions[MEDIA] < positions[HLS] < positions[SAFETY], (
        label,
        positions,
    )


# A future HTML provider must recover catalogue/player media, then validate the
# final HLS graph before facts/sanitizer/identity, while the outer runtime safety
# layer remains the last protection before branding/score/telemetry. HLS or
# safety running before media recovery is a regression because it only sees
# intermediate embed/player rows on resolver providers.
future = b"""/* BEGIN NIAKVIO_PROVIDER */
/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */
async function getStreams(){return []};module.exports={getStreams};
/* END NIAKVIO_PROVIDER */
"""
patched, _records = module.apply_overrides("kurage", future, phase="discovery")
assert_final_order(patched.decode("utf-8"), "future-html-provider")

# Reapplication must converge to the same effective order instead of toggling
# wrappers between runs.
repatched, _records2 = module.apply_overrides("kurage", patched, phase="discovery")
assert_final_order(repatched.decode("utf-8"), "future-html-provider-reapply")

# StreamZo is the positive historical sentinel: site -> player/embed -> final
# media must retain Referer/Origin/cookies for native players.  Exercise the
# exact currently published bundle through the same global reapplication path,
# rather than special-casing a fixture title in the engine.
manifest_paths = (ROOT / "manifest.json", ROOT / "vf" / "manifest.json")
streamzo = None
for manifest_path in manifest_paths:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    streamzo = next(
        (
            row
            for row in manifest.get("scrapers", [])
            if isinstance(row, dict) and str(row.get("id", "")).casefold() == "streamzo"
        ),
        None,
    )
    if streamzo:
        break
assert streamzo is not None, "published StreamZo bundle missing from manifest projections"
streamzo_path = (manifest_path.parent / str(streamzo["filename"])).resolve()
source = streamzo_path.read_bytes()
streamzo_patched, _streamzo_records = module.apply_overrides("streamzo", source, phase="discovery")
streamzo_text = streamzo_patched.decode("utf-8")
assert "captureCookies" in streamzo_text
assert "cookieHeader" in streamzo_text
assert_final_order(streamzo_text, "streamzo-published")

streamzo_repatched, _streamzo_records2 = module.apply_overrides(
    "streamzo", streamzo_patched, phase="discovery"
)
assert_final_order(streamzo_repatched.decode("utf-8"), "streamzo-published-reapply")

print("global final media wrapper order tests passed")

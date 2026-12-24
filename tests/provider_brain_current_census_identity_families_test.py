#!/usr/bin/env python3
"""Real published Census integration: identity debt reaches Brain by source lane.

No HTTP, provider JS execution, native media claim, provider mutation or
production status rewrite. The current source run is the input, not a fixture
with hand-authored "working" providers.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_provider_repair_batch_plan as brain

state = json.loads((ROOT / "automation/provider-census-status.json").read_text())
overrides = json.loads((ROOT / "provider-overrides.json").read_text())
media = state.get("mediaEvidence") or {}
rows = {
    brain.cid(row.get("provider")): row
    for row in state.get("providers") or []
    if isinstance(row, dict) and brain.cid(row.get("provider"))
}
active_fresh = {brain.cid(p) for p in media.get("mediaPositiveFreshProviders") or []}
if media.get("productionManifestFiltered") is not True:
    raise AssertionError("current Census lacks production manifest filter")
disabled = {
    brain.cid(p) for p in state.get("lifecycleDisabledQueue") or []
} | {
    p for p, row in rows.items() if row.get("status") == "DISABLED"
}
if active_fresh & disabled:
    raise AssertionError("disabled positive escaped active freshness scope")

patches = overrides.get("provider_patches") or {}
caps = overrides.get("provider_capabilities") or {}
families = brain.identity_proof_families(list(rows.values()), patches, caps, disabled, active_fresh)
actual = {
    (p, task["lane"])
    for family in families
    for task in family["tasks"]
    for p in (task["provider"],)
}
expected = {
    (p, lane)
    for p in active_fresh
    for lane in brain.fresh_source_media_lanes(rows[p])[1]
}
assert actual == expected, {"missing": sorted(expected-actual), "unexpected": sorted(actual-expected)}
assert all(
    family["automaticPublicationAllowed"] is False
    and family["officialNativeDecoderRequired"] is True
    and family["executionPolicy"] == "diagnostic-only-no-provider-mutation"
    for family in families
)
assert all(
    family["proofMode"] != "movie-title-duration-with-independent-source-title"
    or family["lane"] == "movie"
    for family in families
)
assert all(
    family["proofMode"] != "episode-source-title-and-season-episode"
    or family["lane"] in ("tv", "anime")
    for family in families
)

# End-to-end materialization of the real batch planner, not merely a helper.
with tempfile.TemporaryDirectory(prefix="niakvio-real-brain-media-cohorts-") as directory:
    output = Path(directory) / "plan.json"
    corpus = Path(directory) / "empty-sharded.json"
    corpus.write_text('{"rows":[]}\n')
    subprocess.run([
        sys.executable, str(ROOT / "scripts/build_provider_repair_batch_plan.py"),
        "--status", str(ROOT / "automation/provider-census-status.json"),
        "--overrides", str(ROOT / "provider-overrides.json"),
        "--sharded-census", str(corpus),
        "--output", str(output),
    ], cwd=ROOT, timeout=30, check=True, capture_output=True)
    planned = json.loads(output.read_text())
assert planned["sourceRunId"] == state["runId"]
assert planned["sourceTriggerSha"] == state["triggerSha"]
assert planned["identityProofProviderCount"] == len({p for p, _ in actual})
assert planned["identityProofLaneCount"] == len(actual)
assert {
    (p, task["lane"])
    for group in planned["identityProofFamilies"]
    for task in group["tasks"]
    for p in (task["provider"],)
} == actual

for p in active_fresh:
    observed, pending, missing = brain.fresh_source_media_lanes(rows[p])
    assert observed, (p, rows[p].get("latestLaneVerdicts"))
    verified = {brain.cid(x) for x in rows[p].get("currentVerifiedLanes") or []}
    if pending:
        assert set(pending).issubset(observed), (p, pending, observed)
        assert set(pending).isdisjoint(verified), (p, pending, verified)
        assert all((p, lane) in actual for lane in pending), (p, pending, actual)
    else:
        assert set(observed).issubset(verified), (p, observed, verified)
    if missing and rows[p].get("brainCheckRequired") is True and rows[p].get("status") != "CANDIDATE OK":
        scope, _ = brain.causal_scope_for_row(
            p, rows[p], "chain", "network_zero_result",
            dynamic_debt=None, brain_required=True,
            authority_rediscovery=set(), environment_owned=set())
        assert scope == "mixed-lane-learning", (p,scope)
        grouped = [
            group for group in planned["groups"]
            if p in group["providers"]
        ]
        assert len(grouped) == 1, (p,grouped)
        protected = grouped[0]["freshMediaProtection"][p]
        assert protected["protectedLanes"] == observed, (p,protected)
        assert protected["missingLanes"] == missing, (p,protected)

# This stable source-pinned run is a representative REAL multi-provider
# fixture. Newer real Census states use the generic invariant above.
if str(state["runId"]) == "48230449302":
    assert active_fresh == {
        "french-manga","kurage","movix-fr","nakios","neko-sama",
        "papadustream","purstream","zone-streaming",
    }
    assert len(actual) == 11 and len(active_fresh) == 8
    for provider, positive, missing in (
        ("nakios",["movie"],["tv"]),
        ("movix-fr",["movie"],["anime","tv"]),
        ("zone-streaming",["tv"],["anime","movie"]),
    ):
        obs, pending, absent = brain.fresh_source_media_lanes(rows[provider])
        assert (obs,absent) == (positive,missing)
        assert pending == positive
    assert {family["lane"] for family in families} == {"movie","tv","anime"}

print(
    "FIELD_BRAIN_REAL_SOURCE_MEDIA_COHORT_OK"
    f" run={state['runId']} fresh_providers={len(active_fresh)}"
    f" identity_provider_count={planned['identityProofProviderCount']}"
    f" identity_lanes={planned['identityProofLaneCount']}"
    f" identity_families={planned['identityProofFamilyCount']}"
    " repair_mutations=0 native_certifications=0"
)

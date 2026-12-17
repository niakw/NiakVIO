#!/usr/bin/env python3
"""No synthetic positive may be mistaken for a repaired real provider."""
from __future__ import annotations
import json
import tempfile
import subprocess
from pathlib import Path
import sys
sys.path.insert(0, str(Path("scripts").resolve()))
from summarize_provider_quality_probe import summarize
from select_provider_quality_diagnostic_cohort import select as select_quality_cohort
from current_provider_scope import projection_active_provider_ids

sha = "a"*40
provider = "castle"
def report(fixtures):
    return {"mode": "deep", "results": [{
        "canonical_id": provider, "sha256": "b"*64, "status": "healthy", "tests": fixtures
    }]}
original = {
    "fixture": {"category": "movie", "title": "PRIVATE TITLE", "tmdbId": "PRIVATE-ID"},
    "status": "healthy", "announced_quality_heights": [720,1080,2160],
    "returned_quality_heights": [720,2160], "verified_max_height": 720,
    "announced_variant_candidates": 6, "explored_player_requests": 4,
    "streams_returned": 2, "streams_probed": 2,
    "streams_playable": 1, "identity_verified_streams": 0,
    "network_observations": [{"url": "https://secret.invalid/PRIVATE?token=secret"}],
}
value = summarize(report([original]), provider=provider, sha=sha)
assert value["observedQualityGap"] is False
assert value["fixtures"][0]["declared4kButUnverified"] is True
assert value["identityVerified4k"] is False
assert value["fixtures"][0]["fanoutCandidateLoss"] is True
assert "PRIVATE" not in json.dumps(value)
assert "https://" not in json.dumps(value)
# Aggregate-only reports cannot prove a same-stream identity/quality intersection.
legacy = {**original, "verified_max_height": 2160, "streams_playable": 2,
          "identity_verified_streams": 1}
assert summarize(report([legacy]), provider=provider, sha=sha)["identityVerified4k"] is False
mixed = {**legacy, "identity_matched_verified_max_height": 720}
assert summarize(report([mixed]), provider=provider, sha=sha)["identityVerified1080Plus"] is False
good = {**legacy, "identity_matched_verified_max_height": 2160}
out = summarize(report([good]), provider=provider, sha=sha)
assert out["identityVerified4k"] is True
assert out["identityDecoded4k"] is False
for patch, expected in (
    ({"media_decode_requested": True, "identity_matched_decoded_verified_max_height": 2160}, True),
    ({"media_decode_requested": False, "identity_matched_decoded_verified_max_height": 2160}, False),
    ({"media_decode_requested": True, "identity_matched_decoded_verified_max_height": 720}, False),
    ({"media_decode_requested": True, "identity_matched_decoded_verified_max_height": 4320}, False),
    ({"identity_matched_verified_max_height": 4320}, False),
    ({"identity_verified_streams": 0}, False),
):
    candidate = summarize(report([{**good, **patch}]), provider=provider, sha=sha)
    assert candidate["identityDecoded4k"] is expected, patch

# Execute the actual production aggregation on isolated data (no network).
source = Path("scripts/health_check.mjs").read_text(encoding="utf-8")
helper = "function summarizeIdentityMatchedQuality(" + source.split("function summarizeIdentityMatchedQuality(", 1)[1].split("\nfunction statusFrom(", 1)[0]
subprocess.run(["node", "-e", helper + """
const assert = require('node:assert/strict');
const hd = {content_identity_status:'match',payload_verified:true,verifiedHeights:[720]};
const uhd = {content_identity_status:'unknown',payload_verified:true,verifiedHeights:[2160],media_decode:{outcome:'decoded',framesDecoded:1}};
const d = {outcome:'decoded',framesDecoded:1};
assert.deepEqual(summarizeIdentityMatchedQuality([hd,uhd]), {identity_matched_verified_max_height:720,identity_matched_decoded_verified_max_height:null});
assert.deepEqual(summarizeIdentityMatchedQuality([{...hd,verifiedHeights:[2160],media_decode:d}]), {identity_matched_verified_max_height:2160,identity_matched_decoded_verified_max_height:2160});
assert.equal(summarizeIdentityMatchedQuality([{...hd,payload_verified:false,media_decode:d}]).identity_matched_verified_max_height,null);
assert.equal(summarizeIdentityMatchedQuality([{...hd,media_decode:{outcome:'decoded',framesDecoded:0}}]).identity_matched_decoded_verified_max_height,null);
assert.equal(summarizeIdentityMatchedQuality([{...uhd,content_identity_status:'contradiction'}]).identity_matched_verified_max_height,null);
assert.equal(summarizeIdentityMatchedQuality([{...hd,verifiedHeights:[],reportedHeights:[2160],media_decode:d}]).identity_matched_verified_max_height,null);
console.log('IDENTITY_QUALITY_JOIN_OK');
"""], check=True)

assert out["publicationAuthority"] is False and out["mutationsAllowed"] is False
no_return = {**original, "streams_returned": 0, "returned_quality_heights": [],
             "verified_max_height": 0, "streams_playable": 0}
gap = summarize(report([no_return]), provider=provider, sha=sha)
assert gap["observedQualityGap"] is True
assert gap["identityVerified4k"] is False
for bad in (
    ({**report([original]), "mode": "availability"}, "Deep"),
    (report([]), "Deep fixture"),
    (report([{**original, "fixture": {"category": "series"}}]), "category"),
):
    try: summarize(bad[0], provider=provider, sha=sha)
    except ValueError as e: assert bad[1] in str(e), e
    else: raise AssertionError("bad proof accepted")
try: summarize(report([original]), provider="other", sha=sha)
except ValueError as e: assert "provider identity" in str(e)
else: raise AssertionError("cross-provider evidence accepted")

wf = Path(".github/workflows/provider-quality-deep-diagnostic.yml").read_text(encoding="utf-8")
for token in (
    "TMDB_API_KEY: ${{ secrets.TMDB_API_KEY }}",
    "TMDB_ACCESS_TOKEN: ${{ secrets.TMDB_ACCESS_TOKEN }}",
    "max_streams_to_probe",
    "probe_streams_adaptively",
    "probe_all_selected_quality_variants",
    "inspect_quality",
    "NUVIO_HEALTH_PROVIDER_FILTER",
    "node scripts/health_check.mjs --deep",
    "summarize_provider_quality_probe.py",
    "tests/provider_quality_deep_probe_test.py",
    "scripts/select_provider_quality_diagnostic_cohort.py",
    "scripts/current_provider_scope.py",
    "provider_catalog.json",
    "vf/manifest.json",
    "Derive active runtime-family representatives",
    "python scripts/stage_published.py --projection-union",
    "fromJSON(needs.prepare.outputs.matrix)",
    "contents: read",
):
    assert token in wf, token
assert "contents: write" not in wf
assert "git push" not in wf
assert "NIAKVIO_ALLOW_PAID_API" not in wf
for stale in (
    "provider: hindmoviez",
    "provider: 4khdhub",
    "provider: uhdmovies",
    "provider: allanime",
    "provider: moviesmod",
):
    assert stale not in wf, f"quality workflow regained frozen provider matrix: {stale}"

cohort = select_quality_cohort(max_providers=8)
active = projection_active_provider_ids()
assert 1 <= len(cohort) <= 8, cohort
assert {row["provider"] for row in cohort} <= active, cohort
assert len({row["provider"] for row in cohort}) == len(cohort), cohort
assert len({row["family"] for row in cohort}) == len(cohort), cohort
assert {"movie", "tv", "anime"} <= {
    media_type
    for row in cohort
    for media_type in row.get("types") or []
}, cohort
upload = wf.split("      - name: Upload sanitized quality-only proof",1)[1]
assert "quality-summary.json" in upload
assert "health-results.json" not in upload
print("PROVIDER_QUALITY_DEEP_TEST_OK evidence-only dynamic-active-runtime-family-cohort")

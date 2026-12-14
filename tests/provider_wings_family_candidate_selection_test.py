#!/usr/bin/env python3
"""Wings Lego candidate must be selected by pinned source evidence, never by URL only."""
from __future__ import annotations
import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from select_proven_wings_family_candidate_v1 import apply_candidate  # noqa: E402

API = "https://api.speedracelight.com"
FINGERPRINT = "a" * 64
LEGO = "scripts/provider_patches/videasy_runtime_v1.py"


def evidence(lane: str, **kwargs: object) -> dict:
    row = {
        "route": "/seed?mediaId={id}",
        "origin": API,
        "role": "detail",
        "method": "GET",
        "semanticType": lane,
        "requestSpecReusable": True,
        "providerValueCorrelation": True,
        "proofModelVersion": 5,
        "status": 200,
        "taskStreamCount": 6,
        "taskRawStreamCount": 6,
        "source": {"kind": "upstream", "sha256": FINGERPRINT},
    }
    row.update(kwargs)
    return row


def trial(rows: list[dict], *, site: str = "https://www.vidking.net") -> tuple[bool, list, dict]:
    overrides = {"provider_patches": {"videasy": {"official_site": site}}}
    merged = {"providers": [{"providerId": "videasy", "routeData": rows}]}
    changed, selected = apply_candidate(overrides, merged, {"videasy"})
    return changed, selected, overrides


positives = [evidence("movie"), evidence("tv")]
changed, selected, updated = trial(positives)
assert changed and len(selected) == 1, (changed, selected)
assert updated["provider_patches"]["videasy"]["provider_lego_scripts"] == [LEGO], updated
assert updated["provider_patches"]["videasy"]["identity_input"]["requires_tmdb_before_run"] is True
assert selected[0]["proofLanes"] == ["movie", "tv"] and selected[0]["nativePlaybackCertified"] is False
changed_second, selected_second = apply_candidate(
    updated, {"providers": [{"providerId": "videasy", "routeData": positives}]}, {"videasy"}
)
assert not changed_second and len(selected_second) == 1
for bad in (
    [evidence("movie")],
    [evidence("movie"), evidence("tv", taskStreamCount=0)],
    [evidence("movie"), evidence("tv", providerValueCorrelation=False)],
    [evidence("movie"), evidence("tv", status=403)],
    [evidence("movie"), evidence("tv", source={"kind": "upstream", "sha256": "bad"})],
    [evidence("movie"), evidence("tv", origin="https://attacker.invalid")],
    [evidence("movie"), evidence("tv", route="/seed?mediaId=fixture-literal")],
):
    changed, selected, _ = trial(bad)
    assert not changed and not selected, bad
changed, selected, _ = trial(positives, site="https://not-vidking.invalid")
assert not changed and not selected
print("Wings candidate family selector: source-pinned positive movie+tv, 8 fail-closed negatives, idempotent, no publication")

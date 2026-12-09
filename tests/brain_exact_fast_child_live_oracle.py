#!/usr/bin/env python3
"""Read-only real-source oracle: Fast exploratory child SHA must reproduce.

These two reference SHA256 were obtained from the independently archived
Fast Repair run #48306329055, not from requested fixture text or an override.
No network call, provider production edit, native playback or acceptance.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from restore_fast_player_frontier import restore_exact_fast_player_parent

RUN_ID = "48306329055"
SOURCE_CENSUS_SHA = "c1bcc41892d004e5105df4597cbac36a59eb0dcd"
PROVENANCE = {
    "corsflix": {
        "parent": "77c7dcfd039c1340d739461c7270e506b3da610000ded7ad9b0caf859d900afd",
        "child": "378048e974008d066c5f0afaa408a276549165e4149e4415e43819362226f63d",
    },
    "primewire": {
        "parent": "d7b51a82ac08ee41561f36f6fa49205e2e4b21be93a41d2353d321ad610cb333",
        "child": "f91a0e155ff273c831b7e7808eb40b0567c60ac0efcff9ac70f1d061deeb0efc",
    },
}

MANIFESTS = ["manifest.json", "vf/manifest.json",
             "no-anime/manifest.json", "vf-no-anime/manifest.json"]

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

before = {path: sha(ROOT/path) for path in MANIFESTS}
failures = []
with tempfile.TemporaryDirectory(prefix="niakvio-fast-child-") as td:
    root = Path(td)
    targets = root / "targets.json"
    targets.write_text(json.dumps({"targets": [{"id": name} for name in PROVENANCE]}))
    stage = root / "stage"
    subprocess.run([sys.executable, str(ROOT/"scripts/stage_published.py"),
                    "--stage", str(stage), "--include-file", str(targets)],
                   cwd=ROOT, timeout=120, check=True, capture_output=True, text=True)
    registry = stage / "candidates.json"
    before_rows = json.loads(registry.read_text())["candidates"]
    ids = {x["canonical_id"] for x in before_rows}
    assert ids == set(PROVENANCE), (ids, set(PROVENANCE))
    for provider, ref in PROVENANCE.items():
        # A previous Fast run generated these bytes only in an exploration
        # sandbox. Any reconstitution must be deterministic and content-pinned.
        hint = {
            "owner": "LEARN",
            "status": "pending",
            "reason": "brain-strategy-exhausted",
            "sourceLane": "FAST_REPAIR",
            "publicationAllowed": False,
            "preferredProfile": "external_player_script_request_bootstrap_v1",
            "preferredFailureClass": "media_extraction_gap",
            "preferredReason": "player_html_has_unfetched_same_origin_script_resources",
            "preferredSourceProfile": "adaptive_runtime_recovery",
            "sourceProviderArtifactSha256": ref["parent"],
            "preferredSourceParentSha256": ref["parent"],
            "preferredSourceChildSha256": ref["child"],
            "preferredSourceChildRound": 1,
            "preferredSourceFailureClass": "chain_terminal_gap",
            "preferredSourceExperimentVariant": 0,
            "preferredSourceExperimentGeneration": 1,
            "preferredSourceTargetCategories": [],
            "sourceCensusRunId": "48302842102",
            "sourceCensusSha": SOURCE_CENSUS_SHA,
            "lastRepairRunId": RUN_ID,
        }
        got = restore_exact_fast_player_parent(stage, registry, provider, hint)
        if got["status"] != "restored_sandbox_only":
            failures.append((provider, got["reason"]))
        # An absent byte-perfect generation cannot be called successful.
        print("FIELD_BRAIN_FAST_REAL_CHILD "
              f"provider={provider} source_run={RUN_ID} "
              f"parent_match={ref['parent'] == next((row['sha256'] for row in before_rows if row['canonical_id']==provider),None)} "
              f"child_exact={got['status']=='restored_sandbox_only'} "
              f"observed_child_sha={str(got.get('observedChildSha256') or '')[:12] or 'none'} "
              f"child_sha_matches={str(got.get('generatedShaMatchesExpected', 'unobserved')).lower()} "
              f"parent_provenance={str(got.get('parentProvenanceMatches', 'unobserved')).lower()} "
              f"profile_provenance={str(got.get('profileProvenanceMatches', 'unobserved')).lower()} "
              f"round_provenance={str(got.get('roundProvenanceMatches', 'unobserved')).lower()} "
              f"reason={got['reason']} publication=false native_playback=false", flush=True)
        assert not got.get("publicationAuthority")
        # A nonpublishable generated child must not rewrite either source
        # bundle in the published baseline copied for the oracle.
        for row in before_rows:
            assert sha(stage / row["local_path"]) == row["sha256"], row["canonical_id"]
    for path in MANIFESTS:
        assert sha(ROOT/path) == before[path], path
if failures:
    raise SystemExit("real source-pinned Fast child cannot be reproduced: " + repr(failures))
print("FIELD_BRAIN_FAST_REAL_CHILD_ORACLE verdict=sha_identical_children publication=false native_playback=false")

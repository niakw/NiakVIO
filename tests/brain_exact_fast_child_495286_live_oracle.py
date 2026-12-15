#!/usr/bin/env python3
"""Real Fast #49528654370 -> Learning source-pinned child reconstruction oracle.

Checks committed bytes and archived source context, never playback or publication.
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

REPAIR_RUN = "49528654370"
SOURCE_FAST_SHA = "663ff44ac3d85ec79e06662d368f4d0a1dd3cb24"
CENSUS_RUN = "49526363132-post-repair-candidate"
CENSUS_SHA = "67ad673cd19e67354ae96f22c266050423e0da92"
PARENTS = {
    "corsflix": (
        "a1f851c80239ac3afe6c2b2460cf417dbd6ba99f83a15b29449e09e5d5bd2e01",
        "04445ecfc6c8a98becd8a3b428ea57d98288f05158baebc5c07bf5f8e416fc2d",
    ),
    "primewire": (
        "8e7dd5d5689d6b0f91afd98d4f9c4ba63e421b273fe127b25e61a45e5a06a44e",
        "fbb82e61a0fe7e43ee8b3e6a1148f7108888184042dbe3edaeaaf9642a67a883",
    ),
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

handoffs = json.loads((ROOT / "automation/provider-repair-learn-handoff-v1.json")
                      .read_text(encoding="utf-8"))["providers"]
manifests = {
    path: sha(ROOT / path)
    for path in ("manifest.json", "vf/manifest.json",
                 "no-anime/manifest.json", "vf-no-anime/manifest.json")
}
with tempfile.TemporaryDirectory(prefix="brain-fast-20261215-") as directory:
    path = Path(directory)
    include = path / "include.json"
    include.write_text(json.dumps({"targets": [{"id": name} for name in PARENTS]}))
    stage = path / "stage"
    subprocess.run(
        [sys.executable, str(ROOT / "scripts/stage_published.py"),
         "--stage", str(stage), "--include-file", str(include)],
        cwd=ROOT, timeout=120, check=True, capture_output=True, text=True,
    )
    registry = stage / "candidates.json"
    original = {
        row["canonical_id"]: row
        for row in json.loads(registry.read_text(encoding="utf-8"))["candidates"]
    }
    assert set(original) == set(PARENTS), set(original)
    for provider, (parent_sha, child_sha) in PARENTS.items():
        row = handoffs[provider]
        assert row["sourceCensusRunId"] == CENSUS_RUN, provider
        assert row["sourceCensusSha"] == CENSUS_SHA, provider
        assert row["sourceFastSha"] == SOURCE_FAST_SHA, provider
        assert row["lastRepairRunId"] == REPAIR_RUN, provider
        assert row["sourceProviderArtifactSha256"] == parent_sha, provider
        assert row["preferredSourceChildSha256"] == child_sha, provider
        assert row["preferredSourceParentSha256"] == parent_sha, provider
        assert original[provider]["sha256"] == parent_sha, provider
        published_path = stage / original[provider]["local_path"]
        assert sha(published_path) == parent_sha, provider
        result = restore_exact_fast_player_parent(stage, registry, provider, row)
        print(
            "FIELD_BRAIN_FAST_495286_EXACT_CHILD "
            f"provider={provider} "
            f"restored={str(result.get('status') == 'restored_sandbox_only').lower()} "
            f"reason={result.get('reason') or 'unavailable'} "
            f"expected_child={child_sha[:12]} "
            f"observed_child={str(result.get('observedChildSha256') or '')[:12] or 'not_observed'} "
            "publication=false native_playback=false", flush=True,
        )
        if provider == "primewire" and result["status"] != "restored_sandbox_only":
            # Diagnostic-only: final network observations may not equal the
            # recipes present at generation time. Never waive the exact SHA.
            import copy
            observed_recipes = row.get("preferredSourceObservedRequestRecipes") or []
            for count in range(len(observed_recipes)):
                variant = copy.deepcopy(row)
                if count == 0:
                    variant.pop("preferredSourceObservedRequestRecipes", None)
                else:
                    variant["preferredSourceObservedRequestRecipes"] = observed_recipes[:count]
                trial = restore_exact_fast_player_parent(stage, registry, provider, variant)
                print(
                    "FIELD_BRAIN_FAST_RECIPE_CONTEXT_PROBE "
                    f"provider={provider} source_recipe_prefix={count} "
                    f"restored={str(trial.get('status') == 'restored_sandbox_only').lower()} "
                    f"reason={trial.get('reason') or 'unavailable'} "
                    f"observed_child={str(trial.get('observedChildSha256') or '')[:12] or 'not_observed'} "
                    "publication=false native_playback=false", flush=True,
                )
                if trial["status"] == "restored_sandbox_only":
                    break
        assert result["status"] == "restored_sandbox_only", (provider, result)
        child = {
            r["canonical_id"]: r
            for r in json.loads(registry.read_text(encoding="utf-8"))["candidates"]
        }[provider]
        assert sha(stage / child["local_path"]) == child_sha, provider
        assert child["learning_exact_fast_parent"]["requiresBaselineRetest"] is True, provider
        assert child["learning_exact_fast_parent"]["publicationAuthority"] is False, provider
        assert sha(published_path) == parent_sha, provider

for manifest, source_sha in manifests.items():
    assert sha(ROOT / manifest) == source_sha, manifest
print("FIELD_BRAIN_FAST_495286_RESTORE_ORACLE result=exact_children_recreated "
      "count=2 publication=false native_playback=false", flush=True)

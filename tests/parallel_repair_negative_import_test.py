#!/usr/bin/env python3
"""No stale, unexecuted or forged parallel audit may enter Brain memory."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from import_parallel_brain_negatives import audit_negatives, merge_parallel_run

HASH = "a" * 64
CHILD = "b" * 64
SOURCE = "c" * 40
RUN = "50046709897"


def fixture(phase="rejected", *, provider="flixer"):
    generated = {"phase": "attempts", "status": "generated", "provider": provider,
                 "profile": "search_contract_inference_v1", "round": 1,
                 "repairSha256": CHILD, "parentSha256": HASH}
    result = {"phase": phase, "status": "no_streams" if phase == "rejected" else "",
              "reasonCode": "required_category_playable_proof" if phase == "rejected" else "sandbox_diagnostic_progress",
              "provider": provider, "profile": generated["profile"],
              "round": 1, "repairSha256": CHILD, "parentSha256": HASH if phase == "rejected" else "",
              "causalExerciseObserved": True}
    plan = {"providerId": provider, "parentAuthority": "published-exact-current-bytes",
            "parentArtifactSha256": HASH, "signature": "d" * 24,
            "allowedProfiles": [generated["profile"]],
            "experimentVariant": 0, "experimentGeneration": 1,
            "failureClass": "search_gap"}
    audit = {"schemaVersion": 1, "executionModel": "family-batched-multi-wave-brain-repair",
             "selectedProviders": [provider], "processedProviders": [provider],
             "waves": [{"batches": [{"brain": {"attemptDiagnostics": [generated, result],
                                                "plans": {"published:" + provider: plan}}}]}]}
    proof = {"executionRunId": RUN, "executionSourceSha": SOURCE,
             "providers": [{"providerId": provider}]}
    return audit, proof


def assert_rejected(audit, proof):
    try:
        audit_negatives(audit, proof, run_id=RUN, source_sha=SOURCE)
    except ValueError:
        return
    raise AssertionError("unsafe audit accepted")


audit, proof = fixture()
rows, stats = audit_negatives(audit, proof, run_id=RUN, source_sha=SOURCE)
assert stats["attempts"] == 1 and stats["executed"] == 1 and stats["retained"] == 1
assert len(rows) == 1 and rows[0]["lastOutcome"] == "rejected"
assert rows[0]["executionObserved"] and rows[0]["parentArtifactSha256"] == HASH
assert not any("http" in json.dumps(r).lower() for r in rows)

progress, progress_proof = fixture("exploration_progress")
progress_rows, stats = audit_negatives(progress, progress_proof, run_id=RUN, source_sha=SOURCE)
assert len(progress_rows) == 1 and progress_rows[0]["lastOutcome"] == "exploration_progress_nonpublishable"

for verdict in (False, None, 1, "true", "missing"):
    inconclusive = copy.deepcopy(audit)
    event = inconclusive["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1]
    if verdict == "missing":
        event.pop("causalExerciseObserved")
    else:
        event["causalExerciseObserved"] = verdict
    ignored, counts = audit_negatives(inconclusive, proof, run_id=RUN, source_sha=SOURCE)
    assert ignored == [] and counts["executed"] == 1 and counts["retained"] == 0
    assert counts["causal_unexercised" if verdict is False else "causal_unknown"] == 1
    merged_unknown, _ = merge_parallel_run({"schemaVersion": 1, "entries": []}, [(inconclusive, proof)], run_id=RUN, source_sha=SOURCE)
    assert merged_unknown["entries"] == []

bad = copy.deepcopy(audit)
bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][0]["status"] = "not_generated"
assert audit_negatives(bad, proof, run_id=RUN, source_sha=SOURCE)[0] == []
bad = copy.deepcopy(audit)
bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1]["repairSha256"] = "e" * 64
assert audit_negatives(bad, proof, run_id=RUN, source_sha=SOURCE)[0] == []
bad = copy.deepcopy(audit)
bad["waves"][0]["batches"][0]["brain"]["plans"]["published:flixer"]["parentArtifactSha256"] = "e" * 64
assert audit_negatives(bad, proof, run_id=RUN, source_sha=SOURCE)[0] == []
bad = copy.deepcopy(audit)
bad["waves"][0]["batches"][0]["brain"]["plans"]["published:flixer"]["parentAuthority"] = "sandbox-cross-wave-nonpublishable"
assert audit_negatives(bad, proof, run_id=RUN, source_sha=SOURCE)[0] == []
bad = copy.deepcopy(audit)
bad["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1]["reasonCode"] = "https://secret.example/?token=key"
assert audit_negatives(bad, proof, run_id=RUN, source_sha=SOURCE)[0] == []
wrong = copy.deepcopy(proof)
wrong["executionRunId"] = "other"
assert_rejected(audit, wrong)
wrong = copy.deepcopy(proof)
wrong["executionSourceSha"] = "e" * 40
assert_rejected(audit, wrong)
wrong = copy.deepcopy(proof)
wrong["providers"].append({"providerId": "other"})
assert_rejected(audit, wrong)

current_positive = {**rows[0], "successes": 2, "failures": 1,
                    "consecutiveFailures": 0, "lastOutcome": "accepted"}
current = {"schemaVersion": 1, "entries": [current_positive]}
merged, stats = merge_parallel_run(current, [(audit, proof)], run_id=RUN, source_sha=SOURCE)
assert stats["retained"] == 1 and stats["executed"] == 1
assert len(merged["entries"]) == 1
assert merged["entries"][0]["lastOutcome"] == "accepted"
assert merged["entries"][0]["consecutiveFailures"] == 0
again, _ = merge_parallel_run(merged, [(audit, proof)], run_id=RUN, source_sha=SOURCE)
assert again == merged
try:
    merge_parallel_run(current, [(audit, proof), (audit, proof)], run_id=RUN, source_sha=SOURCE)
except ValueError:
    pass
else:
    raise AssertionError("overlapping artifacts accepted")

print("FIELD_TEST_PARALLEL_NEGATIVE_IMPORT exact_source=true executed_only=true "
      "nonpublishable_progress_retained=true invented_child_rejected=true "
      "current_positive_preserved=true duplicate_safe=true publication=false")

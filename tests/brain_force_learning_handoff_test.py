#!/usr/bin/env python3
"""Exact current-byte FORCE -> Learning causal handoff, no proof authority."""
from __future__ import annotations
import copy
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_queue.py"
spec = importlib.util.spec_from_file_location("force_handoff_test", SCRIPT)
assert spec and spec.loader
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)

provider = "synthetic-provider"
parent = "f" * 64
child = "e" * 64
source = "external_player_script_request_bootstrap_v1"
followup = {
    "profile": "document_request_contract_mining_v2",
    "failureClass": "media_extraction_gap",
    "reason": "search_candidate_reached_successful_player_response_without_terminal_media",
    "sourceProfile": source,
    "deepestStage": "player",
    "providerRequestCount": 296,
    "successfulProviderRequestCount": 296,
    "providerRequestDelta": 200,
    "successfulProviderRequestDelta": 200,
    "successfulPlayerResponseCount": 18,
    "successfulPlayerResponseDelta": 18,
    "playerResponseKinds": ["html"],
    "newPlayerResponseKinds": ["html"],
    "proofAuthority": False,
    "publicationAuthority": False,
}
report = {
    "acceptedRepairCount": 0,
    "selectedProviders": [provider],
    "deferredLearningProviders": [provider],
    "sourceCensusRunId": "46319426944-pre-repair",
    "experienceMemory": {
        "sourceRunId": "46319426944-pre-repair",
        "sourceSha": "c" * 40,
    },
    "learningPreferredHandoffs": {provider: followup},
    "waves": [{
        "batches": [{
            "providers": [provider],
            "causalProgressObserved": True,
            "brain": {
                "learningPreferredHandoffs": {provider: followup},
                "attemptDiagnostics": [
                    {"provider": provider, "phase": "attempts", "status": "generated",
                     "parentSha256": parent, "repairSha256": child, "profile": source},
                    {"provider": provider, "phase": "exploration_progress", "status": "",
                     "parentSha256": "", "repairSha256": child, "profile": source},
                ],
            },
        }],
    }],
}
stage = {provider: {"sha256": parent}}
def accepted(value=report, candidates=stage, repair={provider}):
    return queue.exact_force_learning_followups(value, candidates, repair)
good = accepted()
assert list(good) == [provider], good
assert good[provider]["profile"] == "document_request_contract_mining_v2", good
assert good[provider]["successfulPlayerResponseDelta"] == 18, good
assert good[provider]["parentArtifactSha256"] == parent, good
assert good[provider]["sourceRepairRunId"] == "46319426944", good
assert good[provider]["proofAuthority"] is False and good[provider]["publicationAuthority"] is False
assert not accepted(candidates={provider: {"sha256": "a" * 64}})
assert not accepted(repair=set())
for changes in [
    {"acceptedRepairCount": 1},
    {"deferredLearningProviders": []},
    {"selectedProviders": []},
    {"sourceCensusRunId": "outdated"},
    {"experienceMemory": {"sourceRunId": "46319426944-pre-repair", "sourceSha": "x" * 40}},
    {"waves": []},
]:
    wrong = copy.deepcopy(report)
    wrong.update(changes)
    assert not accepted(value=wrong), changes
for changes in [
    {"successfulPlayerResponseDelta": 0},
    {"providerRequestDelta": 0},
    {"proofAuthority": True},
    {"publicationAuthority": True},
    {"profile": "https://private.invalid/"},
]:
    wrong = copy.deepcopy(report)
    wrong["learningPreferredHandoffs"][provider].update(changes)
    wrong["waves"][0]["batches"][0]["brain"]["learningPreferredHandoffs"][provider].update(changes)
    assert not accepted(value=wrong), changes
for mutate in [
    lambda d: d["waves"][0]["batches"][0].update(causalProgressObserved=False),
    lambda d: d["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][0].update(parentSha256="a" * 64),
    lambda d: d["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1].update(repairSha256="a" * 64),
    lambda d: d["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][0].update(profile="unknown_profile_v1"),
]:
    wrong = copy.deepcopy(report)
    mutate(wrong)
    assert not accepted(value=wrong), wrong
print("FORCE exact-parent Learning scheduling proof contract passed")

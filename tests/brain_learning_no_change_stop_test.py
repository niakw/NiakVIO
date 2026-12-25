#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_queue.py"
spec = importlib.util.spec_from_file_location("brain_learning_no_change_stop", SCRIPT)
assert spec and spec.loader
queue = importlib.util.module_from_spec(spec)
spec.loader.exec_module(queue)

A = "a" * 64
B = "b" * 64
C = "c" * 64


def report_with_attempts(attempts: list[dict], accepted: list[dict] | None = None) -> dict:
    return {
        "rounds": [{
            "round": 1,
            "attempts": attempts,
            "accepted": list(accepted or []),
            "exploration_progress": [],
            "rejected": [],
        }]
    }


def generated(parent: str, repair_sha: str, *, profile: str = "adaptive_runtime_recovery") -> dict:
    return {
        "parent_sha256": parent,
        "profile": profile,
        "status": "generated",
        "repair_key": "gowaru:wookafr::repair:r1",
        "repair_sha256": repair_sha,
    }


def simulate(repairs: list[dict], *, parent: str = A, seen: list[str] | None = None) -> tuple[int, dict | None]:
    """Run the same stop decision the bounded Learning attempt loop applies."""
    attempts = 0
    stop = None
    known = list(seen or [])
    for repair in repairs:
        attempts += 1
        stop = queue.no_candidate_byte_change_stop(
            repair,
            parent_sha256=parent,
            previous_sha256=tuple(known),
        )
        if stop is not None:
            break
        known.append(parent)
    return attempts, stop


identical_repair = {
    "accepted": 0,
    "report": report_with_attempts([generated(A, A)]),
}
attempts, stop = simulate([identical_repair, identical_repair, identical_repair])
assert attempts == 1, attempts
assert stop is not None, stop
assert stop["reason"] == "no_candidate_byte_change", stop
assert stop["candidateSha256"] == A and stop["parentSha256"] == A, stop
assert stop["identicalToParent"] is True, stop
assert stop["proofAuthority"] is False and stop["publicationAuthority"] is False, stop
assert queue.repair_has_accepted_or_provisional(identical_repair) is False

changed_repair_one = {"accepted": 0, "report": report_with_attempts([generated(A, B)])}
changed_repair_two = {"accepted": 0, "report": report_with_attempts([generated(B, C)])}
assert queue.no_candidate_byte_change_stop(
    changed_repair_one, parent_sha256=A, previous_sha256=(A,)
) is None
attempts, stop = simulate([changed_repair_one, changed_repair_two])
assert attempts == 2 and stop is None, (attempts, stop)

cycle_repair = {"accepted": 0, "report": report_with_attempts([generated(B, C)])}
cycle_stop = queue.no_candidate_byte_change_stop(
    cycle_repair, parent_sha256=B, previous_sha256=(A, C)
)
assert cycle_stop is not None, cycle_stop
assert cycle_stop["candidateSha256"] == C, cycle_stop
assert cycle_stop["identicalToParent"] is False, cycle_stop

accepted_identical = {
    "accepted": 1,
    "report": report_with_attempts(
        [generated(A, A)],
        accepted=[{
            "sha256": A,
            "profile": "adaptive_runtime_recovery",
            "durable_promotion_eligible": True,
            "streams_playable_after": 2,
            "identity_strict_reason": "positive_content_identity_proof",
        }],
    ),
}
assert queue.repair_has_accepted_or_provisional(accepted_identical) is True
assert queue.no_candidate_byte_change_stop(
    accepted_identical, parent_sha256=A, previous_sha256=(A,)
) is None

provisional_identical = {
    "accepted": 0,
    "report": report_with_attempts(
        [generated(A, A)],
        accepted=[{
            "sha256": A,
            "profile": "adaptive_runtime_recovery",
            "reason": "provisional_quick_candidate_unverified",
        }],
    ),
}
assert queue.repair_has_accepted_or_provisional(provisional_identical) is True
assert queue.no_candidate_byte_change_stop(
    provisional_identical, parent_sha256=A, previous_sha256=(A,)
) is None

not_generated = {
    "accepted": 0,
    "report": report_with_attempts([{
        "parent_sha256": A,
        "profile": "adaptive_runtime_recovery",
        "status": "not_generated",
        "reason": "structural_profile_made_no_change",
    }]),
}
assert queue.no_candidate_byte_change_stop(
    not_generated, parent_sha256=A, previous_sha256=(A,)
) is None

source = SCRIPT.read_text(encoding="utf-8")
stop_marker = "identical_change = no_candidate_byte_change_stop("
assert stop_marker in source
stop_index = source.index(stop_marker)
assert source.index("FIELD_BRAIN_NO_CANDIDATE_BYTE_CHANGE") > stop_index
assert source.index("final_lab = run_lab(") > stop_index
stop_block = source[stop_index:source.index("full_registry = load_json(full_registry_path, {})", stop_index)]
assert "attempts_stopped=true" in stop_block
assert "break" in stop_block
assert "not_executed_no_candidate_byte_change" in stop_block
for required in (
    '"noCandidateByteChange": copy.deepcopy(no_candidate_byte_change or {})',
    '"noCandidateByteChangeReason":',
    '"noCandidateByteChangeProviders": queue["noCandidateByteChangeProviders"]',
    '"noCandidateByteChangeProviderCount": queue["noCandidateByteChangeProviderCount"]',
    '"noCandidateByteChangeDetails": queue["noCandidateByteChangeDetails"]',
):
    assert required in source, required

print("Brain Learning no-byte-change stop test passed")

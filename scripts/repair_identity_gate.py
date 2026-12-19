#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Content-safety gates for automatic runtime repair.

Two different decisions deliberately use two different gates:

* routine quick repair is *repair first, classify later*: a generated candidate
  may survive staging when it has playable media and no positive evidence of
  wrong content or duration mismatch. Identity may still be unknown; the full
  catalogue/media audit remains mandatory before publication and may quarantine
  conclusive offenders before rerunning the exact final audit.
* deep repair is allowed to teach/persist a structural profile only when every
  playable sample used to justify replacement is positively tied to the
  requested work.

The gate consumes already-probed media evidence. Quick health classification
first uses a bounded alternate catalogue fixture per category so an absent title
is not mislabeled as structural failure. Adaptive recovery must then resolve and
positively verify media-looking URLs before they reach this policy layer;
filename extensions alone never turn a repair into playable proof.

Keeping these decisions separate prevents the quick loop from repairing a
provider and immediately throwing the candidate away merely because the bounded
probe could not prove identity, without weakening deep learning or final
publication safety.
"""
from __future__ import annotations

from typing import Any


def _tests(result: dict[str, Any]) -> list[dict[str, Any]]:
    return [row for row in result.get("tests") or [] if isinstance(row, dict)]


def _scoped_counter(row: dict[str, Any], scoped: str, legacy: str) -> int:
    """Use surviving-stream counters when present, else fail-safe to legacy data."""
    if scoped in row:
        return int(row.get(scoped) or 0)
    return int(row.get(legacy) or 0)


def automatic_repair_safety_gate(result: dict[str, Any]) -> tuple[bool, str]:
    """Accept a provisional quick repair only when it is playable and not wrong.

    Unknown identity is intentionally allowed here. A contradiction on a
    surviving playable stream is not. Rejected sibling streams remain diagnostics.
    The caller must still run the publication catalogue/media audit before the
    candidate can become authoritative.
    """
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    playable = int(evidence.get("streams_playable") or 0)
    contradictions = _scoped_counter(evidence, "playable_identity_contradiction_count", "identity_contradiction_count")
    duration_mismatches = _scoped_counter(evidence, "playable_duration_identity_mismatch_count", "duration_identity_mismatch_count")

    if playable <= 0:
        return False, "safety_gate:no_playable_proof"
    if contradictions > 0:
        return False, "safety_gate:playable_content_identity_contradiction"
    if duration_mismatches > 0:
        return False, "safety_gate:playable_duration_identity_mismatch"

    playable_tests = [row for row in _tests(result) if int(row.get("streams_playable") or 0) > 0]
    if not playable_tests:
        return False, "safety_gate:no_fixture_level_playable_proof"

    for row in playable_tests:
        row_contradictions = _scoped_counter(row, "playable_identity_contradiction_count", "identity_contradiction_count")
        row_duration = _scoped_counter(row, "playable_duration_identity_mismatch_count", "duration_identity_mismatch_count")
        fixture = (row.get("fixture") or {}).get("label") or (row.get("fixture") or {}).get("tmdbId") or "fixture"
        if row_contradictions > 0:
            return False, f"safety_gate:{fixture}:content_identity_contradiction"
        if row_duration > 0:
            return False, f"safety_gate:{fixture}:duration_identity_mismatch"

    return True, "playable_without_identity_contradiction"


def automatic_repair_identity_gate(result: dict[str, Any]) -> tuple[bool, str]:
    """Simplified deep-learning gate: one readable playable stream is enough.

    Identity may remain unknown, but a playable stream with a content or
    duration contradiction is still rejected. Sibling rejected streams do not
    poison a readable stream.
    """
    ok, reason = automatic_repair_safety_gate(result)
    if not ok:
        return False, reason.replace("safety_gate:", "identity_gate:", 1)
    return True, "readable_playable_stream_proof"

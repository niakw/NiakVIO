#!/usr/bin/env python3
"""Time-budgeted adaptive provider investigation queue for NiakVIO Learning."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import select
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from brain_negative_memory_retention import select_bounded_negative_memory
from brain_observation_memory import merge_observation_fields
from brain_causal_followup import (
    PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE,
    PLAYER_SCRIPT_CONTINUATION_FOLLOWUP_PROFILE,
    player_response_followup as shared_player_response_followup,
    sanitize_followup_metadata,
)
from brain_network_memory import (
    _strict_integer_telemetry,
    sanitize_network_execution_delta as shared_sanitize_network_execution_delta,
    sanitize_network_execution_summary as shared_sanitize_network_execution_summary,
)
from sanitize_brain_learning_memory import sanitize_experiment as sanitize_learning_experiment
from brain_fixture_coordinate import fixture_coordinate
from brain_llm_experiment import validated_public_or_empty
from repair_promotion_state import durable_accepted_event, provisional_accepted_event
from fill_brain_learning_guidance_gaps import (
    attested_source_contract_frontier,
    attested_source_resolver_frontier,
    attested_source_player_target_frontier,
    attested_source_player_structure_frontier,
)
from brain_oracles.native_runtime_context import selected as attested_native_runtime_context
from build_provider_execution_plan import build as build_provider_execution_plan
from brain_repair_runtime import (
    strategy_causal_exercise_observed,
    strategy_successor_handoff_authorized,
)
from restore_fast_player_frontier import restore_exact_fast_player_parent
from cloudflare_runtime_clearance import (
    acquire_cloudflare_clearance,
    write_clearance_file as write_cloudflare_clearance_file,
)
from provider_blocker_taxonomy import blocker_provider_ids
import disabled_recovery_integrity_rules as integrity_rules
from brain_source_family_state import (
    RESOLVER_CONTRACT,
    RESOLVER_FAILURE_CLASS,
    RESOLVER_STRATEGY_ID,
    source_family_parser_installed,
    source_family_resolver_installed,
)

PLAYER_REQUEST_CONTRACT_PROFILE = "document_request_contract_mining_v2"
PLAYER_REQUEST_CONTRACT_FAILURE = "media_extraction_gap"
SESSION_BOOTSTRAP_FOLLOWUP_PROFILE = "provider_session_bootstrap_replay_v1"
PLAYER_RESPONSE_FOLLOWUP_PROFILE = "media_response_shape_inference_v1"
PLAYER_RESPONSE_FOLLOWUP_FAILURE = "media_extraction_gap"
_CLOUDFLARE_CLEARANCE_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}


def learning_cloudflare_clearance(provider_id: str) -> dict[str, Any]:
    """Return a bounded cleared browser session for a classified provider."""
    key = norm(provider_id)
    if not key:
        return {"status": "not-needed"}
    now = time.monotonic()
    cached = _CLOUDFLARE_CLEARANCE_CACHE.get(key)
    if cached and now - cached[0] < 600:
        return copy.deepcopy(cached[1])
    clearance = acquire_cloudflare_clearance(provider_id)
    if clearance.get("status") == "cleared":
        _CLOUDFLARE_CLEARANCE_CACHE[key] = (now, copy.deepcopy(clearance))
    return clearance

class BudgetExhausted(RuntimeError):
    """The bounded Learning work window ended; persist state and resume later."""


class LearningLabSession:
    """One warm Node Lab process reused for every provider in a Learning window."""

    PREFIX = "NUVIO_LAB_SESSION_RESULT="

    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.process = subprocess.Popen(
            ["node", str(SCRIPTS / "nuvio_client_lab_session.cjs")],
            cwd=ROOT,
            env=os.environ.copy(),
            text=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=None,
            bufsize=1,
            start_new_session=(os.name == "posix"),
        )
        self.request({"action": "ping"}, deadline=deadline)

    def request(self, payload: dict[str, Any], *, deadline: float) -> dict[str, Any]:
        if self.process.poll() is not None:
            raise RuntimeError(f"Learning Lab session exited early: {self.process.returncode}")
        assert self.process.stdin is not None and self.process.stdout is not None
        self.process.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
        self.process.stdin.flush()
        timeout = remaining_seconds(deadline, 1)
        ready, _, _ = select.select([self.process.stdout], [], [], timeout)
        if not ready:
            self.close()
            raise BudgetExhausted("Learning Lab session exceeded remaining global budget")
        line = self.process.stdout.readline()
        if not line:
            raise RuntimeError("Learning Lab session closed without a response")
        if not line.startswith(self.PREFIX):
            raise RuntimeError(f"unexpected Learning Lab session output: {line[:160]!r}")
        response = json.loads(line[len(self.PREFIX):])
        if response.get("ok") is not True:
            raise RuntimeError(f"Learning Lab session request failed: {response.get('error') or 'unknown'}")
        return response

    def close(self) -> None:
        if self.process.poll() is not None:
            return
        try:
            if self.process.stdin is not None:
                self.process.stdin.write('{"action":"close"}\n')
                self.process.stdin.flush()
        except Exception:
            pass
        try:
            self.process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            terminate_process_group(self.process, grace_seconds=2.0)


def ensure_learning_lab_session(
    session: LearningLabSession,
    deadline: float,
    *,
    factory: Any = LearningLabSession,
) -> LearningLabSession:
    """Recreate the warm Lab process after a provider-local slice timeout.

    A request timeout intentionally closes the shared Node process so no stale
    request can bleed into the next provider. The queue itself is longer-lived:
    the next provider must get a fresh session rather than failing the whole
    Learning phase because the previous provider consumed its fair-share slice.
    """
    if session.process.poll() is None:
        return session
    return factory(deadline)


FAIR_HANDOFF_MIN_SECONDS = 30
FAIR_HANDOFF_MULTI_MAX_SECONDS = 60
# A three-provider causal probe must give even the non-frontier sibling enough
# time to finish one real generation, evaluation and Lab replay. Keep the 60s
# cap for larger cohorts (600+ providers are not 120s each).
FAIR_HANDOFF_SMALL_COHORT_SECONDS = 120
# Progressive family dispatch gives unproven families one oracle only. A full
# sandbox + strict Lab commonly consumes 60-100s, so 120s routinely generated
# a second hypothesis without enough time to execute/validate it. Keep siblings
# at 60s. An isolated oracle normally stops after three bounded hypotheses,
# but one third-attempt causal frontier gain may reserve a single convergence
# attempt; 360s gives that exact successor time to execute instead of forcing a
# second workflow while keeping the family oracle bounded. Deep health takes
# about 200s on slow residential routes, so 360s left no room for a single
# generated hypothesis and its validation; 600s keeps one bounded generation
# plus evaluation inside the same workflow slice and still respects the
# workflow's bounded work deadline.
FAIR_HANDOFF_SINGLE_ORACLE_SECONDS = 600

TRANSPORT_INCONCLUSIVE_STATUSES = integrity_rules.TRANSPORT_INCONCLUSIVE_STATUSES
TRANSPORT_INCONCLUSIVE_FAILURES = integrity_rules.TRANSPORT_INCONCLUSIVE_FAILURES

ANOMALY_SCORES = {
    "provider_unreachable": 120,
    "unavailable": 110,
    "blocked": 100,
    "runtime_error": 90,
    "no_streams": 70,
    "degraded": 60,
    "reachable": 30,
    "healthy": 0,
}

def load_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {} if default is None else default

def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def norm(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")

def provider_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    rows = report.get("providers")
    if isinstance(rows, list):
        return [x for x in rows if isinstance(x, dict)]
    rows = report.get("results")
    return [x for x in rows if isinstance(x, dict)] if isinstance(rows, list) else []

def health_cross_fixture_duplicate_duration(row: dict[str, Any]) -> bool:
    """Detect one playable payload duration reused for distinct fixtures."""
    return integrity_rules.cross_fixture_duplicate_duration(
        [row if isinstance(row, dict) else {}]
    )


def health_transport_inconclusive(row: dict[str, Any]) -> bool:
    """Detect a transport-inconclusive health baseline."""
    return integrity_rules.transport_inconclusive(
        [row if isinstance(row, dict) else {}]
    )


def diagnostic(row: dict[str, Any]) -> dict[str, Any]:
    provider_id = norm(row.get("id") or row.get("canonical_id") or row.get("upstream_id"))
    status = str(row.get("observed_status") or row.get("status") or "").strip()
    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    server_ok = bool(evidence.get("provider_server_successful_response", False))
    server_accessible = bool(evidence.get("provider_server_accessible", False))
    hosts = [str(x) for x in (evidence.get("provider_server_hosts") or []) if str(x)]
    score = int(ANOMALY_SCORES.get(status, 40 if status else 20))
    if status in {"blocked", "runtime_error", "no_streams"} and server_ok:
        score = max(1, score - 35)
    returned = sum(
        max(0, int(test.get("streams_returned") or test.get("stream_count") or 0))
        for test in row.get("tests") or []
        if isinstance(test, dict)
    )
    playable = max(0, int(evidence.get("streams_playable") or 0))
    return {
        "provider": provider_id,
        "status": status,
        "health_sha256": str(row.get("sha256") or "").strip().casefold(),
        "health_cross_fixture_duplicate_duration": health_cross_fixture_duplicate_duration(row),
        "health_transport_inconclusive": health_transport_inconclusive(row),
        "score": score,
        "needs_route_search": (
            status in {"provider_unreachable", "unavailable"}
            or (status in {"blocked", "runtime_error"} and not server_accessible)
            or (not hosts and status not in {"healthy", "no_streams"})
        ),
        "server_accessible": server_accessible,
        "server_successful_response": server_ok,
        "host_count": len(hosts),
        "published_streams_returned": returned,
        "published_streams_playable": playable,
    }

def unique(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for value in values:
        key = norm(value)
        if key and key not in seen:
            out.append(key)
            seen.add(key)
    return out


def sanitize_experiment_reason(value: Any, limit: int = 180) -> str:
    """Keep cross-phase experiment evidence compact and free of raw network data."""
    text = str(value or "")
    text = re.sub(r"https?://\S+", "<url>", text, flags=re.IGNORECASE)
    text = re.sub(
        r"(?i)(token|authorization|cookie|secret)\s*[:=]\s*\S+",
        r"\1=<redacted>",
        text,
    )
    return " ".join(text.split())[:limit]


def sanitize_network_execution_summary(value: Any) -> dict[str, Any]:
    return shared_sanitize_network_execution_summary(value)


def sanitize_network_execution_delta(value: Any) -> dict[str, Any]:
    return shared_sanitize_network_execution_delta(value)

def repair_parent_baseline_contradiction(
    published_info: dict[str, Any],
    repair: dict[str, Any],
) -> dict[str, Any] | None:
    """Detect a child baseline that contradicts exact published parent evidence."""
    info = published_info if isinstance(published_info, dict) else {}
    published_status = str(info.get("status") or "").strip().casefold()
    published_playable = max(0, int(info.get("published_streams_playable") or 0))
    published_returned = max(0, int(info.get("published_streams_returned") or 0))
    if published_status != "healthy" and published_playable <= 0:
        return None

    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    baselines: list[dict[str, Any]] = []
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for attempt in round_row.get("attempts") or []:
            if not isinstance(attempt, dict):
                continue
            if "baseline_status" not in attempt and "baseline_streams_playable" not in attempt:
                continue
            baselines.append(attempt)
    if not baselines:
        return None

    baseline_playable = max(
        max(0, int(row.get("baseline_streams_playable") or 0))
        for row in baselines
    )
    baseline_returned = max(
        max(0, int(row.get("baseline_streams_returned") or 0))
        for row in baselines
    )
    baseline_statuses = sorted({
        str(row.get("baseline_status") or "").strip().casefold()
        for row in baselines
        if str(row.get("baseline_status") or "").strip()
    })
    baseline_healthy = "healthy" in baseline_statuses or baseline_playable > 0
    contradiction = (
        published_playable > 0 and baseline_playable == 0
    ) or (
        published_status == "healthy"
        and not baseline_healthy
        and baseline_returned == 0
    )
    if not contradiction:
        return None
    return {
        "publishedStatus": published_status or "unknown",
        "publishedStreamsReturned": published_returned,
        "publishedStreamsPlayable": published_playable,
        "baselineStatuses": baseline_statuses[:8],
        "baselineStreamsReturned": baseline_returned,
        "baselineStreamsPlayable": baseline_playable,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def baseline_candidate_sha_mismatch(
    published_info: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any] | None:
    """Block Learning when the health baseline measured different bytes."""
    info = published_info if isinstance(published_info, dict) else {}
    row = candidate if isinstance(candidate, dict) else {}
    health_sha = str(info.get("health_sha256") or "").strip().casefold()
    candidate_sha = str(
        row.get("sha256") or row.get("learning_parent_published_sha256") or ""
    ).strip().casefold()
    if not re.fullmatch(r"[0-9a-f]{64}", health_sha):
        return None
    if health_sha == candidate_sha:
        return None
    return {
        "healthSha256": health_sha,
        "candidateSha256": candidate_sha,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def defer_baseline_candidate_mismatch(
    provider_id: str,
    state: dict[str, Any],
    info: dict[str, Any],
    queue: dict[str, Any],
    mismatch: dict[str, Any],
) -> dict[str, Any]:
    """Return a non-mutating run result for a mismatched baseline/candidate."""
    if mismatch.get("providerMutationAttempted") is not False:
        raise ValueError("unsafe baseline mismatch deferral")
    state["lastStatus"] = "baseline_candidate_mismatch"
    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
    queue["pendingProviders"] = [
        pid for pid in queue.get("pendingProviders") or []
        if pid != provider_id
    ]
    queue["completedInCycle"] = unique([
        *(queue.get("completedInCycle") or []), provider_id,
    ])
    queue["baselineCandidateMismatchDeferredProviders"] = unique([
        *(queue.get("baselineCandidateMismatchDeferredProviders") or []), provider_id,
    ])
    queue["baselineCandidateMismatchDeferredProviderCount"] = len(
        queue["baselineCandidateMismatchDeferredProviders"]
    )
    return {
        "provider": provider_id,
        "coreHypothesis": info,
        "routeSearch": None,
        "routeRefresh": None,
        "resolved": False,
        "attempts": [],
        "finalLab": None,
        "baselineCandidateMismatch": mismatch,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def baseline_transport_inconclusive(published_info: dict[str, Any]) -> dict[str, Any] | None:
    """Block Learning when the health baseline is transport-inconclusive."""
    info = published_info if isinstance(published_info, dict) else {}
    if info.get("health_transport_inconclusive") is not True:
        return None
    return {
        "transportInconclusive": True,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def defer_baseline_transport_inconclusive(
    provider_id: str,
    state: dict[str, Any],
    info: dict[str, Any],
    queue: dict[str, Any],
    transport: dict[str, Any],
) -> dict[str, Any]:
    """Return a non-mutating run result for a transport-inconclusive baseline."""
    if transport.get("providerMutationAttempted") is not False:
        raise ValueError("unsafe baseline transport deferral")
    state["lastStatus"] = "baseline_transport_inconclusive"
    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
    queue["pendingProviders"] = [
        pid for pid in queue.get("pendingProviders") or []
        if pid != provider_id
    ]
    queue["completedInCycle"] = unique([
        *(queue.get("completedInCycle") or []), provider_id,
    ])
    queue["baselineTransportDeferredProviders"] = unique([
        *(queue.get("baselineTransportDeferredProviders") or []), provider_id,
    ])
    queue["baselineTransportDeferredProviderCount"] = len(
        queue["baselineTransportDeferredProviders"]
    )
    return {
        "provider": provider_id,
        "coreHypothesis": info,
        "routeSearch": None,
        "routeRefresh": None,
        "resolved": False,
        "attempts": [],
        "finalLab": None,
        "baselineTransportInconclusive": transport,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def baseline_payload_conflict(published_info: dict[str, Any]) -> dict[str, Any] | None:
    """Block Learning when the health baseline reuses one payload for works."""
    info = published_info if isinstance(published_info, dict) else {}
    if info.get("health_cross_fixture_duplicate_duration") is not True:
        return None
    return {
        "crossFixtureDuplicateDuration": True,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def defer_baseline_payload_conflict(
    provider_id: str,
    state: dict[str, Any],
    info: dict[str, Any],
    queue: dict[str, Any],
    conflict: dict[str, Any],
) -> dict[str, Any]:
    """Return a non-mutating run result for a duplicate-payload baseline."""
    if conflict.get("providerMutationAttempted") is not False:
        raise ValueError("unsafe baseline payload conflict deferral")
    state["lastStatus"] = "baseline_payload_conflict"
    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
    queue["pendingProviders"] = [
        pid for pid in queue.get("pendingProviders") or []
        if pid != provider_id
    ]
    queue["completedInCycle"] = unique([
        *(queue.get("completedInCycle") or []), provider_id,
    ])
    queue["baselinePayloadConflictDeferredProviders"] = unique([
        *(queue.get("baselinePayloadConflictDeferredProviders") or []), provider_id,
    ])
    queue["baselinePayloadConflictDeferredProviderCount"] = len(
        queue["baselinePayloadConflictDeferredProviders"]
    )
    return {
        "provider": provider_id,
        "coreHypothesis": info,
        "routeSearch": None,
        "routeRefresh": None,
        "resolved": False,
        "attempts": [],
        "finalLab": None,
        "baselinePayloadConflict": conflict,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "publicationAuthority": False,
    }


def scrub_legacy_provisional_positive_memory(state: dict[str, Any]) -> dict[str, Any]:
    """Demote historical Quick-only false successes before planner/skill reuse.

    The published Learning archive could already contain a success=1 record
    and a validated family skill from a 2-stream Quick Lab. Retain the exact
    experiment and its observed improvement, but withdraw positive authority.
    """
    output = copy.deepcopy(state) if isinstance(state, dict) else {}
    memory = output.get("experimentMemory")
    rows = memory.get("entries") if isinstance(memory, dict) else None
    if not isinstance(rows, list):
        return output
    provisional: set[tuple[str, str, str]] = set()
    durable: set[tuple[str, str, str]] = set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        key = (norm(row.get("providerId")),
               norm(row.get("failureClass")),
               norm(row.get("profile")))
        outcome = str(row.get("lastOutcome") or "").strip().casefold()
        reason = str(row.get("lastReason") or "").strip().casefold()
        if reason.startswith("provisional_quick_") or outcome == "provisional_quick_candidate_unverified":
            provisional.add(key)
            previous_successes = max(0, int(row.get("successes") or 0))
            row["successes"] = 0
            row["progresses"] = max(1, int(row.get("progresses") or 0))
            row["lastOutcome"] = "provisional_quick_candidate_unverified"
            row["lastReason"] = "quick_candidate_requires_strict_identity_and_native_replay"
            if previous_successes:
                row["provisionalLegacySuccessDemoted"] = True
        elif int(row.get("successes") or 0) > 0 and outcome == "accepted":
            durable.add(key)
    skills = output.get("learnedSkills")
    if isinstance(skills, dict):
        for name, skill in list(skills.items()):
            if (":family:" not in name or not isinstance(skill, dict)
                    or skill.get("sameProviderPositiveProgram") is True
                    or skill.get("positiveProgramFingerprintsByProvider")):
                continue
            providers = skill.get("providers") if isinstance(skill.get("providers"), list) else []
            if len(providers) != 1:
                continue
            key = (norm(providers[0]), norm(skill.get("failureClass")), norm(skill.get("profile")))
            if key in provisional and key not in durable:
                del skills[name]
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    return output


def positive_learning_candidate_proof(
    repair: dict[str, Any], final_lab: dict[str, Any] | None,
) -> str:
    """Distinguish exploratory Quick playback from durable Deep acceptance.

    Quick Lab is not a native reader and cannot promote an otherwise provisional
    Repair event. A durable accepted Deep event plus successful independent
    Learning Lab may qualify for a next strict gate, never publication directly.
    """
    if not isinstance(final_lab, dict) or final_lab.get("status") != "playable":
        return "none"
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    accepted = [
        event
        for round_row in report.get("rounds") or []
        if isinstance(round_row, dict)
        for event in round_row.get("accepted") or []
        if isinstance(event, dict)
    ]
    if any(durable_accepted_event(event) for event in accepted):
        return "durable"
    if any(provisional_accepted_event(event) for event in accepted):
        return "provisional"
    return "none"


def provisional_replay_descriptor(
    provider_id: str, plan: dict[str, Any], repair: dict[str, Any],
    final_lab: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Retain only immutable candidate identifiers for a later strict replay."""
    if positive_learning_candidate_proof(repair, final_lab) != "provisional":
        return None
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in reversed(report.get("rounds") or []):
        if not isinstance(round_row, dict):
            continue
        for event in reversed(round_row.get("accepted") or []):
            if not isinstance(event, dict) or not provisional_accepted_event(event):
                continue
            fingerprint = str(event.get("sha256") or "").strip().casefold()
            parent = str(
                (event.get("brain_plan") or {}).get("parentArtifactSha256")
                if isinstance(event.get("brain_plan"), dict) else ""
            ).strip().casefold() or str(plan.get("parentArtifactSha256") or "").strip().casefold()
            profile = str(event.get("profile") or "").strip().casefold()
            return {
                "providerId": norm(provider_id),
                "profile": profile if re.fullmatch(r"[a-z][a-z0-9_]{0,95}", profile) else "",
                "parentArtifactSha256": parent if re.fullmatch(r"[0-9a-f]{64}", parent) else "",
                "candidateSha256": fingerprint if re.fullmatch(r"[0-9a-f]{64}", fingerprint) else "",
                "fixtureType": str(final_lab.get("firstDeclaredType") or "") if isinstance(final_lab, dict) else "",
                "reason": "quick_candidate_requires_strict_identity_and_native_replay",
                "publicationAllowed": False,
                "proofAuthority": False,
            }
    return None


def phase_experiment_entries(
    provider_id: str,
    plan: dict[str, Any],
    repair: dict[str, Any],
    final_lab: dict[str, Any] | None = None,
    parent_contradiction: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Materialize the exact fair-share experiment identity and outcome.

    The outer Learning queue is the authoritative owner of one experiment per
    provider/phase. Child runtime memory can contain older or replanned state;
    this ledger freezes the exact provider plan that the queue actually ran so
    the next phase cannot accidentally turn g3/v4 back into g1/v0.
    """
    if not isinstance(plan, dict) or not plan:
        return []

    # The experiment identity is the selected causal profile/generation, not a
    # fragile planner action label. A plan can legitimately fall back to
    # collect/defer semantics when the selected profile cannot materialize;
    # that profile_unavailable outcome must still advance cross-phase memory.
    if str(plan.get("failureClass") or "").strip().casefold() == "healthy":
        return []

    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    rounds = [row for row in report.get("rounds") or [] if isinstance(row, dict)]
    allowed = [
        str(value)
        for value in plan.get("allowedProfiles") or []
        if str(value).strip()
    ]
    attempted = [
        str(value)
        for value in repair.get("attemptedProfiles") or []
        if str(value).strip()
    ]
    # If the child replanned after testing a profile, allowedProfiles belongs
    # to the *next* hypothesis, not the experiment that just ran. Never record
    # that future strategy as failed before it has actually been attempted.
    profiles = list(dict.fromkeys(attempted or allowed))
    if not profiles:
        return []

    now = datetime.now(timezone.utc).isoformat()
    lab_status = str(final_lab.get("status") or "") if isinstance(final_lab, dict) else ""
    playable = lab_status == "playable"
    strict_lab_incomplete = lab_status == "fair_share_slice_exhausted"

    def events(kind: str, profile: str) -> list[dict[str, Any]]:
        output: list[dict[str, Any]] = []
        for round_row in rounds:
            for raw in round_row.get(kind) or []:
                if not isinstance(raw, dict):
                    continue
                raw_profile = str(raw.get("profile") or "")
                if raw_profile and raw_profile != profile:
                    continue
                if not raw_profile and kind == "accepted":
                    # Accepted events may omit profile; the planned/attempted
                    # profile is still exact when the fair-share plan has one.
                    if len(profiles) != 1:
                        continue
                output.append(raw)
        return output

    entries: list[dict[str, Any]] = []
    for profile in profiles:
        attempts = events("attempts", profile)
        accepted = events("accepted", profile)
        progress = events("exploration_progress", profile)
        rejected = events("rejected", profile)
        not_generated = [
            row for row in attempts
            if str(row.get("status") or "") == "not_generated"
        ]
        generated = [
            row for row in attempts
            if str(row.get("status") or "") == "generated"
        ]

        # Round events snapshot the plan that actually selected this profile.
        # The report-level plan may already be the replan for the next strategy.
        event_plan = next(
            (
                row.get("brain_plan")
                for row in [*attempts, *accepted, *progress, *rejected]
                if isinstance(row.get("brain_plan"), dict) and row.get("brain_plan")
            ),
            None,
        )
        effective_plan = event_plan if isinstance(event_plan, dict) else plan
        variant = max(0, int(effective_plan.get("experimentVariant") or 0))
        generation = max(1, int(effective_plan.get("experimentGeneration") or 1))
        signature = str(
            effective_plan.get("signature")
            or effective_plan.get("failureClass")
            or ""
        ).strip()
        failure_class = str(effective_plan.get("failureClass") or "unknown_failure").strip()

        # A quick sandbox acceptance must remain provisional, even when all
        # of its capped Lab probes pass. Only durable Deep events count as
        # positive skill memory and may influence later production selection.
        provisional_accepted = [event for event in accepted if provisional_accepted_event(event)]
        success_count = sum(durable_accepted_event(event) for event in accepted) if playable else 0
        failures = 0
        progresses = 0
        outcome = ""
        reason = ""

        if accepted and strict_lab_incomplete:
            # The child already produced executable, provisionally improving
            # bytes, but the independent strict Lab did not finish. Preserve
            # the experiment without granting success or poisoning negative
            # memory. A later phase must replay the same hypothesis to obtain
            # terminal playback authority.
            failures = 0
            progresses = 0
            outcome = "executed_inconclusive"
            reason = "strict_lab_not_completed_due_fair_share_budget"
        elif playable and provisional_accepted:
            failures = 0
            progresses = len(provisional_accepted)
            outcome = "provisional_quick_candidate_unverified"
            reason = "quick_candidate_requires_strict_identity_and_native_replay"
        elif provisional_accepted and quick_candidate_client_parity_gap(repair, final_lab):
            # Learning owns the disagreement between executed positive Quick
            # bytes and exact-child client replay. Without a completed 45s
            # differential, do NOT debit a provider failure; with a completed
            # differential, record the exact failed fixture/client experiment
            # so the Brain rotates instead of retrying the same profile.
            parity = final_lab.get("quickClientParity") or {}
            timed = (
                isinstance(parity, dict)
                and parity.get("replayedSameFixture") is True
                and parity.get("longTimeoutMs") == 45000
            )
            same_work = quick_source_fixture_matches_lab(repair, final_lab)
            failures = 1 if timed and same_work else 0
            progresses = 0
            outcome = "rejected" if timed and same_work else "executed_inconclusive"
            reason = (
                "quick_candidate_client_parity_gap_after_45s"
                if timed and same_work
                else "quick_candidate_fixture_scope_unmatched"
                if timed else "quick_candidate_client_parity_pending_budget"
            )
        elif success_count > 0:
            outcome = "accepted"
            reason = str(accepted[-1].get("reason") or "strict_playable_stream_improvement")
        elif progress:
            failures = 1
            progresses = len(progress)
            outcome = "exploration_progress_nonpublishable"
            reason = str(progress[-1].get("reason") or "sandbox_diagnostic_progress")
        elif rejected:
            failures = 1
            outcome = "rejected"
            reason = str(rejected[-1].get("reason") or "no_validated_improvement")
        elif not_generated:
            failures = 1
            outcome = "not_generated"
            reason = str(not_generated[-1].get("reason") or "candidate_generation_failed")
        elif profile not in attempted and not generated:
            failures = 1
            outcome = "profile_unavailable"
            no_matching = any(
                str(row.get("status") or "") == "no_matching_profile"
                and str(row.get("reason") or "") == "no_matching_runtime_profiles"
                for round_row in rounds
                for row in round_row.get("attempts") or []
                if isinstance(row, dict)
            )
            reason = (
                "no_matching_runtime_profiles"
                if no_matching
                else "planned_profile_not_applicable_to_current_bytes"
            )
        else:
            failures = 1
            outcome = "rejected"
            reason = "fair_share_no_validated_improvement"

        network_event = (
            accepted[-1] if accepted
            else progress[-1] if progress
            else rejected[-1] if rejected
            else {}
        )
        network_execution = sanitize_network_execution_summary(
            network_event.get("network_execution") if isinstance(network_event, dict) else {}
        )

        network_execution_delta = sanitize_network_execution_delta(
            network_event.get("network_execution_delta") if isinstance(network_event, dict) else {}
        )
        causal_exploration_reason = ""
        if isinstance(network_event, dict):
            causal_exploration_reason = str(
                network_event.get("exploration_reason")
                or (network_event.get("reason") if progress else "")
                or ""
            )
        last_execution_evidence = {
            "streamsReturnedBefore": max(0, int(network_event.get("streams_returned_before") or 0)) if isinstance(network_event, dict) else 0,
            "streamsReturnedAfter": max(0, int(network_event.get("streams_returned_after") or 0)) if isinstance(network_event, dict) else 0,
            "streamsPlayableBefore": max(0, int(network_event.get("streams_playable_before") or 0)) if isinstance(network_event, dict) else 0,
            "streamsPlayableAfter": max(0, int(network_event.get("streams_playable_after") or 0)) if isinstance(network_event, dict) else 0,
            "identityContradictionsBefore": max(0, int(network_event.get("identity_contradictions_before") or 0)) if isinstance(network_event, dict) else 0,
            "identityContradictionsAfter": max(0, int(network_event.get("identity_contradictions_after") or 0)) if isinstance(network_event, dict) else 0,
            "explorationReason": sanitize_experiment_reason(causal_exploration_reason, limit=120),
        }
        execution_observed = bool(accepted or rejected or progress)
        causal_exercise = (
            strategy_causal_exercise_observed(
                profile, network_execution, network_execution_delta,
                failure_class=failure_class,
            )
            if execution_observed else False
        )
        if (execution_observed and success_count == 0
                and not (playable and provisional_accepted)
                and not (provisional_accepted and quick_candidate_client_parity_gap(repair, final_lab))
                and causal_exercise is not True):
            # The candidate bytes ran, but the strategy never reached the
            # evidence boundary declared by its Bloc contract. Persist the run
            # as diagnostic/inconclusive rather than poisoning negative memory.
            failures = 0
            progresses = 0
            outcome = "executed_inconclusive"
            reason = "causal_capability_not_exercised"
            if profile == "external_player_script_request_bootstrap_v1":
                # In the actual Corsflix Learning run, the selected reader
                # yielded nine inline/no-src script tags and zero external
                # candidates/fetches, although *aggregate* player telemetry
                # included other src-attribute resources. These observations
                # do not prove that the target reader owns those resources.
                # Preserve the specific evidence class for Brain/LLM rotation;
                # a failed capability exercise is not a negative repair.
                def counted(name: str) -> int:
                    value = network_execution.get(name)
                    return value if type(value) is int and value > 0 else 0
                if (
                    counted("playerExternalScriptTagsSeenCount") > 0
                    and counted("playerExternalScriptSrcMissingCount") > 0
                    and counted("playerExternalScriptCandidatesEmptyCount") > 0
                    and counted("playerExternalScriptSrcSeenCount") == 0
                    and counted("playerExternalScriptFetchAttemptedCount") == 0
                ):
                    reason = "external_script_src_unavailable_at_executed_reader_frontier"

        harness_contradiction = (
            copy.deepcopy(parent_contradiction)
            if isinstance(parent_contradiction, dict) and parent_contradiction
            else None
        )
        if harness_contradiction is not None:
            # A contradictory parent invalidates both negative and positive
            # deltas. A candidate that merely climbs from the harness's false
            # zero back to the already-playable published level is not a repair.
            success_count = 0
            failures = 0
            progresses = 0
            outcome = "executed_inconclusive"
            reason = "harness_parent_contradiction"
            causal_exercise = False

        entries.append({
            "providerId": norm(provider_id),
            "providerVersion": "*",
            "parentArtifactSha256": str(
                effective_plan.get("parentArtifactSha256") or ""
            ).strip().casefold(),
            "parentAuthority": str(
                effective_plan.get("parentAuthority") or ""
            ).strip().casefold(),
            "failureClass": failure_class,
            "signature": signature,
            "profile": profile,
            "positiveProgramFingerprint": str(
                effective_plan.get("positiveProgramFingerprint") or ""
            ).strip().casefold(),
            "strategyImplementationFingerprint": str(
                effective_plan.get("strategyImplementationFingerprint") or ""
            ).strip().casefold(),
            "llmAdvisorExperimentFingerprint": str(
                effective_plan.get("llmAdvisorExperimentFingerprint") or ""
            ).strip().casefold(),
            "llmAdvisorExperiment": validated_public_or_empty(
                effective_plan.get("llmAdvisorExperiment"),
                effective_plan.get("llmAdvisorExperimentFingerprint"),
            ),
            "llmAdvisorGuidanceKind": str(
                effective_plan.get("llmAdvisorGuidanceKind") or ""
            ).strip().casefold(),
            "llmAdvisorMetaGapGeneration": max(
                -1,
                int(
                    effective_plan["llmAdvisorMetaGapGeneration"]
                    if effective_plan.get("llmAdvisorMetaGapGeneration") is not None
                    else -1
                ),
            ),
            "experimentVariant": variant,
            "experimentGeneration": generation,
            "capabilityStrategy": str(effective_plan.get("capabilityStrategy") or "").strip().casefold(),
            "observedPipelineStage": str(effective_plan.get("observedPipelineStage") or "").strip().casefold(),
            "attempts": max(1, len(attempts)),
            "successes": success_count,
            "failures": failures,
            "consecutiveFailures": 0 if success_count else failures,
            "progresses": progresses,
            "lastOutcome": outcome,
            "lastReason": sanitize_experiment_reason(reason),
            "lastSeenAt": now,
            "lastObservedAt": now if execution_observed else "",
            "memoryRole": "fair-share-exact-experiment-ledger",
            # A generated-and-retested child is distinct from an attempt that
            # never produced executable bytes. Do not poison runtime-negative
            # memory with not_generated/profile_unavailable outcomes.
            "executionObserved": execution_observed,
            "causalExerciseObserved": causal_exercise is True,
            "generationAttemptObserved": bool(not_generated),
            "networkExecutionSummary": network_execution,
            "networkExecutionDelta": network_execution_delta,
            "lastExecutionEvidence": last_execution_evidence if execution_observed else {},
            "harnessParentContradiction": harness_contradiction is not None,
            "harnessParentContradictionEvidence": harness_contradiction or {},
        })
    return entries


def network_diagnostic_complete(
    row: dict[str, Any],
    profile: str,
) -> bool:
    """Require telemetry sufficient to prove whether the selected Bloc ran.

    Generic request/status aggregates predate role attribution. They are useful
    observations but cannot close a diagnostic for a strategy whose execution
    contract requires a role-specific request counter.
    """
    summary = sanitize_network_execution_summary(row.get("networkExecutionSummary"))
    delta = sanitize_network_execution_delta(row.get("networkExecutionDelta"))
    if "providerRequestCount" not in summary or "providerRequestDelta" not in delta:
        return False
    causal = strategy_causal_exercise_observed(
        profile, summary, delta, failure_class=row.get("failureClass"),
    )
    return isinstance(causal, bool)


def missing_network_diagnostic_negative(
    state: dict[str, Any],
    provider_id: str,
    profile: str,
) -> dict[str, Any] | None:
    """Return the newest executed negative missing causal network telemetry."""
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    rows = memory.get("entries") if isinstance(memory.get("entries"), list) else []
    provider = norm(provider_id)
    wanted_profile = str(profile or "").strip()
    candidates: list[dict[str, Any]] = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        if norm(raw.get("providerId")) != provider:
            continue
        if str(raw.get("profile") or "").strip() != wanted_profile:
            continue
        if raw.get("executionObserved") is not True:
            continue
        if str(raw.get("lastOutcome") or "") in {"not_generated", "profile_unavailable"}:
            continue
        fingerprint = str(raw.get("strategyImplementationFingerprint") or "").strip().casefold()
        if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            continue
        if network_diagnostic_complete(raw, wanted_profile):
            continue
        candidates.append(raw)
    if not candidates:
        return None
    return copy.deepcopy(sorted(
        candidates,
        key=lambda row: str(row.get("lastSeenAt") or ""),
        reverse=True,
    )[0])


def preserve_exact_script_continuation_handoff(
    handoff: dict[str, Any],
    historical_followup: dict[str, Any] | None,
    *,
    attempts_this_phase: int,
    staged_artifact_sha256: str,
) -> bool:
    """Do not regress an executed player-script frontier to an older fetch.

    This is scheduling only. The handoff MUST already have been admitted by
    current_handoff_rows; independently re-check the executed published parent,
    bounded script 2xx/zero continuation counters, provenance and publication
    flags. Historical negative memory still governs implementation selection.
    """
    if attempts_this_phase != 0 or not isinstance(handoff, dict):
        return False
    if not isinstance(historical_followup, dict):
        return False
    if str(historical_followup.get("profile") or "") not in {
        "external_player_script_request_bootstrap_v1",
        "document_request_contract_mining_v2",
        "media_response_shape_inference_v1",
    }:
        return False
    if (
        handoff.get("owner") != "LEARN" or handoff.get("status") != "pending"
        or handoff.get("sourceLane") != "FAST_REPAIR"
        or handoff.get("reason") not in {"brain-strategy-exhausted", "brain-unresolved"}
        or handoff.get("publicationAllowed") is not False
        or handoff.get("proofAuthority") is True
        or handoff.get("publicationAuthority") is True
        or handoff.get("nativePlaybackAuthority") is True
        or handoff.get("preferredProfile") != "player_response_continuation_v1"
        or handoff.get("preferredFailureClass") != "media_extraction_gap"
        or handoff.get("preferredReason") != "external_player_script_http_2xx_without_executed_continuation"
        or handoff.get("preferredSourceProfile") != "external_player_script_request_bootstrap_v1"
    ):
        return False
    digest = str(handoff.get("sourceProviderArtifactSha256") or "").strip().casefold()
    staged = str(staged_artifact_sha256 or "").strip().casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", digest) or digest != staged:
        return False
    if (
        not re.fullmatch(r"[a-f0-9]{40}", str(handoff.get("sourceCensusSha") or ""))
        or not str(handoff.get("sourceCensusRunId") or "").strip()
        or not re.fullmatch(r"[0-9]+", str(handoff.get("lastRepairRunId") or ""))
    ):
        return False
    fetched = handoff.get("preferredExternalScriptBootstrapTwoXxCount")
    continued = handoff.get("preferredPlayerContinuationRequestCount")
    return (
        type(fetched) is int and 0 < fetched <= 10000
        and type(continued) is int and continued == 0
    )


def preserve_exact_player_script_fetch_handoff(
    handoff: dict[str, Any],
    historical_followup: dict[str, Any] | None,
    *,
    attempts_this_phase: int,
    staged_artifact_sha256: str,
) -> bool:
    """Preserve an executed same-parent HTML player frontier over older debt.

    The caller only supplies current_handoff_rows-admitted evidence. Recheck
    its exact published provider bytes, provenance and observed script-resource
    gap before granting a SINGLE scheduling preference. An actually executed
    continuation successor remains stronger and must not be overridden.
    This does not bypass negative implementation memory or playback gates.
    """
    if attempts_this_phase != 0 or not isinstance(handoff, dict):
        return False
    if not isinstance(historical_followup, dict):
        return False
    if str(historical_followup.get("profile") or "") not in {
        "document_request_contract_mining_v2",
        "media_response_shape_inference_v1",
        "provider_session_bootstrap_replay_v1",
    }:
        return False
    if (
        handoff.get("owner") != "LEARN" or handoff.get("status") != "pending"
        or handoff.get("sourceLane") != "FAST_REPAIR"
        or handoff.get("reason") not in {"brain-strategy-exhausted", "brain-unresolved"}
        or handoff.get("publicationAllowed") is not False
        or handoff.get("proofAuthority") is True
        or handoff.get("publicationAuthority") is True
        or handoff.get("nativePlaybackAuthority") is True
        or handoff.get("preferredProfile") != PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
        or handoff.get("preferredFailureClass") != "media_extraction_gap"
        or handoff.get("preferredReason") != "player_html_has_unfetched_same_origin_script_resources"
        or handoff.get("preferredDeepestStage") != "player"
        or not re.fullmatch(
            r"[a-z][a-z0-9_]{0,95}",
            str(handoff.get("preferredSourceProfile") or ""),
        )
    ):
        return False
    parent = str(handoff.get("sourceProviderArtifactSha256") or "").strip().casefold()
    staged = str(staged_artifact_sha256 or "").strip().casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", parent) or parent != staged:
        return False
    if (
        not re.fullmatch(r"[a-f0-9]{40}", str(handoff.get("sourceCensusSha") or ""))
        or not str(handoff.get("sourceCensusRunId") or "").strip()
        or not re.fullmatch(r"[0-9]+", str(handoff.get("lastRepairRunId") or ""))
    ):
        return False
    resource_count = handoff.get("preferredPlayerScriptResourceCount")
    resource_delta = handoff.get("preferredPlayerScriptResourceDelta")
    successful_player = handoff.get("preferredSuccessfulPlayerResponseCount")
    script_requests = handoff.get("preferredExternalScriptBootstrapRequestCount")
    script_success = handoff.get("preferredExternalScriptBootstrapTwoXxCount")
    origins = handoff.get("preferredPlayerScriptResourceOrigins")
    return (
        type(resource_count) is int and 0 < resource_count <= 10000
        and type(resource_delta) is int and 0 < resource_delta <= resource_count
        and type(successful_player) is int and 0 < successful_player <= 100000
        and type(script_requests) is int and script_requests == 0
        and type(script_success) is int and script_success == 0
        and isinstance(origins, list) and "same_origin" in origins
        and all(isinstance(value, str) for value in origins)
    )


def fast_exact_child_successor_blocked(
    handoff: dict[str, Any],
    recreation: dict[str, Any],
    current_stage_sha256: str,
) -> bool:
    """Never run script bootstrap from a published parent lacking its player child.

    An exact Fast child is *not* inherited merely because the handoff has an
    old player marker. On regenerated byte mismatch, the Brain must first
    recover the prerequisite with its current strategy. A newly staged
    different byte program receives a new independently evaluated plan.
    """
    if not isinstance(handoff, dict):
        return False
    if handoff.get("preferredProfile") != PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE:
        return False
    original = str(handoff.get("sourceProviderArtifactSha256") or "").strip().casefold()
    expected_child = str(handoff.get("preferredSourceChildSha256") or "").strip().casefold()
    observed = str(current_stage_sha256 or "").strip().casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", original) or not re.fullmatch(r"[a-f0-9]{64}", expected_child):
        return False
    if observed != original:
        return False
    return (recreation.get("status") != "restored_sandbox_only"
            if isinstance(recreation, dict) else True)


def network_causal_followup(
    state: dict[str, Any],
    provider_id: str,
    *,
    source_profile: str = PLAYER_REQUEST_CONTRACT_PROFILE,
    failure_class: str = PLAYER_REQUEST_CONTRACT_FAILURE,
) -> dict[str, str] | None:
    """Turn sanitized executed-negative network facts into one next causal Bloc.

    This is decision evidence only. It never grants proof, playback, mutation or
    publication authority. The transition is intentionally narrow: the scripted
    request miner must have emitted real provider requests, received some 2xx
    responses, hit a 4xx-heavy surface, and observed HTML only without media.
    That shape is compatible with missing provider session/bootstrap context,
    not with a dead transport or a parser that emitted nothing.
    """
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    rows = [
        row for row in memory.get("entries") or []
        if isinstance(row, dict) and norm(row.get("providerId")) == norm(provider_id)
    ]
    wanted_failure = str(failure_class or "").strip().casefold()

    # Do not suppress the causal proposal merely because an older implementation
    # of the same profile executed. Implementation freshness belongs to the
    # planner's strategyImplementationFingerprint-aware negative memory. This is
    # essential when a Bloc evolves from session-only to resolver+V2+session:
    # the old negative remains historical evidence but cannot veto new bytes.

    candidates: list[dict[str, Any]] = []
    for row in rows:
        if str(row.get("profile") or "").strip() != str(source_profile or "").strip():
            continue
        row_failure = str(row.get("failureClass") or "").strip().casefold()
        if row_failure not in {"", wanted_failure}:
            continue
        if row.get("executionObserved") is not True:
            continue
        if str(row.get("lastOutcome") or "") not in {
            "rejected", "exploration_progress_nonpublishable",
        }:
            continue
        summary = sanitize_network_execution_summary(row.get("networkExecutionSummary"))
        delta = sanitize_network_execution_delta(row.get("networkExecutionDelta"))
        if "providerRequestCount" not in summary or "providerRequestDelta" not in delta:
            continue
        requests = int(summary.get("providerRequestCount") or 0)
        successful = int(summary.get("successfulProviderRequestCount") or 0)
        network_failures = int(summary.get("networkFailureCount") or 0)
        buckets = summary.get("statusBuckets") or {}
        four_xx = int(buckets.get("4xx") or 0)
        kinds = set(summary.get("responseKinds") or [])
        deepest = str(summary.get("deepestStage") or "none")
        request_delta = int(delta.get("providerRequestDelta") or 0)
        successful_delta = int(delta.get("successfulProviderRequestDelta") or 0)
        delta_buckets = delta.get("statusBucketDelta") or {}
        four_xx_delta = int(delta_buckets.get("4xx") or 0)
        new_kinds = set(delta.get("newResponseKinds") or [])
        if requests <= 0 or successful <= 0:
            continue
        if four_xx < max(2, successful):
            continue
        if network_failures >= requests:
            continue
        if kinds != {"html"}:
            continue
        if deepest not in {"content_lookup", "episode", "player"}:
            continue
        # The aggregate shape is only a hint. Require causal attribution to
        # the candidate: V2 must have introduced requests, successful responses
        # and additional 4xx pressure. If the parent already owned those facts,
        # session bootstrap is not justified by this experiment.
        if request_delta <= 0 or successful_delta <= 0 or four_xx_delta <= 0:
            continue
        if "media" in new_kinds:
            continue
        if new_kinds - {"html"}:
            continue
        candidates.append(row)

    if not candidates:
        return None
    source = sorted(
        candidates,
        key=lambda row: str(row.get("lastSeenAt") or ""),
        reverse=True,
    )[0]
    summary = sanitize_network_execution_summary(source.get("networkExecutionSummary"))
    return {
        "profile": SESSION_BOOTSTRAP_FOLLOWUP_PROFILE,
        "failureClass": PLAYER_REQUEST_CONTRACT_FAILURE,
        "reason": "scripted_requests_reached_html_with_4xx_pressure_session_bootstrap_untried",
        "sourceProfile": str(source_profile),
        "providerRequestCount": str(int(summary.get("providerRequestCount") or 0)),
        "successfulProviderRequestCount": str(int(summary.get("successfulProviderRequestCount") or 0)),
        "fourXxCount": str(int((summary.get("statusBuckets") or {}).get("4xx") or 0)),
        "providerRequestDelta": str(int((source.get("networkExecutionDelta") or {}).get("providerRequestDelta") or 0)),
        "successfulProviderRequestDelta": str(int((source.get("networkExecutionDelta") or {}).get("successfulProviderRequestDelta") or 0)),
        "fourXxDelta": str(int(((source.get("networkExecutionDelta") or {}).get("statusBucketDelta") or {}).get("4xx") or 0)),
        "deepestStage": str(summary.get("deepestStage") or "none"),
    }


def player_response_causal_followup(
    state: dict[str, Any],
    provider_id: str,
) -> dict[str, Any] | None:
    """Route executed sanitized player evidence through the shared causal rule."""
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    rows = [
        row for row in memory.get("entries") or []
        if isinstance(row, dict) and norm(row.get("providerId")) == norm(provider_id)
    ]
    followup = shared_player_response_followup(rows, provider_id)
    if followup is None:
        return None
    # Preserve the historical Learning API used by logs/tests while the shared
    # persistence form uses numeric bounded counters.
    for field in (
        "providerRequestCount", "successfulProviderRequestCount",
        "successfulPlayerResponseCount", "fourXxCount",
        "providerRequestDelta", "successfulProviderRequestDelta",
        "successfulPlayerResponseDelta", "fourXxDelta",
    ):
        if field in followup:
            followup[field] = str(int(followup[field]))
    return followup


def choose_causal_followup(
    state: dict[str, Any], provider_id: str,
    *, current_parent_sha256: str | None = None,
) -> dict[str, Any] | None:
    """Prefer a causally reached player-script frontier over generic 4xx debt.

    A V2 document 4xx observation can remain in persistent negative memory
    after a newer strategy reaches an executed player/script surface. A generic
    session-bootstrap hypothesis must not repeatedly hide the more specific
    installed next capability. Production selection first binds every observed
    cause to the actual current parent bytes; historical diagnostic-only calls
    may omit that optional SHA. This grants no mutation or publication authority.
    """
    if current_parent_sha256 is not None:
        # Production scheduling must never inherit a different implementation's
        # executed player/script evidence, even as a mere preferred profile.
        parent = str(current_parent_sha256 or "").strip().casefold()
        if not re.fullmatch(r"[a-f0-9]{64}", parent):
            return None
        memory = state.get("experimentMemory") if isinstance(
            state.get("experimentMemory"), dict
        ) else {}
        rows = memory.get("entries") if isinstance(memory.get("entries"), list) else []
        current_rows = [
            row for row in rows
            if isinstance(row, dict)
            and norm(row.get("providerId")) == norm(provider_id)
            and str(row.get("parentArtifactSha256") or "").strip().casefold() == parent
        ]
        if not current_rows:
            return None
        state = {**state, "experimentMemory": {**memory, "entries": current_rows}}
    player = player_response_causal_followup(state, provider_id)
    if player and player.get("profile") in {
        PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE,
        PLAYER_SCRIPT_CONTINUATION_FOLLOWUP_PROFILE,
    }:
        return player
    return network_causal_followup(state, provider_id) or player


def format_causal_followup_log(provider_id: str, followup: dict[str, Any]) -> str:
    """Log the allowed causal schema without assuming every Bloc owns 4xx data.

    Transport/session follow-ups expose 4xx counters; the executed external
    player-script successor does not. Missing evidence is *unobserved*, never
    fabricated as zero. Logging must not crash or expose raw URL/body fields.
    """
    def counter(key: str) -> str:
        value = followup.get(key)
        if value is None:
            return "unobserved"
        number = _strict_integer_telemetry(value)
        if number is None:
            return "unobserved"
        return str(max(0, min(number, 100000)))

    def token(key: str) -> str:
        value = str(followup.get(key) or "none").strip().casefold()
        return value if re.fullmatch(r"[a-z][a-z0-9_]{0,95}", value) else "unknown"

    return (
        "FIELD_BRAIN_NETWORK_CAUSAL_FOLLOWUP "
        f"provider={norm(provider_id)} "
        f"source_profile={token('sourceProfile')} "
        f"profile={token('profile')} "
        f"failure={token('failureClass')} "
        f"requests={counter('providerRequestCount')} "
        f"successful={counter('successfulProviderRequestCount')} "
        f"four_xx={counter('fourXxCount')} "
        f"request_delta={counter('providerRequestDelta')} "
        f"successful_delta={counter('successfulProviderRequestDelta')} "
        f"four_xx_delta={counter('fourXxDelta')} "
        f"player_success={counter('successfulPlayerResponseCount')} "
        f"external_script_2xx={counter('externalScriptBootstrapTwoXxCount')} "
        f"continuation_requests={counter('playerContinuationRequestCount')} "
        f"deepest={token('deepestStage')} "
        f"reason={token('reason')} "
        "proof_authority=false publication=false"
    )


def exact_force_learning_followups(
    report: dict[str, Any],
    staged_candidates: dict[str, dict[str, Any]],
    repair_providers: set[str],
) -> dict[str, dict[str, Any]]:
    """Admit a persisted FORCE frontier only for the exact *current* parent bytes.

    This supplies scheduling evidence, never validation or mutation authority.
    A generic Learning run must not trust a previous FORCE summary just because
    it names the same provider: verify generated and exploratory byte identities,
    same-parent materialization, the currently repairable census, and bounded
    sanitized player-response deltas. No request URLs or private data are read.
    """
    if not isinstance(report, dict) or int(report.get("acceptedRepairCount") or 0) != 0:
        return {}
    source = report.get("experienceMemory")
    if not isinstance(source, dict):
        return {}
    run_id = str(source.get("sourceRunId") or "")
    source_sha = str(source.get("sourceSha") or "").casefold()
    if not re.fullmatch(r"[0-9]{8,18}-pre-repair", run_id):
        return {}
    if not re.fullmatch(r"[0-9a-f]{40}", source_sha):
        return {}
    if str(report.get("sourceCensusRunId") or "") != run_id:
        return {}
    selected = {norm(value) for value in report.get("selectedProviders") or []}
    deferred = {norm(value) for value in report.get("deferredLearningProviders") or []}
    handoffs = report.get("learningPreferredHandoffs")
    if not isinstance(handoffs, dict):
        return {}

    admitted: dict[str, dict[str, Any]] = {}
    for key, raw in handoffs.items():
        provider = norm(key)
        candidate = staged_candidates.get(provider)
        if (provider not in selected or provider not in deferred
                or provider not in repair_providers
                or not isinstance(candidate, dict)
                or not isinstance(raw, dict)
                or raw.get("proofAuthority") is not False
                or raw.get("publicationAuthority") is not False):
            continue
        parent_sha = str(candidate.get("sha256") or "").casefold()
        if not re.fullmatch(r"[0-9a-f]{64}", parent_sha):
            continue
        metadata = sanitize_followup_metadata(raw)
        if (not metadata or metadata.get("deepestStage") != "player"
                or metadata.get("failureClass") != "media_extraction_gap"
                or int(metadata.get("providerRequestDelta") or 0) <= 0
                or int(metadata.get("successfulProviderRequestDelta") or 0) <= 0
                or int(metadata.get("successfulPlayerResponseDelta") or 0) <= 0
                or int(metadata.get("successfulPlayerResponseCount") or 0) <= 0):
            continue

        # The report must bind its preferred follow-up to one actually generated
        # candidate and its matching nonpublishable exploration, not a profile
        # label or a stale provider observation from another parent.
        exact_generated: set[str] = set()
        exact_progress: set[str] = set()
        for wave in report.get("waves") or []:
            if not isinstance(wave, dict):
                continue
            for batch in wave.get("batches") or []:
                if not isinstance(batch, dict) or norm(provider) not in {
                    norm(value) for value in batch.get("providers") or []
                }:
                    continue
                if batch.get("causalProgressObserved") is not True:
                    continue
                brain = batch.get("brain") or {}
                if not isinstance(brain, dict):
                    continue
                confirmed = sanitize_followup_metadata(
                    (brain.get("learningPreferredHandoffs") or {}).get(provider)
                )
                if confirmed != metadata:
                    continue
                for row in brain.get("attemptDiagnostics") or []:
                    if not isinstance(row, dict) or norm(row.get("provider")) != provider:
                        continue
                    digest = str(row.get("repairSha256") or "").casefold()
                    if not re.fullmatch(r"[0-9a-f]{64}", digest):
                        continue
                    if (str(row.get("phase") or "") == "attempts"
                            and str(row.get("status") or "") == "generated"
                            and str(row.get("parentSha256") or "").casefold() == parent_sha
                            and str(row.get("profile") or "") == metadata.get("sourceProfile")):
                        exact_generated.add(digest)
                    if (str(row.get("phase") or "") == "exploration_progress"
                            and str(row.get("profile") or "") == metadata.get("sourceProfile")):
                        exact_progress.add(digest)
        if not exact_generated.intersection(exact_progress):
            continue
        admitted[provider] = {
            **metadata,
            "sourceRepairRunId": run_id.split("-", 1)[0],
            "parentArtifactSha256": parent_sha,
        }
    return admitted



def seed_exact_force_repair_negative(
    state: dict[str, Any],
    repair_memory: dict[str, Any],
    provider_id: str,
    exact_force: dict[str, Any] | None,
) -> tuple[dict[str, Any], bool]:
    """Import one exact Repair negative into Learning for telemetry backfill only.

    Generic Repair memory is intentionally *not* merged into Learning. The seed
    must bind the admitted FORCE provider, source implementation, exact current
    parent digest and source Repair run. The row is re-sanitized through the
    public Learning-memory contract before it can enter phase state.
    """
    if not isinstance(exact_force, dict) or not isinstance(repair_memory, dict):
        return state, False
    provider = norm(provider_id)
    profile = str(exact_force.get("sourceProfile") or "").strip().casefold()
    parent_sha = str(exact_force.get("parentArtifactSha256") or "").strip().casefold()
    source_run = str(exact_force.get("sourceRepairRunId") or "").strip()
    if (
        not provider
        or not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile)
        or not re.fullmatch(r"[0-9a-f]{64}", parent_sha)
        or not source_run.isdigit()
    ):
        return state, False

    matches: list[dict[str, Any]] = []
    for raw in repair_memory.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        if (
            norm(raw.get("providerId")) != provider
            or str(raw.get("profile") or "").strip().casefold() != profile
            or str(raw.get("parentArtifactSha256") or "").strip().casefold() != parent_sha
            or str(raw.get("lastObservedRunId") or "").strip() != source_run
            or raw.get("executionObserved") is not True
            or str(raw.get("lastOutcome") or "") not in {
                "rejected", "exploration_progress_nonpublishable",
            }
        ):
            continue
        safe = sanitize_learning_experiment(raw)
        if not isinstance(safe, dict):
            continue
        fingerprint = str(safe.get("strategyImplementationFingerprint") or "").strip().casefold()
        if not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            continue
        matches.append(safe)
    if len(matches) != 1:
        return state, False

    output = copy.deepcopy(state) if isinstance(state, dict) else {}
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    memory = output.get("experimentMemory")
    if not isinstance(memory, dict):
        memory = {"schemaVersion": 1, "entries": []}
        output["experimentMemory"] = memory
    rows = [
        copy.deepcopy(row)
        for row in memory.get("entries") or []
        if isinstance(row, dict)
    ]
    seed = matches[0]
    seed_key = _phase_experiment_key(seed)
    existing = [row for row in rows if _phase_experiment_key(row) == seed_key]
    if existing:
        return output, False
    rows.append(seed)
    memory["entries"] = rows
    memory["schemaVersion"] = max(1, int(memory.get("schemaVersion") or 1))
    return output, True


def diagnostic_replay_profile(
    preferred_profile: str,
    exact_force: dict[str, Any] | None,
    attempts_this_phase: int,
) -> str:
    """Replay the exact executed source Bloc when FORCE telemetry is missing.

    The FORCE handoff's `profile` is the *next* suggested strategy. Its
    `sourceProfile` is the implementation that actually generated the
    execution frontier and therefore owns any missing network telemetry.
    """
    fallback = str(preferred_profile or "").strip().casefold()
    if attempts_this_phase != 0 or not isinstance(exact_force, dict):
        return fallback
    source = str(exact_force.get("sourceProfile") or "").strip().casefold()
    if re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", source):
        return source
    return fallback


def diagnostic_replay_failure_class(
    target: dict[str, Any],
    exact_force: dict[str, Any] | None,
    diagnostic_profile: str,
    preferred_failure_class: str = "",
    causal_failure_class: str = "",
) -> str:
    """Use the admitted FORCE frontier class for its exact source replay.

    The historical Repair row intentionally keeps the class observed when it
    was created. A later exact-parent FORCE handoff can refine that causal
    frontier (for example search -> media extraction) without rewriting history.
    """
    source = (
        str(exact_force.get("sourceProfile") or "").strip().casefold()
        if isinstance(exact_force, dict) else ""
    )
    force_failure = (
        str(exact_force.get("failureClass") or "").strip().casefold()
        if isinstance(exact_force, dict) else ""
    )
    profile = str(diagnostic_profile or "").strip().casefold()
    if (
        source == profile
        and re.fullmatch(r"[a-z][a-z0-9_]{1,63}", force_failure)
    ):
        return force_failure
    fallback = str(
        target.get("failureClass")
        or preferred_failure_class
        or causal_failure_class
        or "media_extraction_gap"
    ).strip().casefold()
    return fallback if re.fullmatch(r"[a-z][a-z0-9_]{1,63}", fallback) else "media_extraction_gap"


def exact_force_source_causal_exercise(
    state: dict[str, Any],
    provider_id: str,
    exact_force: dict[str, Any] | None,
) -> bool | None:
    """Return role-attributed exercise for the exact FORCE source experiment.

    The successor handoff is valid only when its source implementation has been
    causally exercised on the exact parent/run. Generic provider traffic and a
    historical execution flag are deliberately insufficient.
    """
    if not isinstance(state, dict) or not isinstance(exact_force, dict):
        return None
    provider = norm(provider_id)
    profile = str(exact_force.get("sourceProfile") or "").strip().casefold()
    parent_sha = str(exact_force.get("parentArtifactSha256") or "").strip().casefold()
    source_run = str(exact_force.get("sourceRepairRunId") or "").strip()
    if (
        not provider
        or not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile)
        or not re.fullmatch(r"[0-9a-f]{64}", parent_sha)
        or not source_run.isdigit()
    ):
        return None
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    verdicts: set[bool] = set()
    matched = 0
    for row in memory.get("entries") or []:
        if not isinstance(row, dict):
            continue
        if (
            norm(row.get("providerId")) != provider
            or str(row.get("profile") or "").strip().casefold() != profile
            or str(row.get("parentArtifactSha256") or "").strip().casefold() != parent_sha
            or str(row.get("lastObservedRunId") or "").strip() != source_run
            or row.get("executionObserved") is not True
        ):
            continue
        matched += 1
        summary = sanitize_network_execution_summary(row.get("networkExecutionSummary"))
        delta = sanitize_network_execution_delta(row.get("networkExecutionDelta"))
        verdict = strategy_causal_exercise_observed(
            profile, summary, delta, failure_class=row.get("failureClass"),
        )
        if isinstance(verdict, bool):
            verdicts.add(verdict)
    if matched != 1 or len(verdicts) != 1:
        return None
    return next(iter(verdicts))


def exact_force_source_successor_authorized(
    state: dict[str, Any],
    provider_id: str,
    exact_force: dict[str, Any] | None,
) -> bool | None:
    """Return stricter successor authority for one exact FORCE source row."""
    if not isinstance(state, dict) or not isinstance(exact_force, dict):
        return None
    provider = norm(provider_id)
    profile = str(exact_force.get("sourceProfile") or "").strip().casefold()
    parent_sha = str(exact_force.get("parentArtifactSha256") or "").strip().casefold()
    source_run = str(exact_force.get("sourceRepairRunId") or "").strip()
    if (
        not provider
        or not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile)
        or not re.fullmatch(r"[0-9a-f]{64}", parent_sha)
        or not source_run.isdigit()
    ):
        return None
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    verdicts: set[bool] = set()
    matched = 0
    for row in memory.get("entries") or []:
        if not isinstance(row, dict):
            continue
        if (
            norm(row.get("providerId")) != provider
            or str(row.get("profile") or "").strip().casefold() != profile
            or str(row.get("parentArtifactSha256") or "").strip().casefold() != parent_sha
            or str(row.get("lastObservedRunId") or "").strip() != source_run
            or row.get("executionObserved") is not True
        ):
            continue
        matched += 1
        summary = sanitize_network_execution_summary(row.get("networkExecutionSummary"))
        delta = sanitize_network_execution_delta(row.get("networkExecutionDelta"))
        verdict = strategy_successor_handoff_authorized(
            profile, summary, delta, failure_class=row.get("failureClass"),
        )
        if isinstance(verdict, bool):
            verdicts.add(verdict)
    if matched != 1 or len(verdicts) != 1:
        return None
    return next(iter(verdicts))


def diagnostic_replay_memory(
    state: dict[str, Any],
    target: dict[str, Any],
) -> dict[str, Any]:
    """Mask one exact executed implementation only inside a diagnostic child."""
    output = copy.deepcopy(state)
    memory = output.get("experimentMemory") if isinstance(output.get("experimentMemory"), dict) else {}
    rows = memory.get("entries") if isinstance(memory.get("entries"), list) else []
    provider = norm(target.get("providerId"))
    profile = str(target.get("profile") or "").strip()
    fingerprint = str(target.get("strategyImplementationFingerprint") or "").strip().casefold()
    memory["entries"] = [
        row for row in rows
        if not (
            isinstance(row, dict)
            and norm(row.get("providerId")) == provider
            and str(row.get("profile") or "").strip() == profile
            and str(row.get("strategyImplementationFingerprint") or "").strip().casefold() == fingerprint
            and row.get("executionObserved") is True
        )
    ]
    output["experimentMemory"] = memory
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    return output


def repair_network_execution_summary(
    repair: dict[str, Any],
    profile: str,
) -> dict[str, Any]:
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    matches: list[dict[str, Any]] = []
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for kind in ("accepted", "exploration_progress", "rejected"):
            for event in round_row.get(kind) or []:
                if not isinstance(event, dict):
                    continue
                if str(event.get("profile") or "").strip() != str(profile or "").strip():
                    continue
                summary = sanitize_network_execution_summary(event.get("network_execution"))
                if "providerRequestCount" in summary:
                    matches.append(summary)
    return matches[-1] if matches else {}


def repair_network_execution_delta(
    repair: dict[str, Any],
    profile: str,
) -> dict[str, Any]:
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    matches: list[dict[str, Any]] = []
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for kind in ("accepted", "exploration_progress", "rejected"):
            for event in round_row.get(kind) or []:
                if not isinstance(event, dict):
                    continue
                if str(event.get("profile") or "").strip() != str(profile or "").strip():
                    continue
                delta = sanitize_network_execution_delta(event.get("network_execution_delta"))
                if "providerRequestDelta" in delta:
                    matches.append(delta)
    return matches[-1] if matches else {}


def diagnostic_network_backfill_entry(
    target: dict[str, Any],
    plan: dict[str, Any],
    summary: dict[str, Any],
    delta: dict[str, Any],
) -> dict[str, Any] | None:
    """Update telemetry only; never change the historical experiment verdict."""
    target_fp = str(target.get("strategyImplementationFingerprint") or "").strip().casefold()
    plan_fp = str(plan.get("strategyImplementationFingerprint") or "").strip().casefold()
    if not re.fullmatch(r"[0-9a-f]{64}", target_fp) or plan_fp != target_fp:
        return None
    safe = sanitize_network_execution_summary(summary)
    if "providerRequestCount" not in safe:
        return None
    safe_delta = sanitize_network_execution_delta(delta)
    if "providerRequestDelta" not in safe_delta:
        return None
    causal_exercise = strategy_causal_exercise_observed(
        target.get("profile"), safe, safe_delta,
        failure_class=target.get("failureClass"),
    )
    if not isinstance(causal_exercise, bool):
        # A replay that still cannot tell whether the selected Bloc actually
        # emitted its contract-specific request is not a complete backfill.
        return None
    row = copy.deepcopy(target)
    row["networkExecutionSummary"] = safe
    row["networkExecutionDelta"] = safe_delta
    row["causalExerciseObserved"] = causal_exercise
    # The replay enriches an already-counted experiment; counters, outcome and
    # timestamps remain byte-for-byte those of the historical row.
    return row


def _phase_experiment_key(row: dict[str, Any]) -> tuple[Any, ...]:
    """Match exact experiment identity, including parent bytes and LLM program.

    A negative belongs to the parent bytes it actually mutated. Without that
    boundary, a reconstruction/harness experiment can poison later execution
    against different production bytes.
    """
    return (
        norm(row.get("providerId")),
        str(row.get("providerVersion") or "*").strip() or "*",
        str(row.get("parentArtifactSha256") or "").strip().casefold(),
        str(row.get("parentAuthority") or "").strip().casefold(),
        str(row.get("failureClass") or "").strip(),
        str(row.get("signature") or "").strip(),
        str(row.get("profile") or "").strip(),
        str(row.get("positiveProgramFingerprint") or "").strip().casefold(),
        str(row.get("strategyImplementationFingerprint") or "").strip().casefold(),
        str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold(),
        max(0, int(row.get("experimentVariant") or 0)),
        max(1, int(row.get("experimentGeneration") or 1)),
    )


def _learning_memory_capacity() -> int:
    """Use the same bounded negative-memory budget in Learning and Repair."""
    policy_path = ROOT / "engine_v2" / "config" / "brain-policy.json"
    try:
        policy = json.loads(policy_path.read_text(encoding="utf-8"))
        production = policy.get("production") if isinstance(policy, dict) else {}
        memory = production.get("negativeExperimentMemory") if isinstance(production, dict) else {}
        return max(1, min(20000, int(memory.get("maxEntries") or 1000)))
    except (OSError, ValueError, TypeError, OverflowError, AttributeError):
        return 1000


def apply_diagnostic_network_backfill(
    state: dict[str, Any],
    backfill: dict[str, Any],
) -> dict[str, Any]:
    """Attach telemetry to one existing experiment without changing counters."""
    output = copy.deepcopy(state) if isinstance(state, dict) else {}
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    memory = output.get("experimentMemory")
    if not isinstance(memory, dict):
        raise ValueError("diagnostic backfill requires existing experiment memory")
    rows = memory.get("entries")
    if not isinstance(rows, list):
        raise ValueError("diagnostic backfill requires existing experiment entries")
    key = _phase_experiment_key(backfill)
    safe = sanitize_network_execution_summary(backfill.get("networkExecutionSummary"))
    safe_delta = sanitize_network_execution_delta(backfill.get("networkExecutionDelta"))
    has_summary = "providerRequestCount" in safe
    has_delta = "providerRequestDelta" in safe_delta
    if not has_summary and not has_delta:
        raise ValueError("diagnostic backfill requires sanitized network telemetry or delta")
    matched = 0
    for row in rows:
        if not isinstance(row, dict) or _phase_experiment_key(row) != key:
            continue
        # Absolute telemetry and candidate-minus-parent delta may arrive in
        # separate diagnostic passes. Neither is a new experiment attempt.
        if has_summary:
            row["networkExecutionSummary"] = copy.deepcopy(safe)
        if has_delta:
            row["networkExecutionDelta"] = copy.deepcopy(safe_delta)
        causal_exercise = backfill.get("causalExerciseObserved")
        if isinstance(causal_exercise, bool):
            row["causalExerciseObserved"] = causal_exercise
        matched += 1
    if matched != 1:
        raise ValueError(
            f"diagnostic backfill must match exactly one historical experiment, matched={matched}"
        )
    return output


def merge_phase_learning_state(
    state: dict[str, Any],
    entries: list[dict[str, Any]],
    *,
    max_entries: int | None = None,
) -> dict[str, Any]:
    """Feed exact experiment outcomes to the next attempt without publishing them."""
    output = copy.deepcopy(state) if isinstance(state, dict) else {}
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    memory = output.get("experimentMemory")
    if not isinstance(memory, dict):
        memory = {"schemaVersion": 1, "entries": []}
        output["experimentMemory"] = memory
    corrected = scrub_legacy_provisional_positive_memory(output)
    output = corrected
    memory = output["experimentMemory"]
    rows = [
        copy.deepcopy(row)
        for row in memory.get("entries") or []
        if isinstance(row, dict)
    ]
    by_key = {_phase_experiment_key(row): row for row in rows}

    for raw in entries:
        if not isinstance(raw, dict):
            continue
        row = copy.deepcopy(raw)
        key = _phase_experiment_key(row)
        current = by_key.get(key)
        if current is None:
            rows.append(row)
            by_key[key] = row
            continue

        new_successes = max(0, int(row.get("successes") or 0))
        new_failures = max(0, int(row.get("failures") or 0))
        current["attempts"] = max(0, int(current.get("attempts") or 0)) + max(1, int(row.get("attempts") or 1))
        current["successes"] = max(0, int(current.get("successes") or 0)) + new_successes
        current["failures"] = max(0, int(current.get("failures") or 0)) + new_failures
        current["progresses"] = max(0, int(current.get("progresses") or 0)) + max(0, int(row.get("progresses") or 0))
        current["consecutiveFailures"] = (
            0
            if new_successes > 0
            else max(0, int(current.get("consecutiveFailures") or 0)) + new_failures
        )
        # Preserve genuine executed-negative authority if a later phase only
        # failed to generate bytes for this same fingerprint. Conversely, an
        # old not_generated row with executionObserved=true was never executed.
        nonexecuted_outcomes = {"not_generated", "profile_unavailable"}
        prior_executed = (
            current.get("executionObserved") is True
            and str(current.get("lastOutcome") or "") not in nonexecuted_outcomes
        )
        incoming_executed = (
            row.get("executionObserved") is True
            and str(row.get("lastOutcome") or "") not in nonexecuted_outcomes
        )
        merge_observation_fields(
            current, row, prior_executed=prior_executed,
            incoming_executed=incoming_executed,
        )
        current["executionObserved"] = prior_executed or incoming_executed
        current["generationAttemptObserved"] = (
            current.get("generationAttemptObserved") is True
            or row.get("generationAttemptObserved") is True
            or str(row.get("lastOutcome") or "") == "not_generated"
        )

    limit = max(1, min(20000, int(max_entries if max_entries is not None else _learning_memory_capacity())))
    # Dropping oldest rows before provider-aware selection lets busy cohorts
    # evict the only executed negative proof for a new hub. Keep smaller
    # wave histories in their original order; compact only on overflow.
    memory["entries"] = (
        select_bounded_negative_memory(rows, limit=limit, minimum_per_provider=12)
        if len(rows) > limit else rows
    )
    memory["schemaVersion"] = max(1, int(memory.get("schemaVersion") or 1))
    return output


def merge_phase_family_skill_priors(
    state: dict[str, Any],
    entries: list[dict[str, Any]],
    family_context: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Feed a validated family success to later siblings in the same phase.

    This is hypothesis ordering only. It grants neither publication nor
    provider-mutation authority and is consumed through the same ordinary
    current-byte planner/Lab gates as durable learned skills.
    """
    output = copy.deepcopy(state) if isinstance(state, dict) else {}
    output["publicationAllowed"] = False
    output["productionWritesAllowed"] = False
    skills = output.get("learnedSkills")
    if not isinstance(skills, dict):
        skills = {}
        output["learnedSkills"] = skills

    for row in entries:
        if not isinstance(row, dict):
            continue
        failure = str(row.get("failureClass") or "").strip()
        profile = str(row.get("profile") or "").strip()
        strategy = str(row.get("capabilityStrategy") or "").strip().casefold()
        provider = norm(row.get("providerId"))
        successes = max(0, int(row.get("successes") or 0))
        failures = max(0, int(row.get("failures") or 0))
        if (
            not failure or not profile or not strategy or not provider
            or strategy in {"unknown", "none", "not-applicable"}
        ):
            continue
        context = (family_context or {}).get(provider) or {}
        group_id = str(context.get("groupId") or f"provider-local:{provider}").strip()
        group_hash = hashlib.sha256(group_id.encode("utf-8")).hexdigest()[:16]
        family_members = unique([
            norm(value)
            for value in context.get("members") or [provider]
            if norm(value)
        ])
        key = f"{failure}:{profile}:family:{group_hash}"
        current = skills.get(key)
        if not isinstance(current, dict):
            if successes <= 0:
                continue
            current = {
                "id": key,
                "failureClass": failure,
                "profile": profile,
                "actions": [
                    f"replay validated {profile} family hypothesis under current-byte gates"
                ],
                "capabilities": [],
                "providers": [],
                "signatures": [],
                "capabilityStrategies": [strategy],
                "observedPipelineStages": [],
                "familyPriorOnly": True,
                "familyKeyHash": group_hash,
                "familyEligibleProviders": family_members[:96],
                "successCount": 0,
                "failureCount": 0,
                "validated": True,
                "confidence": 0.0,
                "maturity": "experimental",
                "autoApply": False,
                "source": "phase-family-prior",
            }
            skills[key] = current

        providers = {
            norm(value) for value in current.get("providers") or [] if norm(value)
        }
        providers.add(provider)
        current["providers"] = sorted(providers)[:96]
        current["familyPriorOnly"] = True
        current["familyKeyHash"] = group_hash
        current["familyEligibleProviders"] = family_members[:96]
        signature = str(row.get("signature") or "").strip()
        if signature:
            current["signatures"] = sorted({
                *[str(value) for value in current.get("signatures") or [] if str(value)],
                signature,
            })[:96]
        stage = str(row.get("observedPipelineStage") or "").strip().casefold()
        if stage:
            current["observedPipelineStages"] = sorted({
                *[str(value).casefold() for value in current.get("observedPipelineStages") or [] if str(value)],
                stage,
            })[:24]
        current["capabilityStrategies"] = [strategy]
        current["successCount"] = max(0, int(current.get("successCount") or 0)) + successes
        current["failureCount"] = max(0, int(current.get("failureCount") or 0)) + failures
        total = int(current["successCount"]) + int(current["failureCount"])
        current["confidence"] = round(int(current["successCount"]) / max(1, total), 4)
        # Phase-local maturity is intentionally conservative; durable Learning
        # recomputes policy maturity again before cross-run transfer.
        current["maturity"] = (
            "candidate" if int(current["successCount"]) >= 2 else "experimental"
        )
        current["autoApply"] = False
    return output


def merge_wave_experiment_entries(
    state: dict[str, Any],
    provider_entries: list[list[dict[str, Any]]],
    *,
    max_entries: int | None = None,
) -> dict[str, Any]:
    """Merge isolated provider evidence deterministically at a causal-wave barrier.

    Concurrent workers must never write shared Learning state directly. Each
    worker returns sanitized experiment rows; the barrier sorts those rows by
    their exact experiment identity and reuses the canonical phase-memory merge.
    """
    rows = [
        copy.deepcopy(row)
        for group in provider_entries
        for row in group
        if isinstance(row, dict)
    ]
    rows.sort(key=_phase_experiment_key)
    return merge_phase_learning_state(state, rows, max_entries=max_entries)


def should_continue_evolved_frontier(
    plan: dict[str, Any],
    attempts_this_phase: int,
    *,
    max_attempts: int = 3,
) -> bool:
    """Use the remaining fair-share slice to cross the g5 -> evolved-strategy boundary."""
    if not (
        1 <= int(attempts_this_phase) < max(2, int(max_attempts))
        and isinstance(plan, dict)
        and str(plan.get("action") or "") == "probe-targeted-repair"
        and bool([value for value in plan.get("allowedProfiles") or [] if str(value).strip()])
    ):
        return False

    if (
        str(plan.get("repairType") or "") == "evolved_strategy"
        and str(plan.get("learningDisposition") or "") == "execute_bounded_evolved_strategy"
    ):
        return True

    # The report returned by a sandbox attempt describes the strategy that just
    # ran. The next post-g5 strategy is only visible after that exact g5 failure
    # is merged into phase-learning-state.json. Allow one bounded continuation
    # at the explicit final Learning generation so the next sandbox process can
    # actually cross the boundary instead of stopping after merely proving g5.
    variant = max(0, int(plan.get("experimentVariant") or 0))
    generation = max(1, int(plan.get("experimentGeneration") or 1))
    generation_limit = max(0, int(plan.get("experimentGenerationLimit") or 0))
    return (
        variant == 4
        and generation_limit >= 3
        and generation >= generation_limit
        and plan.get("experimentExhausted") is not True
    )


def should_continue_bounded_oracle(
    plan: dict[str, Any],
    attempts_this_phase: int,
    *,
    isolated_oracle: bool,
    max_attempts: int = 3,
    last_attempt_causal_progress: bool = False,
) -> bool:
    """Spend an isolated family's oracle slice on bounded distinct hypotheses.

    Multi-provider/fanout phases still rotate after one ordinary experiment.
    An isolated oracle normally consumes up to three attempts. If—and only if—
    attempt three produced an actual causal exploration frontier, reserve one
    final convergence attempt so phase memory can execute the newly unlocked
    successor in the same workflow. There is never a fifth attempt.
    """
    base_limit = max(2, int(max_attempts))
    convergence_attempt = bool(
        isolated_oracle
        and last_attempt_causal_progress
        and int(attempts_this_phase) >= base_limit
    )
    effective_limit = base_limit + (1 if convergence_attempt else 0)
    if should_continue_evolved_frontier(
        plan,
        attempts_this_phase,
        max_attempts=effective_limit,
    ):
        return True
    if not isolated_oracle:
        return False
    if not (
        1 <= int(attempts_this_phase) < effective_limit
        and isinstance(plan, dict)
        and str(plan.get("action") or "") == "probe-targeted-repair"
        and bool([value for value in plan.get("allowedProfiles") or [] if str(value).strip()])
        and plan.get("experimentExhausted") is not True
    ):
        return False
    return True


def no_executable_mechanism_identity(
    plan: dict[str, Any],
    repair: dict[str, Any],
) -> tuple[str, ...]:
    """Recognize the same *unexecutable method* across ordinal-only variants.

    Isolated Learning deliberately tests distinct variants after a generated
    negative. A different v1/v2 ordinal, however, cannot by itself create
    executable JS when the same method matched zero runtime profiles. The
    original anti-loop identity included variant/generation, allowing repeated
    identical non-executions (Kurage: three iterations, zero generated bytes).
    This narrower, within-run guard only covers known structured method IDs;
    different strategy implementation, advisor fingerprint, source parent or
    actual executable candidate remains eligible. It cannot confer repair
    authority or erase the attempted generation history.
    """
    if not isinstance(plan, dict) or not isinstance(repair, dict):
        return ()
    if repair.get("attemptedProfiles"):
        return ()
    methods = repair.get("attemptedMethods")
    if not isinstance(methods, list) or not methods or len(methods) > 16:
        return ()
    canonical: list[str] = []
    for value in methods:
        if not isinstance(value, str):
            return ()
        match = re.fullmatch(
            r"([a-z0-9._-]{1,96})\|([a-f0-9]{12,64})\|"
            r"g[1-9][0-9]{0,2}\|v[0-9]{1,3}\|"
            r"([a-z0-9_,.-]{1,150})",
            value.strip().casefold(),
        )
        if match is None:
            return ()
        canonical.append("|".join(match.groups()))
    allowed = plan.get("allowedProfiles")
    if not isinstance(allowed, list):
        return ()
    return (
        str(plan.get("failureClass") or "").casefold(),
        str(plan.get("signature") or "").casefold(),
        str(plan.get("parentArtifactSha256") or "").casefold(),
        ",".join(sorted({str(x).casefold() for x in allowed if isinstance(x, str)})),
        str(plan.get("strategyImplementationFingerprint") or "").casefold(),
        str(plan.get("llmAdvisorExperimentFingerprint") or "").casefold(),
        str(plan.get("positiveProgramFingerprint") or "").casefold(),
        *sorted(set(canonical)),
    )


def learning_attempt_identity(
    plan: dict[str, Any],
    repair: dict[str, Any],
) -> tuple[str, ...]:
    """Exact bounded-loop identity; profile/method names alone are not enough."""
    if not isinstance(plan, dict):
        return ()
    profiles = tuple(
        sorted(
            str(value).strip().casefold()
            for value in (repair.get("attemptedProfiles") or plan.get("allowedProfiles") or [])
            if str(value).strip()
        )
    )
    methods = tuple(
        sorted(
            str(value).strip().casefold()
            for value in repair.get("attemptedMethods") or []
            if str(value).strip()
        )
    )
    signature = str(plan.get("signature") or "").strip().casefold()
    variant = str(max(0, int(plan.get("experimentVariant") or 0)))
    generation = str(max(1, int(plan.get("experimentGeneration") or 1)))
    strategy_fp = str(plan.get("strategyImplementationFingerprint") or "").strip().casefold()
    llm_fp = str(plan.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
    positive_fp = str(plan.get("positiveProgramFingerprint") or "").strip().casefold()
    if not profiles and not methods:
        return ()
    return (
        signature,
        variant,
        generation,
        "|".join(profiles),
        "|".join(methods),
        strategy_fp,
        llm_fp,
        positive_fp,
    )


def interleave(retries: list[str], pending: list[str]) -> list[str]:
    """Retry unresolved work without starving unseen providers."""
    retries = list(retries)
    pending = list(pending)
    out: list[str] = []
    while retries or pending:
        if retries:
            out.append(retries.pop(0))
        for _ in range(2):
            if pending:
                out.append(pending.pop(0))
    return unique(out)


def causal_batch_round_robin(
    order: list[str],
    batch_plan: dict[str, Any],
) -> tuple[list[str], list[str]]:
    """Visit one provider per causal batch before siblings from the same batch.

    This does not skip providers or transfer unverified fixes. It only changes
    investigation order so a strategy learned on the first member of a causal
    family is available in memory before the next member is explored.
    """
    groups = batch_plan.get("groups") if isinstance(batch_plan.get("groups"), list) else []
    provider_group: dict[str, str] = {}
    for row in groups:
        if not isinstance(row, dict):
            continue
        group_id = str(row.get("groupId") or "").strip()
        if not group_id:
            continue
        for value in row.get("providers") or []:
            provider = norm(value)
            if provider and provider not in provider_group:
                provider_group[provider] = group_id

    buckets: dict[str, list[str]] = {}
    group_order: list[str] = []
    for provider in unique(order):
        group_id = provider_group.get(provider) or f"provider-local:{provider}"
        if group_id not in buckets:
            buckets[group_id] = []
            group_order.append(group_id)
        buckets[group_id].append(provider)

    out: list[str] = []
    while True:
        progressed = False
        for group_id in group_order:
            bucket = buckets[group_id]
            if bucket:
                out.append(bucket.pop(0))
                progressed = True
        if not progressed:
            break
    return unique(out), group_order

def causal_family_context(batch_plan: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Map each provider to its exact current causal group and siblings."""
    out: dict[str, dict[str, Any]] = {}
    groups = batch_plan.get("groups") if isinstance(batch_plan.get("groups"), list) else []
    for row in groups:
        if not isinstance(row, dict):
            continue
        group_id = str(row.get("groupId") or "").strip()
        members = unique([
            norm(value) for value in row.get("providers") or [] if norm(value)
        ])
        if not group_id or not members:
            continue
        context = {"groupId": group_id, "members": members}
        for provider in members:
            out.setdefault(provider, context)
    return out


def causal_family_waves(
    order: list[str],
    batch_plan: dict[str, Any],
    *,
    max_parallel: int = 4,
) -> list[list[str]]:
    """Build safe Learning waves with at most one provider per causal family.

    Families are causal memory barriers: siblings from one family must see the
    evidence produced by an earlier sibling. Different families may eventually
    execute in parallel from the same read-only phase-memory snapshot, then
    merge sanitized evidence at the wave barrier.
    """
    groups = batch_plan.get("groups") if isinstance(batch_plan.get("groups"), list) else []
    provider_group: dict[str, str] = {}
    for row in groups:
        if not isinstance(row, dict):
            continue
        group_id = str(row.get("groupId") or "").strip()
        if not group_id:
            continue
        for value in row.get("providers") or []:
            provider = norm(value)
            if provider and provider not in provider_group:
                provider_group[provider] = group_id

    buckets: dict[str, list[str]] = {}
    group_order: list[str] = []
    for provider in unique(order):
        group_id = provider_group.get(provider) or f"provider-local:{provider}"
        if group_id not in buckets:
            buckets[group_id] = []
            group_order.append(group_id)
        buckets[group_id].append(provider)

    width = max(1, int(max_parallel))
    waves: list[list[str]] = []
    while any(buckets[group_id] for group_id in group_order):
        round_rows: list[str] = []
        for group_id in group_order:
            if buckets[group_id]:
                round_rows.append(buckets[group_id].pop(0))
        for index in range(0, len(round_rows), width):
            wave = round_rows[index:index + width]
            if wave:
                waves.append(wave)
    return waves


def causal_family_frontier(
    order: list[str],
    batch_plan: dict[str, Any],
    provider_info: dict[str, dict[str, Any]] | None = None,
) -> tuple[list[str], list[str]]:
    """Select one evidence-strong Learning oracle per causal family.

    The explicit cohort remains the eligibility boundary. Within each causal
    family prefer a provider whose current observation already reached the
    provider server and does not require route rediscovery. This reduces the
    chance that transport noise, not the causal family, determines the learned
    strategy. Siblings stay pending and still require independent Repair proof.
    """
    groups = batch_plan.get("groups") if isinstance(batch_plan.get("groups"), list) else []
    provider_group: dict[str, str] = {}
    for row in groups:
        if not isinstance(row, dict):
            continue
        group_id = str(row.get("groupId") or "").strip()
        if not group_id:
            continue
        for value in row.get("providers") or []:
            provider = norm(value)
            if provider and provider not in provider_group:
                provider_group[provider] = group_id

    info = provider_info if isinstance(provider_info, dict) else {}
    family_order: list[str] = []
    members: dict[str, list[str]] = {}
    ordered = unique(order)
    for provider in ordered:
        group_id = provider_group.get(provider) or f"provider-local:{provider}"
        if group_id not in members:
            members[group_id] = []
            family_order.append(group_id)
        members[group_id].append(provider)

    def oracle_rank(provider: str, position: int) -> tuple[Any, ...]:
        row = info.get(provider) if isinstance(info.get(provider), dict) else {}
        status = str(row.get("status") or "").strip().casefold()
        return (
            status == "healthy",
            bool(row.get("needs_route_search", True)),
            row.get("server_successful_response") is not True,
            row.get("server_accessible") is not True,
            -max(0, int(row.get("host_count") or 0)),
            max(0, int(row.get("score") or 0)),
            position,
        )

    frontier: list[str] = []
    for group_id in family_order:
        group_members = members[group_id]
        chosen = min(
            enumerate(group_members),
            key=lambda item: oracle_rank(item[1], item[0]),
        )[1]
        frontier.append(chosen)

    chosen_set = set(frontier)
    deferred = [provider for provider in ordered if provider not in chosen_set]
    return frontier, deferred


def build_queue(
    report: dict[str, Any],
    previous: dict[str, Any],
    explicit: str = "",
) -> tuple[list[str], dict[str, dict[str, Any]], dict[str, Any]]:
    infos = [diagnostic(row) for row in provider_rows(report)]
    by_id = {row["provider"]: row for row in infos if row["provider"]}
    if explicit:
        pid = norm(explicit)
        if pid not in by_id:
            raise ValueError(f"unknown Learning provider: {explicit}")
        return [pid], by_id, {
            "schemaVersion": 2,
            "cycle": int((previous.get("learningQueue") or {}).get("cycle") or 1),
            "pendingProviders": [],
            "retryProviders": [],
            "completedInCycle": [],
            "providerState": copy.deepcopy((previous.get("learningQueue") or {}).get("providerState") or {}),
            "manualTarget": pid,
        }

    prev = previous.get("learningQueue") if isinstance(previous.get("learningQueue"), dict) else {}
    if not prev and isinstance(previous.get("learningScheduler"), dict):
        scheduler = previous.get("learningScheduler") or {}
        fixture_history = scheduler.get("fixtureHistory") if isinstance(scheduler.get("fixtureHistory"), dict) else {}
        provider_state = {
            norm(pid): {"attemptCount": 0, "fixtureCursor": {"movie": len(rows or []), "tv": len(rows or []), "anime": len(rows or [])}}
            for pid, rows in fixture_history.items()
            if norm(pid)
        }
        prev = {
            "cycle": int(scheduler.get("cycle") or 1),
            "pendingProviders": scheduler.get("pendingProviders") or [],
            "retryProviders": [],
            "completedInCycle": scheduler.get("completedProviders") or [],
            "providerState": provider_state,
        }
    cycle = max(1, int(prev.get("cycle") or 1))
    provider_state = copy.deepcopy(prev.get("providerState") or {})
    completed = [pid for pid in unique(prev.get("completedInCycle") or []) if pid in by_id]
    pending = [pid for pid in unique(prev.get("pendingProviders") or []) if pid in by_id and pid not in completed]
    retries = [pid for pid in unique(prev.get("retryProviders") or []) if pid in by_id]

    if not pending and not completed:
        anomalies = sorted(
            (x for x in infos if x["status"] != "healthy"),
            key=lambda x: (-int(x["score"]), x["provider"]),
        )
        healthy = sorted((x for x in infos if x["status"] == "healthy"), key=lambda x: x["provider"])
        pending = [x["provider"] for x in [*anomalies, *healthy]]
    else:
        known = set(pending) | set(completed)
        new_ids = [x["provider"] for x in infos if x["provider"] not in known]
        if new_ids:
            new_infos = sorted((by_id[x] for x in new_ids), key=lambda x: (-int(x["score"]), x["provider"]))
            pending = [x["provider"] for x in new_infos] + pending

    order = interleave(retries, pending)
    state = {
        "schemaVersion": 2,
        "cycle": cycle,
        "pendingProviders": pending,
        "retryProviders": retries,
        "completedInCycle": completed,
        "providerState": provider_state,
    }
    return order, by_id, state

def exhausted_repair_providers(memory: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    """Providers whose bounded Repair/Learning experiment family is exhausted.

    Production rotates base variants, then Learning advances the final variant
    through explicit generations. Count executable negative evidence only:
    profile_unavailable and not_generated are architecture/generation debt,
    never successful execution of a repair hypothesis.
    """
    production = policy.get("production") if isinstance(policy.get("production"), dict) else {}
    negative = production.get("negativeExperimentMemory") if isinstance(production.get("negativeExperimentMemory"), dict) else {}
    max_variants = max(1, int(negative.get("maxVariantsPerSignature") or 5))
    rotate_every = max(1, int(negative.get("rotateExperimentAfterFailures") or 1))
    final_variant = max_variants - 1
    first_final_generation = max(1, int(negative.get("finalVariantGeneration") or 1))
    max_learning_generation = max(
        first_final_generation,
        int(negative.get("maxLearningGenerationsPerSignature") or first_final_generation),
    )
    groups: dict[tuple[str, str, str], dict[str, set[int]]] = {}
    for row in memory.get("entries") or []:
        if not isinstance(row, dict) or int(row.get("successes") or 0) > 0:
            continue
        provider = norm(row.get("providerId"))
        if not provider or int(row.get("consecutiveFailures") or 0) < rotate_every:
            continue
        outcome = str(row.get("lastOutcome") or "").strip().casefold().replace("-", "_")
        if outcome in {"profile_unavailable", "not_generated", "executed_inconclusive"} or row.get("executionObserved") is False:
            continue
        causal_exercise = row.get("causalExerciseObserved")
        if not isinstance(causal_exercise, bool):
            causal_exercise = strategy_causal_exercise_observed(
                row.get("profile"),
                row.get("networkExecutionSummary"),
                row.get("networkExecutionDelta"),
                failure_class=row.get("failureClass"),
            )
        if causal_exercise is False:
            continue
        key = (
            provider,
            str(row.get("failureClass") or ""),
            str(row.get("signature") or ""),
        )
        state = groups.setdefault(key, {"baseVariants": set(), "finalGenerations": set()})
        variant = max(0, min(final_variant, int(row.get("experimentVariant") or 0)))
        if variant < final_variant:
            state["baseVariants"].add(variant)
        else:
            generation = max(1, int(row.get("experimentGeneration") or 1))
            if first_final_generation <= generation <= max_learning_generation:
                state["finalGenerations"].add(generation)
    expected_base = set(range(final_variant))
    expected_generations = set(range(first_final_generation, max_learning_generation + 1))
    return sorted({
        key[0]
        for key, state in groups.items()
        if expected_base.issubset(state["baseVariants"])
        and expected_generations.issubset(state["finalGenerations"])
    })

def current_handoff_rows(
    handoff_rows: dict[str, Any],
    census: dict[str, Any],
    staged_candidates: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], list[str]]:
    """Admit exact-census handoff or exact-byte Remat reconstruction debt.

    Ordinary Repair/Learning ownership remains bound to the exact census run+SHA.
    A Remat missing-candidate handoff or a Fast causal-followup hypothesis may
    survive a census refresh only while the provider remains in Repair and the
    staged published Provider v3 digest still matches the source digest.
    This is planning authority only, never provider mutation or playback proof.
    """
    current_run = str(census.get("runId") or "").strip()
    current_sha = str(census.get("triggerSha") or "").strip().casefold()
    current_repair = {
        norm(value)
        for value in census.get("repairQueue") or []
        if norm(value)
    }
    current: dict[str, Any] = {}
    stale: list[str] = []
    for raw_provider, row in handoff_rows.items():
        provider_id = norm(raw_provider)
        if (not provider_id or not isinstance(row, dict)
                or str(row.get("owner") or "") != "LEARN"
                or str(row.get("status") or "") != "pending"):
            continue
        row_run = str(row.get("sourceCensusRunId") or "").strip()
        row_sha = str(row.get("sourceCensusSha") or "").strip().casefold()
        exact_census = bool(
            current_run
            and re.fullmatch(r"[0-9a-f]{40}", current_sha)
            and row_run == current_run
            and row_sha == current_sha
        )
        staged = staged_candidates.get(provider_id)
        staged_digest = (
            str(staged.get("sha256") or "").strip().casefold()
            if isinstance(staged, dict)
            else ""
        )
        handoff_digest = str(row.get("sourceProviderArtifactSha256") or "").strip().casefold()
        exact_remat_bytes = bool(
            provider_id in current_repair
            and str(row.get("sourceLane") or "") == "REMAT_TEST"
            and str(row.get("reason") or "") == "remat-candidate-unverified"
            and re.fullmatch(r"[0-9a-f]{64}", handoff_digest)
            and re.fullmatch(r"[0-9a-f]{64}", staged_digest)
            and handoff_digest == staged_digest
        )
        exact_fast_bytes = bool(
            provider_id in current_repair
            and str(row.get("sourceLane") or "") == "FAST_REPAIR"
            and str(row.get("reason") or "") in {"brain-strategy-exhausted", "brain-unresolved"}
            and row.get("publicationAllowed") is False
            and str(row.get("sourceCensusRunId") or "").strip()
            and re.fullmatch(r"[a-f0-9]{40}", row_sha)
            and re.fullmatch(r"[0-9]+", str(row.get("lastRepairRunId") or ""))
            and re.fullmatch(r"[a-f0-9]{64}", handoff_digest)
            and re.fullmatch(r"[a-f0-9]{64}", staged_digest)
            and handoff_digest == staged_digest
        )
        if exact_census or exact_remat_bytes or exact_fast_bytes:
            current[provider_id] = row
        else:
            stale.append(provider_id)
    return current, sorted(set(stale))


def exhausted_handoff_repair_providers(
    handoff_rows: dict[str, Any],
    current_repair: set[str],
    info_by_id: dict[str, dict[str, Any]],
    staged_candidates: dict[str, dict[str, Any]],
) -> list[str]:
    """Treat Fast Repair's explicit exhausted-strategy handoff as architecture debt.

    The handoff registry is written from Fast Repair's own deferred/exhausted
    result, so it is stronger than inferring exhaustion from an ordinary failed
    Learning lab. Only current census Repair providers that remain LEARN-owned,
    pending, and explicitly tagged brain-strategy-exhausted qualify.
    """
    return sorted([
        provider_id
        for provider_id in unique(list(handoff_rows.keys()))
        if provider_id in current_repair
        and provider_id in info_by_id
        and provider_id in staged_candidates
        and isinstance(handoff_rows.get(provider_id), dict)
        and str(handoff_rows[provider_id].get("owner") or "") == "LEARN"
        and str(handoff_rows[provider_id].get("status") or "") == "pending"
        and str(handoff_rows[provider_id].get("reason") or "") == "brain-strategy-exhausted"
    ])


def current_repair_priority(
    exhausted: list[str],
    census: dict[str, Any],
    info_by_id: dict[str, dict[str, Any]],
    staged_candidates: dict[str, dict[str, Any]],
) -> tuple[list[str], list[str], str]:
    """Reconcile historical Repair debt with current census/observation authority."""
    raw_census_repair = census.get("repairQueue") if isinstance(census, dict) else None
    census_authoritative = isinstance(raw_census_repair, list)
    if census_authoritative:
        prioritized = unique([
            *(raw_census_repair or []),
            *(census.get("brainQueue") or []),
            *blocker_provider_ids(census),
        ])
        census_repair = [
            provider_id
            for provider_id in prioritized
            if provider_id in info_by_id and provider_id in staged_candidates
        ]
        current = set(census_repair)
        deferred = [
            provider_id for provider_id in exhausted
            if provider_id in current
        ]
        return census_repair, deferred, "provider-census-status.json"

    deferred = [
        provider_id for provider_id in exhausted
        if provider_id in info_by_id
        and provider_id in staged_candidates
        and str(info_by_id[provider_id].get("status") or "") != "healthy"
    ]
    return list(deferred), list(deferred), "learning-current-observation-fallback"


def authoritative_learning_order(
    base_order: list[str],
    handoff_priority: list[str],
    census_repair: list[str],
    repair_deferred: list[str],
    reconstruction_required: list[str],
    info_by_id: dict[str, dict[str, Any]],
    staged_candidates: dict[str, dict[str, Any]],
) -> list[str]:
    """Put current census repair debt before broad reconstruction/backlog work.

    Learning has a finite wall-clock budget. A portfolio-wide reconstruction
    backlog must therefore never consume the slot before providers that the
    current canonical census says are broken. Historical exhausted signatures
    remain next, then clean-reconstruction debt, then ordinary queue cycling.
    """
    priority = unique([
        *handoff_priority,
        *repair_deferred,
        *census_repair,
        *reconstruction_required,
    ])
    eligible_priority = [
        provider_id
        for provider_id in priority
        if provider_id in info_by_id and provider_id in staged_candidates
    ]
    priority_set = set(eligible_priority)
    return unique([
        *eligible_priority,
        *[provider_id for provider_id in base_order if provider_id not in priority_set],
    ])


def brain_owned_current_repair_providers(
    batch_plan: dict[str, Any],
    census: dict[str, Any],
) -> tuple[list[str], str]:
    """Resolve current Brain ownership from the exact causal execution plan.

    The repairQueue is a symptom queue, not an execution owner list. Learning
    only owns rows routed to BRAIN_LEARNING by the current batch/census pair.
    Stale causal provenance fails closed to zero automatic ownership.
    """
    plan = build_provider_execution_plan(batch_plan, census)
    if plan.get("sourceCensusConsistent") is not True:
        return [], "provider-execution-plan-stale-fail-closed"
    current_repair = {
        norm(value) for value in census.get("repairQueue") or [] if norm(value)
    }
    current_repair.update(norm(value) for value in blocker_provider_ids(census))
    if isinstance(census.get("brainQueue"), list) and census.get("brainQueue"):
        # All active unresolved census rows belong to Brain Learning when the
        # causal execution plan routes them there. The repairQueue alone is
        # only a symptom subset and would leave NO PROOF/CHAIN REACHED work out.
        current_repair.update(norm(value) for value in census.get("brainQueue") or [])
    disabled = {
        norm(value) for value in census.get("lifecycleDisabledQueue") or [] if norm(value)
    }
    for row in census.get("providers") or []:
        if isinstance(row, dict) and str(row.get("status") or "").strip().upper() == "DISABLED":
            provider = norm(row.get("provider"))
            if provider:
                disabled.add(provider)
    current_repair -= disabled
    owned: list[str] = []
    for row in plan.get("executions") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("lane") or "") != "BRAIN_LEARNING":
            continue
        if row.get("dispatchAllowed") is not True:
            continue
        for value in row.get("providers") or []:
            provider_id = norm(value)
            if provider_id in current_repair and provider_id not in owned:
                owned.append(provider_id)
    return owned, "current-census-causal-execution-plan"


def repair_learning_scope(
    order: list[str],
    explicit_cohort: list[str],
    handoff_priority: list[str],
    brain_owned_repair: list[str],
    info_by_id: dict[str, dict[str, Any]],
    staged_candidates: dict[str, dict[str, Any]],
) -> list[str]:
    """Bound family-first Learning to providers currently owned by Brain.

    Explicit cohorts remain exact. Otherwise current causal Brain ownership is
    combined only with an explicit current Fast-Repair -> LEARN handoff. Durable
    negative memory may change strategy ordering but cannot steal ownership
    from REMAT/FAST/CORE_CLIENT lanes.
    """
    requested = unique(
        explicit_cohort
        if explicit_cohort
        else [*handoff_priority, *brain_owned_repair]
    )
    eligible = [
        provider_id for provider_id in requested
        if provider_id in info_by_id and provider_id in staged_candidates
    ]
    allowed = set(eligible)
    return unique([
        *[provider_id for provider_id in order if provider_id in allowed],
        *[provider_id for provider_id in eligible if provider_id not in order],
    ])


def candidate_map(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        norm(row.get("canonical_id") or row.get("upstream_id")): row
        for row in registry.get("candidates") or []
        if isinstance(row, dict) and norm(row.get("canonical_id") or row.get("upstream_id"))
    }

def targeted_registry(full: dict[str, Any], provider_id: str) -> dict[str, Any]:
    rows = candidate_map(full)
    if provider_id not in rows:
        raise ValueError(f"provider absent from staging: {provider_id}")
    out = copy.deepcopy(full)
    out["candidates"] = [copy.deepcopy(rows[provider_id])]
    out["candidate_count"] = 1
    out["canonical_provider_count"] = 1
    out["learning_target_provider"] = provider_id
    return out

def merge_target_candidate(full_registry_path: Path, target_registry_path: Path, provider_id: str) -> None:
    full = load_json(full_registry_path, {})
    target = load_json(target_registry_path, {})
    final = candidate_map(target).get(provider_id)
    if not final:
        return
    rows = []
    replaced = False
    for row in full.get("candidates") or []:
        if isinstance(row, dict) and norm(row.get("canonical_id") or row.get("upstream_id")) == provider_id:
            rows.append(copy.deepcopy(final))
            replaced = True
        else:
            rows.append(row)
    if not replaced:
        rows.append(copy.deepcopy(final))
    full["candidates"] = rows
    full["candidate_count"] = len(rows)
    full["canonical_provider_count"] = len({norm(x.get("canonical_id") or x.get("upstream_id")) for x in rows if isinstance(x, dict)})
    write_json(full_registry_path, full)

def remaining_seconds(deadline: float, reserve: float = 0.0) -> int:
    return max(1, int(deadline - time.time() - reserve))


def terminate_process_group(
    process: subprocess.Popen[str],
    *,
    grace_seconds: float = 2.0,
) -> None:
    """Terminate the whole spawned tree, not only its Python/Node parent."""
    if process.poll() is not None:
        return
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=grace_seconds)
        return
    except subprocess.TimeoutExpired:
        pass
    try:
        if os.name == "posix":
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=grace_seconds)
    except subprocess.TimeoutExpired:
        process.kill()


def run(cmd: list[str], *, env: dict[str, str] | None, deadline: float, cwd: Path = ROOT, allow_fail: bool = False) -> subprocess.CompletedProcess[str]:
    timeout = remaining_seconds(deadline, 1)
    process = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=(os.name == "posix"),
    )
    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        terminate_process_group(process)
        try:
            stdout, stderr = process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            terminate_process_group(process, grace_seconds=0.5)
            stdout, stderr = process.communicate(timeout=3)
        sys.stdout.write(stdout or "")
        sys.stderr.write(stderr or "")
        raise BudgetExhausted(
            f"Learning work budget exhausted while running: {' '.join(cmd[:4])}"
        ) from error
    completed = subprocess.CompletedProcess(
        cmd,
        int(process.returncode or 0),
        stdout or "",
        stderr or "",
    )
    sys.stdout.write(completed.stdout)
    sys.stderr.write(completed.stderr)
    if completed.returncode != 0 and not allow_fail:
        raise RuntimeError(f"command failed ({completed.returncode}): {' '.join(cmd[:4])}")
    return completed

def route_evidence_count(value: Any) -> int:
    if isinstance(value, list):
        return sum(route_evidence_count(item) for item in value)
    if not isinstance(value, dict):
        return 0
    count = 0
    for key, child in value.items():
        lowered = str(key).casefold()
        if lowered in {"official_site", "site_final_url", "validated_api", "terminal_url", "resolved_domain"} and child:
            count += 1
        elif lowered in {"site_candidates", "api_candidates", "terminal_candidates"} and isinstance(child, list):
            count += len(child)
        if isinstance(child, (dict, list)):
            count += route_evidence_count(child)
    return count


def route_search(provider_id: str, run_dir: Path, deadline: float) -> dict[str, Any]:
    hub_report = run_dir / "provider-hub-report.json"
    fallback_report = run_dir / "provider-hub-search-fallback.json"
    base = [
        sys.executable, str(SCRIPTS / "resolve_provider_hubs.py"),
        "--apply", "--mode", "deep", "--include-disabled", "--search-disabled",
        "--provider", provider_id, "--workers", "1", "--timeout", "8",
        "--output", str(hub_report),
    ]
    first = run(base, env=os.environ.copy(), deadline=deadline, allow_fail=True)
    fallback = run([
        sys.executable, str(SCRIPTS / "resolve_provider_hub_search_fallback.py"),
        "--report", str(hub_report), "--output", str(fallback_report),
        "--apply", "--max-providers", "1", "--timeout", "8",
    ], env=os.environ.copy(), deadline=deadline, allow_fail=True)
    payload = load_json(fallback_report, {})
    hub_payload = load_json(hub_report, {})
    return {
        "resolverStatus": first.returncode,
        "fallbackStatus": fallback.returncode,
        "fallbackApplied": int(payload.get("applied") or 0),
        "routeEvidenceCount": route_evidence_count(hub_payload) + route_evidence_count(payload),
    }

def refresh_stage_routes(stage: Path, deadline: float, provider_id: str) -> dict[str, Any]:
    # Route discovery can rotate a provider terminal. Reconcile provider-owned
    # metadata/config bytes before reapplying runtime profiles, exactly as the
    # canonical Domain Refresh lane does. A provider-local refresh failure is
    # evidence about that provider, not a reason to abort the whole Learning
    # superset: return a structured blocker so the queue can persist/retry it.
    steps = (
        ("domain_metadata_reconcile", [sys.executable, str(SCRIPTS / "reconcile_provider_domain_metadata.py"), "--rebuild", "--provider", provider_id]),
        ("runtime_profile_reapply", [sys.executable, str(SCRIPTS / "build_provider_runtime_profiles.py"), "--stage", str(stage), "--apply-stage", "--provider", provider_id]),
        ("terminal_quarantine_normalize", [sys.executable, str(SCRIPTS / "normalize_terminal_quarantine_stage.py"), "--stage", str(stage)]),
        ("override_pipeline_validate", [sys.executable, str(SCRIPTS / "validate_override_pipeline.py"), "--stage", str(stage), "--provider", provider_id]),
    )
    for step, cmd in steps:
        completed = run(cmd, env=os.environ.copy(), deadline=deadline, allow_fail=True)
        if completed.returncode != 0:
            result = {
                "ok": False,
                "provider": provider_id,
                "step": step,
                "returncode": int(completed.returncode),
            }
            print(
                "FIELD_BRAIN_PROVIDER_REFRESH_ISOLATED "
                f"provider={provider_id} step={step} returncode={completed.returncode}"
            )
            return result
    return {"ok": True, "provider": provider_id, "step": "complete", "returncode": 0}


def route_refresh_with_budget_scope(
    provider_id: str,
    run_dir: Path,
    stage: Path,
    provider_deadline: float,
    work_deadline: float,
    fair_handoff: bool,
    *,
    route_search_fn: Any | None = None,
    refresh_fn: Any | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Keep a provider fair-share timeout local while preserving true global exhaustion."""
    search = route_search if route_search_fn is None else route_search_fn
    refresh = refresh_stage_routes if refresh_fn is None else refresh_fn
    route: dict[str, Any] | None = None
    try:
        route = search(provider_id, run_dir, provider_deadline)
        return route, refresh(stage, provider_deadline, provider_id)
    except BudgetExhausted:
        # When min(work_deadline, now+slice) selected the global deadline,
        # this is a real phase exhaustion and must retain the outer fail-closed
        # persistence semantics. Only a strictly earlier fair-share deadline
        # is provider-local.
        if not fair_handoff or provider_deadline >= work_deadline:
            raise
        return route, {
            "ok": False,
            "provider": provider_id,
            "step": "fair_share_route_refresh",
            "returncode": 124,
            "sliceExhausted": True,
            "proofAuthority": False,
        }

def _semantic_type(value: Any) -> str:
    value = norm(value)
    if value == "anime" or value.startswith("anim"):
        return "anime"
    if value in {"tv", "series", "serie", "show"}:
        return "tv"
    if value in {"movie", "film"}:
        return "movie"
    return ""


def authoritative_declared_types(
    provider_id: str,
    candidate: dict[str, Any],
    *,
    manifest: dict[str, Any] | None = None,
    census: dict[str, Any] | None = None,
) -> list[str]:
    """Resolve Learning fixture types from catalogue authority, never a movie default."""
    wanted = norm(provider_id)
    manifest = manifest if isinstance(manifest, dict) else load_json(ROOT / "manifest.json", {})
    for row in manifest.get("scrapers") or []:
        if not isinstance(row, dict) or norm(row.get("id")) != wanted:
            continue
        raw = row.get("types") or row.get("supportedTypes") or row.get("supported_types") or []
        if isinstance(raw, str):
            raw = [raw]
        values = unique([_semantic_type(value) for value in raw if _semantic_type(value)])
        if values:
            return values

    census = census if isinstance(census, dict) else load_json(
        ROOT / "automation" / "provider-census-status.json",
        {},
    )
    for row in census.get("providers") or []:
        if not isinstance(row, dict) or norm(row.get("provider")) != wanted:
            continue
        raw = row.get("declaredLanes") or []
        if isinstance(raw, str):
            raw = [raw]
        values = unique([_semantic_type(value) for value in raw if _semantic_type(value)])
        if values:
            return values

    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    raw = metadata.get("supportedTypes") or metadata.get("types") or []
    if isinstance(raw, str):
        raw = [raw]
    return unique([_semantic_type(value) for value in raw if _semantic_type(value)])


def declared_type(
    provider_id: str,
    candidate: dict[str, Any],
    *,
    manifest: dict[str, Any] | None = None,
    census: dict[str, Any] | None = None,
) -> str:
    values = authoritative_declared_types(
        provider_id,
        candidate,
        manifest=manifest,
        census=census,
    )
    if not values:
        raise ValueError(
            f"Learning provider {norm(provider_id) or '<unknown>'} has no authoritative declared media type"
        )
    # Providers that explicitly support anime + episodic TV but not ordinary
    # movies must be exercised with anime identity/season semantics.
    if "anime" in values and "movie" not in values:
        return "anime"
    return values[0]


def exact_fast_source_fixture(
    config: dict[str, Any],
    handoff: dict[str, Any],
    media_type: str,
    restored: dict[str, Any],
) -> dict[str, Any] | None:
    """Choose one immutable fixture matching an observed Fast detail recipe.

    Historical Fast reached a player on a content-dependent request. Learning
    used only its rotating fixture cursor, even when the exact-source child was
    restored, so an unrelated movie could be mistaken for a reproduction of
    the earlier frontier. Match *both* the source-owned, bounded observed
    detail route and the current immutable fixture identity. This selects only
    a diagnostic work item: neither a URL nor a matching title is media proof.
    No route, host, cookie, body or observed URL enters output/memory.
    """
    if not isinstance(handoff, dict) or not isinstance(restored, dict):
        return None
    if restored.get("status") != "restored_sandbox_only":
        return None
    parent = str(handoff.get("sourceProviderArtifactSha256") or "").casefold()
    source_parent = str(handoff.get("preferredSourceParentSha256") or "").casefold()
    child = str(handoff.get("preferredSourceChildSha256") or "").casefold()
    if (handoff.get("publicationAllowed") is not False
            or handoff.get("sourceLane") != "FAST_REPAIR"
            or not re.fullmatch(r"[a-f0-9]{64}", parent)
            or not re.fullmatch(r"[a-f0-9]{64}", child)
            or source_parent != parent
            or str(restored.get("parentSha256") or "").casefold() != parent
            or str(restored.get("childSha256") or "").casefold() != child):
        return None
    if media_type not in {"movie", "tv", "anime"}:
        return None
    pools = config.get("fixtures") if isinstance(config.get("fixtures"), dict) else {}
    pool = pools.get(media_type) if isinstance(pools.get(media_type), list) else []
    recipes = handoff.get("preferredSourceObservedRequestRecipes")
    if not isinstance(recipes, list):
        return None
    # Match exact title slug too. Site-local numeric identifiers do not by
    # themselves prove a TMDB identity; this is never used for publication.
    import unicodedata

    def slug(value: object) -> str:
        value = unicodedata.normalize("NFKD", str(value or ""))
        ascii_text = value.encode("ascii", "ignore").decode("ascii").casefold()
        return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", ascii_text)).strip("-")

    observed: set[tuple[str, str]] = set()
    for recipe in recipes[:64]:
        if not isinstance(recipe, dict):
            continue
        if (recipe.get("executable") is not True
                or recipe.get("streamProof") is not False
                or recipe.get("role") != "detail"
                or recipe.get("semanticType") != media_type
                or str(recipe.get("method") or "").upper() != "GET"):
            continue
        path = str(recipe.get("route") or "")
        matched = re.fullmatch(r"/movies/([1-9][0-9]{0,8})-([a-z0-9]+(?:-[a-z0-9]+){0,14})", path)
        if matched:
            observed.add((matched.group(1), matched.group(2)))
    if not observed:
        return None
    for fixture in pool[:40]:
        if not isinstance(fixture, dict):
            continue
        if _semantic_type(fixture.get("mediaType")) != media_type:
            continue
        identity = str(fixture.get("tmdbId") or "")
        candidate_slug = slug(fixture.get("title") or fixture.get("label"))
        if candidate_slug and (identity, candidate_slug) in observed:
            return copy.deepcopy(fixture)
    return None


def choose_fixture(config: dict[str, Any], provider_state: dict[str, Any], media_type: str) -> dict[str, Any]:
    fixtures = config.get("fixtures") if isinstance(config.get("fixtures"), dict) else {}
    pool = fixtures.get(media_type) if isinstance(fixtures.get(media_type), list) else []
    if not pool:
        raise ValueError(f"health-config contains no Learning fixtures for declared type: {media_type}")
    cursors = provider_state.setdefault("fixtureCursor", {})
    index = int(cursors.get(media_type) or 0) % len(pool)
    fixture = copy.deepcopy(pool[index])
    fixture_type = _semantic_type(fixture.get("mediaType"))
    if fixture_type != media_type:
        raise ValueError(
            f"Learning fixture type mismatch: declared={media_type} fixture={fixture_type or '<missing>'}"
        )
    cursors[media_type] = (index + 1) % len(pool)
    return fixture

def independent_learning_fixture(
    config: dict[str, Any], provider_state: dict[str, Any],
    media_type: str, prior_fixture: dict[str, Any],
) -> dict[str, Any] | None:
    """Select an independently identified second work for a provisional child.

    The first Quick fixture only establishes a candidate. Use a different
    TMDB/season/episode tuple and advance the same deterministic cursor.
    No single-fixture catalogue can fake an independent replay.
    """
    fixtures = config.get("fixtures") if isinstance(config.get("fixtures"), dict) else {}
    pool = fixtures.get(media_type) if isinstance(fixtures.get(media_type), list) else []
    if len(pool) < 2:
        return None

    def identity(row: dict[str, Any]) -> tuple[str, str, int, int]:
        return (
            str(row.get("tmdbId") or ""),
            str(row.get("mediaType") or "").strip().casefold(),
            int(row.get("season") or 0),
            int(row.get("episode") or 0),
        )

    prior = identity(prior_fixture)
    cursors = provider_state.setdefault("fixtureCursor", {})
    start = int(cursors.get(media_type) or 0) % len(pool)
    for offset in range(len(pool)):
        index = (start + offset) % len(pool)
        row = pool[index]
        if not isinstance(row, dict):
            continue
        if _semantic_type(row.get("mediaType")) != media_type:
            continue
        if not str(row.get("tmdbId") or "").isdigit() or identity(row) == prior:
            continue
        cursors[media_type] = (index + 1) % len(pool)
        return copy.deepcopy(row)
    return None


def summarize_lab(report: dict[str, Any], provider_id: str, fixture: dict[str, Any]) -> dict[str, Any]:
    row = next((x for x in report.get("providers") or [] if norm(x.get("id")) == provider_id), None) or {}
    clients: dict[str, Any] = {}
    unresolved = False
    for name, value in (row.get("clients") or {}).items():
        if not isinstance(value, dict):
            continue
        verdict = str(value.get("verdict") or "no_report")
        playable = int(value.get("playable_probe_count") or 0)
        unplayable = int(value.get("unplayable_probe_count") or 0)
        inconclusive = int(value.get("inconclusive_probe_count") or 0)
        contradictions = int(value.get("identity_contradiction_count") or 0)
        complete = bool(value.get("probe_coverage_complete"))
        hidden_failure = (
            verdict != "playable"
            or int(value.get("runtime_stream_count") or 0) <= 0
            or int(value.get("probed_stream_count") or 0) <= 0
            or playable <= 0 or unplayable > 0 or inconclusive > 0
            or contradictions > 0 or not complete
        )
        unresolved = unresolved or hidden_failure
        clients[name] = {
            "verdict": verdict,
            "runtimeStreams": int(value.get("runtime_stream_count") or 0),
            "probedStreams": int(value.get("probed_stream_count") or 0),
            "playableProbes": playable,
            "unplayableProbes": unplayable,
            "inconclusiveProbes": inconclusive,
            "identityContradictions": contradictions,
            "identityStatus": str(value.get("identity_status") or "unknown"),
            "probeCoverageComplete": complete,
            "hiddenFailure": hidden_failure,
        }
    # An empty/missing client report is not a playable video. Require all
    # intended client paths to actually return positive terminal probes.
    unresolved = unresolved or not {"tv", "desktop", "mobile"}.issubset(clients)
    return {
        "providerId": provider_id,
        "status": "unresolved" if unresolved else "playable",
        "fixtureSlug": str(fixture.get("label") or fixture.get("title") or fixture.get("tmdbId") or ""),
        "firstDeclaredType": str(fixture.get("mediaType") or ""),
        "clients": clients,
        "coreIsAuthoritative": False,
        "sandboxCandidate": bool(row.get("sandbox_candidate")),
        "allReturnedStreams": all(bool(x.get("probeCoverageComplete")) for x in clients.values()) if clients else False,
    }

def requires_full_variant_probe(plan: dict[str, Any] | None) -> bool:
    """Return true only for Learning experiments whose causal debt is variant loss."""
    if not isinstance(plan, dict):
        return False
    failure = str(plan.get("failureClass") or "").strip().casefold()
    group = str(plan.get("groupId") or plan.get("causalGroup") or "").strip().casefold()
    stage = str(plan.get("observedPipelineStage") or "").strip().casefold()
    return (
        failure == "variant_coverage_gap"
        or group.startswith("variant-coverage|")
        or stage in {"variant_coverage_gap", "variant-coverage"}
    )


def learning_stream_probe_policy(stream_cap: int, full_variant_probe: bool) -> tuple[int, bool]:
    """Keep ordinary Learning cheap, but never study variant debt through two streams."""
    bounded = max(1, min(int(stream_cap), 40))
    if full_variant_probe:
        return bounded, True
    return min(bounded, 2), False


def quick_positive_coordinates(repair: dict[str, Any]) -> set[str]:
    """Only public fixture IDs of actually positive Deep Quick tests."""
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    found: set[str] = set()
    for round_row in (report.get("rounds") or [])[:12]:
        if not isinstance(round_row, dict): continue
        for event in (round_row.get("accepted") or [])[:60]:
            if (not isinstance(event, dict)
                    or event.get("reason") != "provisional_quick_runtime_improvement"
                    or event.get("durable_promotion_eligible") is not False): continue
            values = event.get("quickPositiveFixtureCoordinates")
            if isinstance(values, list):
                found.update(x for x in values[:20] if isinstance(x,str) and len(x)<=50)
    return found

def quick_source_fixture_matches_lab(repair: dict[str, Any], lab: dict[str, Any] | None) -> bool:
    key = str(lab.get("fixtureCoordinate") or "") if isinstance(lab,dict) else ""
    return bool(key and key in quick_positive_coordinates(repair))

def matching_quick_source_fixture(
    repair: dict[str, Any], config: dict[str, Any], declared_lanes: list[str],
) -> dict[str, Any] | None:
    positives = quick_positive_coordinates(repair)
    pools = config.get("fixtures") if isinstance(config.get("fixtures"),dict) else {}
    for lane in ("movie","tv","anime"):
        if lane not in declared_lanes: continue
        for row in (pools.get(lane) or [])[:40]:
            if isinstance(row,dict) and fixture_coordinate(row) in positives:
                return copy.deepcopy(row)
    return None

def quick_candidate_client_parity_gap(
    repair: dict[str, Any], final_lab: dict[str, Any] | None,
) -> bool:
    """A *provisional*, executed Quick gain contradicted by all client replays.

    This is evidence of a harness/fixture/timing differential, not evidence
    that a provider domain moved or that media was decoded. No child is
    promoted by this predicate.
    """
    if repair.get("validationStatus") != "validated" or not isinstance(final_lab, dict):
        return False
    clients = final_lab.get("clients")
    if not isinstance(clients, dict) or not clients:
        return False
    if any(int(row.get("runtimeStreams") or 0) > 0
           for row in clients.values() if isinstance(row, dict)):
        return False
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for event in round_row.get("accepted") or []:
            if not isinstance(event, dict):
                continue
            if (str(event.get("reason") or "") != "provisional_quick_runtime_improvement"
                    or event.get("durable_promotion_eligible") is not False):
                continue
            try:
                before = int(event.get("streams_playable_before") or 0)
                after = int(event.get("streams_playable_after") or 0)
            except (TypeError, ValueError):
                continue
            if 0 <= before < after:
                return True
    return False


def run_lab(
    session: LearningLabSession,
    provider_id: str,
    registry_path: Path,
    stage: Path,
    fixture: dict[str, Any],
    run_dir: Path,
    deadline: float,
    stream_cap: int,
    full_variant_probe: bool = False,
    *,
    provider_timeout_ms: int = 12000,
) -> dict[str, Any]:
    # The default stays the fast 12s oracle; an already-positive Brain child
    # can receive a separate, bounded 45s *differential* replay. This changes
    # only execution time, never stream, identity, or playback acceptance.
    provider_timeout_ms = max(12000, min(int(provider_timeout_ms), 45000))
    report_path = run_dir / "targeted-lab.json"
    markdown_path = run_dir / "targeted-lab.md"
    stream_probe_cap, probe_all_streams = learning_stream_probe_policy(
        stream_cap,
        full_variant_probe,
    )
    config: dict[str, Any] = {
        "providers": provider_id,
        "clients": ["tv", "desktop", "mobile"],
        "stage": str(stage),
        "registry": str(registry_path),
        "fixture": {
            "tmdbId": str(fixture.get("tmdbId") or ""),
            "mediaType": str(fixture.get("mediaType") or "movie"),
            "title": str(fixture.get("title") or fixture.get("label") or ""),
            "year": fixture.get("year"),
            "season": fixture.get("season"),
            "episode": fixture.get("episode"),
        },
        "provider_timeout_ms": provider_timeout_ms,
        "retry_provider_timeouts": False,
        "max_settings_profiles": 1,
        "max_streams_per_runtime": stream_probe_cap,
        "probe_all_streams": probe_all_streams,
        "all_streams_safety_cap": stream_probe_cap if probe_all_streams else 40,
        "playback_timeout_ms": 5000,
        "stream_sampling": "spread",
        "probe_concurrency": 4,
        "provider_concurrency": 1,
        "max_fetches": 18,
        "max_distinct_hosts": 12,
        "max_redirects": 4,
    }
    clearance = learning_cloudflare_clearance(provider_id)
    if clearance.get("status") == "cleared":
        config["cloudflareClearance"] = clearance
    response = session.request({"action": "run", "config": config}, deadline=deadline)
    payload = response.get("report") if isinstance(response.get("report"), dict) else {"providers": []}
    write_json(report_path, payload)
    markdown_path.write_text(str(response.get("markdown") or ""), encoding="utf-8")
    summary = summarize_lab(payload, provider_id, fixture)
    summary["commandStatus"] = 0
    summary["labMode"] = "learning-quick"
    summary["warmSession"] = True
    summary["providerTimeoutMs"] = provider_timeout_ms
    summary["fixtureCoordinate"] = fixture_coordinate(fixture)
    summary["playbackTimeoutMs"] = 5000
    summary["streamProbeCap"] = stream_probe_cap
    summary["probeAllStreams"] = probe_all_streams
    summary["variantCoverageProbe"] = bool(full_variant_probe)
    return summary

def repair_method_fingerprints(report: dict[str, Any], attempted_profiles: list[str]) -> list[str]:
    """Identify one causal Learning method beyond the coarse profile name.

    Adaptive recovery deliberately reuses the same profile while the Brain rotates
    experiment variants/generations. Comparing only profile names makes every
    later hypothesis look identical and prematurely stops same-run Learning.
    """
    output: list[str] = []
    plans = (report.get("brain") or {}).get("plans") if isinstance(report.get("brain"), dict) else {}
    if isinstance(plans, dict):
        for plan in plans.values():
            if not isinstance(plan, dict):
                continue
            provider_id = norm(plan.get("providerId"))
            signature = str(plan.get("signature") or plan.get("failureClass") or "").strip()
            generation = max(1, int(plan.get("experimentGeneration") or 1))
            variant = max(0, int(plan.get("experimentVariant") or 0))
            profiles = sorted({str(value) for value in plan.get("allowedProfiles") or [] if str(value)})
            if str(plan.get("action") or "") != "probe-targeted-repair" or not profiles:
                continue
            if provider_id or signature:
                output.append(
                    f"{provider_id}|{signature}|g{generation}|v{variant}|{','.join(profiles)}"
                )
    if not output:
        output = [f"profile:{value}" for value in attempted_profiles if str(value)]
    return sorted(set(output))


def learning_preferred_env(profile: str = "", failure_class: str = "") -> dict[str, str]:
    profile = str(profile or "").strip().casefold()
    failure_class = str(failure_class or "").strip().casefold()
    if bool(profile) != bool(failure_class):
        raise ValueError("Learning preferred strategy requires profile and causal failure class together")
    if not profile:
        return {}
    if not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile):
        raise ValueError("invalid Learning preferred profile")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", failure_class):
        raise ValueError("invalid Learning preferred failure class")
    return {
        "NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE": profile,
        "NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS": failure_class,
    }


def learning_handoff_cli(
    profile: str = "",
    failure_class: str = "",
    causal_failure_class: str = "",
) -> list[str]:
    """Build the explicit parent -> Learning sandbox causal handoff contract."""
    preferred = learning_preferred_env(profile, failure_class)
    causal = str(causal_failure_class or "").strip().casefold()
    if causal and not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", causal):
        raise ValueError("invalid Learning causal failure class")
    args: list[str] = []
    if preferred:
        args.extend([
            "--learning-preferred-profile",
            preferred["NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE"],
            "--learning-preferred-failure-class",
            preferred["NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS"],
        ])
    if causal:
        args.extend(["--learning-causal-failure-class", causal])
    return args


def repair_attempt(
    provider_id: str,
    stage: Path,
    registry_path: Path,
    output: Path,
    previous_state_path: Path,
    deadline: float,
    *,
    preferred_profile: str = "",
    preferred_failure_class: str = "",
    causal_failure_class: str = "",
    require_published_parent_parity: bool = False,
    cloudflare_clearance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    env = os.environ.copy()
    env["NUVIO_BRAIN_TARGET_PROVIDER"] = provider_id
    clearance_file: Path | None = None
    if isinstance(cloudflare_clearance, dict) and cloudflare_clearance.get("status") == "cleared":
        clearance_file = write_cloudflare_clearance_file({provider_id: cloudflare_clearance})
        env["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = str(clearance_file)
    preferred = learning_preferred_env(preferred_profile, preferred_failure_class)
    handoff_cli = learning_handoff_cli(
        preferred_profile, preferred_failure_class, causal_failure_class,
    )
    causal_failure_class = str(causal_failure_class or "").strip().casefold()
    if causal_failure_class:
        print(
            "FIELD_BRAIN_LEARNING_CAUSAL_HANDOFF "
            f"provider={provider_id} failure={causal_failure_class} "
            "proof_authority=false mutation_authority=false transport=argv",
            flush=True,
        )
    if preferred:
        print(
            "FIELD_BRAIN_LEARNING_PREFERRED_HANDOFF "
            f"provider={provider_id} profile={preferred['NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE']} "
            f"failure={preferred['NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS']} "
            "proof_authority=false transport=argv",
            flush=True,
        )
    if require_published_parent_parity:
        env["NUVIO_BRAIN_LEARNING_PARENT_PARITY_MODE"] = "deep"
        print(
            "FIELD_BRAIN_LEARNING_PARENT_PARITY_REQUEST "
            f"provider={provider_id} mode=deep proof_authority=false",
            flush=True,
        )
    else:
        env.pop("NUVIO_BRAIN_LEARNING_PARENT_PARITY_MODE", None)
    env["NUVIO_BRAIN_LEARNING_STATE"] = str(previous_state_path)
    # The child planner imports brain_repair_runtime before sandbox main() runs,
    # so the previous sanitized Learning state must be present in the process
    # environment at spawn time. This is Learning-only memory; production Repair
    # still reads automation/brain-repair-memory.json.
    env["NIAKVIO_BRAIN_LEARNING_MEMORY"] = str(previous_state_path)
    env["NUVIO_BRAIN_DEADLINE_EPOCH_MS"] = str(int(deadline * 1000))
    env["NUVIO_WORKER_MEMORY_MB"] = "1024"
    baseline_registry = load_json(registry_path, {})
    baseline_counts: dict[str, int] = {}
    for candidate in baseline_registry.get("candidates") or []:
        if not isinstance(candidate, dict):
            continue
        key = str(candidate.get("key") or "")
        if not key:
            continue
        count = sum(
            1
            for event in candidate.get("repair_history") or []
            if isinstance(event, dict) and event.get("accepted")
        )
        if count:
            baseline_counts[key] = count
    history_baseline_path = output / "repair-history-baseline.json"
    write_json(history_baseline_path, baseline_counts)

    try:
        completed = run([
            sys.executable, str(SCRIPTS / "run_brain_learning_sandbox.py"),
            "--stage", str(stage), "--registry", str(registry_path),
            "--output", str(output), "--max-rounds", "0",
            *handoff_cli,
        ], env=env, deadline=deadline, allow_fail=True)
    finally:
        if clearance_file is not None:
            try:
                clearance_file.unlink(missing_ok=True)
            except OSError:
                pass
    health_path = output / "health-results.json"
    repair_path = output / "repair-report.json"
    report = load_json(repair_path, {})
    attempted = sorted({
        str(a.get("profile") or "")
        for x in report.get("rounds") or [] if isinstance(x, dict)
        for a in x.get("attempts") or [] if isinstance(a, dict) and str(a.get("profile") or "")
    })
    methods = repair_method_fingerprints(report, attempted)

    # A Learning child is exploratory evidence, never an authority boundary.
    # If it crashes or fails to materialize its final validation artifacts,
    # restore the exact targeted registry baseline and record a rejected attempt
    # instead of aborting the whole causal-family cohort. This prevents partial
    # candidate bytes/history from leaking into the full Learning staging tree.
    incomplete_reasons: list[str] = []
    if completed.returncode != 0:
        incomplete_reasons.append(f"child_return_code_{completed.returncode}")
    if not health_path.is_file():
        incomplete_reasons.append("missing_health_results")
    if not repair_path.is_file():
        incomplete_reasons.append("missing_repair_report")
    if incomplete_reasons:
        write_json(registry_path, baseline_registry)
        reason = ",".join(incomplete_reasons)
        print(
            "FIELD_BRAIN_LEARNING_REPAIR_CHILD_REJECTED "
            f"provider={provider_id} reason={reason} rollback=true",
            flush=True,
        )
        return {
            "returnCode": completed.returncode,
            "accepted": 0,
            "attemptedProfiles": attempted,
            "attemptedMethods": methods,
            "report": report,
            "validationStatus": "rejected_incomplete_child",
            "validationReason": reason,
        }

    # Validate accepted repairs against the exact targeted registry before the
    # candidate is merged back into the full Learning staging tree. A validator
    # rejection is evidence about this experiment, not permission to abort all
    # unrelated Learning providers; roll the targeted registry back fail-closed.
    try:
        run([
            sys.executable, str(SCRIPTS / "validate_automatic_repair_results.py"),
            "--stage", str(registry_path.parent),
            "--health", str(health_path),
            "--repairs", str(repair_path),
            "--history-baseline", str(history_baseline_path),
        ], env=env, deadline=deadline)
    except RuntimeError as error:
        write_json(registry_path, baseline_registry)
        print(
            "FIELD_BRAIN_LEARNING_REPAIR_CHILD_REJECTED "
            f"provider={provider_id} reason=validator_rejected rollback=true",
            flush=True,
        )
        return {
            "returnCode": completed.returncode,
            "accepted": 0,
            "attemptedProfiles": attempted,
            "attemptedMethods": methods,
            "report": report,
            "validationStatus": "rejected_validator",
            "validationReason": str(error)[:320],
        }

    accepted = sum(len(x.get("accepted") or []) for x in report.get("rounds") or [] if isinstance(x, dict))
    return {
        "returnCode": completed.returncode,
        "accepted": accepted,
        "attemptedProfiles": attempted,
        "attemptedMethods": methods,
        "report": report,
        "validationStatus": "validated",
        "validationReason": "",
    }


def repair_executable_mutation_observed(repair: dict[str, Any]) -> bool:
    """True only when the validated child produced bytes that were actually retested."""
    if str(repair.get("validationStatus") or "") != "validated":
        return False
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        if any(
            isinstance(row, dict)
            for key in ("accepted", "rejected", "exploration_progress")
            for row in round_row.get(key) or []
        ):
            return True
        if any(
            isinstance(row, dict) and str(row.get("status") or "") == "generated"
            for row in round_row.get("attempts") or []
        ):
            return True
    return False


def repair_has_accepted_or_provisional(repair: dict[str, Any]) -> bool:
    """Return True when the validated repair report records any accepted event."""
    if not isinstance(repair, dict):
        return False
    try:
        accepted_total = int(repair.get("accepted") or 0)
    except (TypeError, ValueError):
        accepted_total = 0
    if accepted_total > 0:
        return True
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for event in round_row.get("accepted") or []:
            if isinstance(event, dict) and (
                durable_accepted_event(event) or provisional_accepted_event(event)
            ):
                return True
    return False


def identical_candidate_repair_event(
    repair: dict[str, Any],
    *,
    parent_sha256: str = "",
    previous_sha256: tuple[str, ...] | list[str] = (),
) -> dict[str, Any] | None:
    """Find a generated attempt whose candidate bytes equal the parent or an earlier candidate."""
    parent = str(parent_sha256 or "").strip().casefold()
    known = {parent} if re.fullmatch(r"[0-9a-f]{64}", parent) else set()
    for value in previous_sha256 or ():
        sha = str(value or "").strip().casefold()
        if re.fullmatch(r"[0-9a-f]{64}", sha):
            known.add(sha)
    if not known or not isinstance(repair, dict):
        return None
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for index, round_row in enumerate(report.get("rounds") or [], start=1):
        if not isinstance(round_row, dict):
            continue
        for attempt in round_row.get("attempts") or []:
            if not isinstance(attempt, dict):
                continue
            if str(attempt.get("status") or "").strip().casefold() != "generated":
                continue
            repair_sha = str(
                attempt.get("repair_sha256")
                or attempt.get("candidate_sha256")
                or attempt.get("sha256")
                or ""
            ).strip().casefold()
            if not re.fullmatch(r"[0-9a-f]{64}", repair_sha):
                continue
            row_parent = str(attempt.get("parent_sha256") or "").strip().casefold()
            if not re.fullmatch(r"[0-9a-f]{64}", row_parent):
                row_parent = ""
            same_parent = bool(row_parent and row_parent in known and repair_sha == row_parent)
            same_known = repair_sha in known
            if not (same_parent or same_known):
                continue
            raw_round = round_row.get("round")
            round_number = raw_round if isinstance(raw_round, int) else index
            return {
                "reason": "no_candidate_byte_change",
                "round": round_number,
                "profile": str(attempt.get("profile") or ""),
                "parentSha256": row_parent or parent,
                "candidateSha256": repair_sha,
                "repairKey": str(attempt.get("repair_key") or ""),
                "identicalToParent": bool(same_parent or (not row_parent and repair_sha == parent)),
                "proofAuthority": False,
                "publicationAuthority": False,
            }
    return None


def no_candidate_byte_change_stop(
    repair: dict[str, Any],
    *,
    parent_sha256: str = "",
    previous_sha256: tuple[str, ...] | list[str] = (),
) -> dict[str, Any] | None:
    """Stop repeated attempts only for an unchanged generated candidate with no accepted repair."""
    if repair_has_accepted_or_provisional(repair):
        return None
    return identical_candidate_repair_event(
        repair,
        parent_sha256=parent_sha256,
        previous_sha256=previous_sha256,
    )


def repair_has_successful_player_frontier(repair: dict[str, Any]) -> bool:
    """Don't rediscover a domain after an executed child has reached its player.

    Zero terminal streams is an extraction gap, not evidence that the site
    moved. Only source-pinned, validated execution telemetry can suppress the
    automatic route-refresh fallback; incomplete or network-only evidence
    retains the original refresh behavior.
    """
    if not repair_executable_mutation_observed(repair):
        return False
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for kind in ("accepted", "exploration_progress", "rejected"):
            for event in round_row.get(kind) or []:
                if not isinstance(event, dict):
                    continue
                summary = sanitize_network_execution_summary(event.get("network_execution"))
                if (
                    summary.get("deepestStage") == "player"
                    and int(summary.get("successfulProviderRequestCount") or 0) > 0
                    and int(summary.get("successfulPlayerResponseCount") or 0) > 0
                ):
                    return True
    return False


def repair_causal_progress_observed(repair: dict[str, Any]) -> bool:
    """Return only Deep's explicit safe causal-progress verdict for this attempt."""
    report = repair.get("report") if isinstance(repair.get("report"), dict) else {}
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        if any(isinstance(row, dict) for row in round_row.get("exploration_progress") or []):
            return True
    return False


def source_contract_provider_states(
    order: list[str],
    frontier: set[str] | dict[str, Any],
    parser_installed: bool,
    resolver_frontier: set[str] | dict[str, Any] | None = None,
    resolver_installed: bool = False,
    player_target_frontier: set[str] | dict[str, Any] | None = None,
) -> dict[str, str]:
    """Return one monotone source-contract state per provider.

    Installed parser/resolver capabilities are global code facts, while evidence
    depth is provider-local. Never let one representative's deeper frontier
    advance or rewind a sibling in the same Learning cohort.
    """
    resolver_frontier = resolver_frontier or set()
    player_target_frontier = player_target_frontier or set()
    states: dict[str, str] = {}
    for provider_id in order:
        if provider_id not in frontier:
            continue
        if not parser_installed:
            states[provider_id] = "new_family_required"
        elif provider_id in player_target_frontier and resolver_installed:
            states[provider_id] = "player_target_observed"
        elif provider_id in resolver_frontier and not resolver_installed:
            states[provider_id] = "resolver_family_required"
        elif provider_id in resolver_frontier and resolver_installed:
            states[provider_id] = "resolver_installed_replay_required"
        else:
            states[provider_id] = "parser_installed_replay_required"
    return states


def source_contract_capability_state(
    order: list[str],
    frontier: set[str] | dict[str, Any],
    parser_installed: bool,
    resolver_frontier: set[str] | dict[str, Any] | None = None,
    resolver_installed: bool = False,
    player_target_frontier: set[str] | dict[str, Any] | None = None,
) -> tuple[list[str], list[str], str]:
    states = source_contract_provider_states(
        order,
        frontier,
        parser_installed,
        resolver_frontier,
        resolver_installed,
        player_target_frontier,
    )
    if not states:
        return [], [], "not_attested"
    deferred_states = {"new_family_required", "resolver_family_required"}
    deferred = [pid for pid in order if states.get(pid) in deferred_states]
    replay = [pid for pid in order if pid in states and pid not in set(deferred)]
    distinct = sorted(set(states.values()))
    status = distinct[0] if len(distinct) == 1 else "mixed_source_contract_frontier"
    return deferred, replay, status


def defer_attested_native_network_context(
    provider_id: str,
    state: dict[str, Any],
    info: dict[str, Any],
    queue: dict[str, Any],
) -> dict[str, Any]:
    """Route exact-byte native client/network evidence away from provider Repair.

    This is NOT a successful provider test. Only independent official TV
    app-selected zero + typed connection_error (same materialized provider JS)
    and independently tested Node TMDB A/B may activate this route. No override
    or fixture-specific provider patch is generated; next step is a real
    native OkHttp/DNS/TLS same-host replay.
    """
    frontier = queue.get("nativeRuntimeContextCausalFrontier")
    evidence = frontier.get(provider_id) if isinstance(frontier, dict) else None
    if not isinstance(evidence, dict) or evidence.get("providerMutationEligible") is not False:
        raise ValueError("unattested or unsafe native runtime deferral")
    if evidence.get("targetLayer") != "client_runtime_or_network":
        raise ValueError("native runtime evidence is not client-owned")
    state["lastStatus"] = "client_runtime_network_replay_required"
    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
    queue["pendingProviders"] = [
        pid for pid in queue.get("pendingProviders") or []
        if pid != provider_id
    ]
    queue["completedInCycle"] = unique([
        *(queue.get("completedInCycle") or []), provider_id,
    ])
    queue["clientRuntimeNetworkDeferredProviders"] = unique([
        *(queue.get("clientRuntimeNetworkDeferredProviders") or []), provider_id,
    ])
    queue["clientRuntimeNetworkDeferredProviderCount"] = len(
        queue["clientRuntimeNetworkDeferredProviders"]
    )
    return {
        "provider": provider_id,
        "coreHypothesis": info,
        "routeSearch": None,
        "routeRefresh": None,
        "resolved": False,
        "attempts": [],
        "finalLab": None,
        "nativeRuntimeContext": evidence,
        "blockedByClientOrNetwork": True,
        "providerMutationAttempted": False,
        "nativePlaybackAuthority": False,
        "publicationAuthority": False,
    }


def defer_new_source_contract_family(
    provider_id: str,
    state: dict[str, Any],
    info: dict[str, Any],
    queue: dict[str, Any],
) -> dict[str, Any]:
    """Preserve a new source-contract family as debt without legacy executor work."""
    provider_states = queue.get("sourceContractProviderStates")
    status = str(
        (provider_states.get(provider_id) if isinstance(provider_states, dict) else "")
        or queue.get("sourceContractFamilyExecutableStatus")
        or "new_family_required"
    )
    resolver_debt = status == "resolver_family_required"
    state["lastStatus"] = (
        "new_source_resolver_executable_required"
        if resolver_debt else "new_source_family_executable_required"
    )
    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
    queue["pendingProviders"] = [
        pid for pid in queue.get("pendingProviders") or []
        if pid != provider_id
    ]
    queue["completedInCycle"] = unique([
        *(queue.get("completedInCycle") or []), provider_id,
    ])
    return {
        "provider": provider_id,
        "coreHypothesis": info,
        "routeSearch": None,
        "routeRefresh": None,
        "resolved": False,
        "attempts": [],
        "finalLab": None,
        "sourceContractFamilyStatus": status,
        "independentSourceEvidenceNotNativePlayback": True,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--stage", type=Path, default=ROOT / "staging")
    p.add_argument("--health", type=Path, default=ROOT / "health-report.json")
    p.add_argument("--previous-state", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--provider", default="")
    p.add_argument("--provider-filter", default="", help="Explicit, comma-separated Learning cohort from the caller; never silently narrow it to family representatives.")
    p.add_argument("--batch-plan", type=Path, default=ROOT / "automation" / "provider-repair-batch-plan-latest.json", help="Exact current causal family plan; targeted workflows should pass their freshly rebuilt same-census plan.")
    p.add_argument("--budget-minutes", type=int, default=60)
    p.add_argument("--reserve-minutes", type=int, default=5)
    p.add_argument("--stream-safety-cap", type=int, default=40)
    args = p.parse_args()

    stage = args.stage.resolve()
    full_registry_path = stage / "candidates.json"
    full_registry = load_json(full_registry_path, {})
    previous = load_json(args.previous_state.resolve(), {})
    health = load_json(args.health.resolve(), {})
    health_config = load_json(ROOT / "health-config.json", {})
    manifest_authority = load_json(ROOT / "manifest.json", {})
    census_authority = load_json(ROOT / "automation" / "provider-census-status.json", {})
    # A diagnostic from an independent GitHub runner is usable to *defer*
    # an unrelated legacy Core executor only with the same official TV
    # source/run/fixture and currently materialized JS bytes. It never proves
    # NuvioTV playback, identity, or permission to mutate.
    source_history = load_json(
        ROOT / "automation" / "brain-catalogue-source-probe-history.json", {}
    )
    native_history = load_json(
        ROOT / "automation" / "brain-android-tv-emulator-history.json", {}
    )
    # Cross-client evidence is diagnostic-only; a known Node TMDB bootstrap
    # dependency plus *independent official TV connection failure* must not be
    # confused with a repairable provider JS defect. Bound it to exact active
    # bytes and official app-selected native source before routing it to Brain.
    native_context_frontier = attested_native_runtime_context(
        ROOT, manifest_authority, native_history,
        load_json(ROOT / "automation" / "brain-runtime-context-evidence.json", {}),
    )
    source_contract_frontier = attested_source_contract_frontier(
        source_history, native_history, manifest_authority, ROOT,
    )
    source_resolver_frontier = attested_source_resolver_frontier(
        source_history, native_history, manifest_authority, ROOT,
    )
    source_player_target_frontier = attested_source_player_target_frontier(
        source_history, native_history, manifest_authority, ROOT,
    )
    source_player_structures = attested_source_player_structure_frontier(
        source_history, native_history, manifest_authority, ROOT,
    )
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)

    order, info_by_id, queue = build_queue(health, previous, args.provider)
    queue["nativeRuntimeContextCausalFrontier"] = {
        provider: row for provider, row in native_context_frontier.items()
        if provider in info_by_id
    }
    queue["nativeRuntimeContextCausalProviderCount"] = len(
        queue["nativeRuntimeContextCausalFrontier"]
    )
    queue["nativeRuntimeContextCausalAuthority"] = (
        "exact-materialized-js-plus-official-tv-native-zero-client-transport-non-mutating"
    )
    queue["nativeRuntimeContextProviderMutationAllowed"] = False
    queue["clientRuntimeNetworkDeferredProviders"] = []
    queue["clientRuntimeNetworkDeferredProviderCount"] = 0
    # Learning may still investigate source parsing separately, but must first
    # exercise the shared network/client hypothesis. This field is NOT a
    # provider mutation or a playback acceptance gate.
    staged_candidates = candidate_map(full_registry)
    explicit_cohort = unique([
        norm(item) for item in args.provider_filter.split(",") if item.strip()
    ])
    if explicit_cohort:
        bad = [provider_id for provider_id in explicit_cohort
               if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", provider_id)]
        if bad:
            raise ValueError("invalid explicit Learning cohort provider: " + ",".join(bad))
        if args.provider and norm(args.provider) not in explicit_cohort:
            raise ValueError("single Learning target is outside explicit cohort")
        unavailable = [
            provider_id for provider_id in explicit_cohort
            if provider_id not in staged_candidates or provider_id not in info_by_id
        ]
        if unavailable:
            raise ValueError(
                "explicit Learning cohort lacks current staged/health evidence: "
                + ",".join(unavailable)
            )
    memory_exhausted = exhausted_repair_providers(
        load_json(ROOT / "automation" / "brain-repair-memory.json", {}),
        load_json(ROOT / "engine_v2" / "config" / "brain-policy.json", {}),
    )
    census_repair, repair_deferred, census_repair_authority = current_repair_priority(
        memory_exhausted,
        load_json(ROOT / "automation" / "provider-census-status.json", {}),
        info_by_id,
        staged_candidates,
    )
    handoff_state = load_json(ROOT / "automation" / "provider-repair-learn-handoff-v1.json", {})
    handoff_rows = handoff_state.get("providers") if isinstance(handoff_state.get("providers"), dict) else {}
    current_handoff, stale_handoff = current_handoff_rows(
        handoff_rows, census_authority, staged_candidates
    )
    current_repair_set = set(census_repair)
    force_followups = exact_force_learning_followups(
        load_json(ROOT / "automation" / "provider-brain-repair-latest.json", {}),
        staged_candidates,
        current_repair_set,
    )
    if force_followups:
        print(
            "FIELD_BRAIN_FORCE_EXACT_FOLLOWUP_ADMITTED "
            f"providers={','.join(sorted(force_followups))} "
            "proof_authority=false publication=false",
            flush=True,
        )
    handoff_exhausted = exhausted_handoff_repair_providers(
        current_handoff,
        current_repair_set,
        info_by_id,
        staged_candidates,
    )
    # Negative experiment memory can be sparse or absent on the publication
    # branch. Only an exact-current-census explicit handoff may override the
    # causal execution owner; legacy rows remain historical prior only.
    repair_deferred = unique([*repair_deferred, *handoff_exhausted])
    handoff_priority = [
        provider_id
        for provider_id in unique(list(current_handoff.keys()))
        if provider_id in current_repair_set
        and provider_id in info_by_id
        and provider_id in staged_candidates
        and isinstance(current_handoff.get(provider_id), dict)
        and str(current_handoff[provider_id].get("owner") or "") == "LEARN"
        and str(current_handoff[provider_id].get("status") or "") == "pending"
    ]
    # Current census evidence outranks historical experiment debt. A provider
    # that recovered to FULL/PARTIAL must not be reopened solely because an old
    # signature exhausted its variants. Conversely every current Repair target
    # deserves early Learning attention even before all variants are exhausted.
    repair_deferred_set = set(repair_deferred)
    if not args.provider and repair_deferred:
        # New Repair evidence reopens a provider even if an older Learning cycle
        # had already marked it complete. This is new-strategy debt, not a retry
        # of the same exhausted Core experiment.
        queue["completedInCycle"] = [
            provider_id for provider_id in queue.get("completedInCycle") or []
            if provider_id not in repair_deferred_set
        ]
        order = [
            *repair_deferred,
            *[provider_id for provider_id in order if provider_id not in repair_deferred_set],
        ]
    reconstruction_required = sorted(
        provider_id
        for provider_id, candidate in staged_candidates.items()
        if candidate.get("provider_base_reconstruction_required") is True
    )
    reconstruction_required_set = set(reconstruction_required)
    if not args.provider:
        # The canonical current census is the first Learning authority. Broad
        # clean-reconstruction debt is important, but it must not starve current
        # broken providers inside a finite Learning slot.
        order = authoritative_learning_order(
            order,
            handoff_priority,
            census_repair,
            repair_deferred,
            reconstruction_required,
            info_by_id,
            staged_candidates,
        )

    batch_plan = load_json(args.batch_plan.resolve(), {})
    family_context = causal_family_context(batch_plan)
    brain_owned_repair, brain_owner_authority = brain_owned_current_repair_providers(
        batch_plan, census_authority
    )
    causal_group_order: list[str] = []
    learning_scope = repair_learning_scope(
        order,
        explicit_cohort,
        handoff_priority,
        brain_owned_repair,
        info_by_id,
        staged_candidates,
    )

    # Current Repair debt is the bounded execution scope. The broad catalogue
    # remains observable Learning backlog, but it cannot dilute a repair phase
    # into one provider-local family per catalogue entry.
    # An explicit cohort remains fair-share authority even when its single oracle
    # is also supplied through --provider (Architecture FORCE / targeted replay).
    # Otherwise a one-provider cohort silently loses the 240s oracle cap and may
    # consume the entire multi-hour Learning slot.
    fair_handoff = bool(learning_scope) and (not bool(args.provider) or bool(explicit_cohort))
    portfolio_deferred = [
        provider_id for provider_id in order if provider_id not in set(learning_scope)
    ] if fair_handoff else []
    full_handoff_order = list(learning_scope)
    family_frontier: list[str] = []
    family_deferred: list[str] = []
    if fair_handoff:
        scoped_order, causal_group_order = causal_batch_round_robin(
            full_handoff_order, batch_plan
        )
        family_frontier, family_deferred = causal_family_frontier(
            scoped_order, batch_plan, info_by_id
        )
        # Execute the strongest oracle from every family first, then its
        # siblings in the same bounded phase. Each completed experiment updates
        # phase memory before the next provider, so a proven family hypothesis
        # can accelerate siblings without skipping their own current-byte gates.
        order = unique([*family_frontier, *family_deferred])

    queue["explicitLearningCohort"] = explicit_cohort
    queue["explicitLearningCohortCount"] = len(explicit_cohort)
    queue["brainOwnedCurrentRepairProviders"] = brain_owned_repair
    queue["brainOwnedCurrentRepairProviderCount"] = len(brain_owned_repair)
    queue["brainOwnedCurrentRepairAuthority"] = brain_owner_authority
    queue["repairLearningScopeProviders"] = learning_scope
    queue["repairLearningScopeProviderCount"] = len(learning_scope)
    queue["repairLearningScopePolicy"] = (
        "explicit-cohort-current-debt-only"
        if explicit_cohort else "current-causal-brain-owner-plus-explicit-learn-handoff"
    )
    queue["repairLearningDeferredPortfolioProviders"] = portfolio_deferred
    queue["repairLearningDeferredPortfolioProviderCount"] = len(portfolio_deferred)
    queue["fastRepairHandoffProviders"] = handoff_priority
    queue["fastRepairHandoffProviderCount"] = len(handoff_priority)
    queue["staleRepairHandoffProviders"] = stale_handoff
    queue["staleRepairHandoffProviderCount"] = len(stale_handoff)
    queue["repairHandoffFreshnessAuthority"] = "exact-current-census-or-exact-remat-provider-digest"
    queue["fastRepairHandoffAuthority"] = "provider-repair-learn-handoff-v1.json"
    queue["fastRepairExhaustedHandoffProviders"] = handoff_exhausted
    queue["fastRepairExhaustedHandoffProviderCount"] = len(handoff_exhausted)
    queue["fastRepairHandoffCausalBatchOrder"] = causal_group_order
    queue["fastRepairHandoffCausalBatchCount"] = len(causal_group_order)
    queue["fastRepairHandoffOrderingPolicy"] = "causal-batch-round-robin"
    # Keep the current-repair family wave map for observability even though
    # this phase executes only the first representative frontier.
    causal_waves = causal_family_waves(full_handoff_order, batch_plan, max_parallel=4) if fair_handoff else []
    queue["fastRepairHandoffCausalWaves"] = causal_waves
    queue["fastRepairHandoffCausalWaveCount"] = len(causal_waves)
    queue["fastRepairHandoffCausalWaveMaxParallel"] = 4
    queue["fastRepairHandoffParallelExecutionEnabled"] = False
    queue["fastRepairHandoffFamilyFrontierProviders"] = family_frontier
    queue["fastRepairHandoffFamilyFrontierCount"] = len(family_frontier)
    queue["fastRepairHandoffDeferredFamilySiblings"] = []
    queue["fastRepairHandoffDeferredFamilySiblingCount"] = 0
    queue["fastRepairHandoffScheduledFamilySiblings"] = family_deferred
    queue["fastRepairHandoffScheduledFamilySiblingCount"] = len(family_deferred)
    queue["fastRepairHandoffFamilyFrontierPolicy"] = (
        "strongest-representatives-first-then-siblings-with-phase-memory"
    )
    queue["fastRepairHandoffMaxAttemptsPerProviderThisPhase"] = 1 if fair_handoff else 0
    queue["fastRepairHandoffMaxOracleAttemptsPerProviderThisPhase"] = 3 if fair_handoff else 0
    queue["fastRepairHandoffMaxEvolvedAttemptsPerProviderThisPhase"] = 3 if fair_handoff else 0
    source_family_parser_ready = (
        source_family_parser_installed(ROOT) if source_contract_frontier else False
    )
    source_family_resolver_ready = (
        source_family_resolver_installed(ROOT) if source_resolver_frontier else False
    )
    source_contract_provider_states_map = source_contract_provider_states(
        order,
        source_contract_frontier,
        source_family_parser_ready,
        source_resolver_frontier,
        source_family_resolver_ready,
        source_player_target_frontier,
    )
    source_contract_deferred, source_contract_replay, source_contract_status = (
        source_contract_capability_state(
            order,
            source_contract_frontier,
            source_family_parser_ready,
            source_resolver_frontier,
            source_family_resolver_ready,
            source_player_target_frontier,
        )
    )
    queue["sourceContractProviderStates"] = source_contract_provider_states_map
    queue["sourceContractFamilyDeferredProviders"] = source_contract_deferred
    queue["sourceContractFamilyDeferredProviderCount"] = len(source_contract_deferred)
    queue["sourceContractFamilyReplayProviders"] = source_contract_replay
    queue["sourceContractFamilyReplayProviderCount"] = len(source_contract_replay)
    queue["sourceContractResolverProviders"] = [
        pid for pid in order if pid in source_resolver_frontier
    ]
    queue["sourceContractPlayerTargetProviders"] = [
        pid for pid in order if pid in source_player_target_frontier
    ]
    queue["sourceContractPlayerTargetProviderCount"] = len(
        queue["sourceContractPlayerTargetProviders"]
    )
    queue["sourceContractPlayerTargetStructures"] = {
        pid: source_player_structures[pid]
        for pid in order
        if pid in source_player_structures and pid in source_player_target_frontier
    }
    queue["sourceContractPlayerTargetStructureProviderCount"] = len(
        queue["sourceContractPlayerTargetStructures"]
    )
    queue["sourceContractPlayerTargetStructureAuthority"] = (
        "exact-parent-sanitized-player-target-structure-diagnostic-only"
    )
    queue["sourceContractResolverProviderCount"] = len(
        queue["sourceContractResolverProviders"]
    )
    queue["sourceContractResolverContract"] = (
        RESOLVER_CONTRACT if queue["sourceContractResolverProviders"] else ""
    )
    queue["sourceContractResolverInstalled"] = source_family_resolver_ready
    queue["sourceContractFamilyEvidenceAuthority"] = (
        "native-parent-and-independent-source-exact-current-js-diagnostic-only"
    )
    queue["sourceContractFamilyExecutableStatus"] = source_contract_status
    print(
        "FIELD_BRAIN_SOURCE_FAMILY_CAPABILITY "
        f"parser_installed={str(source_family_parser_ready).lower()} "
        f"resolver_attested={len(queue['sourceContractResolverProviders'])} "
        f"resolver_installed={str(source_family_resolver_ready).lower()} "
        f"player_target={len(queue['sourceContractPlayerTargetProviders'])} "
        f"player_structure={queue['sourceContractPlayerTargetStructureProviderCount']} "
        f"deferred={len(source_contract_deferred)} replay={len(source_contract_replay)} "
        f"status={source_contract_status}",
        flush=True,
    )
    queue["deferredRepairProviders"] = unique([*repair_deferred, *source_contract_deferred])
    queue["deferredRepairProviderCount"] = len(queue["deferredRepairProviders"])
    queue["deferredRepairReason"] = "repair_experiment_variants_exhausted_new_strategy_required"
    queue["deferredRepairAuthorities"] = [
        "brain-repair-memory.json",
        "provider-repair-learn-handoff-v1.json",
    ]
    queue["censusRepairProviders"] = census_repair
    queue["censusRepairProviderCount"] = len(census_repair)
    queue["censusRepairAuthority"] = census_repair_authority
    queue["cleanReconstructionRequiredProviders"] = reconstruction_required
    queue["cleanReconstructionRequiredCount"] = len(reconstruction_required)
    queue["cleanReconstructionAuthoringPolicy"] = "niakvio-owned-v2"
    queue["legacyExecutableSeedAllowed"] = False
    provider_state = queue.setdefault("providerState", {})
    deadline = time.time() + max(1, args.budget_minutes) * 60
    work_deadline = deadline - max(0, args.reserve_minutes) * 60
    retry_next: list[str] = []
    processed: list[str] = []
    run_results: list[dict[str, Any]] = []
    combined_rounds: list[dict[str, Any]] = []
    combined_plans: dict[str, Any] = {}
    phase_experiment_ledger: list[dict[str, Any]] = []
    phase_learning_state = scrub_legacy_provisional_positive_memory(previous)
    phase_learning_state["publicationAllowed"] = False
    phase_learning_state["productionWritesAllowed"] = False
    current_repair_memory = load_json(
        ROOT / "automation" / "brain-repair-memory.json", {}
    )
    for force_provider, force_evidence in sorted(force_followups.items()):
        phase_learning_state, seeded = seed_exact_force_repair_negative(
            phase_learning_state,
            current_repair_memory,
            force_provider,
            force_evidence,
        )
        if seeded:
            print(
                "FIELD_BRAIN_FORCE_DIAGNOSTIC_SEED "
                f"provider={force_provider} "
                f"profile={str(force_evidence.get('sourceProfile') or '')} "
                f"source_run={str(force_evidence.get('sourceRepairRunId') or '')} "
                "attempts_incremented=false failures_incremented=false "
                "proof_authority=false publication=false",
                flush=True,
            )
    phase_learning_state_path = output / "phase-learning-state.json"
    write_json(phase_learning_state_path, phase_learning_state)

    interrupted_provider = ""
    no_candidate_byte_change_details: list[dict[str, Any]] = []
    lab_session = (
        LearningLabSession(work_deadline)
        if source_family_parser_ready or any(pid not in source_contract_frontier for pid in order)
        else None
    )
    try:
        for provider_id in order:
            if time.time() >= work_deadline:
                break
            full_registry = load_json(full_registry_path, {})
            if provider_id not in candidate_map(full_registry):
                retry_next.append(provider_id)
                continue
    
            state = provider_state.setdefault(provider_id, {"attemptCount": 0, "fixtureCursor": {}})
            run_dir = output / "providers" / provider_id
            run_dir.mkdir(parents=True, exist_ok=True)
            info = info_by_id.get(provider_id, {"provider": provider_id, "status": "", "needs_route_search": False})
            transport_inconclusive = baseline_transport_inconclusive(info)
            if transport_inconclusive is not None:
                run_results.append(defer_baseline_transport_inconclusive(
                    provider_id, state, info, queue, transport_inconclusive
                ))
                processed.append(provider_id)
                print(
                    "FIELD_BRAIN_LEARNING_BASELINE_TRANSPORT "
                    f"provider={provider_id} "
                    "transport_inconclusive=true "
                    "provider_mutations=0 proof_authority=false publication=false",
                    flush=True,
                )
                continue
            payload_conflict = baseline_payload_conflict(info)
            if payload_conflict is not None:
                run_results.append(defer_baseline_payload_conflict(
                    provider_id, state, info, queue, payload_conflict
                ))
                processed.append(provider_id)
                print(
                    "FIELD_BRAIN_LEARNING_BASELINE_PAYLOAD_CONFLICT "
                    f"provider={provider_id} "
                    "cross_fixture_duplicate_duration=true "
                    "provider_mutations=0 proof_authority=false publication=false",
                    flush=True,
                )
                continue
            baseline_mismatch = baseline_candidate_sha_mismatch(
                info, staged_candidates.get(provider_id) or {}
            )
            if baseline_mismatch is not None:
                run_results.append(defer_baseline_candidate_mismatch(
                    provider_id, state, info, queue, baseline_mismatch
                ))
                processed.append(provider_id)
                print(
                    "FIELD_BRAIN_LEARNING_BASELINE_CANDIDATE_MISMATCH "
                    f"provider={provider_id} "
                    f"health_sha={baseline_mismatch['healthSha256'][:12]} "
                    f"candidate_sha={baseline_mismatch['candidateSha256'][:12]} "
                    "provider_mutations=0 proof_authority=false publication=false",
                    flush=True,
                )
                continue
            if provider_id in queue["nativeRuntimeContextCausalFrontier"]:
                run_results.append(
                    defer_attested_native_network_context(provider_id, state, info, queue)
                )
                processed.append(provider_id)
                print(
                    "FIELD_BRAIN_LEARNING_NATIVE_NETWORK_DEFER "
                    f"provider={provider_id} provider_mutations=0 "
                    "evidence=exact_js_node_tmdb_and_official_tv_connection "
                    "target_layer=client_runtime_or_network "
                    "native_playback=false publication=false",
                    flush=True,
                )
                continue
            if provider_id in source_contract_deferred:
                run_results.append(
                    defer_new_source_contract_family(provider_id, state, info, queue)
                )
                processed.append(provider_id)
                print(
                    "FIELD_BRAIN_LEARNING_SOURCE_CONTRACT_DEFER "
                    f"provider={provider_id} old_profiles_executed=0 "
                    f"status={source_contract_status} native_playback=false "
                    "publication=false",
                    flush=True,
                )
                continue
            provider_deadline = work_deadline
            isolated_family_oracle = bool(
                fair_handoff
                and len(order) == 1
                and provider_id in set(family_frontier)
            )
            oracle_max_attempts = 3 if isolated_family_oracle else 1
            if fair_handoff:
                remaining_providers = max(1, len(order) - len(processed))
                # The strongest representative is the family's causal oracle.
                # Give it enough time to produce a complete verdict before siblings
                # consume the shorter fanout slices.
                fair_cap = (
                    FAIR_HANDOFF_SINGLE_ORACLE_SECONDS
                    if len(order) == 1 or provider_id in set(family_frontier)
                    else FAIR_HANDOFF_SMALL_COHORT_SECONDS if len(order) <= 3
                    else FAIR_HANDOFF_MULTI_MAX_SECONDS
                )
                fair_seconds = max(
                    FAIR_HANDOFF_MIN_SECONDS,
                    min(
                        fair_cap,
                        int(max(1.0, work_deadline - time.time()) / remaining_providers),
                    ),
                )
                provider_deadline = min(work_deadline, time.time() + fair_seconds)
                print(
                    "FIELD_BRAIN_HANDOFF_FAIR_SHARE "
                    f"provider={provider_id} max_attempts={oracle_max_attempts} "
                    f"evolved_max_attempts=3 isolated_oracle={str(isolated_family_oracle).lower()} "
                    f"slice_seconds={fair_seconds} "
                    f"remaining_providers={remaining_providers}"
                )

            route = None
            route_refresh: dict[str, Any] | None = None
            if bool(info.get("needs_route_search")) and time.time() < provider_deadline:
                route, route_refresh = route_refresh_with_budget_scope(
                    provider_id,
                    run_dir,
                    stage,
                    provider_deadline,
                    work_deadline,
                    fair_handoff,
                )
    
            provider_cloudflare_clearance = (
                learning_cloudflare_clearance(provider_id)
                if time.time() < provider_deadline
                else {"status": "not-needed"}
            )
            if provider_cloudflare_clearance.get("status") not in {"", "not-needed"}:
                print(
                    "FIELD_BRAIN_CLOUDFLARE_BYPASS "
                    f"provider={provider_id} status={provider_cloudflare_clearance.get('status')} "
                    f"cookies={len(provider_cloudflare_clearance.get('cookies') or [])} "
                    f"via={provider_cloudflare_clearance.get('via') or 'none'} "
                    "proof_authority=false publication=false",
                    flush=True,
                )
            provider_attempts: list[dict[str, Any]] = []
            seen_experiment_identities: set[tuple[str, ...]] = set()
            seen_no_executable_mechanisms: set[tuple[str, ...]] = set()
            seen_candidate_shas: set[str] = set()
            staged_initial_sha = str(
                (staged_candidates.get(provider_id) or {}).get("sha256") or ""
            ).strip().casefold()
            if re.fullmatch(r"[0-9a-f]{64}", staged_initial_sha):
                seen_candidate_shas.add(staged_initial_sha)
            no_candidate_byte_change: dict[str, Any] | None = None
            final_lab: dict[str, Any] | None = None
            resolved = False
            provisional_strict_replay = False
            provisional_descriptor: dict[str, Any] | None = None
            attempts_this_phase = 0
    
            while time.time() < work_deadline and not (
                isinstance(route_refresh, dict) and route_refresh.get("ok") is False
            ):
                full_registry = load_json(full_registry_path, {})
                target_path = run_dir / "candidates.json"
                write_json(target_path, targeted_registry(full_registry, provider_id))
    
                attempt_no = int(state.get("attemptCount") or 0) + 1
                attempt_dir = run_dir / f"attempt-{attempt_no}"
                attempt_dir.mkdir(parents=True, exist_ok=True)
                parent_contradiction: dict[str, Any] | None = None
                try:
                    provider_source_contract_status = str(
                        source_contract_provider_states_map.get(provider_id) or source_contract_status
                    )
                    resolver_replay = (
                        source_family_resolver_ready
                        and provider_id in source_resolver_frontier
                        and provider_source_contract_status == "resolver_installed_replay_required"
                    )
                    player_structure = source_player_structures.get(provider_id) or {}
                    request_contract_replay = (
                        source_family_resolver_ready
                        and provider_id in source_player_target_frontier
                        and provider_source_contract_status == "player_target_observed"
                        and player_structure.get("resolvedTargetRequestBootstrapObserved") is True
                    )
                    handoff_row = (
                        current_handoff.get(provider_id)
                        if isinstance(current_handoff.get(provider_id), dict)
                        else {}
                    )
                    handoff_profile = str(handoff_row.get("preferredProfile") or "").strip().casefold()
                    handoff_failure = str(handoff_row.get("preferredFailureClass") or "").strip().casefold()
                    handoff_reason = str(handoff_row.get("preferredReason") or "").strip().casefold()
                    exact_parent: dict[str, Any] = {"status": "not_attempted"}
                    # A published-only Learning baseline cannot execute a
                    # script-fetch successor if its Fast exploratory parent
                    # was the bytecode that actually reached the player.
                    # Recreate it once by content SHA, never trust metadata
                    # alone or silently declare the previous HTML replayed.
                    if attempts_this_phase == 0 and not request_contract_replay and not resolver_replay:
                        exact_parent = restore_exact_fast_player_parent(
                            stage, full_registry_path, provider_id, handoff_row,
                        )
                        if exact_parent["status"] == "restored_sandbox_only":
                            full_registry = load_json(full_registry_path, {})
                            write_json(target_path, targeted_registry(full_registry, provider_id))
                            print(
                                "FIELD_BRAIN_FAST_EXACT_CHILD_RECREATED "
                                f"provider={provider_id} "
                                f"parent={exact_parent['parentSha256'][:12]} "
                                f"child={exact_parent['childSha256'][:12]} "
                                "baseline_retest_required=true publication=false",
                                flush=True,
                            )
                        elif handoff_row.get("preferredSourceChildSha256"):
                            print(
                                "FIELD_BRAIN_FAST_EXACT_CHILD_UNAVAILABLE "
                                f"provider={provider_id} reason={exact_parent['reason']} "
                                "publication=false",
                                flush=True,
                            )
                    active_stage_record = candidate_map(full_registry).get(provider_id) or {}
                    blocked_exact_successor = fast_exact_child_successor_blocked(
                        handoff_row,
                        exact_parent,
                        str(active_stage_record.get("sha256") or ""),
                    )
                    handoff_valid = bool(
                        not blocked_exact_successor
                        and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", handoff_profile)
                        and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", handoff_failure)
                    )
                    if blocked_exact_successor:
                        print(
                            "FIELD_BRAIN_FAST_PREREQUISITE_REQUIRED "
                            f"provider={provider_id} source_child_missing=true "
                            "script_successor_suppressed=true "
                            "action=brain-replan-current-parent proof_authority=false "
                            "publication=false",
                            flush=True,
                        )
                    preferred_profile = (
                        PLAYER_REQUEST_CONTRACT_PROFILE
                        if request_contract_replay else
                        RESOLVER_STRATEGY_ID if resolver_replay else
                        handoff_profile if handoff_valid else ""
                    )
                    preferred_failure_class = (
                        PLAYER_REQUEST_CONTRACT_FAILURE
                        if request_contract_replay else
                        RESOLVER_FAILURE_CLASS if resolver_replay else
                        handoff_failure if handoff_valid else ""
                    )
                    causal_failure_class = (
                        str(handoff_row.get("preferredSourceFailureClass") or "").strip().casefold()
                        if blocked_exact_successor else
                        "media_extraction_gap"
                        if provider_id in source_player_target_frontier
                        else handoff_failure if handoff_valid else ""
                    )
                    if causal_failure_class and not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", causal_failure_class):
                        causal_failure_class = ""
                    if handoff_valid and not request_contract_replay and not resolver_replay:
                        print(
                            "FIELD_BRAIN_FAST_CAUSAL_HANDOFF_CONSUMED "
                            f"provider={provider_id} profile={handoff_profile} "
                            f"failure={handoff_failure} reason={handoff_reason or 'unspecified'} "
                            "proof_authority=false publication=false",
                            flush=True,
                        )

                    # Older executed negatives predate per-experiment network
                    # telemetry. Replay the exact installed implementation once
                    # in a temporary child memory, enrich the historical row,
                    # and keep its attempts/failures/outcome unchanged. When an
                    # exact FORCE frontier exists, its sourceProfile owns the
                    # missing execution telemetry; its profile names the *next*
                    # strategy and must not steal diagnostic attribution.
                    exact_force = force_followups.get(provider_id)
                    diagnostic_profile = diagnostic_replay_profile(
                        preferred_profile,
                        exact_force,
                        attempts_this_phase,
                    )
                    diagnostic_target = (
                        missing_network_diagnostic_negative(
                            phase_learning_state,
                            provider_id,
                            diagnostic_profile,
                        )
                        if diagnostic_profile else None
                    )
                    if diagnostic_target is not None:
                        diagnostic_state = diagnostic_replay_memory(
                            phase_learning_state,
                            diagnostic_target,
                        )
                        diagnostic_state_path = attempt_dir / "diagnostic-learning-state.json"
                        write_json(diagnostic_state_path, diagnostic_state)
                        diagnostic_output = attempt_dir / "diagnostic-network-replay"
                        diagnostic_failure_class = diagnostic_replay_failure_class(
                            diagnostic_target,
                            exact_force,
                            diagnostic_profile,
                            preferred_failure_class,
                            causal_failure_class,
                        )
                        diagnostic_repair = repair_attempt(
                            provider_id,
                            stage,
                            target_path,
                            diagnostic_output,
                            diagnostic_state_path,
                            provider_deadline,
                            preferred_profile=diagnostic_profile,
                            preferred_failure_class=diagnostic_failure_class,
                            causal_failure_class=diagnostic_failure_class,
                        )
                        # Diagnostic replay never owns the staged registry.
                        write_json(target_path, targeted_registry(full_registry, provider_id))
                        diagnostic_plans = (
                            (diagnostic_repair.get("report") or {}).get("brain") or {}
                        ).get("plans") or {}
                        diagnostic_plan: dict[str, Any] = {}
                        for value in diagnostic_plans.values():
                            if (
                                isinstance(value, dict)
                                and norm(value.get("providerId")) == provider_id
                            ):
                                diagnostic_plan = value
                                break
                        diagnostic_summary = repair_network_execution_summary(
                            diagnostic_repair,
                            diagnostic_profile,
                        )
                        diagnostic_delta = repair_network_execution_delta(
                            diagnostic_repair,
                            diagnostic_profile,
                        )
                        target_fingerprint = str(
                            diagnostic_target.get("strategyImplementationFingerprint") or ""
                        ).strip().casefold()
                        if int(diagnostic_repair.get("accepted") or 0) > 0:
                            # A previously negative implementation changed
                            # outcome. Remove only that exact historical
                            # implementation from this phase so the normal path
                            # can revalidate and, if still green, promote it
                            # through the ordinary strict gates.
                            phase_learning_state = diagnostic_replay_memory(
                                phase_learning_state,
                                diagnostic_target,
                            )
                            write_json(phase_learning_state_path, phase_learning_state)
                            print(
                                "FIELD_BRAIN_DIAGNOSTIC_REPLAY_CHANGED "
                                f"provider={provider_id} profile={preferred_profile} "
                                f"fingerprint={target_fingerprint[:12]} "
                                "outcome=accepted action=normal_revalidation_required "
                                "publication=false",
                                flush=True,
                            )
                        else:
                            backfill = diagnostic_network_backfill_entry(
                                diagnostic_target,
                                diagnostic_plan,
                                diagnostic_summary,
                                diagnostic_delta,
                            )
                            if backfill is not None:
                                phase_experiment_ledger.append(backfill)
                                phase_learning_state = apply_diagnostic_network_backfill(
                                    phase_learning_state,
                                    backfill,
                                )
                                write_json(phase_learning_state_path, phase_learning_state)
                                summary = backfill["networkExecutionSummary"]
                                print(
                                    "FIELD_BRAIN_DIAGNOSTIC_NETWORK_BACKFILL "
                                    f"provider={provider_id} profile={diagnostic_profile} "
                                    f"fingerprint={target_fingerprint[:12]} "
                                    f"requests={int(summary.get('providerRequestCount') or 0)} "
                                    f"successful={int(summary.get('successfulProviderRequestCount') or 0)} "
                                    f"network_failures={int(summary.get('networkFailureCount') or 0)} "
                                    f"deepest={str(summary.get('deepestStage') or 'none')} "
                                    f"request_delta={int((backfill.get('networkExecutionDelta') or {}).get('providerRequestDelta') or 0)} "
                                    f"success_delta={int((backfill.get('networkExecutionDelta') or {}).get('successfulProviderRequestDelta') or 0)} "
                                    f"continuation_requests={int(summary.get('playerContinuationRequestCount') or 0)} "
                                    f"continuation_2xx={int((summary.get('playerContinuationStatusBuckets') or {}).get('2xx') or 0)} "
                                    f"continuation_4xx={int((summary.get('playerContinuationStatusBuckets') or {}).get('4xx') or 0)} "
                                    f"continuation_network={int((summary.get('playerContinuationStatusBuckets') or {}).get('network') or 0)} "
                                    f"external_script_requests={int(summary.get('externalScriptBootstrapRequestCount') or 0)} "
                                    f"external_script_2xx={int((summary.get('externalScriptBootstrapStatusBuckets') or {}).get('2xx') or 0)} "
                                    f"external_script_4xx={int((summary.get('externalScriptBootstrapStatusBuckets') or {}).get('4xx') or 0)} "
                                    f"stage_advanced={str(bool((backfill.get('networkExecutionDelta') or {}).get('stageAdvanced'))).lower()} "
                                    "attempts_incremented=false failures_incremented=false "
                                    "publication=false",
                                    flush=True,
                                )
                            else:
                                print(
                                    "FIELD_BRAIN_DIAGNOSTIC_NETWORK_BACKFILL "
                                    f"provider={provider_id} profile={diagnostic_profile} "
                                    f"fingerprint={target_fingerprint[:12]} "
                                    "status=unavailable reason=fingerprint-or-summary-mismatch "
                                    "publication=false",
                                    flush=True,
                                )

                    # This exact SHA comes from the live Repair input, not
                    # the initially staged snapshot or an old Learning run.
                    current_candidate = candidate_map(full_registry).get(provider_id, {})
                    current_parent_sha256 = (
                        str(current_candidate.get("sha256") or "")
                        if isinstance(current_candidate, dict) else ""
                    )
                    current_parent_sha256 = current_parent_sha256.strip().casefold()
                    if re.fullmatch(r"[0-9a-f]{64}", current_parent_sha256):
                        seen_candidate_shas.add(current_parent_sha256)
                    followup = choose_causal_followup(
                        phase_learning_state,
                        provider_id,
                        current_parent_sha256=current_parent_sha256,
                    )
                    # One newly persisted FORCE frontier may outrank older
                    # Learning memory on the first phase attempt only, but its
                    # successor is not causal authority until role-attributed
                    # telemetry proves that sourceProfile actually exercised
                    # its own request capability.
                    exact_force_causal = exact_force_source_causal_exercise(
                        phase_learning_state,
                        provider_id,
                        exact_force,
                    )
                    exact_force_successor = exact_force_source_successor_authorized(
                        phase_learning_state,
                        provider_id,
                        exact_force,
                    )
                    if (exact_force is not None and attempts_this_phase == 0
                            and not resolver_replay and not request_contract_replay):
                        if exact_force_successor is True:
                            followup = exact_force
                            print(
                                "FIELD_BRAIN_FORCE_EXACT_FOLLOWUP_CONSUMED "
                                f"provider={provider_id} run={exact_force['sourceRepairRunId']} "
                                f"parent={exact_force['parentArtifactSha256'][:12]} "
                                f"profile={exact_force['profile']} "
                                f"successful_player_delta={int(exact_force['successfulPlayerResponseDelta'])} "
                                "source_causal_exercise=true successor_authorized=true "
                                "proof_authority=false publication=false",
                                flush=True,
                            )
                        else:
                            # Remove only the same successor preference carried
                            # by this unproven FORCE handoff. Keep its refined
                            # failure class so the planner can rotate to another
                            # installed media-extraction capability.
                            if (
                                handoff_valid
                                and handoff_profile == str(exact_force.get("profile") or "")
                                and handoff_failure == str(exact_force.get("failureClass") or "")
                            ):
                                preferred_profile = ""
                                preferred_failure_class = ""
                                causal_failure_class = str(
                                    exact_force.get("failureClass") or causal_failure_class
                                ).strip().casefold()
                            hold_internal_frontier = (
                                exact_force_causal is True and exact_force_successor is False
                            )
                            print(
                                "FIELD_BRAIN_FORCE_EXACT_FOLLOWUP_SKIPPED "
                                f"provider={provider_id} run={exact_force['sourceRepairRunId']} "
                                f"source_profile={exact_force.get('sourceProfile') or 'none'} "
                                f"source_causal_exercise={str(exact_force_causal).lower() if isinstance(exact_force_causal, bool) else 'unknown'} "
                                f"successor_authorized={str(exact_force_successor).lower() if isinstance(exact_force_successor, bool) else 'unknown'} "
                                f"action={'hold-source-internal-frontier' if hold_internal_frontier else 'planner-rotation'} "
                                "proof_authority=false publication=false",
                                flush=True,
                            )
                            if hold_internal_frontier:
                                state["lastStatus"] = "exact_force_internal_frontier_pending"
                                state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                                break
                    if (
                        blocked_exact_successor and isinstance(followup, dict)
                        and followup.get("profile") == PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
                    ):
                        # Old HTML-player debt came from a different child,
                        # not the currently executed published baseline.
                        followup = None
                        print(
                            "FIELD_BRAIN_FAST_STALE_SCRIPT_FOLLOWUP_SUPPRESSED "
                            f"provider={provider_id} reason=child_sha_not_recreated "
                            "next=source-prerequisite-brain-generator publication=false",
                            flush=True,
                        )
                    if followup is not None:
                        staged_record = staged_candidates.get(provider_id) or {}
                        staged_hash = (
                            str(staged_record.get("sha256") or "")
                            if isinstance(staged_record, dict) else ""
                        )
                        if preserve_exact_script_continuation_handoff(
                            handoff_row, followup,
                            attempts_this_phase=attempts_this_phase,
                            staged_artifact_sha256=staged_hash,
                        ):
                            # A later executed same-parent script GET is stronger
                            # than an older HTML-only "fetch the script" hint.
                            # Only the first new implementation attempt is
                            # protected; negative-memory rotation remains live.
                            print(
                                "FIELD_BRAIN_SCRIPT_FRONTIER_HANDOFF_PRESERVED "
                                f"provider={provider_id} profile={preferred_profile} "
                                f"stale_profile={followup['profile']} "
                                "script_2xx_observed=true continuation_executed=false "
                                "exact_parent=true proof_authority=false",
                                flush=True,
                            )
                        elif preserve_exact_player_script_fetch_handoff(
                            handoff_row, followup,
                            attempts_this_phase=attempts_this_phase,
                            staged_artifact_sha256=staged_hash,
                        ):
                            # The latest executed player HTML already exposes
                            # unfetched same-origin JS resources. A generic
                            # historical 4xx/session or V2 memory row cannot
                            # replace that stricter, currently evidenced method.
                            print(
                                "FIELD_BRAIN_PLAYER_SCRIPT_FETCH_HANDOFF_PRESERVED "
                                f"provider={provider_id} profile={preferred_profile} "
                                f"stale_profile={followup['profile']} "
                                "same_origin_script_unfetched=true "
                                "exact_parent=true proof_authority=false",
                                flush=True,
                            )
                        else:
                            preferred_profile = followup["profile"]
                            preferred_failure_class = followup["failureClass"]
                            causal_failure_class = followup["failureClass"]
                            print(
                                format_causal_followup_log(provider_id, followup),
                                flush=True,
                            )

                    repair = repair_attempt(
                        provider_id,
                        stage,
                        target_path,
                        attempt_dir,
                        phase_learning_state_path,
                        provider_deadline,
                        preferred_profile=preferred_profile,
                        preferred_failure_class=preferred_failure_class,
                        causal_failure_class=causal_failure_class,
                        require_published_parent_parity=(
                            str(info.get("status") or "").strip().casefold() == "healthy"
                            or int(info.get("published_streams_playable") or 0) > 0
                        ),
                        cloudflare_clearance=provider_cloudflare_clearance,
                    )
                    parent_contradiction = repair_parent_baseline_contradiction(info, repair)
                    if parent_contradiction is not None:
                        print(
                            "FIELD_BRAIN_HARNESS_PARENT_CONTRADICTION "
                            f"provider={provider_id} "
                            f"published_status={parent_contradiction['publishedStatus']} "
                            f"published_playable={parent_contradiction['publishedStreamsPlayable']} "
                            f"baseline_statuses={','.join(parent_contradiction['baselineStatuses']) or 'none'} "
                            f"baseline_playable={parent_contradiction['baselineStreamsPlayable']} "
                            "negative_memory=false proof_authority=false publication=false",
                            flush=True,
                        )
                except BudgetExhausted as error:
                    state["lastStatus"] = "fair_share_slice_exhausted"
                    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                    print(
                        "FIELD_BRAIN_HANDOFF_SLICE_EXHAUSTED "
                        f"provider={provider_id} stage=repair reason={error}"
                    )
                    break
                merge_target_candidate(full_registry_path, target_path, provider_id)
                merged_candidate = candidate_map(load_json(target_path, {})).get(provider_id) or {}
                merged_sha256 = str(merged_candidate.get("sha256") or "").strip().casefold()
                if re.fullmatch(r"[0-9a-f]{64}", merged_sha256):
                    seen_candidate_shas.add(merged_sha256)
                brain_plans = ((repair["report"].get("brain") or {}).get("plans") or {})
                provider_plan: dict[str, Any] = {}
                for key, value in brain_plans.items():
                    combined_plans[str(key)] = value
                    if (
                        isinstance(value, dict)
                        and str(value.get("providerId") or "").strip().casefold() == provider_id
                    ):
                        provider_plan = value
                if provider_plan:
                    profiles = ",".join(
                        str(value)
                        for value in provider_plan.get("allowedProfiles") or []
                        if str(value)
                    ) or "none"
                    print(
                        "FIELD_BRAIN_PROVIDER_PLAN "
                        f"provider={provider_id} "
                        f"failure={str(provider_plan.get('failureClass') or 'unknown')} "
                        f"derived_failure={str(provider_plan.get('derivedFailureClass') or 'unknown')} "
                        f"causal_requested={str(provider_plan.get('learningCausalFailureRequested') or 'none')} "
                        f"causal_applied={str(provider_plan.get('learningCausalFailureApplied') is True).lower()} "
                        f"action={str(provider_plan.get('action') or 'unknown')} "
                        f"variant={int(provider_plan.get('experimentVariant') or 0)} "
                        f"generation={max(1, int(provider_plan.get('experimentGeneration') or 1))} "
                        f"profiles={profiles} "
                        f"historical={str(provider_plan.get('historicalStrategyCase') or 'none')} "
                        f"exhausted={str(provider_plan.get('experimentExhausted') is True).lower()}"
                    )
                for row in repair["report"].get("rounds") or []:
                    if isinstance(row, dict):
                        tagged = copy.deepcopy(row)
                        tagged["providerId"] = provider_id
                        combined_rounds.append(tagged)
    
                experiment_identity = learning_attempt_identity(provider_plan, repair)
                if not repair_executable_mutation_observed(repair):
                    no_mutation_lab = {
                        "status": "not_executed_no_mutation",
                        "reason": "no_executable_mutation",
                    }
                    provider_attempts.append({
                        "attempt": attempt_no,
                        "repairAccepted": repair["accepted"],
                        "attemptedProfiles": repair["attemptedProfiles"],
                        "attemptedMethods": repair["attemptedMethods"],
                        "lab": no_mutation_lab,
                    })
                    state["attemptCount"] = attempt_no
                    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                    state["lastStatus"] = "not_executed_no_mutation"
                    # No client Lab ran for this attempt. Clear stale per-client
                    # evidence from an older phase so persistent Learning state
                    # cannot visually or semantically imply a fresh runtime-empty
                    # observation that never happened.
                    state["lastFixture"] = ""
                    state["lastClients"] = {}
                    attempts_this_phase += 1
                    if provider_plan:
                        no_mutation_entries = phase_experiment_entries(
                            provider_id,
                            provider_plan,
                            repair,
                            no_mutation_lab,
                            parent_contradiction,
                        )
                        phase_experiment_ledger.extend(no_mutation_entries)
                        if no_mutation_entries:
                            phase_learning_state = merge_phase_learning_state(
                                phase_learning_state,
                                no_mutation_entries,
                            )
                            phase_learning_state = merge_phase_family_skill_priors(
                                phase_learning_state,
                                no_mutation_entries,
                                family_context,
                            )
                            write_json(phase_learning_state_path, phase_learning_state)
                    print(
                        "FIELD_BRAIN_LAB_SKIPPED "
                        f"provider={provider_id} reason=no_executable_mutation "
                        "client_replay=false proof_authority=false",
                        flush=True,
                    )
                    final_lab = no_mutation_lab
                    noex_mechanism = no_executable_mechanism_identity(
                        provider_plan, repair,
                    )
                    if noex_mechanism in seen_no_executable_mechanisms and noex_mechanism:
                        print(
                            "FIELD_BRAIN_UNEXECUTABLE_MECHANISM_ROTATION_STOP "
                            f"provider={provider_id} attempts={attempts_this_phase} "
                            "reason=same-unexecutable-method-ordinal-only "
                            "new_generation=false client_replay=false "
                            "proof_authority=false publication=false",
                            flush=True,
                        )
                        break
                    if noex_mechanism:
                        seen_no_executable_mechanisms.add(noex_mechanism)
                    # A generation failure is useful phase memory, not an
                    # executed provider failure. For an isolated family oracle,
                    # register this exact generation identity and immediately
                    # let the planner choose another variant/profile while the
                    # same bounded slice still has budget. Multi-provider
                    # cohorts retain one ordinary attempt before rotation.
                    if not experiment_identity or experiment_identity in seen_experiment_identities:
                        print(
                            "FIELD_BRAIN_EXPERIMENT_REPEAT_GUARD "
                            f"provider={provider_id} repeated={str(bool(experiment_identity)).lower()} "
                            "stage=generation action=stop proof_authority=false",
                            flush=True,
                        )
                        break
                    seen_experiment_identities.add(experiment_identity)
                    if fair_handoff and attempts_this_phase >= 1 and should_continue_bounded_oracle(
                        provider_plan,
                        attempts_this_phase,
                        isolated_oracle=isolated_family_oracle,
                    ):
                        print(
                            "FIELD_BRAIN_GENERATION_FALLBACK "
                            f"provider={provider_id} attempt={attempts_this_phase} "
                            "action=replan-from-generation-memory proof_authority=false",
                            flush=True,
                        )
                        continue
                    break

                identical_change = no_candidate_byte_change_stop(
                    repair,
                    parent_sha256=current_parent_sha256,
                    previous_sha256=tuple(sorted(seen_candidate_shas)),
                )
                if identical_change is not None:
                    no_candidate_byte_change = {
                        **identical_change,
                        "provider": provider_id,
                        "attempt": attempt_no,
                    }
                    no_candidate_byte_change_details.append(copy.deepcopy(no_candidate_byte_change))
                    no_change_lab = {
                        "status": "not_executed_no_candidate_byte_change",
                        "reason": "no_candidate_byte_change",
                        "candidateSha256": identical_change["candidateSha256"],
                        "proofAuthority": False,
                        "publicationAuthority": False,
                    }
                    provider_attempts.append({
                        "attempt": attempt_no,
                        "repairAccepted": repair["accepted"],
                        "attemptedProfiles": repair["attemptedProfiles"],
                        "attemptedMethods": repair["attemptedMethods"],
                        "lab": no_change_lab,
                        "reason": "no_candidate_byte_change",
                    })
                    state["attemptCount"] = attempt_no
                    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                    state["lastStatus"] = "no_candidate_byte_change"
                    state["lastFixture"] = ""
                    state["lastClients"] = {}
                    attempts_this_phase += 1
                    print(
                        "FIELD_BRAIN_NO_CANDIDATE_BYTE_CHANGE "
                        f"provider={provider_id} attempt={attempt_no} "
                        f"sha256={identical_change['candidateSha256']} "
                        f"profile={identical_change.get('profile') or 'unknown'} "
                        "reason=no_candidate_byte_change attempts_stopped=true "
                        "proof_authority=false publication=false",
                        flush=True,
                    )
                    break

                full_registry = load_json(full_registry_path, {})
                candidate = candidate_map(full_registry).get(provider_id) or {}
                media_type = declared_type(
                    provider_id,
                    candidate,
                    manifest=manifest_authority,
                    census=census_authority,
                )
                fixture = choose_fixture(health_config, state, media_type)
                source_fixture = exact_fast_source_fixture(
                    health_config, handoff_row, media_type, exact_parent,
                )
                if source_fixture is not None:
                    fixture = source_fixture
                    print(
                        "FIELD_BRAIN_FAST_SOURCE_FIXTURE_REPLAY "
                        f"provider={provider_id} coordinate={fixture_coordinate(fixture)} "
                        "source=source-attested-detail-recipe "
                        "diagnostic_only=true playback_authority=false",
                        flush=True,
                    )
                allowed_lanes = authoritative_declared_types(
                    provider_id, candidate, manifest=manifest_authority,
                    census=census_authority,
                )
                matching_fixture = matching_quick_source_fixture(repair, health_config, allowed_lanes)
                if matching_fixture is not None:
                    fixture = matching_fixture
                    print(
                        "FIELD_BRAIN_QUICK_SOURCE_FIXTURE_SELECTED "
                        f"provider={provider_id} coordinate={fixture_coordinate(fixture)} "
                        "same_deep_work=true native_proof=false",
                        flush=True,
                    )
                try:
                    lab_session = ensure_learning_lab_session(
                        lab_session,
                        work_deadline,
                    )
                    final_lab = run_lab(
                        lab_session,
                        provider_id,
                        target_path,
                        stage,
                        fixture,
                        attempt_dir,
                        provider_deadline,
                        args.stream_safety_cap,
                        requires_full_variant_probe(provider_plan),
                    )
                    if quick_candidate_client_parity_gap(repair, final_lab):
                        # Recheck the *same* compiled child, exact fixture and
                        # runtime identities before allowing a domain-search
                        # diagnosis. A 12s timeout is shorter than legitimate
                        # sequential player/external-script fallbacks.
                        first_lab = copy.deepcopy(final_lab)
                        if time.time() + 55 < provider_deadline:
                            parity_dir = attempt_dir / "timed-client-parity"
                            parity_dir.mkdir(parents=True, exist_ok=True)
                            try:
                                parity_lab = run_lab(
                                    lab_session, provider_id, target_path, stage,
                                    fixture, parity_dir, provider_deadline,
                                    args.stream_safety_cap, True,
                                    provider_timeout_ms=45000,
                                )
                                parity_lab["quickClientParity"] = {
                                    "shortTimeoutMs": 12000,
                                    "shortStatus": str(first_lab.get("status") or "unknown"),
                                    "longTimeoutMs": 45000,
                                    "replayedSameFixture": True,
                                    "proofAuthority": False,
                                    "publicationAuthority": False,
                                    "nativePlaybackAuthority": False,
                                }
                                final_lab = parity_lab
                            except BudgetExhausted:
                                final_lab["quickClientParity"] = {
                                    "status": "not_executed_budget",
                                    "proofAuthority": False,
                                    "publicationAuthority": False,
                                    "nativePlaybackAuthority": False,
                                }
                        else:
                            final_lab["quickClientParity"] = {
                                "status": "not_executed_budget",
                                "proofAuthority": False,
                                "publicationAuthority": False,
                                "nativePlaybackAuthority": False,
                            }
                        print(
                            "FIELD_BRAIN_QUICK_CLIENT_PARITY_REPLAY "
                            f"provider={provider_id} "
                            f"short_status={first_lab.get('status') or 'unknown'} "
                            f"result={final_lab.get('status') or 'unknown'} "
                            f"long_timeout_ms={int(final_lab.get('providerTimeoutMs') or 0)} "
                            "same_child=true same_fixture=true source_owned=false "
                            "proof_authority=false publication=false",
                            flush=True,
                        )
                except BudgetExhausted as error:
                    state["lastStatus"] = "fair_share_slice_exhausted"
                    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                    incomplete_lab = {"status": "fair_share_slice_exhausted"}
                    provider_attempts.append({
                        "attempt": attempt_no,
                        "repairAccepted": repair["accepted"],
                        "attemptedProfiles": repair["attemptedProfiles"],
                        "attemptedMethods": repair["attemptedMethods"],
                        "lab": incomplete_lab,
                    })
                    attempts_this_phase += 1
                    if provider_plan:
                        incomplete_entries = phase_experiment_entries(
                            provider_id,
                            provider_plan,
                            repair,
                            incomplete_lab,
                            parent_contradiction,
                        )
                        phase_experiment_ledger.extend(incomplete_entries)
                        if incomplete_entries:
                            phase_learning_state = merge_phase_learning_state(
                                phase_learning_state,
                                incomplete_entries,
                            )
                            phase_learning_state = merge_phase_family_skill_priors(
                                phase_learning_state,
                                incomplete_entries,
                                family_context,
                            )
                            write_json(phase_learning_state_path, phase_learning_state)
                    print(
                        "FIELD_BRAIN_HANDOFF_SLICE_EXHAUSTED "
                        f"provider={provider_id} stage=lab reason={error}"
                    )
                    break
                provider_attempts.append({
                    "attempt": attempt_no,
                    "repairAccepted": repair["accepted"],
                    "attemptedProfiles": repair["attemptedProfiles"],
                    "attemptedMethods": repair["attemptedMethods"],
                    "lab": final_lab,
                })
                state["attemptCount"] = attempt_no
                state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                state["lastStatus"] = final_lab.get("status")
                state["lastFixture"] = final_lab.get("fixtureSlug")
                state["lastClients"] = final_lab.get("clients")
                attempts_this_phase += 1
                last_attempt_causal_progress = repair_causal_progress_observed(repair)
                if (
                    isolated_family_oracle
                    and attempts_this_phase == oracle_max_attempts
                    and last_attempt_causal_progress
                ):
                    print(
                        "FIELD_BRAIN_ORACLE_CONVERGENCE_RESERVE "
                        f"provider={provider_id} attempts={attempts_this_phase} "
                        "extra_attempts=1 reason=third-attempt-causal-progress "
                        "proof_authority=false publication=false",
                        flush=True,
                    )

                if provider_plan:
                    attempt_entries = phase_experiment_entries(
                        provider_id,
                        provider_plan,
                        repair,
                        final_lab,
                        parent_contradiction,
                    )
                    phase_experiment_ledger.extend(attempt_entries)
                    if attempt_entries:
                        phase_learning_state = merge_phase_learning_state(
                            phase_learning_state,
                            attempt_entries,
                        )
                        phase_learning_state = merge_phase_family_skill_priors(
                            phase_learning_state,
                            attempt_entries,
                            family_context,
                        )
                        write_json(phase_learning_state_path, phase_learning_state)
    
                positive_proof = positive_learning_candidate_proof(repair, final_lab)
                if positive_proof == "durable":
                    resolved = True
                    break
                if positive_proof == "provisional":
                    # Execute one different work and a full variant probe
                    # before trusting the Quick observation as broadly
                    # promising. This remains an independent Quick Lab, never
                    # a strict native or publication authority.
                    cross_fixture = independent_learning_fixture(
                        health_config, state, media_type, fixture,
                    )
                    cross_lab: dict[str, Any] | None = None
                    if cross_fixture is not None and time.time() + 30 < provider_deadline:
                        cross_dir = attempt_dir / "independent-fixture"
                        cross_dir.mkdir(parents=True, exist_ok=True)
                        try:
                            cross_lab = run_lab(
                                lab_session, provider_id, target_path, stage,
                                cross_fixture, cross_dir, provider_deadline,
                                args.stream_safety_cap, True,
                            )
                        except BudgetExhausted:
                            cross_lab = {"status": "not_executed_budget"}
                        final_lab["independentFixtureLab"] = cross_lab
                        print(
                            "FIELD_BRAIN_PROVISIONAL_INDEPENDENT_FIXTURE "
                            f"provider={provider_id} "
                            f"media_type={media_type} "
                            f"status={cross_lab.get('status') or 'unknown'} "
                            "different_identity=true full_variant_probe=true "
                            "core_authority=false native_reader_verified=false "
                            "publication=false",
                            flush=True,
                        )
                    # Preserve a potentially good executable candidate without
                    # declaring a provider repaired or re-running identical
                    # quick profiles. Strict identity + official native playback
                    # remains a separate required next step.
                    provisional_strict_replay = True
                    provisional_descriptor = provisional_replay_descriptor(
                        provider_id, provider_plan, repair, final_lab,
                    )
                    state["lastStatus"] = "strict_lab_replay_required"
                    state["strictReplayRequired"] = True
                    state["provisionalCandidate"] = provisional_descriptor or {}
                    state["independentFixtureQuickResult"] = (
                        str(cross_lab.get("status") or "unknown") if isinstance(cross_lab, dict)
                        else "not_executed"
                    )
                    print(
                        "FIELD_BRAIN_PROVISIONAL_STRICT_REPLAY_PENDING "
                        f"provider={provider_id} "
                        f"profile={(provisional_descriptor or {}).get('profile') or 'unknown'} "
                        f"candidate_sha={(provisional_descriptor or {}).get('candidateSha256') or 'unknown'} "
                        "quick_lab_playable=true native_reader_verified=false "
                        "memory_success=false publication=false",
                        flush=True,
                    )
                    break
    
                # If the Core did not initially suspect an access problem but the
                # independent Lab cannot reach any runtime, challenge the diagnosis
                # with a route search before abandoning the provider.
                any_runtime = any(int(x.get("runtimeStreams") or 0) > 0 for x in (final_lab.get("clients") or {}).values())
                if not any_runtime and quick_candidate_client_parity_gap(repair, final_lab):
                    # An executable Quick candidate reached terminal media, but
                    # neither 12s nor timed client replay can reproduce it.
                    # Rewriting the published site now would confound two
                    # different causes. Persist the negative as a client-vs-Quick
                    # differential for Brain; do not mark the provider healthy.
                    state["lastStatus"] = (
                        "quick_candidate_client_parity_gap"
                        if quick_source_fixture_matches_lab(repair, final_lab)
                        else "quick_candidate_fixture_scope_unmatched"
                    )
                    state["lastClientParity"] = {
                        "status": "quick_candidate_client_parity_gap",
                        "shortTimeoutMs": 12000,
                        "longTimeoutMs": int(final_lab.get("providerTimeoutMs") or 12000),
                        "proofAuthority": False,
                        "publicationAuthority": False,
                        "nativePlaybackAuthority": False,
                    }
                    print(
                        "FIELD_BRAIN_QUICK_CLIENT_PARITY_GAP "
                        f"provider={provider_id} route_refresh=false "
                        f"source_fixture_matched={str(quick_source_fixture_matches_lab(repair, final_lab)).lower()} "
                        "reason=quick_positive_client_zero_without_domain_causality "
                        "proof_authority=false publication=false",
                        flush=True,
                    )
                    break
                player_frontier = repair_has_successful_player_frontier(repair)
                if not any_runtime and player_frontier:
                    print(
                        "FIELD_BRAIN_ROUTE_REFRESH_SKIPPED "
                        f"provider={provider_id} reason=executed_successful_player_frontier "
                        "next=media_extraction_learning proof_authority=false "
                        "publication=false",
                        flush=True,
                    )
                if not any_runtime and not player_frontier and route is None and time.time() < provider_deadline:
                    route, route_refresh = route_refresh_with_budget_scope(
                        provider_id,
                        run_dir,
                        stage,
                        provider_deadline,
                        work_deadline,
                        fair_handoff,
                    )
                    if route_refresh.get("ok") is False:
                        break
                    if not experiment_identity or experiment_identity in seen_experiment_identities:
                        print(
                            "FIELD_BRAIN_EXPERIMENT_REPEAT_GUARD "
                            f"provider={provider_id} repeated={str(bool(experiment_identity)).lower()} "
                            "action=stop proof_authority=false",
                            flush=True,
                        )
                        break
                    seen_experiment_identities.add(experiment_identity)
                    if fair_handoff and attempts_this_phase >= 1 and not should_continue_bounded_oracle(
                        provider_plan,
                        attempts_this_phase,
                        isolated_oracle=isolated_family_oracle,
                        last_attempt_causal_progress=last_attempt_causal_progress,
                    ):
                        break
                    continue

                # Multi-provider Fast-Handoff still rotates after one complete
                # ordinary experiment. An isolated family oracle normally spends
                # at most three hypotheses; one third-attempt causal gain may
                # reserve exactly one convergence attempt for its successor.
                if fair_handoff and attempts_this_phase >= 1 and not should_continue_bounded_oracle(
                    provider_plan,
                    attempts_this_phase,
                    isolated_oracle=isolated_family_oracle,
                    last_attempt_causal_progress=last_attempt_causal_progress,
                ):
                    break
    
                # Profile/method names are intentionally stable across base
                # variants and generations. Anti-loop identity must therefore
                # include the exact experiment coordinates/fingerprints; otherwise
                # a valid variant-2 plan is mistaken for a replay of variant-1.
                if not experiment_identity or experiment_identity in seen_experiment_identities:
                    print(
                        "FIELD_BRAIN_EXPERIMENT_REPEAT_GUARD "
                        f"provider={provider_id} repeated={str(bool(experiment_identity)).lower()} "
                        "action=stop proof_authority=false",
                        flush=True,
                    )
                    break
                seen_experiment_identities.add(experiment_identity)
                if repair["accepted"] == 0:
                    continue
    
            if isinstance(route_refresh, dict) and route_refresh.get("ok") is False:
                if route_refresh.get("sliceExhausted") is True:
                    state["lastStatus"] = "fair_share_slice_exhausted"
                    state["lastAttemptAt"] = datetime.now(timezone.utc).isoformat()
                    print(
                        "FIELD_BRAIN_HANDOFF_SLICE_EXHAUSTED "
                        f"provider={provider_id} stage=route-refresh reason=provider-fair-share-deadline"
                    )
                else:
                    state["lastStatus"] = "stage_refresh_blocked"
                state["lastStageRefresh"] = copy.deepcopy(route_refresh)
            processed.append(provider_id)
            if not resolved and not provisional_strict_replay:
                retry_next.append(provider_id)
            run_results.append({
                "provider": provider_id,
                "coreHypothesis": info,
                "routeSearch": route,
                "routeRefresh": route_refresh,
                "resolved": resolved,
                "strictReplayRequired": provisional_strict_replay,
                "provisionalCandidate": provisional_descriptor or {},
                "noCandidateByteChange": copy.deepcopy(no_candidate_byte_change or {}),
                "noCandidateByteChangeReason": (
                    "no_candidate_byte_change" if no_candidate_byte_change else ""
                ),
                "attempts": provider_attempts,
                "finalLab": final_lab,
            })
    
            pending = [x for x in queue.get("pendingProviders") or [] if x != provider_id]
            queue["pendingProviders"] = pending
            completed = unique([*(queue.get("completedInCycle") or []), provider_id])
            queue["completedInCycle"] = completed
    
    except BudgetExhausted as error:
        interrupted_provider = provider_id
        retry_next.append(provider_id)
        combined_rounds = [
            row for row in combined_rounds
            if norm(row.get("providerId")) != interrupted_provider
        ]
        combined_plans = {
            key: value for key, value in combined_plans.items()
            if norm(key) != interrupted_provider
            and not (
                isinstance(value, dict)
                and norm(value.get("provider") or value.get("providerId") or value.get("targetProvider")) == interrupted_provider
            )
        }
        print(
            "FIELD_BRAIN_QUEUE_BUDGET_EXHAUSTED "
            f"provider={interrupted_provider} reason={error}"
        )
    finally:
        if lab_session is not None:
            lab_session.close()

    remaining_order = [pid for pid in order if pid not in processed]
    # Provisional positive candidates need an external strict/native verifier,
    # not another identical quick Learning retry in the ordinary queue.
    strict_replay_candidates = [
        row["provisionalCandidate"]
        for row in run_results
        if isinstance(row, dict)
        and row.get("strictReplayRequired") is True
        and isinstance(row.get("provisionalCandidate"), dict)
        and row["provisionalCandidate"].get("providerId")
    ]
    queue["strictReplayCandidates"] = strict_replay_candidates
    queue["strictReplayProviderCount"] = len(strict_replay_candidates)
    no_candidate_byte_change_providers = unique([
        str(row.get("provider") or "")
        for row in no_candidate_byte_change_details
        if isinstance(row, dict) and str(row.get("provider") or "")
    ])
    queue["noCandidateByteChangeProviders"] = no_candidate_byte_change_providers
    queue["noCandidateByteChangeProviderCount"] = len(no_candidate_byte_change_providers)
    queue["noCandidateByteChangeDetails"] = copy.deepcopy(no_candidate_byte_change_details)
    queue["retryProviders"] = unique(retry_next)
    queue["pendingProviders"] = interleave(
        queue["retryProviders"],
        unique([
            *(queue.get("pendingProviders") or []),
            *remaining_order,
            *family_deferred,
        ]),
    )
    queue["processedThisRun"] = processed
    queue["generatedAt"] = datetime.now(timezone.utc).isoformat()
    queue["budgetMinutes"] = args.budget_minutes
    queue["timeBudgetExhausted"] = bool(interrupted_provider) or time.time() >= work_deadline
    queue["budgetInterruptionProvider"] = interrupted_provider
    queue["remainingProviderCount"] = len(queue["pendingProviders"])
    queue["retryProviderCount"] = len(queue["retryProviders"])

    if not queue["pendingProviders"] and not args.provider:
        queue["cycle"] = int(queue.get("cycle") or 1) + 1
        queue["completedInCycle"] = []

    hidden_failures = [
        row["provider"]
        for row in run_results
        if isinstance(row, dict)
        and isinstance(row.get("finalLab"), dict)
        and row["finalLab"].get("status") not in {"playable", "not_executed_no_mutation"}
        and str((row.get("coreHypothesis") or {}).get("status") or "") in {"healthy", "reachable"}
    ]
    fixture_updates = {
        row["provider"]: [
            str(attempt.get("lab", {}).get("fixtureSlug") or "")
            for attempt in row.get("attempts") or []
            if isinstance(attempt, dict) and str(attempt.get("lab", {}).get("fixtureSlug") or "")
        ]
        for row in run_results
        if isinstance(row, dict) and row.get("provider")
    }
    queue["completedProviders"] = processed
    queue["hiddenFailureProviders"] = unique(hidden_failures)
    queue["fixtureHistoryUpdates"] = fixture_updates
    queue["isolatedProviderRefreshFailures"] = unique([
        str(row.get("provider") or "")
        for row in run_results
        if isinstance(row, dict)
        and isinstance(row.get("routeRefresh"), dict)
        and row["routeRefresh"].get("ok") is False
        and str(row.get("provider") or "")
    ])

    hidden_core_failures = sorted({
        str(row.get("provider") or "")
        for row in run_results
        if isinstance(row, dict)
        and str((row.get("coreHypothesis") or {}).get("status") or "") in {"healthy", "reachable"}
        and isinstance(row.get("finalLab"), dict)
        and str((row.get("finalLab") or {}).get("status") or "") not in {"playable", "not_executed_no_mutation"}
        and str(row.get("provider") or "")
    })
    previous_hidden = [
        norm(value) for value in queue.get("hiddenFailureProviders") or []
        if norm(value)
    ]
    queue["hiddenFailureProviders"] = unique([*previous_hidden, *hidden_core_failures])

    summary = {
        "schemaVersion": 3,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "coreEvidenceAuthority": "hypothesis_only",
        "budgetMinutes": args.budget_minutes,
        "fastRepairHandoffProviders": handoff_priority,
        "fastRepairHandoffProviderCount": len(handoff_priority),
        "fastRepairHandoffCausalBatchCount": len(causal_group_order),
        "fastRepairHandoffCausalBatchOrder": causal_group_order,
        "fastRepairHandoffOrderingPolicy": "causal-batch-round-robin",
        "fastRepairHandoffCausalWaves": causal_waves,
        "fastRepairHandoffCausalWaveCount": len(causal_waves),
        "fastRepairHandoffCausalWaveMaxParallel": 4,
        "fastRepairHandoffParallelExecutionEnabled": False,
        "fastRepairHandoffFamilyFrontierProviders": family_frontier,
        "fastRepairHandoffFamilyFrontierCount": len(family_frontier),
        "fastRepairHandoffDeferredFamilySiblings": family_deferred,
        "fastRepairHandoffDeferredFamilySiblingCount": len(family_deferred),
        "fastRepairHandoffFamilyFrontierPolicy": "one-representative-per-causal-family-then-return-to-repair",
        "fastRepairHandoffMaxAttemptsPerProviderThisPhase": 1 if fair_handoff else 0,
        "fastRepairHandoffMaxOracleAttemptsPerProviderThisPhase": 3 if fair_handoff else 0,
        "fastRepairHandoffMaxEvolvedAttemptsPerProviderThisPhase": 3 if fair_handoff else 0,
        "cleanReconstructionRequiredProviders": reconstruction_required,
        "cleanReconstructionRequiredCount": len(reconstruction_required),
        "baselineCandidateMismatchDeferredProviders": queue.get("baselineCandidateMismatchDeferredProviders") or [],
        "baselineCandidateMismatchDeferredProviderCount": len(queue.get("baselineCandidateMismatchDeferredProviders") or []),
        "baselinePayloadConflictDeferredProviders": queue.get("baselinePayloadConflictDeferredProviders") or [],
        "baselinePayloadConflictDeferredProviderCount": len(queue.get("baselinePayloadConflictDeferredProviders") or []),
        "baselineTransportDeferredProviders": queue.get("baselineTransportDeferredProviders") or [],
        "baselineTransportDeferredProviderCount": len(queue.get("baselineTransportDeferredProviders") or []),
        "deferredRepairProviders": queue["deferredRepairProviders"],
        "deferredRepairProviderCount": queue["deferredRepairProviderCount"],
        "clientRuntimeNetworkDeferredProviders": queue["clientRuntimeNetworkDeferredProviders"],
        "clientRuntimeNetworkDeferredProviderCount": queue["clientRuntimeNetworkDeferredProviderCount"],
        "nativeRuntimeContextCausalFrontier": queue["nativeRuntimeContextCausalFrontier"],
        "nativeRuntimeContextProviderMutationAllowed": False,
        "sourceContractFamilyDeferredProviders": source_contract_deferred,
        "sourceContractFamilyDeferredProviderCount": len(source_contract_deferred),
        "sourceContractFamilyReplayProviders": source_contract_replay,
        "sourceContractFamilyReplayProviderCount": len(source_contract_replay),
        "sourceContractResolverProviders": queue["sourceContractResolverProviders"],
        "sourceContractResolverProviderCount": queue["sourceContractResolverProviderCount"],
        "sourceContractResolverContract": queue["sourceContractResolverContract"],
        "sourceContractResolverInstalled": queue["sourceContractResolverInstalled"],
        "sourceContractPlayerTargetProviders": queue["sourceContractPlayerTargetProviders"],
        "sourceContractPlayerTargetProviderCount": queue["sourceContractPlayerTargetProviderCount"],
        "sourceContractPlayerTargetStructures": queue["sourceContractPlayerTargetStructures"],
        "sourceContractPlayerTargetStructureProviderCount": queue["sourceContractPlayerTargetStructureProviderCount"],
        "sourceContractPlayerTargetStructureAuthority": queue["sourceContractPlayerTargetStructureAuthority"],
        "sourceContractProviderStates": queue["sourceContractProviderStates"],
        "sourceContractFamilyExecutableStatus": queue["sourceContractFamilyExecutableStatus"],
        "legacyExecutableSeedAllowed": False,
        "processedProviders": processed,
        "processedProviderCount": len(processed),
        "budgetInterruptionProvider": interrupted_provider,
        "timeBudgetExhausted": queue["timeBudgetExhausted"],
        "retryProviders": queue["retryProviders"],
        "strictReplayCandidates": strict_replay_candidates,
        "strictReplayProviderCount": len(strict_replay_candidates),
        "noCandidateByteChangeProviders": queue["noCandidateByteChangeProviders"],
        "noCandidateByteChangeProviderCount": queue["noCandidateByteChangeProviderCount"],
        "noCandidateByteChangeDetails": queue["noCandidateByteChangeDetails"],
        "hiddenFailureProviders": hidden_core_failures,
        "isolatedProviderRefreshFailures": queue["isolatedProviderRefreshFailures"],
        "results": run_results,
        "productionWritesAllowed": False,
        "publicationAllowed": False,
    }

    write_json(output / "learning-queue-state.json", queue)
    write_json(output / "learning-queue-summary.json", summary)
    write_json(output / "runtime-experiment-memory.json", {
        "schemaVersion": 2,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "memoryRole": "fair-share-exact-experiment-ledger",
        "productionWritesAllowed": False,
        "publicationAllowed": False,
        "providerCount": len({str(row.get("providerId") or "") for row in phase_experiment_ledger if str(row.get("providerId") or "")}),
        "entries": phase_experiment_ledger,
    })
    write_json(output / "repair-report.json", {
        "schema_version": 3,
        "mode": "learning_queue",
        "rounds": combined_rounds,
        "queue": queue,
        "noCandidateByteChangeProviders": queue["noCandidateByteChangeProviders"],
        "noCandidateByteChangeProviderCount": queue["noCandidateByteChangeProviderCount"],
        "noCandidateByteChangeDetails": queue["noCandidateByteChangeDetails"],
        "accepted_repairs": sum(
            sum(durable_accepted_event(event) for event in row.get("accepted") or [])
            for row in combined_rounds if isinstance(row, dict)
        ),
        "provisional_candidates": sum(
            sum(provisional_accepted_event(event) for event in row.get("accepted") or [])
            for row in combined_rounds if isinstance(row, dict)
        ),
        "brain": {"plans": combined_plans},
    })
    write_json(output / "targeted-lab-summary.json", {
        "schemaVersion": 3,
        "status": "multi_provider",
        "providers": [x.get("finalLab") for x in run_results if isinstance(x.get("finalLab"), dict)],
        "providerId": processed[-1] if processed else "",
        "hiddenFailureProviders": hidden_core_failures,
        "productionWritesAllowed": False,
        "publicationAllowed": False,
    })
    print(
        "FIELD_BRAIN_QUEUE "
        f"processed={len(processed)} retries={len(queue['retryProviders'])} "
        f"pending={len(queue['pendingProviders'])} exhausted={str(queue['timeBudgetExhausted']).lower()}"
    )
    print(
        "FIELD_BRAIN_PHASE_LEDGER "
        f"entries={len(phase_experiment_ledger)} "
        f"providers={len({str(row.get('providerId') or '') for row in phase_experiment_ledger if str(row.get('providerId') or '')})}"
    )
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

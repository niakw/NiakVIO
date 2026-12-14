#!/usr/bin/env python3
"""Fast provider-local Brain Repair lane.

This intentionally skips global engine migrations, full-catalogue materialization,
transport/WAF qualification and full Core regression suites. Those belong to
separate validation/retest lanes. The fast lane mutates only provider-local DATA
through the existing Brain orchestrator, then current-byte retests only accepted
compiled candidates.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from brain_causal_followup import sanitize_followup_metadata
from rank_provider_repair_difficulty import grade as provider_difficulty_grade

ROOT = SCRIPT_DIR.parent
STATUS = ROOT / "automation" / "provider-census-status.json"
BRAIN = ROOT / "automation" / "provider-brain-repair-latest.json"
BATCH_PLAN = ROOT / "automation" / "provider-repair-batch-plan-latest.json"
SUMMARY = ROOT / "automation" / "provider-fast-repair-summary.json"


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(path)
    return value


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def brain_learning_preferred_handoffs(
    brain: dict[str, Any],
    providers: set[str],
) -> dict[str, dict[str, Any]]:
    """One shared causal sanitizer for response, script-bootstrap and continuation.

    The old local reason whitelist silently discarded executed same-origin
    external-player script hypotheses from Fast before Learning could replay
    them. Keep only the shared allowlisted counters/enums, never URLs or proof.
    """
    raw = brain.get("learningPreferredHandoffs")
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for provider in sorted(providers):
        safe = sanitize_followup_metadata(raw.get(provider))
        if safe:
            out[provider] = safe
    return out

def brain_initial_parent_sha256(brain: dict[str, Any], providers: set[str]) -> dict[str, str]:
    """The first executed Deep parent, excluding later exploratory child bytes."""
    wanted = {cid(x) for x in providers if cid(x)}
    out: dict[str, str] = {}
    for wave in (brain.get("waves") or [])[:6]:
        if not isinstance(wave, dict):
            continue
        for batch in (wave.get("batches") or [])[:60]:
            if not isinstance(batch, dict):
                continue
            inner = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
            for row in (inner.get("attemptDiagnostics") or [])[:400]:
                if not isinstance(row, dict):
                    continue
                provider = cid(row.get("provider"))
                digest = str(row.get("parentSha256") or "").strip().casefold()
                if (provider in wanted and provider not in out
                        and row.get("phase") == "attempts"
                        and row.get("status") == "generated"
                        and re.fullmatch(r"[a-f0-9]{64}", digest)):
                    out[provider] = digest
    return out


def current_retest_validated(
    candidates: list[str],
    status: dict[str, Any],
    report: dict[str, Any],
    *,
    run_id: str,
    sha: str,
) -> list[str]:
    """Current-byte status AND a same-run strict positive are both necessary.

    Historical FULL/PARTIAL OK rows are preservation evidence, not proof that
    a newly materialized Brain repair works. Raw reports stay local; only safe
    provider identities and aggregate counts can enter the repair summary.
    """
    if not candidates:
        return []
    if status.get("runId") != run_id or status.get("triggerSha") != sha:
        raise ValueError("fast repair retest run/SHA evidence mismatch")
    selected = report.get("selected_providers")
    verified = report.get("verified_providers")
    count = report.get("verified_provider_count")
    if (not isinstance(selected, list) or not isinstance(verified, list)
            or type(count) is not int):
        raise ValueError("fast repair retest lacks explicit strict evidence")
    if any(not isinstance(x, str) or not x.strip() for x in selected + verified):
        raise ValueError("fast repair retest has invalid provider identity")
    selected_ids = [cid(x) for x in selected]
    verified_ids = [cid(x) for x in verified]
    wanted = {cid(x) for x in candidates}
    if (len(selected_ids) != len(set(selected_ids))
            or set(selected_ids) != wanted
            or len(verified_ids) != len(set(verified_ids))
            or len(verified_ids) != count
            or not set(verified_ids) <= wanted):
        raise ValueError("fast repair retest provider/evidence scope mismatch")
    rows = {
        cid(row.get("provider")): row
        for row in status.get("providers") or []
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    return sorted(
        provider for provider in wanted
        if provider in verified_ids
        and (rows.get(provider) or {}).get("testedThisRun") is True
        and (rows.get(provider) or {}).get("status") in {"FULL OK", "PARTIAL OK"}
    )

def brain_attempt_funnel(brain: dict[str, Any]) -> dict[str, Any]:
    """Report exact generated-to-retested rejection lineage, never acceptance.

    Historic Deep rows can lack the rejected child's SHA even when the
    generated attempt had one. Such rows are *observed but unattributed*,
    not silently dropped and not falsely linked to a different candidate.
    """
    generated: set[str] = set()
    rejected: set[str] = set()
    generated_events = 0
    rejected_events = 0
    unattributed_rejections = 0
    exploration_only_events = 0
    exploration_only_providers: set[str] = set()
    undisposed_events = 0
    undisposed_providers: set[str] = set()
    rejected_reasons: dict[str, int] = {}
    allowed_reasons = {
        "required_category_playable_proof", "safety_gate",
        "identity_contradiction", "introduced_runtime_error",
        "inferior_to_selected_variant",
    }
    evaluated_statuses = {
        "healthy", "reachable", "no_streams", "blocked", "degraded",
        "unavailable", "runtime_error", "provider_unreachable",
    }

    def identity(row: dict[str, Any], *, generated_phase: bool) -> tuple[str, int, str, str] | None:
        provider = cid(row.get("provider"))
        number = row.get("round")
        profile = str(row.get("profile") or "").strip().casefold()
        digest = str(row.get("repairSha256") or "").strip().casefold()
        parent_digest = str(row.get("parentSha256") or "").strip().casefold()
        if not (
            provider and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,80}", provider)
            and type(number) is int and 1 <= number <= 5
            and re.fullmatch(r"[a-z][a-z0-9_]{0,79}", profile)
            and re.fullmatch(r"[a-f0-9]{64}", digest)
        ):
            return None
        if generated_phase and not re.fullmatch(r"[a-f0-9]{64}", parent_digest):
            return None
        return provider, number, profile, digest

    for wave in (brain.get("waves") or [])[:6]:
        if not isinstance(wave, dict):
            continue
        for batch in (wave.get("batches") or [])[:60]:
            if not isinstance(batch, dict):
                continue
            inner = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
            rows = [row for row in (inner.get("attemptDiagnostics") or [])[:400] if isinstance(row, dict)]
            generated_keys: set[tuple[str, int, str, str]] = set()
            for row in rows:
                if row.get("phase") != "attempts" or row.get("status") != "generated":
                    continue
                key = identity(row, generated_phase=True)
                if key is None or key in generated_keys:
                    continue
                generated_keys.add(key)
                generated.add(key[0])
                generated_events += 1
            matched_rejections: set[tuple[str, int, str, str]] = set()
            for row in rows:
                if row.get("phase") != "rejected":
                    continue
                if str(row.get("status") or "").strip().casefold() not in evaluated_statuses:
                    continue
                key = identity(row, generated_phase=False)
                if key is None or key not in generated_keys:
                    # Do not infer identity from provider/profile/round alone.
                    # Multiple candidate parents can share those labels.
                    unattributed_rejections += 1
                    continue
                if key in matched_rejections:
                    continue
                matched_rejections.add(key)
                rejected.add(key[0])
                rejected_events += 1
                reason = str(row.get("reasonCode") or "").split(":", 1)[0].strip().casefold()
                if reason not in allowed_reasons:
                    reason = "other"
                rejected_reasons[reason] = rejected_reasons.get(reason, 0) + 1
            # A generated child may advance a real player/network frontier
            # without qualifying for acceptance or final rejection. Join the
            # *same* child digest, profile, round and provider; do not infer
            # progression from unrelated historical rows or missing hashes.
            matched_progress: set[tuple[str, int, str, str]] = set()
            for row in rows:
                if (
                    row.get("phase") != "exploration_progress"
                    or row.get("reasonCode") != "sandbox_diagnostic_progress"
                ):
                    continue
                key = identity(row, generated_phase=False)
                if key is not None and key in generated_keys:
                    matched_progress.add(key)
            exploration_only = matched_progress - matched_rejections
            no_disposition = generated_keys - matched_rejections - matched_progress
            exploration_only_events += len(exploration_only)
            exploration_only_providers.update(key[0] for key in exploration_only)
            undisposed_events += len(no_disposition)
            undisposed_providers.update(key[0] for key in no_disposition)
    return {
        "generatedAttemptCount": generated_events,
        "generatedProviders": sorted(generated),
        "rejectedAttemptCount": rejected_events,
        "unattributedRejectedAttemptCount": unattributed_rejections,
        "rejectedProviders": sorted(rejected),
        "rejectedReasonCounts": dict(sorted(rejected_reasons.items())),
        "generatedAndRejectedProviders": sorted(generated & rejected),
        "explorationOnlyAttemptCount": exploration_only_events,
        "explorationOnlyProviders": sorted(exploration_only_providers),
        "withoutDispositionAttemptCount": undisposed_events,
        "withoutDispositionProviders": sorted(undisposed_providers),
        "compiledProgramCount": len({
            cid(value) for value in (brain.get("acceptedProgramCompiledProviders") or [])
            if cid(value)
        }),
        "validatedRepairCount": int(brain.get("acceptedRepairCount") or 0),
        "publicationAuthority": False,
    }

def run(*args: str, timeout: int | None = None) -> None:
    print("FIELD_PROVIDER_FAST_REPAIR_CMD " + " ".join(args), flush=True)
    subprocess.run(
        list(args),
        cwd=ROOT,
        env=os.environ.copy(),
        check=True,
        timeout=timeout,
    )


def dynamic_completeness_targets(status: dict[str, Any], plan: dict[str, Any]) -> set[str]:
    """Current FULL/PARTIAL completeness debt may be selected only by explicit FORCE."""
    status_run = str(status.get("runId") or "").strip()
    plan_run = str(plan.get("sourceRunId") or "").strip()
    if status_run and plan_run != status_run:
        return set()
    current = {
        cid(row.get("provider"))
        for row in status.get("providers") or []
        if isinstance(row, dict)
        and cid(row.get("provider"))
        and "DISABLED" not in str(row.get("status") or "").upper()
    }
    return {
        cid(value)
        for value in plan.get("dynamicVariantProviders") or []
        if cid(value) in current
    }



def exhausted_learning_debt(status: dict[str, Any]) -> set[str]:
    """Only proven zero-gain Fast debt is auto-deferred; explicit retests remain possible.

    This is a scheduler hint, not a proof status or a repair eligibility change.
    A newer current-source media observation overrides the historical negative.
    """
    prior = status.get("lastRepairAttempt")
    if not isinstance(prior, dict):
        return set()
    if (prior.get("noProgressReason") != "experiment_variants_exhausted"
            or type(prior.get("acceptedRepairCount")) is not int
            or prior["acceptedRepairCount"] != 0
            or prior.get("candidateProviders") != []
            or prior.get("validatedProviders") != []
            or not re.fullmatch(r"[0-9]{6,18}", str(prior.get("runId") or ""))
            or not re.fullmatch(r"[0-9]{6,18}", str(prior.get("sourceCensusRunId") or ""))):
        return set()
    selected, deferred = prior.get("selectedProviders"), prior.get("deferredToLearningSlotProviders")
    if (not isinstance(selected, list) or not isinstance(deferred, list)
            or not selected or not deferred
            or any(not isinstance(p, str) or not cid(p) for p in selected + deferred)):
        return set()
    selected_ids, deferred_ids = {cid(p) for p in selected}, {cid(p) for p in deferred}
    if not deferred_ids <= selected_ids:
        return set()
    media = status.get("mediaEvidence") if isinstance(status.get("mediaEvidence"), dict) else {}
    fresh = {cid(p) for p in media.get("mediaPositiveFreshProviders") or [] if isinstance(p, str)}
    for row in status.get("providers") or []:
        if isinstance(row, dict) and row.get("testedThisRun") is True and row.get("mediaLatestPositiveLanes"):
            fresh.add(cid(row.get("provider")))
    return deferred_ids - fresh


def proof_first_cohort(
    status: dict[str, Any],
    providers: list[str],
    *,
    limit: int = 10,
    difficulty: dict[str, int] | None = None,
    avoid_exhausted: bool = False,
) -> tuple[list[str], list[str]]:
    """Select a bounded, reproducible near-proof cohort before complex cases.

    This is selection only. An HTTP/stream signal never grants repair or
    playback authority. Every deferred provider remains in the repair queue,
    and the Brain's causal family frontier still decides which mutations
    can be tested within each wave.
    """
    rows = {
        cid(row.get("provider")): row
        for row in status.get("providers") or []
        if isinstance(row, dict) and cid(row.get("provider"))
    }

    def priority(provider: str) -> tuple[int, int, int, str]:
        row = rows.get(provider) or {}
        state = str(row.get("status") or "").strip().upper()
        issue = str(row.get("dominantIssue") or "").strip().casefold()
        verdicts = [str(value or "").casefold()
                    for value in row.get("latestLaneVerdicts") or []]
        positive_lanes = sum(
            "playable_verified" in value or "playable_unverified" in value
            or "=ok" in value or "provider_returned_streams" in value
            for value in verdicts
        )
        if "waf" in issue or "environment" in issue:
            tier = 9
        elif state == "CANDIDATE OK":
            tier = 0
        elif positive_lanes > 0:
            tier = 1
        elif state == "CHAIN REACHED":
            tier = 2
        elif state == "ROUTE PROVEN":
            tier = 3
        elif state == "REGRESSION PROVIDER":
            tier = 4
        elif state == "NO PROOF":
            tier = 5
        else:
            tier = 6
        extra = (difficulty or {}).get(provider)
        if extra is None:
            extra = provider_difficulty_grade(row)
        return (tier, int(extra), -positive_lanes, provider)

    scope = {cid(value) for value in providers if cid(value)}
    exhausted = (exhausted_learning_debt(status) & scope) if avoid_exhausted else set()
    ordered = sorted(scope - exhausted, key=priority)
    cap = max(1, min(int(limit), 10))
    # Keep exhausted candidates visible as Learning debt. Do not silently fill
    # a ten-slot Fast cohort with the same unchanged failed experiments.
    return ordered[:cap], ordered[cap:] + sorted(exhausted, key=priority)


def selected_targets(
    status: dict[str, Any],
    requested: set[str],
    *,
    architecture_force: bool = False,
    completeness: set[str] | None = None,
    allow_stale_requested: bool = False,
) -> list[str]:
    queue = {cid(value) for value in status.get("repairQueue") or [] if cid(value)}
    if requested:
        allowed = set(queue)
        if architecture_force:
            allowed.update(completeness or set())
        missing = sorted(requested - allowed)
        if missing and not allow_stale_requested:
            scope = "current repairQueue or FORCE completeness debt" if architecture_force else "current repairQueue"
            raise ValueError(
                f"explicit provider is not in {scope}: " + ",".join(missing)
            )
        # Automatic cohorts are a snapshot. Revalidate against the checkout's
        # current census and drop only providers that ceased to be eligible;
        # never repair outside the current queue just because an older planner
        # selected them.
        return sorted(requested & allowed)
    return sorted(queue)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fast provider-local Brain Repair")
    parser.add_argument("--provider", action="append", default=[])
    parser.add_argument(
        "--architecture-force",
        action="store_true",
        help="Allow explicit current dynamic completeness targets outside repairQueue; never broadens implicit selection.",
    )
    parser.add_argument("--waves", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=48)
    parser.add_argument("--time-budget-seconds", type=int, default=1200)
    parser.add_argument("--min-start-batch-seconds", type=int, default=120)
    parser.add_argument("--health-concurrency", type=int, default=0)
    parser.add_argument("--max-rounds-per-batch", type=int, default=3)
    args = parser.parse_args()

    if not STATUS.is_file():
        raise SystemExit("provider census status missing")
    status_before = load(STATUS)
    batch_plan = load(BATCH_PLAN) if BATCH_PLAN.is_file() else {}
    completeness = dynamic_completeness_targets(status_before, batch_plan)
    requested = {cid(value) for value in args.provider if cid(value)}
    queue_now = {cid(value) for value in status_before.get("repairQueue") or [] if cid(value)}
    allowed_now = set(queue_now)
    if args.architecture_force:
        allowed_now.update(completeness)
    stale_requested = sorted(requested - allowed_now)
    targets = selected_targets(
        status_before,
        requested,
        architecture_force=args.architecture_force,
        completeness=completeness,
        allow_stale_requested=True,
    )
    cohort_deferred: list[str] = []
    if not requested:
        # Difficulty snapshots are only an ordering hint for *eligible* Repair
        # providers. Reject stale census/SHA; never expand repairQueue.
        difficulty: dict[str, int] = {}
        rating_path = ROOT / "automation/provider-repair-difficulty-latest.json"
        if rating_path.is_file():
            rating = load(rating_path)
            if (str(rating.get("sourceCensusRunId") or "") == str(status_before.get("runId") or "")
                and str(rating.get("sourceCensusSha") or "").casefold() == str(status_before.get("triggerSha") or "").casefold()):
                difficulty = {
                    cid(row.get("provider")): int(row.get("difficulty"))
                    for row in rating.get("providers") or []
                    if isinstance(row, dict)
                    and cid(row.get("provider")) in queue_now
                    and isinstance(row.get("difficulty"), int)
                    and 1 <= row["difficulty"] <= 10
                }
        targets, cohort_deferred = proof_first_cohort(
            status_before, targets, limit=10, difficulty=difficulty,
            avoid_exhausted=not bool(requested),
        )
        print(f"FIELD_PROVIDER_FAST_REPAIR_DIFFICULTY source={'current-census' if difficulty else 'fallback-live-score'} rated={len(difficulty)} publication_authority=false", flush=True)
        print(
            "FIELD_PROVIDER_FAST_REPAIR_COHORT_TEN "
            f"selected={len(targets)} deferred={len(cohort_deferred)} "
            f"ids={','.join(targets) or 'none'} "
            f"deferred_ids={','.join(cohort_deferred) or 'none'}",
            flush=True,
        )
    if stale_requested:
        print(
            "FIELD_PROVIDER_FAST_REPAIR_STALE_TARGETS "
            f"skipped={','.join(stale_requested)} remaining={','.join(targets) or 'none'}",
            flush=True,
        )
    if not targets:
        payload = {
            "schemaVersion": 1,
            "selectedProviders": [],
            "candidateProviders": [],
            "retestedProviders": [],
            "validatedProviders": [],
            "staleRequestedProviders": stale_requested,
            "message": (
                "requested providers are no longer repair-eligible"
                if requested
                else "current repairQueue is empty"
            ),
        }
        SUMMARY.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(
            "FIELD_PROVIDER_FAST_REPAIR_EMPTY "
            f"repair_queue={len(queue_now)} stale_requested={len(stale_requested)}",
            flush=True,
        )
        return 0

    brain_cmd = [
        sys.executable,
        "scripts/run_provider_brain_repair.py",
        "--waves", str(max(1, min(args.waves, 6))),
        "--strict-wave-cap",
        "--batch-size", str(max(4, min(args.batch_size, 96))),
        "--time-budget-seconds", str(max(300, min(args.time_budget_seconds, 14400))),
        "--min-start-batch-seconds", str(max(120, min(args.min_start_batch_seconds, args.time_budget_seconds))),
        "--max-rounds-per-batch", str(max(1, min(args.max_rounds_per_batch, 3))),
        "--output", str(BRAIN.relative_to(ROOT)),
    ]
    if args.health_concurrency > 0:
        brain_cmd.extend(["--health-concurrency", str(max(1, min(args.health_concurrency, 8)))])
    if args.architecture_force:
        brain_cmd.append("--architecture-force")
    for provider in targets:
        brain_cmd.extend(["--provider", provider])
    run(
        *brain_cmd,
        timeout=max(600, int(args.time_budget_seconds) + 300),
    )
    brain = load(BRAIN)
    selected = sorted({cid(value) for value in brain.get("selectedProviders") or [] if cid(value)})
    fixed = {cid(value) for value in brain.get("fixedInLabProviders") or [] if cid(value)}
    compiled = {
        cid(value)
        for value in brain.get("acceptedProgramCompiledProviders") or []
        if cid(value)
    }
    candidates = sorted(fixed | compiled)

    # Only accepted/compiled candidates need an immediate current-byte replay.
    # Unchanged failures remain represented by the census that selected them.
    if candidates:
        retest_cmd = [
            sys.executable,
            "scripts/run_provider_retest.py",
            "--scope", "repair",
        ]
        for provider in candidates:
            retest_cmd.extend(["--provider", provider])
        run(*retest_cmd)
    status_after = load(STATUS)
    # A preserved FULL/PARTIAL OK status alone can be historical and stale.
    # Require the exact retest report, its strict verified identity, and a
    # freshly tested ledger row from this run/SHA before counting a repair.
    validated = current_retest_validated(
        candidates,
        status_after,
        load(ROOT / "automation" / "provider-retest-latest.json") if candidates else {},
        run_id=f"{str(os.environ.get('GITHUB_RUN_ID') or 'local')}-retest",
        sha=str(os.environ.get("GITHUB_SHA") or "local"),
    )
    unresolved = sorted(set(candidates) - set(validated))
    deferred_learning = sorted({
        cid(value)
        for value in brain.get("deferredLearningProviders") or []
        if cid(value)
    })
    remaining_brain = sorted({
        cid(value)
        for value in brain.get("remainingProviders") or []
        if cid(value)
    })
    explicit_learning_handoff = {
        cid(value)
        for value in brain.get("learningHandoffProviders") or []
        if cid(value)
    }
    learn_handoff = sorted(
        (
            explicit_learning_handoff
            if "learningHandoffProviders" in brain
            else (set(deferred_learning) | set(remaining_brain))
        )
        - set(validated)
    )
    preferred_handoffs = brain_learning_preferred_handoffs(brain, set(learn_handoff))
    observed_parents = brain_initial_parent_sha256(brain, set(preferred_handoffs))
    payload = {
        "schemaVersion": 2,
        "sourceCensusRunId": status_before.get("runId"),
        "sourceCensusSha": status_before.get("triggerSha"),
        "repairRunId": str(os.environ.get("GITHUB_RUN_ID") or "local"),
        "sourceFastSha": (str(os.environ.get("GITHUB_SHA") or "").strip().casefold()
                          if re.fullmatch(r"[a-f0-9]{40}", str(os.environ.get("GITHUB_SHA") or "").strip().casefold()) else ""),
        "architectureForce": args.architecture_force,
        "forceCompletenessProviders": sorted(set(targets) & completeness),
        "selectedProviders": selected,
        "candidateProviders": candidates,
        "retestedProviders": candidates,
        "validatedProviders": validated,
        "unresolvedCandidates": unresolved,
        "brainAcceptedRepairCount": int(brain.get("acceptedRepairCount") or 0),
        "brainFixedInLabProviders": sorted(fixed),
        "brainCompiledProviders": sorted(compiled),
        "brainDeferredLearningProviders": deferred_learning,
        # A budget interruption is not strategy exhaustion. Preserve the
        # exact executed-but-unresolved subset for Learning diagnostics.
        "brainBudgetLearningHandoffProviders": sorted({
            cid(value) for value in brain.get("budgetLearningHandoffProviders") or []
            if cid(value) and cid(value) in set(deferred_learning)
        }),
        "brainRemainingProviders": remaining_brain,
        "learnHandoffProviders": learn_handoff,
        "brainLearningPreferredHandoffs": preferred_handoffs,
        "brainObservedInitialParentSha256ByProvider": observed_parents,
        "brainNoProgressReason": brain.get("noProgressReason"),
        "brainAttemptFunnel": brain_attempt_funnel(brain),
        "proofValidationOnlyProviders": sorted({
            cid(x) for x in brain.get("proofValidationOnlyProviders") or [] if cid(x)
        }),
        "nonExecutableLearningProviders": sorted({
            cid(x) for x in brain.get("nonExecutableLearningProviders") or [] if cid(x)
        }),
        "brainTimeBudgetExhausted": brain.get("timeBudgetExhausted") is True,
        "cohortDeferredProviders": cohort_deferred,
        "cohortCapacity": 10,
        "repairQueueAfter": list(status_after.get("repairQueue") or []),
        "publicationAllowed": bool(candidates) and not unresolved,
        "publicationRule": (
            "provider-local Brain candidate only; publication still requires the workflow "
            "to persist exactly the validated current-byte changes"
        ),
    }
    SUMMARY.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Keep census status authority unchanged when no candidate is validated, but
    # always expose the latest Repair/FORCE attempt so the public dashboard never
    # looks frozen while the Brain is actively working.
    status_after["lastRepairAttempt"] = {
        "runId": payload["repairRunId"],
        "sourceCensusRunId": payload["sourceCensusRunId"],
        "selectedProviders": selected,
        "candidateProviders": candidates,
        "validatedProviders": validated,
        "acceptedRepairCount": payload["brainAcceptedRepairCount"],
        "deferredToLearningSlotProviders": learn_handoff,
        "noProgressReason": payload["brainNoProgressReason"],
        "brainAttemptFunnel": payload["brainAttemptFunnel"],
        "timeBudgetExhausted": payload["brainTimeBudgetExhausted"],
        "publicationAllowed": payload["publicationAllowed"],
    }
    STATUS.write_text(
        json.dumps(status_after, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    run(
        sys.executable,
        "scripts/render_provider_census_status_from_state.py",
        "--status", str(STATUS.relative_to(ROOT)),
        "--output", "PROVIDER_CENSUS_STATUS.md",
    )
    print(
        "FIELD_PROVIDER_FAST_REPAIR_DONE "
        f"selected={len(selected)} candidates={len(candidates)} "
        f"validated={len(validated)} unresolved_candidates={len(unresolved)} "
        f"remaining={len(payload['brainRemainingProviders'])} "
        f"learn_handoff={len(payload['learnHandoffProviders'])}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

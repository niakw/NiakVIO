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

from brain_network_memory import sanitize_player_response_fields, sanitize_response_kinds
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
    """Filter already-sanitized causal handoffs to the exact LEARN boundary."""
    raw = brain.get("learningPreferredHandoffs")
    if not isinstance(raw, dict):
        return {}
    allowed_reasons = {
        "search_candidate_reached_successful_player_response_without_terminal_media",
        "player_requests_succeeded_without_stage_or_response_shape_progress",
    }
    out: dict[str, dict[str, Any]] = {}
    for provider in sorted(providers):
        row = raw.get(provider)
        if not isinstance(row, dict):
            continue
        profile = str(row.get("profile") or "").strip().casefold()
        failure = str(row.get("failureClass") or "").strip().casefold()
        reason = str(row.get("reason") or "").strip().casefold()
        if (
            not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", profile)
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", failure)
            or reason not in allowed_reasons
        ):
            continue
        safe = {
            "profile": profile,
            "failureClass": failure,
            "reason": reason,
            "proofAuthority": False,
            "publicationAuthority": False,
        }
        source = str(row.get("sourceProfile") or "").strip().casefold()
        if re.fullmatch(r"[a-z][a-z0-9_]{0,95}", source):
            safe["sourceProfile"] = source
        stage = str(row.get("deepestStage") or "").strip().casefold()
        if stage in {"none", "search", "content_lookup", "detail", "episode", "player"}:
            safe["deepestStage"] = stage
        for field in (
            "providerRequestCount", "successfulProviderRequestCount",
            "successfulPlayerResponseCount", "fourXxCount",
            "providerRequestDelta", "successfulProviderRequestDelta",
            "successfulPlayerResponseDelta", "fourXxDelta",
        ):
            if field in row:
                try:
                    safe[field] = max(0, min(int(row.get(field) or 0), 100000))
                except (TypeError, ValueError):
                    safe[field] = 0
        for field in ("playerResponseKinds", "newPlayerResponseKinds"):
            kinds = sanitize_response_kinds(row.get(field))
            if kinds:
                safe[field] = kinds
        for field in ("playerResponseFields", "newPlayerResponseFields"):
            fields = sanitize_player_response_fields(row.get(field))
            if fields:
                safe[field] = fields
        out[provider] = safe
    return out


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



def proof_first_cohort(
    status: dict[str, Any],
    providers: list[str],
    *,
    limit: int = 10,
    difficulty: dict[str, int] | None = None,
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

    ordered = sorted({cid(value) for value in providers if cid(value)}, key=priority)
    cap = max(1, min(int(limit), 10))
    return ordered[:cap], ordered[cap:]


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
    by_provider = {
        cid(row.get("provider")): str(row.get("status") or "")
        for row in status_after.get("providers") or []
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    validated = sorted(
        provider
        for provider in candidates
        if by_provider.get(provider) in {"FULL OK", "PARTIAL OK"}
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
    payload = {
        "schemaVersion": 2,
        "sourceCensusRunId": status_before.get("runId"),
        "sourceCensusSha": status_before.get("triggerSha"),
        "repairRunId": str(os.environ.get("GITHUB_RUN_ID") or "local"),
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
        "brainRemainingProviders": remaining_brain,
        "learnHandoffProviders": learn_handoff,
        "brainLearningPreferredHandoffs": preferred_handoffs,
        "brainNoProgressReason": brain.get("noProgressReason"),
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

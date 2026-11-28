"""Keep executed-observation metadata separate from generation-only attempts."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any


def observation_timestamp(raw: object) -> datetime | None:
    if not isinstance(raw, str) or not 10 <= len(raw) <= 40:
        return None
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return stamp.astimezone(timezone.utc) if stamp.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


OBSERVATION_FIELDS = (
    "lastOutcome", "lastReason", "memoryRole", "capabilityStrategy",
    "observedPipelineStage", "llmAdvisorGuidanceKind", "llmAdvisorMetaGapGeneration",
    "llmAdvisorExperiment",
    "causalExerciseObserved", "networkExecutionSummary", "networkExecutionDelta",
    "harnessParentContradiction", "harnessParentContradictionEvidence",
    "lastExecutionEvidence", "lastObservedAt", "lastObservedRunId",
)


def merge_observation_fields(
    current: dict[str, Any], incoming: dict[str, Any], *,
    prior_executed: bool, incoming_executed: bool,
) -> None:
    """Merge one observation, independently of cumulative attempt counters."""
    prior_seen = observation_timestamp(current.get("lastSeenAt"))
    incoming_seen = observation_timestamp(incoming.get("lastSeenAt"))
    if "lastSeenAt" in incoming and (
        prior_seen is None or (incoming_seen is not None and incoming_seen >= prior_seen)
    ):
        current["lastSeenAt"] = incoming["lastSeenAt"]

    prior_stamp = observation_timestamp(current.get("lastObservedAt")) if prior_executed else None
    incoming_stamp = observation_timestamp(incoming.get("lastObservedAt")) if incoming_executed else None
    replace = not prior_executed or (
        incoming_executed and (prior_stamp is None or (incoming_stamp is not None and incoming_stamp > prior_stamp))
    )
    if not replace:
        return
    for field in OBSERVATION_FIELDS:
        if field in incoming:
            current[field] = deepcopy(incoming[field])
        elif incoming_stamp is not None:
            # A newly dated observation is a replacement, not a partial
            # update carrying forward evidence from a different execution.
            current.pop(field, None)
    if not incoming_executed or incoming_stamp is None:
        current.pop("lastObservedAt", None)
        current.pop("lastObservedRunId", None)

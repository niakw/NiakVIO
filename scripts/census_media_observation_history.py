#!/usr/bin/env python3
"""Source-pinned media-response witness retention, without Repair/native authority.

Latest lane verdicts remain the canonical result of the latest probe. A timeout
cannot erase a prior playable-looking response, but a recorded response is not
proof that current provider JS or a native player can still decode it.
"""
from __future__ import annotations

from typing import Any, Callable


def retain_media_observation(
    row: dict[str, Any],
    observed_media_lanes: Callable[..., tuple[list[str], list[str]]],
    *,
    previous: dict[str, Any] | None = None,
    seeded: list[dict[str, Any]] | None = None,
    census_run_id: str = "",
    census_sha: str = "",
    previous_run_id: str = "",
    previous_sha: str = "",
) -> None:
    """Preserve historical media response, not identity or decoded playback.

    Historical sources must be explicit positive responses in declared lanes.
    A tested timeout updates *only* the latest-test lane, leaving historical
    witnesses with their older source attribution.
    """
    declared = set(
        str(x).strip().casefold() for x in row.get("declaredLanes") or []
        if str(x).strip().casefold() in {"movie", "tv", "anime"}
    )
    by_lane: dict[str, dict[str, Any]] = {}

    def add(raw: object, *, overwrite: bool = True) -> None:
        if not isinstance(raw, dict):
            return
        lane = str(raw.get("lane") or "").strip().casefold()
        response = str(raw.get("response") or "").strip()
        if lane not in declared or response not in {
            "OK", "playable_verified", "playable_unverified"
        }:
            return
        witness = {
            "lane": lane,
            "response": response,
            "snapshotRunId": str(raw.get("snapshotRunId") or ""),
            "snapshotTriggerSha": str(raw.get("snapshotTriggerSha") or ""),
            "snapshotCommit": str(raw.get("snapshotCommit") or ""),
            "sourceTestedInSnapshot": raw.get("sourceTestedInSnapshot") is True,
        }
        if overwrite or lane not in by_lane:
            by_lane[lane] = witness

    # Archive can rehydrate positives already lost by a previous renderer.
    # It never adds a new provider or a lane absent from the current catalogue.
    for witness in seeded if isinstance(seeded, list) else []:
        add(witness)
    previous = previous if isinstance(previous, dict) else {}
    for witness in previous.get("mediaLastObservedWitnesses") or []:
        add(witness)

    # Legacy baselines did not store their per-lane witness separately.
    older_positive, older_pending = observed_media_lanes(
        previous.get("latestLaneVerdicts"),
        previous.get("declaredLanes"),
        previous.get("currentVerifiedLanes"),
    )
    for lane in older_positive:
        if lane in declared:
            add({
                "lane": lane,
                "response": ("playable_unverified" if lane in older_pending else "OK"),
                "snapshotRunId": str(previous_run_id),
                "snapshotTriggerSha": str(previous_sha),
                "sourceTestedInSnapshot": previous.get("mediaEvidenceFresh") is True,
            }, overwrite=False)

    latest_positive, latest_pending = observed_media_lanes(
        row.get("latestLaneVerdicts"),
        row.get("declaredLanes"),
        row.get("currentVerifiedLanes"),
    )
    if row.get("testedThisRun") is True:
        for lane in latest_positive:
            add({
                "lane": lane,
                "response": ("playable_unverified" if lane in latest_pending else "OK"),
                "snapshotRunId": str(census_run_id),
                "snapshotTriggerSha": str(census_sha),
                "sourceTestedInSnapshot": True,
            })
    row["mediaLatestPositiveLanes"] = (
        latest_positive if row.get("testedThisRun") is True else []
    )
    row["mediaLastObservedWitnesses"] = [
        by_lane[lane] for lane in sorted(by_lane)
    ]
    row["mediaPositiveLanes"] = sorted(by_lane)
    row["identityPendingLanes"] = sorted(
        lane for lane, witness in by_lane.items()
        if witness["response"] == "playable_unverified"
        and lane not in (row.get("currentVerifiedLanes") or [])
    )
    row["mediaEvidenceFresh"] = bool(row["mediaLatestPositiveLanes"])

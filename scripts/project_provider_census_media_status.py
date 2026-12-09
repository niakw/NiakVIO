#!/usr/bin/env python3
"""Project existing source-census media evidence without changing proof status.

Runs on the already-persisted Census. A media-positive last-known lane is
NEVER newly repaired, TMDB-verified, native-decoded or currently reachable
merely because this display projection was generated.
"""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from render_provider_census_status import (
    enabled_manifest_provider_ids, media_evidence_summary, observed_media_lanes,
)
from render_provider_census_status_from_state import render


def project(state: dict) -> dict:
    if state.get("schemaVersion") != 3:
        raise ValueError("unrecognized Census schema")
    rows = state.get("providers")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Census has no providers")
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Census provider row invalid")
        provider = str(row.get("provider") or "").strip().casefold()
        if not provider or provider in seen:
            raise ValueError("Census provider IDs are missing or duplicated")
        seen.add(provider)
        pos, pending = observed_media_lanes(
            row.get("latestLaneVerdicts"), row.get("declaredLanes"),
            row.get("currentVerifiedLanes")
        )
        row["mediaPositiveLanes"] = pos
        row["identityPendingLanes"] = pending
        row["mediaEvidenceFresh"] = bool(pos and row.get("testedThisRun") is True)
    summary = media_evidence_summary(rows, enabled_manifest_provider_ids())
    state["mediaEvidence"] = summary
    state["mediaPositiveProviders"] = summary["mediaPositiveProviders"]
    state["mediaIdentityPendingQueue"] = summary["mediaIdentityPendingQueue"]
    # Preserve the source run, source SHA, status counts, queues, and per-lane
    # verdicts exactly. This projection has NO new playback/Repair authority.
    return state


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", type=Path, required=True)
    ap.add_argument("--markdown", type=Path, required=True)
    args = ap.parse_args()
    state = json.loads(args.status.read_text(encoding="utf-8"))
    before = json.loads(json.dumps(state))
    new = project(state)
    for field in ("runId", "triggerSha", "counts", "repairQueue", "brainQueue",
                  "symptomaticProviders", "lastRepairAttempt"):
        if new.get(field) != before.get(field):
            raise ValueError("attempted to modify product proof or Repair authority: " + field)
    for old, row in zip(before["providers"], new["providers"]):
        for field in ("provider", "status", "currentVerifiedLanes",
                      "latestLaneVerdicts", "repairEligible", "brainCheckRequired"):
            if row.get(field) != old.get(field):
                raise ValueError("attempted to alter provider proof: " + field)
    # Markdown presentation sorts rows; never mutate source Census ordering.
    document = render(copy.deepcopy(new))
    serialized = json.dumps(new, ensure_ascii=False, indent=2) + "\n"
    if args.status.read_text(encoding="utf-8") != serialized:
        args.status.write_text(serialized, encoding="utf-8")
    if not args.markdown.is_file() or args.markdown.read_text(encoding="utf-8") != document:
        args.markdown.write_text(document, encoding="utf-8")
    summary = new["mediaEvidence"]
    print("FIELD_CENSUS_MEDIA_STATUS_PROJECTION "
          f"providers={len(new['providers'])} "
          f"last_observed_positive={summary['mediaPositiveCount']} "
          f"census_nondisabled_positive={summary['censusNonDisabledMediaPositiveCount']} "
          f"manifest_full_ok={summary['manifestEnabledFullOkCount']} "
          f"source_census_positive={summary['mediaPositiveFreshCount']} "
          f"identity_pending={summary['mediaIdentityPendingCount']} "
          "native_playback_authority=false repair_authority=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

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
    enabled_manifest_provider_ids, media_evidence_summary, media_response_tier,
    observed_media_lanes, retain_media_observation,
)
from render_provider_census_status_from_state import render


def project(state: dict, media_history: dict | None = None) -> dict:
    if state.get("schemaVersion") != 3:
        raise ValueError("unrecognized Census schema")
    rows = state.get("providers")
    if not isinstance(rows, list) or not rows:
        raise ValueError("Census has no providers")
    seeds = (media_history or {}).get("providers")
    seeds = seeds if isinstance(seeds, dict) else {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Census provider row invalid")
        provider = str(row.get("provider") or "").strip().casefold()
        if not provider or provider in seen:
            raise ValueError("Census provider IDs are missing or duplicated")
        seen.add(provider)
        retain_media_observation(
            row, observed_media_lanes,
            previous=dict(row),
            seeded=seeds.get(provider),
            census_run_id=str(state.get("runId") or ""),
            census_sha=str(state.get("triggerSha") or ""),
            previous_run_id=str(state.get("runId") or ""),
            previous_sha=str(state.get("triggerSha") or ""),
        )
        row["mediaResponseTier"] = media_response_tier(row)
    enabled = enabled_manifest_provider_ids()
    summary = media_evidence_summary(rows, enabled)
    # Product membership is an independent authority boundary. The media
    # projector must not quietly inherit enabled=false/absent Census rows.
    actual_positive = sorted(
        row["provider"] for row in rows
        if row.get("mediaPositiveLanes")
        and row["provider"] in enabled
        and str(row.get("status") or "") != "DISABLED"
        and row.get("authorityAction") not in {
            "KEEP_DISABLED", "DISABLE_MANUAL_POLICY",
            "DISABLE_SOURCE_REMOVED", "DISABLE_AUTHORITY_EXHAUSTED",
        }
        and str(row.get("authorityClass") or "") not in {
            "disabled", "manual-off", "source-removed", "stale-direct",
        }
    )
    print("FIELD_CENSUS_MANIFEST_JOIN "
          f"enabled={len(enabled)} "
          f"expected_media_positive={len(actual_positive)} "
          f"reported_media_positive={summary['mediaPositiveCount']} "
          f"enabled_missing_meowtv={'meowtv' not in enabled} "
          f"enabled_has_purstream={'purstream' in enabled}")
    if summary["mediaPositiveProviders"] != actual_positive:
        raise ValueError("media-positive production Census join differs from enabled manifests")
    if any(provider not in enabled for provider in summary["manifestEnabledFullOkProviders"]):
        raise ValueError("off-manifest FULL OK counted as production")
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
    ap.add_argument("--media-history", type=Path, default=Path("automation/provider-census-media-history.json"))
    args = ap.parse_args()
    state = json.loads(args.status.read_text(encoding="utf-8"))
    before = json.loads(json.dumps(state))
    media_history = json.loads(args.media_history.read_text(encoding="utf-8")) if args.media_history.is_file() else {}
    if media_history and media_history.get("schemaVersion") != 1:
        raise ValueError("unrecognized historical media-response seed schema")
    new = project(state, media_history)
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
          f"latest_source_positive={summary['mediaLatestSourcePositiveCount']} "
          f"historical_only_positive={summary['mediaHistoricalOnlyPositiveCount']} "
          f"census_nondisabled_positive={summary['censusNonDisabledMediaPositiveCount']} "
          f"manifest_full_ok={summary['manifestEnabledFullOkCount']} "
          f"source_census_positive={summary['mediaPositiveFreshCount']} "
          f"identity_pending={summary['mediaIdentityPendingCount']} "
          f"media_response_full={summary['mediaResponseFullOkCount']} "
          f"media_response_partial={summary['mediaResponsePartialOkCount']} "
          f"media_response_carried={summary['mediaResponseCarriedCount']} "
          "native_playback_authority=false repair_authority=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

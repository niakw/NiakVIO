#!/usr/bin/env python3
"""Classify disabled-provider recovery evidence without granting publication authority."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load(path: Path) -> dict[str, Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(path)
    return value


TRANSPORT_INCONCLUSIVE_STATUSES = {"blocked", "unavailable", "provider-unreachable"}
TRANSPORT_INCONCLUSIVE_FAILURES = {
    "provider-http-blocked",
    "provider-http-unavailable",
    "no-provider-request-observed",
}


def transport_inconclusive(rows: list[dict[str, Any]]) -> bool:
    for row in rows:
        if canon(row.get("status")) in TRANSPORT_INCONCLUSIVE_STATUSES:
            return True
        evidence=row.get("evidence") if isinstance(row.get("evidence"),dict) else {}
        failures=evidence.get("failure_classes") if isinstance(evidence.get("failure_classes"),list) else []
        if any(canon(value) in TRANSPORT_INCONCLUSIVE_FAILURES for value in failures):
            return True
    return False


def matching_health_rows(health: dict[str, Any], provider: str) -> list[dict[str, Any]]:
    rows=health.get("providers") or health.get("results") or []
    return [
        row for row in rows
        if isinstance(row,dict)
        and canon(row.get("provider") or row.get("canonical_id") or row.get("upstream_id") or row.get("id"))==provider
    ]


def declared_lanes(rows: list[dict[str, Any]]) -> set[str]:
    lanes:set[str]=set()
    for row in rows:
        profile=row.get("candidate_profile") if isinstance(row.get("candidate_profile"),dict) else {}
        raw=profile.get("required_fixture_categories") or []
        for value in raw:
            lane=canon(value)
            if lane:
                lanes.add(lane)
    return lanes


def cross_fixture_duplicate_duration(rows: list[dict[str, Any]]) -> bool:
    durations:dict[int,set[str]]={}
    for row in rows:
        for test in row.get("tests") or []:
            if not isinstance(test,dict):
                continue
            fixture=test.get("fixture") if isinstance(test.get("fixture"),dict) else {}
            identity=canon(fixture.get("tmdbId") or fixture.get("id") or fixture.get("label") or fixture.get("title"))
            lane=canon(fixture.get("category") or fixture.get("mediaType"))
            fixture_key=f"{lane}:{identity}" if identity else lane
            if not fixture_key:
                continue
            for host in test.get("host_results") or []:
                if not isinstance(host,dict):
                    continue
                if not (
                    host.get("playback_verified") is True
                    and host.get("payload_verified") is True
                ):
                    continue
                if host.get("duration_identity_mismatch") is True or host.get("short_vod_preview") is True:
                    continue
                duration=host.get("media_duration_seconds")
                if not isinstance(duration,(int,float)) or isinstance(duration,bool):
                    continue
                seconds=int(round(float(duration)))
                if seconds <= 0:
                    continue
                durations.setdefault(seconds,set()).add(fixture_key)
    return any(len(fixtures)>=2 for fixtures in durations.values())


def identity_verified_lanes(rows: list[dict[str, Any]]) -> set[str]:
    lanes:set[str]=set()
    for row in rows:
        for test in row.get("tests") or []:
            if not isinstance(test,dict):
                continue
            fixture=test.get("fixture") if isinstance(test.get("fixture"),dict) else {}
            lane=canon(fixture.get("category") or fixture.get("mediaType"))
            if not lane:
                continue
            for host in test.get("host_results") or []:
                if not isinstance(host,dict):
                    continue
                if (
                    host.get("playback_verified") is True
                    and host.get("payload_verified") is True
                    and str(host.get("content_identity_status") or "")=="match"
                    and host.get("duration_identity_mismatch") is not True
                ):
                    lanes.add(lane)
                    break
    return lanes


def classify(
    health: dict[str, Any],
    guidance: dict[str, Any],
    provider: str,
    *,
    residential_transport_active: bool,
    candidate_sha: str = "",
) -> dict[str, Any]:
    provider=canon(provider)
    rows=matching_health_rows(health,provider)
    if not rows:
        raise RuntimeError(f"{provider}: disabled recovery health row missing")
    guidance_rows=[
        row for row in guidance.get("rows") or []
        if isinstance(row,dict) and canon(row.get("providerId"))==provider
    ]
    if guidance.get("publicationAuthority") is not False or guidance.get("directMutationAuthority") is not False:
        raise RuntimeError("Brain guidance unexpectedly grants publication/direct mutation authority")

    statuses={str(row.get("status") or "").strip().casefold() for row in rows}
    if not guidance_rows and "runtime_error" in statuses:
        raise RuntimeError(f"Brain LLM abstained despite deterministic runtime error for {provider}")

    aggregate_healthy=any(status=="healthy" for status in statuses)
    declared=declared_lanes(rows)
    verified=identity_verified_lanes(rows)
    missing=sorted(declared-verified)
    transport_blocked=transport_inconclusive(rows)
    payload_conflict=cross_fixture_duplicate_duration(rows)
    health_shas=sorted({
        str(row.get("sha256") or "").strip().casefold()
        for row in rows
        if str(row.get("sha256") or "").strip()
    })
    candidate_sha=str(candidate_sha or "").strip().casefold()
    baseline_candidate_mismatch=bool(
        candidate_sha and candidate_sha not in health_shas
    )
    terminal_identity_complete=(
        bool(declared)
        and aggregate_healthy
        and not missing
        and not transport_blocked
        and not payload_conflict
    )

    if transport_blocked:
        next_action="transport_inconclusive_replay"
    elif payload_conflict:
        next_action="cross_fixture_payload_conflict"
    elif guidance_rows and not baseline_candidate_mismatch:
        next_action="bounded_learning_repair"
    elif terminal_identity_complete:
        next_action="exact_playback_identity_replay"
    elif aggregate_healthy:
        next_action="identity_inconclusive_replay"
    elif baseline_candidate_mismatch:
        next_action="candidate_baseline_replay"
    else:
        next_action="transport_inconclusive_replay"

    return {
        "schemaVersion":2,
        "provider":provider,
        "brainGuidanceRows":len(guidance_rows),
        "brainAbstained":not bool(guidance_rows),
        "aggregateHealthHealthy":aggregate_healthy,
        "currentDisabledHealthHealthy":terminal_identity_complete,
        "declaredLanes":sorted(declared),
        "identityVerifiedLanes":sorted(verified & declared),
        "missingIdentityVerifiedLanes":missing,
        "observedStatuses":sorted(statuses),
        "residentialTransportActive":bool(residential_transport_active),
        "transportInconclusive":transport_blocked or next_action=="transport_inconclusive_replay",
        "crossFixtureDuplicateDuration":payload_conflict,
        "baselineCandidateMismatch":baseline_candidate_mismatch,
        "observedHealthSha256":health_shas[0] if health_shas else "",
        "learningCandidateSha256":candidate_sha,
        "guidanceSuppressedByTransport":bool(guidance_rows) and transport_blocked,
        "guidanceSuppressedByPayloadConflict":bool(guidance_rows) and payload_conflict,
        "guidanceSuppressedByBaselineMismatch":bool(guidance_rows) and baseline_candidate_mismatch,
        "repairRequired":next_action=="bounded_learning_repair",
        "publicationAuthority":False,
        "directMutationAuthority":False,
        "nextAction":next_action,
    }


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--health",type=Path,required=True)
    ap.add_argument("--guidance",type=Path,required=True)
    ap.add_argument("--provider",required=True)
    ap.add_argument("--residential-active",action="store_true")
    ap.add_argument("--candidate-sha",default="")
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    result=classify(load(args.health),load(args.guidance),args.provider,residential_transport_active=args.residential_active,candidate_sha=args.candidate_sha)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(
        "FIELD_DISABLED_RECOVERY_DISPOSITION",
        f"provider={result['provider']}",
        f"aggregate_healthy={str(result['aggregateHealthHealthy']).lower()}",
        f"terminal_identity_complete={str(result['currentDisabledHealthHealthy']).lower()}",
        f"missing={','.join(result['missingIdentityVerifiedLanes']) or 'none'}",
        f"transport_inconclusive={str(result['transportInconclusive']).lower()}",
        f"cross_fixture_duplicate_duration={str(result['crossFixtureDuplicateDuration']).lower()}",
        f"baseline_candidate_mismatch={str(result['baselineCandidateMismatch']).lower()}",
        f"action={result['nextAction']}",
    )
    return 0


if __name__=="__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rank provider priority from total stream coverage and mean stream score.

Evidence comes from two real measurement labs:

* native TV corpus logs ranked by ``scripts/rank_provider_portfolio.cjs``
  (coverage, mean stream score, transport and latency per provider);
* the latest full provider census (per-sample coverage and duration fallback).

The resulting order drives ``provider_catalog.json`` ``manifestOrder`` and the
published projections. Response time is an explicit automatic criterion: fast
providers keep more points and providers at or above ``response_time.slow_ms``
are placed in a lower order band. Both the weight and the thresholds live in
``.github/provider-portfolio-policy.json`` so they can evolve with the other
criteria. It is advisory for retirement (never disables a provider); only
provider lifecycle owns activation.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from generate_language_manifests import build_no_anime_manifest, nested_entry  # noqa: E402

FALLBACK_WEIGHTS = {
    "catalogue_coverage": 50,
    "mean_stream_score": 20,
    "cross_platform_consistency": 5,
    "transport_success": 5,
    "response_time": 15,
    "vf_value": 3,
    "specialist_value": 2,
}

FALLBACK_RESPONSE_TIME = {
    "fast_ms": 4000,
    "slow_ms": 12000,
    "slow_providers_last": True,
}

# Scoring placeholder only. This value must never be reported as a measured
# stream score: it is used when census coverage exists without native TV rows.
PROVISIONAL_STREAM_SCORE = 35.0
MEAN_STREAM_SCORE_SOURCES = ("native_tv", "provisional_fallback", "unavailable")


def canonical(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def clamp01(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, number))


def census_provider_stats(merged: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    stats: dict[str, dict[str, Any]] = {}
    rows = (merged or {}).get("rows") if isinstance(merged, dict) else None
    if not isinstance(rows, list):
        return stats
    for row in rows:
        if not isinstance(row, dict):
            continue
        pid = canonical(row.get("provider_id") or row.get("provider"))
        if not pid:
            continue
        bucket = stats.setdefault(pid, {"samples": 0, "positive": 0, "durations": [], "lanes": {}})
        lane = str(row.get("semantic_type") or row.get("media_type") or "unknown").strip().lower()
        lane_bucket = bucket["lanes"].setdefault(lane, {"samples": 0, "positive": 0})
        samples = row.get("samples") if isinstance(row.get("samples"), list) else []
        if samples:
            for sample in samples:
                if not isinstance(sample, dict):
                    continue
                bucket["samples"] += 1
                lane_bucket["samples"] += 1
                if int(sample.get("streams_returned") or 0) > 0 or int(sample.get("playable") or 0) > 0:
                    bucket["positive"] += 1
                    lane_bucket["positive"] += 1
                duration = sample.get("duration_ms")
                if isinstance(duration, (int, float)) and duration >= 0:
                    bucket["durations"].append(float(duration))
        else:
            bucket["samples"] += 1
            lane_bucket["samples"] += 1
            if int(row.get("streams_returned") or 0) > 0 or int(row.get("playable") or 0) > 0:
                bucket["positive"] += 1
                lane_bucket["positive"] += 1
            duration = row.get("duration_ms")
            if isinstance(duration, (int, float)) and duration >= 0:
                bucket["durations"].append(float(duration))
    for bucket in stats.values():
        bucket["coverage"] = bucket["positive"] / bucket["samples"] if bucket["samples"] else None
        bucket["averageDurationMs"] = (
            statistics.mean(bucket["durations"]) if bucket["durations"] else None
        )
        lanes = bucket.get("lanes") or {}
        positive_lanes = sum(1 for lane in lanes.values() if lane["positive"] > 0)
        bucket["laneConsistency"] = positive_lanes / len(lanes) if lanes else None
    return stats


def status_map(status_doc: dict[str, Any] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    providers = (status_doc or {}).get("providers") if isinstance(status_doc, dict) else None
    if isinstance(providers, list):
        for row in providers:
            if isinstance(row, dict):
                pid = canonical(row.get("provider") or row.get("id"))
                if pid:
                    out[pid] = str(row.get("status") or "unknown")
    elif isinstance(providers, dict):
        for pid, row in providers.items():
            if isinstance(row, dict):
                out[canonical(pid)] = str(row.get("status") or "unknown")
    return out


def announced_types(scraper: dict[str, Any]) -> list[str]:
    raw = scraper.get("published_types") or scraper.get("supportedTypes") or []
    return [str(value).strip().lower() for value in raw if str(value).strip()]


def score_providers(
    catalog: dict[str, Any],
    portfolio: dict[str, Any] | None,
    status_doc: dict[str, Any] | None,
    census_merged: dict[str, Any] | None,
    policy: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    weights = {**FALLBACK_WEIGHTS, **((policy or {}).get("score_weights") or {})}
    eligibility = (policy or {}).get("eligibility") or {}
    response_time = {**FALLBACK_RESPONSE_TIME, **((policy or {}).get("response_time") or {})}
    fast_ms = max(1.0, float(response_time.get("fast_ms") or 4000))
    slow_ms = max(fast_ms + 1.0, float(response_time.get("slow_ms") or 12000))
    slow_providers_last = bool(response_time.get("slow_providers_last", True))

    def response_time_rate(duration: float | None) -> float:
        if duration is None or duration <= 0:
            return 0.0
        if duration <= fast_ms:
            return 1.0
        if duration >= slow_ms:
            return 0.0
        return (slow_ms - duration) / (slow_ms - fast_ms)
    portfolio_rows = {
        canonical(row.get("provider")): row
        for row in (portfolio or {}).get("providers") or []
        if isinstance(row, dict) and canonical(row.get("provider"))
    }
    statuses = status_map(status_doc)
    census = census_provider_stats(census_merged)

    ranked: list[dict[str, Any]] = []
    for record in (catalog or {}).get("providers") or []:
        if not isinstance(record, dict):
            continue
        scraper = record.get("scraper") if isinstance(record.get("scraper"), dict) else {}
        pid = canonical(record.get("canonicalId") or scraper.get("id"))
        if not pid:
            continue
        projections = record.get("projections") if isinstance(record.get("projections"), dict) else {}
        native = portfolio_rows.get(pid)
        native_evidence = bool(native and int(native.get("opportunities") or 0) > 0)
        native_coverage = clamp01(native.get("catalogueCoverageRate")) if native_evidence else None
        native_score = (
            float(native["meanStreamScore"])
            if native_evidence
            and native.get("meanStreamScore") is not None
            and int(native.get("streamRowCount") or 0) > 0
            else None
        )
        native_transport = (
            clamp01(native.get("transportSuccessRate")) if native_evidence else None
        )
        native_duration = (
            float(native.get("averageDurationMs"))
            if native_evidence and native.get("averageDurationMs") is not None
            else None
        )
        native_cross = (
            clamp01(native.get("crossPlatformFixtureRate"))
            if native_evidence and int(native.get("crossPlatformFixtures") or 0) > 0
            else None
        )
        census_row = census.get(pid) or {}
        census_coverage = census_row.get("coverage")
        census_duration = census_row.get("averageDurationMs")
        census_cross = census_row.get("laneConsistency")

        coverage_values = [value for value in (native_coverage, census_coverage) if value is not None]
        coverage = sum(coverage_values) / len(coverage_values) if coverage_values else 0.0
        cross_values = [value for value in (native_cross, census_cross) if value is not None]
        cross = sum(cross_values) / len(cross_values) if cross_values else 0.0
        if native_score is not None:
            mean_score = native_score
            mean_score_source = "native_tv"
            mean_score_provisional = False
        elif coverage > 0:
            # Provisional scoring placeholder for providers with streams but no
            # native TV per-row quality evidence. Never present it as measured.
            mean_score = PROVISIONAL_STREAM_SCORE
            mean_score_source = "provisional_fallback"
            mean_score_provisional = True
        else:
            mean_score = 0.0
            mean_score_source = "unavailable"
            mean_score_provisional = False
        transport = native_transport if native_transport is not None else (1.0 if coverage > 0 else 0.0)
        if native_duration is not None and native_duration > 0:
            duration_ms = native_duration
        elif census_duration is not None:
            duration_ms = census_duration
        else:
            duration_ms = None
        response_rate = response_time_rate(duration_ms)
        response_time_slow = bool(
            slow_providers_last and duration_ms is not None and duration_ms >= slow_ms
        )
        response_weight = float(weights.get("response_time", weights.get("latency", 15)))
        types = announced_types(scraper)
        anime_specialist = bool(types) and "anime" in types and set(types) <= {"anime", "tv"}
        vf = projections.get("vf") is True
        score = (
            coverage * float(weights["catalogue_coverage"])
            + (mean_score / 100.0) * float(weights["mean_stream_score"])
            + cross * float(weights["cross_platform_consistency"])
            + transport * float(weights["transport_success"])
            + response_rate * response_weight
            + (float(weights["vf_value"]) if vf else 0.0)
            + (float(weights["specialist_value"]) if anime_specialist else 0.0)
        )
        row = {
            "provider": pid,
            "scraperId": scraper.get("id"),
            "projections": {"general": projections.get("general") is True, "vf": vf},
            "enabled": scraper.get("enabled") is not False,
            "priorityScore": round(score, 2),
            "coverageRate": round(coverage, 4),
            "meanStreamScore": round(native_score, 1) if native_score is not None else None,
            "meanStreamScoreSource": mean_score_source,
            "meanStreamScoreProvisional": mean_score_provisional,
            "meanStreamScoreFallbackValue": PROVISIONAL_STREAM_SCORE if mean_score_provisional else None,
            "crossPlatformConsistency": round(cross, 4),
            "transportSuccessRate": round(transport, 4),
            "averageDurationMs": None if duration_ms is None else round(duration_ms),
            "responseTimeRate": round(response_rate, 4),
            "responseTimeSlow": response_time_slow,
            "censusStatus": statuses.get(pid, "unknown"),
            "animeSpecialist": anime_specialist,
            "evidence": {
                "nativeTv": native_evidence,
                "nativeOpportunities": int(native.get("opportunities") or 0) if native_evidence else 0,
                "nativeMeanStreamScore": native_score,
                "nativeStreamRows": int(native.get("streamRowCount") or 0) if native_evidence else 0,
                "nativeCrossPlatformFixtures": int(native.get("crossPlatformFixtures") or 0) if native_evidence else 0,
                "censusSamples": int(census_row.get("samples") or 0),
                "censusPositiveSamples": int(census_row.get("positive") or 0),
                "censusLaneConsistency": round(census_cross, 4) if isinstance(census_cross, (int, float)) else None,
            },
        }
        ranked.append(row)
    return ranked, {row["provider"]: row for row in ranked}


def order_projection(
    members: list[str],
    ranking: dict[str, dict[str, Any]],
    enabled: dict[str, bool] | None = None,
) -> list[str]:
    enabled_map = enabled or {}

    def sort_key(pid: str) -> tuple[Any, ...]:
        row = ranking.get(pid, {})
        duration = row.get("averageDurationMs")
        return (
            0 if enabled_map.get(pid, True) else 1,
            1 if row.get("responseTimeSlow") is True else 0,
            -float(row.get("priorityScore") or 0.0),
            -float(row.get("coverageRate") or 0.0),
            float("inf") if duration is None else float(duration),
            pid,
        )

    return sorted((canonical(pid) for pid in members), key=sort_key)


def reorder_rows(payload: dict[str, Any], ordered_ids: list[str]) -> dict[str, Any]:
    rows = payload.get("scrapers") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("manifest rows are missing")
    by_id = {canonical(row.get("id")): row for row in rows if isinstance(row, dict)}
    expected = set(ordered_ids)
    if set(by_id) != expected:
        raise ValueError(
            f"manifest order mismatch: missing={sorted(expected - set(by_id))} "
            f"extra={sorted(set(by_id) - expected)}"
        )
    updated = dict(payload)
    updated["scrapers"] = [nested_entry(by_id[pid]) if "filename" not in by_id[pid] else by_id[pid] for pid in ordered_ids]
    return updated


def apply_order(
    catalog: dict[str, Any],
    manifest: dict[str, Any],
    vf_manifest: dict[str, Any],
    order: dict[str, list[str]],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Return updated catalog, manifests and no-anime projections."""
    general_order = [canonical(value) for value in order.get("general") or []]
    vf_order = [canonical(value) for value in order.get("vf") or []]
    records = {
        canonical(record.get("canonicalId") or (record.get("scraper") or {}).get("id")): record
        for record in catalog.get("providers") or []
        if isinstance(record, dict)
    }
    general_members = {
        pid for pid, record in records.items() if (record.get("projections") or {}).get("general") is True
    }
    vf_members = {
        pid for pid, record in records.items() if (record.get("projections") or {}).get("vf") is True
    }
    if set(general_order) != general_members:
        raise ValueError("general order must exactly match general catalog projection")
    if set(vf_order) != vf_members:
        raise ValueError("vf order must exactly match vf catalog projection")
    updated_catalog = json.loads(json.dumps(catalog))
    updated_catalog["manifestOrder"] = {"general": general_order, "vf": vf_order}
    updated_catalog["providers"] = [
        records[pid] for pid in general_order
    ] + [records[pid] for pid in vf_order if pid not in general_members]
    updated_manifest = reorder_rows(manifest, general_order)
    updated_vf = reorder_rows(vf_manifest, vf_order)
    return (
        updated_catalog,
        updated_manifest,
        updated_vf,
        build_no_anime_manifest(updated_manifest),
        build_no_anime_manifest(updated_vf),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "provider_catalog.json")
    parser.add_argument("--manifest", type=Path, default=ROOT / "manifest.json")
    parser.add_argument("--vf-manifest", type=Path, default=ROOT / "vf/manifest.json")
    parser.add_argument("--policy", type=Path, default=ROOT / ".github/provider-portfolio-policy.json")
    parser.add_argument("--census-status", type=Path, default=ROOT / "automation/provider-census-status.json")
    parser.add_argument("--census-merged", type=Path, default=None)
    parser.add_argument("--portfolio", type=Path, default=None)
    parser.add_argument("--sources", type=Path, default=ROOT / "sources.json")
    parser.add_argument("--output", type=Path, default=ROOT / "automation/provider-priority-ranking.json")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    catalog = load_json(args.catalog)
    manifest = load_json(args.manifest)
    vf_manifest = load_json(args.vf_manifest)
    policy = load_json(args.policy) if args.policy.is_file() else {}
    status_doc = load_json(args.census_status) if args.census_status.is_file() else {}
    census_merged = load_json(args.census_merged) if args.census_merged and args.census_merged.is_file() else None
    portfolio = load_json(args.portfolio) if args.portfolio and args.portfolio.is_file() else None

    ranked, by_id = score_providers(catalog, portfolio, status_doc, census_merged, policy)
    manifest_enabled: dict[str, dict[str, bool]] = {"general": {}, "vf": {}}
    for projection, payload in (("general", manifest), ("vf", vf_manifest)):
        for row in payload.get("scrapers") or []:
            if isinstance(row, dict):
                manifest_enabled[projection][canonical(row.get("id"))] = row.get("enabled") is not False
    general_members = [pid for pid, row in by_id.items() if row["projections"]["general"]]
    vf_members = [pid for pid, row in by_id.items() if row["projections"]["vf"]]
    general_order = order_projection(general_members, by_id, manifest_enabled["general"])
    vf_order = order_projection(vf_members, by_id, manifest_enabled["vf"])
    for index, pid in enumerate(general_order, 1):
        by_id[pid]["generalPriorityRank"] = index
    for index, pid in enumerate(vf_order, 1):
        by_id[pid]["vfPriorityRank"] = index
    ranked_sorted = sorted(
        ranked,
        key=lambda row: (
            row.get("generalPriorityRank") or row.get("vfPriorityRank") or 10_000,
            row["provider"],
        ),
    )
    report = {
        "schemaVersion": 1,
        "generatedAt": dt.datetime.now(dt.timezone.utc).isoformat(),
        "policy": ".github/provider-portfolio-policy.json",
        "weights": {**FALLBACK_WEIGHTS, **((policy or {}).get("score_weights") or {})},
        "responseTimePolicy": {
            "source": "averageDurationMs from native TV portfolio or census",
            "fastMs": round(max(1.0, float(((policy or {}).get("response_time") or {}).get("fast_ms") or 4000))),
            "slowMs": round(max(2.0, float(((policy or {}).get("response_time") or {}).get("slow_ms") or 12000))),
            "slowProvidersLast": bool(((policy or {}).get("response_time") or {}).get("slow_providers_last", True)),
            "rule": "score decreases linearly from fast_ms to slow_ms; providers at or above slow_ms are ordered after normal providers when slow_providers_last is true",
        },
        "evidence": {
            "portfolio": args.portfolio.name if args.portfolio else None,
            "censusMerged": args.census_merged.name if args.census_merged else None,
            "censusStatus": args.census_status.name if args.census_status.is_file() else None,
        },
        "meanStreamScorePolicy": {
            "measuredSource": "native_tv",
            "measuredField": "meanStreamScore",
            "provisionalSource": "provisional_fallback",
            "provisionalFallbackValue": PROVISIONAL_STREAM_SCORE,
            "rule": "meanStreamScore is null unless native TV stream rows were measured; fallback values are scoring placeholders only",
        },
        "provisional": {
            "meanStreamScoreFallbackProviders": sum(
                1 for row in ranked if row.get("meanStreamScoreSource") == "provisional_fallback"
            ),
            "measuredNativeMeanStreamScoreProviders": sum(
                1 for row in ranked if row.get("meanStreamScoreSource") == "native_tv"
            ),
        },
        "order": {"general": general_order, "vf": vf_order},
        "providers": ranked_sorted,
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.apply:
        updated_catalog, updated_manifest, updated_vf, general_no_anime, vf_no_anime = apply_order(
            catalog, manifest, vf_manifest, report["order"]
        )
        for path, payload in (
            (args.catalog, updated_catalog),
            (args.manifest, updated_manifest),
            (args.vf_manifest, updated_vf),
            (ROOT / "no-anime" / "manifest.json", general_no_anime),
            (ROOT / "vf-no-anime" / "manifest.json", vf_no_anime),
        ):
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.sources.is_file():
            sources = load_json(args.sources)
            policy_doc = sources.get("selection_policy") if isinstance(sources, dict) else None
            if isinstance(policy_doc, dict):
                combined = general_order + [pid for pid in vf_order if pid not in set(general_order)]
                policy_doc["manual_provider_priority"] = combined
                args.sources.write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "FIELD_PROVIDER_PRIORITY_ORDER "
        + json.dumps(
            {
                "general": len(general_order),
                "vf": len(vf_order),
                "applied": bool(args.apply),
                "output": str(args.output) if args.output else None,
            },
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

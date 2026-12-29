#!/usr/bin/env python3
"""Render a durable provider-state ledger from the full adaptive census.

The renderer deliberately separates "no current catalogue proof" from a broken
provider. Historical positive fixtures are preservation evidence, not permission
to call stale URLs healthy.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from census_media_observation_history import retain_media_observation
from provider_blocker_taxonomy import (
    ACTIONABLE_BLOCKER_CLASSES,
    BLOCKER_CLASSES,
    apply_to_row,
    blocker_counts,
    blocker_queues,
)

GOOD = "playable_verified"

STATUS_META = {
    "FULL OK": ("🟢", "at least one readable playable stream was verified without an identity contradiction; other declared lanes are not required, and carried rows were not revalidated on this census SHA"),
    "PARTIAL OK": ("🟡", "legacy status only: one readable playable stream now produces FULL OK"),
    "CANDIDATE OK": ("🟦", "an unpublished repair/reconstruction candidate retained media/identity proof; current published provider bytes have not reproduced it; native playback is not implied"),
    "PROOF REFRESH REQUIRED": ("🔹", "media responses have been observed without an independent source-identity match; retain streams as positive transport evidence and request identity proof, not another extractor repair"),
    "ROUTE PROVEN": ("🟪", "live provider routes are qualified for the declared lanes, but terminal media is not currently verified"),
    "NO PROOF": ("🔵", "search/lookup ran but no content-specific chain was reached; keep rotating the corpus"),
    "CHAIN REACHED": ("🟣", "content/detail/episode/player chain was reached, but no terminal media is verified yet"),
    "HARNESS MISMATCH": ("🟧", "CI/Node was challenged but an ordinary browser session reached content; adapt the harness/client transport before touching provider code"),
    "CLIENT TRANSPORT GAP": ("🟧", "browser reachability is reproduced on GitHub and residential egress while native-like/direct transports fail; provider JS is not the causal owner and Core/client transport adaptation is required"),
    "HARNESS/ENV BLOCKED": ("🟫", "the GitHub CI/browser environment is challenged; native TV/mobile compatibility is unresolved and provider breakage is not established"),
    "PROVIDER NETWORK BLOCKED": ("🟤", "last meaningful provider/upstream request failed (HTTP/DNS/TLS/timeout); JS break is not established"),
    "PROVIDER JS BROKEN": ("🟠", "technical/provider implementation failure; repair and retest"),
    "PROVIDER JS FULLY BROKEN": ("🔴", "repeated technical failure without a retained positive proof; BRAIN LEARNING owns it"),
    "REGRESSION PROVIDER JS": ("🟣", "provider/lane was historically positive but current JS/runtime structure regressed"),
    "REGRESSION PROVIDER": ("🔴", "provider was historically positive but current upstream/network no longer answers successfully"),
    "DISABLED": ("⚫", "provider is intentionally lifecycle-disabled and excluded from automatic Retest/Repair"),
}

NO_PROOF_STAGES = {
    "provider_network_zero_result",
}
JS_BROKEN_STAGES = {
    "gate_runtime_plan_missing",
    "gate_source_family_unknown",
    "provider_zero_before_provider_network",
    "provider_runtime_hook_exception",
    "source_plan_core_metadata_leak",
    "runtime_error",
}
HARNESS_INFRA_STAGES = {
    "audit_error",
    "invalid_probe_output",
    "missing_tmdb_credential",
}
WAF_STAGES = {
    "provider_waf_challenge",
}
NETWORK_BROKEN_STAGES = {
    "provider_network_http_error",
    "provider_network_exception",
    "timeout",
}
PROOF_REFRESH_STAGES = {"provider_returned_streams"}

HEALTHY_STATES = {"FULL OK", "PARTIAL OK"}
NON_ACTIONABLE_STATES = {"DISABLED", "PROOF REFRESH REQUIRED"}
ENVIRONMENT_ONLY_STATES = {"HARNESS MISMATCH", "CLIENT TRANSPORT GAP", "HARNESS/ENV BLOCKED", "PROVIDER WAF/ANTIBOT"}

# These fields belong to one concrete WAF/residential overlay run. They must
# never be inherited by the next canonical census merely because a provider row
# was carried from the previous ledger.
TRANSPORT_OVERLAY_ROW_FIELDS = {
    "networkDifferentialClass",
    "networkDifferentialEvidence",
    "residentialProviderReplayClass",
    "residentialProviderReplayEvidence",
    "residentialProviderReplayPromoted",
    "residentialProviderReplayReclassified",
}


def is_symptomatic_status(status: str) -> bool:
    value = str(status or "")
    return value not in HEALTHY_STATES and value not in NON_ACTIONABLE_STATES


def is_repair_eligible_status(status: str) -> bool:
    value = str(status or "")
    return is_symptomatic_status(value) and value not in ENVIRONMENT_ONLY_STATES


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(path)
    return value


def lane_ok(row: dict[str, Any]) -> bool:
    # One readable playable stream is FULL OK. Positive identity verification is
    # no longer required for a lane to count; contradictions still fail closed.
    if int(row.get("contradictions") or 0) > 0:
        return False
    status = str(row.get("status") or "")
    return (
        status in {"playable_verified", "playable_unverified"}
        or int(row.get("playable") or 0) > 0
        or int(row.get("verified") or 0) > 0
    )



def observed_media_lanes(
    verdicts: object, declared: object, verified: object = None,
) -> tuple[list[str], list[str]]:
    """Extract explicit last-observed media and identity-pending lane signals.

    A media-positive lane is a *diagnostic*, never native decoder or newly
    repaired authority. Preserve positive lanes of a mixed-failure provider.
    Fail closed on ambiguous legacy verdict strings and undeclared lanes.
    """
    allowed = {
        str(lane).strip().casefold()
        for lane in (declared if isinstance(declared, list) else [])
        if str(lane).strip().casefold() in {"movie", "tv", "anime"}
    }
    trusted = {
        str(lane).strip().casefold()
        for lane in (verified if isinstance(verified, list) else [])
        if str(lane).strip().casefold() in allowed
    }
    positive = set(trusted)
    pending = set()
    for item in verdicts if isinstance(verdicts, list) else []:
        if not isinstance(item, str) or "=" not in item:
            continue
        lane, _, raw = item.partition("=")
        lane = lane.strip().casefold()
        state = raw.strip().split("/", 1)[0].strip().casefold()
        if lane not in allowed:
            continue
        if state in {"ok", "playable_verified", "playable_unverified"}:
            positive.add(lane)
            if state == "playable_unverified" and lane not in trusted:
                pending.add(lane)
    return sorted(positive), sorted(pending)


def media_response_tier(row: dict[str, Any]) -> str:
    """Last-observed media response tier, independent of Repair diagnosis.

    PARTIAL OK here means an explicitly returned playable-looking media response
    on >=1 declared lane; identity and native decoding can still be unverified.
    It is NOT the strict Repair status, a publication gate or current-SHA proof.
    """
    if str(row.get("status") or "") == "DISABLED" or _lifecycle_disabled(row):
        return "DISABLED"
    positive = row.get("mediaPositiveLanes")
    if not isinstance(positive, list):
        positive, _ = observed_media_lanes(
            row.get("latestLaneVerdicts"), row.get("declaredLanes"),
            row.get("currentVerifiedLanes"),
        )
    if not positive:
        return "NO MEDIA OBSERVED"
    declared = {str(x).strip().casefold() for x in row.get("declaredLanes") or []}
    verified = {str(x).strip().casefold() for x in row.get("currentVerifiedLanes") or []}
    # One readable media lane is enough: the provider is FULL OK.
    return "FULL OK"



def enabled_manifest_provider_ids(root: Path | None = None) -> set[str]:
    """The four deployed projections, not non-DISABLED Census rows, own activation."""
    if root is None:
        root = Path(__file__).resolve().parents[1]
    result: set[str] = set()
    for relative in (
        "manifest.json", "vf/manifest.json",
        "no-anime/manifest.json", "vf-no-anime/manifest.json",
    ):
        path = root / relative
        payload = load(path)
        entries = payload.get("scrapers")
        if not isinstance(entries, list):
            raise ValueError(f"{relative}: missing production scrapers")
        ids: set[str] = set()
        for row in entries:
            if not isinstance(row, dict):
                raise ValueError(f"{relative}: invalid provider entry")
            provider = str(row.get("id") or "").strip().casefold().replace("_", "-")
            if not provider or provider in ids:
                raise ValueError(f"{relative}: ambiguous provider identity")
            ids.add(provider)
            if row.get("enabled") is True:
                result.add(provider)
    if not result:
        raise ValueError("all four production manifests have zero enabled providers")
    return result


def media_evidence_summary(rows: list[dict[str, Any]], enabled_provider_ids: set[str] | None = None) -> dict[str, Any]:
    """Report transport-positive identity debt separately from Repair.

    Carried evidence remains last-observed, never current-SHA native proof.
    A positive movie lane stays visible when another lane failed (Nakios).
    """
    non_disabled = [row for row in rows
                    if not _lifecycle_disabled(row)
                    and str(row.get("status") or "") != "DISABLED"]
    census_positive = sorted(row["provider"] for row in non_disabled if row.get("mediaPositiveLanes"))
    census_pending = sorted(row["provider"] for row in non_disabled if row.get("identityPendingLanes"))
    allowed = (
        {str(x).strip().casefold() for x in enabled_provider_ids}
        if enabled_provider_ids is not None else
        {row["provider"] for row in non_disabled}
    )
    active = [row for row in non_disabled if row["provider"] in allowed]
    positive = sorted(row["provider"] for row in active if row.get("mediaPositiveLanes"))
    fresh = sorted(row["provider"] for row in active
                   if row.get("mediaLatestPositiveLanes") and row.get("testedThisRun") is True)
    historical_only = sorted(set(positive) - set(fresh))
    pending = sorted(row["provider"] for row in active if row.get("identityPendingLanes"))
    full = sorted(row["provider"] for row in active if media_response_tier(row) == "FULL OK")
    partial = sorted(row["provider"] for row in active if media_response_tier(row) == "PARTIAL OK")
    return {
        "scope": ("last-observed-production-manifest-active-provider-lanes"
                  if enabled_provider_ids is not None
                  else "last-observed-non-disabled-census-provider-lanes"),
        "productionManifestFiltered": enabled_provider_ids is not None,
        "mediaPositiveProviders": positive,
        "mediaPositiveFreshProviders": fresh,
        "mediaIdentityPendingQueue": pending,
        "mediaPositiveCount": len(positive),
        "mediaPositiveFreshCount": len(fresh),
        "mediaLatestSourcePositiveProviders": fresh,
        "mediaLatestSourcePositiveCount": len(fresh),
        "mediaHistoricalOnlyPositiveProviders": historical_only,
        "mediaHistoricalOnlyPositiveCount": len(historical_only),
        "mediaResponseFullOkProviders": full,
        "mediaResponseFullOkCount": len(full),
        "mediaResponsePartialOkProviders": partial,
        "mediaResponsePartialOkCount": len(partial),
        "mediaResponseFreshCount": len(fresh),
        "mediaResponseCarriedCount": len(positive) - len(fresh),
        "mediaIdentityPendingCount": len(pending),
        "manifestEnabledFullOkProviders": full,
        "manifestEnabledFullOkCount": len(full),
        "censusNonDisabledMediaPositiveProviders": census_positive,
        "censusNonDisabledIdentityPendingProviders": census_pending,
        "censusNonDisabledMediaPositiveCount": len(census_positive),
        "censusNonDisabledIdentityPendingCount": len(census_pending),
        "nativeDecodedCount": None,
        "nativeDecodedAuthority": False,
        "repairAuthority": False,
    }


def _lane_history(history: dict[str, Any], provider: str, lane: str) -> dict[str, Any]:
    providers = history.get("providers") if isinstance(history.get("providers"), dict) else {}
    row = providers.get(provider) if isinstance(providers.get(provider), dict) else {}
    lanes = row.get("lanes") if isinstance(row.get("lanes"), dict) else {}
    value = lanes.get(lane) if isinstance(lanes.get(lane), dict) else {}
    return value


def historical_proofs(history: dict[str, Any], provider: str, lane: str) -> list[dict[str, Any]]:
    row = _lane_history(history, provider, lane)
    values = row.get("proofs") if isinstance(row.get("proofs"), list) else []
    return [value for value in values if isinstance(value, dict) and isinstance(value.get("fixture"), dict)]


def historical_lane_positive(history: dict[str, Any], provider: str, lane: str) -> bool:
    state = _lane_history(history, provider, lane)
    return bool(state.get("historicalPositive")) or bool(historical_proofs(history, provider, lane))


def historical_positive(history: dict[str, Any], provider: str) -> bool:
    providers = history.get("providers") if isinstance(history.get("providers"), dict) else {}
    row = providers.get(provider) if isinstance(providers.get(provider), dict) else {}
    lanes = row.get("lanes") if isinstance(row.get("lanes"), dict) else {}
    return any(historical_lane_positive(history, provider, lane) for lane in lanes)


def candidate_proofs(candidate_evidence: dict[str, Any], provider: str) -> list[dict[str, str]]:
    ci = candidate_evidence.get("ciEvidence") if isinstance(candidate_evidence.get("ciEvidence"), dict) else {}
    out: list[dict[str, str]] = []
    wanted = provider.strip().casefold()
    for key, row in ci.items():
        if (
            not isinstance(row, dict)
            or str(row.get("scope") or "") not in {"reconstruction-candidate", "repair-candidate"}
        ):
            continue
        verified = {str(v or "").strip().casefold() for v in (row.get("verifiedProviders") or []) if str(v or "").strip()}
        if wanted in verified:
            out.append({"key": str(key), "runId": str(row.get("runId") or ""), "note": str(row.get("note") or "")})
    return out

def merge_candidate_evidence(*values: dict[str, Any]) -> dict[str, Any]:
    merged: dict[str, Any] = {"ciEvidence": {}}
    target = merged["ciEvidence"]
    for value in values:
        if not isinstance(value, dict):
            continue
        rows = value.get("ciEvidence") if isinstance(value.get("ciEvidence"), dict) else {}
        for key, row in rows.items():
            if isinstance(row, dict):
                target[str(key)] = row
    return merged


def _waf_rows(waf_browser_evidence: dict[str, Any], provider: str) -> list[dict[str, Any]]:
    wanted = str(provider or "").strip().casefold()
    return [
        row for row in waf_browser_evidence.get("rows") or []
        if isinstance(row, dict)
        and str(row.get("provider") or "").strip().casefold() == wanted
    ]


def harness_transport_diagnostic(
    waf_browser_evidence: dict[str, Any],
    provider: str,
) -> dict[str, Any]:
    """Summarize transport evidence without promoting it to playback proof.

    Residential exit-node evidence is intentionally identity-free: the report
    carries only bounded transport outcomes, never the private node name,
    Tailscale address or residential public IP.
    """
    rows = _waf_rows(waf_browser_evidence, provider)
    if not rows:
        return {
            "classification": "no-transport-evidence",
            "lanes": [],
            "evidence": [],
        }

    evidence: list[str] = []
    native_reached = False
    browser_only = False
    native_inconclusive = False
    all_challenged = True

    github_browser_reached = False
    residential_attempted = False
    residential_native_reached = False
    residential_browser_reached = False
    residential_inconclusive = False
    residential_all_challenged = True

    for row in rows:
        lane = str(row.get("lane") or "unknown").strip().casefold() or "unknown"
        okhttp = row.get("okHttpJvmProfile") if isinstance(row.get("okHttpJvmProfile"), dict) else {}
        desktop_okhttp = row.get("desktopOkHttpJvmProfile") if isinstance(row.get("desktopOkHttpJvmProfile"), dict) else {}
        okhttp_outcome = str(okhttp.get("outcome") or "")
        desktop_okhttp_outcome = str(desktop_okhttp.get("outcome") or "")
        matrix = row.get("clientProfileMatrix") if isinstance(row.get("clientProfileMatrix"), list) else []
        tv_browser = next(
            (
                item for item in matrix
                if isinstance(item, dict)
                and str(item.get("profile") or "") == "nuvio-tv-ua-browser"
            ),
            {},
        )
        tv_browser_outcome = str(tv_browser.get("outcome") or "")
        default_outcome = str(row.get("outcome") or "")
        direct = row.get("directHttpProfile") if isinstance(row.get("directHttpProfile"), dict) else {}
        direct_outcome = str(direct.get("outcome") or "")

        if "okhttp_jvm_content_reached" in {okhttp_outcome, desktop_okhttp_outcome}:
            native_reached = True
            all_challenged = False
        elif "okhttp_jvm_inconclusive" in {okhttp_outcome, desktop_okhttp_outcome}:
            native_inconclusive = True
            all_challenged = False

        if default_outcome == "browser_content_reached" or tv_browser_outcome == "browser_content_reached":
            github_browser_reached = True
            all_challenged = False
            if "okhttp_jvm_content_reached" not in {okhttp_outcome, desktop_okhttp_outcome}:
                browser_only = True

        if direct_outcome == "direct_http_content_reached":
            all_challenged = False

        residential = (
            row.get("residentialExitNodeProfile")
            if isinstance(row.get("residentialExitNodeProfile"), dict)
            else {}
        )
        residential_parts = ""
        if residential:
            residential_attempted = True
            residential_matrix = (
                residential.get("clientProfileMatrix")
                if isinstance(residential.get("clientProfileMatrix"), list)
                else []
            )
            residential_tv = next(
                (
                    item for item in residential_matrix
                    if isinstance(item, dict)
                    and str(item.get("profile") or "") == "nuvio-tv-ua-browser"
                ),
                {},
            )
            residential_tv_outcome = str(residential_tv.get("outcome") or "")
            residential_default = str(residential.get("outcome") or "")
            residential_okhttp = (
                residential.get("okHttpJvmProfile")
                if isinstance(residential.get("okHttpJvmProfile"), dict)
                else {}
            )
            residential_okhttp_outcome = str(residential_okhttp.get("outcome") or "")
            residential_desktop_okhttp = (
                residential.get("desktopOkHttpJvmProfile")
                if isinstance(residential.get("desktopOkHttpJvmProfile"), dict)
                else {}
            )
            residential_desktop_okhttp_outcome = str(residential_desktop_okhttp.get("outcome") or "")
            residential_direct = (
                residential.get("directHttpProfile")
                if isinstance(residential.get("directHttpProfile"), dict)
                else {}
            )
            residential_direct_outcome = str(residential_direct.get("outcome") or "")

            if "okhttp_jvm_content_reached" in {residential_okhttp_outcome, residential_desktop_okhttp_outcome}:
                residential_native_reached = True
                residential_all_challenged = False
            if (
                residential_default == "browser_content_reached"
                or residential_tv_outcome == "browser_content_reached"
                or residential_direct_outcome == "direct_http_content_reached"
            ):
                residential_browser_reached = True
                residential_all_challenged = False
            residential_outcomes = {
                residential_default,
                residential_tv_outcome,
                residential_okhttp_outcome,
                residential_desktop_okhttp_outcome,
                residential_direct_outcome,
            }
            if any(
                value.endswith("_inconclusive")
                or value.endswith("_timeout")
                or value.endswith("_error")
                or value.endswith("_unavailable")
                for value in residential_outcomes
                if value
            ):
                residential_inconclusive = True
                residential_all_challenged = False

            residential_parts = (
                f", residential-browser={residential_default or 'unknown'}, "
                f"residential-tv-browser={residential_tv_outcome or 'unknown'}, "
                f"residential-okhttp={residential_okhttp_outcome or 'unknown'}, "
                f"residential-desktop-okhttp={residential_desktop_okhttp_outcome or 'unknown'}, "
                f"residential-direct={residential_direct_outcome or 'unknown'}"
            )

        evidence.append(
            f"{lane}: browser={default_outcome or 'unknown'}, "
            f"tv-browser={tv_browser_outcome or 'unknown'}, "
            f"okhttp={okhttp_outcome or 'unknown'}, "
            f"desktop-okhttp={desktop_okhttp_outcome or 'unknown'}, "
            f"direct={direct_outcome or 'unknown'}"
            f"{residential_parts}"
        )

    # Residential labels are DIFFERENTIAL labels, not a second way of
    # describing reachability already proved on the GitHub runner.
    if residential_native_reached and not native_reached:
        classification = "residential-exit-native-reachable"
    elif residential_browser_reached and not github_browser_reached and not native_reached:
        classification = "residential-exit-browser-reachable"
    elif native_reached:
        classification = "native-policy-reachable"
    elif github_browser_reached or browser_only:
        classification = "browser-profile-only"
    elif native_inconclusive:
        classification = "native-policy-inconclusive"
    elif residential_attempted and residential_all_challenged:
        classification = "residential-exit-all-challenged"
    elif residential_attempted and residential_inconclusive:
        classification = "residential-exit-inconclusive"
    elif all_challenged:
        classification = "github-all-transports-challenged"
    else:
        classification = "transport-mixed-unresolved"

    return {
        "classification": classification,
        "lanes": sorted({
            str(row.get("lane") or "").strip().casefold()
            for row in rows
            if str(row.get("lane") or "").strip()
        }),
        "evidence": evidence,
    }


def browser_harness_status(waf_browser_evidence: dict[str, Any], provider: str) -> str:
    """Classify CI/browser evidence without blaming provider code."""
    diagnostic = harness_transport_diagnostic(waf_browser_evidence, provider)
    if diagnostic["classification"] in {
        "residential-exit-native-reachable",
        "residential-exit-browser-reachable",
        "native-policy-reachable",
        "browser-profile-only",
        "native-policy-inconclusive",
        "transport-mixed-unresolved",
    }:
        return "HARNESS MISMATCH"
    return "HARNESS/ENV BLOCKED"


def _harness_action(status: str, transport_class: str) -> str:
    if status not in ENVIRONMENT_ONLY_STATES:
        return _action(status)
    return {
        "residential-exit-native-reachable": (
            "GitHub-hosted IP/environment differential confirmed by private residential exit; "
            "keep provider JS unchanged and reproduce with native transport/playback before any code blame"
        ),
        "residential-exit-browser-reachable": (
            "private residential exit improves reachability but native-like transport is not yet proven; "
            "treat as harness/client differential, not provider-code failure"
        ),
        "native-policy-reachable": (
            "replay provider-owned route with NuvioTV-like/native transport; "
            "do not mutate provider JS unless route/playback still fails causally"
        ),
        "browser-profile-only": (
            "compare browser/JS challenge resolution with native fetch/TLS/IP; "
            "provider JS mutation is not justified by CI challenge"
        ),
        "browser-profile-only-both-networks": (
            "browser succeeds on both GitHub and residential egress while direct/OkHttp fail; "
            "route to Core/client transport adaptation and LLM architecture diagnosis, never provider mutation"
        ),
        "native-policy-inconclusive": (
            "probe provider-owned search/detail route with representative native transport; "
            "current HTTP 200 is not playback proof"
        ),
        "residential-exit-all-challenged": (
            "private residential exit is also challenged; GitHub IP reputation alone does not explain the block"
        ),
        "residential-exit-inconclusive": (
            "private residential exit probe was inconclusive; keep provider code untouched until transport evidence is decisive"
        ),
        "github-all-transports-challenged": (
            "require real native-device/IP transport evidence before blaming provider code"
        ),
        "transport-mixed-unresolved": (
            "resolve harness/client transport differential before provider repair"
        ),
    }.get(transport_class, _action(status))


def route_proof(provider_overrides: dict[str, Any], provider: str) -> dict[str, Any] | None:
    patches = provider_overrides.get("provider_patches") if isinstance(provider_overrides.get("provider_patches"), dict) else {}
    patch = patches.get(provider) if isinstance(patches.get(provider), dict) else {}
    gate = patch.get("live_route_gate") if isinstance(patch.get("live_route_gate"), dict) else {}
    if str(gate.get("completion_state") or "") != "declared-types-qualified":
        return None
    required = [str(v or "").strip().casefold() for v in gate.get("required_types") or [] if str(v or "").strip()]
    validated = [str(v or "").strip().casefold() for v in gate.get("validated_types") or [] if str(v or "").strip()]
    missing = [str(v or "").strip().casefold() for v in gate.get("missing_types") or [] if str(v or "").strip()]
    live_routes = int(gate.get("live_validated_route_count") or 0)
    if not required or missing or not set(required).issubset(set(validated)) or live_routes <= 0:
        return None
    return {
        "requiredTypes": required,
        "validatedTypes": validated,
        "liveValidatedRouteCount": live_routes,
        "providerRequestCount": int(gate.get("provider_request_count") or 0),
    }

def _fixture_key(fixture: dict[str, Any]) -> tuple[str, str, str, int, int]:
    def integer(value: object) -> int:
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0
    return (
        str(fixture.get("slug") or ""),
        str(fixture.get("tmdbId") or ""),
        str(fixture.get("mediaType") or fixture.get("category") or ""),
        integer(fixture.get("season")),
        integer(fixture.get("episode")),
    )


def _historical_proof_replayed(history: dict[str, Any], provider: str, row: dict[str, Any]) -> bool:
    lane = str(row.get("semantic_type") or "")
    proof_keys = {
        _fixture_key(proof.get("fixture") or {})
        for proof in historical_proofs(history, provider, lane)
    }
    if not proof_keys:
        return False
    for sample in row.get("samples") or []:
        if not isinstance(sample, dict):
            continue
        fixture = sample.get("fixture") if isinstance(sample.get("fixture"), dict) else {}
        if _fixture_key(fixture) in proof_keys:
            return True
    return False


def _technical_run_count(history: dict[str, Any], provider: str, rows: list[dict[str, Any]]) -> int:
    values = []
    for row in rows:
        lane = str(row.get("semantic_type") or "")
        state = _lane_history(history, provider, lane)
        values.append(int(state.get("consecutiveTechnicalRuns") or 0))
    return max(values or [0])


def provider_state(
    provider: str,
    rows: list[dict[str, Any]],
    history: dict[str, Any],
    candidate_evidence: dict[str, Any] | None = None,
    provider_overrides: dict[str, Any] | None = None,
    waf_browser_evidence: dict[str, Any] | None = None,
) -> str:
    if not rows:
        return "PROVIDER JS BROKEN"

    good = sum(1 for row in rows if lane_ok(row))
    # One readable playable lane is FULL OK. Missing other declared lanes no
    # longer block the provider from being validated.
    if good:
        return "FULL OK"

    stages = {
        str(row.get("debug_stage") or row.get("status") or "unknown")
        for row in rows
    }
    has_history = historical_positive(history, provider)
    has_candidate = bool(candidate_proofs(candidate_evidence or {}, provider))
    retained_route = route_proof(provider_overrides or {}, provider)
    repeated = _technical_run_count(history, provider, rows) >= 3
    if has_candidate:
        return "CANDIDATE OK"

    # Raw/playable-looking streams on every current lane are not evidence of a
    # broken provider implementation. Until strict decoder/native proof is
    # current they remain non-FULL, but Repair must not rewrite those bytes.
    if stages and stages.issubset(PROOF_REFRESH_STAGES):
        return "PROOF REFRESH REQUIRED"

    # A clean HTTP/runtime success with zero streams is a catalogue miss, not a
    # broken provider when we have never proved a matching work. If a retained
    # winning fixture was replayed and also stopped matching, that is the exact
    # regression-provider condition the ledger exists to expose.
    if stages and stages.issubset(NO_PROOF_STAGES):
        if has_history and any(_historical_proof_replayed(history, provider, row) for row in rows):
            return "REGRESSION PROVIDER"
        if any(str(row.get("debug_progress_stage") or "") == "chain_reached" for row in rows):
            return "CHAIN REACHED"
        if retained_route:
            return "ROUTE PROVEN"
        return "NO PROOF"

    # Probe/audit infrastructure failures are not provider-code evidence. A
    # globally broken bridge must never manufacture provider Repair debt.
    if stages and stages.issubset(HARNESS_INFRA_STAGES):
        return "HARNESS/ENV BLOCKED"

    if stages & JS_BROKEN_STAGES:
        if has_history:
            return "REGRESSION PROVIDER JS"
        return "PROVIDER JS FULLY BROKEN" if repeated else "PROVIDER JS BROKEN"

    if stages & WAF_STAGES:
        # Transport/WAF evidence is weaker than already-retained provider proof.
        # A challenge may block today's CI path, but it cannot erase a qualified
        # provider route, a content-specific chain, or durable historical positive
        # knowledge. Keep such cases in the ordinary Brain queue.
        if any(str(row.get("debug_progress_stage") or "") == "chain_reached" for row in rows):
            return "CHAIN REACHED"
        if retained_route:
            return "ROUTE PROVEN"
        if has_history:
            if any(_historical_proof_replayed(history, provider, row) for row in rows):
                return "REGRESSION PROVIDER"
            return "NO PROOF"
        return browser_harness_status(waf_browser_evidence or {}, provider)

    if stages & NETWORK_BROKEN_STAGES:
        if has_history:
            return "REGRESSION PROVIDER"
        # A transport failure is weaker than already-qualified provider evidence.
        # Do not regress a provider with a current content-chain or retained live
        # route back to NETWORK BLOCKED merely because one probe hit HTTP/DNS/TLS
        # or timeout. NETWORK BLOCKED is reserved for providers with no stronger
        # current/retained provider-side proof.
        if any(str(row.get("debug_progress_stage") or "") == "chain_reached" for row in rows):
            return "CHAIN REACHED"
        if retained_route:
            return "ROUTE PROVEN"
        return "PROVIDER NETWORK BLOCKED"

    # Wrong content, unplayable output and other post-runtime failures are
    # implementation failures unless an older retained proof makes them a JS
    # regression.
    return "REGRESSION PROVIDER JS" if has_history else (
        "PROVIDER JS FULLY BROKEN" if repeated else "PROVIDER JS BROKEN"
    )


def dominant_issue(rows: list[dict[str, Any]]) -> str:
    failed = [row for row in rows if not lane_ok(row)]
    if not failed:
        return "none"
    counts = Counter(str(row.get("debug_stage") or row.get("status") or "unknown") for row in failed)
    return ", ".join(
        stage if count == 1 else f"{stage}×{count}"
        for stage, count in counts.most_common(3)
    )


def _history_label(history: dict[str, Any], provider: str, lane: str) -> str:
    proofs = historical_proofs(history, provider, lane)
    if not proofs:
        return "—"
    labels = []
    for proof in proofs[:2]:
        fixture = proof.get("fixture") or {}
        title = str(fixture.get("title") or fixture.get("label") or fixture.get("slug") or "").strip()
        if title and title not in labels:
            labels.append(title)
    return " / ".join(labels) or "retained proof"


def _search_progress(history: dict[str, Any], provider: str, row: dict[str, Any]) -> str:
    lane = str(row.get("semantic_type") or "")
    state = _lane_history(history, provider, lane)
    misses = state.get("misses") if isinstance(state.get("misses"), list) else []
    chain_hits = state.get("chainHits") if isinstance(state.get("chainHits"), list) else []
    this_run = int(row.get("sample_count") or 1)
    total_misses = len(misses)
    suffix = f" / {len(chain_hits)} retained chain hit" + ("s" if len(chain_hits) != 1 else "") if chain_hits else ""
    return f"{lane}: {this_run} works tested / {total_misses} retained misses{suffix}"


def _authority_row(authority_status: dict[str, Any], provider: str) -> dict[str, Any]:
    wanted = str(provider or "").strip().casefold()
    for row in authority_status.get("providers") or []:
        if (
            isinstance(row, dict)
            and str(row.get("provider") or "").strip().casefold() == wanted
        ):
            return row
    return {}


def _authority_fields(authority_status: dict[str, Any], provider: str) -> dict[str, Any]:
    row = _authority_row(authority_status, provider)
    if not row:
        # Renderer unit tests and historical local invocations may not carry an
        # authority artifact. Missing authority is "unknown", not an implicit
        # production block; main/Repair always provides the persisted arbiter.
        return {
            "authorityRepairEligible": True,
            "authorityAction": "UNCLASSIFIED",
            "authorityClass": "unclassified",
            "authorityConfidence": "unknown",
            "authorityReasons": [],
            "authorityKnown": False,
        }
    return {
        "authorityRepairEligible": row.get("repairEligible") is True,
        "authorityAction": str(row.get("action") or "UNCLASSIFIED"),
        "authorityClass": str(row.get("authorityClass") or "unknown"),
        "authorityConfidence": str(row.get("confidence") or "unknown"),
        "authorityReasons": [
            str(value) for value in row.get("reasons") or [] if str(value).strip()
        ],
        "authorityKnown": True,
    }


LIFECYCLE_DISABLED_ACTIONS = {
    "KEEP_DISABLED",
    "DISABLE_MANUAL_POLICY",
    "DISABLE_SOURCE_REMOVED",
    "DISABLE_AUTHORITY_EXHAUSTED",
}


def _lifecycle_disabled(authority: dict[str, Any]) -> bool:
    return (
        str(authority.get("authorityAction") or "") in LIFECYCLE_DISABLED_ACTIONS
        or str(authority.get("authorityClass") or "") in {
            "disabled", "manual-off", "source-removed", "stale-direct"
        }
    )


def _authority_action(status: str, transport_class: str, authority: dict[str, Any]) -> str:
    if authority.get("authorityRepairEligible") is not False:
        return _harness_action(status, transport_class)
    action = str(authority.get("authorityAction") or "")
    if action == "ONBOARDING_PENDING":
        return (
            "onboarding candidate is non-active/non-repairable; run only the explicit "
            "pending current-byte census and activate only after fresh FULL OK proof"
        )
    if action.startswith("REDISCOVER"):
        return (
            "Domain/authority rediscovery required before Repair; search remains "
            "supplementary evidence only and cannot authorize provider mutation"
        )
    if action in LIFECYCLE_DISABLED_ACTIONS:
        return (
            "provider lifecycle/authority blocks Repair; keep disabled until a "
            "new authoritative provider address/backend is qualified"
        )
    return "provider authority blocks Repair; resolve address/backend authority first"


def _ok_lanes_from_verdicts(verdicts: list[str]) -> set[str]:
    output: set[str] = set()
    for verdict in verdicts:
        text = str(verdict or "")
        if "=" not in text:
            continue
        lane, value = text.split("=", 1)
        if value.strip().upper().startswith("OK"):
            output.add(lane.strip().casefold())
    return output


def _carried_non_green_status(carried: dict[str, Any], provider: str, waf_browser_evidence: dict[str, Any]) -> str:
    issue = str(carried.get("dominantIssue") or "").casefold()
    candidate = bool(carried.get("candidateProof"))
    route = bool(carried.get("routeProof"))
    depth = {str(value or "").casefold() for value in carried.get("evidenceDepth") or []}
    historical = bool(carried.get("historicalProof"))

    if "provider_waf_challenge" in issue:
        if candidate:
            return "CANDIDATE OK"
        if any("chain_reached" in value for value in depth):
            return "CHAIN REACHED"
        if route:
            return "ROUTE PROVEN"
        if historical:
            return "NO PROOF"
        return browser_harness_status(waf_browser_evidence, provider)
    if any(value in issue for value in ("provider_network_http_error", "provider_network_exception", "timeout")):
        if historical:
            return "REGRESSION PROVIDER"
        if candidate:
            return "CANDIDATE OK"
        if any("chain_reached" in value for value in depth):
            return "CHAIN REACHED"
        if route:
            return "ROUTE PROVEN"
        return "PROVIDER NETWORK BLOCKED"
    if "provider_network_zero_result" in issue:
        if candidate:
            return "CANDIDATE OK"
        if any("chain_reached" in value for value in depth):
            return "CHAIN REACHED"
        if route:
            return "ROUTE PROVEN"
        return "NO PROOF"
    if "provider_returned_streams" in issue and not any(
        value in issue for value in (
            "provider_returned_wrong_content", "provider_network_http_error",
            "provider_network_exception", "timeout",
        )
    ):
        return "PROOF REFRESH REQUIRED"
    if any(value in issue for value in HARNESS_INFRA_STAGES):
        return "HARNESS/ENV BLOCKED"
    if any(value in issue for value in JS_BROKEN_STAGES):
        return "REGRESSION PROVIDER JS" if historical else "PROVIDER JS BROKEN"
    return "REGRESSION PROVIDER JS" if historical else "PROVIDER JS BROKEN"


def _reconcile_carried_green(
    carried: dict[str, Any],
    provider: str,
    waf_browser_evidence: dict[str, Any],
) -> dict[str, Any]:
    status = str(carried.get("status") or "")
    if status not in HEALTHY_STATES:
        return carried
    declared = {
        str(value or "").strip().casefold()
        for value in carried.get("declaredLanes") or []
        if str(value or "").strip()
    }
    verdicts = [str(value) for value in carried.get("latestLaneVerdicts") or []]
    if not verdicts:
        return carried
    ok_lanes = _ok_lanes_from_verdicts(verdicts)
    verified = [
        str(value or "").strip().casefold()
        for value in carried.get("currentVerifiedLanes") or []
        if str(value or "").strip().casefold() in ok_lanes
    ]
    carried["currentVerifiedLanes"] = verified

    if verified:
        carried["status"] = "FULL OK"
    else:
        carried["status"] = _carried_non_green_status(carried, provider, waf_browser_evidence)
        carried["reconciledFromCarriedGreen"] = True
        carried["consistencyNote"] = "carried green contradicted by its latest lane verdict"
    carried["color"] = STATUS_META[str(carried["status"])][0]
    return carried


def _action(status: str) -> str:
    return {
        "FULL OK": "protect + replay retained proof",
        "PARTIAL OK": "protect green lanes; BRAIN checks missing lanes",
        "CANDIDATE OK": "replay candidate proof against current bytes; publish only after current verified media",
        "PROOF REFRESH REQUIRED": "refresh independent source identity and native decoded playback separately; media already observed, do not mutate provider bytes",
        "ROUTE PROVEN": "replay qualified route fixtures and finish terminal extraction/validation",
        "NO PROOF": "continue corpus proof search; BRAIN checks",
        "CHAIN REACHED": "finish terminal extractor/validation; do not promote before verified media",
        "HARNESS MISMATCH": "replay with representative TV/mobile transport; align harness headers/session/fetch stack before provider repair",
        "HARNESS/ENV BLOCKED": "compare GitHub Node/Chromium with native TV/mobile transport; provider JS mutation is not justified by CI challenge alone",
        "PROVIDER WAF/ANTIBOT": "legacy status: migrate to harness/environment classification",
        "PROVIDER NETWORK BLOCKED": "verify domain/upstream transport; repair JS only with implementation evidence",
        "PROVIDER JS BROKEN": "repair + retest; BRAIN checks",
        "PROVIDER JS FULLY BROKEN": "BRAIN LEARNING slot",
        "REGRESSION PROVIDER JS": "A/B against retained proof; restore JS/runtime",
        "REGRESSION PROVIDER": "re-run retained proof + verify upstream/provider state",
        "DISABLED": "lifecycle disabled; exclude from automatic Retest/Repair until authority re-enables it",
    }.get(status, "BRAIN checks")


def build_status_rows(
    report: dict[str, Any],
    history: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    candidate_evidence: dict[str, Any] | None = None,
    provider_overrides: dict[str, Any] | None = None,
    waf_browser_evidence: dict[str, Any] | None = None,
    authority_status: dict[str, Any] | None = None,
    current_catalogue_ids: set[str] | None = None,
    media_history: dict[str, Any] | None = None,
    observation_run_id: str = "",
    observation_sha: str = "",
    blocker_evidence: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    history = history or {}
    baseline = baseline or {}
    candidate_evidence = candidate_evidence or {}
    provider_overrides = provider_overrides or {}
    waf_browser_evidence = waf_browser_evidence or {}
    authority_status = authority_status or {}
    media_seeds = (media_history or {}).get("providers")
    media_seeds = media_seeds if isinstance(media_seeds, dict) else {}
    baseline_rows = {
        str(x.get("provider") or "").strip().casefold(): x
        for x in baseline.get("providers") or []
        if isinstance(x, dict) and x.get("provider")
    }
    by: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in report.get("rows") or []:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("provider_id") or "").strip().casefold()
        if provider:
            by[provider].append(row)

    expected = int(report.get("provider_count") or len(by))
    if len(by) != expected:
        raise ValueError(f"census provider mismatch: expected={expected} actual={len(by)}")

    out = []
    for provider, rows in by.items():
        ordered = sorted(rows, key=lambda row: str(row.get("semantic_type") or ""))
        status = provider_state(
            provider,
            ordered,
            history,
            candidate_evidence,
            provider_overrides,
            waf_browser_evidence,
        )
        declared = [str(row.get("semantic_type") or "") for row in ordered]
        verified = [str(row.get("semantic_type") or "") for row in ordered if lane_ok(row)]
        verdicts = []
        proof_labels = []
        candidate_labels = []
        progress = []
        evidence_depth = []
        for row in ordered:
            lane = str(row.get("semantic_type") or "")
            row_status = str(row.get("status") or "unknown")
            stage = str(row.get("debug_stage") or "")
            if lane_ok(row):
                verdicts.append(f"{lane}=OK")
            else:
                verdicts.append(f"{lane}={row_status}" + (f"/{stage}" if stage and stage != row_status else ""))
            label = _history_label(history, provider, lane)
            if label != "—":
                proof_labels.append(f"{lane}: {label}")
            progress.append(_search_progress(history, provider, row))
            evidence_depth.append(f"{lane}={str(row.get('debug_progress_stage') or 'none')}")
        candidate_labels = [f"run {x['runId']}" if x.get("runId") else x.get("key", "candidate") for x in candidate_proofs(candidate_evidence, provider)]
        route = route_proof(provider_overrides, provider)
        route_labels = ([f"{route['liveValidatedRouteCount']} live routes / {', '.join(route['validatedTypes'])}"] if route else [])
        harness_diag = (
            harness_transport_diagnostic(waf_browser_evidence, provider)
            if status in ENVIRONMENT_ONLY_STATES
            else {"classification": "not-applicable", "evidence": [], "lanes": []}
        )
        authority = _authority_fields(authority_status, provider)
        # An intentionally non-executable onboarding seed cannot make a provider
        # HTTP request: gate_runtime_plan_missing is a staging/proof prerequisite,
        # not evidence that the provider's actual JavaScript is broken.
        # Never extend this exception to active providers or mixed execution
        # failures, where the normal provider/runtime diagnosis still applies.
        pending_unproven_plan = (
            authority.get("authorityAction") == "ONBOARDING_PENDING"
            and not verified
            and bool(ordered)
            and all(
                str(row.get("debug_stage") or "") == "gate_runtime_plan_missing"
                for row in ordered
            )
        )
        if pending_unproven_plan:
            status = "NO PROOF"
        underlying_status = status
        if _lifecycle_disabled(authority):
            status = "DISABLED"
        status_repair_eligible = (
            False if pending_unproven_plan else is_repair_eligible_status(status)
        )
        positive_lanes, identity_pending_lanes = observed_media_lanes(
            verdicts, declared, verified
        )
        out.append({
            "mediaPositiveLanes": positive_lanes,
            "identityPendingLanes": identity_pending_lanes,
            "mediaEvidenceFresh": bool(positive_lanes),
            "provider": provider,
            "status": status,
            "underlyingStatus": underlying_status if status == "DISABLED" else "",
            "color": STATUS_META[status][0],
            "declaredLanes": declared,
            "currentVerifiedLanes": verified,
            "historicalProof": proof_labels,
            "candidateProof": candidate_labels,
            "routeProof": route_labels,
            "latestLaneVerdicts": verdicts,
            "dominantIssue": dominant_issue(ordered),
            "searchProgress": progress,
            "evidenceDepth": evidence_depth,
            "harnessTransportClass": harness_diag["classification"],
            "harnessTransportEvidence": harness_diag["evidence"],
            **authority,
            "onboardingRuntimePlanState": (
                "missing_executable_plan" if pending_unproven_plan else ""
            ),
            "action": (
                "pending clean Provider v3 seed has no executable route/API plan; "
                "qualify provider-owned live HTTP and media identity evidence, "
                "materialize a proven runtime plan, then retest pending bytes; "
                "no activation or Brain Repair"
                if pending_unproven_plan
                else _authority_action(status, harness_diag["classification"], authority)
            ),
            "brainCheckRequired": (
                False if pending_unproven_plan else is_symptomatic_status(status)
            ),
            "statusRepairEligible": status_repair_eligible,
            "repairEligible": status_repair_eligible and authority["authorityRepairEligible"],
            "testedThisRun": True,
        })
        retain_media_observation(
            out[-1], observed_media_lanes,
            previous=baseline_rows.get(provider),
            seeded=media_seeds.get(provider),
            census_run_id=observation_run_id,
            census_sha=observation_sha,
            previous_run_id=str(baseline.get("runId") or ""),
            previous_sha=str(baseline.get("triggerSha") or ""),
        )
        apply_to_row(
            out[-1],
            waf_evidence=waf_browser_evidence,
            blocker_evidence=blocker_evidence,
        )
        out[-1]["mediaResponseTier"] = media_response_tier(out[-1])

    # Retain prior rows only for identities still in the exact current
    # runtime-visible catalogue. Earlier full sharded censuses measured 99
    # real providers but inherited 12 stale rows (incl. retired institutions)
    # from an old 111-provider baseline, fabricating FULL OK and queues.
    # A partial census may still carry live providers not in its probe batch;
    # neither a full nor a partial census may resurrect absent provider IDs.
    current = {row["provider"] for row in out}
    for previous in baseline.get("providers") or []:
        if not isinstance(previous, dict):
            continue
        provider = str(previous.get("provider") or "").strip().casefold()
        if not provider or provider in current:
            continue
        if current_catalogue_ids is not None and provider not in current_catalogue_ids:
            continue
        carried = dict(previous)
        for field in TRANSPORT_OVERLAY_ROW_FIELDS:
            carried.pop(field, None)

        # Refresh dynamic retained evidence for carried rows instead of blindly
        # preserving a stale snapshot from an older renderer.
        declared = [
            str(value or "").strip().casefold()
            for value in carried.get("declaredLanes") or []
            if str(value or "").strip()
        ]
        proof_labels = []
        for lane in declared:
            label = _history_label(history, provider, lane)
            if label != "—":
                proof_labels.append(f"{lane}: {label}")
        carried["historicalProof"] = proof_labels
        carried["candidateProof"] = [
            f"run {x['runId']}" if x.get("runId") else x.get("key", "candidate")
            for x in candidate_proofs(candidate_evidence, provider)
        ]
        route = route_proof(provider_overrides, provider)
        carried["routeProof"] = (
            [f"{route['liveValidatedRouteCount']} live routes / {', '.join(route['validatedTypes'])}"]
            if route else []
        )

        carried = _reconcile_carried_green(carried, provider, waf_browser_evidence)
        carried_positive, carried_pending = observed_media_lanes(
            carried.get("latestLaneVerdicts"), carried.get("declaredLanes"),
            carried.get("currentVerifiedLanes")
        )
        carried["mediaPositiveLanes"] = carried_positive
        carried["identityPendingLanes"] = carried_pending
        carried["mediaEvidenceFresh"] = False
        carried_status = str(carried.get("status") or "")
        if carried_status == "PROVIDER WAF/ANTIBOT" or carried_status in ENVIRONMENT_ONLY_STATES:
            migrated = browser_harness_status(waf_browser_evidence, provider)
            diag = harness_transport_diagnostic(waf_browser_evidence, provider)
            carried["status"] = migrated
            carried["color"] = STATUS_META[migrated][0]
            carried["harnessTransportClass"] = diag["classification"]
            carried["harnessTransportEvidence"] = diag["evidence"]
            carried["action"] = _harness_action(migrated, diag["classification"])
        final_status = str(carried.get("status") or "")
        authority = _authority_fields(authority_status, provider)
        carried.update(authority)
        if _lifecycle_disabled(authority):
            carried["underlyingStatus"] = final_status
            final_status = "DISABLED"
            carried["status"] = final_status
            carried["color"] = STATUS_META[final_status][0]
        status_repair_eligible = is_repair_eligible_status(final_status)
        carried["brainCheckRequired"] = is_symptomatic_status(final_status)
        carried["statusRepairEligible"] = status_repair_eligible
        carried["repairEligible"] = status_repair_eligible and authority["authorityRepairEligible"]
        carried["action"] = _authority_action(
            final_status,
            str(carried.get("harnessTransportClass") or "not-applicable"),
            authority,
        )
        carried["testedThisRun"] = False
        retain_media_observation(
            carried, observed_media_lanes,
            previous=previous,
            seeded=media_seeds.get(provider),
            previous_run_id=str(baseline.get("runId") or ""),
            previous_sha=str(baseline.get("triggerSha") or ""),
        )
        apply_to_row(
            carried,
            waf_evidence=waf_browser_evidence,
            blocker_evidence=blocker_evidence,
        )
        carried["mediaResponseTier"] = media_response_tier(carried)
        out.append(carried)
    return out


def historical_repair_attempt(baseline: dict[str, Any] | None, fast_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    """Read display-only attempt metadata; never derive current proof or queues."""
    prior = (baseline or {}).get("lastRepairAttempt")
    if isinstance(prior, dict) and prior.get("runId"):
        return dict(prior)
    summary = fast_summary or {}
    if not summary.get("repairRunId") or not summary.get("sourceCensusRunId"):
        return {}
    fields = {
        "selectedProviders": "selectedProviders",
        "candidateProviders": "candidateProviders",
        "validatedProviders": "validatedProviders",
        "deferredToLearningSlotProviders": "learnHandoffProviders",
    }
    if any(not isinstance(summary.get(value), list) for value in fields.values()):
        return {}
    return {
        "runId": str(summary["repairRunId"]),
        "sourceCensusRunId": str(summary["sourceCensusRunId"]),
        **{key: list(summary[value]) for key, value in fields.items()},
        "noProgressReason": summary.get("brainNoProgressReason"),
        "acceptedRepairCount": summary.get("brainAcceptedRepairCount"),
        "timeBudgetExhausted": summary.get("brainTimeBudgetExhausted") is True,
        "publicationAllowed": summary.get("publicationAllowed") is True,
    }


def repair_attempt_notice(attempt: dict[str, Any], census_run: str) -> str:
    if not attempt.get("runId"):
        return ""
    source_run = str(attempt.get("sourceCensusRunId") or "")
    scope = ("source census " + source_run) if source_run else "source census unknown"
    if source_run != census_run:
        scope += "; historical attempt, not current census proof"
    def count(key: str) -> int:
        values = attempt.get(key)
        return len(values) if isinstance(values, list) else 0
    validated_label = (
        " · individual validation **not recorded** (aggregate gates passed)"
        if attempt.get("validationBasis") == "aggregate-gates-only"
        else " · validated **" + str(count("validatedProviders")) + "**"
    )
    return (
        "Latest Repair/FORCE attempt: **run " + str(attempt["runId"])
        + "** · selected **" + str(count("selectedProviders"))
        + "** · candidates **" + str(count("candidateProviders"))
        + "**" + validated_label
        + " · Learning debt recorded **" + str(count("deferredToLearningSlotProviders"))
        + "** · result **" + str(attempt.get("noProgressReason") or "no recorded reason")
        + "** (" + scope + ")."
    )


def render(
    report: dict[str, Any],
    *,
    run_id: str,
    sha: str,
    history: dict[str, Any] | None = None,
    baseline: dict[str, Any] | None = None,
    candidate_evidence: dict[str, Any] | None = None,
    provider_overrides: dict[str, Any] | None = None,
    waf_browser_evidence: dict[str, Any] | None = None,
    authority_status: dict[str, Any] | None = None,
    current_catalogue_ids: set[str] | None = None,
    enabled_manifest_ids: set[str] | None = None,
    output_name: str = "PROVIDER_CENSUS_STATUS.md",
    media_history: dict[str, Any] | None = None,
    blocker_evidence: dict[str, Any] | None = None,
) -> str:
    rows = build_status_rows(
        report,
        history,
        baseline,
        candidate_evidence,
        provider_overrides,
        waf_browser_evidence,
        authority_status,
        current_catalogue_ids,
        media_history,
        str(run_id),
        str(sha),
        blocker_evidence,
    )
    states = Counter(row["status"] for row in rows)
    blockers = blocker_counts(rows)
    blocked_queues = blocker_queues(rows)
    blocker_summary = " · ".join(
        f"{BLOCKER_CLASSES[key]['emoji']} {count} {BLOCKER_CLASSES[key]['label']}"
        for key, count in blockers.items()
        if key != "none" and count
    )
    blocker_queue_total = sum(len(values) for values in blocked_queues.values())
    media_summary = media_evidence_summary(rows, enabled_manifest_ids)
    symptomatic = sorted(row["provider"] for row in rows if row.get("brainCheckRequired") is True)
    repair_queue = sorted(row["provider"] for row in rows if row.get("repairEligible") is True)
    environment_queue = sorted(
        row["provider"] for row in rows
        if str(row.get("status") or "") in ENVIRONMENT_ONLY_STATES
        and row.get("authorityRepairEligible") is not False
    )
    harness_mismatch_queue = sorted(
        row["provider"] for row in rows
        if str(row.get("status") or "") == "HARNESS MISMATCH"
        and row.get("authorityRepairEligible") is not False
    )
    environment_blocked_queue = sorted(
        row["provider"] for row in rows
        if str(row.get("status") or "") == "HARNESS/ENV BLOCKED"
        and row.get("authorityRepairEligible") is not False
    )
    lifecycle_disabled_queue = sorted(
        row["provider"] for row in rows
        if _lifecycle_disabled(row)
    )
    authority_rediscovery_queue = sorted(
        row["provider"] for row in rows
        if row.get("brainCheckRequired") is True
        and row.get("authorityRepairEligible") is False
        and not _lifecycle_disabled(row)
    )
    authority_blocked_queue = sorted({
        *lifecycle_disabled_queue,
        *authority_rediscovery_queue,
    })
    short_sha = sha[:12] if sha else "unknown"
    scope = str(report.get("resolved_scope") or report.get("requested_scope") or "all")
    provenance = report.get("provenance") if isinstance(report.get("provenance"), dict) else {}
    local_probe = bool(provenance) and provenance.get("isOfficialTmdbCensus") is False
    durable_source = str(
        provenance.get("sourceOfTruth")
        or "automation/provider-census-local-exact-probe-latest.json"
    )
    official_source = str(
        provenance.get("officialTmdbCensusSource")
        or "automation/provider-census-status.json"
    )
    probe_script = str(
        provenance.get("probe") or "scripts/run_exact_provider_fixture_probe.py"
    )
    fixture_attempts = provenance.get("fixtureAttemptsPerLane")

    summary_order = [
        "FULL OK",
        "PARTIAL OK",
        "CANDIDATE OK",
        "PROOF REFRESH REQUIRED",
        "ROUTE PROVEN",
        "NO PROOF",
        "CHAIN REACHED",
        "HARNESS MISMATCH",
        "HARNESS/ENV BLOCKED",
        "PROVIDER NETWORK BLOCKED",
        "PROVIDER JS BROKEN",
        "PROVIDER JS FULLY BROKEN",
        "REGRESSION PROVIDER JS",
        "REGRESSION PROVIDER",
    ]
    summary = " · ".join(
        f"{STATUS_META[state][0]} {states.get(state, 0)} {state}"
        for state in summary_order
        if states.get(state, 0)
    )

    lines = [
        "# Provider Census Status",
        "",
        "> Auto-generated by scripts/render_provider_census_status.py. Do not edit the table manually.",
        "",
    ]
    if local_probe:
        lines.extend([
            "> **⚠️ Résultat local — probe exact local sur réseau réel avec fixtures locales. Ce n'est pas le census TMDB officiel.**",
            f"> Source de vérité durable : `{durable_source}` · probe `{probe_script}` · "
            f"{fixture_attempts if fixture_attempts is not None else 'plusieurs'} essai(s) par lane · scope `{scope}`.",
            f"> Le census TMDB officiel reste `{official_source}` ; ce document ne le remplace pas.",
            "",
        ])
    lines.extend([
        f"Latest {'local exact-probe ' if local_probe else ''}provider census state: **{summary}** across **{len(rows)} providers**.",
        f"Evidence: run {run_id or 'local'} · SHA {short_sha} · scope **{scope}**.",
        *([attempt_notice] if (attempt_notice := repair_attempt_notice(historical_repair_attempt(baseline), str(run_id))) else []),
        f"Symptomatic providers: **{len(symptomatic)}** · automated repair queue: **{len(repair_queue)}** · lifecycle disabled: **{len(lifecycle_disabled_queue)}** · authority rediscovery: **{len(authority_rediscovery_queue)}** · harness mismatch: **{len(harness_mismatch_queue)}** · environment blocked: **{len(environment_blocked_queue)}** · classified blockers: **{sum(count for key, count in blockers.items() if key != 'none')}** · Brain blocker queues: **{blocker_queue_total}**.",
        f"Blocking layers (routing only, not playback proof): **{blocker_summary or 'none classified'}**.",
        (
            f"Production manifest-enabled providers with last-recorded media: "
            f"**{media_summary['mediaPositiveCount']}** "
            f"(latest-census positive **{media_summary['mediaLatestSourcePositiveCount']}**, "
            f"historical-only **{media_summary['mediaHistoricalOnlyPositiveCount']}**); "
            f"identity proof pending: **{media_summary['mediaIdentityPendingCount']}**; "
            f"manifest-enabled FULL OK: **{media_summary['manifestEnabledFullOkCount']}**. "
            f"Non-disabled Census positives (including off-manifest): "
            f"**{media_summary['censusNonDisabledMediaPositiveCount']}**. "
            "These are last-observed signals, NOT new repairs or decoded native video."
            if media_summary["productionManifestFiltered"] else
            f"Last-observed transport-positive media: **{media_summary['mediaPositiveCount']} active providers**, "
            f"of which **{media_summary['mediaPositiveFreshCount']} probed in this census**; "
            f"identity/native proof pending: **{media_summary['mediaIdentityPendingCount']} providers**. "
            "These counts are NOT new repairs or native decoded playback; carried positive lanes "
            "do not inherit current-run authority."
        ),

        f"Last-observed media response tier (not native playback): "
        f"**{media_summary['mediaResponseFullOkCount']} FULL OK** · "
        f"**{media_summary['mediaResponsePartialOkCount']} PARTIAL OK**; "
        f"fresh in source census **{media_summary['mediaResponseFreshCount']}**, "
        f"carried **{media_summary['mediaResponseCarriedCount']}**. "
        "The separate Repair status remains authoritative for diagnosis and publication.",
        "",
        "## Status semantics",
        "",
    ])
    for state in summary_order:
        emoji, meaning = STATUS_META[state]
        lines.append(f"- {emoji} **{state}** — {meaning}.")
    lines.extend([
        "",
        "## Blocking layers",
        "",
        "A classified blocker routes the provider to its Brain handler. It never promotes playback, identity or publication proof, and it does not stop Brain scheduling.",
        "",
    ])
    for key in (*ACTIONABLE_BLOCKER_CLASSES, "upstream-network"):
        meta = BLOCKER_CLASSES[key]
        queued = ", ".join(blocked_queues.get(key) or []) or "—"
        lines.append(
            f"- {meta['emoji']} **{meta['label']}** ({blockers.get(key, 0)}) — {meta['meaning']}. "
            f"Handler `{meta['handler']}` / `{meta['strategy']}`. Queue: {queued}."
        )
    lines.extend([
        "",
        "**Important:** provider_network_zero_result is not a healthy-provider verdict. Search/lookup-only stays NO PROOF only when no retained positive/candidate/route proof exists; "
        "a content-specific detail/episode/player chain becomes CHAIN REACHED; ROUTE PROVEN preserves qualified live provider routes without pretending terminal media worked; "
        "CANDIDATE OK preserves verified playback from an unpublished repair/reconstruction candidate that current published bytes have not reproduced. "
        "FULL OK requires only one readable verified playable stream; other declared lanes are not required. PARTIAL OK is a legacy status only. "
        "A carried row is last-known evidence, not a claim that this scoped run re-probed it. Repair eligibility is the intersection of runtime status and provider address/backend authority.",
        "",
        "| Provider | Status | Run | Declared lanes | Verified lanes | Retained proof | Candidate proof | Route proof | Authority | Corpus progress | Evidence depth | Harness transport | Latest lane verdicts | Dominant issue | Next action | Blocker layer |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ])

    state_order = {
        "REGRESSION PROVIDER JS": 0,
        "REGRESSION PROVIDER": 1,
        "PROVIDER JS FULLY BROKEN": 2,
        "PROVIDER JS BROKEN": 3,
        "HARNESS MISMATCH": 4,
        "HARNESS/ENV BLOCKED": 5,
        "CHAIN REACHED": 6,
        "ROUTE PROVEN": 7,
        "CANDIDATE OK": 8,
        "NO PROOF": 9,
        "PARTIAL OK": 10,
        "FULL OK": 11,
    }
    entries = []
    for row in rows:
        status = row["status"]
        blocker = (
            f"{row.get('blockerLabel')} → {row.get('blockerHandler')}"
            if row.get("blockerHandler") and status != "DISABLED" else "—"
        )
        line = (
            f"| **{row['provider']}** | {row['color']} **{status}** | "
            f"{'tested' if row.get('testedThisRun') else 'carried'} | "
            f"{', '.join(row['declaredLanes']) or '—'} | "
            f"{', '.join(row['currentVerifiedLanes']) or '—'} | "
            f"{'; '.join(row['historicalProof']) or '—'} | "
            f"{'; '.join(row.get('candidateProof') or []) or '—'} | "
            f"{'; '.join(row.get('routeProof') or []) or '—'} | "
            f"{row.get('authorityAction') or 'UNCLASSIFIED'} / {row.get('authorityClass') or 'unclassified'}"
            f"{' / blocked' if row.get('authorityRepairEligible') is False else ''} | "
            f"{'; '.join(row['searchProgress']) or '—'} | "
            f"{'; '.join(row.get('evidenceDepth') or []) or '—'} | "
            f"{row.get('harnessTransportClass') if row.get('harnessTransportClass') != 'not-applicable' else '—'} | "
            f"{'; '.join(row['latestLaneVerdicts']) or '—'} | "
            f"{row['dominantIssue']} | {row['action']} | {blocker} |"
        )
        entries.append((state_order.get(status, 9), row["provider"], line))

    lines.extend(line for _, _, line in sorted(entries))
    if local_probe:
        report_rows = report.get("rows") if isinstance(report.get("rows"), list) else []
        by_provider: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for report_row in report_rows:
            if not isinstance(report_row, dict):
                continue
            provider_id = str(report_row.get("provider_id") or "").strip().casefold()
            if provider_id:
                by_provider[provider_id].append(report_row)
        declared_failed = [
            str(provider).strip().casefold()
            for provider in (report.get("failed_providers") or [])
            if str(provider).strip()
        ]
        failed_providers = [
            provider for provider in declared_failed if provider in by_provider
        ]
        playable_line = (
            f"Providers avec au moins un flux lisible : **{len(report.get('playable_providers') or [])}/{len(rows)}** — "
            + ", ".join(f"`{provider}`" for provider in (report.get("playable_providers") or []))
        )
        if failed_providers and any(row.get("attempts") for rows_for_provider in by_provider.values() for row in rows_for_provider):
            def observed_codes(items: list[dict[str, Any]]) -> str:
                values: set[int] = set()
                for item in items:
                    for attempt in item.get("attempts") or []:
                        if not isinstance(attempt, dict):
                            continue
                        for status in attempt.get("statuses") or []:
                            try:
                                values.add(int(status))
                            except (TypeError, ValueError):
                                continue
                return "/".join(str(value) for value in sorted(values)) or "aucun statut HTTP"

            def failure_reason(item: dict[str, Any]) -> str:
                stage = str(item.get("debug_stage") or "")
                codes = observed_codes([item])
                if str(item.get("status") or "") == "timeout":
                    return "timeout"
                if stage == "provider_returned_streams":
                    return f"flux non lisible ({codes})"
                if stage == "provider_network_http_error":
                    return f"HTTP {codes}, aucun flux"
                if stage == "provider_network_zero_result":
                    return f"réponse HTTP {codes} sans flux"
                if stage == "provider_network_exception":
                    return f"erreur réseau/DNS ({codes})"
                return f"{item.get('status')}/{stage} ({codes})"

            lines.extend([
                "",
                f"## Échecs du census réel — {len(failed_providers)}/{len(rows)}",
                "",
                f"Probe exact local exécuté le {provenance.get('generatedAt') or 'date inconnue'} sur réseau réel, "
                "fixtures du corpus et clearance Cloudflare de 1jour1film0626. "
                "Aucun de ces providers n'a produit de flux lisible.",
                "",
                "| Provider | Lanes | Résultat observé |",
                "|---|---|---|",
            ])
            for provider in failed_providers:
                items = by_provider[provider]
                lanes = ", ".join(str(item.get("semantic_type") or "") for item in items)
                detail = " ; ".join(
                    f"{item.get('semantic_type')}: {failure_reason(item)}" for item in items
                )
                lines.append(f"| **{provider}** | {lanes} | {detail} |")
            lines.extend(["", playable_line, ""])
        elif failed_providers:
            lines.extend([
                "",
                f"## Échecs du census réel — {len(failed_providers)}/{len(rows)}",
                "",
                "Aucun de ces providers n'a produit de flux lisible.",
                "",
                playable_line,
                "",
            ])
        else:
            lines.extend([
                "",
                f"## Échecs du census réel — 0/{len(rows)}",
                "",
                f"Aucun échec : les {len(report.get('playable_providers') or [])}/{len(rows)} providers actifs du probe exact local "
                "ont au moins un flux lisible.",
                "",
                playable_line,
                "",
            ])
        blocked = [
            item for item in (provenance.get("blockedProviders") or [])
            if isinstance(item, dict) and str(item.get("provider") or "").strip()
        ]
        if blocked:
            lines.extend([
                "",
                "## Blocages documentés — sans contournement",
                "",
                "Ces providers sont retirés des manifests et archivés dans `provider-old` : ils restent hors du décompte actif positif. "
                "Aucun contournement n'est appliqué : pas de résolution de challenge Cloudflare/Turnstile, pas de jeton fabriqué, "
                "pas de relais ou conversion DASH, pas de flux de repli réattribué.",
                "",
                "| Provider | Blocage | Cause précise | Preuve observée | Décision |",
                "|---|---|---|---|---|",
            ])
            for item in blocked:
                provider = str(item.get("provider") or "").strip()
                label = str(item.get("label") or "").strip()
                blocker = str(item.get("blocker") or "").strip()
                title = f"{label} — {blocker}" if label and blocker and label != blocker else (label or blocker)
                reason = str(item.get("reason") or "").strip().replace("|", "\\|")
                evidence = str(item.get("evidence") or "").strip().replace("|", "\\|")
                decision = str(item.get("decision") or "").strip().replace("|", "\\|")
                lines.append(f"| **{provider}** | {title} | {reason} | {evidence} | {decision} |")
            lines.append("")
        browser_validated = [
            str(provider) for provider in (provenance.get("browserValidatedProviders") or [])
            if str(provider).strip()
        ]
        if browser_validated:
            browser_proofs = str(provenance.get("browserStreamProofs") or "automation/provider-browser-stream-proofs.json")
            lines.extend([
                "",
                f"Validation navigateur avec flux (Chromium, manifeste HLS ou octets vidéo vérifiés) : "
                f"**{len(browser_validated)}/{len(rows)}** — "
                + ", ".join(f"`{provider}`" for provider in browser_validated)
                + f" · preuves : `{browser_proofs}`.",
            ])
        lines.extend([
            "",
            f"Source de vérité durable : `{durable_source}`. Ce document est rendu depuis ce rapport de probe exact local, "
            f"pas depuis `{official_source}`. L'historique de preuves et le baseline n'ont pas été utilisés pour ce rendu.",
            f"Régénération reproductible : `python3 scripts/render_provider_census_status.py {durable_source} --local-exact-probe"
            + (f" --output {output_name}" if output_name and output_name != "PROVIDER_CENSUS_STATUS.md" else "")
            + "`.",
            "",
        ])
    else:
        lines.extend([
            "",
            "The source JSON is the exact provider-v3-quick-yield.json from the same census. "
            "Retained proof/search memory is automation/provider-census-proof-history.json; Repair authority is automation/provider-authority-status.json.",
            "",
        ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path, nargs="?", default=None)
    parser.add_argument(
        "--local-exact-probe",
        action="store_true",
        help="Render the isolated local exact-probe report without history, baseline or other mutable inputs",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check that the output document already matches the deterministic render; do not write",
    )
    parser.add_argument("--output", type=Path, default=Path("PROVIDER_CENSUS_STATUS.md"))
    parser.add_argument("--json-output", type=Path, default=None)
    parser.add_argument("--history", type=Path, default=Path("automation/provider-census-proof-history.json"))
    parser.add_argument("--baseline-status", type=Path, default=Path("automation/provider-census-status.json"))
    parser.add_argument("--media-history", type=Path, default=Path("automation/provider-census-media-history.json"))
    parser.add_argument("--candidate-evidence", type=Path, default=Path("automation/provider-history-evidence-v1.json"))
    parser.add_argument("--repair-candidate-evidence", type=Path, default=Path("automation/provider-repair-candidate-evidence.json"))
    parser.add_argument("--provider-overrides", type=Path, default=Path("provider-overrides.json"))
    parser.add_argument("--waf-browser-evidence", type=Path, default=Path("automation/provider-waf-browser-session-latest.json"))
    parser.add_argument("--authority-status", type=Path, default=Path("automation/provider-authority-status.json"))
    parser.add_argument("--blocker-evidence", type=Path, default=Path("automation/provider-blocker-evidence.json"))
    parser.add_argument("--run-id", default="")
    parser.add_argument("--sha", default="")
    args = parser.parse_args()
    if args.local_exact_probe:
        if args.report is None:
            args.report = Path("automation/provider-census-local-exact-probe-latest.json")
    elif args.report is None:
        parser.error("report is required unless --local-exact-probe is used")

    report = load(args.report)
    attempt: dict[str, Any] = {}
    if args.local_exact_probe:
        if args.json_output is not None:
            parser.error("--json-output is not supported with --local-exact-probe")
        provenance = report.get("provenance") if isinstance(report.get("provenance"), dict) else {}
        if provenance.get("isOfficialTmdbCensus") is not False:
            raise ValueError("local exact-probe report must declare isOfficialTmdbCensus=false")
        history = {}
        baseline = {}
        media_history = {}
        candidate_evidence = {}
        provider_overrides = {}
        waf_browser_evidence = {}
        authority_status = {}
        blocker_evidence = {}
        run_id = str(args.run_id or provenance.get("runId") or "local-exact-probe")
        sha = str(args.sha or provenance.get("sourceSha") or "")
    else:
        history = load(args.history) if args.history.is_file() else {}
        baseline = load(args.baseline_status) if args.baseline_status.is_file() else {}
        media_history = load(args.media_history) if args.media_history.is_file() else {}
        if media_history and media_history.get("schemaVersion") != 1:
            raise ValueError("unrecognized historical media-response seed schema")
        # Recover lost display metadata from the already-persisted sibling summary.
        # An existing canonical Repair/FORCE attempt always takes precedence.
        summary_path = args.baseline_status.with_name("provider-fast-repair-summary.json")
        attempt = historical_repair_attempt(baseline)
        if not attempt and summary_path.is_file():
            attempt = historical_repair_attempt(baseline, load(summary_path))
        if attempt:
            baseline = {**baseline, "lastRepairAttempt": attempt}
        candidate_evidence = load(args.candidate_evidence) if args.candidate_evidence.is_file() else {}
        repair_candidate_evidence = (
            load(args.repair_candidate_evidence)
            if args.repair_candidate_evidence.is_file()
            else {}
        )
        candidate_evidence = merge_candidate_evidence(candidate_evidence, repair_candidate_evidence)
        provider_overrides = load(args.provider_overrides) if args.provider_overrides.is_file() else {}
        waf_browser_evidence = load(args.waf_browser_evidence) if args.waf_browser_evidence.is_file() else {}
        authority_status = load(args.authority_status) if args.authority_status.is_file() else {}
        blocker_evidence = load(args.blocker_evidence) if args.blocker_evidence.is_file() else {}
        run_id = str(args.run_id)
        sha = str(args.sha)
    # This is product membership, not old proof history. Load it lazily here
    # so unit callers can inject an isolated synthetic scope explicitly.
    from current_provider_scope import projection_runtime_visible_provider_ids
    current_catalogue_ids = projection_runtime_visible_provider_ids()
    if not current_catalogue_ids:
        raise ValueError("current runtime-visible catalogue unexpectedly empty")
    rows = build_status_rows(
        report,
        history,
        baseline,
        candidate_evidence,
        provider_overrides,
        waf_browser_evidence,
        authority_status,
        current_catalogue_ids,
        media_history,
        str(run_id),
        str(sha),
        blocker_evidence,
    )
    # A true all-current-source census must be an exact identity set, not a
    # historical 99+12 blend that makes CI green while retired sources remain
    # FULL OK. This check is conditional so targeted/partial runs can safely
    # retain legitimate current providers not probed in that run.
    source_ids = {
        str(row.get("provider_id") or "").strip().casefold()
        for row in report.get("rows") or [] if isinstance(row, dict)
        and str(row.get("provider_id") or "").strip()
    }
    if source_ids == current_catalogue_ids:
        final_ids = {row["provider"] for row in rows}
        if final_ids != current_catalogue_ids or any(
            row.get("testedThisRun") is not True for row in rows
        ):
            raise ValueError(
                "full current-byte census has carried/missing catalogue providers: "
                f"missing={sorted(current_catalogue_ids-final_ids)} "
                f"extra={sorted(final_ids-current_catalogue_ids)}"
            )
    rendered = render(
        report,
        run_id=str(run_id),
        sha=str(sha),
        history=history,
        baseline=baseline,
        candidate_evidence=candidate_evidence,
        provider_overrides=provider_overrides,
        waf_browser_evidence=waf_browser_evidence,
        authority_status=authority_status,
        current_catalogue_ids=current_catalogue_ids,
        enabled_manifest_ids=enabled_manifest_provider_ids(),
        media_history=media_history,
        blocker_evidence=blocker_evidence,
        output_name=args.output.name,
    )
    if args.check:
        if not args.output.is_file():
            print(f"PROVIDER_CENSUS_STATUS_MISSING output={args.output}", file=sys.stderr)
            return 1
        current = args.output.read_text(encoding="utf-8")
        if current != rendered:
            print(f"PROVIDER_CENSUS_STATUS_DRIFT output={args.output}", file=sys.stderr)
            return 1
        print(f"PROVIDER_CENSUS_STATUS_ALIGNED output={args.output}")
        return 0
    args.output.write_text(rendered, encoding="utf-8")
    if args.json_output is not None:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schemaVersion": 3,
            "runId": str(run_id),
            "triggerSha": str(sha),
            "providers": rows,
            "counts": dict(sorted(Counter(row["status"] for row in rows).items())),
            "blockerCounts": blocker_counts(rows),
            "blockerQueues": blocker_queues(rows),
            "mediaEvidence": media_evidence_summary(rows, enabled_manifest_provider_ids()),
            "mediaPositiveProviders": media_evidence_summary(rows, enabled_manifest_provider_ids())["mediaPositiveProviders"],
            "mediaIdentityPendingQueue": media_evidence_summary(rows, enabled_manifest_provider_ids())["mediaIdentityPendingQueue"],
            "symptomaticProviders": sorted(
                row["provider"] for row in rows if row.get("brainCheckRequired") is True
            ),
            "brainQueue": sorted(
                row["provider"] for row in rows if row.get("brainCheckRequired") is True
            ),
            "repairQueue": sorted(
                row["provider"] for row in rows if row.get("repairEligible") is True
            ),
            # Compatibility aggregate: all symptoms excluded by authority/lifecycle.
            "authorityBlockedQueue": sorted(
                row["provider"] for row in rows
                if row.get("brainCheckRequired") is True
                and row.get("authorityRepairEligible") is False
            ),
            "lifecycleDisabledQueue": sorted(
                row["provider"] for row in rows
                if _lifecycle_disabled(row)
            ),
            "authorityRediscoveryQueue": sorted(
                row["provider"] for row in rows
                if row.get("brainCheckRequired") is True
                and row.get("authorityRepairEligible") is False
                and not _lifecycle_disabled(row)
            ),
            # Backward-compatible combined transport queue. New consumers should
            # use the two exact queues below instead of interpreting this name as
            # "environment blocked".
            "environmentQueue": sorted(
                row["provider"] for row in rows
                if str(row.get("status") or "") in ENVIRONMENT_ONLY_STATES
                and row.get("authorityRepairEligible") is not False
            ),
            "harnessMismatchQueue": sorted(
                row["provider"] for row in rows
                if str(row.get("status") or "") == "HARNESS MISMATCH"
                and row.get("authorityRepairEligible") is not False
            ),
            "environmentBlockedQueue": sorted(
                row["provider"] for row in rows
                if str(row.get("status") or "") == "HARNESS/ENV BLOCKED"
                and row.get("authorityRepairEligible") is not False
            ),
            "harnessQueue": sorted(
                row["provider"] for row in rows
                if str(row.get("status") or "") in ENVIRONMENT_ONLY_STATES
                and row.get("authorityRepairEligible") is not False
            ),
        }
        if attempt:
            payload["lastRepairAttempt"] = attempt  # Historical, display-only metadata.
        args.json_output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PROVIDER_CENSUS_STATUS_WRITTEN output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Merge WAF/native-transport diagnostics into an existing provider census.

This is intentionally NOT a census renderer. The Repair census remains authority
for playback/route/candidate/history depth. Narrow WAF diagnostics may update only transport classification. A full current
provider replay through the residential path is different: it may promote a lane
only when playable media is identity-verified with zero contradictions.

That prevents a narrow transport probe from downgrading unrelated FULL/PARTIAL/
CANDIDATE/ROUTE/CHAIN evidence while still allowing real current-byte playback
proof to resolve a false harness/network symptom.
"""
from __future__ import annotations

import argparse
import copy
import json
from collections import Counter
from pathlib import Path
from typing import Any

import render_provider_census_status as census
from provider_blocker_taxonomy import apply_to_row, blocker_counts, blocker_queues


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def _refresh_authority_rows(
    providers: list[dict[str, Any]],
    authority_status: dict[str, Any] | None,
) -> list[str]:
    """Project current arbiter metadata onto carried census rows.

    WAF remains transport-only: it never invents authority. This only prevents
    a fresh transport overlay from preserving stale authority fields from an
    older census after lifecycle/domain authority has already changed on main.
    """
    if not isinstance(authority_status, dict):
        return []
    authority_by_provider = {
        str(row.get("provider") or "").strip().casefold(): row
        for row in authority_status.get("providers") or []
        if isinstance(row, dict) and str(row.get("provider") or "").strip()
    }
    changed: list[str] = []
    for row in providers:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("provider") or "").strip().casefold()
        authority = authority_by_provider.get(provider)
        if not authority:
            continue
        fields = {
            "authorityRepairEligible": authority.get("repairEligible") is True,
            "authorityAction": str(authority.get("action") or "UNCLASSIFIED"),
            "authorityClass": str(authority.get("authorityClass") or "unknown"),
            "authorityConfidence": str(authority.get("confidence") or "unknown"),
            "authorityReasons": [
                str(value)
                for value in authority.get("reasons") or []
                if str(value).strip()
            ],
            "authorityKnown": True,
        }
        before = tuple(row.get(key) for key in (
            "authorityRepairEligible", "authorityAction", "authorityClass",
            "authorityConfidence", "authorityReasons", "authorityKnown",
            "statusRepairEligible", "repairEligible", "action",
        ))
        row.update(fields)
        status = str(row.get("status") or "")
        if census._lifecycle_disabled(fields):
            row["underlyingStatus"] = status
            status = "DISABLED"
            row["status"] = status
            row["color"] = census.STATUS_META[status][0]
            row["brainCheckRequired"] = False
        row["statusRepairEligible"] = census.is_repair_eligible_status(status)
        row["repairEligible"] = bool(
            row["statusRepairEligible"] and fields["authorityRepairEligible"]
        )
        row["action"] = census._authority_action(
            status,
            str(row.get("harnessTransportClass") or "not-applicable"),
            fields,
        )
        after = tuple(row.get(key) for key in (
            "authorityRepairEligible", "authorityAction", "authorityClass",
            "authorityConfidence", "authorityReasons", "authorityKnown",
            "statusRepairEligible", "repairEligible", "action",
        ))
        if before != after:
            changed.append(provider)
    return sorted(set(changed))



def _receipt_run_id(value: object) -> int:
    if not isinstance(value, dict):
        return 0
    raw = str(value.get("runId") or "").strip()
    return int(raw) if raw.isdigit() else 0


def network_differential(
    waf: dict[str, Any],
    provider: str,
    expected_bundle_digest: str = "",
) -> dict[str, Any]:
    """Select the newest exact-byte transport evidence for this provider.

    Concurrent targeted cohorts finish independently, so one global
    freshRunReceipt/lastRefreshProviderFilter cannot be freshness authority for
    the whole durable ledger. Receipts are provider-local; legacy unreceipted
    network-failure-replay rows remain supported for old fixtures only.
    """
    wanted = str(provider or "").strip().casefold()
    expected_digest = str(expected_bundle_digest or "").strip().casefold()
    provider_rows = [
        row for row in waf.get("rows") or []
        if isinstance(row, dict)
        and str(row.get("provider") or "").strip().casefold() == wanted
    ]
    receipted: list[dict[str, Any]] = []
    for row in provider_rows:
        receipt = row.get("transportReceipt") if isinstance(row.get("transportReceipt"), dict) else {}
        run_id = _receipt_run_id(receipt)
        source_sha = str(receipt.get("sourceNiakvioSha") or "").strip().casefold()
        bundle_sha = str(receipt.get("providerBundleSha256") or "").strip().casefold()
        if run_id <= 0 or len(source_sha) != 40:
            continue
        if expected_digest and bundle_sha != expected_digest:
            continue
        receipted.append(row)
    global_receipt = waf.get("freshRunReceipt") if isinstance(waf.get("freshRunReceipt"), dict) else {}
    global_run = _receipt_run_id(global_receipt)
    global_sha = str(global_receipt.get("sourceNiakvioSha") or "").strip().casefold()
    global_scope = {
        str(value or "").strip().casefold()
        for value in waf.get("lastRefreshProviderFilter") or []
        if str(value or "").strip()
    }
    if global_run and (not global_scope or wanted in global_scope):
        # This provider was explicitly targeted by the latest run. Legacy
        # ledgers may predate lastRefreshProviderFilter; in that case the global
        # receipt remains fail-closed authority for every receipted row.
        # Never let an older durable receipt masquerade as the current result.
        rows = [
            row for row in receipted
            if _receipt_run_id(row.get("transportReceipt")) == global_run
            and str((row.get("transportReceipt") or {}).get("sourceNiakvioSha") or "").strip().casefold() == global_sha
        ]
    elif receipted:
        newest = max(_receipt_run_id(row.get("transportReceipt")) for row in receipted)
        rows = [
            row for row in receipted
            if _receipt_run_id(row.get("transportReceipt")) == newest
        ]
    else:
        rows = [
            row for row in provider_rows
            if str(row.get("seedKind") or "") == "network-failure-replay"
        ]
    if not rows:
        return {"classification": "no-network-differential-evidence", "evidence": []}

    evidence: list[str] = []
    residential_native = False
    residential_browser = False
    residential_present = False
    residential_blocked = False
    github_native = False
    github_browser = False

    for row in rows:
        lane = str(row.get("lane") or "unknown").strip().casefold() or "unknown"
        direct = row.get("directHttpProfile") if isinstance(row.get("directHttpProfile"), dict) else {}
        okhttp = row.get("okHttpJvmProfile") if isinstance(row.get("okHttpJvmProfile"), dict) else {}
        desktop_okhttp = row.get("desktopOkHttpJvmProfile") if isinstance(row.get("desktopOkHttpJvmProfile"), dict) else {}
        g_direct = str(direct.get("outcome") or "")
        g_okhttp = str(okhttp.get("outcome") or "")
        g_desktop_okhttp = str(desktop_okhttp.get("outcome") or "")
        g_browser = str(row.get("outcome") or "")
        if g_direct == "direct_http_content_reached" or g_okhttp == "okhttp_jvm_content_reached" or g_desktop_okhttp == "okhttp_jvm_content_reached":
            github_native = True
        if g_browser == "browser_content_reached":
            github_browser = True

        residential = row.get("residentialExitNodeProfile") if isinstance(row.get("residentialExitNodeProfile"), dict) else {}
        r_browser = ""
        r_direct = ""
        r_okhttp = ""
        r_desktop_okhttp = ""
        if residential:
            residential_present = True
            r_browser = str(residential.get("outcome") or "")
            r_direct_row = residential.get("directHttpProfile") if isinstance(residential.get("directHttpProfile"), dict) else {}
            r_okhttp_row = residential.get("okHttpJvmProfile") if isinstance(residential.get("okHttpJvmProfile"), dict) else {}
            r_desktop_okhttp_row = residential.get("desktopOkHttpJvmProfile") if isinstance(residential.get("desktopOkHttpJvmProfile"), dict) else {}
            r_direct = str(r_direct_row.get("outcome") or "")
            r_okhttp = str(r_okhttp_row.get("outcome") or "")
            r_desktop_okhttp = str(r_desktop_okhttp_row.get("outcome") or "")
            if r_direct == "direct_http_content_reached" or r_okhttp == "okhttp_jvm_content_reached" or r_desktop_okhttp == "okhttp_jvm_content_reached":
                residential_native = True
            if r_browser == "browser_content_reached":
                residential_browser = True
            blocked_values = [value for value in (r_browser, r_direct, r_okhttp, r_desktop_okhttp) if value]
            if blocked_values and all(
                ("challenge_persisted" in value) or value.endswith("_timeout") or value.endswith("_error")
                for value in blocked_values
            ):
                residential_blocked = True

        evidence.append(
            f"{lane}: github-browser={g_browser or 'unknown'}, "
            f"github-okhttp={g_okhttp or 'unknown'}, github-desktop-okhttp={g_desktop_okhttp or 'unknown'}, "
            f"github-direct={g_direct or 'unknown'}, residential-browser={r_browser or 'unavailable'}, "
            f"residential-okhttp={r_okhttp or 'unavailable'}, residential-desktop-okhttp={r_desktop_okhttp or 'unavailable'}, "
            f"residential-direct={r_direct or 'unavailable'}"
        )

    if residential_native and not github_native:
        classification = "residential-native-route-reachable"
    elif github_native:
        classification = "github-native-route-reachable"
    elif github_browser and residential_browser and not github_native and not residential_native:
        classification = "browser-profile-only-both-networks"
    elif residential_browser and not github_browser:
        classification = "residential-browser-route-reachable"
    elif residential_present and residential_blocked:
        classification = "residential-route-still-blocked"
    elif not residential_present:
        classification = "residential-unavailable"
    else:
        classification = "network-route-inconclusive"
    return {"classification": classification, "evidence": evidence}


def _replay_stages(replay_rows: list[dict[str, Any]]) -> set[str]:
    stages: set[str] = set()
    for item in replay_rows:
        if not isinstance(item, dict):
            continue
        stage=str(item.get("debugStage") or item.get("debug_stage") or "").strip().casefold()
        if stage:
            stages.add(stage)
        for value in item.get("sampleDebugStages") or []:
            value=str(value or "").strip().casefold()
            if value:
                stages.add(value)
    return stages


def _replay_statuses(replay_rows: list[dict[str, Any]]) -> set[str]:
    statuses: set[str] = set()
    for item in replay_rows:
        if not isinstance(item, dict):
            continue
        status=str(item.get("status") or "").strip().casefold()
        if status:
            statuses.add(status)
        for value in item.get("sampleStatuses") or []:
            value=str(value or "").strip().casefold()
            if value:
                statuses.add(value)
    return statuses


def _residential_zero_replay_state(
    row: dict[str, Any],
    replay_rows: list[dict[str, Any]],
) -> str | None:
    """Reclassify a network-blocked row when full residential provider replay
    completed normally with zero results.

    This does not require native transport proof because the provider runtime
    itself already completed through the residential path. Network exceptions,
    WAF challenges, timeouts and identity-unsafe rows are deliberately excluded.
    """
    if not replay_rows:
        return None
    if any(item.get("identitySafe") is False for item in replay_rows if isinstance(item, dict)):
        return None
    if any(int(item.get("playable") or 0) > 0 for item in replay_rows if isinstance(item, dict)):
        return None
    stages = _replay_stages(replay_rows)
    statuses = _replay_statuses(replay_rows)
    blocked = {
        "provider_network_exception",
        "provider_network_http_error",
        "provider_network_timeout",
        "provider_waf_challenge",
        "timeout",
    }
    if stages & blocked or statuses & {"timeout"}:
        return None
    normal_zero = {
        "provider_network_zero_result",
        "content_lookup_completed_no_streams",
        "provider_zero_before_provider_network",
        "no_provider_request_observed",
        "no_streams",
    }
    if not (stages & normal_zero):
        return None
    depths = {
        str(value or "").split("=", 1)[-1].strip().casefold()
        for value in row.get("evidenceDepth") or []
        if str(value or "").strip()
    }
    if "chain_reached" in depths:
        return "CHAIN REACHED"
    if "lookup_only" in depths or row.get("routeProof"):
        return "ROUTE PROVEN"
    return "NO PROOF"


def _post_harness_repair_state(
    row: dict[str, Any],
    diagnostic: dict[str, Any],
    replay_rows: list[dict[str, Any]],
) -> str | None:
    """Return a normal Brain/census state only after native-like transport is proven.

    Residential/browser reachability alone is not enough. The full provider
    runtime must have executed without a WAF/timeout/identity failure and exposed
    a provider/runtime symptom. This is a lane transfer, never a repair proof.
    """
    if str(diagnostic.get("classification") or "") not in {
        "native-policy-reachable",
        "residential-exit-native-reachable",
        "github-native-route-reachable",
        "residential-native-route-reachable",
    }:
        return None
    if not replay_rows:
        return None

    stages = _replay_stages(replay_rows)
    statuses = _replay_statuses(replay_rows)

    # Native-like transport has already been proven above. If the full provider
    # runtime now returns explicit wrong content, transport/harness cannot remain
    # the causal owner. Move the case back to provider/identity Repair without
    # granting any playback or publication proof.
    wrong_content = any(
        str(item.get("status") or "").strip().casefold() == "wrong_content"
        or str(item.get("debugStage") or "").strip().casefold() == "provider_returned_wrong_content"
        or int(item.get("contradictions") or 0) > 0
        for item in replay_rows
        if isinstance(item, dict)
    )
    if wrong_content:
        return "REGRESSION PROVIDER JS" if row.get("historicalProof") else "PROVIDER JS BROKEN"

    if any(int(item.get("playable") or 0) > 0 for item in replay_rows if isinstance(item, dict)):
        return None
    if any(item.get("identitySafe") is False for item in replay_rows if isinstance(item, dict)):
        return None
    if stages & {"provider_waf_challenge", "timeout"} or statuses & {"timeout"}:
        return None

    explicit_network = {
        "provider_network_exception",
        "provider_network_http_error",
        "provider_network_timeout",
    }
    if stages & explicit_network:
        # Native-like transport already reached the provider route. At this
        # point "network blocked" is no longer causal; fall back to the deepest
        # provider proof so the case returns to normal Brain repair.
        depths = {
            str(value or "").split("=", 1)[-1].strip().casefold()
            for value in row.get("evidenceDepth") or []
            if str(value or "").strip()
        }
        if "chain_reached" in depths:
            return "CHAIN REACHED"
        if "lookup_only" in depths or row.get("routeProof"):
            return "ROUTE PROVEN"
        return "NO PROOF"

    normal_zero = {
        "provider_network_zero_result",
        "content_lookup_completed_no_streams",
        "provider_zero_before_provider_network",
        "no_provider_request_observed",
        "no_streams",
    }
    if not (stages & normal_zero):
        return None

    depths = {
        str(value or "").split("=", 1)[-1].strip().casefold()
        for value in row.get("evidenceDepth") or []
        if str(value or "").strip()
    }
    if "chain_reached" in depths:
        return "CHAIN REACHED"
    if "lookup_only" in depths:
        return "ROUTE PROVEN" if row.get("routeProof") else "NO PROOF"
    return "NO PROOF"


def merge_transport(
    baseline: dict[str, Any],
    waf: dict[str, Any],
    *,
    authority_status: dict[str, Any] | None = None,
    evidence_run_id: str = "",
    evidence_sha: str = "",
) -> dict[str, Any]:
    out = copy.deepcopy(baseline)
    providers = out.get("providers")
    if not isinstance(providers, list):
        raise ValueError("baseline census providers must be a list")

    authority_refreshed = _refresh_authority_rows(providers, authority_status)

    # Refresh transport evidence from the provider's semantic status, not only
    # from environmentQueue. That queue deliberately excludes authority-blocked
    # identities, but fresh WAF/client evidence must still replace stale
    # transport labels while authority rediscovery remains fail-closed.
    baseline_environment = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") in census.ENVIRONMENT_ONLY_STATES
        and str(row.get("provider") or "").strip()
    }
    baseline_environment.update({
        str(value or "").strip().casefold()
        for value in (baseline.get("targetedTransportBlockedQueue") or [])
        if str(value or "").strip()
    })
    waf_providers = {
        str(row.get("provider") or "").strip().casefold()
        for row in waf.get("rows") or []
        if isinstance(row, dict) and str(row.get("provider") or "").strip()
    }
    allowed = baseline_environment & waf_providers
    baseline_network = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") == "PROVIDER NETWORK BLOCKED"
        and str(row.get("provider") or "").strip()
    }
    # Transport overlays must be idempotent. A previous fresh replay may have
    # moved a provider from NETWORK BLOCKED to ROUTE PROVEN/CHAIN REACHED while
    # its current dominant failure is still provider_network_* or timeout. The
    # next explicitly targeted transport run must still be allowed to replace
    # the old transport annotation with same-run browser/direct/OkHttp evidence.
    # Restrict this to symptomatic Brain-owned rows; healthy/disabled rows are
    # never pulled back into transport causality by an overlay.
    semantic_network = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and row.get("brainCheckRequired") is True
        and str(row.get("status") or "") not in (census.HEALTHY_STATES | {"DISABLED"})
        and any(
            stage in str(row.get("dominantIssue") or "").casefold()
            for stage in census.NETWORK_BROKEN_STAGES
        )
        and str(row.get("provider") or "").strip()
    }
    network_allowed = (baseline_network | semantic_network) & waf_providers

    changed: list[str] = []
    network_changed: list[str] = []
    replay_promoted: set[str] = set()
    replay_reclassified: set[str] = set()
    replay_repairable: set[str] = set()
    replay_summary = waf.get("residentialProviderReplay") if isinstance(waf.get("residentialProviderReplay"), dict) else {}
    replay_rows = replay_summary.get("rows") if isinstance(replay_summary.get("rows"), list) else []
    replay_by_provider: dict[str, list[dict[str, Any]]] = {}
    for replay_row in replay_rows:
        if not isinstance(replay_row, dict):
            continue
        replay_provider = str(replay_row.get("provider") or "").strip().casefold()
        if replay_provider:
            replay_by_provider.setdefault(replay_provider, []).append(replay_row)

    # A durable WAF ledger intentionally retains previous residential replays.
    # Its old rows are useful diagnostic priors, NEVER current-byte proof.
    # Only this attempt's explicit provider-runtime replays may promote a lane
    # or transfer a network/harness failure back to the Repair queue.
    last_attempt = replay_summary.get("lastAttempt")
    if isinstance(last_attempt, dict):
        fresh_replay_providers = (
            {
                str(value or "").strip().casefold()
                for value in last_attempt.get("replayedProviders") or []
                if str(value or "").strip()
            }
            if last_attempt.get("available") is True
            else set()
        )
    else:
        # Direct (unmerged) current-run WAF evidence has no lastAttempt field.
        fresh_replay_providers = (
            set(replay_by_provider)
            if replay_summary.get("available") is True
            else set()
        )
    for row in providers:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("provider") or "").strip().casefold()
        # This output represents the current WAF run only. Drop any replay/
        # differential annotation inherited from a previous overlay before
        # applying the evidence collected now.
        for field in census.TRANSPORT_OVERLAY_ROW_FIELDS:
            row.pop(field, None)
        # Freshness is provider-local because targeted WAF cohorts are
        # intentionally concurrent. Prefer the newest receipted replay for the
        # exact current bundle; fall back to legacy lastAttempt semantics only
        # when no per-provider receipt exists.
        expected_bundle_digest = str(row.get("providerArtifactSha256") or "").strip().casefold()
        all_provider_replays = replay_by_provider.get(provider) or []
        receipted_replays: list[dict[str, Any]] = []
        for observation in all_provider_replays:
            receipt = (
                observation.get("residentialReplayReceipt")
                if isinstance(observation.get("residentialReplayReceipt"), dict)
                else {}
            )
            run_id = _receipt_run_id(receipt)
            bundle_sha = str(receipt.get("providerBundleSha256") or "").strip().casefold()
            observed_sha = str(observation.get("providerArtifactSha256") or "").strip().casefold()
            if run_id <= 0 or not bundle_sha or observed_sha != bundle_sha:
                continue
            if expected_bundle_digest and bundle_sha != expected_bundle_digest:
                continue
            receipted_replays.append(observation)
        global_receipt = waf.get("freshRunReceipt") if isinstance(waf.get("freshRunReceipt"), dict) else {}
        global_run = _receipt_run_id(global_receipt)
        global_sha = str(global_receipt.get("sourceNiakvioSha") or "").strip().casefold()
        global_scope = {
            str(value or "").strip().casefold()
            for value in waf.get("lastRefreshProviderFilter") or []
            if str(value or "").strip()
        }
        if global_run and (not global_scope or provider in global_scope):
            provider_replay_rows = [
                observation for observation in receipted_replays
                if _receipt_run_id(observation.get("residentialReplayReceipt")) == global_run
                and str((observation.get("residentialReplayReceipt") or {}).get("sourceNiakvioSha") or "").strip().casefold() == global_sha
            ]
        elif receipted_replays:
            newest_replay_run = max(
                _receipt_run_id(observation.get("residentialReplayReceipt"))
                for observation in receipted_replays
            )
            provider_replay_rows = [
                observation for observation in receipted_replays
                if _receipt_run_id(observation.get("residentialReplayReceipt")) == newest_replay_run
            ]
        else:
            provider_replay_rows = (
                all_provider_replays
                if provider in fresh_replay_providers
                else []
            )
            if expected_bundle_digest:
                provider_replay_rows = [
                    observation for observation in provider_replay_rows
                    if str(observation.get("providerArtifactSha256") or "").strip().casefold()
                    == expected_bundle_digest
                ]
        if row.get("authorityRepairEligible") is False and census._lifecycle_disabled(row):
            row["status"] = "DISABLED"
            row["color"] = census.STATUS_META["DISABLED"][0]
            row["brainCheckRequired"] = False
            row["statusRepairEligible"] = False
            row["repairEligible"] = False
            row["action"] = census._authority_action(
                "DISABLED",
                str(row.get("harnessTransportClass") or "not-applicable"),
                row,
            )
            continue
        if provider_replay_rows:
            verified_lanes = sorted({
                str(value.get("lane") or "").strip().casefold()
                for value in provider_replay_rows
                if int(value.get("verified") or 0) > 0 and str(value.get("lane") or "").strip()
            })
            playable_lanes = sorted({
                str(value.get("lane") or "").strip().casefold()
                for value in provider_replay_rows
                if int(value.get("playable") or 0) > 0 and str(value.get("lane") or "").strip()
            })
            strict_verified_lanes = sorted({
                str(value.get("lane") or "").strip().casefold()
                for value in provider_replay_rows
                if int(value.get("playable") or 0) > 0
                and int(value.get("verified") or 0) == int(value.get("playable") or 0)
                and value.get("identitySafe") is True
                and int(value.get("contradictions") or 0) == 0
                and str(value.get("lane") or "").strip()
            })
            row["residentialProviderReplayClass"] = (
                "verified" if strict_verified_lanes
                else "playable-unverified" if playable_lanes
                else "no-verified-media"
            )
            row["residentialProviderReplayEvidence"] = [
                f"{str(value.get('lane') or 'unknown')}: status={str(value.get('status') or 'unknown')}, "
                f"stage={str(value.get('debugStage') or 'unknown')}, raw={int(value.get('raw') or 0)}, "
                f"playable={int(value.get('playable') or 0)}, verified={int(value.get('verified') or 0)}, "
                f"identitySafe={str(value.get('identitySafe') is True).lower()}"
                for value in provider_replay_rows
            ]
            if strict_verified_lanes:
                declared = {
                    str(value or "").strip().casefold()
                    for value in row.get("declaredLanes") or []
                    if str(value or "").strip()
                }
                current = {
                    str(value or "").strip().casefold()
                    for value in row.get("currentVerifiedLanes") or []
                    if str(value or "").strip()
                }
                current.update(strict_verified_lanes)
                row["currentVerifiedLanes"] = sorted(current)
                # One readable verified/playable lane is FULL OK.
                new_status = "FULL OK"
                row["status"] = new_status
                row["color"] = census.STATUS_META[new_status][0]
                row["action"] = census._action(new_status)
                row["brainCheckRequired"] = False
                row["repairEligible"] = False
                row["transportRepairEligible"] = True
                row["targetedTransportClass"] = "not-applicable"
                row["targetedTransportEvidence"] = []
                row["testedThisRun"] = True
                row["residentialProviderReplayPromoted"] = True
                replay_promoted.add(provider)

        # A full provider replay through the residential exit outranks the
        # narrower seed transport probe when it completed normally. This applies
        # to both rows previously labelled NETWORK BLOCKED and rows carried in
        # HARNESS/ENV: if the real provider runtime reached a clean identity-safe
        # zero-result, egress/WAF is no longer the causal blocker. Return the row
        # to ordinary Brain evidence depth instead of leaving it trapped in an
        # environment bucket.
        if provider in (baseline_network | baseline_environment) and provider not in replay_promoted:
            replay_zero_state = _residential_zero_replay_state(row, provider_replay_rows)
            if replay_zero_state:
                row["status"] = replay_zero_state
                row["color"] = census.STATUS_META[replay_zero_state][0]
                row["brainCheckRequired"] = True
                authority_allowed = row.get("authorityRepairEligible") is not False
                row["statusRepairEligible"] = census.is_repair_eligible_status(replay_zero_state)
                row["repairEligible"] = bool(row["statusRepairEligible"] and authority_allowed)
                row["transportRepairEligible"] = True
                row["targetedTransportClass"] = "not-applicable"
                row["targetedTransportEvidence"] = []
                row["action"] = (
                    census._action(replay_zero_state)
                    if authority_allowed
                    else census._authority_action(
                        replay_zero_state,
                        "residential-provider-zero-result",
                        row,
                    )
                )
                row["testedThisRun"] = True
                row["residentialProviderReplayReclassified"] = True
                replay_reclassified.add(provider)
                if row["repairEligible"]:
                    replay_repairable.add(provider)
                # Preserve the fresh client-transport proof even when the full
                # residential provider replay already reclassified the row.
                # Otherwise downstream Brain causality sees ROUTE PROVEN but
                # loses the evidence that browser/direct/OkHttp transport was
                # healthy on the exact same run/bytes.
                if provider in network_allowed:
                    differential = network_differential(waf, provider, expected_bundle_digest)
                    if differential["classification"] != "no-network-differential-evidence":
                        row["networkDifferentialClass"] = differential["classification"]
                        row["networkDifferentialEvidence"] = list(differential["evidence"])
                        network_changed.append(provider)
                changed.append(provider)
                continue

        if provider in network_allowed:
            differential = network_differential(waf, provider, expected_bundle_digest)
            if differential["classification"] != "no-network-differential-evidence":
                row["networkDifferentialClass"] = differential["classification"]
                row["networkDifferentialEvidence"] = list(differential["evidence"])
                network_changed.append(provider)
            if (
                provider not in replay_promoted
                and differential["classification"] == "browser-profile-only-both-networks"
            ):
                status = "CLIENT TRANSPORT GAP"
                row["status"] = status
                row["color"] = census.STATUS_META[status][0]
                row["harnessTransportClass"] = differential["classification"]
                row["harnessTransportEvidence"] = list(differential["evidence"])
                row["action"] = census._harness_action(status, differential["classification"])
                row["brainCheckRequired"] = True
                row["statusRepairEligible"] = False
                row["repairEligible"] = False
                row["testedThisRun"] = True
                changed.append(provider)
                continue
            if provider not in replay_promoted:
                repair_state = _post_harness_repair_state(row, differential, provider_replay_rows)
                if repair_state:
                    row["status"] = repair_state
                    row["color"] = census.STATUS_META[repair_state][0]
                    row["brainCheckRequired"] = True
                    authority_allowed = row.get("authorityRepairEligible") is not False
                    row["statusRepairEligible"] = census.is_repair_eligible_status(repair_state)
                    row["repairEligible"] = bool(row["statusRepairEligible"] and authority_allowed)
                    row["transportRepairEligible"] = True
                    row["targetedTransportClass"] = "not-applicable"
                    row["targetedTransportEvidence"] = []
                    row["action"] = (
                        census._action(repair_state)
                        if authority_allowed
                        else census._authority_action(
                            repair_state,
                            str(differential.get("classification") or "not-applicable"),
                            row,
                        )
                    )
                    row["testedThisRun"] = True
                    row["residentialProviderReplayReclassified"] = True
                    replay_reclassified.add(provider)
                    if row["repairEligible"]:
                        replay_repairable.add(provider)
                    changed.append(provider)
                    continue
        if provider not in allowed:
            continue
        diagnostic = census.harness_transport_diagnostic(waf, provider)
        row["harnessTransportClass"] = diagnostic["classification"]
        row["harnessTransportEvidence"] = list(diagnostic["evidence"])
        if provider not in replay_promoted:
            repair_state = _post_harness_repair_state(row, diagnostic, provider_replay_rows)
            if repair_state:
                row["status"] = repair_state
                row["color"] = census.STATUS_META[repair_state][0]
                row["brainCheckRequired"] = True
                authority_allowed = row.get("authorityRepairEligible") is not False
                row["statusRepairEligible"] = census.is_repair_eligible_status(repair_state)
                row["repairEligible"] = bool(row["statusRepairEligible"] and authority_allowed)
                row["transportRepairEligible"] = True
                row["targetedTransportClass"] = "not-applicable"
                row["targetedTransportEvidence"] = []
                row["action"] = (
                    census._action(repair_state)
                    if authority_allowed
                    else census._authority_action(repair_state, diagnostic["classification"], row)
                )
                row["testedThisRun"] = True
                row["residentialProviderReplayReclassified"] = True
                replay_reclassified.add(provider)
                if row["repairEligible"]:
                    replay_repairable.add(provider)
            else:
                status = census.browser_harness_status(waf, provider)
                row["status"] = status
                row["color"] = census.STATUS_META[status][0]
                authority_allowed = row.get("authorityRepairEligible") is not False
                row["action"] = (
                    census._harness_action(status, diagnostic["classification"])
                    if authority_allowed
                    else census._authority_action(status, diagnostic["classification"], row)
                )
                row["brainCheckRequired"] = True
                row["statusRepairEligible"] = census.is_repair_eligible_status(status)
                row["repairEligible"] = False
                # Narrow transport diagnostics are not provider playback probes.
                row["testedThisRun"] = False
        changed.append(provider)

    # Membership authority is preserved. Transport diagnostics may move a member
    # between HARNESS MISMATCH and HARNESS/ENV BLOCKED, but may not add providers
    # to Repair or remove unrelated evidence.
    def without_promoted(values: list[Any]) -> list[Any]:
        return [
            value for value in values
            if str(value or "").strip().casefold() not in replay_promoted
        ]

    def normalized(values: list[Any]) -> list[str]:
        return sorted({
            str(value or "").strip().casefold()
            for value in values
            if str(value or "").strip()
        })

    # Recompute Repair from final rows, not from the carried baseline queue.
    # This incorporates both strict residential replay outcomes and any newer
    # arbiter/lifecycle decision projected above.
    out["repairQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and row.get("repairEligible") is True
        and str(row.get("provider") or "").strip()
    )
    authority_blocked = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and row.get("authorityRepairEligible") is False
        and str(row.get("provider") or "").strip()
    }
    out["environmentQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") in census.ENVIRONMENT_ONLY_STATES
        and row.get("authorityRepairEligible") is not False
        and str(row.get("provider") or "").strip()
    )
    out["harnessQueue"] = list(out["environmentQueue"])
    out["targetedTransportBlockedQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and row.get("transportRepairEligible") is False
        and str(row.get("targetedTransportClass") or "") == "provider-waf-challenge-current"
        and str(row.get("provider") or "").strip()
    )
    # Exact transport queues are recomputed from final row status after the
    # overlay. Keep environmentQueue/harnessQueue above for compatibility only.
    out["harnessMismatchQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") == "HARNESS MISMATCH"
        and row.get("authorityRepairEligible") is not False
        and str(row.get("provider") or "").strip()
    )
    out["environmentBlockedQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") == "HARNESS/ENV BLOCKED"
        and row.get("authorityRepairEligible") is not False
        and str(row.get("provider") or "").strip()
    )
    out["clientTransportGapQueue"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and str(row.get("status") or "") == "CLIENT TRANSPORT GAP"
        and row.get("authorityRepairEligible") is not False
        and str(row.get("provider") or "").strip()
    )
    out["symptomaticProviders"] = sorted(
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and census.is_symptomatic_status(str(row.get("status") or ""))
        and str(row.get("provider") or "").strip()
    )
    out["brainQueue"] = list(out["symptomaticProviders"])
    lifecycle_disabled_actions = {
        "KEEP_DISABLED",
        "DISABLE_MANUAL_POLICY",
        "DISABLE_SOURCE_REMOVED",
        "DISABLE_AUTHORITY_EXHAUSTED",
    }
    lifecycle_disabled = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and (
            str(row.get("authorityAction") or "") in lifecycle_disabled_actions
            or str(row.get("authorityClass") or "") in {
                "disabled", "manual-off", "source-removed", "stale-direct"
            }
        )
        and str(row.get("provider") or "").strip()
    }
    authority_rediscovery = {
        str(row.get("provider") or "").strip().casefold()
        for row in providers
        if isinstance(row, dict)
        and row.get("brainCheckRequired") is True
        and row.get("authorityRepairEligible") is False
        and str(row.get("provider") or "").strip().casefold() not in lifecycle_disabled
        and str(row.get("provider") or "").strip()
    }
    out["lifecycleDisabledQueue"] = sorted(lifecycle_disabled)
    out["authorityRediscoveryQueue"] = sorted(authority_rediscovery)
    out["authorityBlockedQueue"] = sorted(lifecycle_disabled | authority_rediscovery)

    # Blocker layers are routing metadata. Recompute them after every overlay so
    # a transport update cannot leave stale blocker queues or drop an explicit
    # measured blocker already attached to its provider row.
    for row in providers:
        if isinstance(row, dict):
            apply_to_row(row, waf_evidence=waf)
    out["blockerCounts"] = blocker_counts(providers)
    out["blockerQueues"] = blocker_queues(providers)

    out["counts"] = dict(sorted(Counter(
        str(row.get("status") or "")
        for row in providers
        if isinstance(row, dict) and str(row.get("status") or "")
    ).items()))
    out["harnessEvidenceRunId"] = str(evidence_run_id or waf.get("runId") or "")
    out["harnessEvidenceSha"] = str(evidence_sha or waf.get("triggerSha") or "")
    out["authorityRefreshedProviders"] = authority_refreshed
    out["harnessTransportUpdatedProviders"] = sorted(changed)
    out["networkDifferentialUpdatedProviders"] = sorted(network_changed)
    out["residentialProviderReplayPromotedProviders"] = sorted(replay_promoted)
    out["residentialProviderReplayReclassifiedProviders"] = sorted(replay_reclassified)
    out["residentialProviderReplayRepairableProviders"] = sorted(replay_repairable)
    residential = waf.get("residentialExitNodeEvidence")
    if isinstance(residential, dict):
        out["residentialExitNodeEvidence"] = copy.deepcopy(residential)
    residential_attempt = waf.get("residentialExitNodeLastAttempt")
    if isinstance(residential_attempt, dict):
        out["residentialExitNodeLastAttempt"] = copy.deepcopy(residential_attempt)
    if replay_summary:
        out["residentialProviderReplay"] = copy.deepcopy(replay_summary)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", type=Path, required=True)
    ap.add_argument("--waf", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument(
        "--authority-status",
        type=Path,
        default=Path("automation/provider-authority-status.json"),
    )
    ap.add_argument("--run-id", default="")
    ap.add_argument("--sha", default="")
    args = ap.parse_args()

    baseline = load(args.status)
    authority_status = load(args.authority_status) if args.authority_status.is_file() else {}
    merged = merge_transport(
        baseline,
        load(args.waf),
        authority_status=authority_status,
        evidence_run_id=args.run_id,
        evidence_sha=args.sha,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "FIELD_WAF_CENSUS_TRANSPORT_MERGE "
        f"repair_queue={len(merged.get('repairQueue') or [])} "
        f"environment_queue={len(merged.get('environmentQueue') or [])} "
        f"updated={len(merged.get('harnessTransportUpdatedProviders') or [])} "
        f"authority_refreshed={len(merged.get('authorityRefreshedProviders') or [])} "
        f"network_differential={len(merged.get('networkDifferentialUpdatedProviders') or [])} "
        f"counts={json.dumps(merged.get('counts') or {}, sort_keys=True)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

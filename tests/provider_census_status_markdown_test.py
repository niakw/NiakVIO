#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from render_provider_census_status import build_status_rows, harness_transport_diagnostic, render
from update_provider_census_proof_history import INFRA_STAGES, NETWORK_STAGES, TECHNICAL_STAGES

report = {
    "provider_count": 10,
    "rows": [
        {"provider_id": "full", "semantic_type": "movie", "status": "playable_verified", "verified": 1, "contradictions": 0, "debug_stage": "provider_returned_streams", "sample_count": 1},
        {"provider_id": "full", "semantic_type": "tv", "status": "playable_verified", "verified": 1, "contradictions": 0, "debug_stage": "provider_returned_streams", "sample_count": 1},
        {"provider_id": "partial", "semantic_type": "movie", "status": "playable_verified", "verified": 1, "contradictions": 0, "debug_stage": "provider_returned_streams", "sample_count": 1},
        {"provider_id": "partial", "semantic_type": "tv", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_http_error", "sample_count": 1},
        {"provider_id": "proof-refresh", "semantic_type": "movie", "status": "playable_unverified", "verified": 0, "contradictions": 0, "debug_stage": "provider_returned_streams", "raw": 1, "playable": 1, "sample_count": 1},
        {"provider_id": "no-proof", "semantic_type": "anime", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_zero_result", "debug_progress_stage": "lookup_only", "sample_count": 4, "samples": []},
        {"provider_id": "chain", "semantic_type": "movie", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_zero_result", "debug_progress_stage": "chain_reached", "sample_count": 1, "samples": []},
        {"provider_id": "candidate", "semantic_type": "anime", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_zero_result", "debug_progress_stage": "lookup_only", "sample_count": 1, "samples": []},
        {"provider_id": "route", "semantic_type": "movie", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_zero_result", "debug_progress_stage": "lookup_only", "sample_count": 1, "samples": []},
        {"provider_id": "waf", "semantic_type": "movie", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_waf_challenge", "debug_progress_stage": "lookup_only", "sample_count": 1},
        {"provider_id": "network-blocked", "semantic_type": "movie", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "provider_network_http_error", "sample_count": 2},
        {"provider_id": "broken", "semantic_type": "movie", "status": "no_streams", "verified": 0, "contradictions": 0, "debug_stage": "gate_runtime_plan_missing", "sample_count": 1},
    ],
}
history = {
    "providers": {
        "no-proof": {"lanes": {"anime": {"proofs": [], "misses": [{"fixture": {"slug": "a"}}]}}},
        "network-blocked": {"lanes": {"movie": {"proofs": [], "misses": [], "consecutiveTechnicalRuns": 9, "consecutiveNetworkRuns": 3}}},
        "broken": {"lanes": {"movie": {"proofs": [], "misses": [], "consecutiveTechnicalRuns": 1}}},
    }
}
candidate_evidence = {"ciEvidence": {"run87_repair": {"runId": "34309729426", "scope": "repair-candidate", "verifiedProviders": ["candidate"], "verifiedLanes": {"candidate": ["anime"]}}}}

provider_overrides = {
    "provider_patches": {
        "route": {
            "live_route_gate": {
                "completion_state": "declared-types-qualified",
                "required_types": ["movie"],
                "validated_types": ["movie"],
                "missing_types": [],
                "live_validated_route_count": 3,
                "provider_request_count": 9,
            }
        }
    }
}

waf_browser_evidence = {
    "rows": [
        {"provider": "waf", "outcome": "browser_content_reached"},
    ]
}

baseline = {
    "providers": [
        {
            "provider": "carried-green",
            "status": "FULL OK",
            "color": "🟢",
            "declaredLanes": ["anime"],
            "currentVerifiedLanes": ["anime"],
            "historicalProof": ["anime: Known"],
            "latestLaneVerdicts": ["anime=OK"],
            "dominantIssue": "none",
            "searchProgress": ["anime: retained"],
            "action": "protect + replay retained proof",
            "brainCheckRequired": False,
            "testedThisRun": True,
        }
    ]
}

rows = {row["provider"]: row for row in build_status_rows(report, history, baseline, candidate_evidence, provider_overrides, waf_browser_evidence)}
assert rows["full"]["status"] == "FULL OK"

# A complete source-pinned census must never carry an archived institution,
# or any other identity no longer in the current production catalogue. Older
# 8-shard source 46779922212 had 99 real providers but inherited 12 stale
# rows from its 111-provider baseline, including an archived historical FULL.
# A *partial* census must still carry legitimately current unprobed providers.
retired_baseline = {"providers": [
    *baseline["providers"],
    {**baseline["providers"][0], "provider": "retired-institutional-archive"},
    {**baseline["providers"][0], "provider": "retired-provider"},
]}
live_scope = {str(x.get("provider_id") or "") for x in report["rows"]} | {"carried-green"}
scoped_rows = build_status_rows(
    report, history, retired_baseline, candidate_evidence, provider_overrides,
    waf_browser_evidence, current_catalogue_ids=live_scope,
)
scoped_by_id = {x["provider"]: x for x in scoped_rows}
assert len(scoped_by_id) == 11, scoped_by_id
assert scoped_by_id["carried-green"]["status"] == "FULL OK"
assert scoped_by_id["carried-green"]["testedThisRun"] is False
assert "retired-institutional-archive" not in scoped_by_id
assert "retired-provider" not in scoped_by_id
assert len(build_status_rows(
    report, history, retired_baseline, candidate_evidence, provider_overrides,
    waf_browser_evidence, current_catalogue_ids=set(),
)) == 10, "full current-authority set must eliminate all baseline-only rows"
scoped_markdown = render(
    report, run_id="123", sha="a"*40, history=history,
    baseline=retired_baseline, candidate_evidence=candidate_evidence,
    provider_overrides=provider_overrides,
    waf_browser_evidence=waf_browser_evidence,
    current_catalogue_ids=live_scope,
)
assert "carried-green" in scoped_markdown
assert "retired-institutional-archive" not in scoped_markdown
assert "retired-provider" not in scoped_markdown
assert rows["partial"]["status"] == "PARTIAL OK"
assert rows["proof-refresh"]["status"] == "PROOF REFRESH REQUIRED"
assert rows["proof-refresh"]["brainCheckRequired"] is False
assert rows["proof-refresh"]["repairEligible"] is False
assert "refresh independent source identity and native decoded playback separately" in rows["proof-refresh"]["action"]
assert rows["no-proof"]["status"] == "NO PROOF"
assert rows["chain"]["status"] == "CHAIN REACHED"
assert rows["candidate"]["status"] == "CANDIDATE OK"
assert rows["candidate"]["candidateProof"] == ["run 34309729426"]
assert rows["route"]["status"] == "ROUTE PROVEN"
assert rows["route"]["routeProof"] == ["3 live routes / movie"]
assert rows["waf"]["status"] == "HARNESS MISMATCH"
assert rows["network-blocked"]["status"] == "PROVIDER NETWORK BLOCKED"
assert rows["broken"]["status"] == "PROVIDER JS BROKEN"

# Exact 32-provider onboarding census: deliberately safe clean v3 seeds contain
# no executable request plan. That is unproven onboarding, not a diagnosed JS
# failure. No production activation, Brain queue or playable proof may result.
pending_plan_report = {
    "provider_count": 3,
    "rows": [
        {"provider_id": "pending-no-plan", "semantic_type": lane,
         "status": "no_streams", "verified": 0, "contradictions": 0,
         "debug_stage": "gate_runtime_plan_missing", "sample_count": 1}
        for lane in ("movie", "tv")
    ] + [
        {"provider_id": "pending-mixed", "semantic_type": "movie",
         "status": "no_streams", "verified": 0, "contradictions": 0,
         "debug_stage": "gate_runtime_plan_missing", "sample_count": 1},
        {"provider_id": "pending-mixed", "semantic_type": "tv",
         "status": "no_streams", "verified": 0, "contradictions": 0,
         "debug_stage": "provider_network_http_error", "sample_count": 1},
        {"provider_id": "active-no-plan", "semantic_type": "movie",
         "status": "no_streams", "verified": 0, "contradictions": 0,
         "debug_stage": "gate_runtime_plan_missing", "sample_count": 1},
    ],
}
pending_authority = {
    "providers": [
        {"provider": pid, "action": "ONBOARDING_PENDING",
         "repairEligible": False, "authorityClass": "onboarding-pending",
         "confidence": "pending", "reasons": ["bulk_onboarding_pending"]}
        for pid in ("pending-no-plan", "pending-mixed")
    ]
}
pending_rows = {
    row["provider"]: row
    for row in build_status_rows(
        pending_plan_report, {}, authority_status=pending_authority
    )
}
no_plan = pending_rows["pending-no-plan"]
assert no_plan["status"] == "NO PROOF", no_plan
assert no_plan["onboardingRuntimePlanState"] == "missing_executable_plan", no_plan
assert no_plan["dominantIssue"] == "gate_runtime_plan_missing×2", no_plan
assert no_plan["currentVerifiedLanes"] == [], no_plan
assert no_plan["brainCheckRequired"] is False, no_plan
assert no_plan["statusRepairEligible"] is False, no_plan
assert no_plan["repairEligible"] is False, no_plan
assert "qualify provider-owned live HTTP" in no_plan["action"], no_plan
assert pending_rows["active-no-plan"]["status"] == "PROVIDER JS BROKEN"
assert pending_rows["active-no-plan"]["onboardingRuntimePlanState"] == ""
assert pending_rows["pending-mixed"]["status"] == "PROVIDER JS BROKEN"
assert pending_rows["pending-mixed"]["onboardingRuntimePlanState"] == ""

# A transient provider-network failure must not erase stronger retained route
# authority. This is the MalluMV-class regression: live routes remain qualified
# even when the latest current-byte probe reports a network exception.
network_route_report = {
    "provider_count": 1,
    "rows": [{
        "provider_id": "network-route",
        "semantic_type": "movie",
        "status": "no_streams",
        "verified": 0,
        "contradictions": 0,
        "debug_stage": "provider_network_exception",
        "debug_progress_stage": "lookup_only",
        "sample_count": 1,
        "samples": [],
    }],
}
network_route_overrides = {
    "provider_patches": {
        "network-route": {
            "live_route_gate": {
                "completion_state": "declared-types-qualified",
                "required_types": ["movie"],
                "validated_types": ["movie"],
                "missing_types": [],
                "live_validated_route_count": 4,
                "provider_request_count": 4,
            }
        }
    }
}
network_route_row = build_status_rows(
    network_route_report,
    {},
    provider_overrides=network_route_overrides,
)[0]
assert network_route_row["status"] == "ROUTE PROVEN", network_route_row
assert network_route_row["routeProof"] == ["4 live routes / movie"], network_route_row
assert rows["full"]["brainCheckRequired"] is False
assert rows["partial"]["brainCheckRequired"] is False
assert rows["waf"]["brainCheckRequired"] is True
assert rows["waf"]["repairEligible"] is False
assert rows["broken"]["repairEligible"] is True
assert rows["route"]["repairEligible"] is True
assert "provider_waf_challenge" in NETWORK_STAGES
assert "provider_network_http_error" in NETWORK_STAGES
assert "provider_network_exception" in NETWORK_STAGES
assert "timeout" in NETWORK_STAGES
assert not (NETWORK_STAGES & TECHNICAL_STAGES)
assert {"audit_error", "invalid_probe_output", "missing_tmdb_credential"} <= INFRA_STAGES
assert not (INFRA_STAGES & TECHNICAL_STAGES)
assert not (INFRA_STAGES & NETWORK_STAGES)

infra_report = {
    "provider_count": 1,
    "rows": [{
        "provider_id": "probe-infra",
        "semantic_type": "movie",
        "status": "invalid_probe_output",
        "verified": 0,
        "contradictions": 0,
        "debug_stage": "invalid_probe_output",
        "debug_progress_stage": "none",
        "sample_count": 1,
        "samples": [],
    }],
}
infra_row = build_status_rows(infra_report, {})[0]
assert infra_row["status"] == "HARNESS/ENV BLOCKED", infra_row
assert infra_row["repairEligible"] is False, infra_row
assert infra_row["brainCheckRequired"] is True, infra_row

assert rows["carried-green"]["status"] == "FULL OK"
assert rows["carried-green"]["testedThisRun"] is False

md = render(report, run_id="123", sha="abcdef0123456789", history=history, baseline=baseline, candidate_evidence=candidate_evidence, provider_overrides=provider_overrides, waf_browser_evidence=waf_browser_evidence)
assert "🟢 **FULL OK**" in md
assert "🟡 **PARTIAL OK**" in md
assert "🟦 **CANDIDATE OK**" in md
assert "🔹 **PROOF REFRESH REQUIRED**" in md
assert "🟪 **ROUTE PROVEN**" in md
assert "3 live routes / movie" in md
assert "🔵 **NO PROOF**" in md
assert "🟣 **CHAIN REACHED**" in md
assert "🟧 **HARNESS MISMATCH**" in md
assert "🟤 **PROVIDER NETWORK BLOCKED**" in md
assert "🟠 **PROVIDER JS BROKEN**" in md
assert "**no-proof**" in md
assert "provider_network_zero_result" in md
assert "Corpus progress" in md
assert "Evidence depth" in md
assert "Harness transport" in md
assert "Candidate proof" in md
assert "Route proof" in md
assert "CANDIDATE OK preserves verified playback from an unpublished repair/reconstruction candidate" in md
assert "PARTIAL OK still requires at least one verified playable lane" in md
assert "Repair eligibility is the intersection of runtime status and provider address/backend authority" in md
assert "Authority" in md
assert "carried" in md
assert "run 123" in md
assert "SHA abcdef012345" in md
assert "Symptomatic providers: **7**" in md
assert "automated repair queue: **6**" in md
assert "harness mismatch: **1**" in md
assert "environment blocked: **0**" in md

# A GitHub-hosted browser challenge that remains unresolved is still an
# environment/harness state, not proof that provider JS is broken.
blocked_report = {
    "provider_count": 1,
    "rows": [{
        "provider_id": "blocked-waf",
        "semantic_type": "movie",
        "status": "no_streams",
        "verified": 0,
        "contradictions": 0,
        "debug_stage": "provider_waf_challenge",
        "sample_count": 1,
    }],
}
blocked = build_status_rows(
    blocked_report,
    {},
    waf_browser_evidence={"rows": [{
        "provider": "blocked-waf",
        "outcome": "browser_challenge_persisted",
    }]},
)[0]
assert blocked["status"] == "HARNESS/ENV BLOCKED", blocked
assert blocked["repairEligible"] is False, blocked

# Harness transport classification preserves the broad census status while
# telling Brain which representative-client experiment should happen next.
transport_evidence = {
    "rows": [
        {
            "provider": "native-ok",
            "lane": "movie",
            "outcome": "browser_content_reached",
            "clientProfileMatrix": [
                {"profile": "nuvio-tv-ua-browser", "outcome": "browser_timeout"},
            ],
            "okHttpJvmProfile": {"outcome": "okhttp_jvm_content_reached"},
            "directHttpProfile": {"outcome": "direct_http_content_reached"},
        },
        {
            "provider": "browser-only",
            "lane": "anime",
            "outcome": "browser_content_reached",
            "clientProfileMatrix": [
                {"profile": "nuvio-tv-ua-browser", "outcome": "browser_content_reached"},
            ],
            "okHttpJvmProfile": {"outcome": "okhttp_jvm_challenge_persisted"},
            "directHttpProfile": {"outcome": "direct_http_challenge_persisted"},
        },
        {
            "provider": "native-maybe",
            "lane": "tv",
            "outcome": "browser_challenge_persisted",
            "clientProfileMatrix": [
                {"profile": "nuvio-tv-ua-browser", "outcome": "browser_inconclusive"},
            ],
            "okHttpJvmProfile": {"outcome": "okhttp_jvm_inconclusive"},
            "directHttpProfile": {"outcome": "direct_http_challenge_persisted"},
        },
        {
            "provider": "all-blocked",
            "lane": "movie",
            "outcome": "browser_challenge_persisted",
            "clientProfileMatrix": [
                {"profile": "nuvio-tv-ua-browser", "outcome": "browser_challenge_persisted"},
            ],
            "okHttpJvmProfile": {"outcome": "okhttp_jvm_challenge_persisted"},
            "directHttpProfile": {"outcome": "direct_http_challenge_persisted"},
        },
    ]
}
assert harness_transport_diagnostic(transport_evidence, "native-ok")["classification"] == "native-policy-reachable"
assert harness_transport_diagnostic(transport_evidence, "browser-only")["classification"] == "browser-profile-only"
assert harness_transport_diagnostic(transport_evidence, "native-maybe")["classification"] == "native-policy-inconclusive"
assert harness_transport_diagnostic(transport_evidence, "all-blocked")["classification"] == "github-all-transports-challenged"

native_report = {
    "provider_count": 1,
    "rows": [{
        "provider_id": "native-ok",
        "semantic_type": "movie",
        "status": "no_streams",
        "verified": 0,
        "contradictions": 0,
        "debug_stage": "provider_waf_challenge",
        "sample_count": 1,
    }],
}
native_row = build_status_rows(
    native_report,
    {},
    waf_browser_evidence=transport_evidence,
)[0]
assert native_row["status"] == "HARNESS MISMATCH", native_row
assert native_row["harnessTransportClass"] == "native-policy-reachable", native_row
assert "NuvioTV-like/native transport" in native_row["action"], native_row
assert native_row["repairEligible"] is False, native_row

# Authority is an independent prerequisite for automated Repair. A provider may
# remain evidence-symptomatic/ROUTE PROVEN while Domain/lifecycle blocks Repair.
authority_status = {
    "providers": [
        {
            "provider": "route",
            "action": "REDISCOVER_SEARCH",
            "repairEligible": False,
            "confidence": "low",
            "authorityClass": "unproven-direct-candidate",
            "reasons": ["direct_candidate_unproven", "search_supplement_only"],
        },
        {
            "provider": "broken",
            "action": "KEEP_ROUTE_AUTHORITY",
            "repairEligible": True,
            "confidence": "high",
            "authorityClass": "hub-or-redirect",
            "reasons": ["authoritative_route_source"],
        },
        {
            "provider": "waf",
            "action": "KEEP_DISABLED",
            "repairEligible": False,
            "confidence": "terminal",
            "authorityClass": "disabled",
            "reasons": ["manual_off_test"],
        },
    ]
}
authority_rows = {
    row["provider"]: row
    for row in build_status_rows(
        report,
        history,
        baseline,
        candidate_evidence,
        provider_overrides,
        waf_browser_evidence,
        authority_status,
    )
}
assert authority_rows["route"]["status"] == "ROUTE PROVEN", authority_rows["route"]
assert authority_rows["route"]["statusRepairEligible"] is True, authority_rows["route"]
assert authority_rows["route"]["authorityRepairEligible"] is False, authority_rows["route"]
assert authority_rows["route"]["repairEligible"] is False, authority_rows["route"]
assert authority_rows["route"]["authorityAction"] == "REDISCOVER_SEARCH", authority_rows["route"]
assert "rediscovery required before Repair" in authority_rows["route"]["action"], authority_rows["route"]
assert authority_rows["broken"]["repairEligible"] is True, authority_rows["broken"]
assert authority_rows["waf"]["status"] == "DISABLED", authority_rows["waf"]
assert authority_rows["waf"]["brainCheckRequired"] is False, authority_rows["waf"]
assert authority_rows["waf"]["authorityRepairEligible"] is False, authority_rows["waf"]
assert authority_rows["waf"]["authorityAction"] == "KEEP_DISABLED", authority_rows["waf"]
assert "keep disabled" in authority_rows["waf"]["action"], authority_rows["waf"]

authority_md = render(
    report,
    run_id="124",
    sha="abcdef0123456789",
    history=history,
    baseline=baseline,
    candidate_evidence=candidate_evidence,
    provider_overrides=provider_overrides,
    waf_browser_evidence=waf_browser_evidence,
    authority_status=authority_status,
)
assert "lifecycle disabled: **1**" in authority_md, authority_md
assert "authority rediscovery: **1**" in authority_md, authority_md
assert "REDISCOVER_SEARCH / unproven-direct-candidate / blocked" in authority_md, authority_md
assert "KEEP_DISABLED / disabled / blocked" in authority_md, authority_md

# Legacy carried green rows are reconciled against their own latest verdict.
# They cannot remain FULL/PARTIAL OK when the latest stored lane says failure.
carried_inconsistent = {
    "providers": [
        {
            "provider": "carried-network-green",
            "status": "FULL OK",
            "color": "🟢",
            "declaredLanes": ["anime"],
            "currentVerifiedLanes": ["anime"],
            "historicalProof": [],
            "candidateProof": [],
            "routeProof": ["1 live routes / anime"],
            "latestLaneVerdicts": ["anime=no_streams/provider_network_http_error"],
            "dominantIssue": "provider_network_http_error",
            "searchProgress": ["anime: retained"],
            "evidenceDepth": ["anime=none"],
            "harnessTransportClass": "not-applicable",
            "action": "protect + replay retained proof",
            "brainCheckRequired": False,
            "repairEligible": False,
            "testedThisRun": True,
        },
        {
            "provider": "carried-waf-green",
            "status": "FULL OK",
            "color": "🟢",
            "declaredLanes": ["anime"],
            "currentVerifiedLanes": ["anime"],
            "historicalProof": [],
            "candidateProof": [],
            "routeProof": ["1 live routes / anime"],
            "latestLaneVerdicts": ["anime=no_streams/provider_waf_challenge"],
            "dominantIssue": "provider_waf_challenge",
            "searchProgress": ["anime: retained"],
            "evidenceDepth": ["anime=none"],
            "harnessTransportClass": "browser-profile-only",
            "action": "protect + replay retained proof",
            "brainCheckRequired": False,
            "repairEligible": False,
            "testedThisRun": True,
        },
    ]
}
carried_route_overrides = {
    "provider_patches": {
        "carried-network-green": {
            "live_route_gate": {
                "completion_state": "declared-types-qualified",
                "required_types": ["anime"],
                "validated_types": ["anime"],
                "missing_types": [],
                "live_validated_route_count": 1,
                "provider_request_count": 1,
            }
        }
    }
}
carried_rows = {
    row["provider"]: row
    for row in build_status_rows(
        {"provider_count": 0, "rows": []},
        {},
        carried_inconsistent,
        {},
        carried_route_overrides,
        {"rows": [{"provider": "carried-waf-green", "outcome": "browser_content_reached"}]},
        {},
    )
}
assert carried_rows["carried-network-green"]["status"] == "ROUTE PROVEN", carried_rows
assert carried_rows["carried-network-green"]["currentVerifiedLanes"] == [], carried_rows
assert carried_rows["carried-network-green"]["reconciledFromCarriedGreen"] is True, carried_rows
assert carried_rows["carried-waf-green"]["status"] == "HARNESS MISMATCH", carried_rows
assert carried_rows["carried-waf-green"]["repairEligible"] is False, carried_rows

# A previously proven fixture that is explicitly replayed and now returns a
# clean zero is a provider regression, not NO PROOF.
regression_report = {
    "provider_count": 1,
    "rows": [{
        "provider_id": "reg",
        "semantic_type": "movie",
        "status": "no_streams",
        "verified": 0,
        "contradictions": 0,
        "debug_stage": "provider_network_zero_result",
        "sample_count": 1,
        "samples": [{
            "fixture": {"slug": "known", "tmdbId": "1", "mediaType": "movie"},
            "status": "no_streams",
            "debug_stage": "provider_network_zero_result",
        }],
    }],
}
regression_history = {
    "providers": {
        "reg": {"lanes": {"movie": {"proofs": [{
            "fixture": {"slug": "known", "tmdbId": "1", "mediaType": "movie"}
        }]}}}
    }
}
row = build_status_rows(regression_report, regression_history)[0]
assert row["status"] == "REGRESSION PROVIDER", row


# Real DATA regression guard: these providers previously appeared as NO PROOF
# even though their provider-local live route gates already covered every
# declared semantic lane. Preserve that distinction across renderer refactors.
actual_overrides = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
route_proven_real_provider_ids = {
    "4khdhub": {"movie", "tv"},
    "animetsu": {"anime"},
}
for pid, expected_lanes in route_proven_real_provider_ids.items():
    patch = actual_overrides["provider_patches"][pid]
    gate = patch["live_route_gate"]
    assert gate["completion_state"] == "declared-types-qualified", (pid, gate)
    assert set(gate["required_types"]) == expected_lanes, (pid, gate)
    assert set(gate["validated_types"]) == expected_lanes, (pid, gate)
    assert gate.get("missing_types") == [], (pid, gate)
    assert int(gate.get("live_validated_route_count") or 0) > 0, (pid, gate)

# Offline/WAF-limited activation is execution authority, not a fabricated
# live route proof. ShowBox intentionally carries an identity-aware learned
# route and the live_unverified capability marker without live_route_gate.
showbox_patch = actual_overrides["provider_patches"]["showbox"]
showbox_capability = actual_overrides["provider_capabilities"]["showbox"]
assert showbox_capability["validation"] == "bulk_offline_contract_live_unverified"
assert showbox_patch.get("live_route_gate") is None
assert any("{query}" in str(route) for route in showbox_patch.get("learned_routes") or [])

print("provider census status/state-machine markdown contract passed")


# Report schema v3 separates the current raw evidence from carried aggregate
# health. A green scoped run can still have zero fresh positive observations.
from summarize_current_census import summarize

scope_raw = {
    "resolved_scope": "unresolved", "provider_count": 2,
    "verified_provider_count": 0, "verified_providers": [],
    "accepted_playable_provider_count": 0, "accepted_playable_providers": [],
}
scope_state = {"runId": "123", "triggerSha": "fixture-sha", "providers": [
    {"provider": "carried-full", "status": "FULL OK", "testedThisRun": False},
    {"provider": "carried-partial", "status": "PARTIAL OK", "testedThisRun": False},
    {"provider": "tested-retained", "status": "FULL OK", "testedThisRun": True},
    {"provider": "unresolved", "status": "NO PROOF", "testedThisRun": True},
]}
summary = summarize(scope_raw, scope_state, run_id=123, sha="fixture-sha")
assert summary["schemaVersion"] == 3
assert summary["operationalOkCount"] == 3
assert summary["testedProviderCount"] == 2
assert summary["stateTestedProviderCount"] == 2
assert summary["rawMinusStateTestedCount"] == 0
assert summary["freshOperationalProviderCount"] == 0
assert summary["freshOperationalAcceptanceReached"] is False
assert summary["verifiedProviderCount"] == summary["acceptedPlayableProviderCount"] == 0
assert summary["carriedOperationalProviderCount"] == 2
assert summary["operationalWithoutCurrentVerifiedCount"] == 3
assert summary["acceptanceReached"] is True and "carried" in summary["acceptanceBasis"]
fresh_raw = {**scope_raw, "verified_provider_count": 1, "verified_providers": ["tested-retained"],
             "accepted_playable_provider_count": 1, "accepted_playable_providers": ["tested-retained"]}
fresh = summarize(fresh_raw, scope_state, run_id=123, sha="fixture-sha")
assert fresh["verifiedProviderCount"] == fresh["acceptedPlayableProviderCount"] == 1
assert fresh["operationalWithoutCurrentVerifiedCount"] == 2
assert fresh["freshOperationalProviders"] == ["tested-retained"]
assert fresh["freshOperationalAcceptanceReached"] is False
for identity, outside, unmarked in (
    ("carried-full", [], ["carried-full"]),
    ("outside-ledger", ["outside-ledger"], []),
):
    different_scope = summarize(
        {**fresh_raw, "verified_providers": [identity], "accepted_playable_providers": [identity]},
        scope_state, run_id=123, sha="fixture-sha",
    )
    assert different_scope["verifiedProviderCount"] == 1
    assert different_scope["freshOperationalProviderCount"] == 0
    assert different_scope["verifiedOutsideStateProviders"] == outside
    assert different_scope["verifiedWithoutStateTestMarkerProviders"] == unmarked
different_count = summarize({**scope_raw, "provider_count": 3}, scope_state, run_id=123, sha="fixture-sha")
assert different_count["testedProviderCount"] == 3
assert different_count["stateTestedProviderCount"] == 2
assert different_count["rawMinusStateTestedCount"] == 1
for invalid in ({**scope_raw, "verified_provider_count": 1},
                {**scope_raw, "accepted_playable_providers": ["invented"]}):
    try:
        summarize(invalid, scope_state, run_id=123, sha="fixture-sha")
    except ValueError:
        pass
    else:
        raise AssertionError("inconsistent current evidence accepted")
try:
    summarize(scope_raw, scope_state, run_id=123, sha="wrong")
except ValueError:
    pass
else:
    raise AssertionError("inconsistent census SHA accepted")
print("Current census fresh-versus-retained summary contract passed")


# A new census must not erase last Repair activity or reinterpret it as proof.
from render_provider_census_status import historical_repair_attempt, repair_attempt_notice
from render_provider_census_status_from_state import render as render_state

fast = {"repairRunId": "old-attempt", "sourceCensusRunId": "old-census",
        "selectedProviders": ["example"], "candidateProviders": [], "validatedProviders": [],
        "learnHandoffProviders": ["example"], "brainAcceptedRepairCount": 0,
        "brainNoProgressReason": "experiment_exhausted", "publicationAllowed": False}
attempt = historical_repair_attempt({}, fast)
assert attempt["runId"] == "old-attempt" and attempt["validatedProviders"] == []
assert attempt["sourceCensusRunId"] == "old-census"
assert historical_repair_attempt({}, {"repairRunId": "malformed"}) == {}
canonical = {**attempt, "runId": "canonical-force"}
assert historical_repair_attempt({"lastRepairAttempt": canonical}, fast) == canonical
notice = repair_attempt_notice(attempt, "new-census")
assert "source census old-census; historical attempt, not current census proof" in notice
assert "validated **0**" in notice
state = {"runId": "new-census", "triggerSha": "new-sha", "providers": [],
         "repairQueue": [], "lastRepairAttempt": attempt}
assert notice in render_state(state)
assert state["repairQueue"] == [] and state["providers"] == []
print("Historical Repair attempt reporting provenance passed")

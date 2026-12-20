#!/usr/bin/env python3
"""Render PROVIDER_CENSUS_STATUS.md from the already-authoritative census state.

Unlike the full census renderer this module does not interpret probe results.
It is safe for transport-only overlays: provider proof depth and queue membership
have already been decided by Repair/merge_waf_census_transport.py.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import render_provider_census_status as census
from provider_blocker_taxonomy import (
    ACTIONABLE_BLOCKER_CLASSES,
    BLOCKER_CLASSES,
    blocker_counts,
    blocker_queues,
    classify_provider,
)

STATUS_ORDER = [
    "FULL OK",
    "PARTIAL OK",
    "CANDIDATE OK",
    "PROOF REFRESH REQUIRED",
    "ROUTE PROVEN",
    "CHAIN REACHED",
    "NO PROOF",
    "HARNESS MISMATCH",
    "CLIENT TRANSPORT GAP",
    "HARNESS/ENV BLOCKED",
    "PROVIDER NETWORK BLOCKED",
    "PROVIDER JS BROKEN",
    "PROVIDER JS FULLY BROKEN",
    "REGRESSION PROVIDER JS",
    "REGRESSION PROVIDER",
    "DISABLED",
]


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def joined(value: object) -> str:
    if not isinstance(value, list) or not value:
        return "—"
    rows = [str(item).strip() for item in value if str(item).strip()]
    return "; ".join(rows) if rows else "—"


def cell(value: object) -> str:
    text = str(value or "—").strip() or "—"
    return text.replace("|", "\\|").replace("\n", " ")



def current_residential_attempt(state: dict[str, Any]) -> dict[str, Any]:
    current = state.get("residentialExitNodeLastAttempt")
    if isinstance(current, dict):
        return current
    historical = state.get("residentialExitNodeEvidence")
    return historical if isinstance(historical, dict) else {}


def residential_probe_cell(state: dict[str, Any], row: dict[str, Any]) -> str:
    residential = current_residential_attempt(state)
    status = str(row.get("status") or "")
    if status not in census.ENVIRONMENT_ONLY_STATES:
        return "—"
    if not isinstance(residential, dict) or residential.get("enabled") is not True:
        return "—"
    if residential.get("available") is not True:
        return "⚠️ unavailable · GitHub-only"
    transport = str(row.get("harnessTransportClass") or "")
    if transport.startswith("residential-exit-"):
        return "✅ compared"
    return "residential available · no matched lane"



def residential_replay_cell(row: dict[str, Any]) -> str:
    replay_class = str(row.get("residentialProviderReplayClass") or "").strip()
    if not replay_class:
        return "—"
    if row.get("residentialProviderReplayPromoted") is True:
        lanes = joined(row.get("currentVerifiedLanes"))
        return f"✅ {replay_class}" + (f" · {lanes}" if lanes else "")
    return replay_class


def network_differential_cell(row: dict[str, Any]) -> str:
    if str(row.get("status") or "") != "PROVIDER NETWORK BLOCKED":
        return "—"
    value = str(row.get("networkDifferentialClass") or "").strip()
    return value or "not compared"


def transport_status_notice(providers):
    transport_states = {"HARNESS MISMATCH", "CLIENT TRANSPORT GAP", "HARNESS/ENV BLOCKED", "PROVIDER NETWORK BLOCKED"}
    rows = [row for row in providers if row.get("status") in transport_states]
    tested = sum(row.get("testedThisRun") is True for row in rows)
    blocked = sum(row.get("authorityRepairEligible") is False for row in rows)
    return (
        f"Transport-status rows (not dispatch queues): **{len(rows)}** · "
        f"census-tested: **{tested}** · carried: **{len(rows) - tested}** · "
        f"authority-blocked: **{blocked}**. "
        "Queue counts exclude authority-blocked providers; carried rows are not fresh transport tests."
    )


def archived_product_scope(providers: list[dict[str, Any]]) -> set[str]:
    """Mark old observations of retired institutions as historical only.

    Do NOT subtract a number from an old census or invent a new run/SHA.
    The live provider catalogue is authoritative for membership, while the
    historical census remains an immutable source-pinned diagnostic.
    """
    root = Path(__file__).resolve().parents[1]
    policy_path = root / "provider-exclusion-policy.json"
    catalog_path = root / "provider_catalog.json"
    if not policy_path.is_file() or not catalog_path.is_file():
        return set()
    policy = load(policy_path)
    catalog = load(catalog_path)
    retired = {
        str(row.get("id") or "").strip().casefold().replace("_", "-")
        for row in policy.get("providers") or [] if isinstance(row, dict)
    }
    current = {
        str(row.get("canonicalId") or "").strip().casefold().replace("_", "-")
        for row in catalog.get("providers") or [] if isinstance(row, dict)
    }
    if policy.get("reentryAllowed") is not False:
        raise ValueError("non-provider retirement policy must remain fail-closed")
    violation = retired & current
    if violation:
        raise ValueError("retired institutional source re-entered active catalogue: "
                         + ",".join(sorted(violation)))
    return {
        str(row.get("provider") or "").strip().casefold().replace("_", "-")
        for row in providers
        if str(row.get("provider") or "").strip().casefold().replace("_", "-") in retired
    }


def render(state: dict[str, Any]) -> str:
    counts = state.get("counts") if isinstance(state.get("counts"), dict) else {}
    providers = [row for row in state.get("providers") or [] if isinstance(row, dict)]
    for row in providers:
        row.update(classify_provider(row.get("provider"), row))
    blockers = blocker_counts(providers)
    blocked_queues = blocker_queues(providers)
    blocker_summary = " · ".join(
        f"{BLOCKER_CLASSES[key]['emoji']} {count} {BLOCKER_CLASSES[key]['label']}"
        for key, count in blockers.items()
        if key != "none" and count
    )
    blocker_queue_total = sum(len(values) for values in blocked_queues.values())
    retired_in_census = archived_product_scope(providers)
    rank = {status: index for index, status in enumerate(STATUS_ORDER)}
    providers.sort(key=lambda row: (
        rank.get(str(row.get("status") or ""), len(rank)),
        str(row.get("provider") or ""),
    ))

    count_parts = []
    for status in STATUS_ORDER:
        count = int(counts.get(status) or 0)
        if count <= 0:
            continue
        emoji = census.STATUS_META.get(status, ("⚪", ""))[0]
        count_parts.append(f"{emoji} {count} {status}")
    for status in sorted(set(counts) - set(STATUS_ORDER)):
        count = int(counts.get(status) or 0)
        if count > 0:
            emoji = census.STATUS_META.get(status, ("⚪", ""))[0]
            count_parts.append(f"{emoji} {count} {status}")

    media_evidence = state.get("mediaEvidence") if isinstance(state.get("mediaEvidence"), dict) else {}
    media_notice = (
        f"Media-response tier (manifest-enabled, last observed, NOT native playback): "
        f"**{media_evidence.get('mediaResponseFullOkCount', '?')} FULL OK** · "
        f"**{media_evidence.get('mediaResponsePartialOkCount', '?')} PARTIAL OK**; "
        f"latest-census media-positive **{media_evidence.get('mediaLatestSourcePositiveCount', media_evidence.get('mediaResponseFreshCount', '?'))}** · "
        f"historical-only media-positive **{media_evidence.get('mediaHistoricalOnlyPositiveCount', media_evidence.get('mediaResponseCarriedCount', '?'))}**. "
        f"Production manifest-enabled providers with last-observed media: "
        f"**{media_evidence.get('mediaPositiveCount')}**; "
        f"identity proof pending: **{media_evidence.get('mediaIdentityPendingCount')}**; "
        f"manifest-enabled FULL OK: **{media_evidence.get('manifestEnabledFullOkCount')}**. "
        f"Non-disabled Census positive (including off-manifest): "
        f"**{media_evidence.get('censusNonDisabledMediaPositiveCount')}**. "
        "This is last-observed diagnostic evidence, not newly repaired or native-decoded media."
        if media_evidence.get("scope") == "last-observed-production-manifest-active-provider-lanes"
        else ""
    )
    run_id = str(state.get("runId") or "unknown")
    sha = str(state.get("triggerSha") or "unknown")
    transport_run = str(state.get("harnessEvidenceRunId") or "")
    evidence_line = f"Evidence authority: Repair census run {run_id} · SHA {sha[:12]}"
    if transport_run:
        evidence_line += f" · transport overlay {transport_run}"

    harness_mismatch_queue = state.get("harnessMismatchQueue")
    if not isinstance(harness_mismatch_queue, list):
        harness_mismatch_queue = [
            str(row.get("provider") or "")
            for row in providers
            if str(row.get("status") or "") == "HARNESS MISMATCH"
            and row.get("authorityRepairEligible") is not False
        ]
    client_transport_gap_queue = state.get("clientTransportGapQueue")
    if not isinstance(client_transport_gap_queue, list):
        client_transport_gap_queue = [
            str(row.get("provider") or "")
            for row in providers
            if str(row.get("status") or "") == "CLIENT TRANSPORT GAP"
            and row.get("authorityRepairEligible") is not False
        ]
    environment_blocked_queue = state.get("environmentBlockedQueue")
    if not isinstance(environment_blocked_queue, list):
        environment_blocked_queue = [
            str(row.get("provider") or "")
            for row in providers
            if str(row.get("status") or "") == "HARNESS/ENV BLOCKED"
            and row.get("authorityRepairEligible") is not False
        ]

    residential = current_residential_attempt(state)
    historical_residential = state.get("residentialExitNodeEvidence") if isinstance(state.get("residentialExitNodeEvidence"), dict) else {}
    residential_notice = ""
    attempt_notice = census.repair_attempt_notice(census.historical_repair_attempt(state), run_id)
    if residential.get("enabled") is True:
        if residential.get("available") is True:
            residential_notice = "Residential harness: **available** · private exit compared where matched."
        else:
            retained = " · prior residential evidence retained for history only" if historical_residential.get("available") is True else ""
            residential_notice = "⚠️ Residential harness: **unavailable on latest attempt** · this overlay used GitHub-hosted transport only" + retained + "."

    # Retained positive proofs are valuable but not new verification on this
    # census SHA. A FULL row carried from history must never be presented as
    # if the current run independently decoded its media.
    full_rows = [row for row in providers if row.get("status") == "FULL OK"]
    partial_rows = [row for row in providers if row.get("status") == "PARTIAL OK"]
    fresh_full = sum(row.get("testedThisRun") is True for row in full_rows)
    fresh_partial = sum(row.get("testedThisRun") is True for row in partial_rows)
    freshness_line = (
        "Strict Repair identity-proof source freshness (not native playback): "
        "FULL status rows source-tested **"
        + str(fresh_full) + "/" + str(len(full_rows))
        + "** · PARTIAL status rows source-tested **"
        + str(fresh_partial) + "/" + str(len(partial_rows))
        + "**. These counts describe the **strict Repair status**, not the "
          "independent media-response tiers above; all strict FULL/PARTIAL rows "
          "not tested by this source are **carried historical identity evidence**. "
          "No network-source count is proof of correct native decoded playback."
    )

    superseded_notice = (
        "> **CENSUS HISTORIQUE — PÉRIMÈTRE SUPERSÉDÉ.** Le rapport source "
        + str(run_id) + " / " + sha[:12] + " inclut des institutions retirées "
        + "(" + ", ".join(sorted(retired_in_census)) + "). "
        + "Ses effectifs, notamment FULL OK, décrivent uniquement cette ancienne photographie : "
        + "**ils ne sont pas les compteurs actuels de production.** "
        + "Les entités archivées sont hors du catalogue et des files Repair/Learning. "
        + "Attendre un nouveau census source-pinned avant d'afficher un compteur FULL OK corrigé."
    ) if retired_in_census else ""
    lines = [
        "# NiakVIO Provider Census Status",
        "",
        "> Auto-generated from automation/provider-census-status.json. Probe interpretation belongs to Repair; WAF overlays are transport-only.",
        *([superseded_notice, ""] if superseded_notice else []),
        "",
        *(
            [
                "Observed media-response Census (manifest-enabled, source-level; NOT native playback): **"
                + str(media_evidence.get("mediaResponseFullOkCount", "?"))
                + " FULL OK · "
                + str(media_evidence.get("mediaResponsePartialOkCount", "?"))
                + " PARTIAL OK**; latest-census media-positive **"
                + str(media_evidence.get("mediaLatestSourcePositiveCount", media_evidence.get("mediaResponseFreshCount", "?")))
                + "** · historical-only media-positive **"
                + str(media_evidence.get("mediaHistoricalOnlyPositiveCount", media_evidence.get("mediaResponseCarriedCount", "?")))
                + "**. Repair diagnosis is reported separately."
            ]
            if media_evidence.get("scope") == "last-observed-production-manifest-active-provider-lanes"
            else []
        ),
        "Latest provider Repair diagnostic statuses: **" + " · ".join(count_parts) + f"** across **{len(providers)} providers**.",
        evidence_line + ".",
        freshness_line,
        *([attempt_notice] if attempt_notice else []),
        f"Symptomatic providers: **{len(state.get('symptomaticProviders') or [])}** · automated repair queue: **{len(state.get('repairQueue') or [])}** · lifecycle disabled: **{len(state.get('lifecycleDisabledQueue') or [])}** · authority rediscovery: **{len(state.get('authorityRediscoveryQueue') or [])}** · harness/environment queue: **{len(set(harness_mismatch_queue + client_transport_gap_queue + environment_blocked_queue))}** · harness mismatch: **{len(harness_mismatch_queue)}** · client transport gap: **{len(client_transport_gap_queue)}** · environment blocked: **{len(environment_blocked_queue)}** · classified blockers: **{sum(count for key, count in blockers.items() if key != 'none')}** · Brain blocker queues: **{blocker_queue_total}**.",
        f"Blocking layers (routing only, not playback proof): **{blocker_summary or 'none classified'}**.",
        transport_status_notice(providers),
        *([media_notice] if media_notice else []),
        *([residential_notice] if residential_notice else []),
        "",
        "## Status semantics",
        "",
    ]
    for status in STATUS_ORDER:
        if status not in census.STATUS_META:
            continue
        emoji, description = census.STATUS_META[status]
        lines.append(f"- {emoji} **{status}** — {description}.")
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
        "**Important:** browser/OkHttp reachability is transport evidence only. It never promotes playback status and never authorizes provider-code mutation by itself. "
        "Media-response PARTIAL OK reports at least one retained media response, including identity-pending or mixed-lane providers; it does not change the Repair diagnostic, currentVerifiedLanes, activation or native decoder proof.",
        "",
        "| Provider | Status | Run | Declared lanes | Verified lanes | Media observed lanes | Identity pending lanes | Latest-census media lanes | Retained proof | Candidate proof | Route proof | Authority | Corpus progress | Evidence depth | Harness transport | Residential probe | Residential replay | Network differential | Latest lane verdicts | Dominant issue | Next action | Media response tier | Blocker layer |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ])
    for row in providers:
        status = str(row.get("status") or "")
        is_retired = str(row.get("provider") or "").strip().casefold().replace("_", "-") in retired_in_census
        emoji = "⚪" if is_retired else str(row.get("color") or census.STATUS_META.get(status, ("⚪", ""))[0])
        display_status = "ARCHIVÉ — historique " + status if is_retired else status
        blocker = (
            f"{row.get('blockerLabel')} → {row.get('blockerHandler')}"
            if row.get("blockerHandler") and status != "DISABLED" else "—"
        )
        lines.append("| " + " | ".join([
            f"**{cell(row.get('provider'))}**",
            f"{emoji} **{cell(display_status)}**",
            "tested" if row.get("testedThisRun") is True else "carried",
            cell(joined(row.get("declaredLanes"))),
            cell(joined(row.get("currentVerifiedLanes"))),
            cell(joined(row.get("mediaPositiveLanes"))),
            cell(joined(row.get("identityPendingLanes"))),
            cell(joined(row.get("mediaLatestPositiveLanes"))),
            cell(joined(row.get("historicalProof"))),
            cell(joined(row.get("candidateProof"))),
            cell(joined(row.get("routeProof"))),
            cell(
                f"{row.get('authorityAction') or 'UNCLASSIFIED'} / {row.get('authorityClass') or 'unclassified'}"
                + (" / blocked" if row.get("authorityRepairEligible") is False else "")
            ),
            cell(joined(row.get("searchProgress"))),
            cell(joined(row.get("evidenceDepth"))),
            cell(row.get("harnessTransportClass") or "—"),
            cell(residential_probe_cell(state, row)),
            cell(residential_replay_cell(row)),
            cell(network_differential_cell(row)),
            cell(joined(row.get("latestLaneVerdicts"))),
            cell(row.get("dominantIssue") or "none"),
            cell(row.get("action") or "—"),
            cell(row.get("mediaResponseTier") or census.media_response_tier(row)),
            cell(blocker),
        ]) + " |")
    lines.extend([
        "",
        "Playback/route/candidate/history depth is owned by the latest Repair census. Harness transport overlays may refine providers already in the environment queue; exact failed-route network differentials are annotations only. The strict Repair FULL/PARTIAL diagnostic labels require independent media response and identity matches without contradictions. The separate last-observed media response tier can show PARTIAL OK without identity proof and never changes Repair queues. Actual product-functional certification additionally requires correct content and decoded moving video on the official native client; an HTTP 200 or player URL alone never proves that.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    state = load(args.status)
    summary_path = args.status.with_name("provider-fast-repair-summary.json")
    if not census.historical_repair_attempt(state) and summary_path.is_file():
        attempt = census.historical_repair_attempt(state, load(summary_path))
        if attempt:
            state = {**state, "lastRepairAttempt": attempt}
    text = render(state)
    args.output.write_text(text, encoding="utf-8")
    print(f"FIELD_PROVIDER_CENSUS_STATE_MARKDOWN output={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

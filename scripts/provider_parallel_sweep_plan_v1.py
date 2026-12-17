#!/usr/bin/env python3
"""Plan deterministic parallel Provider sweeps without conflating tested and green.

Selection authority:
- the current active Global + France-only projection union defines the executable sweep catalogue;
- provider-repair-skip.json contains only already accepted green providers;
- provider-sweep-recent-v1.json prevents immediate duplicate automatic work but
  does not declare anything healthy;
- provider-repair-learn-handoff-v1.json marks residual repair work owned by LEARN;
- provider-fast-trigger.json may provide explicitProviders for one-off repair
  revalidation and regressionGuardProviders for deliberate green revalidation.

Explicit repair requests still respect the accepted-green skip set. Regression
guards intentionally bypass it: their purpose is to prove that known-good
providers have not regressed after shared runtime changes.

The planner partitions selected providers into bounded batches. It performs no
network work and never changes provider state.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from current_provider_scope import projection_active_provider_ids, projection_active_provider_rows
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKIP = ROOT / "automation" / "provider-repair-skip.json"
RECENT = ROOT / "automation" / "provider-sweep-recent-v1.json"
TRIGGER = ROOT / "automation" / "provider-fast-trigger.json"
LEARN_HANDOFF = ROOT / "automation" / "provider-repair-learn-handoff-v1.json"
CENSUS = ROOT / "automation" / "provider-census-status.json"
AUDIT_44 = ROOT / "docs" / "audits" / "NIAKVIO_PROVIDER_JS_REPAIR_AUDIT_2026-12-16.md"


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: object required")
    return value


def unique(values: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in values:
        provider = cid(raw)
        if provider and provider not in seen:
            out.append(provider)
            seen.add(provider)
    return out


def catalogue() -> list[str]:
    rows = projection_active_provider_rows()
    ids = [cid(row.get("id")) for row in rows if isinstance(row, dict) and cid(row.get("id"))]
    expected = projection_active_provider_ids()
    if not ids or len(ids) != len(set(ids)):
        raise SystemExit(f"provider executable scope must contain unique ids, got {len(ids)}/{len(set(ids))}")
    if set(ids) != expected:
        raise SystemExit(
            "provider executable projection mismatch "
            f"missing={sorted(expected-set(ids))} extra={sorted(set(ids)-expected)}"
        )
    return ids




def audit_44_cohort(ids: list[str], green: set[str], limit: int) -> dict[str, Any]:
    """Current causal-family source-probe scope for the exact audited 44.

    Preserve the static audit as a historical membership list, NOT fresh
    provider status. The latest status ledger determines whether a source
    needs probing or the client/network/harness owns the next action.
    Route-positive and regressed active providers remain in source exploration.
    No source proof grants media playback or publication authority.
    """
    if not AUDIT_44.is_file() or not CENSUS.is_file():
        raise ValueError("audit-44 source or current census missing")
    audited: dict[str, tuple[str, str]] = {}
    for line in AUDIT_44.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| [\u0060"):
            continue
        historic_status = (
            "NO PROOF" if "**NO PROOF**" in line else
            "CHAIN REACHED" if "**CHAIN REACHED**" in line else ""
        )
        if not historic_status:
            continue
        parts = line.split("\u0060")
        if len(parts) < 4:
            raise ValueError("audit-44 malformed table entry")
        provider = cid(parts[1])
        family = parts[3].strip().casefold()
        if not provider or provider in audited:
            raise ValueError("audit-44 duplicate or missing provider identity")
        audited[provider] = (historic_status, family)
    if len(audited) != 44:
        raise ValueError(f"audit-44 scope drift: {len(audited)} != 44")

    census = load(CENSUS)
    states = {
        cid(row.get("provider")): row
        for row in census.get("providers") or []
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    active = set(ids)
    tasks: dict[tuple[str, str, str], list[str]] = {}
    blocked: list[dict[str, str]] = []
    for provider, (_historic_status, family) in sorted(audited.items()):
        row = states.get(provider) or {}
        current_status = str(row.get("status") or "NO CURRENT CENSUS").strip().upper()
        issue = str(row.get("dominantIssue") or "").casefold()
        if provider not in active or provider in green or current_status not in {"NO PROOF", "CHAIN REACHED", "ROUTE PROVEN", "REGRESSION PROVIDER"}:
            blocked.append({
                "provider": provider,
                "currentStatus": "DISABLED OR ABSENT" if provider not in active else current_status,
                "routeOwner": (
                    "not-executable" if provider not in active else
                    "validated-skip" if provider in green else
                    "client-transport-or-harness" if
                    any(tag in current_status for tag in
                        ("HARNESS", "NETWORK BLOCKED", "TRANSPORT GAP", "ENV BLOCKED"))
                    else "requalified-outside-audit-buckets"
                ),
            })
            continue
        cause = (
            "waf" if "waf" in issue else
            "http-error" if "http_error" in issue else
            "timeout" if "timeout" in issue else "zero-result"
        )
        tasks.setdefault((current_status, family, cause), []).append(provider)
    for members in tasks.values():
        members.sort()
    ordered: list[str] = []
    while any(tasks.values()):
        for signature in sorted(tasks, key=lambda x: (
            {"ROUTE PROVEN": 0, "REGRESSION PROVIDER": 1, "CHAIN REACHED": 2, "NO PROOF": 3}.get(x[0], 4),
            1 if x[2] == "waf" else 0,
            x[1], x[2],
        )):
            if tasks[signature]:
                ordered.append(tasks[signature].pop(0))
    cap = max(1, int(limit))
    return {
        "auditProviderCount": len(audited),
        "currentSourceCandidateCount": len(ordered),
        "currentClientOrRequalifiedCount": len(blocked),
        "blockedAuditProviders": blocked,
        "sourceCensusRunId": census.get("runId"),
        "sourceCensusSha": census.get("triggerSha"),
        "sourceProofOnly": True,
        "publicationAllowed": False,
        "ordered": ordered[:cap],
        "deferred": ordered[cap:],
    }

def plan(limit: int, batch_size: int, *, mode: str = "trigger") -> dict[str, Any]:
    ids = catalogue()
    skip_cfg = load(SKIP)
    recent_cfg = load(RECENT)
    trigger_cfg = load(TRIGGER) if TRIGGER.exists() else {}
    handoff_cfg = load(LEARN_HANDOFF) if LEARN_HANDOFF.exists() else {}

    green = {cid(value) for value in (skip_cfg.get("providers") or {}).keys() if cid(value)}
    recent = {cid(value) for value in recent_cfg.get("recentlySwept") or [] if cid(value)}
    learn_owned = {cid(value) for value in (handoff_cfg.get("providers") or {}).keys() if cid(value)}
    explicit = unique(list(trigger_cfg.get("explicitProviders") or []))
    requested_guards = unique(list(trigger_cfg.get("regressionGuardProviders") or []))

    # Explicit repair requests are operator intent and remain fail-closed.
    # Regression guards are historical positive controls: once a provider is
    # no longer active it cannot be executed by this active-only sweep and
    # must be retired from this wave without blocking unrelated current work.
    unknown_explicit = [provider for provider in explicit if provider not in ids]
    if unknown_explicit:
        raise SystemExit("unknown explicit providers: " + ",".join(unknown_explicit))
    stale_guards = [provider for provider in requested_guards if provider not in ids]
    guards = [provider for provider in requested_guards if provider in ids]

    audit_info: dict[str, Any] = {}
    if mode == "audit":
        audit_info = audit_44_cohort(ids, green, limit)
        selected = audit_info["ordered"]
        eligible = list(selected) + list(audit_info["deferred"])
        selection_mode = "audit-44-current-source-family-frontier"
    elif explicit or guards:
        selected = unique([
            *[provider for provider in explicit if provider not in green],
            *guards,
        ])
        selection_mode = "explicit-revalidation-with-regression-guards" if guards else "explicit-revalidation"
        eligible = [provider for provider in ids if provider not in green and provider not in learn_owned]
    else:
        eligible = [
            provider for provider in ids
            if provider not in green
            and provider not in recent
            and provider not in learn_owned
        ]
        selected = eligible[:limit]
        selection_mode = "automatic-next-wave"

    batches = [selected[index:index + batch_size] for index in range(0, len(selected), batch_size)]
    matrix = {
        "include": [
            {
                "batch": f"wave-{index + 1:02d}",
                "providers": " ".join(batch),
                "providerCount": len(batch),
            }
            for index, batch in enumerate(batches)
            if batch
        ]
    }
    return {
        "schemaVersion": 3,
        "selectionMode": selection_mode,
        "audit44": {key: value for key, value in audit_info.items() if key not in {"ordered", "deferred"}} if audit_info else None,
        "catalogueCount": len(ids),
        "greenSkippedCount": len(green),
        "recentSkippedCount": len(recent),
        "learnHandoffSkippedCount": len(learn_owned),
        "learnHandoffProviders": sorted(learn_owned),
        "requestedRegressionGuardProviders": requested_guards,
        "regressionGuardProviders": guards,
        "staleRegressionGuardProviders": stale_guards,
        "staleRegressionGuardCount": len(stale_guards),
        "eligibleCount": len(eligible),
        "selectedCount": len(selected),
        "batchSize": batch_size,
        "batchCount": len(matrix["include"]),
        "selectedProviders": selected,
        "matrix": matrix,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=24)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--mode", choices=("audit", "trigger"), default="audit")
    parser.add_argument("--matrix-only", action="store_true")
    args = parser.parse_args()
    limit = max(1, int(args.limit))
    batch_size = max(1, min(int(args.batch_size), 12))
    value = plan(limit, batch_size, mode=args.mode)
    if args.matrix_only:
        print(json.dumps(value["matrix"], ensure_ascii=False, separators=(",", ":")))
    else:
        print(json.dumps(value, ensure_ascii=False, indent=2))
    return 0 if value["selectedCount"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

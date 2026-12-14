#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from current_provider_scope import projection_active_provider_ids, projection_visible_provider_rows

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MATRIX = ROOT / "automation" / "provider-history-matrix.json"
DEFAULT_CANDIDATE = ROOT / "provider-v3-quick-yield.json"
DEFAULT_OUT = ROOT / "automation" / "provider-non-regression-gate.json"
DEFAULT_INVALIDATIONS = ROOT / "automation" / "provider-proof-invalidations.json"
DEFAULT_UPSTREAM_DRIFT = ROOT / "automation" / "provider-upstream-drift-evidence.json"
CURRENT_MANIFEST = ROOT / "manifest.json"
CURRENT_OVERRIDES = ROOT / "provider-overrides.json"
HISTORY = ("5.21.0", "5.21.16", "5.21.36")
GREEN = "🟢"


def canon(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(path)
    return value


def load_proof_invalidations(path: Path = DEFAULT_INVALIDATIONS) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    doc = load(path)
    if int(doc.get("schemaVersion") or 0) != 1:
        raise ValueError("proof invalidation schemaVersion must be 1")
    if doc.get("authority") != "provider-proof-invalidation-v1":
        raise ValueError("proof invalidation authority mismatch")
    raw = doc.get("providers")
    if not isinstance(raw, dict):
        raise ValueError("proof invalidation providers must be an object")
    out: dict[str, dict[str, Any]] = {}
    for raw_pid, raw_row in raw.items():
        pid = canon(raw_pid)
        if not pid or not isinstance(raw_row, dict):
            raise ValueError("proof invalidation provider row invalid")
        if raw_row.get("active") is not True:
            continue
        lanes = sorted({canon(x) for x in raw_row.get("invalidatedLanes") or [] if canon(x)})
        reasons = [canon(x) for x in raw_row.get("reasonCodes") or [] if canon(x)]
        refs = [str(x).strip() for x in raw_row.get("evidenceRefs") or [] if str(x).strip()]
        authority = canon(raw_row.get("contradictionAuthority"))
        invalidate_positive = raw_row.get("invalidateProviderPositive") is True
        if not lanes:
            raise ValueError(f"{pid}: active proof invalidation must name lanes")
        if not authority or not reasons or len(refs) < 2:
            raise ValueError(f"{pid}: proof invalidation requires contradiction authority, reasons, and >=2 evidence refs")
        required_identity_reason = canon("cross_fixture_identity_collision")
        if invalidate_positive and required_identity_reason not in reasons:
            raise ValueError(f"{pid}: provider-positive invalidation requires cross_fixture_identity_collision")
        row = dict(raw_row)
        row["invalidatedLanes"] = lanes
        row["reasonCodes"] = reasons
        row["evidenceRefs"] = refs
        row["contradictionAuthority"] = authority
        row["invalidateProviderPositive"] = invalidate_positive
        out[pid] = row
    return out


def invalidated_lanes_for(invalidations: dict[str, dict[str, Any]], provider_id: str) -> set[str]:
    row = invalidations.get(canon(provider_id))
    if not isinstance(row, dict):
        return set()
    return {canon(x) for x in row.get("invalidatedLanes") or [] if canon(x)}


def _exact_commit_sha(value: object) -> bool:
    raw = str(value or "").strip().casefold()
    if len(raw) != 40:
        return False
    try:
        int(raw, 16)
    except ValueError:
        return False
    return True


def load_upstream_drift(
    path: Path = DEFAULT_UPSTREAM_DRIFT,
    provider_scope: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    doc = load(path)
    if int(doc.get("schemaVersion") or 0) != 1:
        raise ValueError("upstream drift schemaVersion must be 1")
    if doc.get("authority") != "provider-upstream-drift-v1":
        raise ValueError("upstream drift authority mismatch")
    raw = doc.get("providers")
    if not isinstance(raw, dict):
        raise ValueError("upstream drift providers must be an object")
    out: dict[str, dict[str, Any]] = {}
    allowed_stages = {"provider_waf_challenge", "provider_network_http_error", "provider_network_exception", "timeout"}
    scoped = {canon(value) for value in (provider_scope or set()) if canon(value)}
    for raw_pid, raw_row in raw.items():
        pid = canon(raw_pid)
        # A representative candidate gate validates only evidence that can
        # affect that exact provider. Full/global gates retain the historical
        # fail-closed validation of every active drift row.
        if provider_scope is not None and pid not in scoped:
            continue
        if not pid or not isinstance(raw_row, dict):
            raise ValueError("upstream drift provider row invalid")
        if raw_row.get("active") is not True:
            continue
        lanes = sorted({canon(x) for x in raw_row.get("lanes") or [] if canon(x)})
        if not lanes or any(lane not in {"movie", "tv", "anime"} for lane in lanes):
            raise ValueError(f"{pid}: upstream drift must name canonical lanes")
        baseline_ref = str(raw_row.get("baselineRef") or "").strip().casefold()
        candidate_ref = str(raw_row.get("candidateRef") or "").strip().casefold()
        if not _exact_commit_sha(baseline_ref) or not _exact_commit_sha(candidate_ref):
            raise ValueError(f"{pid}: upstream drift requires exact baseline/candidate commit SHAs")
        asset = str(raw_row.get("baselineAsset") or "").strip()
        if not asset.startswith("providers/") or not asset.endswith(".js"):
            raise ValueError(f"{pid}: upstream drift baselineAsset must be a published provider bundle")
        if int(raw_row.get("baselineAttempts") or 0) < 2 or int(raw_row.get("candidateAttempts") or 0) < 2:
            raise ValueError(f"{pid}: upstream drift requires repeated A/B attempts")
        if raw_row.get("baselineVerified") is not False or raw_row.get("candidateVerified") is not False:
            raise ValueError(f"{pid}: upstream drift requires both baseline and candidate to fail current verification")
        # Failure-stage enums are not provider IDs. Preserving underscores is
        # mandatory: canonical stages (provider_network_http_error, etc.)
        # must compare byte-for-byte to the bounded allowlist below.
        baseline_stage = str(raw_row.get("baselineFailureStage") or "").strip().casefold()
        candidate_stage = str(raw_row.get("candidateFailureStage") or "").strip().casefold()
        if baseline_stage != candidate_stage or baseline_stage not in allowed_stages:
            raise ValueError(f"{pid}: upstream drift requires the same bounded network failure stage on both sides")
        if raw_row.get("verdict") != "external_drift_both_fail":
            raise ValueError(f"{pid}: upstream drift verdict mismatch")
        refs = [str(x).strip() for x in raw_row.get("evidenceRefs") or [] if str(x).strip()]
        digest = str(raw_row.get("artifactDigest") or "").strip().casefold()
        digest_hex = digest.removeprefix("sha256:")
        if len(refs) < 2 or len(digest_hex) != 64:
            raise ValueError(f"{pid}: upstream drift requires durable run/artifact evidence")
        try:
            int(digest_hex, 16)
        except ValueError as exc:
            raise ValueError(f"{pid}: invalid upstream drift artifact digest") from exc
        row = dict(raw_row)
        row["lanes"] = lanes
        row["baselineRef"] = baseline_ref
        row["candidateRef"] = candidate_ref
        row["evidenceRefs"] = refs
        out[pid] = row
    return out


def active_upstream_drift_lanes(
    evidence: dict[str, dict[str, Any]], provider_id: str, base_ref: str
) -> set[str]:
    row = evidence.get(canon(provider_id))
    if not isinstance(row, dict):
        return set()
    if canon(row.get("baselineRef")) != canon(base_ref):
        return set()
    return {canon(x) for x in row.get("lanes") or [] if canon(x)}


def git_text(ref: str, path: str) -> str:
    proc = subprocess.run(
        ["git", "show", f"{ref}:{path}"], cwd=ROOT, text=True,
        capture_output=True, check=False,
    )
    return proc.stdout if proc.returncode == 0 else ""


def git_json(ref: str, path: str) -> dict[str, Any]:
    raw = git_text(ref, path)
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def lane_statuses_from_quick(data: dict[str, Any]) -> dict[str, dict[str, set[str]]]:
    out: dict[str, dict[str, set[str]]] = {}
    for row in data.get("rows") or []:
        if not isinstance(row, dict):
            continue
        pid = canon(row.get("provider_id") or row.get("provider"))
        lane = canon(row.get("semantic_type") or row.get("media_type") or row.get("type"))
        status = canon(row.get("status"))
        if pid and lane and status:
            out.setdefault(pid, {}).setdefault(lane, set()).add(status)
    return out


def verified_lanes_from_quick(data: dict[str, Any]) -> dict[str, set[str]]:
    statuses = lane_statuses_from_quick(data)
    return {
        pid: {lane for lane, lane_states in lanes.items() if canon("playable_verified") in lane_states}
        for pid, lanes in statuses.items()
    }


def provider_ids(matrix: dict[str, Any]) -> list[str]:
    historical = {canon(row.get("provider")) for row in matrix.get("providers") or [] if canon(row.get("provider"))}
    return sorted(historical & projection_active_provider_ids())


def matrix_rows(matrix: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        canon(row.get("provider")): row
        for row in matrix.get("providers") or []
        if isinstance(row, dict) and canon(row.get("provider"))
    }


def current_activation_debt() -> dict[str, dict[str, Any]]:
    overrides = load(CURRENT_OVERRIDES)
    rows = {
        canon(row.get("id")): row
        for row in projection_visible_provider_rows()
        if isinstance(row, dict) and canon(row.get("id"))
    }
    patches = overrides.get("provider_patches") if isinstance(overrides.get("provider_patches"), dict) else {}
    out: dict[str, dict[str, Any]] = {}
    for pid, row in rows.items():
        patch = patches.get(pid) if isinstance(patches.get(pid), dict) else {}
        # Explicit user/manual OFF is newer activation authority than historical
        # rolling lane proof. It may waive missing-live-lane debt only; semantic
        # type and HLS contract deletion remain hard failures below.
        manual_off_reason = str(patch.get("manual_off_reason") or "").strip()
        manifest_overrides = patch.get("manifest_overrides") if isinstance(patch.get("manifest_overrides"), dict) else {}
        if row.get("enabled") is False and manual_off_reason and manifest_overrides.get("enabled") is False:
            out[pid] = {
                "authority": "manual-user-off-v1",
                "activationAuthority": "manual-user-off-v1",
                "activationState": "disabled",
                "forcedEnabled": False,
                "routeDataState": "off",
                "completeCapabilityProof": False,
                "missingLanes": ["manual-off"],
                "reasonCodes": [manual_off_reason],
                "manualOff": True,
            }
            continue
        disposition = patch.get("repair_disposition") if isinstance(patch.get("repair_disposition"), dict) else {}
        state = canon(disposition.get("routeDataState"))
        expected_activation_state = "enabled" if row.get("enabled") is True else "disabled"
        audited = (
            disposition.get("authority") == "provider-repair-disposition-v1"
            and disposition.get("activationAuthority") == "provider-folder-lifecycle"
            and disposition.get("activationState") == expected_activation_state
            and bool(disposition.get("forcedEnabled")) == (row.get("enabled") is True)
            and state in {"repair", "off"}
            and disposition.get("completeCapabilityProof") is False
            and isinstance(disposition.get("missingLanes"), list)
            and bool(disposition.get("missingLanes"))
            and isinstance(disposition.get("reasonCodes"), list)
            and bool(disposition.get("reasonCodes"))
        )
        if audited:
            out[pid] = disposition
    return out


def diff_paths(base_ref: str) -> list[str]:
    proc = subprocess.run(
        ["git", "diff", "--name-only", f"{base_ref}...HEAD"],
        cwd=ROOT, text=True, capture_output=True, check=False,
    )
    if proc.returncode != 0:
        proc = subprocess.run(
            ["git", "diff", "--name-only", base_ref, "HEAD"],
            cwd=ROOT, text=True, capture_output=True, check=False,
        )
    if proc.returncode != 0:
        raise SystemExit(f"cannot derive changed paths against {base_ref}: {proc.stderr.strip()}")
    return sorted({line.strip() for line in proc.stdout.splitlines() if line.strip()})


GLOBAL_PREFIXES = (
    "core/",
    "lego/",
    "runtime/",
    "provider-base/",
    "provider_base/",
    "provider-bases/",
    "scripts/provider_patches/",
    "scripts/core_",
    "scripts/build_provider_",
    "scripts/materialize_provider_",
    "scripts/audit_provider_quick_yield.py",
    "scripts/resolve_",
    "scripts/run_provider_repair_pipeline",
    "automation/provider-v3-architecture.json",
    ".github/workflows/",
)
GLOBAL_EXACT = {
    "manifest.json",
    "vf/manifest.json",
    "no-anime/manifest.json",
    "vf-no-anime/manifest.json",
    "provider_catalog.json",
    "provider-overrides.json",
    "provider-type-policy.json",
    "scripts/provider_base_store.py",
    "scripts/apply_provider_overrides.py",
    "scripts/current_provider_scope.py",
    "provider-v3-quick-yield.json",
    "package.json",
    "package-lock.json",
}


def changed_scope(
    matrix: dict[str, Any],
    base_ref: str,
    force_all: bool,
    provider_scope: list[str] | None = None,
) -> tuple[list[str], list[str], bool]:
    ids = provider_ids(matrix)
    requested = sorted({canon(value) for value in (provider_scope or []) if canon(value)})
    if force_all and requested:
        raise ValueError("--all and --provider-scope are mutually exclusive")
    if requested:
        unknown = sorted(set(requested) - set(ids))
        if unknown:
            raise ValueError("candidate provider scope contains unknown provider(s): " + ",".join(unknown))
        return requested, ["--provider-scope=" + ",".join(requested)], False
    if force_all:
        return ids, ["--all"], True

    changed = diff_paths(base_ref)
    shared = any(path in GLOBAL_EXACT or path.startswith(GLOBAL_PREFIXES) for path in changed)
    if shared:
        return ids, changed, True

    impacted: set[str] = set()
    known = set(ids)
    for path in changed:
        p = Path(path)
        stem = canon(p.stem)
        if stem in known:
            impacted.add(stem)
        if path.startswith("providers/") and stem in known:
            impacted.add(stem)
        if path.startswith("providers-v3/") and stem in known:
            impacted.add(stem)
    return sorted(impacted), changed, False


def ledger_failures(matrix: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if int(matrix.get("schemaVersion") or 0) != 3:
        failures.append("matrix schemaVersion must be 3")
    declared = int(matrix.get("providerCount") or 0)
    physical_rows = matrix_rows(matrix)
    if declared and declared != len(physical_rows):
        failures.append(f"matrix providerCount={declared} differs from ledger rows={len(physical_rows)}")

    policy = matrix.get("nonRegressionPolicy") or {}
    if list(policy.get("history") or []) != list(HISTORY):
        failures.append("matrix history must be exact 5.21.0 -> 5.21.16 -> 5.21.36")
    if policy.get("crossVersionFallbackAllowed") is not False:
        failures.append("cross-version evidence fallback must be forbidden")
    if policy.get("historicalGreenMayBecomeUnknownSilently") is not False:
        failures.append("historical green -> unknown may not pass silently")
    if policy.get("historicalTransportTypesMayCreateSemanticFloor") is not False:
        failures.append("historical transport aliases may not create a semantic capability floor")

    rows = matrix_rows(matrix)
    if not rows:
        failures.append("matrix must contain provider history rows")

    for pid, row in rows.items():
        states = row.get("snapshotStates") or {}
        historical_green = any((states.get(version) or {}).get("icon") == GREEN for version in HISTORY)
        status = str(row.get("nonRegressionStatus") or "")
        required = bool(row.get("publicationProofRequired"))
        if historical_green and status not in {"PRESERVED"} and not required:
            failures.append(f"{pid}: historical positive provider lost proof without publicationProofRequired")
        drift = row.get("contractDrift")
        if not isinstance(drift, dict):
            failures.append(f"{pid}: missing contractDrift ledger")
    return failures


def candidate_gate(
    matrix: dict[str, Any], candidate: dict[str, Any], base_ref: str,
    force_all: bool,
    provider_scope: list[str] | None = None,
) -> dict[str, Any]:
    rows = matrix_rows(matrix)
    scope, changed, global_scope = changed_scope(
        matrix, base_ref, force_all, provider_scope,
    )
    candidate_statuses = lane_statuses_from_quick(candidate)
    candidate_lanes = verified_lanes_from_quick(candidate)
    baseline_lanes = verified_lanes_from_quick(git_json(base_ref, "provider-v3-quick-yield.json"))
    activation_debt = current_activation_debt()
    invalidations = load_proof_invalidations()
    upstream_drifts = load_upstream_drift(
        provider_scope=set(scope) if provider_scope else None,
    )

    obligations: dict[str, Any] = {}
    failures: list[dict[str, Any]] = []
    disabled_debt: list[str] = []
    upstream_drift_debt: list[str] = []

    for pid in scope:
        row = rows[pid]
        states = row.get("snapshotStates") or {}
        historical_positive_versions = [
            version for version in HISTORY if (states.get(version) or {}).get("icon") == GREEN
        ]
        historical_positive = bool(historical_positive_versions)
        invalidation = invalidations.get(pid) if isinstance(invalidations.get(pid), dict) else {}
        invalidated_lanes = invalidated_lanes_for(invalidations, pid)
        upstream_drift = upstream_drifts.get(pid) if isinstance(upstream_drifts.get(pid), dict) else {}
        upstream_drift_lanes = active_upstream_drift_lanes(upstream_drifts, pid, base_ref)
        historical_specific_raw = {canon(x) for x in row.get("historicalVerifiedLanes") or [] if canon(x)}
        rolling_raw = set(baseline_lanes.get(pid) or set())
        historical_specific = historical_specific_raw - invalidated_lanes
        rolling = rolling_raw - invalidated_lanes
        required_lanes = historical_specific | rolling
        provider_positive_invalidated = bool(invalidation.get("invalidateProviderPositive"))
        got = set(candidate_lanes.get(pid) or set())
        missing_all = required_lanes - got
        missing_external_drift = sorted(missing_all & upstream_drift_lanes)
        missing = sorted(missing_all - upstream_drift_lanes)

        contract = row.get("contractDrift") or {}
        current_semantic = {canon(x) for x in contract.get("currentSemanticTypes") or [] if canon(x)}
        lost_types_all = sorted({canon(x) for x in contract.get("lostSemanticTypes") or [] if canon(x)})
        if "blockingLostSemanticTypes" in contract:
            lost_types = sorted({
                canon(x) for x in contract.get("blockingLostSemanticTypes") or []
                if canon(x)
            })
        else:
            # Backward-compatible safety for an older matrix: only a historically
            # verified semantic lane can block publication. Bare declaration drift
            # remains visible but is not equivalent to lost functional proof.
            lost_types = sorted(set(lost_types_all) & historical_specific_raw)
        semantic_reclassification = sorted(set(lost_types_all) - set(lost_types))
        hls_lost = bool(contract.get("hlsM3u8Lost"))

        partial_failed = set()
        if str(row.get("nonRegressionStatus") or "") == "PARTIAL_REGRESSION":
            partial_failed = {
                canon(x) for x in row.get("explicitCurrentFailedLanes") or [] if canon(x)
            } & current_semantic
        unrecovered_partial_all = partial_failed - got
        unrecovered_partial_external_drift = sorted(unrecovered_partial_all & upstream_drift_lanes)
        unrecovered_partial = sorted(unrecovered_partial_all - upstream_drift_lanes)

        require_any = historical_positive and not required_lanes and not provider_positive_invalidated
        any_missing_external_drift = require_any and not got and bool(upstream_drift_lanes)
        any_missing = require_any and not got and not upstream_drift_lanes
        debt = activation_debt.get(pid)
        debt_accepted = isinstance(debt, dict)
        debt_reasons: list[str] = []
        drift_reasons: list[str] = []
        provider_failures: list[str] = []
        if missing_external_drift:
            drift_reasons.append("missing_verified_lanes")
        if any_missing_external_drift:
            drift_reasons.append("historical_positive_without_candidate_verified_lane")
        if unrecovered_partial_external_drift:
            drift_reasons.append("partial_regression_not_recovered")

        if missing:
            if debt_accepted:
                debt_reasons.append("missing_verified_lanes")
            else:
                provider_failures.append("missing_verified_lanes")
        if any_missing:
            if debt_accepted:
                debt_reasons.append("historical_positive_without_candidate_verified_lane")
            else:
                provider_failures.append("historical_positive_without_candidate_verified_lane")
        if unrecovered_partial:
            if debt_accepted:
                debt_reasons.append("partial_regression_not_recovered")
            else:
                provider_failures.append("partial_regression_not_recovered")

        # Activation state does not authorize silent contract deletion. Semantic/HLS
        # capability changes remain hard failures until explicitly corrected.
        if lost_types:
            provider_failures.append("semantic_capability_regression")
        if hls_lost:
            provider_failures.append("historical_hls_m3u8_regression")

        observed_statuses = {
            lane: sorted(values)
            for lane, values in sorted((candidate_statuses.get(pid) or {}).items())
        }
        if debt_reasons:
            disabled_debt.append(pid)
        if drift_reasons:
            upstream_drift_debt.append(pid)
        obligations[pid] = {
            "historicalPositiveVersions": historical_positive_versions,
            "proofInvalidationApplied": bool(invalidation),
            "proofInvalidationAuthority": invalidation.get("contradictionAuthority") if isinstance(invalidation, dict) else None,
            "proofInvalidationReasons": invalidation.get("reasonCodes") if isinstance(invalidation, dict) else [],
            "invalidatedVerifiedLanes": sorted(invalidated_lanes),
            "providerPositiveInvalidated": provider_positive_invalidated,
            "historicalVerifiedLanesRaw": sorted(historical_specific_raw),
            "historicalVerifiedLanes": sorted(historical_specific),
            "rollingAcceptedLanesRaw": sorted(rolling_raw),
            "rollingAcceptedLanes": sorted(rolling),
            "requiredVerifiedLanes": sorted(required_lanes),
            "candidateVerifiedLanes": sorted(got),
            "candidateLaneStatuses": observed_statuses,
            "missingVerifiedLanes": missing,
            "missingVerifiedLanesExternalDrift": missing_external_drift,
            "requireAnyVerifiedLane": require_any,
            "partialRegressionFailedLanes": sorted(partial_failed),
            "unrecoveredPartialRegressionLanes": unrecovered_partial,
            "unrecoveredPartialRegressionLanesExternalDrift": unrecovered_partial_external_drift,
            "lostSemanticTypes": lost_types_all,
            "blockingLostSemanticTypes": lost_types,
            "unprovedSemanticReclassificationTypes": semantic_reclassification,
            "hlsM3u8Lost": hls_lost,
            "upstreamDriftApplied": bool(drift_reasons),
            "upstreamDriftAuthority": "provider-upstream-drift-v1" if drift_reasons else None,
            "upstreamDriftLanes": sorted(upstream_drift_lanes),
            "upstreamDriftReasons": drift_reasons,
            "upstreamDriftEvidenceRefs": upstream_drift.get("evidenceRefs") if drift_reasons else [],
            "externalDriftRecorded": bool(row.get("externalDriftAccepted")) or bool(drift_reasons),
            "disabledDebtAccepted": bool(debt_reasons),
            "disabledDebtState": debt.get("routeDataState") if isinstance(debt, dict) else None,
            "disabledDebtReasons": debt_reasons,
            "passed": not provider_failures,
            "failures": provider_failures,
        }
        if provider_failures:
            failures.append({"provider": pid, "failures": provider_failures})

    return {
        "schemaVersion": 2,
        "mode": "candidate",
        "baseRef": base_ref,
        "scopeAllProviders": global_scope,
        "scopeProviderCount": len(scope),
        "scopeProviders": scope,
        "changedPaths": changed,
        "rollingBaselineSource": f"{base_ref}:provider-v3-quick-yield.json",
        "historicalFloorSource": "automation/provider-history-matrix.json schema v3",
        "proofInvalidationSource": str(DEFAULT_INVALIDATIONS.relative_to(ROOT)),
        "proofInvalidationPolicy": "only active, evidence-backed contradiction records may remove invalidated historical/rolling lanes from the candidate floor; all other floors remain unchanged",
        "upstreamDriftSource": str(DEFAULT_UPSTREAM_DRIFT.relative_to(ROOT)),
        "upstreamDriftPolicy": "same-run repeated A/B proof that exact accepted baseline bytes and candidate bytes fail at the same bounded network stage may waive only live lane reproduction for that exact baseRef; proven semantic/HLS contract deletion remains forbidden",
        "upstreamDriftProviderCount": len(sorted(set(upstream_drift_debt))),
        "upstreamDriftProviders": sorted(set(upstream_drift_debt)),
        "candidateSource": str(DEFAULT_CANDIDATE.relative_to(ROOT)),
        "disabledHistoricalDebtPolicy": "audited route debt is allowed for current provider-folder identities when provider-repair-disposition-v1 state is repair/off; proven semantic/HLS contract deletion remains forbidden",
        "disabledDebtProviderCount": len(sorted(set(disabled_debt))),
        "disabledDebtProviders": sorted(set(disabled_debt)),
        "obligations": obligations,
        "failureCount": len(failures),
        "failures": failures,
        "passed": not failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="NiakVIO provider four-version non-regression gate")
    parser.add_argument("--matrix", default=str(DEFAULT_MATRIX))
    parser.add_argument("--candidate", default=str(DEFAULT_CANDIDATE))
    parser.add_argument("--output", default=str(DEFAULT_OUT))
    parser.add_argument("--base-ref", default="HEAD^")
    parser.add_argument("--candidate-gate", action="store_true")
    parser.add_argument("--all", action="store_true", dest="force_all")
    parser.add_argument(
        "--provider-scope",
        action="append",
        default=[],
        help="Candidate-gate-only exact provider scope; repeatable and mutually exclusive with --all.",
    )
    args = parser.parse_args()

    matrix_path = Path(args.matrix)
    if not matrix_path.is_absolute():
        matrix_path = ROOT / matrix_path
    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = ROOT / out_path

    matrix = load(matrix_path)
    failures = ledger_failures(matrix)
    if failures:
        result = {
            "schemaVersion": 1,
            "mode": "ledger",
            "passed": False,
            "failureCount": len(failures),
            "failures": failures,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"PROVIDER_NON_REGRESSION_LEDGER passed=false failures={len(failures)}")
        return 1

    if not args.candidate_gate:
        result = {
            "schemaVersion": 1,
            "mode": "ledger",
            "passed": True,
            "failureCount": 0,
            "failures": [],
            "providerCount": int(matrix.get("providerCount") or 0),
            "history": list(HISTORY),
            "crossVersionFallbackAllowed": False,
        }
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("PROVIDER_NON_REGRESSION_LEDGER passed=true failures=0")
        return 0

    candidate_path = Path(args.candidate)
    if not candidate_path.is_absolute():
        candidate_path = ROOT / candidate_path
    candidate = load(candidate_path)
    provider_scope = [canon(value) for value in args.provider_scope if canon(value)]
    if args.force_all and provider_scope:
        raise SystemExit("--all and --provider-scope are mutually exclusive")
    result = candidate_gate(
        matrix, candidate, args.base_ref, args.force_all,
        provider_scope or None,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "PROVIDER_NON_REGRESSION_CANDIDATE "
        f"passed={str(result['passed']).lower()} scope={result['scopeProviderCount']} "
        f"failures={result['failureCount']} disabled_debt={result['disabledDebtProviderCount']} base={args.base_ref}"
    )
    if result["failures"]:
        print("FAILED_PROVIDERS " + ",".join(item["provider"] for item in result["failures"]))
    return 0 if result["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

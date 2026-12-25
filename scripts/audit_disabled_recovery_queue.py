#!/usr/bin/env python3
"""Audit the disabled-provider recovery queue against current authority files.

This is a read-only evidence view. It verifies queue authority flags, disabled
asset paths/hashes, current catalogue/manifest/lifecycle presence and recorded
observations, then classifies each entry. It never edits manifests, provider
bytes, observations or publication state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
QUEUE = Path("automation/provider-disabled-recovery-queue.json")
CATALOG = Path("provider_catalog.json")
MANIFEST = Path("manifest.json")
VF_MANIFEST = Path("vf/manifest.json")
PROVENANCE = Path("PROVENANCE.json")
LIFECYCLE = Path("automation/provider-disabled-lifecycle.json")
OBSERVATIONS = Path("automation/disabled-recovery-observations.json")
MISSING = object()

CLASS_CURRENT = "current_disabled_catalog"
CLASS_HISTORICAL = "historical_asset_only"
CLASS_REPAIR = "needs_repair_or_retire"
CLASSES = (CLASS_CURRENT, CLASS_HISTORICAL, CLASS_REPAIR)


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {} if default is None else default


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def issue_base(issue: object) -> str:
    value = str(issue or "").strip().casefold()
    return re.sub(r"\s*(?:×|x)\s*\d+\s*$", "", value).strip() or "unknown"


def manifest_index(payload: object) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    if not isinstance(payload, dict):
        return output
    for row in payload.get("scrapers") or []:
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("id"))
        if provider and provider not in output:
            output[provider] = row
    return output


def catalog_index(payload: object) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    if not isinstance(payload, dict):
        return output
    for row in payload.get("providers") or []:
        if not isinstance(row, dict):
            continue
        scraper = row.get("scraper") if isinstance(row.get("scraper"), dict) else row
        provider = canon(row.get("canonicalId") or scraper.get("id"))
        if provider and provider not in output:
            output[provider] = scraper
    return output


def lifecycle_index(payload: object) -> dict[str, str]:
    output: dict[str, str] = {}
    if not isinstance(payload, dict):
        return output
    for key, state in (("archived", "archived"), ("disabled", "disabled")):
        value = payload.get(key)
        if isinstance(value, dict):
            for provider in value:
                key_canon = canon(provider)
                if key_canon:
                    output[key_canon] = state
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    provider = canon(item.get("provider") or item.get("id") or item.get("canonical_id"))
                else:
                    provider = canon(item)
                if provider:
                    output[provider] = state
    # A provider currently in disabled wins over a stale archived record.
    disabled = payload.get("disabled")
    if isinstance(disabled, dict):
        for provider in disabled:
            key_canon = canon(provider)
            if key_canon:
                output[key_canon] = "disabled"
    return output


def provenance_ids(payload: object) -> set[str]:
    if not isinstance(payload, dict):
        return set()
    rows = payload.get("providers")
    return {canon(key) for key in rows} if isinstance(rows, dict) else set()


def validate_authority(payload: object, *, label: str, row: bool = False) -> None:
    if not isinstance(payload, dict):
        return
    keys = (
        ("productionExecutionAllowed", "publicationAllowed", "proofAuthority", "executionAuthority", "mutationAuthority")
        if row
        else ("proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority")
    )
    for key in keys:
        if key in payload and payload.get(key) is not False:
            raise ValueError(f"{label}: unsafe {key}={payload.get(key)!r}")


def latest_observations(payload: object) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    if not isinstance(payload, dict):
        return latest
    validate_authority(payload, label="observations")
    for index, row in enumerate(payload.get("observations") or []):
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("provider"))
        if not provider:
            continue
        current = latest.get(provider)
        if current is None:
            latest[provider] = row
            continue
        try:
            new_id = int(str(row.get("runId") or ""))
            old_id = int(str(current.get("runId") or ""))
            if new_id >= old_id:
                latest[provider] = row
        except (TypeError, ValueError):
            latest[provider] = row
    return latest


def observation_view(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not isinstance(row, dict):
        return None
    return {
        "runId": str(row.get("runId") or ""),
        "sourceCommit": str(row.get("sourceCommit") or ""),
        "artifactId": row.get("artifactId"),
        "artifactDigest": row.get("artifactDigest"),
        "healthStatus": row.get("healthStatus"),
        "disposition": row.get("disposition"),
        "brainLlmCalled": row.get("brainLlmCalled"),
        "repairSkipped": row.get("repairSkipped"),
        "learningLaunched": row.get("learningLaunched"),
        "deterministicTransportLane": row.get("deterministicTransportLane"),
    }


def classify(
    *,
    reasons: list[str],
    catalog_present: bool,
    catalog_enabled: object,
    catalog_filename: str,
    manifest_present: bool,
    vf_manifest_present: bool,
    lifecycle_state: str | None,
    brain_lab_eligible: object,
    observed: bool,
) -> tuple[str, str]:
    if brain_lab_eligible is not True:
        reasons.append("brain_lab_ineligible")
    asset_invalid = any(
        reason in reasons
        for reason in ("asset_path_invalid", "asset_missing", "asset_sha_mismatch")
    )
    if asset_invalid or brain_lab_eligible is not True:
        return CLASS_REPAIR, "repair_asset_or_retire_queue_entry"

    catalog_disabled = catalog_present and (
        catalog_enabled is False or catalog_filename.startswith("provider-disabled/")
    )
    if catalog_disabled:
        action = (
            "review_current_disabled_observation"
            if observed
            else "schedule_bounded_current_disabled_observation"
        )
        return CLASS_CURRENT, action

    if catalog_present:
        reasons.append("provider_present_in_catalog_not_disabled")
        return CLASS_REPAIR, "repair_asset_or_retire_queue_entry"
    if manifest_present:
        reasons.append("provider_still_present_in_manifest")
    if vf_manifest_present:
        reasons.append("provider_still_present_in_vf_manifest")
    if lifecycle_state == "disabled":
        reasons.append("provider_present_in_current_disabled_lifecycle")
    if reasons:
        return CLASS_REPAIR, "repair_asset_or_retire_queue_entry"

    action = (
        "review_observed_history_then_retire_or_reobserve"
        if observed
        else "bounded_observation_only_or_retire"
    )
    return CLASS_HISTORICAL, action


def audit(root: Path = ROOT) -> dict[str, Any]:
    root = root.resolve()
    queue = load(root / QUEUE, {})
    if not isinstance(queue, dict) or not isinstance(queue.get("providers"), list):
        raise ValueError("recovery queue payload is invalid")
    validate_authority(queue, label="recovery queue")

    catalog = catalog_index(load(root / CATALOG, {}))
    manifest = manifest_index(load(root / MANIFEST, {}))
    vf_manifest = manifest_index(load(root / VF_MANIFEST, {}))
    lifecycle = lifecycle_index(load(root / LIFECYCLE, {}))
    provenance = provenance_ids(load(root / PROVENANCE, {}))
    observations = latest_observations(load(root / OBSERVATIONS, {}))

    providers: list[dict[str, Any]] = []
    counts = {name: 0 for name in CLASSES}
    cause_counts: dict[str, int] = {}
    raw_issue_counts: dict[str, int] = {}
    lifecycle_counts = {"disabled": 0, "archived": 0, "absent": 0}
    observed_providers: list[str] = []

    for queue_row in queue["providers"]:
        if not isinstance(queue_row, dict):
            raise ValueError("recovery queue row is not an object")
        provider = canon(queue_row.get("provider"))
        if not provider:
            raise ValueError("recovery queue row missing provider")
        validate_authority(queue_row, label=f"recovery queue {provider}", row=True)
        duplicate = any(row["provider"] == provider for row in providers)
        if duplicate:
            raise ValueError(f"recovery queue duplicate provider: {provider}")

        raw_asset = str(queue_row.get("asset") or "").strip().replace("\\", "/")
        expected_sha = str(queue_row.get("assetSha256") or "").strip().casefold()
        asset_path: Path | None = None
        reasons: list[str] = []
        try:
            if not raw_asset or Path(raw_asset).is_absolute():
                raise ValueError("invalid asset path")
            relative = Path(raw_asset)
            if relative.parts[0] != "provider-disabled" or ".." in relative.parts:
                raise ValueError("asset escaped provider-disabled")
            candidate_path = (root / relative).resolve()
            candidate_path.relative_to((root / "provider-disabled").resolve())
            asset_path = candidate_path
        except (ValueError, IndexError):
            reasons.append("asset_path_invalid")
        asset_exists = bool(asset_path is not None and asset_path.is_file())
        actual_sha = sha256_file(asset_path) if asset_exists and asset_path is not None else ""
        sha_matches = bool(
            asset_exists
            and re.fullmatch(r"[0-9a-f]{64}", expected_sha)
            and actual_sha == expected_sha
        )
        if not asset_exists and "asset_path_invalid" not in reasons:
            reasons.append("asset_missing")
        if asset_exists and not sha_matches:
            reasons.append("asset_sha_mismatch")

        catalog_row = catalog.get(provider)
        manifest_row = manifest.get(provider)
        vf_row = vf_manifest.get(provider)
        lifecycle_state = lifecycle.get(provider)
        latest = observations.get(provider)
        observed = latest is not None

        classification, next_action = classify(
            reasons=reasons,
            catalog_present=catalog_row is not None,
            catalog_enabled=(catalog_row or {}).get("enabled"),
            catalog_filename=str((catalog_row or {}).get("filename") or ""),
            manifest_present=manifest_row is not None,
            vf_manifest_present=vf_row is not None,
            lifecycle_state=lifecycle_state,
            brain_lab_eligible=queue_row.get("brainLabEligible"),
            observed=observed,
        )

        dominant_issue = str(queue_row.get("lastDominantIssue") or "")
        dominant_cause = issue_base(dominant_issue)
        cause_counts[dominant_cause] = cause_counts.get(dominant_cause, 0) + 1
        if dominant_issue:
            raw_issue_counts[dominant_issue] = raw_issue_counts.get(dominant_issue, 0) + 1
        counts[classification] += 1
        lifecycle_counts[lifecycle_state or "absent"] += 1
        if observed:
            observed_providers.append(provider)

        providers.append({
            "provider": provider,
            "family": queue_row.get("family"),
            "disabledReason": queue_row.get("disabledReason"),
            "disabledAt": queue_row.get("disabledAt"),
            "purgeAfter": queue_row.get("purgeAfter"),
            "scopes": list(queue_row.get("scopes") or []),
            "lastCensus": {
                "status": queue_row.get("lastCensusStatus"),
                "dominantIssue": dominant_issue,
                "dominantCause": dominant_cause,
                "laneVerdicts": list(queue_row.get("lastLaneVerdicts") or []),
            },
            "asset": {
                "path": raw_asset,
                "expectedSha256": expected_sha,
                "actualSha256": actual_sha,
                "exists": asset_exists,
                "shaMatches": sha_matches,
            },
            "presence": {
                "catalog": catalog_row is not None,
                "catalogEnabled": (catalog_row or {}).get("enabled"),
                "catalogFilename": (catalog_row or {}).get("filename"),
                "manifest": manifest_row is not None,
                "manifestEnabled": (manifest_row or {}).get("enabled"),
                "manifestFilename": (manifest_row or {}).get("filename"),
                "vfManifest": vf_row is not None,
                "vfManifestEnabled": (vf_row or {}).get("enabled"),
                "vfManifestFilename": (vf_row or {}).get("filename"),
                "provenance": provider in provenance,
                "lifecycle": lifecycle_state is not None,
                "lifecycleState": lifecycle_state,
                "currentDisabledLifecycle": lifecycle_state == "disabled",
            },
            "brainLabEligible": queue_row.get("brainLabEligible"),
            "observed": observed,
            "latestObservation": observation_view(latest),
            "classification": classification,
            "reasons": reasons,
            "nextAction": next_action,
        })

    return {
        "schemaVersion": 1,
        "authority": "disabled-recovery-queue-audit-v1",
        "readOnly": True,
        "proofAuthority": False,
        "executionAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "sources": {
            "queue": str(QUEUE),
            "catalog": str(CATALOG),
            "manifest": str(MANIFEST),
            "vfManifest": str(VF_MANIFEST),
            "provenance": str(PROVENANCE),
            "lifecycle": str(LIFECYCLE),
            "observations": str(OBSERVATIONS),
            "sourceCensusRunId": queue.get("sourceCensusRunId"),
            "sourceLifecycleUpdatedAt": queue.get("sourceLifecycleUpdatedAt"),
            "lifecycleUpdatedAt": load(root / LIFECYCLE, {}).get("updatedAt"),
        },
        "summary": {
            "queueCount": len(providers),
            "eligibleCount": queue.get("eligibleCount"),
            "classificationCounts": counts,
            "causeCounts": dict(sorted(cause_counts.items())),
            "rawIssueCounts": dict(sorted(raw_issue_counts.items())),
            "observedCount": len(observed_providers),
            "unobservedCount": len(providers) - len(observed_providers),
            "observedProviders": sorted(observed_providers),
            "validAssetCount": sum(1 for row in providers if row["asset"]["shaMatches"]),
            "missingAssetCount": sum(1 for row in providers if not row["asset"]["exists"]),
            "shaMismatchCount": sum(
                1
                for row in providers
                if row["asset"]["exists"] and not row["asset"]["shaMatches"]
            ),
            "presentInCatalogCount": sum(1 for row in providers if row["presence"]["catalog"]),
            "presentInManifestCount": sum(1 for row in providers if row["presence"]["manifest"]),
            "presentInVfManifestCount": sum(
                1 for row in providers if row["presence"]["vfManifest"]
            ),
            "lifecycleCounts": lifecycle_counts,
        },
        "providers": providers,
    }


def cell(value: object) -> str:
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "/").replace("\n", " ")


def render_markdown(payload: dict[str, Any]) -> str:
    summary = payload["summary"]
    counts = summary["classificationCounts"]
    lifecycle = summary["lifecycleCounts"]
    lines = [
        "# Audit de la file des providers désactivés — 25 décembre 2026",
        "",
        "Vue en lecture seule générée par `scripts/audit_disabled_recovery_queue.py`.",
        "Aucune autorité de preuve, d'exécution, de mutation ou de publication.",
        "",
        "## Résumé",
        "",
        f"- Entrées dans la file : {summary['queueCount']} (éligibles déclarées : {summary['eligibleCount']}).",
        f"- `current_disabled_catalog` : {counts['current_disabled_catalog']}.",
        f"- `historical_asset_only` : {counts['historical_asset_only']}.",
        f"- `needs_repair_or_retire` : {counts['needs_repair_or_retire']}.",
        f"- Providers observés : {summary['observedCount']} ; non observés : {summary['unobservedCount']}.",
        f"- Actifs désactivés valides (SHA identique) : {summary['validAssetCount']} ; manquants : {summary['missingAssetCount']} ; SHA différents : {summary['shaMismatchCount']}.",
        f"- Présence : catalogue {summary['presentInCatalogCount']} ; manifeste global {summary['presentInManifestCount']} ; manifeste VF {summary['presentInVfManifestCount']}.",
        f"- Cycle de vie : disabled {lifecycle['disabled']} ; archived {lifecycle['archived']} ; absent {lifecycle['absent']}.",
        "",
        "## Causes du dernier census",
        "",
        "| Cause | Entrées |",
        "|---|---|",
    ]
    for cause, count in summary["causeCounts"].items():
        lines.append(f"| {cell(cause)} | {count} |")
    lines.extend([
        "",
        "## Décision par provider",
        "",
        "| Provider | Classe | Cycle de vie | Observation | Blocage | Prochaine action |",
        "|---|---|---|---|---|---|",
    ])
    for row in payload["providers"]:
        observation = row["latestObservation"]
        observed = (
            f"run {observation['runId']} : {observation.get('disposition') or 'inconnue'}"
            if observation
            else "aucune"
        )
        lines.append(
            "| "
            + " | ".join([
                cell(row["provider"]),
                cell(row["classification"]),
                cell(row["presence"]["lifecycleState"] or "absent"),
                cell(observed),
                cell(row["lastCensus"]["dominantIssue"]),
                cell(row["nextAction"]),
            ])
            + " |"
        )
    lines.extend([
        "",
        "## Sources",
        "",
        f"- File : `{payload['sources']['queue']}`, census `{payload['sources']['sourceCensusRunId']}`.",
        f"- Catalogue, manifests et cycle de vie : `{payload['sources']['catalog']}`, `{payload['sources']['manifest']}`, `{payload['sources']['vfManifest']}`, `{payload['sources']['lifecycle']}`.",
        f"- Observations : `{payload['sources']['observations']}`.",
        "- Aucune entrée n'est modifiée par cet audit ; chaque décision reste une proposition de revue.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument(
        "--json-output",
        type=Path,
        default=ROOT / "automation/disabled-recovery-queue-audit.json",
    )
    parser.add_argument(
        "--markdown-output",
        type=Path,
        default=ROOT / "docs/DISABLED_RECOVERY_QUEUE_AUDIT_2026-12-25.md",
    )
    args = parser.parse_args()
    payload = audit(args.root.resolve())
    args.json_output.parent.mkdir(parents=True, exist_ok=True)
    args.json_output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
    args.markdown_output.write_text(render_markdown(payload), encoding="utf-8")
    counts = payload["summary"]["classificationCounts"]
    print(
        "FIELD_DISABLED_RECOVERY_QUEUE_AUDIT",
        f"queued={payload['summary']['queueCount']}",
        f"current_disabled_catalog={counts['current_disabled_catalog']}",
        f"historical_asset_only={counts['historical_asset_only']}",
        f"needs_repair_or_retire={counts['needs_repair_or_retire']}",
        "read_only=true",
        "publication_authority=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

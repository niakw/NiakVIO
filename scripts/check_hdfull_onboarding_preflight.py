#!/usr/bin/env python3
"""Read-only preflight for HDFull onboarding.

Checks that HDFull remains disabled/pending_learning on its exact disabled bytes
and reports only whether the expected operator secrets are present. It never
prints secret values, opens a network connection, attempts a login, creates an
account, edits a manifest or activates the provider.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = "hdfull"
OPERATOR_SECRET_NAMES = ("HDFULL_USERNAME", "HDFULL_PASSWORD")
PENDING_CHECK_STATUS = "pending_learning"
PENDING_ACTIVATION_MODE = "onboarding_pending_learning"


def load(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {} if default is None else default


def sha256_file(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def catalog_hdfull(catalog: dict[str, Any]) -> dict[str, Any]:
    for item in catalog.get("providers") or []:
        if not isinstance(item, dict):
            continue
        scraper = item.get("scraper") if isinstance(item.get("scraper"), dict) else item
        if str(item.get("canonicalId") or scraper.get("id") or "").strip().casefold() == PROVIDER:
            return scraper
    return {}


def manifest_hdfull(manifest: dict[str, Any]) -> dict[str, Any]:
    for item in manifest.get("scrapers") or []:
        if isinstance(item, dict) and str(item.get("id") or "").strip().casefold() == PROVIDER:
            return item
    return {}


def build_preflight(
    root: Path = ROOT,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    environment = os.environ if env is None else env
    catalog = load(root / "provider_catalog.json", {})
    manifest = load(root / "manifest.json", {})
    provenance = load(root / "PROVENANCE.json", {})
    catalog_row = catalog_hdfull(catalog)
    manifest_row = manifest_hdfull(manifest)
    provenance_rows = provenance.get("providers") if isinstance(provenance.get("providers"), dict) else {}
    provenance_row = provenance_rows.get(PROVIDER) or provenance_rows.get(PROVIDER.upper()) or {}

    filename = str(catalog_row.get("filename") or manifest_row.get("filename") or "")
    file_sha = sha256_file(root / filename) if filename else ""
    provenance_sha = str(provenance_row.get("sha256") or "").casefold()

    checks = {
        "catalogPresent": bool(catalog_row),
        "manifestPresent": bool(manifest_row),
        "catalogEnabledFalse": catalog_row.get("enabled") is False,
        "manifestEnabledFalse": manifest_row.get("enabled") is False,
        "catalogFilenameDisabled": filename.startswith("provider-disabled/"),
        "manifestFilenameDisabled": str(manifest_row.get("filename") or "").startswith("provider-disabled/"),
        "disabledFilePresent": bool(filename) and (root / filename).is_file(),
        "fileShaMatchesProvenance": bool(file_sha and provenance_sha and file_sha == provenance_sha),
        "checkStatusPendingLearning": str(provenance_row.get("check_status") or "") == PENDING_CHECK_STATUS,
        "activationModePendingLearning": (
            str(provenance_row.get("activation_mode") or "") == PENDING_ACTIVATION_MODE
        ),
        "activationEligibleFalse": provenance_row.get("activation_eligible") is False,
    }
    blockers = [f"invalid_state:{name}" for name, ok in checks.items() if not ok]

    secret_presence = {
        name: bool(str(environment.get(name) or "").strip()) for name in OPERATOR_SECRET_NAMES
    }
    missing_secrets = [name for name in OPERATOR_SECRET_NAMES if not secret_presence[name]]
    blockers.extend(f"operator_secret_missing:{name}" for name in missing_secrets)

    state_valid = not any(blocker.startswith("invalid_state:") for blocker in blockers)
    if not state_valid:
        status = "blocked_hdfull_pending_state_invalid"
        next_run = {
            "action": "restore_hdfull_disabled_pending_learning_state",
            "automated": False,
            "requiresOperatorAction": True,
            "reason": "HDFull must stay disabled on exact pending_learning bytes before any onboarding lab.",
        }
    elif missing_secrets:
        status = "blocked_waiting_operator_secrets"
        next_run = {
            "action": "operator_adds_github_secrets_then_onboarding_quick_lab",
            "automated": False,
            "requiresOperatorAction": True,
            "requiresSecrets": list(OPERATOR_SECRET_NAMES),
            "reason": "HDFull stays behind /login; no automatic login, account creation or activation is allowed.",
        }
    else:
        status = "ready_for_operator_authorized_onboarding_lab"
        next_run = {
            "action": "run_operator_authorized_hdfull_onboarding_lab_without_activation",
            "automated": False,
            "requiresOperatorAction": True,
            "requiresSecrets": list(OPERATOR_SECRET_NAMES),
            "reason": "Secrets are present, but real media reading and canonical identity proof are still required before separate proven activation.",
        }

    return {
        "schemaVersion": 1,
        "authority": "hdfull-onboarding-readonly-preflight-v1",
        "provider": PROVIDER,
        "readOnly": True,
        "networkUsed": False,
        "loginAttempted": False,
        "activationAllowed": False,
        "proofAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "status": status,
        "catalog": {
            "filename": filename,
            "enabled": catalog_row.get("enabled"),
            "fileSha256": file_sha,
        },
        "manifest": {
            "filename": manifest_row.get("filename"),
            "enabled": manifest_row.get("enabled"),
        },
        "provenance": {
            "checkStatus": provenance_row.get("check_status"),
            "activationMode": provenance_row.get("activation_mode"),
            "activationEligible": provenance_row.get("activation_eligible"),
            "sha256": provenance_sha,
        },
        "checks": checks,
        "operatorSecrets": {
            "names": list(OPERATOR_SECRET_NAMES),
            "present": secret_presence,
            "presentCount": sum(1 for value in secret_presence.values() if value),
            "requiredCount": len(OPERATOR_SECRET_NAMES),
            "missing": missing_secrets,
            "valuesPrinted": False,
        },
        "blockers": blockers,
        "nextRun": next_run,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--json-output", type=Path)
    args = parser.parse_args()
    payload = build_preflight(args.root.resolve())
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    secrets = payload["operatorSecrets"]
    print(
        "FIELD_HDFULL_ONBOARDING_PREFLIGHT",
        f"status={payload['status']}",
        f"secrets_present={secrets['presentCount']}/{secrets['requiredCount']}",
        "activation_allowed=false",
        "login_attempted=false",
        "publication_authority=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

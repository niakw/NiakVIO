#!/usr/bin/env python3
"""Release proof guard for the four newly onboarded Global providers.

Checks that each published bundle matches its manifest identity, durable
static model, publication fingerprints, final proofs and offline activation
proof. Also checks the activation ledger and historical stage binding.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from current_provider_scope import projection_active_provider_ids  # noqa: E402
from provider_patch_blocks import decode_managed_data  # noqa: E402
from reapply_published_overrides import (  # noqa: E402
    PUBLICATION_CONTRACT_SCHEMA,
    provider_build_input_sha,
    provider_policy_sha,
    publication_contract_sha,
    resolve_runtime_base,
)

PROVIDERS = ("vidnest", "yeshd", "nmovies", "hollymoviehd")
OFFLINE_MODE = "bulk_offline_contract_live_unverified"
OFFLINE_BLOCKER = "live_native_validation_pending"


def load(relative: str) -> dict:
    value = json.loads((ROOT / relative).read_text(encoding="utf-8"))
    assert isinstance(value, dict), relative
    return value


manifest = load("manifest.json")
overrides = load("provider-overrides.json")
static = load("automation/provider-v3-static-knowledge.json")
provenance = load("PROVENANCE.json")
catalog = load("provider_catalog.json")
materialization = load("provider-v3-materialization.json")
stage = load("automation/provider-bulk-onboarding-stage.json")
activation = load("automation/provider-bulk-offline-activation-latest.json")

manifest_rows = {
    str(row.get("id") or "").strip().casefold(): row
    for row in manifest.get("scrapers") or []
    if isinstance(row, dict)
}
catalog_rows = {}
for record in catalog.get("providers") or []:
    if not isinstance(record, dict):
        continue
    scraper = record.get("scraper") if isinstance(record.get("scraper"), dict) else {}
    pid = str(record.get("canonicalId") or scraper.get("id") or "").strip().casefold()
    if pid:
        catalog_rows[pid] = record
materialization_rows = {
    str(row.get("provider") or "").strip().casefold(): row
    for row in materialization.get("providers") or []
    if isinstance(row, dict)
}
stage_rows = {
    str(row.get("id") or "").strip().casefold(): row
    for row in stage.get("providers") or []
    if isinstance(row, dict)
}
activation_rows = {
    str(row.get("provider") or "").strip().casefold(): row
    for row in activation.get("providers") or []
    if isinstance(row, dict)
}

prov_rows = provenance.get("providers")
assert isinstance(prov_rows, dict), "PROVENANCE providers map missing"
contract_sha = publication_contract_sha(overrides, static)
contract = provenance.get("provider_publication_contract")
assert isinstance(contract, dict), "publication contract missing"
assert int(contract.get("schema_version") or 0) == PUBLICATION_CONTRACT_SCHEMA
assert str(contract.get("sha256") or "").casefold() == contract_sha
assert str(contract.get("mode") or "") == "provider_base_plus_deterministic_core_provider_local_policy"
active_ids = set(projection_active_provider_ids())
assert int(contract.get("provider_count") or 0) == len(active_ids)

for pid in PROVIDERS:
    assert pid in active_ids, pid
    entry = manifest_rows.get(pid)
    assert isinstance(entry, dict), f"{pid}: manifest row missing"
    assert entry.get("enabled") is not False, f"{pid}: provider disabled"
    manifest_name = str(entry.get("name") or "")
    assert manifest_name.strip(), f"{pid}: manifest display name missing"

    row = prov_rows.get(pid)
    assert isinstance(row, dict), f"{pid}: provenance row missing"
    relative = str(entry.get("filename") or "")
    assert relative.startswith("providers/"), (pid, relative)
    assert row.get("published_filename") == relative, (pid, row.get("published_filename"), relative)
    bundle_path = ROOT / relative
    assert bundle_path.is_file(), f"{pid}: missing bundle {relative}"
    raw = bundle_path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert bundle_path.name in (
        f"{pid}-{digest[:16]}.js",
        f"{pid}--nuvio--{digest[:16]}.js",
    ), (pid, bundle_path.name, digest[:16])

    data = decode_managed_data(raw.decode("utf-8"), f"PROVIDER.{pid.upper()}.CONFIG.V1")
    assert data.get("displayName") == manifest_name, (
        pid,
        data.get("displayName"),
        manifest_name,
    )
    static_row = (static.get("providers") or {}).get(pid)
    assert isinstance(static_row, dict), f"{pid}: static row missing"
    assert (static_row.get("model") or {}).get("displayName") == manifest_name, (
        pid,
        (static_row.get("model") or {}).get("displayName"),
        manifest_name,
    )

    assert row.get("sha256") == digest, f"{pid}: provenance sha mismatch"
    assert row.get("patched_sha256") == digest, f"{pid}: patched sha mismatch"

    base_path, base_sha = resolve_runtime_base(pid, row, require=True)
    assert base_path is not None and base_sha is not None, f"{pid}: base missing"
    policy_sha = provider_policy_sha(overrides, pid, static)
    assert row.get("provider_policy_sha256") == policy_sha, f"{pid}: policy sha drift"
    assert int(row.get("build_contract_schema") or 0) == PUBLICATION_CONTRACT_SCHEMA
    expected_input = provider_build_input_sha(pid, base_sha, contract_sha, policy_sha, row)
    assert row.get("build_input_sha256") == expected_input, f"{pid}: build input sha drift"

    fixed = row.get("final_fixed_point")
    assert isinstance(fixed, dict), f"{pid}: final fixed point missing"
    assert fixed.get("verified") is True
    assert fixed.get("mangle") is False
    assert fixed.get("tool_version") == "raw-v1"
    assert fixed.get("sha256") == digest, f"{pid}: final fixed point sha mismatch"

    minimizer = row.get("final_minimizer")
    assert isinstance(minimizer, dict), f"{pid}: final minimizer missing"
    assert int(minimizer.get("schema_version") or 0) == 3
    assert minimizer.get("production_enabled") is True
    assert minimizer.get("terser_allowed") is False
    assert minimizer.get("one_physical_line") is True
    assert minimizer.get("sha256") == digest, f"{pid}: final minimizer sha mismatch"

    proof = row.get("bulk_offline_activation_proof")
    assert isinstance(proof, dict), f"{pid}: offline activation proof missing"
    assert int(proof.get("schemaVersion") or 0) == 1
    assert proof.get("scope") == "global"
    historical_sha = str(proof.get("providerSha256") or "").casefold()
    assert len(historical_sha) == 64 and all(ch in "0123456789abcdef" for ch in historical_sha)
    assert proof.get("pendingSha256") == historical_sha
    for key in (
        "providerExecutablePlan",
        "providerIdentityExecutionPlan",
        "providerV3Contract",
        "nodeSyntax",
        "directOriginSyntax",
    ):
        assert proof.get(key) == "passed", (pid, key, proof.get(key))
    assert proof.get("minimizerFixedPoint") is True
    assert proof.get("networkValidation") == "not_authoritative_in_github_waf_limited"
    assert proof.get("livePlaybackValidated") is False
    assert proof.get("fullOkClaimed") is False
    assert row.get("activation_mode") == OFFLINE_MODE
    assert row.get("check_mode") == OFFLINE_MODE
    assert row.get("check_status") == "live_unverified"
    assert row.get("activation_eligible") is True
    assert row.get("strict_activation_eligible") is False
    assert row.get("runtime_evidence_eligible") is False
    assert list(row.get("activation_blockers") or []) == [OFFLINE_BLOCKER]

    stage_row = stage_rows.get(pid)
    assert isinstance(stage_row, dict), f"{pid}: stage row missing"
    assert stage.get("stageTraceStatus") == "historical-activated-rematerialized"
    assert str(stage.get("stageTraceNote") or "").strip()
    pending_filename = str(stage_row.get("pendingFilename") or "")
    assert pending_filename.startswith("providers/"), (pid, pending_filename)
    assert Path(pending_filename).name == f"{pid}--nuvio--{historical_sha[:16]}.js", (
        pid,
        pending_filename,
        historical_sha,
    )
    assert stage_row.get("pendingSha256") == historical_sha, (
        pid,
        stage_row.get("pendingSha256"),
        historical_sha,
    )
    initial_sha = str(stage_row.get("stageInitialSha256") or "").strip().casefold()
    initial_filename = str(stage_row.get("stageInitialFilename") or "")
    assert proof.get("stageInitialSha256") == initial_sha, (
        pid,
        "stage initial binding mismatch",
    )
    assert initial_filename.startswith("provider-disabled/"), (pid, initial_filename)
    assert Path(initial_filename).name == f"{pid}--nuvio--{initial_sha[:16]}.js", (
        pid,
        initial_filename,
        initial_sha,
    )
    assert stage_row.get("pendingFixedPoint") is True, f"{pid}: pending fixed point missing"
    activation_row = activation_rows.get(pid)
    assert activation_row == {"provider": pid, **proof}, f"{pid}: activation proof mismatch"

    record = catalog_rows.get(pid)
    assert isinstance(record, dict), f"{pid}: catalog row missing"
    scraper = record.get("scraper") or {}
    assert scraper.get("filename") == relative, f"{pid}: catalog filename mismatch"
    assert scraper.get("name") == manifest_name, (pid, scraper.get("name"), manifest_name)

    material_row = materialization_rows.get(pid)
    assert isinstance(material_row, dict), f"{pid}: materialization row missing"
    assert material_row.get("file") == relative, f"{pid}: materialization file mismatch"
    assert material_row.get("sha256") == digest, f"{pid}: materialization sha mismatch"

print("provider onboarding release proof guard passed " f"providers={len(PROVIDERS)}")

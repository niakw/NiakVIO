#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Verify exact raw-byte publication proof for every active provider.

Provider JavaScript transformation is disabled. Publication records the validated
SHA verbatim; this verifier rejects byte, proof-metadata or build-input drift.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from provider_byte_stability import BYTE_STABILITY_VERSION

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifest.json"
VF_MANIFEST = ROOT / "vf" / "manifest.json"
PROVENANCE = ROOT / "PROVENANCE.json"
PROVIDERS = ROOT / "providers"
SUPPORTED_CONTRACT_SCHEMAS = {2, 3, 4}


def load_object(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected object")
    return value


def active_rows() -> list[tuple[str, Path]]:
    rows: dict[str, Path] = {}
    for manifest_path in (MANIFEST, VF_MANIFEST):
        manifest = load_object(manifest_path)
        for entry in manifest.get("scrapers") or []:
            if not isinstance(entry, dict):
                continue
            provider_id = str(entry.get("id") or "").strip().casefold()
            relative = str(entry.get("filename") or "").strip()
            if not provider_id or not relative:
                continue
            path = (manifest_path.parent / relative).resolve()
            try:
                path.relative_to(PROVIDERS.resolve())
            except ValueError as exc:
                raise ValueError(f"{provider_id}: unsafe published provider path") from exc
            if not path.is_file():
                raise FileNotFoundError(path)
            rows.setdefault(provider_id, path)
    return sorted(rows.items())


def main() -> int:
    provenance = load_object(PROVENANCE)
    provenance_rows = provenance.get("providers")
    if not isinstance(provenance_rows, dict):
        raise ValueError("PROVENANCE.providers must be an object")

    contract = provenance.get("provider_publication_contract")
    contract_schema = int(contract.get("schema_version") or 0) if isinstance(contract, dict) else 0
    if contract_schema not in SUPPORTED_CONTRACT_SCHEMAS:
        raise ValueError("missing current provider publication contract proof")
    if not str(contract.get("sha256") or "").strip():
        raise ValueError("provider publication contract SHA is missing")

    rows = active_rows()
    if int(contract.get("provider_count") or 0) not in {0, len(rows)}:
        raise ValueError(
            f"publication contract provider count mismatch: expected={contract.get('provider_count')} active={len(rows)}"
        )

    checked = 0
    for provider_id, path in rows:
        row = provenance_rows.get(provider_id)
        if not isinstance(row, dict):
            raise ValueError(f"{provider_id}: missing provenance")
        relative = path.relative_to(ROOT.resolve()).as_posix()
        if str(row.get("published_filename") or "") != relative:
            raise ValueError(f"{provider_id}: provenance/public manifest reference mismatch")

        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != str(row.get("sha256") or "").casefold():
            raise ValueError(f"{provider_id}: published provider SHA drift")

        proof = row.get("final_fixed_point")
        if not isinstance(proof, dict):
            raise ValueError(f"{provider_id}: missing final fixed-point proof")
        if int(proof.get("schema_version") or 0) != 1:
            raise ValueError(f"{provider_id}: unsupported final fixed-point proof schema")
        if proof.get("verified") is not True:
            raise ValueError(f"{provider_id}: final fixed point is not verified")
        if proof.get("mangle") is not False:
            raise ValueError(f"{provider_id}: unexpected raw-byte mangle policy")
        if str(proof.get("tool") or "") != "raw-bytes":
            raise ValueError(f"{provider_id}: unexpected fixed-point tool")
        if str(proof.get("tool_version") or "") != BYTE_STABILITY_VERSION:
            raise ValueError(f"{provider_id}: stale fixed-point raw-byte version")
        if str(proof.get("sha256") or "").casefold() != digest:
            raise ValueError(f"{provider_id}: fixed-point proof SHA mismatch")
        if contract_schema >= 3 and not str(row.get("provider_policy_sha256") or "").strip():
            raise ValueError(f"{provider_id}: missing provider-local policy fingerprint")
        if not str(row.get("build_input_sha256") or "").strip():
            raise ValueError(f"{provider_id}: missing publication input fingerprint")
        checked += 1

    if checked < 1:
        raise ValueError("no published provider was checked")
    if checked != len(rows):
        raise ValueError(f"active provider verification mismatch: checked={checked} active={len(rows)}")

    print(
        f"FIELD_FINAL_RAW_BYTE_FIXED_POINT providers={checked} "
        f"tool=raw-bytes version={BYTE_STABILITY_VERSION} mangle=false proof=persisted-sha"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

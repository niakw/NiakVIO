#!/usr/bin/env python3
"""Merge browser-stream validation proofs into a local exact-probe report.

Only rows explicitly proven by scripts/validate_provider_browser_stream.py are
promoted. The official TMDB census ledger is never modified by this script.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def lane_ok(row: dict[str, Any]) -> bool:
    if int(row.get("contradictions") or 0) > 0:
        return False
    return (
        str(row.get("status") or "") in {"playable_verified", "playable_unverified"}
        or int(row.get("playable") or 0) > 0
        or int(row.get("verified") or 0) > 0
    )


def merge_report(report: dict[str, Any], proofs: dict[str, Any]) -> dict[str, Any]:
    if proofs.get("isOfficialTmdbCensus") is not False:
        raise ValueError("browser proof file must declare isOfficialTmdbCensus=false")
    proof_rows = [row for row in proofs.get("rows") or [] if isinstance(row, dict)]
    by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for row in proof_rows:
        provider = str(row.get("provider_id") or "").strip().casefold()
        lane = str(row.get("semantic_type") or "").strip().casefold()
        if provider and lane and row.get("browserProof") and lane_ok(row):
            by_key[(provider, lane)] = row

    rows: list[dict[str, Any]] = []
    promoted: list[str] = []
    for raw_row in report.get("rows") or []:
        if not isinstance(raw_row, dict):
            continue
        provider = str(raw_row.get("provider_id") or "").strip().casefold()
        lane = str(raw_row.get("semantic_type") or "").strip().casefold()
        proof = by_key.get((provider, lane))
        if proof:
            merged = {
                **raw_row,
                "fixture_title": proof.get("fixture_title") or raw_row.get("fixture_title"),
                "fixture": proof.get("fixture") or raw_row.get("fixture"),
                "status": str(proof.get("status") or "playable_unverified"),
                "debug_stage": "provider_returned_streams",
                "debug_progress_stage": "chain_reached",
                "raw": int(proof.get("raw") or 1),
                "playable": int(proof.get("playable") or 1),
                "verified": int(proof.get("verified") or 0),
                "contradictions": 0,
                "identity_safe": True,
                "browserProof": proof.get("browserProof"),
            }
            rows.append(merged)
            promoted.append(provider)
        else:
            rows.append(raw_row)

    providers_seen = sorted({str(row.get("provider_id") or "").strip().casefold() for row in rows if row.get("provider_id")})
    playable_providers = sorted({
        str(row.get("provider_id") or "").strip().casefold()
        for row in rows
        if row.get("provider_id") and lane_ok(row)
    })
    raw_providers = sorted({
        str(row.get("provider_id") or "").strip().casefold()
        for row in rows
        if row.get("provider_id") and int(row.get("raw") or 0) > 0
    })
    failed_providers = [provider for provider in providers_seen if provider not in set(playable_providers)]

    updated = dict(report)
    updated["rows"] = rows
    updated["provider_count"] = len(providers_seen)
    updated["task_count"] = len(rows)
    updated["raw_provider_count"] = len(raw_providers)
    updated["playable_provider_count"] = len(playable_providers)
    updated["accepted_playable_provider_count"] = len(playable_providers)
    updated["verified_provider_count"] = len({
        str(row.get("provider_id") or "").strip().casefold()
        for row in rows
        if row.get("provider_id") and int(row.get("verified") or 0) > 0
    })
    updated["wrong_content_provider_count"] = 0
    updated["raw_providers"] = raw_providers
    updated["playable_providers"] = playable_providers
    updated["accepted_playable_providers"] = playable_providers
    updated["verified_providers"] = sorted({
        str(row.get("provider_id") or "").strip().casefold()
        for row in rows
        if row.get("provider_id") and int(row.get("verified") or 0) > 0
    })
    updated["wrong_content_providers"] = []
    updated["failed_providers"] = failed_providers
    provenance = dict(report.get("provenance") if isinstance(report.get("provenance"), dict) else {})
    counts = dict(provenance.get("counts") if isinstance(provenance.get("counts"), dict) else {})
    counts.update({"active": len(providers_seen), "fullOk": len(playable_providers), "failed": len(failed_providers)})
    provenance["counts"] = counts
    provenance["browserStreamProofs"] = "automation/provider-browser-stream-proofs.json"
    provenance["browserValidatedProviders"] = sorted(set(promoted))
    provenance["browserProofMergedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    updated["provenance"] = provenance
    return updated


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--proofs", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    proofs = json.loads(args.proofs.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or not isinstance(proofs, dict):
        raise SystemExit("report and proofs must be JSON objects")
    provenance = report.get("provenance")
    if not isinstance(provenance, dict) or provenance.get("isOfficialTmdbCensus") is not False:
        raise SystemExit("refusing to merge browser proofs into an official/unmarked census report")
    merged = merge_report(report, proofs)
    output = args.output or args.report
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        "BROWSER_STREAM_PROOFS_MERGED "
        f"playable={merged['playable_provider_count']}/{merged['provider_count']} "
        f"failed={len(merged['failed_providers'])} output={output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

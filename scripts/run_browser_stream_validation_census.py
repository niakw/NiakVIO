#!/usr/bin/env python3
"""Validate failing local-census providers with a real browser stream proof.

Runs scripts/browser_stream_probe.mjs through validate_provider_browser_stream
for every provider in failed_providers (or an explicit list), merges successful
browser proofs into a copy of the local exact-probe report, and never touches
the official TMDB census ledger.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import merge_browser_stream_proofs as merger  # noqa: E402
import validate_provider_browser_stream as validator  # noqa: E402

DEFAULT_REPORT = ROOT / "automation" / "provider-census-local-exact-probe-latest.json"
DEFAULT_PROOFS = ROOT / "automation" / "provider-browser-stream-proofs.json"


def validate_one(
    provider: str,
    rows: list[dict[str, Any]],
    overrides: dict[str, Any],
    *,
    wait_ms: int,
    timeout: int,
    max_pages: int,
) -> dict[str, Any] | None:
    failing_rows = sorted(
        [row for row in rows if not bool(row.get("playable")) and str(row.get("status") or "") != "playable_unverified"],
        key=lambda row: str(row.get("semantic_type") or ""),
    )
    if not failing_rows:
        return None
    for row in failing_rows:
        fixture = row.get("fixture") if isinstance(row.get("fixture"), dict) else {}
        if not fixture:
            continue
        lane = str(row.get("semantic_type") or fixture.get("mediaType") or fixture.get("category") or "movie").casefold()
        urls = validator.build_candidate_urls(provider, fixture, overrides)
        if not urls:
            continue
        result = validator.run_browser_probe(
            urls,
            wait_ms=wait_ms,
            timeout=timeout,
            max_pages=max_pages,
            fixture_title=str(fixture.get("title") or ""),
            fixture_id=str(fixture.get("tmdbId") or ""),
        )
        if not result.get("ok") or not isinstance(result.get("proof"), dict):
            continue
        proof = validator.make_proof_row(provider, lane, fixture, result, source_sha="")
        print(
            "BROWSER_STREAM_VALIDATED "
            f"provider={provider} lane={lane} host={proof['browserProof'].get('host')} "
            f"kind={proof['browserProof'].get('mediaKind')} "
            f"segment_bytes={proof['browserProof'].get('segmentBytes')}",
            flush=True,
        )
        return proof
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--proofs", type=Path, default=DEFAULT_PROOFS)
    parser.add_argument("--merged-report", type=Path, default=None)
    parser.add_argument("--providers", default="")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--wait-ms", type=int, default=12000)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-pages", type=int, default=6)
    args = parser.parse_args()

    report = validator.load_json(args.report)
    provenance = report.get("provenance") if isinstance(report.get("provenance"), dict) else {}
    if provenance.get("isOfficialTmdbCensus") is not False:
        raise SystemExit("refusing browser validation against an official/unmarked census report")
    overrides = validator.load_json(validator.OVERRIDES) if validator.OVERRIDES.is_file() else {}
    all_by_provider: dict[str, list[dict[str, Any]]] = {}
    for row in report.get("rows") or []:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("provider_id") or "").strip().casefold()
        if provider:
            all_by_provider.setdefault(provider, []).append(row)
    failed = [str(value).strip().casefold() for value in report.get("failed_providers") or [] if str(value).strip()]
    requested = [value.strip().casefold() for value in str(args.providers or "").split(",") if value.strip()]
    targets = requested or failed
    targets = [provider for provider in dict.fromkeys(targets) if provider in all_by_provider]
    if args.limit and args.limit > 0:
        targets = targets[: args.limit]
    if not targets:
        print("BROWSER_STREAM_VALIDATION no_targets")
        return 0

    workers = max(1, min(int(args.workers), 6))
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(
                validate_one,
                provider,
                all_by_provider[provider],
                overrides,
                wait_ms=args.wait_ms,
                timeout=args.timeout,
                max_pages=args.max_pages,
            ): provider
            for provider in targets
        }
        for future in concurrent.futures.as_completed(futures):
            provider = futures[future]
            try:
                proof = future.result()
            except Exception as exc:  # noqa: BLE001
                print(f"BROWSER_STREAM_VALIDATION_ERROR provider={provider} error={type(exc).__name__}", flush=True)
                continue
            if proof:
                proof["browserProof"]["sourceSha"] = str(provenance.get("sourceSha") or "")
                results.append(proof)

    results.sort(key=lambda row: (str(row.get("provider_id") or ""), str(row.get("semantic_type") or "")))
    proofs_payload = validator.upsert_proof_file(
        args.proofs, results, source_sha=str(provenance.get("sourceSha") or "")
    )
    print(
        "BROWSER_STREAM_VALIDATION_DONE "
        f"targets={len(targets)} validated={len(results)} "
        f"proof_rows={len(proofs_payload.get('rows') or [])} proofs={args.proofs}",
        flush=True,
    )
    if args.merged_report:
        merged = merger.merge_report(report, proofs_payload)
        args.merged_report.parent.mkdir(parents=True, exist_ok=True)
        args.merged_report.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(
            "BROWSER_STREAM_VALIDATION_MERGED "
            f"playable={merged['playable_provider_count']}/{merged['provider_count']} "
            f"failed={len(merged['failed_providers'])} output={args.merged_report}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

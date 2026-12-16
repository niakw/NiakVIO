#!/usr/bin/env python3
"""Isolated source route recovery for a bounded Fast Brain family cohort.

Use the canonical per-provider fail-soft machinery from the v6 pipeline.
Each timed-out/WAF provider yields its own non-authoritative failure receipt
while completed siblings retain exact current-run routes and task evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from run_provider_repair_pipeline_v6 import run_targeted_route_recovery_fail_soft


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", action="append", required=True)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=55)
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    provider_ids = list(dict.fromkeys(
        str(value or "").strip().casefold().replace("_", "-")
        for value in args.provider if str(value or "").strip()
    ))
    if not provider_ids or len(provider_ids) > 10:
        raise SystemExit("fast fail-soft cohort requires 1..10 exact providers")
    result = run_targeted_route_recovery_fail_soft(
        provider_ids,
        repair_workers=max(1, min(args.workers, 8)),
        request_timeout=max(15, min(args.timeout, 120)),
        attempts=max(1, min(args.attempts, 4)),
        output_path=args.out if args.out.is_absolute() else Path(__file__).resolve().parents[1] / args.out,
    )
    if int(result.get("providerCount") or 0) != len(provider_ids):
        raise SystemExit("source recovery lost a provider receipt")
    source_sha = str(os.environ.get("GITHUB_SHA") or "").strip().lower()
    run_id = str(os.environ.get("GITHUB_RUN_ID") or "").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", source_sha) or not re.fullmatch(r"[0-9]+", run_id):
        raise SystemExit("source proof needs exact GitHub run SHA/id before Brain handoff")
    result["executionSourceSha"] = source_sha
    result["executionRunId"] = run_id
    target = args.out if args.out.is_absolute() else Path(__file__).resolve().parents[1] / args.out
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8")
    print(
        "FIELD_PROVIDER_FAST_SOURCE_RECEIPTS "
        f"providers={len(provider_ids)} proven={result['providersWithProvenRoutes']} "
        f"blocked={sum(row.get('status') in {'route-recovery-timeout', 'route-recovery-error', 'transport-blocked'} for row in result['providers'])} "
        "publication_authority=false",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

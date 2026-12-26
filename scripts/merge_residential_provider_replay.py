#!/usr/bin/env python3
"""Attach a privacy-safe summary of full provider replay through residential egress."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any


def load(path: Path) -> dict[str, Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(path)
    return value


def _tmdb_summary(row: dict[str, Any], samples: list[dict[str, Any]]) -> dict[str, Any] | None:
    def integer(value: object) -> int | None:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return None
        return number if number >= 0 else None

    def token(value: object, fallback: str = "") -> str:
        text = str(value or "").strip()
        return text[:64] if text and all(ch.isalnum() or ch in "_.:-" for ch in text) else fallback

    sources = [
        sample.get("debug_tmdb_metadata")
        for sample in samples
        if isinstance(sample.get("debug_tmdb_metadata"), dict)
    ]
    if not sources and isinstance(row.get("debug_tmdb_metadata"), dict):
        sources = [row["debug_tmdb_metadata"]]
    if not sources:
        return None
    attempts = sum(integer(source.get("attempts")) or 0 for source in sources)
    failure_count = sum(integer(source.get("failureCount")) or 0 for source in sources)
    timeouts = sorted({
        timeout for source in sources
        for timeout in [integer(source.get("configuredTimeoutMs"))]
        if timeout is not None
    })
    failures: list[dict[str, Any]] = []
    seen: set[tuple[object, ...]] = set()
    for source in sources:
        value = source.get("lastFailure")
        if not isinstance(value, dict):
            continue
        safe = {
            "event": token(value.get("event"), "failure"),
            "error": token(value.get("error"), "Error"),
            "errorCode": token(value.get("errorCode")),
            "status": integer(value.get("status")) or 0,
            "timeoutMs": integer(value.get("timeoutMs")),
            "durationMs": integer(value.get("durationMs")),
        }
        key = (safe["event"], safe["error"], safe["errorCode"], safe["status"], safe["timeoutMs"])
        if key in seen:
            continue
        seen.add(key)
        failures.append(safe)
        if len(failures) >= 4:
            break
    if attempts <= 0 and failure_count <= 0:
        return None
    return {
        "host": "api.themoviedb.org",
        "configuredTimeoutMs": timeouts[0] if len(timeouts) == 1 else (timeouts or None),
        "attempts": attempts,
        "failureCount": failure_count,
        "failures": failures,
    }


def summarize(replay: dict[str, Any]) -> dict[str, Any]:
    providers=sorted({str(v).strip().casefold() for v in replay.get("providers") or [] if str(v).strip()})
    rows=[]
    for row in replay.get("rows") or []:
        if not isinstance(row,dict):
            continue
        provider=str(row.get("provider_id") or row.get("provider") or "").strip().casefold()
        if not provider:
            continue
        samples=[
            sample for sample in row.get("samples") or []
            if isinstance(sample,dict)
        ]
        sample_stages=sorted({
            str(sample.get("debug_stage") or "").strip().casefold()
            for sample in samples
            if str(sample.get("debug_stage") or "").strip()
        })
        sample_statuses=sorted({
            str(sample.get("status") or "").strip().casefold()
            for sample in samples
            if str(sample.get("status") or "").strip()
        })
        sample_progress=sorted({
            str(sample.get("debug_progress_stage") or "").strip().casefold()
            for sample in samples
            if str(sample.get("debug_progress_stage") or "").strip()
        })
        summary_row = {
            "provider":provider,
            "providerArtifactSha256":str(row.get("provider_artifact_sha256") or "").strip().casefold(),
            "lane":str(row.get("semantic_type") or row.get("lane") or "").strip().casefold(),
            "status":str(row.get("status") or ""),
            "debugStage":str(row.get("debug_stage") or ""),
            "sampleCount":len(samples),
            "sampleDebugStages":sample_stages,
            "sampleStatuses":sample_statuses,
            "sampleProgressStages":sample_progress,
            "raw":int(row.get("raw") or 0),
            "playable":int(row.get("playable") or 0),
            "verified":int(row.get("verified") or 0),
            "contradictions":int(row.get("contradictions") or 0),
            "identitySafe":row.get("identity_safe") is True,
        }
        tmdb = _tmdb_summary(row, samples)
        if tmdb is not None:
            summary_row["tmdbMetadata"] = tmdb
        rows.append(summary_row)
    return {
        "available":True,
        "profile":"tailscale-residential-exit",
        "providerBundleDigestAuthority":"executed-global-vf-published-bytes",
        "providerCount":len(providers),
        "providers":providers,
        "rawProviders":sorted({str(v).strip().casefold() for v in replay.get("raw_providers") or [] if str(v).strip()}),
        "playableProviders":sorted({str(v).strip().casefold() for v in replay.get("playable_providers") or [] if str(v).strip()}),
        "verifiedProviders":sorted({str(v).strip().casefold() for v in replay.get("verified_providers") or [] if str(v).strip()}),
        "wrongContentProviders":sorted({str(v).strip().casefold() for v in replay.get("wrong_content_providers") or [] if str(v).strip()}),
        "rows":rows,
        "privacy":{
            "exitNodeNamePersisted":False,
            "tailscaleAddressPersisted":False,
            "residentialPublicIpPersisted":False,
            "responseBodiesPersisted":False,
            "cookiesPersisted":False,
        },
    }


def merge(waf: dict[str, Any], replay: dict[str, Any]) -> dict[str, Any]:
    out=copy.deepcopy(waf)
    out["residentialProviderReplay"]=summarize(replay)
    return out


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--waf",type=Path,required=True)
    ap.add_argument("--replay",type=Path,required=True)
    ap.add_argument("--output",type=Path,required=True)
    args=ap.parse_args()
    out=merge(load(args.waf),load(args.replay))
    args.output.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    summary=out["residentialProviderReplay"]
    print(
        "FIELD_RESIDENTIAL_PROVIDER_REPLAY "
        f"providers={summary['providerCount']} playable={len(summary['playableProviders'])} "
        f"verified={len(summary['verifiedProviders'])} wrong={len(summary['wrongContentProviders'])}"
    )
    return 0


if __name__=="__main__":
    raise SystemExit(main())

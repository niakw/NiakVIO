#!/usr/bin/env python3
"""Attach a privacy-safe summary of full provider replay through residential egress."""
from __future__ import annotations

import argparse
import copy
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

_SENSITIVE_QUERY_KEY = re.compile(r"api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce", re.I)
_CREDENTIAL_SHAPES = (
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    re.compile(r"\btskey-[A-Za-z0-9_-]{20,}\b"),
)


def load(path: Path) -> dict[str, Any]:
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):
        raise ValueError(path)
    return value


def _redact_credential_shapes(value: object) -> str:
    text = str(value or "")
    for pattern in _CREDENTIAL_SHAPES:
        text = pattern.sub("redacted", text)
    return text


def _safe_token(value: object, fallback: str = "", limit: int = 64) -> str:
    text = _redact_credential_shapes(value).strip()
    if not text or len(text) > limit:
        return fallback
    return text if re.fullmatch(r"[A-Za-z0-9_.:/-]+", text) else fallback


def _is_opaque_short_param(name: str, value: str) -> bool:
    if len(name.strip()) > 2:
        return False
    if len(value) < 8 or value.isdigit():
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9._~+/=-]+", value))


def _safe_fetch_url(raw: object) -> str:
    text = _redact_credential_shapes(str(raw or "").strip())
    try:
        parts = urlsplit(text)
        if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
            return ""
        host = parts.hostname.casefold()
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        try:
            port = parts.port
        except ValueError:
            port = None
        netloc = host + (f":{port}" if port else "")
        path = quote(parts.path or "/", safe="/:@!$&'()*+,;=-._~%")
        params: list[tuple[str, str]] = []
        for name, value in parse_qsl(parts.query, keep_blank_values=True):
            safe_value = "redacted" if _SENSITIVE_QUERY_KEY.search(name) or _is_opaque_short_param(name, value) else _redact_credential_shapes(value)
            params.append((name, safe_value))
        safe = urlunsplit((parts.scheme.casefold(), netloc, path, urlencode(params), ""))
        return _redact_credential_shapes(safe).replace("\r", "").replace("\n", "")[:500]
    except ValueError:
        return ""


def _fetch_status(row: dict[str, Any]) -> int:
    try:
        value = int(row.get("status") or 0)
    except (TypeError, ValueError):
        return 0
    return value if value >= 0 else 0


def _last_failed_fetch(row: dict[str, Any]) -> dict[str, Any] | None:
    fetches = row.get("debug_fetches") if isinstance(row.get("debug_fetches"), list) else []
    failed: list[tuple[dict[str, Any], str]] = []
    for item in fetches:
        if not isinstance(item, dict):
            continue
        safe_url = _safe_fetch_url(item.get("url"))
        if not safe_url:
            continue
        try:
            host = str(urlsplit(safe_url).hostname or "").casefold()
        except ValueError:
            host = ""
        if host == "api.themoviedb.org":
            continue
        status = _fetch_status(item)
        challenge = _safe_token(item.get("challenge"))
        error = _safe_token(item.get("error"))
        if not challenge and not error and status < 400:
            continue
        failed.append((item, safe_url))
    if not failed:
        return None
    item, safe_url = failed[-1]
    status = _fetch_status(item)
    challenge = _safe_token(item.get("challenge"))
    error = _safe_token(item.get("error")) or ("HttpStatusError" if status >= 400 else "")
    trace: dict[str, Any] = {
        "url": safe_url,
        "httpStatus": status,
        "error": error,
        "errorCode": _safe_token(item.get("error_code") if item.get("error_code") is not None else item.get("errorCode")),
        "challenge": challenge,
    }
    final_url = _safe_fetch_url(item.get("response_url"))
    if final_url and final_url != safe_url:
        trace["finalUrl"] = final_url
    return trace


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
        failed_fetch = _last_failed_fetch(row)
        if failed_fetch is not None:
            summary_row["lastFailedFetch"] = failed_fetch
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


def _failed_fetch_log_lines(summary: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    for row in summary.get("rows") or []:
        if not isinstance(row, dict):
            continue
        trace = row.get("lastFailedFetch")
        if not isinstance(trace, dict):
            continue
        parts = [
            "FIELD_RESIDENTIAL_PROVIDER_REPLAY_FAILED_FETCH",
            f"provider={_safe_token(row.get('provider')) or 'unknown'}",
            f"lane={_safe_token(row.get('lane')) or 'unknown'}",
            f"stage={_safe_token(row.get('debugStage')) or 'unknown'}",
            f"http_status={_safe_token(trace.get('httpStatus')) or '0'}",
            f"error={_safe_token(trace.get('error')) or 'none'}",
            f"error_code={_safe_token(trace.get('errorCode')) or 'none'}",
            f"challenge={_safe_token(trace.get('challenge')) or 'none'}",
            f"url={_safe_fetch_url(trace.get('url')) or 'none'}",
        ]
        if trace.get("finalUrl"):
            parts.append(f"final_url={_safe_fetch_url(trace.get('finalUrl')) or 'none'}")
        lines.append(" ".join(parts))
    return lines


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
    for line in _failed_fetch_log_lines(summary):
        print(line)
    return 0


if __name__=="__main__":
    raise SystemExit(main())

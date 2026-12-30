#!/usr/bin/env python3
"""Parse transient Android logcat into strictly enumerated Brain diagnostics.

Do NOT save or echo raw logcat, provider console strings, signed stream URLs,
cookies, script source, headers, names or exception messages. Only the
source-pinned official native runner may produce this bounded observation.
"""
from __future__ import annotations

import argparse
import base64
import re
import sys

PHASE_PATTERNS = (
    ("call", re.compile(r"\bCalling getStreams with tmdbId=", re.I)),
    ("result", re.compile(r"\bgetStreams returned:\s*\d+\s*streams", re.I)),
    ("error", re.compile(r"\bgetStreams error\s*:", re.I)),
    ("missing_export", re.compile(r"\bgetStreams function not found\b", re.I)),
)
ERROR_KINDS = (
    ("reference_error", re.compile(r"ReferenceError|not defined", re.I)),
    ("type_error", re.compile(r"TypeError", re.I)),
    ("syntax_error", re.compile(r"SyntaxError", re.I)),
    ("timeout", re.compile(r"TimeoutError|timed out", re.I)),
    ("network_error", re.compile(r"NetworkError|Failed to fetch", re.I)),
    ("http_error", re.compile(r"\bHTTP[ _-]?(?:401|403|404|429|500|503)\b", re.I)),
)
TAG = re.compile(r"\b[VDIWEF]/Plugin:([^\s(]+)\s*\(\s*\d+\):\s*(.*)$")
# Official NuvioTV logs network/QuickJS bridge problems to PluginRuntime,
# *not* to the dynamic Plugin:<provider> tag. Keep this separate: no provider
# ownership, URLs, request headers, response bodies, or exception messages.
RUNTIME_TAG = re.compile(r"\b[VDIWEF]/PluginRuntime\s*\(\s*\d+\):\s*(.*)$")
RUNTIME_PHASE_PATTERNS = (
    ("async_fetch_error", re.compile(r"\bAsync fetch bridge error\b", re.I)),
    ("fetch_error", re.compile(r"\bFetch error\s*:", re.I)),
    ("execution_error", re.compile(r"\bPlugin execution failed\s*:", re.I)),
    ("result_parse_error", re.compile(r"\bFailed to parse results\s*:", re.I)),
    ("response_decode_error", re.compile(r"\bFailed to read/decode response body\b", re.I)),
    ("fetch_status", re.compile(r"\bFetch result:\s*[1-5]\d{2}\b", re.I)),
    ("compile_error", re.compile(r"\bFailed to compile (?:polyfill|crypto-js|call code)\b", re.I)),
)
TV_FETCH_FAILURE_DIAGNOSTIC = re.compile(
    r"NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1\s+"
    r"method=(GET|POST|OTHER)\s+"
    r"path_class=(hls_path|dash_path|subs_path|streams_path|api_path|altcha_path|other_path)\s+"
    r"host_bucket=(none|h[0-9a-f])\s+"
    r"elapsed_ms=(\d{1,6})\s+"
    r"error_kind=(socket_timeout|interrupted_io|timeout_message|media_probe_rejected|other)\b"
)
RUNTIME_ERROR_KINDS = (
    # Official NuvioTV's PluginRuntime logs e.message (often *without* the
    # exception class). Match only stable failure-language, never persist
    # request URLs/credentials, exception text or remote hostnames.
    ("tls_error", re.compile(
        r"SSLHandshakeException|SSLPeerUnverifiedException|CertPathValidator"
        r"|certificate verify|Trust anchor for certification path not found"
        r"|PKIX path building|hostname[^\\n]{0,80}not verified|TLS|SSL", re.I)),
    ("dns_error", re.compile(
        r"UnknownHostException|Name or service not known|DNS"
        r"|unable to resolve host|no address associated with hostname"
        r"|temporary failure in name resolution|name resolution failed"
        r"|nodename nor servname", re.I)),
    ("timeout", re.compile(
        r"TimeoutException|SocketTimeoutException|timed out|timeout"
        r"|deadline exceeded|read timed out", re.I)),
    ("connection_error", re.compile(
        r"ConnectException|Connection reset|ECONN|Broken pipe"
        r"|failed to connect|Network is unreachable|Connection refused"
        r"|No route to host", re.I)),
    ("http_error", re.compile(r"\bHTTP[ _-]?(?:401|403|404|429|500|503)\b", re.I)),
    ("runtime_error", re.compile(r"ReferenceError|TypeError|SyntaxError", re.I)),
)


def field(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", value))


def normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.casefold())


def extract_line(line: str, provider: str, fixture: str) -> dict[str, str] | None:
    match = TAG.search(line)
    if not match:
        return None
    tag, message = match.groups()
    # Tags may have the official repository UUID before the provider ID; a
    # source from a different scraper cannot be assigned to this provider.
    # Official NuvioTV scraperId is "<repository-id>:<canonical-provider-id>".
    # Substring/normalization joins can wrongly attribute another provider.
    if tag.rsplit(":", 1)[-1].casefold() != provider:
        return None
    phase = next((name for name, pattern in PHASE_PATTERNS if pattern.search(message)), "")
    if not phase:
        return None
    result = {
        "phase": phase,
        "category": "none",
        "requestType": "unknown",
        "count": "0",
        "fixture": fixture,
        "provider": provider,
    }
    if phase == "call":
        media = re.search(r"\btype=(movie|anime|tv)\b", message, re.I)
        if media:
            result["requestType"] = media.group(1).lower()
    if phase == "result":
        count = re.search(r"\bgetStreams returned:\s*(\d+)\s*streams", message, re.I)
        if count:
            result["count"] = str(min(100, int(count.group(1))))
    if phase == "error":
        result["category"] = next(
            (name for name, pattern in ERROR_KINDS if pattern.search(message)),
            "unspecified_js_exception",
        )
    return result



def runtime_response_hints(message: str) -> tuple[str, str]:
    """Classify transient official fetch logs without retaining URLs or body text.

    The first 300 response characters are a *prefix*, never a parsed response
    or correct-content witness. Host, signed path, query and body are not
    emitted, hashed or persisted. PluginRuntime is global and unattributed.
    """
    from urllib.parse import urlsplit

    # Official NuvioTV: Fetch result: <status> ... url=... bodyLen=N
    # bodyPreview=<first 300 characters>. No URL/body is ever returned.
    marker = re.search(
        r"\burl=(https?://\S+)\s+bodyLen=(\d{1,8})\s+bodyPreview=",
        message[:8192], re.I,
    )
    if marker is None:
        return "unknown", "unknown"
    # Only the official TMDB origin is classified as Core metadata traffic.
    # This never identifies the owning provider and never retains URLs or keys.
    parsed_url = urlsplit(marker.group(1))
    path = parsed_url.path.lower()
    if (parsed_url.hostname or "").lower() == "api.themoviedb.org":
        if re.fullmatch(r"/3/(?:movie|tv)/\d{1,12}", path):
            kind = "tmdb_metadata"
        elif re.fullmatch(r"/3/tv/\d{1,12}/season/\d{1,4}/episode/\d{1,4}", path):
            kind = "tmdb_episode"
        else:
            kind = "tmdb_other"
    elif path.endswith(".m3u8"):
        kind = "hls_manifest"
    elif path.endswith(".mpd"):
        kind = "dash_manifest"
    elif re.search(r"(?:^|/)(?:episodes?\.js|saisons?\.js)$", path):
        kind = "episode_script"
    elif path.endswith(".js"):
        kind = "javascript_asset"
    elif re.search(r"(?:^|/)(?:search|recherche|lookup)(?:/|\.json$|$)", path):
        kind = "search_path_hint"
    elif re.search(r"(?:^|/)(?:episode|ep|saison|season)(?:[-_/]|$)", path):
        kind = "episode_path_hint"
    elif re.search(r"(?:^|/)(?:embed|player|watch|play)(?:[-_/]|$)", path):
        kind = "player_path_hint"
    else:
        kind = "unknown"

    length = int(marker.group(2))
    preview = message[marker.end():marker.end() + 300].lstrip("\ufeff \r\n\t")
    if length == 0:
        shape = "empty_body"
    elif preview.startswith("#EXTM3U"):
        shape = "hls_prefix"
    elif preview.startswith("<MPD") or preview.startswith("<?xml"):
        shape = "xml_prefix"
    elif re.match(r"(?i)<!doctype\s+html|<html\b|<head\b|<body\b", preview):
        shape = "html_prefix"
    elif preview.startswith("{"):
        shape = "json_object_prefix"
    elif preview.startswith("["):
        shape = "json_array_prefix"
    elif re.match(r"(?i)(?:var|let|const|function|import|export)\b|(?:window|document)\.", preview):
        shape = "javascript_prefix"
    else:
        shape = "unknown"
    return kind, shape


def extract_fetch_diagnostic(line: str) -> dict[str, str] | None:
    match = RUNTIME_TAG.search(line)
    if not match:
        return None
    marker = TV_FETCH_FAILURE_DIAGNOSTIC.search(match.group(1))
    if marker is None:
        return None
    elapsed = int(marker.group(4))
    if elapsed < 0 or elapsed > 120000:
        return None
    return {
        "method": marker.group(1),
        "pathClass": marker.group(2),
        "hostBucket": marker.group(3),
        "elapsedMs": str(elapsed),
        "errorKind": marker.group(5),
    }


def extract_runtime_line(line: str) -> dict[str, str] | None:
    match = RUNTIME_TAG.search(line)
    if not match:
        return None
    message = match.group(1)
    phase = next((name for name, pattern in RUNTIME_PHASE_PATTERNS if pattern.search(message)), "")
    if not phase:
        return None
    status = re.search(r"\bFetch result:\s*([1-5])\d{2}\b", message, re.I)
    category = "none" if phase == "fetch_status" else next(
        (name for name, pattern in RUNTIME_ERROR_KINDS if pattern.search(message)),
        "unclassified_runtime_error",
    )
    resource_kind, response_shape = (
        runtime_response_hints(message) if phase == "fetch_status"
        else ("unknown", "unknown")
    )
    return {
        "phase": phase,
        "category": category,
        "httpClass": status.group(1) + "xx" if status else "unknown",
        "resourceKindHint": resource_kind,
        "responseShapeHint": response_shape,
        "owner": "client_runtime_unattributed",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--client", choices=("tv", "mobile", "desktop"), required=True)
    args = parser.parse_args()
    provider, fixture = args.provider.casefold(), args.fixture.casefold()
    if not field(provider) or not field(fixture):
        parser.error("target provider and fixture must be canonical identifiers")
    provider64 = base64.urlsafe_b64encode(provider.encode("ascii")).decode("ascii").rstrip("=")
    count = 0
    runtime_observed = 0
    quickjs_phase_counts = {name: 0 for name, _ in PHASE_PATTERNS}
    quickjs_last_terminal: tuple[str, int] | None = None
    runtime_phase_counts: dict[str, int] = {}
    runtime_http_class_counts: dict[str, int] = {}
    # Keep bounded enums only. First-50 raw events can hide late HTTP
    # 4xx/5xx and incorrectly report 2xx-only to the diagnostic Brain.
    runtime_unique: dict[tuple[str, ...], dict[str, str]] = {}
    fetch_failure_diagnostics: list[tuple[str, ...]] = []
    runtime_class_witness: dict[str, dict[str, str]] = {}
    runtime_failure_witness: dict[tuple[str, str], dict[str, str]] = {}
    # At most 6 HTTP classes * 8 resource kinds * 8 response shapes.
    # Retain late meaningful pairs even if the first 128 raw signatures fill.
    runtime_shape_witness: dict[tuple[str, str, str], dict[str, str]] = {}
    last_observed_request_type = "unknown"

    def signature(row: dict[str, str]) -> tuple[str, ...]:
        return tuple(row[key] for key in (
            "phase", "category", "httpClass", "resourceKindHint",
            "responseShapeHint", "owner",
        ))

    for line in sys.stdin:
        result = extract_line(line, provider, fixture)
        if result is None:
            fetch_diagnostic = extract_fetch_diagnostic(line) if args.client == "tv" else None
            if fetch_diagnostic is not None:
                key = tuple(fetch_diagnostic[k] for k in (
                    "method", "pathClass", "hostBucket", "elapsedMs", "errorKind",
                ))
                if key not in fetch_failure_diagnostics and len(fetch_failure_diagnostics) < 32:
                    fetch_failure_diagnostics.append(key)
                continue
            runtime = extract_runtime_line(line) if args.client == "tv" else None
            if runtime is not None:
                runtime_observed = min(999999, runtime_observed + 1)
                runtime_phase_counts[runtime["phase"]] = min(
                    999999, runtime_phase_counts.get(runtime["phase"], 0) + 1
                )
                if runtime["phase"] == "fetch_status":
                    runtime_http_class_counts[runtime["httpClass"]] = min(
                        999999, runtime_http_class_counts.get(runtime["httpClass"], 0) + 1
                    )
                # Class witnesses cover the entire captured fixture log,
                # independently of the 50-record output sample.
                if runtime["phase"] == "fetch_status":
                    runtime_class_witness.setdefault(runtime["httpClass"], runtime)
                    if (runtime["resourceKindHint"] != "unknown"
                            or runtime["responseShapeHint"] != "unknown"):
                        hint_key = (runtime["httpClass"], runtime["resourceKindHint"],
                                    runtime["responseShapeHint"])
                        runtime_shape_witness.setdefault(hint_key, runtime)
                else:
                    runtime_failure_witness.setdefault(
                        (runtime["phase"], runtime["category"]), runtime)
                key = signature(runtime)
                if key not in runtime_unique and len(runtime_unique) < 128:
                    runtime_unique[key] = runtime
            continue
        phase_name = result["phase"]
        quickjs_phase_counts[phase_name] = min(
            999999, quickjs_phase_counts.get(phase_name, 0) + 1
        )
        if phase_name == "call":
            last_observed_request_type = result["requestType"]
        elif phase_name in {"result", "error", "missing_export"}:
            if result["requestType"] == "unknown" and last_observed_request_type in {"movie", "tv", "anime"}:
                result["requestType"] = last_observed_request_type
            last_observed_request_type = "unknown"
            if phase_name == "result":
                try:
                    terminal_count = max(0, min(100, int(result["count"])))
                except (TypeError, ValueError):
                    terminal_count = 0
                quickjs_last_terminal = ("result", terminal_count)
            elif phase_name == "error":
                quickjs_last_terminal = ("error", 0)
            else:
                quickjs_last_terminal = ("missing_export", 0)
        # Do not stop scanning the transport just because 100 QuickJS
        # records have been emitted.
        if count < 100:
            print(
                "FIELD_NATIVE_QUICKJS_DIAGNOSTIC"
                f" client={args.client} fixture={fixture} provider64={provider64}"
                f" phase={result['phase']} category={result['category']}"
                f" request_type={result['requestType']} count={result['count']}",
                flush=True,
            )
            count += 1

    selected: list[dict[str, str]] = []
    emitted: set[tuple[str, ...]] = set()

    def retain(runtime: dict[str, str]) -> None:
        key = signature(runtime)
        if key not in emitted and len(selected) < 50:
            emitted.add(key)
            selected.append(runtime)

    # Every observed HTTP class survives at least once; failures are separate
    # diagnostic families, not inferred provider-owned fetch failures.
    for runtime in (*runtime_class_witness.values(), *runtime_failure_witness.values()):
        retain(runtime)

    # Round-robin across classes rather than selecting the first 48 diverse
    # 2xx responses. Within a class, preserve typed response shape/prefixes
    # before unknown hints. All values are prior sanitizer allowlist enums.
    by_class: dict[str, list[dict[str, str]]] = {}
    for runtime in runtime_shape_witness.values():
        by_class.setdefault(runtime["httpClass"], []).append(runtime)
    for group in by_class.values():
        group.sort(key=lambda row: (
            row["resourceKindHint"] == "unknown",
            row["responseShapeHint"] == "unknown",
            row["responseShapeHint"] == "empty_body",
            signature(row),
        ))
    order = ("5xx", "4xx", "3xx", "2xx", "1xx", "unknown")
    while len(selected) < 50 and any(by_class.values()):
        for http_class in order:
            group = by_class.get(http_class)
            if group:
                retain(group.pop(0))
    for runtime in runtime_unique.values():
        retain(runtime)
    for runtime in selected:
        print(
            "FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC"
            f" client=tv fixture={fixture} provider64={provider64}"
            f" phase={runtime['phase']} category={runtime['category']}"
            f" http_class={runtime['httpClass']}"
            f" resource_kind={runtime['resourceKindHint']}"
            f" response_shape={runtime['responseShapeHint']}"
            " owner=client_runtime_unattributed provider_mutation_allowed=false"
            " proof_authority=false raw_content_logged=false",
            flush=True,
        )
    for phase_name, phase_events in quickjs_phase_counts.items():
        if not phase_events:
            continue
        print(
            "FIELD_NATIVE_QUICKJS_PHASE_DIAGNOSTIC"
            f" client={args.client} fixture={fixture} provider64={provider64}"
            f" phase={phase_name} events={phase_events}"
            " proof_authority=false raw_content_logged=false",
            flush=True,
        )
    if args.client == "tv":
        for method, path_class, host_bucket, elapsed_ms, error_kind in fetch_failure_diagnostics:
            print(
                "FIELD_NATIVE_RUNTIME_FETCH_FAILURE_DIAGNOSTIC"
                f" client=tv fixture={fixture} provider64={provider64}"
                f" method={method} path_class={path_class}"
                f" host_bucket={host_bucket} elapsed_ms={elapsed_ms}"
                f" error_kind={error_kind}"
                " owner=client_runtime_unattributed provider_mutation_allowed=false"
                " proof_authority=false raw_content_logged=false",
                flush=True,
            )
        for phase_name in sorted(runtime_phase_counts):
            print(
                "FIELD_NATIVE_RUNTIME_PHASE_DIAGNOSTIC"
                f" client=tv fixture={fixture} provider64={provider64}"
                f" phase={phase_name} events={runtime_phase_counts[phase_name]}"
                " owner=client_runtime_unattributed proof_authority=false raw_content_logged=false",
                flush=True,
            )
    if quickjs_last_terminal is None:
        blocking_stage = (
            "provider_terminal_not_observed"
            if quickjs_phase_counts.get("call", 0) > 0
            else "not_observed"
        )
    elif quickjs_last_terminal[0] == "error":
        blocking_stage = "provider_error"
    elif quickjs_last_terminal[0] == "missing_export":
        blocking_stage = "provider_export_missing"
    else:
        blocking_stage = "none" if quickjs_last_terminal[1] > 0 else "provider_returned_zero"
    quickjs_phase_summary = ",".join(
        f"{name}:{quickjs_phase_counts.get(name, 0)}" for name, _ in PHASE_PATTERNS
    )
    runtime_phase_summary = ",".join(
        f"{name}:{runtime_phase_counts[name]}" for name in sorted(runtime_phase_counts)
    ) or "none"
    runtime_class_summary = ",".join(
        f"{name}:{runtime_http_class_counts[name]}" for name in sorted(runtime_http_class_counts)
    ) or "none"
    print(
        "FIELD_NATIVE_RUNTIME_LOG_SUMMARY"
        f" client={args.client} fixture={fixture} provider64={provider64}"
        f" events={len(selected)} observed={runtime_observed}"
        " status_classes_scanned=all_observed_log_events"
        " owner=client_runtime_unattributed"
        " provider_mutation_allowed=false proof_authority=false raw_content_logged=false"
        f" phases={runtime_phase_summary} http_classes={runtime_class_summary}",
        flush=True,
    )
    print(
        "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY"
        f" client={args.client} fixture={fixture} provider64={provider64}"
        f" events={count} raw_content_logged=false proof_authority=false"
        f" phases={quickjs_phase_summary} blocking_stage={blocking_stage}"
        " timeout_origin=none",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

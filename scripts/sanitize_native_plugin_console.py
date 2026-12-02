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
    if normalize(provider) not in normalize(tag):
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
    return {
        "phase": phase,
        "category": category,
        "httpClass": status.group(1) + "xx" if status else "unknown",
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
    runtime_count = 0
    # Native plugin console splits request identity and return count over two
    # lines. Without this join, result request_type=unknown cannot match the
    # exact app-selected route and Brain silently loses real zero-stream data.
    last_observed_request_type = "unknown"
    for line in sys.stdin:
        result = extract_line(line, provider, fixture)
        if not result:
            runtime = extract_runtime_line(line) if args.client == "tv" else None
            if runtime is not None and runtime_count < 50:
                print(
                    "FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC"
                    f" client=tv fixture={fixture} provider64={provider64}"
                    f" phase={runtime['phase']} category={runtime['category']}"
                    f" http_class={runtime['httpClass']}"
                    " owner=client_runtime_unattributed provider_mutation_allowed=false"
                    " proof_authority=false raw_content_logged=false",
                    flush=True,
                )
                runtime_count += 1
            continue
        if result["phase"] == "call":
            last_observed_request_type = result["requestType"]
        elif result["phase"] in {"result", "error", "missing_export"}:
            if result["requestType"] == "unknown" and last_observed_request_type in {"movie", "tv", "anime"}:
                result["requestType"] = last_observed_request_type
            # A completed invocation cannot authorize the next result row.
            last_observed_request_type = "unknown"
        # Format is intentionally fixed and contains only short enum/numeric
        # values. The raw message is never copied, including error stacks.
        print(
            "FIELD_NATIVE_QUICKJS_DIAGNOSTIC"
            f" client={args.client} fixture={fixture} provider64={provider64}"
            f" phase={result['phase']} category={result['category']}"
            f" request_type={result['requestType']} count={result['count']}",
            flush=True,
        )
        count += 1
        if count >= 100:
            break
    print(
        "FIELD_NATIVE_RUNTIME_LOG_SUMMARY"
        f" client={args.client} fixture={fixture} provider64={provider64}"
        f" events={runtime_count} owner=client_runtime_unattributed"
        " provider_mutation_allowed=false proof_authority=false raw_content_logged=false",
        flush=True,
    )
    print(
        "FIELD_NATIVE_QUICKJS_DIAGNOSTIC_SUMMARY"
        f" client={args.client} fixture={fixture} provider64={provider64}"
        f" events={count} raw_content_logged=false proof_authority=false",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

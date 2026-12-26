#!/usr/bin/env python3
"""Verify API TMDB reachability through the active WAF egress route.

Runs a bounded Node fetch, matching the metadata transport used by the provider
probe. Logs and persists only status, timings, and sanitized error tokens; API
credentials and response bodies never leave the subprocess.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Callable

HOST = "api.themoviedb.org"
DEFAULT_TIMEOUT_MS = 15000
MIN_TIMEOUT_MS = 1000
MAX_TIMEOUT_MS = 120000

NODE_CHECK = r"""
(async () => {
  const timeoutMs = Number(process.env.NIAKVIO_WAF_TMDB_CHECK_TIMEOUT_MS || '15000');
  const key = String(process.env.TMDB_API_KEY || '').trim();
  const token = String(process.env.TMDB_ACCESS_TOKEN || '').trim();
  const url = new URL('https://api.themoviedb.org/3/movie/106646?language=fr-FR');
  if (key) url.searchParams.set('api_key', key);
  const headers = { Accept: 'application/json' };
  if (token) headers.Authorization = 'Bearer ' + token;
  const started = Date.now();
  const safeToken = (value, fallback) => {
    const text = String(value ?? '').trim();
    return /^[A-Za-z0-9_.:-]{1,64}$/.test(text) ? text : fallback;
  };
  try {
    const response = await fetch(url, {
      method: 'GET',
      headers,
      redirect: 'follow',
      signal: AbortSignal.timeout(timeoutMs),
    });
    console.log(JSON.stringify({
      ok: response.ok === true,
      http_status: Number(response.status || 0),
      duration_ms: Date.now() - started,
      error: '',
      error_code: '',
    }));
  } catch (error) {
    console.log(JSON.stringify({
      ok: false,
      http_status: 0,
      duration_ms: Date.now() - started,
      error: safeToken(error && error.name, 'Error'),
      error_code: safeToken(error && (error.code || (error.cause && error.cause.code)), ''),
    }));
  }
})();
"""


def _integer(value: object) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None


def _token(value: object, fallback: str = "") -> str:
    text = str(value or "").strip()
    return text[:64] if text and all(ch.isalnum() or ch in "_.:-" for ch in text) else fallback


def classify_result(result: dict[str, Any]) -> tuple[bool, str]:
    status = _integer(result.get("http_status")) or 0
    if result.get("ok") is True and 200 <= status < 300:
        return True, "ok"
    error = _token(result.get("error"))
    code = _token(result.get("error_code"))
    if error in {"TimeoutError", "AbortError"} or code in {
        "UND_ERR_CONNECT_TIMEOUT", "UND_ERR_HEADERS_TIMEOUT", "UND_ERR_BODY_TIMEOUT", "ETIMEDOUT",
    }:
        return False, "timeout"
    if code in {"ENOTFOUND", "EAI_AGAIN", "ENODATA"} or error == "DNSException":
        return False, "dns"
    if code in {"ECONNREFUSED", "ECONNRESET", "EHOSTUNREACH", "ENETUNREACH", "UND_ERR_SOCKET"}:
        return False, "connect"
    if error in {"TypeError"} and code in {"DEPTH_ZERO_SELF_SIGNED_CERT", "CERT_HAS_EXPIRED"}:
        return False, "tls"
    if status > 0:
        return False, f"http-{status}"
    if error:
        return False, "transport"
    return False, "invalid-probe-output"


def check(
    timeout_ms: int,
    *,
    env: dict[str, str] | None = None,
    runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    effective_timeout = max(MIN_TIMEOUT_MS, min(int(timeout_ms), MAX_TIMEOUT_MS))
    environment = os.environ.copy() if env is None else dict(env)
    base = {
        "host": HOST,
        "ok": False,
        "httpStatus": 0,
        "timeoutMs": effective_timeout,
        "durationMs": 0,
        "reason": "missing-credential",
        "error": "",
        "errorCode": "",
    }
    if not str(environment.get("TMDB_API_KEY") or "").strip() and not str(
        environment.get("TMDB_ACCESS_TOKEN") or ""
    ).strip():
        return base
    environment["NIAKVIO_WAF_TMDB_CHECK_TIMEOUT_MS"] = str(effective_timeout)
    run = runner or subprocess.run
    try:
        proc = run(
            ["node", "-e", NODE_CHECK],
            capture_output=True,
            text=True,
            timeout=max(15, effective_timeout / 1000 + 15),
            check=False,
            env=environment,
        )
    except subprocess.TimeoutExpired:
        return {**base, "reason": "timeout"}
    except OSError:
        return {**base, "reason": "node-unavailable"}
    result: dict[str, Any] | None = None
    for line in reversed(str(getattr(proc, "stdout", "") or "").splitlines()):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            result = parsed
            break
    if result is None:
        return {**base, "reason": "invalid-probe-output"}
    ok, reason = classify_result(result)
    return {
        **base,
        "ok": ok,
        "httpStatus": _integer(result.get("http_status")) or 0,
        "durationMs": _integer(result.get("duration_ms")) or 0,
        "reason": reason,
        "error": _token(result.get("error")),
        "errorCode": _token(result.get("error_code")),
    }


def trace_line(result: dict[str, Any]) -> str:
    return (
        f"FIELD_WAF_TMDB_ACCESS ok={str(bool(result.get('ok'))).lower()} "
        f"host={HOST} http_status={int(result.get('httpStatus') or 0)} "
        f"timeout_ms={int(result.get('timeoutMs') or 0)} "
        f"duration_ms={int(result.get('durationMs') or 0)} "
        f"reason={_token(result.get('reason'), 'unknown')}"
        + (f" error={_token(result.get('error'))}" if result.get("error") else "")
        + (f" error_code={_token(result.get('errorCode'))}" if result.get("errorCode") else "")
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--timeout-ms",
        type=int,
        default=int(os.environ.get("NIAKVIO_TMDB_METADATA_TIMEOUT_MS", str(DEFAULT_TIMEOUT_MS)) or DEFAULT_TIMEOUT_MS),
    )
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.timeout_ms < MIN_TIMEOUT_MS or args.timeout_ms > MAX_TIMEOUT_MS:
        result = {
            "host": HOST, "ok": False, "httpStatus": 0,
            "timeoutMs": args.timeout_ms, "durationMs": 0,
            "reason": "invalid-timeout", "error": "", "errorCode": "",
        }
        print(trace_line(result))
        return 1
    result = check(args.timeout_ms)
    line = trace_line(result)
    print(line)
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Offline contract for the residential WAF TMDB reachability check."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "verify_waf_tmdb_access.py"
spec = importlib.util.spec_from_file_location("verify_waf_tmdb_access", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

source = SCRIPT.read_text(encoding="utf-8")
for needle in (
    "api.themoviedb.org",
    "AbortSignal.timeout",
    "NIAKVIO_WAF_TMDB_CHECK_TIMEOUT_MS",
    "FIELD_WAF_TMDB_ACCESS",
    "TMDB_API_KEY",
    "TMDB_ACCESS_TOKEN",
    "response bodies never leave the subprocess",
):
    assert needle in source, f"missing TMDB access check contract: {needle}"
assert "http_status" in source and "duration_ms" in source
assert "response.text()" not in source and "response.json()" not in source


def fake_runner(payload: dict, calls: list | None = None):
    def run(args, **kwargs):
        if calls is not None:
            calls.append((list(args), kwargs))
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload) + "\n", stderr="")
    return run


calls: list = []
result = mod.check(
    15000,
    env={"TMDB_API_KEY": "secret-key-must-not-log"},
    runner=fake_runner({"ok": True, "http_status": 200, "duration_ms": 123, "error": "", "error_code": ""}, calls),
)
assert result["ok"] is True and result["reason"] == "ok", result
assert result["httpStatus"] == 200 and result["timeoutMs"] == 15000, result
assert result["durationMs"] == 123, result
assert calls and calls[0][1]["env"]["NIAKVIO_WAF_TMDB_CHECK_TIMEOUT_MS"] == "15000"
assert "secret-key-must-not-log" not in mod.trace_line(result)

for payload, expected in (
    ({"ok": False, "http_status": 0, "duration_ms": 15000, "error": "TimeoutError", "error_code": ""}, "timeout"),
    ({"ok": False, "http_status": 0, "duration_ms": 20, "error": "TypeError", "error_code": "ENOTFOUND"}, "dns"),
    ({"ok": False, "http_status": 0, "duration_ms": 20, "error": "TypeError", "error_code": "ECONNREFUSED"}, "connect"),
    ({"ok": False, "http_status": 401, "duration_ms": 80, "error": "", "error_code": ""}, "http-401"),
):
    outcome = mod.check(15000, env={"TMDB_ACCESS_TOKEN": "secret-token"}, runner=fake_runner(payload))
    assert outcome["ok"] is False and outcome["reason"] == expected, (expected, outcome)
    trace = mod.trace_line(outcome)
    assert "FIELD_WAF_TMDB_ACCESS ok=false" in trace and "secret-token" not in trace

called = []
missing = mod.check(15000, env={}, runner=lambda *a, **k: called.append(1))
assert missing["ok"] is False and missing["reason"] == "missing-credential" and not called, missing

timeout = mod.check(
    15000,
    env={"TMDB_API_KEY": "secret-key"},
    runner=lambda *a, **k: (_ for _ in ()).throw(mod.subprocess.TimeoutExpired("node", 30)),
)
assert timeout["ok"] is False and timeout["reason"] == "timeout", timeout

print("WAF residential TMDB access verification contract passed")

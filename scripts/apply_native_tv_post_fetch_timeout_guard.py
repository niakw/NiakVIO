#!/usr/bin/env python3
"""Apply the policy-listed bounded POST timeout guard to the isolated TV lab.

This is a diagnostic-only runtime guard for the official NuvioTV checkout used
by targeted native corpus runs. It adds one exact, audited timeout and one
bounded failure diagnostic:

* plugin POST calls get ``callTimeout = 8000 ms``;
* GET/other calls and all request/response semantics stay unchanged;
* failed plugin fetches log only bounded enums (method, path class, host
  bucket, elapsed ms, error kind), never a URL, host, path, body or message;
* the guard is never a human-UX, playback or production promotion authority;
* the official checkout must be discarded after the diagnostic run.

The only allowed runtime change is the exact diff validated by
``audit_native_client_checkout.py`` against ``diagnostic_runtime_guards`` in
``automation/native-human-ux-policy.json``.
"""
from __future__ import annotations

import argparse
from pathlib import Path

RUNTIME_RELATIVE = Path(
    "app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt"
)
GUARD_MARKER = "NIAKVIO_TV_POST_FETCH_TIMEOUT_GUARD_V1"
GUARD_TIMEOUT_MS = 8000
DIAGNOSTIC_MARKER = "NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1"

CONST_ANCHOR = "private const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n"
CONST_LINE = f"private const val POST_FETCH_TIMEOUT_MS = {GUARD_TIMEOUT_MS:_}L\n"
CALL_ANCHOR = "            val call = client.newCall(request)\n"
PATCH_BLOCK = (
    f"            // {GUARD_MARKER}\n"
    '            val boundedClient = if (method.equals("POST", ignoreCase = true)) {\n'
    "                client.newBuilder()\n"
    "                    .callTimeout(POST_FETCH_TIMEOUT_MS, TimeUnit.MILLISECONDS)\n"
    "                    .build()\n"
    "            } else {\n"
    "                client\n"
    "            }\n"
    "            val call = boundedClient.newCall(request)\n"
)
START_ANCHOR = '        Log.d(TAG, "Fetch: $method $url bodyKind=$bodyKind")\n'
START_LINE = "        var fetchStartedAtNs = System.nanoTime()\n"
CATCH_ANCHOR = (
    "        } catch (e: Exception) {\n"
    '            Log.e(TAG, "Fetch error: ${e.message}")\n'
)
DIAGNOSTIC_BLOCK = (
    "        } catch (e: Exception) {\n"
    "            val diagnosticHost = try { java.net.URI(url).host.orEmpty().lowercase() } catch (_e: Exception) { \"\" }\n"
    "            val diagnosticPath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { \"\" }\n"
    "            val diagnosticHostBucket = if (diagnosticHost.isEmpty()) \"none\" else \"h\" + Math.floorMod(diagnosticHost.hashCode(), 16)\n"
    "            val diagnosticPathClass = when {\n"
    "                diagnosticPath.endsWith(\".m3u8\", true) || diagnosticPath.contains(\"/hls\", true) -> \"hls_path\"\n"
    "                diagnosticPath.endsWith(\".mpd\", true) -> \"dash_path\"\n"
    "                diagnosticPath.contains(\"/subs\", true) -> \"subs_path\"\n"
    "                diagnosticPath.contains(\"/streams\", true) -> \"streams_path\"\n"
    "                diagnosticPath.startsWith(\"/api/\") -> \"api_path\"\n"
    "                diagnosticPath.startsWith(\"/altcha\", true) -> \"altcha_path\"\n"
    "                else -> \"other_path\"\n"
    "            }\n"
    "            val diagnosticMethod = when (method.uppercase()) {\n"
    "                \"GET\" -> \"GET\"\n"
    "                \"POST\" -> \"POST\"\n"
    "                else -> \"OTHER\"\n"
    "            }\n"
    "            val diagnosticErrorKind = when {\n"
    "                e is java.net.SocketTimeoutException -> \"socket_timeout\"\n"
    "                e is java.io.InterruptedIOException -> \"interrupted_io\"\n"
    "                e.message?.contains(\"timeout\", ignoreCase = true) == true -> \"timeout_message\"\n"
    "                else -> \"other\"\n"
    "            }\n"
    "            val diagnosticElapsedMs = ((System.nanoTime() - fetchStartedAtNs) / 1_000_000L).coerceIn(0L, 120_000L)\n"
    f'            Log.e(TAG, "{DIAGNOSTIC_MARKER} method=$diagnosticMethod path_class=$diagnosticPathClass '
    f'host_bucket=$diagnosticHostBucket elapsed_ms=$diagnosticElapsedMs error_kind=$diagnosticErrorKind")\n'
    '            Log.e(TAG, "Fetch error: ${e.message}")\n'
)


def _validate_existing(text: str) -> None:
    if text.count(CONST_LINE) != 1:
        raise SystemExit("native TV POST fetch guard constant is missing or duplicated")
    if text.count(PATCH_BLOCK) != 1:
        raise SystemExit("native TV POST fetch guard call block is missing or altered")
    if text.count(f"// {GUARD_MARKER}") != 1:
        raise SystemExit("native TV POST fetch guard marker count is not one")
    if "val call = client.newCall(request)" in text:
        raise SystemExit("native TV POST fetch guard left original unbounded call")
    if text.count(START_LINE) != 1:
        raise SystemExit("native TV fetch diagnostic start marker count is not one")
    if text.count(DIAGNOSTIC_BLOCK) != 1:
        raise SystemExit("native TV fetch failure diagnostic block is missing or altered")
    if text.count(DIAGNOSTIC_MARKER) != 1:
        raise SystemExit("native TV fetch failure diagnostic marker count is not one")


def apply(repo: Path) -> bool:
    repo = Path(repo).resolve()
    runtime = (repo / RUNTIME_RELATIVE).resolve()
    try:
        runtime.relative_to(repo)
    except ValueError:
        raise SystemExit("native TV runtime escapes client checkout") from None
    if not runtime.is_file():
        raise SystemExit(f"official TV runtime missing: {RUNTIME_RELATIVE}")

    text = runtime.read_text(encoding="utf-8")
    if (
        GUARD_MARKER in text
        or "POST_FETCH_TIMEOUT_MS" in text
        or "boundedClient" in text
        or DIAGNOSTIC_MARKER in text
    ):
        _validate_existing(text)
        return False

    if text.count(CONST_ANCHOR) != 1:
        raise SystemExit(
            f"native TV POST fetch guard constant anchor count={text.count(CONST_ANCHOR)}"
        )
    if text.count(CALL_ANCHOR) != 1:
        raise SystemExit(
            f"native TV POST fetch guard call anchor count={text.count(CALL_ANCHOR)}"
        )
    if text.count(START_ANCHOR) != 1:
        raise SystemExit(
            f"native TV fetch diagnostic start anchor count={text.count(START_ANCHOR)}"
        )
    if text.count(CATCH_ANCHOR) != 1:
        raise SystemExit(
            f"native TV fetch diagnostic catch anchor count={text.count(CATCH_ANCHOR)}"
        )

    patched = text.replace(CONST_ANCHOR, CONST_ANCHOR + CONST_LINE, 1)
    patched = patched.replace(START_ANCHOR, START_ANCHOR + START_LINE, 1)
    patched = patched.replace(CALL_ANCHOR, PATCH_BLOCK, 1)
    patched = patched.replace(CATCH_ANCHOR, DIAGNOSTIC_BLOCK, 1)
    _validate_existing(patched)
    runtime.write_text(patched, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_root", type=Path)
    args = parser.parse_args()
    applied = apply(args.client_root)
    print(
        "FIELD_NATIVE_TV_POST_FETCH_GUARD client=tv "
        f"marker={GUARD_MARKER} scope=post_only timeout_ms={GUARD_TIMEOUT_MS} "
        f"failure_diagnostic_marker={DIAGNOSTIC_MARKER} "
        f"applied={'true' if applied else 'false'} already={'false' if applied else 'true'} "
        "human_ux_proof_authority=false production_promotion_authority=false "
        "raw_content_logged=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

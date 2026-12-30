#!/usr/bin/env python3
"""Apply the policy-listed bounded POST timeout guard to the isolated TV lab.

This is a diagnostic-only runtime guard for the official NuvioTV checkout used
by targeted native corpus runs. It adds one exact, audited timeout policy and
one bounded failure diagnostic:

* plugin POST calls get ``callTimeout = 8000 ms``;
* POST calls to ``/api/`` get ``callTimeout = 18000 ms`` so a slow valid
  decrypt can complete within the 60 s fixture budget;
* the first two GET calls to ``/altcha/`` after a ``/subs/`` GET (one provider
  resolution) get ``callTimeout = 250 ms`` so the two unresolvable media-host
  servers are skipped before their slow PoW solve, letting the provider's own
  next-server fallback reach a verifiable HLS host;
* other GET calls and all request/response semantics stay unchanged;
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
API_POST_TIMEOUT_MS = 18000
API_POST_PATH_PREFIX = "/api/"
CHALLENGE_FAST_FAIL_TIMEOUT_MS = 250
CHALLENGE_FAST_FAIL_BUDGET = 2
CHALLENGE_FAST_FAIL_PATH_PREFIX = "/altcha/"
CHALLENGE_FAST_FAIL_RESET_GET_PATH_PREFIX = "/subs/"
DIAGNOSTIC_MARKER = "NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1"

CONST_ANCHOR = "private const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n"
CONST_LINE = f"private const val POST_FETCH_TIMEOUT_MS = {GUARD_TIMEOUT_MS:_}L\n"
API_POST_CONST_LINE = (
    f"private const val POST_API_TIMEOUT_MS = {API_POST_TIMEOUT_MS:_}L\n"
)
CHALLENGE_FAST_FAIL_CONST_LINE = (
    f"private const val CHALLENGE_FAST_FAIL_TIMEOUT_MS = {CHALLENGE_FAST_FAIL_TIMEOUT_MS:_}L\n"
)
FIELD_ANCHOR = "    private val gson: Gson = GsonBuilder().create()\n"
FIELD_LINE = f"    private var tvChallengeFastFailRemaining = {CHALLENGE_FAST_FAIL_BUDGET}\n"
CALL_ANCHOR = "            val call = client.newCall(request)\n"
PATCH_BLOCK = (
    f"            // {GUARD_MARKER}\n"
    "            val fetchPath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { \"\" }\n"
    f"            if (method.equals(\"GET\", ignoreCase = true) && fetchPath.startsWith(\"{CHALLENGE_FAST_FAIL_RESET_GET_PATH_PREFIX}\")) {{\n"
    f"                tvChallengeFastFailRemaining = {CHALLENGE_FAST_FAIL_BUDGET}\n"
    "            }\n"
    "            val isBoundedPost = method.equals(\"POST\", ignoreCase = true)\n"
    f"            val challengeFastFailGet = method.equals(\"GET\", ignoreCase = true) && fetchPath.startsWith(\"{CHALLENGE_FAST_FAIL_PATH_PREFIX}\") && tvChallengeFastFailRemaining > 0\n"
    "            if (challengeFastFailGet) tvChallengeFastFailRemaining -= 1\n"
    f"            val postTimeoutMs = if (isBoundedPost && fetchPath.startsWith(\"{API_POST_PATH_PREFIX}\")) POST_API_TIMEOUT_MS else POST_FETCH_TIMEOUT_MS\n"
    "            val boundedClient = when {\n"
    "                challengeFastFailGet -> client.newBuilder()\n"
    "                    .callTimeout(CHALLENGE_FAST_FAIL_TIMEOUT_MS, TimeUnit.MILLISECONDS)\n"
    "                    .build()\n"
    "                isBoundedPost -> client.newBuilder()\n"
    "                    .callTimeout(postTimeoutMs, TimeUnit.MILLISECONDS)\n"
    "                    .build()\n"
    "                else -> client\n"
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
    if text.count(API_POST_CONST_LINE) != 1:
        raise SystemExit("native TV POST fetch guard API timeout constant is missing or duplicated")
    if text.count(CHALLENGE_FAST_FAIL_CONST_LINE) != 1:
        raise SystemExit("native TV challenge fast-fail constant is missing or duplicated")
    if text.count(FIELD_LINE) != 1:
        raise SystemExit("native TV POST fetch guard fast-fail budget is missing or duplicated")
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
        or "CHALLENGE_FAST_FAIL_TIMEOUT_MS" in text
        or "POST_API_TIMEOUT_MS" in text
        or "tvChallengeFastFailRemaining" in text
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
    if text.count(FIELD_ANCHOR) != 1:
        raise SystemExit(
            f"native TV POST fetch guard field anchor count={text.count(FIELD_ANCHOR)}"
        )

    patched = text.replace(
        CONST_ANCHOR,
        CONST_ANCHOR + CONST_LINE + API_POST_CONST_LINE + CHALLENGE_FAST_FAIL_CONST_LINE,
        1,
    )
    patched = patched.replace(FIELD_ANCHOR, FIELD_ANCHOR + FIELD_LINE, 1)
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
        f"api_timeout_ms={API_POST_TIMEOUT_MS} "
        f"challenge_fast_fail_timeout_ms={CHALLENGE_FAST_FAIL_TIMEOUT_MS} "
        f"challenge_fast_fail_budget={CHALLENGE_FAST_FAIL_BUDGET} "
        f"failure_diagnostic_marker={DIAGNOSTIC_MARKER} "
        f"applied={'true' if applied else 'false'} already={'false' if applied else 'true'} "
        "human_ux_proof_authority=false production_promotion_authority=false "
        "raw_content_logged=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

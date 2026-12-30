#!/usr/bin/env python3
"""Apply the policy-listed bounded POST fetch timeout guard to the isolated TV lab.

This is a diagnostic-only runtime guard for the official NuvioTV checkout used
by targeted native corpus runs. It adds one exact, audited timeout:

* plugin POST calls get ``callTimeout = 8000 ms``;
* GET/other calls and all request/response semantics stay unchanged;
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
def _validate_existing(text: str) -> None:
    if text.count(CONST_LINE) != 1:
        raise SystemExit("native TV POST fetch guard constant is missing or duplicated")
    if text.count(PATCH_BLOCK) != 1:
        raise SystemExit("native TV POST fetch guard call block is missing or altered")
    if text.count(f"// {GUARD_MARKER}") != 1:
        raise SystemExit("native TV POST fetch guard marker count is not one")
    if "val call = client.newCall(request)" in text:
        raise SystemExit("native TV POST fetch guard left original unbounded call")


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
    if GUARD_MARKER in text or "POST_FETCH_TIMEOUT_MS" in text or "boundedClient" in text:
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

    patched = text.replace(CONST_ANCHOR, CONST_ANCHOR + CONST_LINE, 1)
    patched = patched.replace(CALL_ANCHOR, PATCH_BLOCK, 1)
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
        f"applied={'true' if applied else 'false'} already={'false' if applied else 'true'} "
        "human_ux_proof_authority=false production_promotion_authority=false "
        "raw_content_logged=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

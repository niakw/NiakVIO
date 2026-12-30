#!/usr/bin/env python3
"""Bound the isolated TV native-runtime POST fetch timeout guard."""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import apply_native_tv_post_fetch_timeout_guard as guard  # noqa: E402
from audit_native_client_checkout import audit_checkout  # noqa: E402

POLICY = json.loads((ROOT / "automation/native-human-ux-policy.json").read_text(encoding="utf-8"))
GATES = POLICY.get("diagnostic_runtime_guards") or {}
assert GATES.get("schema_version") == 1
assert GATES.get("authority") == "component_probe_diagnostic_only"
assert GATES.get("human_ux_proof_authority") is False
assert GATES.get("production_promotion_authority") is False
assert POLICY["evidence_classes"]["human_ux_proof"]["may_patch_nuvio_runtime"] is False
assert POLICY["persistent_profiles"]["common"]["nuvio_runtime_source_read_only"] is True
PATCHES = GATES.get("allowed_patches") or []
assert len(PATCHES) == 1
PATCH = PATCHES[0]
assert PATCH["client"] == "tv"
assert PATCH["path"] == "app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt"
assert PATCH["marker"] == guard.GUARD_MARKER
assert PATCH["postCallTimeoutMs"] == guard.GUARD_TIMEOUT_MS == 8000
assert PATCH["postApiCallTimeoutMs"] == guard.API_POST_TIMEOUT_MS == 18000
assert PATCH["mediaProbeConnectTimeoutMs"] == guard.MEDIA_PROBE_CONNECT_TIMEOUT_MS == 4000
assert PATCH["mediaProbeReadTimeoutMs"] == guard.MEDIA_PROBE_READ_TIMEOUT_MS == 2500
assert PATCH["mediaProbeFallbackReadTimeoutMs"] == guard.MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS == 1500
assert PATCH["mediaProbeRangeHeader"] == guard.MEDIA_PROBE_RANGE_HEADER == "bytes=0-2047"
assert PATCH["mediaProbeErrorKind"] == guard.MEDIA_PROBE_ERROR_KIND == "media_probe_rejected"
assert "challengeFastFailTimeoutMs" not in PATCH
assert "challengeFastFailBudget" not in PATCH
assert "challengeFastFailPathPrefix" not in PATCH
assert "challengeFastFailResetGetPathPrefix" not in PATCH
assert PATCH["failureDiagnosticMarker"] == guard.DIAGNOSTIC_MARKER
assert PATCH["failureDiagnosticAuthority"] == "bounded_diagnostic_only"
assert PATCH["failureDiagnosticFields"] == [
    "method", "path_class", "host_bucket", "elapsed_ms", "error_kind"
]
assert "meowtv" in PATCH["scope"]

UPSTREAM_SNIPPET = """package com.nuvio.tv.core.plugin

private const val TAG = "PluginRuntime"
private const val MAX_FETCH_BODY_CHARS = 1024 * 1024

class PluginRuntime {
    private val gson: Gson = GsonBuilder().create()

    private fun performNativeFetch(
        method: String,
        followRedirects: Boolean
    ) {
        Log.d(TAG, "Fetch: $method $url bodyKind=$bodyKind")
        return try {
            val client = if (followRedirects) {
                httpClient
            } else {
                httpClient.newBuilder().build()
            }
            val call = client.newCall(request)
            inFlightCalls.add(call)
            val response = call.execute()
            response.use { httpResponse ->
                    val responseBody = decodeBodyToSafeString(decodedRead.bytes, charset)
                    val result = mapOf(
                        "ok" to httpResponse.isSuccessful,
                        "body" to responseBody,
                        "bodyBase64" to base64Encode(decodedRead.bytes),
                        "headers" to emptyMap<String, String>()
                    )
                    Log.d(TAG, "Fetch result: ${httpResponse.code} ${httpResponse.message} url=$url bodyLen=${responseBody.length} bodyPreview=${responseBody.take(300)}")
                    gson.toJson(result)
            }
            "ok"
        } catch (e: Exception) {
            Log.e(TAG, "Fetch error: ${e.message}")
            "{}"
        }
    }
}
"""


def git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


with tempfile.TemporaryDirectory() as raw:
    repo = Path(raw)
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
    runtime = repo / guard.RUNTIME_RELATIVE
    runtime.parent.mkdir(parents=True)
    runtime.write_text(UPSTREAM_SNIPPET, encoding="utf-8")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "baseline")

    assert guard.apply(repo) is True
    patched = runtime.read_text(encoding="utf-8")
    assert patched.count("NIAKVIO_TV_POST_FETCH_TIMEOUT_GUARD_V1") == 1
    assert 'val isBoundedPost = method.equals("POST", ignoreCase = true)' in patched
    assert ".callTimeout(postTimeoutMs, TimeUnit.MILLISECONDS)" in patched
    assert 'fetchPath.startsWith("/api/")' in patched
    assert 'fetchPath.startsWith("/altcha/")' not in patched
    assert 'fetchPath.startsWith("/subs/")' not in patched
    assert "CHALLENGE_FAST_FAIL" not in patched
    assert "tvChallengeFastFailRemaining" not in patched
    assert "challengeFastFailGet" not in patched
    assert 'val postTimeoutMs = if (isBoundedPost && fetchPath.startsWith("/api/")) POST_API_TIMEOUT_MS else POST_FETCH_TIMEOUT_MS' in patched
    assert "val boundedClient = if (isBoundedPost) {" in patched
    assert "private const val POST_FETCH_TIMEOUT_MS = 8_000L" in patched
    assert "private const val POST_API_TIMEOUT_MS = 18_000L" in patched
    assert "private const val MEDIA_PROBE_CONNECT_TIMEOUT_MS = 4_000L" in patched
    assert "private const val MEDIA_PROBE_READ_TIMEOUT_MS = 2_500L" in patched
    assert "private const val MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS = 1_500L" in patched
    assert 'private const val MEDIA_PROBE_RANGE_HEADER = "bytes=0-2047"' in patched
    assert 'private const val MEDIA_PROBE_ERROR_KIND = "media_probe_rejected"' in patched
    assert "private fun extractMediaTarget(body: String)" in patched
    assert "private fun mediaProbeRejects(request: Request, responseBody: String): Boolean" in patched
    assert "val guardedResponseBody = if (" in patched
    assert 'mediaProbePath.startsWith("/api/") &&' in patched
    assert "mediaProbeRejects(request, responseBody)" in patched
    assert ') "{}" else responseBody' in patched
    assert '"body" to guardedResponseBody,' in patched
    assert "guardedResponseBody == responseBody" in patched
    assert "bodyPreview=${guardedResponseBody.take(300)}" in patched
    assert ".callTimeout(0, TimeUnit.MILLISECONDS)" in patched
    assert ".connectTimeout(MEDIA_PROBE_CONNECT_TIMEOUT_MS, TimeUnit.MILLISECONDS)" in patched
    assert ".readTimeout(readTimeoutMs, TimeUnit.MILLISECONDS)" in patched
    assert ".header(\"Range\", MEDIA_PROBE_RANGE_HEADER)" in patched
    assert ".get()" in patched
    assert "probeClient.newCall(probeRequest).execute().use { probeResponse ->" in patched
    assert "return probeResponse.isSuccessful" in patched
    assert "buildProbeRequest(false)" in patched
    assert "buildProbeRequest(true)" in patched
    assert "probeAccepted(buildProbeRequest(false), MEDIA_PROBE_READ_TIMEOUT_MS)" in patched
    assert "probeAccepted(buildProbeRequest(true), MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS)" in patched
    assert "val userAgent = request.headers.get(\"User-Agent\")" in patched
    assert patched.count("NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1") == 2
    assert 'error_kind=$MEDIA_PROBE_ERROR_KIND' in patched
    assert 'method=GET path_class=hls_path host_bucket=$hostBucket elapsed_ms=$elapsedMs' in patched
    assert 'method=$diagnosticMethod path_class=$diagnosticPathClass' in patched
    assert 'host_bucket=$diagnosticHostBucket elapsed_ms=$diagnosticElapsedMs' in patched
    assert 'error_kind=$diagnosticErrorKind' in patched
    assert "var fetchStartedAtNs = System.nanoTime()" in patched
    assert "val probeClient = httpClient.newBuilder()" in patched
    assert "if (name.equals(\"Content-Type\", true)" in patched
    assert guard.apply(repo) is False

    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        audit_checkout(repo, "tv")
    diagnostic = output.getvalue()
    assert "runtime_mutation=true" in diagnostic, diagnostic
    assert "diagnostic_runtime_guards=1" in diagnostic, diagnostic

    # The audit must reject any extra edit to the runtime file.
    runtime.write_text(patched + "// unexpected\n", encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("extra runtime edit accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    # The audit must reject a modified bounded diagnostic.
    runtime.write_text(patched.replace('"api_path"', '"secret_path"'), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("modified diagnostic accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    # The audit must reject a wider timeout or non-POST guard.
    runtime.write_text(patched.replace("8_000L", "30_000L"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed timeout accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    runtime.write_text(patched.replace("18_000L", "30_000L"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed API timeout accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    runtime.write_text(patched.replace("4_000L", "9_000L"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed media probe connect timeout accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    runtime.write_text(patched.replace("2_500L", "9_000L"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed media probe timeout accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    runtime.write_text(patched.replace("1_500L", "9_000L"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed media probe fallback timeout accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    runtime.write_text(patched.replace("bytes=0-2047", "bytes=0-999999"), encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "exact policy patch" in str(error), error
    else:
        raise AssertionError("changed media probe range accepted by checkout audit")
    runtime.write_text(patched, encoding="utf-8")

    # A different runtime path must remain forbidden.
    other = repo / "app/src/full/java/com/nuvio/tv/core/plugin/PluginManager.kt"
    other.write_text("// mutation\n", encoding="utf-8")
    try:
        audit_checkout(repo, "tv")
    except SystemExit as error:
        assert "mutated runtime-owned path" in str(error), error
    else:
        raise AssertionError("unrelated runtime mutation accepted by checkout audit")
    other.unlink()

    # Re-applying must not accept a partial or altered guard or diagnostic.
    runtime.write_text(patched.replace("NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1", "ALTERED"), encoding="utf-8")
    try:
        guard.apply(repo)
    except SystemExit:
        pass
    else:
        raise AssertionError("partial failure diagnostic accepted")
    runtime.write_text(patched.replace("callTimeout(", "connectTimeout("), encoding="utf-8")
    try:
        guard.apply(repo)
    except SystemExit:
        pass
    else:
        raise AssertionError("partial guard accepted")

    # Missing upstream anchors must fail closed without changing the file.
    anchors = repo / "anchors"
    anchors.mkdir()
    (anchors / guard.RUNTIME_RELATIVE).parent.mkdir(parents=True)
    (anchors / guard.RUNTIME_RELATIVE).write_text(
        'package com.nuvio.tv.core.plugin\nprivate const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n',
        encoding="utf-8",
    )
    try:
        guard.apply(anchors)
    except SystemExit as error:
        assert "anchor" in str(error), error
    else:
        raise AssertionError("missing anchor accepted")
    assert guard.GUARD_MARKER not in (anchors / guard.RUNTIME_RELATIVE).read_text(encoding="utf-8")

print(
    "native TV POST fetch timeout guard contract passed: "
    "post_only=true timeout_ms=8000 api_timeout_ms=18000 "
    "media_probe_connect_timeout_ms=4000 media_probe_read_timeout_ms=2500 "
    "media_probe_fallback_read_timeout_ms=1500 "
    "media_probe_range=bytes=0-2047 media_probe_error_kind=media_probe_rejected "
    "exact_diff_required=true "
    "human_ux_proof_authority=false production_promotion_authority=false"
)

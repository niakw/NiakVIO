#!/usr/bin/env python3
"""Apply the policy-listed bounded POST timeout guard to the isolated TV lab.

This is a diagnostic-only runtime guard for the official NuvioTV checkout used
by targeted native corpus runs. It adds one exact, audited timeout policy and
one bounded failure diagnostic:

* plugin POST calls get ``callTimeout = 8000 ms``;
* POST calls to ``/api/`` get ``callTimeout = 9000 ms``: above the provider's
  own 6500 ms decrypt timeout and the slowest observed valid slow decrypt
  (~7.7 s), but far below the 18000 ms that let one hung decrypt consume
  almost the whole 21 s provider budget;
* a successful ``/api/`` POST response that carries a decrypted media URL is
  checked with a bounded Range GET (``bytes=0-2047``) and no total call timeout.
  A first minimal-header probe gives a healthy media host about 2.5 s to return
  response headers; only a non-2xx result retries once with the full request and
  decrypted headers with a 1.5 s read stall bound. Only the response status is
  inspected and the response is closed before the body is read, so large valid
  4K playlists are not downloaded or cut by a total duration. A dead media host
  is neutralized to an empty response so the provider's own resolver continues
  to its next server while staying inside the provider's 21 s server budget;
* other GET calls and all request/response semantics stay unchanged;
* failed plugin fetches and rejected media probes log only bounded enums
  (method, path class, host bucket, elapsed ms, error kind), never a URL,
  host, path, body or message;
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
API_POST_TIMEOUT_MS = 9000
API_POST_PATH_PREFIX = "/api/"
MEDIA_PROBE_CONNECT_TIMEOUT_MS = 4000
MEDIA_PROBE_READ_TIMEOUT_MS = 2500
MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS = 1500
MEDIA_PROBE_RANGE_HEADER = "bytes=0-2047"
MEDIA_PROBE_ERROR_KIND = "media_probe_rejected"
DIAGNOSTIC_MARKER = "NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1"
PROBE_METHOD_ANCHOR = "    private fun performNativeFetch(\n"
PROBE_CALL_ANCHOR = (
    "                    val responseBody = decodeBodyToSafeString(decodedRead.bytes, charset)\n"
)
PROBE_RESULT_BODY_OLD = '                        "body" to responseBody,\n'
PROBE_RESULT_BODY_NEW = '                        "body" to guardedResponseBody,\n'
PROBE_RESULT_B64_OLD = '                        "bodyBase64" to base64Encode(decodedRead.bytes),\n'
PROBE_RESULT_B64_NEW = (
    '                        "bodyBase64" to base64Encode(if (guardedResponseBody == responseBody) '
    "decodedRead.bytes else guardedResponseBody.toByteArray(Charsets.UTF_8)),\n"
)
PROBE_LOG_OLD = (
    '                    Log.d(TAG, "Fetch result: ${httpResponse.code} ${httpResponse.message} '
    'url=$url bodyLen=${responseBody.length} bodyPreview=${responseBody.take(300)}")\n'
)
PROBE_LOG_NEW = (
    '                    Log.d(TAG, "Fetch result: ${httpResponse.code} ${httpResponse.message} '
    'url=$url bodyLen=${guardedResponseBody.length} bodyPreview=${guardedResponseBody.take(300)}")\n'
)

CONST_ANCHOR = "private const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n"
PROBE_CONST_LINES = (
    f"private const val MEDIA_PROBE_CONNECT_TIMEOUT_MS = {MEDIA_PROBE_CONNECT_TIMEOUT_MS:_}L\n"
    f"private const val MEDIA_PROBE_READ_TIMEOUT_MS = {MEDIA_PROBE_READ_TIMEOUT_MS:_}L\n"
    f"private const val MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS = {MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS:_}L\n"
    f'private const val MEDIA_PROBE_RANGE_HEADER = "{MEDIA_PROBE_RANGE_HEADER}"\n'
    f'private const val MEDIA_PROBE_ERROR_KIND = "{MEDIA_PROBE_ERROR_KIND}"\n'
)
CONST_LINE = f"private const val POST_FETCH_TIMEOUT_MS = {GUARD_TIMEOUT_MS:_}L\n"
API_POST_CONST_LINE = (
    f"private const val POST_API_TIMEOUT_MS = {API_POST_TIMEOUT_MS:_}L\n"
)
FIELD_ANCHOR = "    private val gson: Gson = GsonBuilder().create()\n"
CALL_ANCHOR = "            val call = client.newCall(request)\n"
PATCH_BLOCK = (
    f"            // {GUARD_MARKER}\n"
    "            val fetchPath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { \"\" }\n"
    "            val isBoundedPost = method.equals(\"POST\", ignoreCase = true)\n"
    f"            val postTimeoutMs = if (isBoundedPost && fetchPath.startsWith(\"{API_POST_PATH_PREFIX}\")) POST_API_TIMEOUT_MS else POST_FETCH_TIMEOUT_MS\n"
    "            val boundedClient = if (isBoundedPost) {\n"
    "                client.newBuilder()\n"
    "                    .callTimeout(postTimeoutMs, TimeUnit.MILLISECONDS)\n"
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
)

PROBE_METHODS = """    private fun extractMediaTarget(body: String): Pair<String, Map<String, String>> {
        var mediaUrl = ""
        var mediaHeaders = emptyMap<String, String>()
        fun visit(node: com.google.gson.JsonElement?, depth: Int) {
            if (node == null || depth > 4 || mediaUrl.isNotEmpty()) return
            if (node.isJsonPrimitive && node.asJsonPrimitive.isString) {
                val raw = node.asString.trim()
                if (raw.startsWith("{")) {
                    try { visit(gson.fromJson(raw, com.google.gson.JsonElement::class.java), depth + 1) } catch (_e: Exception) {}
                }
                return
            }
            if (node.isJsonArray) {
                for (child in node.asJsonArray) {
                    visit(child, depth + 1)
                    if (mediaUrl.isNotEmpty()) return
                }
                return
            }
            if (!node.isJsonObject) return
            val obj = node.asJsonObject
            for (key in listOf("url", "file", "src")) {
                val value = obj.get(key)
                if (value != null && value.isJsonPrimitive && value.asJsonPrimitive.isString) {
                    val candidate = value.asString.trim()
                    if (candidate.startsWith("http://") || candidate.startsWith("https://")) {
                        val foundHeaders = mutableMapOf<String, String>()
                        val headerNode = obj.get("headers")
                        if (headerNode != null && headerNode.isJsonObject) {
                            for ((name, headerValue) in headerNode.asJsonObject.entrySet()) {
                                if (headerValue != null && headerValue.isJsonPrimitive && headerValue.asJsonPrimitive.isString) {
                                    foundHeaders[name] = headerValue.asString
                                }
                            }
                        }
                        mediaUrl = candidate
                        mediaHeaders = foundHeaders.toMap()
                        return
                    }
                }
            }
            for ((_, child) in obj.entrySet()) {
                visit(child, depth + 1)
                if (mediaUrl.isNotEmpty()) return
            }
        }
        try { visit(gson.fromJson(body, com.google.gson.JsonElement::class.java), 0) } catch (_e: Exception) {}
        return mediaUrl to mediaHeaders
    }

    private fun mediaProbeRejects(request: Request, responseBody: String): Boolean {
        val target = extractMediaTarget(responseBody)
        val mediaUrl = target.first
        if (mediaUrl.isEmpty()) return false
        val startedAtNs = System.nanoTime()
        val host = try { java.net.URI(mediaUrl).host.orEmpty().lowercase() } catch (_e: Exception) { "" }
        val hostBucket = if (host.isEmpty()) "none" else "h" + Math.floorMod(host.hashCode(), 16)
        fun logRejected() {
            val elapsedMs = ((System.nanoTime() - startedAtNs) / 1_000_000L).coerceIn(0L, 120_000L)
            Log.e(TAG, "NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=GET path_class=hls_path host_bucket=$hostBucket elapsed_ms=$elapsedMs error_kind=$MEDIA_PROBE_ERROR_KIND")
        }
        fun buildProbeRequest(includeRequestHeaders: Boolean): Request {
            val builder = Request.Builder().url(mediaUrl)
            if (includeRequestHeaders) {
                for (name in request.headers.names()) {
                    if (name.equals("Content-Type", true) || name.equals("Content-Length", true) ||
                        name.equals("X-Stream-Ticket", true) || name.equals("Accept-Encoding", true)) continue
                    val headerValue = request.headers.get(name) ?: continue
                    builder.header(name, headerValue)
                }
                for ((name, headerValue) in target.second) {
                    if (name.isNotEmpty()) builder.header(name, headerValue)
                }
            } else {
                val userAgent = request.headers.get("User-Agent")
                if (!userAgent.isNullOrBlank()) builder.header("User-Agent", userAgent)
            }
            return builder
                .header("Range", MEDIA_PROBE_RANGE_HEADER)
                .header("Accept", "application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*")
                .header("Accept-Encoding", "identity")
                .get()
                .build()
        }
        fun probeAccepted(probeRequest: Request, readTimeoutMs: Long): Boolean {
            val probeClient = httpClient.newBuilder()
                .connectTimeout(MEDIA_PROBE_CONNECT_TIMEOUT_MS, TimeUnit.MILLISECONDS)
                .readTimeout(readTimeoutMs, TimeUnit.MILLISECONDS)
                .callTimeout(0, TimeUnit.MILLISECONDS)
                .followRedirects(true)
                .followSslRedirects(true)
                .build()
            probeClient.newCall(probeRequest).execute().use { probeResponse ->
                return probeResponse.isSuccessful
            }
        }
        try {
            if (probeAccepted(buildProbeRequest(false), MEDIA_PROBE_READ_TIMEOUT_MS)) return false
            if (probeAccepted(buildProbeRequest(true), MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS)) return false
            logRejected()
            return true
        } catch (_e: Exception) {
            logRejected()
            return true
        }
    }

"""
PROBE_CALL_LINES = (
    '            val mediaProbePath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { "" }\n'
    "            val guardedResponseBody = if (\n"
    "                httpResponse.isSuccessful &&\n"
    "                method.equals(\"POST\", ignoreCase = true) &&\n"
    "                mediaProbePath.startsWith(\"/api/\") &&\n"
    "                mediaProbeRejects(request, responseBody)\n"
    '            ) "{}" else responseBody\n'
)



def _validate_existing(text: str) -> None:
    if text.count(CONST_LINE) != 1:
        raise SystemExit("native TV POST fetch guard constant is missing or duplicated")
    if text.count(API_POST_CONST_LINE) != 1:
        raise SystemExit("native TV POST fetch guard API timeout constant is missing or duplicated")
    for line in PROBE_CONST_LINES.splitlines(keepends=True):
        if text.count(line) != 1:
            raise SystemExit("native TV media probe constant is missing or duplicated")
    if text.count(PATCH_BLOCK) != 1:
        raise SystemExit("native TV POST fetch guard block is missing or duplicated")
    if text.count(START_LINE) != 1:
        raise SystemExit("native TV fetch diagnostic start anchor is missing or duplicated")
    if text.count(DIAGNOSTIC_BLOCK) != 1:
        raise SystemExit("native TV fetch failure diagnostic is missing or duplicated")
    if text.count(PROBE_METHODS) != 1:
        raise SystemExit("native TV media probe methods are missing or duplicated")
    if text.count(PROBE_CALL_LINES) != 1:
        raise SystemExit("native TV media probe call block is missing or duplicated")
    if text.count(PROBE_RESULT_BODY_NEW) != 1:
        raise SystemExit("native TV media probe guarded body mapping is missing or duplicated")
    if text.count(PROBE_RESULT_B64_NEW) != 1:
        raise SystemExit("native TV media probe guarded body base64 mapping is missing or duplicated")
    if text.count(PROBE_LOG_NEW) != 1:
        raise SystemExit("native TV media probe guarded result log is missing or duplicated")
    if text.count(DIAGNOSTIC_MARKER) != 2:
        raise SystemExit("native TV fetch failure diagnostic marker count is not two")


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
        or "POST_API_TIMEOUT_MS" in text
        or "MEDIA_PROBE_CONNECT_TIMEOUT_MS" in text
        or "mediaProbeRejects" in text
        or "guardedResponseBody" in text
        or "boundedClient" in text
        or DIAGNOSTIC_MARKER in text
    ):
        _validate_existing(text)
        return False

    for anchor, label in (
        (CONST_ANCHOR, "constant"),
        (FIELD_ANCHOR, "field"),
        (CALL_ANCHOR, "call"),
        (START_ANCHOR, "diagnostic start"),
        (CATCH_ANCHOR, "diagnostic catch"),
        (PROBE_METHOD_ANCHOR, "media probe method"),
        (PROBE_CALL_ANCHOR, "media probe response body"),
        (PROBE_RESULT_BODY_OLD, "media probe result body"),
        (PROBE_RESULT_B64_OLD, "media probe result bodyBase64"),
        (PROBE_LOG_OLD, "media probe result log"),
    ):
        if text.count(anchor) != 1:
            raise SystemExit(f"native TV {label} anchor count={text.count(anchor)}")

    patched = text.replace(
        CONST_ANCHOR,
        CONST_ANCHOR + CONST_LINE + API_POST_CONST_LINE + PROBE_CONST_LINES,
        1,
    )
    patched = patched.replace(START_ANCHOR, START_ANCHOR + START_LINE, 1)
    patched = patched.replace(CALL_ANCHOR, PATCH_BLOCK, 1)
    patched = patched.replace(PROBE_METHOD_ANCHOR, PROBE_METHODS + PROBE_METHOD_ANCHOR, 1)
    patched = patched.replace(PROBE_CALL_ANCHOR, PROBE_CALL_ANCHOR + PROBE_CALL_LINES, 1)
    patched = patched.replace(PROBE_RESULT_BODY_OLD, PROBE_RESULT_BODY_NEW, 1)
    patched = patched.replace(PROBE_RESULT_B64_OLD, PROBE_RESULT_B64_NEW, 1)
    patched = patched.replace(PROBE_LOG_OLD, PROBE_LOG_NEW, 1)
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
        f"marker={GUARD_MARKER} scope=bounded_posts_plus_media_probe "
        f"timeout_ms={GUARD_TIMEOUT_MS} api_timeout_ms={API_POST_TIMEOUT_MS} "
        f"media_probe_connect_timeout_ms={MEDIA_PROBE_CONNECT_TIMEOUT_MS} "
        f"media_probe_read_timeout_ms={MEDIA_PROBE_READ_TIMEOUT_MS} "
        f"media_probe_fallback_read_timeout_ms={MEDIA_PROBE_FALLBACK_READ_TIMEOUT_MS} "
        f"media_probe_range_header={MEDIA_PROBE_RANGE_HEADER} "
        f"media_probe_error_kind={MEDIA_PROBE_ERROR_KIND} "
        f"failure_diagnostic_marker={DIAGNOSTIC_MARKER} "
        f"applied={'true' if applied else 'false'} already={'false' if applied else 'true'} "
        "human_ux_proof_authority=false production_promotion_authority=false "
        "raw_content_logged=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Measurement-only phase timing for the official Nuvio TV PluginRuntime.

This script patches the ephemeral official client checkout used by the native
TV corpus lab. It adds bounded timing counters and an OkHttp EventListener.
It does not change provider bytes, requests, timeouts, redirects, parsing,
connection reuse or stream selection. Only durations and counts are logged.
"""
from __future__ import annotations

import argparse
from pathlib import Path

MARKER = "FIELD_NATIVE_PLUGIN_PHASE_TIMING"
IMPORTS = """import okhttp3.EventListener
import okhttp3.Handshake
import okhttp3.Protocol
import okhttp3.Response
import java.net.InetAddress
import java.net.InetSocketAddress
"""

TIMING_CLASSES = r'''
private fun phaseNsToMs(ns: Long): Long = if (ns <= 0L) 0L else (ns + 500_000L) / 1_000_000L

private class PhaseTiming(val scraperId: String) {
    val startedNs: Long = System.nanoTime()
    private var bootstrapEvalNs = 0L
    private var bundleEvalNs = 0L
    private var callEvalNs = 0L
    private var fetchWallNs = 0L
    private var bodyReadNs = 0L
    private var dnsNs = 0L
    private var tcpNs = 0L
    private var tlsNs = 0L
    private var serverWaitNs = 0L
    private var parseResultsNs = 0L
    private var fetchCount = 0
    private var firstFetchStartNs = 0L
    private var lastFetchEndNs = 0L
    private var activeFetchStartNs = 0L
    private var betweenFetchNs = 0L
    private var httpRequestCount = 0
    private var tcpConnectCount = 0
    private var tlsHandshakeCount = 0

    @Synchronized fun addBootstrapEvalNs(value: Long) { if (value > 0L) bootstrapEvalNs += value }
    @Synchronized fun addBundleEvalNs(value: Long) { if (value > 0L) bundleEvalNs += value }
    @Synchronized fun addCallEvalNs(value: Long) { if (value > 0L) callEvalNs += value }
    @Synchronized fun addParseResultsNs(value: Long) { if (value > 0L) parseResultsNs += value }
    @Synchronized fun addBodyNs(value: Long) { if (value > 0L) bodyReadNs += value }
    @Synchronized fun addDnsNs(value: Long) { if (value > 0L) dnsNs += value }
    @Synchronized fun addTcpNs(value: Long) { if (value > 0L) tcpNs += value }
    @Synchronized fun addTlsNs(value: Long) { if (value > 0L) tlsNs += value }
    @Synchronized fun addServerWaitNs(value: Long) { if (value > 0L) serverWaitNs += value }
    @Synchronized fun noteHttpRequest() { httpRequestCount += 1 }
    @Synchronized fun noteTcpConnect() { tcpConnectCount += 1 }
    @Synchronized fun noteTlsHandshake() { tlsHandshakeCount += 1 }

    @Synchronized fun noteFetchStart(now: Long) {
        if (fetchCount > 0 && lastFetchEndNs > 0L) {
            betweenFetchNs += maxOf(0L, now - lastFetchEndNs)
        }
        if (fetchCount == 0) {
            firstFetchStartNs = now
        }
        fetchCount += 1
        activeFetchStartNs = now
    }

    @Synchronized fun noteFetchEnd(now: Long) {
        if (activeFetchStartNs > 0L) {
            fetchWallNs += maxOf(0L, now - activeFetchStartNs)
        }
        activeFetchStartNs = 0L
        lastFetchEndNs = now
    }

    @Synchronized fun toMarker(): String {
        val totalNs = maxOf(0L, System.nanoTime() - startedNs)
        val jsEvalNs = bootstrapEvalNs + bundleEvalNs
        val jsComputeNs = maxOf(0L, totalNs - jsEvalNs - fetchWallNs - parseResultsNs)
        val fetchOtherNs = maxOf(0L, fetchWallNs - dnsNs - tcpNs - tlsNs - serverWaitNs - bodyReadNs)
        val chainSpanNs = if (fetchCount > 0 && firstFetchStartNs > 0L && lastFetchEndNs > firstFetchStartNs) {
            lastFetchEndNs - firstFetchStartNs
        } else {
            0L
        }
        val safeProvider = scraperId.substringAfterLast(':').lowercase()
            .filter { it.isLetterOrDigit() || it == '-' || it == '_' }
            .take(48)
            .ifEmpty { "unknown" }
        val out = StringBuilder(512)
        out.append("FIELD_NATIVE_PLUGIN_PHASE_TIMING client=tv provider=").append(safeProvider)
        out.append(" total_ms=").append(phaseNsToMs(totalNs))
        out.append(" js_eval_ms=").append(phaseNsToMs(jsEvalNs))
        out.append(" eval_bootstrap_ms=").append(phaseNsToMs(bootstrapEvalNs))
        out.append(" eval_bundle_ms=").append(phaseNsToMs(bundleEvalNs))
        out.append(" call_eval_ms=").append(phaseNsToMs(callEvalNs))
        out.append(" fetch_count=").append(fetchCount)
        out.append(" http_requests=").append(httpRequestCount)
        out.append(" tcp_connects=").append(tcpConnectCount)
        out.append(" tls_handshakes=").append(tlsHandshakeCount)
        out.append(" fetch_wall_ms=").append(phaseNsToMs(fetchWallNs))
        out.append(" dns_ms=").append(phaseNsToMs(dnsNs))
        out.append(" tcp_ms=").append(phaseNsToMs(tcpNs))
        out.append(" tls_ms=").append(phaseNsToMs(tlsNs))
        out.append(" server_wait_ms=").append(phaseNsToMs(serverWaitNs))
        out.append(" body_read_ms=").append(phaseNsToMs(bodyReadNs))
        out.append(" fetch_other_ms=").append(phaseNsToMs(fetchOtherNs))
        out.append(" chain_span_ms=").append(phaseNsToMs(chainSpanNs))
        out.append(" between_fetch_ms=").append(phaseNsToMs(betweenFetchNs))
        out.append(" js_compute_ms=").append(phaseNsToMs(jsComputeNs))
        out.append(" parse_results_ms=").append(phaseNsToMs(parseResultsNs))
        out.append(" raw_content_logged=false proof_authority=false")
        return out.toString()
    }
}

private class PhaseTimingListener(private val timing: PhaseTiming) : EventListener() {
    private var dnsStartedNs = 0L
    private var connectStartedNs = 0L
    private var tlsStartedNs = 0L
    private var requestSentNs = 0L
    private var sawTls = false

    override fun dnsStart(call: Call, domainName: String) {
        dnsStartedNs = System.nanoTime()
    }

    override fun dnsEnd(call: Call, domainName: String, inetAddressList: List<InetAddress>) {
        if (dnsStartedNs > 0L) timing.addDnsNs(System.nanoTime() - dnsStartedNs)
        dnsStartedNs = 0L
    }

    override fun connectStart(call: Call, inetSocketAddress: InetSocketAddress, proxy: java.net.Proxy) {
        timing.noteTcpConnect()
        connectStartedNs = System.nanoTime()
        tlsStartedNs = 0L
        sawTls = false
    }

    override fun secureConnectStart(call: Call) {
        timing.noteTlsHandshake()
        val now = System.nanoTime()
        if (connectStartedNs > 0L) timing.addTcpNs(maxOf(0L, now - connectStartedNs))
        tlsStartedNs = now
        sawTls = true
    }

    override fun secureConnectEnd(call: Call, handshake: Handshake?) {
        if (tlsStartedNs > 0L) timing.addTlsNs(maxOf(0L, System.nanoTime() - tlsStartedNs))
        tlsStartedNs = 0L
    }

    override fun connectEnd(call: Call, inetSocketAddress: InetSocketAddress, proxy: java.net.Proxy, protocol: Protocol?) {
        if (!sawTls && connectStartedNs > 0L) {
            timing.addTcpNs(maxOf(0L, System.nanoTime() - connectStartedNs))
        }
        connectStartedNs = 0L
    }

    override fun requestHeadersStart(call: Call) {
        timing.noteHttpRequest()
    }

    override fun requestHeadersEnd(call: Call, request: Request) {
        requestSentNs = System.nanoTime()
    }

    override fun responseHeadersStart(call: Call) {
        if (requestSentNs > 0L) timing.addServerWaitNs(maxOf(0L, System.nanoTime() - requestSentNs))
        requestSentNs = 0L
    }
}
'''


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"phase timing instrumentation anchor mismatch: {label} count={count}")
    return text.replace(old, new, 1)


def patch(source: str) -> str:
    if MARKER in source:
        return source
    for line in IMPORTS.splitlines():
        if line not in source:
            if line.startswith("import okhttp3."):
                anchor = "import okhttp3.Call\n"
                if anchor not in source:
                    raise SystemExit("missing okhttp3.Call import anchor")
                source = source.replace(anchor, anchor + line + "\n", 1)
            else:
                anchor = "import java.net.URL\n"
                if anchor not in source:
                    raise SystemExit("missing java.net.URL import anchor")
                source = source.replace(anchor, anchor + line + "\n", 1)
    # Keep imports grouped: insert each missing import only when needed.
    # The loop above can place several lines after the same anchor in reverse
    # order; Kotlin does not require import order.
    source = replace_once(
        source,
        'private const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n',
        'private const val MAX_FETCH_BODY_CHARS = 1024 * 1024\n' + TIMING_CLASSES + "\n",
        "timing classes",
    )
    source = replace_once(
        source,
        "    ): List<LocalScraperResult> {\n        val documentCache = ConcurrentHashMap<String, Document>()",
        "    ): List<LocalScraperResult> {\n        val phaseTiming = PhaseTiming(scraperId)\n        val documentCache = ConcurrentHashMap<String, Document>()",
        "executePlugin timing context",
    )
    source = replace_once(
        source,
        "performNativeFetch(url, method, headersJson, bodyKind, body, followRedirects, inFlightCalls)",
        "performNativeFetch(url, method, headersJson, bodyKind, body, followRedirects, inFlightCalls, phaseTiming)",
        "native fetch call",
    )
    source = replace_once(
        source,
        "        followRedirects: Boolean,\n        inFlightCalls: MutableSet<Call>\n    ): String {\n        Log.d(TAG, \"Fetch: $method $url bodyKind=$bodyKind\")\n        return try {",
        "        followRedirects: Boolean,\n        inFlightCalls: MutableSet<Call>,\n        timing: PhaseTiming?\n    ): String {\n        val phaseFetchStartNs = System.nanoTime()\n        timing?.noteFetchStart(phaseFetchStartNs)\n        try {\n        Log.d(TAG, \"Fetch: $method $url bodyKind=$bodyKind\")\n        return try {",
        "native fetch timing entry",
    )
    source = replace_once(
        source,
        '                "headers" to emptyMap<String, String>()\n            ))\n        }\n    }\n\n    private data class BoundedReadResult(',
        '                "headers" to emptyMap<String, String>()\n            ))\n        }\n        } finally {\n            timing?.noteFetchEnd(System.nanoTime())\n        }\n    }\n\n    private data class BoundedReadResult(',
        "native fetch timing exit",
    )
    source = replace_once(
        source,
        """                val polyfillBytecode = getCompiledPolyfillBytecode(this)
                evaluate<Any?>(polyfillBytecode)

                // Eagerly load crypto-js bytecode into this instance
                getCompiledCryptoJsBytecode(this)?.let { cryptoJsBytecode ->
                    evaluate<Any?>(cryptoJsBytecode)
                }""",
        """                val phaseBootstrapStartNs = System.nanoTime()
                val polyfillBytecode = getCompiledPolyfillBytecode(this)
                evaluate<Any?>(polyfillBytecode)

                // Eagerly load crypto-js bytecode into this instance
                getCompiledCryptoJsBytecode(this)?.let { cryptoJsBytecode ->
                    evaluate<Any?>(cryptoJsBytecode)
                }
                phaseTiming.addBootstrapEvalNs(System.nanoTime() - phaseBootstrapStartNs)""",
        "bootstrap eval timing",
    )
    source = replace_once(
        source,
        "                evaluate<Any?>(wrappedCode)\n",
        "                val phaseBundleStartNs = System.nanoTime()\n                evaluate<Any?>(wrappedCode)\n                phaseTiming.addBundleEvalNs(System.nanoTime() - phaseBundleStartNs)\n",
        "provider bundle eval timing",
    )
    source = replace_once(
        source,
        "                val callBytecode = getCompiledCallBytecode(this)\n                evaluate<Any?>(callBytecode)\n",
        "                val phaseCallStartNs = System.nanoTime()\n                val callBytecode = getCompiledCallBytecode(this)\n                evaluate<Any?>(callBytecode)\n                phaseTiming.addCallEvalNs(System.nanoTime() - phaseCallStartNs)\n",
        "call eval timing",
    )
    source = replace_once(
        source,
        "            return parseJsonResults(resultJson)\n",
        "            val phaseParseStartNs = System.nanoTime()\n            val phaseParsedResults = parseJsonResults(resultJson)\n            phaseTiming.addParseResultsNs(System.nanoTime() - phaseParseStartNs)\n            return phaseParsedResults\n",
        "parse results timing",
    )
    source = replace_once(
        source,
        "            inFlightCalls.forEach { call -> call.cancel() }\n            inFlightCalls.clear()\n            // qjsInstance is cleared automatically when block finishes\n        }",
        "            inFlightCalls.forEach { call -> call.cancel() }\n            inFlightCalls.clear()\n            try {\n                Log.i(\"NiakvioCorpus\", phaseTiming.toMarker())\n            } catch (_: Throwable) {}\n            // qjsInstance is cleared automatically when block finishes\n        }",
        "phase timing log",
    )
    source = replace_once(
        source,
        """            val call = client.newCall(request)
            inFlightCalls.add(call)

            try {
                val response = call.execute()

                response.use { httpResponse ->""",
        """            val timedClient = if (timing != null) {
                client.newBuilder().eventListener(PhaseTimingListener(timing)).build()
            } else {
                client
            }
            val call = timedClient.newCall(request)
            inFlightCalls.add(call)

            try {
                val response = call.execute()

                response.use { httpResponse ->""",
        "event listener client",
    )
    source = replace_once(
        source,
        """                    val contentEncoding = httpResponse.header("Content-Encoding")?.lowercase()?.trim()
                    val decodedRead = try {""",
        """                    val contentEncoding = httpResponse.header("Content-Encoding")?.lowercase()?.trim()
                    val phaseBodyStartNs = System.nanoTime()
                    val decodedRead = try {""",
        "body timing start",
    )
    source = replace_once(
        source,
        """                        BoundedReadResult(ByteArray(0), false)
                    }

                    val charset = bodyContentType?.charset(Charsets.UTF_8) ?: Charsets.UTF_8""",
        """                        BoundedReadResult(ByteArray(0), false)
                    }
                    timing?.addBodyNs(System.nanoTime() - phaseBodyStartNs)

                    val charset = bodyContentType?.charset(Charsets.UTF_8) ?: Charsets.UTF_8""",
        "body timing end",
    )
    return source


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_root", type=Path)
    args = parser.parse_args()
    target = args.client_root / "app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt"
    if not target.is_file():
        raise SystemExit("PluginRuntime.kt not found in official TV checkout")
    original = target.read_text(encoding="utf-8")
    patched = patch(original)
    if patched != original:
        target.write_text(patched, encoding="utf-8")
    print("FIELD_NATIVE_TV_PHASE_TIMING_INSTRUMENTATION status=ready behavior_change=false raw_content_logged=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

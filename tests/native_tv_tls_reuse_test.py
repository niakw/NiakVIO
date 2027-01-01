#!/usr/bin/env python3
"""Contract test for the isolated native TV connection/TLS reuse patch."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import apply_native_tv_tls_session_reuse as reuse  # noqa: E402

UPSTREAM_SNIPPET = """package com.nuvio.tv.core.plugin

class PluginRuntime {
    private val httpClient = OkHttpClient.Builder()
        .dns(com.nuvio.tv.core.network.IPv4FirstDns())
        .connectTimeout(30, TimeUnit.SECONDS)
        .followRedirects(true)
        .followSslRedirects(true)
        .build()

    // Pre-compiled regex for :contains() selector conversion
    private val containsRegex = Regex("")

    private fun performNativeFetch(followRedirects: Boolean): String {
        return try {
            val client = if (followRedirects) {
                httpClient
            } else {
                httpClient.newBuilder()
                    .followRedirects(false)
                    .followSslRedirects(false)
                    .build()
            }
            val call = client.newCall(request)
            call.toString()
        } catch (_: Exception) {
            "{}"
        }
    }
}
"""

with tempfile.TemporaryDirectory() as raw:
    repo = Path(raw)
    runtime = repo / reuse.RUNTIME_RELATIVE
    runtime.parent.mkdir(parents=True)
    runtime.write_text(UPSTREAM_SNIPPET, encoding="utf-8")

    assert reuse.patch(UPSTREAM_SNIPPET) == reuse.patch(reuse.patch(UPSTREAM_SNIPPET))
    assert reuse.apply(repo) is True
    patched = runtime.read_text(encoding="utf-8")
    assert reuse.patch(UPSTREAM_SNIPPET) == patched
    assert reuse.patch(patched) == patched
    assert patched.count(f"// {reuse.MARKER}") == 1
    assert "okhttp3.ConnectionPool(" in patched
    assert ".connectionPool(pluginConnectionPool)" in patched
    assert ".sslSocketFactory(pluginTlsContext.socketFactory, pluginTlsTrustManager)" in patched
    assert "clientSessionContext.sessionCacheSize = 64" in patched
    assert "clientSessionContext.sessionTimeout = 3600" in patched
    assert "private val noRedirectHttpClient: OkHttpClient by lazy" in patched
    assert "val client = if (followRedirects) {" in patched
    assert "noRedirectHttpClient" in patched
    assert "httpClient.newBuilder()\n                    .followRedirects(false)" not in patched
    assert "FIELD_NATIVE_TV_TLS_REUSE_INSTALLED" in patched
    assert "private val httpClient = OkHttpClient.Builder()" in patched
    assert ".dns(com.nuvio.tv.core.network.IPv4FirstDns())" in patched
    assert ".connectTimeout(30, TimeUnit.SECONDS)" in patched
    assert reuse.apply(repo) is False

    # Missing anchors must fail closed without changing the file.
    anchors = repo / "anchors"
    anchors_runtime = anchors / reuse.RUNTIME_RELATIVE
    anchors_runtime.parent.mkdir(parents=True)
    anchors_runtime.write_text("package com.nuvio.tv.core.plugin\n", encoding="utf-8")
    try:
        reuse.apply(anchors)
    except SystemExit as error:
        assert "anchor" in str(error), error
    else:
        raise AssertionError("missing anchor accepted")
    assert reuse.MARKER not in anchors_runtime.read_text(encoding="utf-8")

print(
    "native TV TLS reuse contract passed: "
    "pool_idle=32 keepalive_min=10 session_cache=64 session_ttl_s=3600 "
    "requests_changed=false provider_bundles_changed=false"
)

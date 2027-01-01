#!/usr/bin/env python3
"""Reuse HTTP connections and TLS sessions in the isolated TV lab runtime.

This patch changes only OkHttp connection/session configuration in the official
NuvioTV checkout used by targeted native corpus runs. It keeps requests,
headers, bodies, redirects, timeouts, provider bundles and stream parsing
unchanged:

* a shared 32-entry ConnectionPool with a 10 minute keep-alive lets calls made
  by the same provider execution reuse idle connections;
* a shared TLS context keeps a bounded client session cache so a server that
  closes its connection can still resume a previous TLS session;
* the ``followRedirects=false`` client is cached instead of rebuilt for every
  call, so both variants use the same pool and TLS session cache.

The checkout is ephemeral and must be discarded after the diagnostic run.
"""
from __future__ import annotations

import argparse
from pathlib import Path

RUNTIME_RELATIVE = Path(
    "app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt"
)
MARKER = "NIAKVIO_TV_TLS_SESSION_REUSE_V1"
POOL_MAX_IDLE = 32
POOL_KEEP_ALIVE_MINUTES = 10
SESSION_CACHE_SIZE = 64
SESSION_TIMEOUT_SECONDS = 3600

BUILDER_ANCHOR = "    private val httpClient = OkHttpClient.Builder()\n"
HELPERS = f"""    // {MARKER}
    private val pluginTlsTrustManager: javax.net.ssl.X509TrustManager = run {{
        val factory = javax.net.ssl.TrustManagerFactory.getInstance(
            javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm()
        )
        factory.init(null as java.security.KeyStore?)
        factory.trustManagers.filterIsInstance<javax.net.ssl.X509TrustManager>().first()
    }}

    private val pluginTlsContext: javax.net.ssl.SSLContext = javax.net.ssl.SSLContext.getInstance("TLS").apply {{
        init(null, arrayOf<javax.net.ssl.TrustManager>(pluginTlsTrustManager), null)
        clientSessionContext.sessionCacheSize = {SESSION_CACHE_SIZE}
        clientSessionContext.sessionTimeout = {SESSION_TIMEOUT_SECONDS}
    }}

    private val pluginConnectionPool = okhttp3.ConnectionPool(
        {POOL_MAX_IDLE},
        {POOL_KEEP_ALIVE_MINUTES}L,
        TimeUnit.MINUTES
    )

    init {{
        try {{
            Log.i(
                "NiakvioCorpus",
                "FIELD_NATIVE_TV_TLS_REUSE_INSTALLED client=tv pool_idle={POOL_MAX_IDLE} keepalive_min={POOL_KEEP_ALIVE_MINUTES} session_cache={SESSION_CACHE_SIZE} session_ttl_s={SESSION_TIMEOUT_SECONDS}"
            )
        }} catch (_: Throwable) {{}}
    }}

    private val httpClient = OkHttpClient.Builder()
        .connectionPool(pluginConnectionPool)
        .sslSocketFactory(pluginTlsContext.socketFactory, pluginTlsTrustManager)
"""
LAZY_ANCHOR = (
    "        .build()\n\n"
    "    // Pre-compiled regex for :contains() selector conversion\n"
)
LAZY_BLOCK = (
    "        .build()\n\n"
    "    private val noRedirectHttpClient: OkHttpClient by lazy {\n"
    "        httpClient.newBuilder()\n"
    "            .followRedirects(false)\n"
    "            .followSslRedirects(false)\n"
    "            .build()\n"
    "    }\n\n"
    "    // Pre-compiled regex for :contains() selector conversion\n"
)
CLIENT_OLD = (
    "            val client = if (followRedirects) {\n"
    "                httpClient\n"
    "            } else {\n"
    "                httpClient.newBuilder()\n"
    "                    .followRedirects(false)\n"
    "                    .followSslRedirects(false)\n"
    "                    .build()\n"
    "            }\n"
)
CLIENT_NEW = (
    "            val client = if (followRedirects) {\n"
    "                httpClient\n"
    "            } else {\n"
    "                noRedirectHttpClient\n"
    "            }\n"
)


def _validate_existing(text: str) -> None:
    if text.count(f"// {MARKER}") != 1:
        raise SystemExit("native TV TLS reuse marker is missing or duplicated")
    if text.count("pluginTlsTrustManager") < 3:
        raise SystemExit("native TV TLS trust manager block is missing")
    if text.count("pluginTlsContext") < 2:
        raise SystemExit("native TV TLS session context is missing")
    if text.count("pluginConnectionPool") < 2:
        raise SystemExit("native TV TLS connection pool is missing")
    if f"clientSessionContext.sessionCacheSize = {SESSION_CACHE_SIZE}" not in text:
        raise SystemExit("native TV TLS session cache size is missing")
    if f"clientSessionContext.sessionTimeout = {SESSION_TIMEOUT_SECONDS}" not in text:
        raise SystemExit("native TV TLS session timeout is missing")
    if "private val noRedirectHttpClient: OkHttpClient by lazy" not in text:
        raise SystemExit("native TV no-redirect client cache is missing")
    if CLIENT_OLD in text:
        raise SystemExit("native TV old per-call no-redirect client is still present")
    if CLIENT_NEW not in text:
        raise SystemExit("native TV client selection block is missing")
    if text.count("FIELD_NATIVE_TV_TLS_REUSE_INSTALLED") != 1:
        raise SystemExit("native TV TLS reuse diagnostic marker is missing or duplicated")


def patch(source: str) -> str:
    text = str(source)
    if MARKER in text:
        _validate_existing(text)
        return text

    for anchor, label in (
        (BUILDER_ANCHOR, "http client builder"),
        (LAZY_ANCHOR, "client builder tail"),
        (CLIENT_OLD, "per-call client selection"),
    ):
        count = text.count(anchor)
        if count != 1:
            raise SystemExit(f"native TV TLS reuse {label} anchor count={count}")

    patched = text.replace(BUILDER_ANCHOR, HELPERS, 1)
    patched = patched.replace(LAZY_ANCHOR, LAZY_BLOCK, 1)
    patched = patched.replace(CLIENT_OLD, CLIENT_NEW, 1)
    _validate_existing(patched)
    return patched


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
    patched = patch(text)
    if patched == text:
        return False
    runtime.write_text(patched, encoding="utf-8")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_root", type=Path)
    args = parser.parse_args()
    applied = apply(args.client_root)
    print(
        "FIELD_NATIVE_TV_TLS_REUSE client=tv "
        f"marker={MARKER} pool_max_idle={POOL_MAX_IDLE} "
        f"pool_keep_alive_minutes={POOL_KEEP_ALIVE_MINUTES} "
        f"session_cache_size={SESSION_CACHE_SIZE} "
        f"session_timeout_seconds={SESSION_TIMEOUT_SECONDS} "
        f"applied={'true' if applied else 'false'} "
        f"already={'false' if applied else 'true'} "
        "requests_changed=false provider_bundles_changed=false "
        "production_promotion_authority=false raw_content_logged=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

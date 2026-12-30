#!/usr/bin/env python3
"""TV QuickJS diagnoses are generated from transient logcat without secrets."""
from __future__ import annotations
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/sanitize_native_plugin_console.py"
spec = importlib.util.spec_from_file_location("quickjs_sanitizer", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

P = "french-manga"
FIXTURE = "jujutsu-kaisen-s01e01"
lines = [
    "D/Plugin:repo:FRENCH-MANGA( 5294): Calling getStreams with tmdbId=95479 type=anime s=1 e=1",
    "D/Plugin:repo:FRENCH-MANGA( 5294): getStreams returned: 0 streams",
    "E/Plugin:repo:FRENCH-MANGA( 5294): getStreams error: ReferenceError: secret=value https://private.example/?token=SECRET",
    "E/Plugin:repo:FRENCH-MANGA( 5294): getStreams error: NetworkError URL https://private.example/?Authorization=SECRET",
    "D/Plugin:other( 5294): Calling getStreams with tmdbId=95479 type=anime",
    "D/Plugin:repo:FRENCH-MANGA( 5294): unrelated console output https://secret.example",
]
expected = ["call", "result", "error", "error", None, None]
observed = [mod.extract_line(line, P, FIXTURE) for line in lines]
assert [x["phase"] if x else None for x in observed] == expected, observed
assert observed[0]["requestType"] == "anime"
assert observed[1]["count"] == "0"
assert observed[2]["category"] == "reference_error"
assert observed[3]["category"] == "network_error"

# Exact official PluginRuntime scraperId is repository:providerId.
# Similar names and prefixes from other providers must not own this run.
for spoofed in (
    "D/Plugin:repo:NOT-FRENCH-MANGA( 5294): getStreams returned: 2 streams",
    "D/Plugin:repo:FRENCH-MANGA-DECOY( 5294): getStreams returned: 2 streams",
    "D/Plugin:repo:FRENCH-MANGA2( 5294): Calling getStreams with tmdbId=95479 type=anime",
    "D/Plugin:repo:FRENCHMANGA( 5294): getStreams returned: 2 streams",
):
    assert mod.extract_line(spoofed, P, FIXTURE) is None, spoofed
assert mod.extract_line(
    "D/Plugin:repo:FRENCH-MANGA( 5294): getStreams returned: 2 streams",
    P, FIXTURE
)["count"] == "2"


def run(payload: str) -> str:
    child = subprocess.run(
        [sys.executable, str(SCRIPT), "--provider", P, "--fixture", FIXTURE, "--client", "tv"],
        input=payload, text=True, capture_output=True, timeout=5,
    )
    assert child.returncode == 0, child.stderr
    return child.stdout

wire = run("\n".join(lines) + "\n")
assert wire.count("FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv") == 4
assert "events=4 raw_content_logged=false proof_authority=false" in wire
assert "FIELD_NATIVE_QUICKJS_PHASE_DIAGNOSTIC client=tv" in wire
assert "phase=call events=1" in wire and "phase=error events=2" in wire
assert "blocking_stage=provider_error" in wire
assert "phases=call:1,result:1,error:2,missing_export:0" in wire
# The official console emits the media type only on the preceding call.
# This is an observed invocation join, never an identity inferred from title.
assert "phase=call category=none request_type=anime count=0" in wire
assert "phase=result category=none request_type=anime count=0" in wire
assert "category=reference_error" in wire
for forbidden in ("https://", "SECRET", "token=", "Authorization", "95479", "private.example"):
    assert forbidden not in wire, forbidden
for invalid in ("FRENCH MANGA", "../french-manga", "french-manga?token=secret"):
    child = subprocess.run(
        [sys.executable, str(SCRIPT), "--provider", invalid,
         "--fixture", FIXTURE, "--client", "tv"],
        input="",
        text=True, capture_output=True, timeout=5,
    )
    assert child.returncode != 0, invalid

runtime_lines = [
    "E/PluginRuntime( 5294): Fetch error: java.net.UnknownHostException: https://private.example/?token=SECRET",
    "E/PluginRuntime( 5294): Async fetch bridge error for GET https://private.example/?key=SECRET: javax.net.ssl.SSLHandshakeException",
    "D/PluginRuntime( 5294): Fetch result: 403 Forbidden url=https://private.example/?key=SECRET bodyPreview=token",
    "E/PluginRuntime( 5294): Failed to parse results: TypeError: authorization SECRET",
    "E/OtherRuntime( 5294): Fetch error: https://not-runtime.example/?token=SECRET",
]
# Error classes are often absent from the accepted official Kotlin
# PluginRuntime log; the exception e.message alone must still be recognized.
untyped_runtime_errors = [
    "E/PluginRuntime( 5294): Fetch error: Unable to resolve host \"api.example\": No address associated with hostname",
    "E/PluginRuntime( 5294): Async fetch bridge error for GET https://private.example/path: failed to connect to api.example",
    "E/PluginRuntime( 5294): Fetch error: Trust anchor for certification path not found",
    "E/PluginRuntime( 5294): Fetch error: deadline exceeded while requesting private.example",
]
untyped_wire = run("\n".join(untyped_runtime_errors) + "\n")
for expected in ("category=dns_error", "category=connection_error",
                 "category=tls_error", "category=timeout"):
    assert expected in untyped_wire, (expected, untyped_wire)
for forbidden in ("private.example", "api.example", "https://", "token=", "Authorization"):
    assert forbidden not in untyped_wire, forbidden

runtime_wire = run("\n".join(runtime_lines) + "\n")
assert runtime_wire.count("FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv") == 4, runtime_wire
assert "phase=fetch_error category=dns_error" in runtime_wire
assert "phase=async_fetch_error category=tls_error" in runtime_wire
assert "phase=fetch_status category=none http_class=4xx" in runtime_wire
assert "phase=result_parse_error category=runtime_error" in runtime_wire
assert "owner=client_runtime_unattributed provider_mutation_allowed=false" in runtime_wire
for forbidden in ("https://", "SECRET", "token=", "Authorization", "private.example", "bodyPreview"):
    assert forbidden not in runtime_wire, forbidden

# Bounded runtime failure diagnostics keep only enums, duration and a
# non-reversible host bucket. Raw URLs/hosts/messages must never survive.
fetch_diag_lines = [
    "E/PluginRuntime( 5294): NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=POST path_class=api_path host_bucket=h3 elapsed_ms=8004 error_kind=interrupted_io https://private.example/api/dec?token=SECRET",
    "E/PluginRuntime( 5294): NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=GET path_class=hls_path host_bucket=h7 elapsed_ms=30002 error_kind=socket_timeout https://cdn.private.example/live/master.m3u8?key=SECRET",
    "E/PluginRuntime( 5294): NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=POST path_class=api_path host_bucket=h3 elapsed_ms=120001 error_kind=other",
    "E/PluginRuntime( 5294): NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=POST path_class=../secret host_bucket=h3 elapsed_ms=10 error_kind=other",
    "E/PluginRuntime( 5294): NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1 method=GET path_class=hls_path host_bucket=h6 elapsed_ms=4004 error_kind=media_probe_rejected https://cdn.private.example/live/master.m3u8?key=SECRET",
]
fetch_diag_wire = run("\n".join(fetch_diag_lines) + "\n")
assert fetch_diag_wire.count("FIELD_NATIVE_RUNTIME_FETCH_FAILURE_DIAGNOSTIC client=tv") == 3, fetch_diag_wire
assert "method=POST path_class=api_path host_bucket=h3 elapsed_ms=8004 error_kind=interrupted_io" in fetch_diag_wire
assert "method=GET path_class=hls_path host_bucket=h7 elapsed_ms=30002 error_kind=socket_timeout" in fetch_diag_wire
assert "method=GET path_class=hls_path host_bucket=h6 elapsed_ms=4004 error_kind=media_probe_rejected" in fetch_diag_wire
assert "owner=client_runtime_unattributed provider_mutation_allowed=false proof_authority=false raw_content_logged=false" in fetch_diag_wire
for forbidden in ("https://", "private.example", "cdn.private.example", "/api/dec", "/live/master.m3u8", "token=", "SECRET", "120001", "../secret"):
    assert forbidden not in fetch_diag_wire, (forbidden, fetch_diag_wire)

# Actual official PluginRuntime has both bodyLen and a 300-character
# bodyPreview. Only bounded *enums* may leave the transient logcat stream.
# A shape/prefix hint is not parsed media, request ownership or film identity.
shape_lines = [
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/search?token=SECRET bodyLen=42 bodyPreview={"title":"SECRET","token":"MORESECRET"}',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/episodes.js?key=SECRET bodyLen=900 bodyPreview=const privateToken = "SECRET";',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/embed/example?sig=SECRET bodyLen=200 bodyPreview=<!DOCTYPE html><html lang="fr"><head>',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/media/master.m3u8?sig=SECRET bodyLen=100 bodyPreview=#EXTM3U',
    'D/PluginRuntime( 5294): Fetch result: 403 Forbidden url=https://private.example/player?token=SECRET bodyLen=0 bodyPreview=',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/blob?token=SECRET bodyLen=3 bodyPreview=STR',
]
shape_wire = run("\n".join(shape_lines) + "\n")
for expected in (
    "resource_kind=search_path_hint response_shape=json_object_prefix",
    "resource_kind=episode_script response_shape=javascript_prefix",
    "resource_kind=player_path_hint response_shape=html_prefix",
    "resource_kind=hls_manifest response_shape=hls_prefix",
    "resource_kind=player_path_hint response_shape=empty_body",
    "resource_kind=unknown response_shape=unknown",
):
    assert expected in shape_wire, (expected, shape_wire)
for forbidden in (
    "private.example", "https://", "token=", "Authorization", "MORESECRET",
    "SECRET", "bodyPreview", "bodyLen", "privateToken", "<html", "#EXTM3U",
):
    assert forbidden not in shape_wire, (forbidden, shape_wire)
# Core TMDB requests must not be conflated with provider catalogue
# responses. All hints stay unattributed, bounded and secret-free.
tmdb_lines = [
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://api.themoviedb.org/3/tv/95479?api_key=SECRET bodyLen=18 bodyPreview={"name":"SECRET"}',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://api.themoviedb.org/3/tv/95479/season/1/episode/1?api_key=SECRET bodyLen=10 bodyPreview={"id":123}',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://api.themoviedb.org/3/find/tt12345?api_key=SECRET bodyLen=10 bodyPreview={"id":123}',
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://api.themoviedb.org.evil.example/3/tv/95479?api_key=SECRET bodyLen=10 bodyPreview={"id":123}',
]
tmdb_wire = run("\n".join(tmdb_lines) + "\n")
assert "resource_kind=tmdb_metadata response_shape=json_object_prefix" in tmdb_wire, tmdb_wire
assert "resource_kind=tmdb_episode response_shape=json_object_prefix" in tmdb_wire, tmdb_wire
assert "resource_kind=tmdb_other response_shape=json_object_prefix" in tmdb_wire, tmdb_wire
assert "resource_kind=unknown response_shape=json_object_prefix" in tmdb_wire, tmdb_wire
assert "owner=client_runtime_unattributed provider_mutation_allowed=false" in tmdb_wire
for forbidden in ("api.themoviedb.org", "evil.example", "SECRET", "https://", "api_key"):
    assert forbidden not in tmdb_wire, (forbidden, tmdb_wire)
brain_spec = importlib.util.spec_from_file_location(
    "brain_native_ingest", ROOT / "scripts/ingest_brain_android_tv_emulator.py"
)
assert brain_spec and brain_spec.loader
brain_mod = importlib.util.module_from_spec(brain_spec)
brain_spec.loader.exec_module(brain_mod)
assert {"tmdb_metadata", "tmdb_episode", "tmdb_other"} <= brain_mod.NATIVE_RUNTIME_RESOURCE_HINTS
reader = (ROOT / "engine_v2/scripts/diagnose-native-reader.mjs").read_text(encoding="utf-8")
for hint in ("tmdb_metadata", "tmdb_episode", "tmdb_other"):
    assert f"'{hint}'" in reader, hint

# A source-owned JSON search endpoint is a catalogue hint, not a Core
# metadata endpoint. Do not retain response URLs or infer ownership.
catalogue_wire = run(
    'D/PluginRuntime( 5294): Fetch result: 200 OK '
    'url=https://catalogue.example/fr/data/search.json?token=SECRET '
    'bodyLen=23 bodyPreview=[{"name":"SECRET"}]' + "\n"
)
assert "resource_kind=search_path_hint response_shape=json_array_prefix" in catalogue_wire, catalogue_wire
assert "tmdb_metadata" not in catalogue_wire
for forbidden in ("catalogue.example", "SECRET", "https://", "token="):
    assert forbidden not in catalogue_wire

legacy = mod.extract_runtime_line(runtime_lines[2])
assert legacy["resourceKindHint"] == "unknown"
assert legacy["responseShapeHint"] == "unknown"

# Late HTTP classes/errors must survive the 50-event runtime budget and
# the 100-event QuickJS budget without exposing sensitive raw content.
late = [
    'D/PluginRuntime( 5294): Fetch result: 200 OK url=https://private.example/search?token=SECRET bodyLen=12 bodyPreview={"x":1}'
] * 90
late += ['D/Plugin:repo:FRENCH-MANGA( 5294): getStreams returned: 0 streams'] * 105
late += [
    "D/PluginRuntime( 5294): Fetch result: 403 Forbidden url=https://private.example/player?token=SECRET bodyLen=0 bodyPreview=",
    "E/PluginRuntime( 5294): Fetch error: java.net.UnknownHostException: https://private.example/?key=SECRET",
]
late_wire = run("\n".join(late) + "\n")
assert "http_class=2xx" in late_wire and "http_class=4xx" in late_wire
assert "resource_kind=player_path_hint response_shape=empty_body" in late_wire
assert "phase=fetch_error category=dns_error" in late_wire
assert "events=100 raw_content_logged=false proof_authority=false" in late_wire
assert "observed=92 status_classes_scanned=all_observed_log_events" in late_wire
assert late_wire.count("FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv") <= 50
for forbidden in ("private.example", "https://", "token=", "SECRET", "bodyPreview", "UnknownHostException"):
    assert forbidden not in late_wire, forbidden

# Older bounded sampling retained the first HTTP class witness, but
# overflowed with varied 2xx hints before a late, typed 403 could be emitted.
# Verify the *same-event* 4xx+player+HTML tuple survives mixed traffic.
noisy = [
    "D/PluginRuntime( 5294): Fetch result: 403 Forbidden url=https://private.example/blob?token=SECRET bodyLen=3 bodyPreview=raw",
]
kinds = (
    "search", "episode/1", "player", "episodes.js",
    "asset.js", "media/master.m3u8", "media/master.mpd", "blob",
)
previews = ("", "#EXTM3U", "<?xml", "<html>", '{"x":1}',
            "[1]", "const x=1;", "raw")
for kind in kinds:
    for preview in previews:
        size = 0 if not preview else 60
        noisy.append(
            f"D/PluginRuntime( 5294): Fetch result: 200 OK "
            f"url=https://private.example/{kind}?token=SECRET "
            f"bodyLen={size} bodyPreview={preview}"
        )
noisy.append(
    "D/PluginRuntime( 5294): Fetch result: 403 Forbidden "
    "url=https://private.example/player?token=SECRET "
    "bodyLen=300 bodyPreview=<!DOCTYPE html><html>"
)
diverse_wire = run("\n".join(noisy) + "\n")
assert "http_class=4xx resource_kind=player_path_hint response_shape=html_prefix" in diverse_wire, diverse_wire
assert "http_class=2xx" in diverse_wire, diverse_wire
assert "observed=66 status_classes_scanned=all_observed_log_events" in diverse_wire, diverse_wire
assert diverse_wire.count("FIELD_NATIVE_RUNTIME_LOG_DIAGNOSTIC client=tv") <= 50, diverse_wire
for forbidden in ("private.example", "https://", "token=", "SECRET", "bodyPreview", "<html>"):
    assert forbidden not in diverse_wire, (forbidden, diverse_wire)

empty = run("")
assert "events=0" in empty and "FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv" not in empty
assert "blocking_stage=not_observed" in empty
limit = run((lines[1] + "\n") * 105)
assert limit.count("FIELD_NATIVE_QUICKJS_DIAGNOSTIC client=tv") == 100
runner = (ROOT / "scripts/run_native_corpus_tv_suite.sh").read_text()
assert 'sanitize_native_plugin_console.py' in runner
assert 'adb logcat -d -v brief' in runner
assert '>> "$LOG"' in runner
assert 'raw_content_logged=false' in runner

# The continuous Android TV logcat capture must never persist raw runtime
# fetch messages (API keys / signed stream URLs). The transient, bounded
# console diagnostic sanitizer is a separate collector.
for capture_path in (
    "scripts/run_native_corpus_tv_suite.sh",
    "scripts/run_native_catalog_fallback_tv.sh",
):
    capture = (ROOT / capture_path).read_text(encoding="utf-8")
    assert "adb logcat -v brief NiakvioCorpus:V NiakvioEvidence:V '*:S'" in capture, capture_path
    assert "PluginRuntime:V" not in capture, capture_path
    assert "Plugin:V" not in capture, capture_path

print("Native QuickJS console sanitizer strips all raw media URLs and messages")

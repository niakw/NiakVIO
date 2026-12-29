#!/usr/bin/env python3
"""Browser stream validation test.

Unit checks always run. When Chromium is available, the test starts a local
provider fixture that blocks plain Node/urllib requests (no browser cookie),
opens it in a real Chromium/CDP session, captures the HLS stream and proves
the manifest plus first segment bytes. The proof is then merged into the local
exact-probe report to prove a GitHub/Node-failing provider can become FULL OK.
"""
from __future__ import annotations

import copy
import http.server
import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "automation" / "provider-census-local-exact-probe-latest.json"
VALIDATOR = ROOT / "scripts" / "validate_provider_browser_stream.py"
MERGER = ROOT / "scripts" / "merge_browser_stream_proofs.py"
PROBE = ROOT / "scripts" / "browser_stream_probe.mjs"

sys.path.insert(0, str(ROOT / "scripts"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validator = load_module("validate_provider_browser_stream", VALIDATOR)
merger = load_module("merge_browser_stream_proofs", MERGER)


def chromium_candidates() -> list[str]:
    values = [
        os.environ.get("NIAKVIO_BROWSER_BIN", ""),
        os.environ.get("CHROMIUM_PATH", ""),
        os.environ.get("CHROME_PATH", ""),
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/opt/google/chrome/chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
    ]
    cache = Path.home() / ".cache" / "ms-playwright"
    if cache.is_dir():
        for directory in sorted(cache.glob("chromium-*"), reverse=True):
            for rel in (("chrome-linux64", "chrome"), ("chrome-linux", "chrome"), ("chrome-linux", "headless_shell")):
                values.append(str(directory.joinpath(*rel)))
    return [value for value in values if value and Path(value).is_file()]


def prepare_merge_witness(report: dict) -> tuple[dict, str, dict, int, int]:
    """Return a report with a failed witness row to exercise merge promotion.

    The durable report is now 65/65 playable with zero failed providers. In that
    case a private copy demotes one single-lane proven provider so the merge
    contract still proves failed -> playable promotion without touching disk.
    """
    source = copy.deepcopy(report)
    failed = [str(item).strip().casefold() for item in report.get("failed_providers") or [] if str(item).strip()]
    if failed:
        target_provider = failed[0]
        target_row = next(
            row for row in source["rows"]
            if str(row.get("provider_id") or "").strip().casefold() == target_provider
            and str(row.get("semantic_type") or "").strip()
        )
        return source, target_provider, target_row, int(report["playable_provider_count"]), len(failed)
    counts: dict[str, int] = {}
    for row in source["rows"]:
        provider = str(row.get("provider_id") or "").strip().casefold()
        if provider:
            counts[provider] = counts.get(provider, 0) + 1
    target_row = next(
        row for row in source["rows"]
        if str(row.get("provider_id") or "").strip().casefold()
        and str(row.get("semantic_type") or "").strip()
        and counts.get(str(row.get("provider_id") or "").strip().casefold()) == 1
    )
    target_provider = str(target_row["provider_id"]).strip().casefold()
    for row in source["rows"]:
        if str(row.get("provider_id") or "").strip().casefold() == target_provider:
            row.update({
                "status": "no_streams",
                "raw": 0,
                "playable": 0,
                "verified": 0,
                "debug_stage": "provider_network_zero_result",
            })
    playable = [
        str(provider) for provider in source.get("playable_providers") or []
        if str(provider).strip().casefold() != target_provider
    ]
    source["failed_providers"] = [target_provider]
    source["playable_providers"] = playable
    source["accepted_playable_providers"] = list(playable)
    source["playable_provider_count"] = len(playable)
    source["accepted_playable_provider_count"] = len(playable)
    return source, target_provider, target_row, len(playable), 1


def assert_unit_merge_contract() -> None:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    source, target_provider, target_row, baseline_playable, baseline_failed = prepare_merge_witness(report)
    target_lane = str(target_row["semantic_type"]).strip().casefold()
    assert target_provider in source["failed_providers"]
    proof_row = {
        "provider_id": target_provider,
        "semantic_type": target_lane,
        "fixture_title": str(target_row.get("fixture_title") or "Fixture"),
        "fixture": dict(target_row.get("fixture") or {}),
        "status": "playable_unverified",
        "debug_stage": "provider_returned_streams",
        "debug_progress_stage": "chain_reached",
        "raw": 1,
        "playable": 1,
        "verified": 0,
        "contradictions": 0,
        "identity_safe": True,
        "browserProof": {
            "validation": "chromium-browser-stream",
            "mediaKind": "hls",
            "host": "stream.fixture.invalid",
            "path": "/master.m3u8",
            "manifestValid": True,
            "segmentStatus": 206,
            "segmentBytes": 752,
        },
    }
    proofs = {"isOfficialTmdbCensus": False, "rows": [proof_row]}
    merged = merger.merge_report(source, proofs)
    assert source["playable_provider_count"] == baseline_playable
    assert merged["provider_count"] == int(report["provider_count"])
    assert merged["playable_provider_count"] == baseline_playable + 1
    assert len(merged["failed_providers"]) == baseline_failed - 1
    assert target_provider in merged["playable_providers"]
    assert target_provider not in merged["failed_providers"]
    assert merged["provenance"]["isOfficialTmdbCensus"] is False
    assert merged["provenance"]["counts"] == {
        "active": int(report["provider_count"]),
        "fullOk": baseline_playable + 1,
        "failed": baseline_failed - 1,
    }
    merged_row = next(
        row for row in merged["rows"]
        if row["provider_id"] == target_provider and row["semantic_type"] == target_lane
    )
    assert merged_row["status"] == "playable_unverified"
    assert merged_row["playable"] == 1
    assert merged_row["browserProof"]["manifestValid"] is True

    fixture = {"tmdbId": "157336", "mediaType": "movie", "category": "movie", "title": "Interstellar", "year": 2014}
    overrides = {
        "provider_patches": {
            "67movies": {
                "official_site": "https://67movies.gd/",
                "learned_routes": ["/watch/movie/{tmdbId}", "/?s={query}"],
            }
        }
    }
    urls = validator.build_candidate_urls("67movies", fixture, overrides)
    assert urls[0] == "https://67movies.gd/watch/movie/157336", urls
    assert "https://67movies.gd/?s=Interstellar" in urls, urls
    assert all("secret" not in url for url in urls)


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        return

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        cookie = self.headers.get("Cookie") or ""
        path = parsed.path
        if path == "/watch/movie/157336":
            if "browser_ok=1" not in cookie:
                body = (
                    "<!doctype html><html><head><title>Quick check</title></head><body>"
                    "Checking your browser...<script>"
                    "setTimeout(()=>{document.cookie='browser_ok=1; path=/'; location.reload();}, 250);"
                    "</script></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = (
                "<!doctype html><html><head><title>Fixture Provider</title></head><body>"
                "<h1>Fixture Provider</h1><script>fetch('/media/master.m3u8?token=secret-stream-token').then(r=>r.text());</script>"
                "</body></html>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/media/master.m3u8":
            if "browser_ok=1" not in cookie:
                body = b"forbidden: browser cookie required"
                self.send_response(403)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            body = b"#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:4\n#EXTINF:4.0,\n/media/seg0.ts\n#EXT-X-ENDLIST\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/vnd.apple.mpegurl")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/media/seg0.ts":
            if "browser_ok=1" not in cookie:
                self.send_response(403)
                self.end_headers()
                return
            body = bytes([0x47]) + b"\x00" * 187
            body = body * 4
            self.send_response(206)
            self.send_header("Content-Type", "video/mp2t")
            self.send_header("Content-Range", f"bytes 0-{len(body)-1}/{len(body)}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()


def run_browser_fixture() -> bool:
    """Return True when executed; False when this host has no runnable Chromium."""
    require = os.environ.get("NIAKVIO_REQUIRE_BROWSER_STREAM_TEST") == "1"
    candidates = chromium_candidates()
    if not candidates:
        if require:
            raise AssertionError("browser stream test requires Chromium (none found)")
        print("browser stream real-browser fixture skipped: Chromium not found")
        return False
    raw_report = json.loads(REPORT.read_text(encoding="utf-8"))
    report, target_provider, target_row, baseline_playable, baseline_failed = prepare_merge_witness(raw_report)
    target_lane = str(target_row["semantic_type"]).strip().casefold()
    fixture_slug = {
        "anime": "jujutsu-kaisen-s01e01",
        "tv": "breaking-bad-s01e01",
        "movie": "interstellar",
    }.get(target_lane)
    assert fixture_slug, target_lane

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    page_url = f"http://127.0.0.1:{port}/watch/movie/157336"
    try:
        # Prove that the plain non-browser path is closed without the browser cookie.
        try:
            urlopen(Request(f"http://127.0.0.1:{port}/media/master.m3u8"), timeout=5)
            raise AssertionError("plain Node/urllib request unexpectedly passed")
        except Exception as exc:
            assert getattr(exc, "code", None) == 403, exc

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "browser-proofs.json"
            env = os.environ.copy()
            env["NIAKVIO_BROWSER_BIN"] = candidates[0]
            proc = subprocess.run(
                [
                    sys.executable,
                    str(VALIDATOR),
                    "--provider",
                    target_provider,
                    "--lane",
                    target_lane,
                    "--fixture-slug",
                    fixture_slug,
                    "--url",
                    page_url,
                    "--output",
                    str(output),
                    "--wait-ms",
                    "8000",
                    "--timeout",
                    "60",
                ],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                timeout=75,
                check=False,
            )
            if proc.returncode != 0:
                if "chromium" in (proc.stdout + proc.stderr).lower() and not require:
                    print("browser stream real-browser fixture skipped: Chromium cannot launch on this host")
                    return False
                raise AssertionError(f"browser stream validation failed rc={proc.returncode}\n{proc.stdout}\n{proc.stderr}")
            assert "ok=true" in proc.stdout, proc.stdout
            proof_text = output.read_text(encoding="utf-8")
            assert "secret-stream-token" not in proof_text
            proofs = json.loads(proof_text)
            assert proofs["isOfficialTmdbCensus"] is False
            assert len(proofs["rows"]) == 1
            row = proofs["rows"][0]
            assert row["provider_id"] == target_provider and row["semantic_type"] == target_lane
            proof = row["browserProof"]
            assert proof["mediaKind"] == "hls", proof
            assert proof["manifestValid"] is True, proof
            assert proof["segmentStatus"] in (200, 206), proof
            assert proof["segmentBytes"] >= 16, proof
            assert proof["host"] == "127.0.0.1", proof
            assert "token" not in proof.get("path", "")

            assert target_provider in report["failed_providers"]
            assert len(report["failed_providers"]) == baseline_failed
            merged = merger.merge_report(report, proofs)
            assert merged["playable_provider_count"] == baseline_playable + 1
            assert target_provider in merged["playable_providers"]
            assert len(merged["failed_providers"]) == baseline_failed - 1
        print("browser stream real-browser fixture passed")
        return True
    finally:
        server.shutdown()
        server.server_close()


def main() -> int:
    assert PROBE.is_file()
    node_check = subprocess.run(["node", "--check", str(PROBE)], capture_output=True, text=True, check=False)
    assert node_check.returncode == 0, node_check.stderr
    assert_unit_merge_contract()
    run_browser_fixture()
    print("provider browser stream validation contract passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "provider_base_store.py"
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location("provider_base_store", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

data = b"module.exports={getStreams:async()=>[]};\n"
digest = module.sha256(data)
relative = module.base_relative("Stream Zo", digest)
assert relative.startswith("provider-bases/stream-zo--base--"), relative
assert relative.endswith(".js"), relative
assert module.safe_base_path(relative) == (ROOT / relative).resolve()
assert module.safe_base_path("../providers/escape.js") is None
assert module.safe_base_path("providers/not-a-base.js") is None

clean = module.build_clean_provider_seed(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["movie", "tv"]},
    known_site="https://example.invalid",
    provider_model={
        "strategy": "html_scraper",
        "officialSite": "https://example.invalid",
        "origins": ["https://example.invalid"],
        "routes": ["/search", "/watch"],
        "observedUrls": ["https://example.invalid/search"],
    },
)
text = clean.decode("utf-8")
assert "NIAKVIO_PROVIDER_BASE_OWNED_V3" in text
assert module.PROVIDER_BASE_OWNED_MARKER == "NIAKVIO_PROVIDER_BASE_OWNED_V3"
assert module.CLEAN_RECONSTRUCTION_AUTHORING_VERSION >= 3
assert module.CLEAN_RECONSTRUCTION_SOURCE == "niakvio-clean-reconstruction-v3"
assert "async function getStreams" in text
assert "function _playerLike" in text
assert "async function _crawlDirectMedia" in text
assert "function _runtimeApiUrls" in text
assert "function _directPlayerUrls" in text
assert "function _mediaNamespace(mediaType)" in text
assert "const desiredMedia = _mediaNamespace(mediaType);" in text
assert 'const transportType = _mediaNamespace(mediaType);' in text
assert '"?m=" + encodeURIComponent(transportType)' in text
assert '"&id=" + encodeURIComponent(_text(tmdbId))' in text
assert "function _sourceUrls" in text
assert "async function _resolveRuntimeApi" in text
assert "function _crawlEligible(url)" in text
assert "const discoveredNested = _uniq(urls.filter(_crawlEligible).sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a))).slice(0, 10);" in text
assert "const crawled = await _crawlDirectMedia(" in text
assert text.index("const runtime = await _resolveRuntimeApi(") < text.index("const crawled = await _crawlDirectMedia(")
assert '(!meta.title && !meta.tmdbId)' in text
assert 'tmdbId: String(tmdbId || "")' in text
assert "requests < requestBudget" in text
assert "Math.min(32, Math.max(12, queue.length + 8))" in text
assert "requests < 7" not in text
# Query-parameter mining is intentionally bounded; only deprecated observedUrls fan-out is forbidden.
assert "function _detailGuesses" not in text
assert "if (!_runtimePlanAvailable()) return [];" in text
assert "NIAKVIO_PROVIDER_MODEL.observedUrls || []" not in text
assert "function _apiBases()" in text
assert 'const bases = kind === "api" ? _apiBases() : _searchBases();' in text
assert '!(type === "movie" && NIAKVIO_PROVIDER_MODEL.supportedTypes.includes("anime"))' not in text

clean_model = module.build_provider_data_model(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["movie", "tv"]},
    known_site="https://example.invalid",
    provider_model={
        "strategy": "html_scraper",
        "officialSite": "https://example.invalid",
        "origins": ["https://example.invalid"],
        "routes": ["/search", "/watch"],
    },
)
assert clean_model["authoring"] == module.CURRENT_PROVIDER_MODEL_AUTHORING
assert clean_model["upstreamCodeEmbedded"] is False
assert clean_model["upstreamCodeExecuted"] is False
assert clean_model["routePlanVersion"] == 3

dirty_model = module.build_provider_data_model(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["anime"]},
    known_site="https://example.invalid",
    provider_model={
        "strategy": "html_scraper",
        "officialSite": "https://example.invalid",
        "origins": ["https://example.invalid", "https://npms.io", "https://lodash.com"],
        "observedUrls": [
            "https://example.invalid/watch",
            "https://sendvid.com/embed/${token}",
            "https://openjsf.org/",
        ],
        "routes": ["/?s={query}", "/embed/${token}", "/search?q=ponyfill", "/license"],
    },
)
assert dirty_model["origins"] == ["https://example.invalid"]
assert dirty_model["observedUrls"] == ["https://example.invalid/watch"]
assert dirty_model["routes"] == ["/?s={query}"]
assert dirty_model["upstreamCodeEmbedded"] is False
assert dirty_model["upstreamCodeExecuted"] is False

# CodeQL #889: host filtering must use the parsed hostname, never a URL substring.
assert module._provider_data_url_is_executable("https://user:pass@npms.io:443/path") is False
assert module._provider_data_url_is_executable("https://NPMS.IO./path") is False
assert module._provider_data_url_is_executable("https://sub.t.me/channel") is False
assert module._provider_data_url_is_executable("https://example.invalid/path?next=https://npms.io/") is True
assert module._provider_data_url_is_executable("https://npms.io.evil.example/path") is True
assert module._provider_data_url_is_executable("https://not-t.me/path") is True

module.assert_base_layering(clean, "synthetic-clean")
with tempfile.NamedTemporaryFile(suffix=".js") as handle:
    handle.write(clean)
    handle.flush()
    subprocess.run(["node", "--check", handle.name], check=True)
module.validate_base(clean, "synthetic-clean")

print("ProviderBase store unit tests passed")
#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import prepare_native_corpus_validation as corpus  # noqa: E402
from rotating_corpus import fixture_by_slug  # noqa: E402


def load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


restage = load_module("native_hydration_restage", "scripts/restage_native_corpus_client.py")
tv_fixture = fixture_by_slug("breaking-bad-s01e01")
metadata = corpus.canonical_fixture_metadata(tv_fixture)
assert metadata["id"] == 1396
assert metadata["title"] == "Breaking Bad"
assert metadata["name"] == "Breaking Bad"
assert metadata["original_title"] == "Breaking Bad"
assert metadata["release_date"] == "2008-01-01"
assert metadata["first_air_date"] == "2008-01-01"
assert metadata["aliases"] == ["Breaking Bad"]
assert metadata["genres"] == []
assert metadata["keywords"] == []
assert metadata["canonicalMediaType"] == "tv"
assert metadata["nuvioInputMediaType"] == "tv"
assert metadata["__nuvioTmdbId"] == "1396"
assert metadata["__nuvioTmdbNamespace"] == "tv"
assert "original_language" not in metadata

anime_fixture = fixture_by_slug("jujutsu-kaisen-s01e01")
anime_metadata = corpus.canonical_fixture_metadata(anime_fixture)
assert anime_metadata["__nuvioTmdbNamespace"] == "tv"
assert anime_metadata["canonicalMediaType"] == "anime"
assert anime_metadata["nuvioInputMediaType"] == "anime"
assert "original_language" not in anime_metadata

provider = [{"id": "papadustream", "asset": "p000.js", "enabled": True, "logo": ""}]
for client in ("mobile", "tv"):
    source = corpus.android_test(tv_fixture, provider, client)
    assert "return source + canonicalMetadataHydrationSuffix" in source
    match = re.search(r'private val canonicalMetadataHydrationSuffix: String = (".*")\n', source)
    assert match, client
    suffix = json.loads(match.group(1))
    assert "NIAKVIO_CANONICAL_TMDB_HYDRATION_V1" in suffix
    assert '"title":"Breaking Bad"' in suffix
    assert '"first_air_date":"2008-01-01"' in suffix
    assert '"genres":[]' in suffix
    assert '"keywords":[]' in suffix
    assert '"__nuvioTmdbNamespace":"tv"' in suffix
    assert "original_language" not in suffix
    restaged = restage.preserve_runtime_errors(source, client)
    assert "trapRuntimeErrors(code(provider.asset))" in restaged
    assert "canonicalMetadataHydrationSuffix" in restaged

# Prove the exact suffix shipped inside the generated mobile Kotlin source
# hydrates Core's closure-local media cache in place before getStreams runs.
source = corpus.android_test(tv_fixture, provider, "mobile")
suffix = json.loads(re.search(
    r'private val canonicalMetadataHydrationSuffix: String = (".*")\n', source
).group(1))
synthetic_provider = r'''
const mediaCache = Object.create(null);
globalThis.__nuvioTmdbMetadataCacheV1 = mediaCache;
function hasTmdbMetadata(m) {
  return !!m && (Array.isArray(m.genres) || Array.isArray(m.genre_ids)
    || Array.isArray(m.genreIds) || !!m.original_language
    || m.keywords);
}
module.exports = {
  getStreams: async function(id, type, season, episode) {
    delete globalThis.__nuvioMediaContext;
    const row = mediaCache[type + ':' + String(id)];
    const md = row && row.state === 'ok' ? row.metadata : null;
    if (!hasTmdbMetadata(md)) return [];
    if (String(id) !== '1396' || type !== 'tv' || season !== 1 || episode !== 1) return [];
    if (md.title !== 'Breaking Bad' || md.first_air_date !== '2008-01-01') return [];
    if (md.canonicalMediaType !== 'tv' || md.genres.length !== 0) return [];
    if (md.original_language) throw new Error('language fabricated');
    return [{ url: 'https://media.invalid/tv.mp4', name: md.title, language: 'und' }];
  },
};
'''
runner = r'''
const provider = require(process.argv[2]);
provider.getStreams('1396', 'tv', 1, 1).then((rows) => {
  if (!Array.isArray(rows) || rows.length !== 1 || rows[0].name !== 'Breaking Bad') {
    throw new Error('mobile hydration failed: ' + JSON.stringify(rows));
  }
  console.log('MOBILE_CANONICAL_METADATA_HYDRATION_OK');
}).catch((error) => { console.error(error); process.exit(1); });
'''
with tempfile.TemporaryDirectory() as raw_tmp:
    tmp = Path(raw_tmp)
    provider_path = tmp / "provider.js"
    runner_path = tmp / "runner.cjs"
    provider_path.write_text(synthetic_provider + suffix, encoding="utf-8")
    runner_path.write_text(runner, encoding="utf-8")
    result = subprocess.run(
        ["node", str(runner_path), str(provider_path)],
        cwd=ROOT, text=True, capture_output=True, timeout=20,
    )
    if result.returncode:
        raise AssertionError(result.stdout + "\n" + result.stderr)
    assert "MOBILE_CANONICAL_METADATA_HYDRATION_OK" in result.stdout

print("native canonical metadata hydration test passed: tv_fixture=breaking-bad-s01e01 clients=mobile,tv")

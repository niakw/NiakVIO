#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


identity = load_module(
    "global_stream_identity_anime_normalization",
    ROOT / "scripts/provider_patches/global_stream_identity_v1.py",
)
catalogue = load_module(
    "global_catalogue_alias_anime_identity",
    ROOT / "scripts/provider_patches/global_catalogue_alias_recovery_v2.py",
)

METADATA = {
    "id": 61223,
    "title": "Akame ga Kill!",
    "name": "Akame ga Kill!",
    "original_name": "アカメが斬る！",
    "first_air_date": "2014-07-07",
}

IDENTITY_ROW = {
    "name": "Mugiwara",
    "title": "Mugiwara",
    "url": "https://cdn.example/akame-s01e01/master.m3u8",
    "quality": "720p",
    "language": "VOSTFR",
    "niakvioIdentityAuthority": "provider-source-coordinate-v1",
    "niakvioIdentitySourceTitle": "Akame ga Kill!",
    "niakvioIdentityMediaType": "anime",
    "niakvioIdentitySeason": 1,
    "niakvioIdentityEpisode": 1,
    "niakvioPresentationOnly": True,
}


def run_provider(compiled: str, request: dict) -> list[dict]:
    script = (
        compiled
        + "\nmodule.exports.getStreams("
        + json.dumps(request)
        + ").then(v=>process.stdout.write(JSON.stringify(v))).catch(e=>{console.error(e);process.exit(1)});\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".cjs", encoding="utf-8", delete=False) as handle:
        handle.write(script)
        path = Path(handle.name)
    try:
        result = subprocess.run(["node", str(path)], cwd=ROOT, text=True, capture_output=True, timeout=30)
    finally:
        path.unlink(missing_ok=True)
    assert result.returncode == 0, result.stdout + result.stderr
    value = json.loads(result.stdout)
    assert isinstance(value, list), value
    return value


# Core stream identity must normalize the semantic anime/tv aliases before
# comparing a provider-declared anime identity with an anime request.
identity_source = "module.exports={getStreams:async()=>[" + json.dumps(IDENTITY_ROW) + "]};"
identity_patched = identity.apply(identity_source, context={"provider_id": "mugiwarastream"})
identity_request = {
    "tmdbId": "61223",
    "mediaType": "anime",
    "season": 1,
    "episode": 1,
    "tmdbMetadata": METADATA,
}
assert identity_patched.count("niakvioIdentityMediaType") >= 1
kept = run_provider(identity_patched, identity_request)
assert len(kept) == 1, kept
assert kept[0]["url"] == IDENTITY_ROW["url"]

wrong_episode = dict(IDENTITY_ROW, niakvioIdentityEpisode=2)
wrong_source = "module.exports={getStreams:async()=>[" + json.dumps(wrong_episode) + "]};"
wrong_patched = identity.apply(wrong_source, context={"provider_id": "mugiwarastream"})
assert run_provider(wrong_patched, identity_request) == []

# Catalogue guard rejects branded display titles without content evidence, but
# must keep a stream whose provider source identity matches the TMDB title and
# exact season/episode coordinates.
branded = dict(IDENTITY_ROW, name="👒 Mugiwara-no-Streaming", title="👒 Mugiwara-no-Streaming")
guard_request = {
    "tmdbId": "61223",
    "mediaType": "anime",
    "season": 1,
    "episode": 1,
    "tmdbMetadata": METADATA,
}

with_identity_source = "module.exports={getStreams:async()=>[" + json.dumps(branded) + "]};"
with_identity_patched = catalogue.apply(with_identity_source, {"provider_name": "mugiwarastream"})
assert len(run_provider(with_identity_patched, guard_request)) == 1

without_identity = {key: value for key, value in branded.items() if not key.startswith("niakvioIdentity")}
without_identity_source = "module.exports={getStreams:async()=>[" + json.dumps(without_identity) + "]};"
without_identity_patched = catalogue.apply(without_identity_source, {"provider_name": "mugiwarastream"})
assert run_provider(without_identity_patched, guard_request) == []

wrong_world = dict(branded, niakvioIdentitySourceTitle="Haikyu!!")
wrong_world_source = "module.exports={getStreams:async()=>[" + json.dumps(wrong_world) + "]};"
wrong_world_patched = catalogue.apply(wrong_world_source, {"provider_name": "mugiwarastream"})
assert run_provider(wrong_world_patched, guard_request) == []

print("anime identity normalization and catalogue source-coordinate guard tests passed")

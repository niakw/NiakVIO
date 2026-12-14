#!/usr/bin/env python3
"""Immutable published sidecars survive local Brain candidate materialization.

Two synthetic provider families (anime and movie), no external network,
no real playback evidence, no production authority.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "native_provider_identity_sidecar.cjs"
FALLBACK = (ROOT / "scripts" / "run_native_catalog_fallback_tv.sh").read_text()
assert 'IDENTITY_SNAPSHOT_ARGS+=(--published-source-snapshot true)' in FALLBACK
assert '"${IDENTITY_SNAPSHOT_ARGS[@]}"' in FALLBACK
assert 'if [[ "$ALLOW_LOCAL_MANIFEST" != "1" ]]' in FALLBACK

with tempfile.TemporaryDirectory(prefix="native-published-provenance-") as directory:
    work = Path(directory)
    (work / "providers").mkdir()
    (work / "vf").mkdir()
    original = {
        "anime-catalogue": b"module.exports={getStreams:()=>['anime-original']};\n",
        "movie-catalogue": b"module.exports={getStreams:()=>['movie-original']};\n",
    }
    names = {
        "anime-catalogue": "providers/anime-catalogue-1111.js",
        "movie-catalogue": "providers/movie-catalogue-2222.js",
    }
    for provider, content in original.items():
        (work / names[provider]).write_bytes(content)
    (work / "manifest.json").write_text(json.dumps({
        "scrapers": [
            {"id": "anime-catalogue", "filename": names["anime-catalogue"]},
            {"id": "unsafe-catalogue", "filename": "../escape.js"},
        ]}), encoding="utf-8")
    (work / "vf/manifest.json").write_text(json.dumps({
        "scrapers": [{"id": "movie-catalogue", "filename": "../" + names["movie-catalogue"]}]
    }), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    subprocess.run(["git", "add", "."], cwd=work, check=True)
    subprocess.run(["git", "-c", "user.name=NiakVIO Test", "-c", "user.email=test@example.com",
                    "commit", "-qm", "immutable published source"], cwd=work, check=True)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=work, text=True).strip()

    for provider, filename in names.items():
        (work / filename).write_text("candidate-mutated-source\n", encoding="utf-8")
    (work / "manifest.json").write_text(json.dumps({
        "scrapers": [{"id": "anime-catalogue", "filename": "providers/candidate-anime.js"}]
    }), encoding="utf-8")
    (work / "vf/manifest.json").write_text(json.dumps({
        "scrapers": [{"id": "movie-catalogue", "filename": "../providers/candidate-movie.js"}]
    }), encoding="utf-8")

    expression = (
        "const crypto=require('node:crypto');"
        "const m=require(process.argv[1]);"
        "const v=m.readPublishedProviderBytes("
        "process.argv[2],process.argv[3],process.argv[4],process.argv[5]);"
        "process.stdout.write(crypto.createHash('sha256').update(v).digest('hex'));"
    )

    def read(manifest, provider, ref=sha):
        return subprocess.run(
            ["node", "-e", expression, str(SCRIPT), str(work), str(work / manifest), provider, ref],
            cwd=ROOT, capture_output=True, text=True, timeout=15)

    for manifest, provider in (("manifest.json", "anime-catalogue"),
                               ("vf/manifest.json", "movie-catalogue")):
        result = read(manifest, provider)
        assert result.returncode == 0, (provider, result.stderr)
        assert result.stdout == hashlib.sha256(original[provider]).hexdigest()
    assert read("manifest.json", "anime-catalogue", "f" * 40).returncode != 0
    assert read("manifest.json", "unsafe-catalogue").returncode != 0
    assert read("manifest.json", "not-a-provider").returncode != 0

print("NATIVE_PUBLISHED_FALLBACK_SNAPSHOT_OK two_families=true pinned_git=true candidate_isolated=true publication=false")

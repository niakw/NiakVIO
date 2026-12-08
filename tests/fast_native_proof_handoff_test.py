#!/usr/bin/env python3
"""Fast Brain no-mutation results can request native proof, never claim it."""
import importlib.util
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("proof_handoff",
    ROOT / "scripts/select_fast_native_proof_handoff.py")
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)
SHA = "a" * 40
summary = {
    "selectedProviders": ["french-manga"],
    "proofValidationOnlyProviders": ["french-manga"],
    "candidateProviders": [], "validatedProviders": [],
    "brainAttemptFunnel": {
        "generatedAttemptCount": 0, "compiledProgramCount": 0,
        "validatedRepairCount": 0,
    },
}
row = {
    "id": "FRENCH-MANGA", "enabled": True,
    "filename": "providers/french-manga--nuvio--test.js",
    "canonicalSupportedTypes": ["anime"],
    "supportedTypes": ["anime", "tv"],
}
global_manifest = {"scrapers": [row]}
vf_manifest = {"scrapers": [{**row, "filename": "../" + row["filename"]}]}
fixtures = {"fixtures": [
    {"slug": "bad-movie", "providers": ["FRENCH-MANGA"],
     "fixture": {"tmdbId": "123", "title": "Movie", "mediaType": "movie"}},
    {"slug": "jujutsu-kaisen-s01e01", "providers": ["FRENCH-MANGA"],
     "fixture": {"tmdbId": "95479", "title": "Jujutsu Kaisen",
                 "mediaType": "anime", "season": 1, "episode": 1}},
    {"slug": "unknown-show", "providers": ["FRENCH-MANGA"],
     "fixture": {"tmdbId": "123", "title": "Unknown", "mediaType": "anime"}},
]}
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    (root / "providers").mkdir()
    (root / row["filename"]).write_text("module.exports={};", encoding="utf-8")
    def select(s=summary, g=global_manifest, v=vf_manifest, f=fixtures, sha=SHA):
        return mod.select(s, g, v, f, sha, root=root)
    good = select()
    assert good["eligible"] is True, good
    assert good["provider"] == "french-manga"
    assert good["targetFixture"] == "jujutsu-kaisen-s01e01"
    assert good["sourceNiakvioSha"] == SHA
    assert good["publicationAuthority"] is False
    assert good["repairAuthority"] is False
    assert good["nativePlaybackAuthority"] is False
    assert good["candidateRematerialize"] is False
    for invalid in (
        {**summary, "selectedProviders": ["french-manga", "primewire"]},
        {**summary, "proofValidationOnlyProviders": []},
        {**summary, "candidateProviders": ["french-manga"]},
        {**summary, "brainAttemptFunnel": {**summary["brainAttemptFunnel"],
                                         "generatedAttemptCount": 1}},
        {**summary, "brainAttemptFunnel": {**summary["brainAttemptFunnel"],
                                         "compiledProgramCount": 1}},
    ):
        assert select(s=invalid)["eligible"] is False
    assert select(g={"scrapers": [{**row, "enabled": False}]})["eligible"] is False
    assert select(v={"scrapers": [{**row, "filename": "../providers/unrelated.js"}]})["eligible"] is False
    assert select(f={"fixtures": []})["eligible"] is False
    assert select(f={"fixtures": [fixtures["fixtures"][0]]})["eligible"] is False
    assert select(f={"fixtures": [fixtures["fixtures"][2]]})["eligible"] is False
    assert select(g={"scrapers": [{**row, "filename": "provider-old/demo.js"}]})["eligible"] is False
    for bad in ("", "a" * 39, "g" * 40, "origin/main", "a" * 40 + "-retest"):
        try:
            select(sha=bad)
        except ValueError:
            pass
        else:
            raise AssertionError("untrusted native source SHA accepted: " + bad)
    # Detect a physical symlink outside managed source, not a cosmetic suffix.
    (root / row["filename"]).unlink()
    (root / row["filename"]).symlink_to(root / "outside.js")
    assert select()["eligible"] is False
print("FAST_NATIVE_PROOF_HANDOFF_OK one_source_one_fixture_no_native_authority=true")

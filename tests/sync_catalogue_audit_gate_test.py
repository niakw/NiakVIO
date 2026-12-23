#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "sync.yml"
sys.path.insert(0, str(ROOT / "scripts"))

from quarantine_catalogue_audit_failures import derive_scopes, scoped_quarantine_source  # noqa: E402


def assert_scoped_quarantine_runtime() -> None:
    single_tv = [{
        "fixture": "vf_revenant_s01e01",
        "provider_id": "streamzo",
        "identity_contradiction_count": 1,
        "playable_stream_count": 1,
    }]
    scopes = derive_scopes(single_tv)
    assert len(scopes) == 1 and scopes[0]["kind"] == "fixture", scopes
    assert scopes[0]["mediaType"] == "tv" and scopes[0]["tmdbId"] == "126485", scopes

    impossible = [{
        "fixture": "impossible_movie",
        "provider_id": "example",
        "identity_contradiction_count": 1,
        "playable_identity_false_positive": True,
        "playable_stream_count": 1,
    }]
    impossible_scopes = derive_scopes(impossible)
    assert impossible_scopes == [{
        "kind": "media_type",
        "mediaType": "movie",
        "reason": "playable_unknown_identity_false_positive",
    }], impossible_scopes

    repeated_tv = single_tv + [{
        "fixture": "vf_jjk_s01e01",
        "provider_id": "streamzo",
        "identity_contradiction_count": 1,
        "playable_stream_count": 1,
    }]
    repeated_scopes = derive_scopes(repeated_tv)
    assert repeated_scopes == [{
        "kind": "media_type",
        "mediaType": "tv",
        "reason": "repeated_playable_identity_contradiction",
    }], repeated_scopes

    source = "module.exports={getStreams:async function(id,type,season,episode){return [{url:'https://media.example/ok.mp4'}]}};"
    wrapped = scoped_quarantine_source(source, "streamzo", scopes)
    with tempfile.NamedTemporaryFile("w", suffix=".cjs", encoding="utf-8", delete=False) as handle:
        handle.write(wrapped)
        handle.write("\n(async()=>{const p=module.exports;const movie=await p.getStreams('1215638','movie',null,null);const bad=await p.getStreams('126485','tv',1,1);const other=await p.getStreams('95479','tv',1,1);const objectBad=await p.getStreams({tmdbId:'126485',mediaType:'tv',season:1,episode:1});if(movie.length!==1||bad.length!==0||other.length!==1||objectBad.length!==0)process.exit(7)})().catch(()=>process.exit(8));\n")
        path = Path(handle.name)
    try:
        result = subprocess.run(["node", str(path)], capture_output=True, text=True, timeout=10)
        assert result.returncode == 0, result.stdout + result.stderr
    finally:
        path.unlink(missing_ok=True)


def main() -> int:
    text = WORKFLOW.read_text(encoding="utf-8")
    assert text.startswith("name: CORE - Verify & Publish")

    # Current verification workflow observes exact published bytes and publishes
    # only allowlisted observation evidence. Runtime publication belongs to the
    # separate release finalizer.
    build = text.index("- name: Deep - build exact published-provider observation stage")
    observe = text.index("- name: Deep - observe all exact published providers")
    reproject = text.index("- name: Deep - reproject manifests and integrity inventories")
    publish = text.index("- name: Deep - publish reports, manifests and hashes")
    assert build < observe < reproject < publish

    assert "python scripts/build_published_provider_stage.py --stage staging-published" in text
    assert "node scripts/health_check.mjs --deep" in text
    assert "python scripts/build_observational_health_report.py" in text
    assert "python scripts/generate_diagnostics.py" in text
    assert "python scripts/reapply_published_overrides.py --check" in text
    assert (
        "git diff --exit-code -- providers provider-bases provider-overrides.json "
        "provider_catalog.json provider-type-policy.json scripts/provider_patches"
    ) in text

    upload = text[text.index("- name: Deep - upload evidence"):publish]
    assert "name: provider-v3-deep-${{ github.run_id }}" in upload
    assert "health-output/diagnostics-report.json" in upload
    assert "health-output/diagnostics-report.html" in upload

    publish_block = text[publish:]
    assert "github.event_name != 'pull_request' && github.ref == 'refs/heads/main'" in publish_block
    assert "Deep staged a forbidden runtime/DATA path." in publish_block
    assert "FIELD_CORE_PUBLICATION_SKIPPED reason=main_advanced" in publish_block

    for forbidden in (
        "scripts/audit_catalogue_media.py",
        "run_adaptive_deep_repair.py",
        "run_adaptive_quick_repair.py",
        "promote_candidates.py",
        "materialize_provider_v3_all.py",
        "git push --force",
    ):
        assert forbidden not in text, forbidden

    assert_scoped_quarantine_runtime()
    print("observational sync workflow guard and scoped quarantine tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

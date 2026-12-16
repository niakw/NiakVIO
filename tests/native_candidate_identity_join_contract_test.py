#!/usr/bin/env python3
"""Official TV isolated candidate joins its executed bytes, never baseline load."""
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts/gate_native_identity_playback_join.cjs"
RUNNER = (ROOT / "scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
assert '--candidate-sha256 "$NIAKVIO_NATIVE_CANDIDATE_SHA256"' in RUNNER
assert '"${IDENTITY_CANDIDATE_ARGS[@]}"' in RUNNER
PROVIDER = "neko-sama"
ENCODED = base64.urlsafe_b64encode(PROVIDER.encode()).decode().rstrip("=")
SOURCE = "a" * 40
PUBLISHED = "b" * 64
CANDIDATE = "c" * 64
STREAM = "d" * 64
FIXTURE = "jujutsu-kaisen-2020-s01e01"
FIELDS = "client=tv fixture=" + FIXTURE + " provider64=" + ENCODED
SIDECAR = {
    "schemaVersion": 1,
    "authority": "current-byte-provider-identity-sidecar",
    "sourceNiakvioSha": SOURCE, "provider": PROVIDER, "fixture": FIXTURE,
    "providerArtifactSha256": CANDIDATE,
    "expectedMediaType":"anime",
    "rows": [{"streamSha256": STREAM, "status": "match",
              "reason": "matching_catalogue_id",
              "catalogueIdVerified": True, "catalogueNamespace": "tmdb"}],
    "proofAuthority": False, "publicationAuthority": False,
    "nativePlaybackAuthority": False, "rawAddressRetained": False,
}
LOADED = f"FIELD_NATIVE_PROVIDER_LOAD_RESULT {FIELDS} metadata_match=true code_sha256={PUBLISHED}"
BYTE = ("FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK client=tv provider64=" + ENCODED +
        " sha256=" + CANDIDATE +
        " matched=true runtime=official_plugin_manager production_playback_authority=false")
RESULT = ("FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT client=tv provider64=" + ENCODED +
          " sha256=" + CANDIDATE + " count=1 runtime=official_plugin_manager authority=diagnostic_only")
RESTORED = ("FIELD_NATIVE_CANDIDATE_RESTORED client=tv provider64=" +
            ENCODED + " exact_previous_state=true diagnostic_only=true")
ROW = f"FIELD_NATIVE_ROW {FIELDS} request_type=anime index=0 stream_sha256={STREAM}"
PLAYER = (f"FIELD_NATIVE_PLAYER {FIELDS} request_type=anime index=0 state=ready " +
          "engine=exoplayer production_surface=true diagnostic_played=true video_width=1920 " +
          "video_height=1080 failure_stage=none")
TRANSPORT = (f"FIELD_NATIVE_TRANSPORT {FIELDS} request_type=anime index=0 " +
             "state=ok kind=hls status=200 extm3u=true")
POSITIVE = [LOADED, BYTE, RESULT, RESTORED, ROW, PLAYER, TRANSPORT]

with tempfile.TemporaryDirectory(prefix="native-source-candidate-gate-") as raw:
    root = Path(raw)
    sidecar = root / "sidecar.json"
    logs = root / "native.log"
    sidecar.write_text(json.dumps(SIDECAR), encoding="utf-8")
    args = [
        "node", str(GATE), "--sidecar", str(sidecar), "--log", str(logs),
        "--source-sha", SOURCE, "--provider", PROVIDER,
        "--fixture", FIXTURE, "--client", "tv",
    ]

    def check(lines: list[str], candidate: bool = True):
        # The real Android emulator prefixes records with PID/tag.
        logs.write_text(
            "\n".join("I/NiakvioCorpus( 5296): " + x for x in lines) + "\n",
            encoding="utf-8",
        )
        return subprocess.run(
            args + (["--candidate-sha256", CANDIDATE] if candidate else []),
            capture_output=True, text=True, timeout=15, cwd=ROOT,
        )

    # Published PluginManager byte is different by design; only actual
    # source-attested isolated candidate execution can satisfy the join.
    original = check(POSITIVE, candidate=False)
    assert original.returncode != 0
    assert "loaded_provider_digest_mismatch" in original.stderr

    result = check(POSITIVE)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert "complete=true" in result.stdout
    assert "candidate_only=true" in result.stdout
    assert "publication_authority=false" in result.stdout
    assert "verified_hls_media_joins=1" in result.stdout

    for idx, mode in ((1,"wrong-byte"), (2,"wrong-count"), (3,"not-restored")):
        wrong = list(POSITIVE)
        if mode == "wrong-byte":
            wrong[idx] = wrong[idx].replace("matched=true", "matched=false")
        elif mode == "wrong-count":
            wrong[idx] = wrong[idx].replace(" count=1 ", " count=0 ")
        else:
            wrong.pop(idx)
        tested = check(wrong)
        assert tested.returncode != 0, (mode, tested.stdout, tested.stderr)
        assert "complete=true" not in tested.stdout, mode
    # No decoder means no playback despite correct candidate provenance.
    zero = check([
        LOADED, BYTE, RESULT.replace(" count=1 ", " count=0 "), RESTORED
    ])
    assert zero.returncode != 0, (zero.stdout, zero.stderr)
    assert "blocking_stage=native_stream_not_observed" in zero.stdout
    assert "loaded_provider_digest_mismatch" not in zero.stderr
    # Explicitly keep HLS/terminal validation strict for the candidate.
    broken = list(POSITIVE)
    broken[-1] = TRANSPORT.replace("status=200", "status=403")
    tested = check(broken)
    assert tested.returncode != 0
    assert "blocking_stage=terminal_transport_unverified" in tested.stdout
print("NATIVE_CANDIDATE_IDENTITY_JOIN_OK distinct_published_bytes=true source_attested=true decoder_gate_strict=true publication=false")

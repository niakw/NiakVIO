#!/usr/bin/env python3
"""Native rotated fixture diagnostic scope: fail closed without certification."""
from pathlib import Path
import subprocess
R=Path(__file__).resolve().parents[1]
s=(R/"scripts/run_native_catalog_fallback_tv.sh").read_text()
for expected in (
  'node "$NIAKVIO/scripts/native_provider_identity_sidecar.cjs"',
  'node "$NIAKVIO/scripts/gate_native_identity_playback_join.cjs"',
  'node "$NIAKVIO/scripts/gate_native_reader_result.cjs"',
  'node "$NIAKVIO/scripts/analyze_native_corpus_collection.cjs"',
  'export_native_player_live_frames.sh',
  'sanitize_native_plugin_console.py',
  '--fixture "$FIXTURE"',
  '--source-sha "$SOURCE_SHA"',
  'reason=missing_rotated_sidecar',
  'FIELD_NATIVE_PLAYER_VISIBLE_ARTIFACT',
  'FIELD_NATIVE_ADAPTIVE_EVIDENCE',
  'native_decoded_unverified=true publication_authority=false',
  'if [[ "$ANALYSIS_STATUS" -ne 0 || "$READER_STATUS" -ne 0 || "$IDENTITY_JOIN_STATUS" -ne 0 ]]; then exit 2; fi',
  'NIAKVIO_NATIVE_DISABLE_PLAYER_PROBES="$DISABLE_PLAYER_PROBES"',
  'DISABLE_PLAYER_PROBES=0',
  'FIELD_NATIVE_ADAPTIVE_PLAYER_POLICY',
):
    assert expected in s,expected
assert '-wipe-data' not in s and 'publication_authority=true' not in s
# Execute the actual shell policy against synthetic provider files, rather than
# merely checking that a flag exists. Rejects global/mismatched playback.
import os
import tempfile
with tempfile.TemporaryDirectory() as d:
    provider_list=Path(d)/"providers.txt"
    begin="# BEGIN bounded source-pinned adaptive player policy: target ID + exactly one provider."
    end="# END bounded adaptive player policy."
    assert s.count(begin)==1 and s.count(end)==1
    policy=s[s.index(begin):s.index(end)+len(end)]
    assert s.count('python3 "$RESTAGE" tv --fixture')==1
    assert s.count('python3 "$REQUEST_CONTRACT" tv --fixture')==1
    assert s.count('python3 "$PROVIDER_LOADING" tv --manifest')==1
    assert s.count('exit 0')==1
    assert s.index(begin)<s.index('python3 "$REQUEST_CONTRACT"')
    for contents,target,expected_probe,expected_target in (
        ("neko-sama\n","neko-sama",1,"true"),
        ("neko-sama\n","kurage",0,"false"),
        ("neko-sama\n","all",0,"false"),
        ("neko-sama\n","declared-type",0,"false"),
        ("neko-sama\nkurage\n","neko-sama",0,"false"),
        ("neko-sama-old\n","neko-sama",0,"false"),
        ("","neko-sama",0,"false"),
    ):
        provider_list.write_text(contents,encoding="utf-8")
        env=dict(os.environ,NIAKVIO_TARGET_PROVIDER=target)
        command='set -eu\nPROVIDER_FILE="$1"\n'+policy+'\nprintf "POLICY_RESULT probes=%s targeted=%s count=%s\n" "$((1-DISABLE_PLAYER_PROBES))" "$TARGETED" "$ADAPTIVE_PROVIDER_COUNT"'
        got=subprocess.run(["bash","-c",command,"test",str(provider_list)],
            env=env,capture_output=True,text=True,check=True)
        assert f"POLICY_RESULT probes={expected_probe} targeted={expected_target}" in got.stdout,(contents,target,got.stdout,got.stderr)
subprocess.run(["bash","-n",str(R/"scripts/run_native_catalog_fallback_tv.sh")],check=True)

# The latest real Kurage official-TV run demonstrates an adaptive route with
# valid, SHA-pinned Node identity sidecars but *missing* context marker in the
# corresponding fixture log. Exercise the exact production Bash emitter
# extracted from the adaptive runner; this test neither reaches the internet
# nor executes/generated any provider JavaScript.
import json
MARKER_BEGIN = "# The normal suite emits a bounded Node enriched/minimal differential"
MARKER_END = "ANALYSIS_STATUS=0"
assert s.count(MARKER_BEGIN) == 1
marker_start = s.index(MARKER_BEGIN)
marker_end = s.index(MARKER_END, marker_start)
marker_shell = s[marker_start:marker_end]
assert 'emit_native_node_context_marker.py' in marker_shell
assert 'tee -a "$LOG"' in marker_shell
assert s.index('IDENTITY_FILE="$FRONT_DIR/provider-identity.json"') < marker_start
assert marker_end < s.index('node "$NIAKVIO/scripts/gate_native_identity_playback_join.cjs"')
suite = (R / "scripts/run_native_corpus_tv_suite.sh").read_text()
assert 'for visual_log in "$WORKSPACE"/tv-native-corpus-*.log' in suite
assert '[[ -d "$EVIDENCE_ROOT/$visual_fixture" ]]' in suite
assert 'for visual_fixture in "${FIXTURES[@]}"' not in suite

with tempfile.TemporaryDirectory() as d:
    base = Path(d)
    source_sha = "a" * 40
    source = base / "provider-identity.json"
    log = base / "tv-native-corpus-dr-stone-2019-s01e01.log"
    sidecar = {
        "schemaVersion": 1,
        "authority": "current-byte-provider-identity-sidecar",
        "sourceNiakvioSha": source_sha,
        "provider": "kurage",
        "fixture": "dr-stone-2019-s01e01",
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "nodeContextUrlComparison": {
            "status": "not_run", "enrichedCount": None,
            "minimalCount": None, "exactUrlOverlap": None,
            "proofAuthority": False, "publicationAuthority": False,
            "rawAddressRetained": False,
        },
        "private": "https://unit.example/video?token=DO-NOT-LOG",
    }
    source.write_text(json.dumps(sidecar), encoding="utf-8")
    def run_marker(targeted, sha=source_sha):
        log.unlink(missing_ok=True)
        script = "\n".join((
            "set -euo pipefail",
            'NIAKVIO="$1"',
            'LOG="$2"',
            'IDENTITY_FILE="$3"',
            'TARGETED="$4"',
            'SOURCE_SHA="$5"',
            'TARGET_PROVIDER="KURAGE"',
            'FIXTURE="dr-stone-2019-s01e01"',
            marker_shell,
        ))
        return subprocess.run(
            ["bash", "-c", script, "bash", str(R), str(log), str(source),
             targeted, sha],
            capture_output=True, text=True, timeout=15, check=False,
        )
    attempted = run_marker("true")
    assert attempted.returncode == 0, attempted.stderr
    assert log.exists()
    emitted = log.read_text(encoding="utf-8")
    assert ("FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider=kurage "
            "fixture=dr-stone-2019-s01e01 relation=not_run "
            "exact_url_overlap=unavailable") in emitted, emitted
    assert "unit.example" not in emitted and "DO-NOT-LOG" not in emitted

    missing = run_marker("false")
    assert missing.returncode == 0
    assert not log.exists(), missing.stdout

    wrong_sha = run_marker("true", "b"*40)
    assert wrong_sha.returncode == 0
    assert "state=unavailable" in log.read_text()
    assert "relation=not_run" not in log.read_text()

    sidecar["nodeContextUrlComparison"] = {
        "status": "no_exact_overlap", "enrichedCount": 1, "minimalCount": 1,
        "exactUrlOverlap": 0, "proofAuthority": False,
        "publicationAuthority": False, "rawAddressRetained": False,
    }
    source.write_text(json.dumps(sidecar), encoding="utf-8")
    different = run_marker("true")
    assert different.returncode == 0
    assert ("relation=no_exact_overlap exact_url_overlap=0 "
            "origin_path_overlap=unavailable "
            "node_enriched_streams=1 node_minimal_streams=1") in log.read_text()
    assert "DO-NOT-LOG" not in log.read_text()
    # Exact same producer shell preserves a bounded positive path witness,
    # never signed URL bytes or media/content identity authority.
    sidecar["nodeContextUrlComparison"]["originPathOverlap"] = 1
    source.write_text(json.dumps(sidecar), encoding="utf-8")
    measured_path = run_marker("true")
    assert measured_path.returncode == 0
    assert ("relation=no_exact_overlap exact_url_overlap=0 "
            "origin_path_overlap=1 "
            "node_enriched_streams=1 node_minimal_streams=1") in log.read_text()
    assert "DO-NOT-LOG" not in log.read_text()

print("NATIVE_ADAPTIVE_TV_NODE_CONTEXT_OK rotated=true proof_authority=false replayed_sidecar=true no_secret_leak=true")
print("FIELD_NATIVE_ADAPTIVE_TV_EVIDENCE same_fixture=true bounded_player_target=true global_no_player=true identity_join=true reader_gate=true capture=true no_publication=true certified_repairs=0")

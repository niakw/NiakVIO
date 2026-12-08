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
print("FIELD_NATIVE_ADAPTIVE_TV_EVIDENCE same_fixture=true bounded_player_target=true global_no_player=true identity_join=true reader_gate=true capture=true no_publication=true certified_repairs=0")

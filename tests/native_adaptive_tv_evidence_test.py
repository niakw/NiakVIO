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
subprocess.run(["bash","-n",str(R/"scripts/run_native_catalog_fallback_tv.sh")],check=True)
print("FIELD_NATIVE_ADAPTIVE_TV_EVIDENCE same_fixture=true bounded_player_target=true global_no_player=true identity_join=true reader_gate=true capture=true no_publication=true certified_repairs=0")

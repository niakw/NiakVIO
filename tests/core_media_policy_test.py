#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/normalize_core_media_policy.py"
sys.path.insert(0, str(ROOT / "scripts"))

spec = importlib.util.spec_from_file_location("core_media_policy", SCRIPT)
assert spec is not None and spec.loader is not None
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

from normalize_core_fixed_point_contract import assert_contract as assert_fixed_point_contract
from normalize_provider_branding_pipeline import assert_contract as assert_branding_pipeline_contract
from normalize_provider_branding_pipeline import normalize as normalize_branding_pipeline

cfg = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
normalized, changed = module.normalize(cfg)
source_changes = module.normalize_source_files(apply=False)

apply_source = (ROOT / "scripts/apply_provider_overrides.py").read_text(encoding="utf-8")
assert_fixed_point_contract()
fixed_point_source = apply_source
branding_source, branding_changes = normalize_branding_pipeline(fixed_point_source)
assert branding_changes == [], branding_changes
assert_branding_pipeline_contract(branding_source)

# Once main has been normalized this must remain a pure assertion, not a repair.
assert changed == [], changed
assert source_changes == [], source_changes
module.assert_policy(normalized)

for provider_id, row in (normalized.get("provider_patches") or {}).items():
    if not isinstance(row, dict):
        continue
    stream_options = ((row.get("core_options") or {}).get("stream_sanitizer") or {})
    if isinstance(stream_options, dict) and "max_probes" in stream_options:
        assert int(stream_options.get("max_probes") or 0) == 40, (provider_id, stream_options)

source = SCRIPT.read_text(encoding="utf-8")
branding_body = source.split("def _assert_branding_inventory() -> None:", 1)[1].split("\ndef _assert_branding_pipeline_order", 1)[0]
assert "projection_active_provider_rows()" in branding_body
assert 'MANIFEST.read_text' not in branding_body
module._assert_branding_inventory()

row = normalized["provider_patches"]["purstream"]
active_scripts = {str(value) for value in row.get("patch_scripts", [])}
active_options = {str(value) for value in (row.get("patch_script_options") or {})}
assert active_scripts.issubset(module.ALLOWED_SHARED_PURSTREAM_SCRIPTS), active_scripts
assert active_options.issubset(module.ALLOWED_SHARED_PURSTREAM_SCRIPTS), active_options
assert not any("purstream_" in value for value in active_scripts | active_options)

# Retired provider-specific implementations must not creep back into main.
for retired in (
    "scripts/provider_patches/purstream_tv_identity_v3.py",
    "scripts/provider_patches/purstream_tv_identity_impl_v3.py",
    "scripts/provider_patches/purstream_exact_tv_v2.py",
    "scripts/provider_patches/purstream_bridge.py",
    "scripts/migrate_tv_hardening_5_20_39.py",
):
    assert not (ROOT / retired).exists(), retired

playback = normalized["playback_integrity_policy"]
hooks = [str(value) for value in playback.get("global_discovery_hooks", [])]
assert hooks.count(module.GLOBAL_SECURITY_HOOK) == 1, hooks
assert module.GLOBAL_BRANDING_HOOK not in hooks, hooks
assert hooks[-1] == module.GLOBAL_SECURITY_HOOK, hooks

# Prove the Provider/Core separation on the final reconstructed artifact. Provider
# source bytes remain upstream-owned and may still contain patterns reported by the
# provider scanner; the appended common Core must contain none of those findings.
# Synthetic providers intentionally skip committed branding because the branding
# inventory is fail-closed against the published provider IDs in its dedicated contract.
from apply_provider_overrides import apply_overrides
from provider_security_hardening import known_unsafe_findings

unsafe = b'''/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n/* BEGIN NIAKVIO_PROVIDER */\nfunction badHost(u){return u.includes("example.com")};\nglobalThis.console.log("provider debug");\nglobalThis.getStreams=async function(){return []};\n/* END NIAKVIO_PROVIDER */\n'''
output, applied = apply_overrides("synthetic-core-security", unsafe, phase="discovery")
text = output.decode("utf-8")
boundary = "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
assert boundary in text
provider_slice, core_slice = text.split(boundary, 1)
provider_findings = set(known_unsafe_findings(provider_slice))
assert provider_findings == {
    "hostname_substring",
    "provider_console_sensitive_sink",
    "provider_console_unsandboxed",
}, provider_findings
assert known_unsafe_findings(core_slice) == [], known_unsafe_findings(core_slice)
provider_owned_tokens = (
    'function badHost(u){return u.includes("example.com")};',
    'globalThis.console.log("provider debug");',
    'globalThis.getStreams=async function(){return []};',
)
positions = [provider_slice.find(token) for token in provider_owned_tokens]
assert all(position >= 0 for position in positions), positions
assert positions == sorted(positions), positions
assert "NUVIO_GLOBAL_PROVIDER_SECURITY_HOOK_V1" in text
assert "NUVIO_PROVIDER_SECURITY_HARDENING_V1" not in provider_slice
assert "NUVIO_GLOBAL_STREAM_PRESENTATION_V1" in text
assert any(record.get("scope") == "global_playback_integrity" for record in applied), applied

with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as handle:
    handle.write(output)
    artifact = Path(handle.name)
try:
    result = subprocess.run(
        ["node", str(ROOT / "scripts/validate_provider_artifact.cjs"), str(artifact)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        timeout=45,
    )
    assert result.returncode == 0, result.stdout + result.stderr
finally:
    artifact.unlink(missing_ok=True)

# A real published provider proves the ordering contract end-to-end: quality and
# language are extracted from the original upstream stream name first, then the
# local row name/title are replaced by committed provider branding. V17 keeps
# quality in the title and canonicalizes generic French/VFF evidence to canonical fr.
# Use a branded provider without a provider-specific runtime Bloc so this remains
# a deterministic test of the shared presentation -> branding -> sanitizer chain.
raw = b'''/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n/* BEGIN NIAKVIO_PROVIDER */\nglobalThis.getStreams=async function(){return [{url:"https://example.invalid/video.m3u8",name:"1080p VFF",title:"raw upstream title",quality:"1080p"}]};\n/* END NIAKVIO_PROVIDER */\n'''
branded, records = apply_overrides("movieblast", raw, phase="discovery")
branded_text = branded.decode("utf-8")
assert "NUVIO_GLOBAL_STREAM_PRESENTATION_V1" in branded_text
assert "NUVIO_GLOBAL_PROVIDER_BRANDING_V1" in branded_text
assert branded_text.find("NUVIO_GLOBAL_STREAM_PRESENTATION_V1") < branded_text.find("NUVIO_GLOBAL_PROVIDER_BRANDING_V1")
assert any(record.get("scope") == "global_stream_presentation" for record in records), records
assert any(record.get("scope") == "global_provider_branding" for record in records), records
with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as handle:
    handle.write(branded)
    handle.write(
        b'\nvar __nuvioTestPlaylist="#EXTM3U\\n#EXT-X-VERSION:3\\n#EXTINF:120,\\nsegment-1.ts\\n#EXTINF:120,\\nsegment-2.ts\\n#EXT-X-ENDLIST\\n";'
        b'globalThis.fetch=async function(url){return{ok:true,status:200,url:String(url),headers:{get:function(name){return String(name).toLowerCase()==="content-type"?"application/vnd.apple.mpegurl":null}},text:async function(){return __nuvioTestPlaylist}}};'
        b'Promise.resolve(globalThis.getStreams("603","movie")).then(function(rows){var r=rows[0];'
        b'var expected="\xf0\x9f\x92\xa5 MovieBlast - 1080p";'
        b'if(!r||r.name!==expected||r.title!==expected||r.sourceName!=="1080p VFF"||r.sourceTitle!=="raw upstream title"||r.quality!=="1080p"||r.language!=="fr"||r.format!=="HLS")'
        b'{console.error(JSON.stringify(r));process.exit(4)}console.log(JSON.stringify(r))'
        b'}).catch(function(e){console.error(e);process.exit(5)});\n'
    )
    artifact = Path(handle.name)
try:
    result = subprocess.run(["node", str(artifact)], cwd=ROOT, text=True, capture_output=True, check=False, timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
finally:
    artifact.unlink(missing_ok=True)

print("Core media/branding/security policy V17 test passed: provider bytes preserved, Core security isolated, final branding committed")
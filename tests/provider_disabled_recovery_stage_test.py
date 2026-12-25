#!/usr/bin/env python3
from __future__ import annotations
import hashlib, json, subprocess, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
script=ROOT/"scripts/build_disabled_provider_recovery_stage.py"
workflow=(ROOT/".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")
classifier=(ROOT/"scripts/classify_disabled_recovery_disposition.py").read_text(encoding="utf-8")
reactivation=(ROOT/"scripts/reactivate_disabled_from_recovery.py").read_text(encoding="utf-8")
integrity=(ROOT/"scripts/disabled_recovery_integrity_rules.py").read_text(encoding="utf-8")
assert "group: niakvio-brain-disabled-recovery-lab" in workflow
assert "cancel-in-progress: true" in workflow

assert "Resolve validated source-pinned Brain LLM revision" in workflow
assert "scripts/resolve_validated_brain_pin.py" in workflow
assert "source=validated-gitlink" in workflow
assert "repository: niakw/NiakVIO-Brain-LLM" in workflow
assert "--allow-disabled-explicit" in workflow
assert "Synthesize disabled-provider guidance through Brain LLM" in workflow
assert "Build disabled recovery live evidence" in workflow
assert "scripts/build_disabled_recovery_live_context.py" in workflow
assert "--live-evidence brain-disabled-recovery/brain-llm/live-context.json" in workflow
assert "reason=fixture_selection_incomplete" in workflow
assert "Prepare disabled recovery Brain census view" in workflow
assert "scripts/prepare_disabled_recovery_brain_root.py" in workflow
reconstruction_step=workflow.split("Build clean Brain reconstruction stage",1)[1].split("      - name:",1)[0]
assert "--disabled-recovery-stage staging-disabled-recovery" in reconstruction_step
assert '--niakvio-root "$BRAIN_ROOT"' in workflow
assert "BRAIN_ROOT: ${{ steps.brain_census.outputs.path }}" in workflow
assert "Snapshot Nuvio client compatibility once before any residential exit" in workflow
assert "check_nuvio_client_upstreams.py --no-fail --paths-only" in workflow
assert "NIAKVIO_NUVIO_CLIENT_STATUS_CACHE=$cache" in workflow
assert "cp provider-overrides.json \"$production_backup/provider-overrides.json\"" in workflow
assert "trap restore_production_state EXIT" in workflow
assert workflow.index("Snapshot Nuvio client compatibility once before any residential exit") < workflow.index("Connect optional residential transport")
assert "NIAKVIO_BRAIN_LLM_GUIDANCE=$GITHUB_WORKSPACE/brain-disabled-recovery/brain-llm/guidance.json" in workflow
assert "disabled recovery Brain routing did not select exactly one target" in workflow
route_invocation=workflow.split("python brain-llm/scripts/route_batch_from_checkout.py",1)[1].split("python - <<'PY'",1)[0]
assert '--niakvio-root "$BRAIN_ROOT"' in route_invocation
assert "--niakvio-root ." not in route_invocation
assert "classify_disabled_recovery_disposition.py" in workflow
assert "Brain LLM abstained despite deterministic runtime error" in classifier
assert "currentDisabledHealthHealthy" in classifier
assert "identity_inconclusive_replay" in classifier
assert "transport_inconclusive_replay" in classifier
assert "NIAKVIO_DISABLED_RECOVERY_RESIDENTIAL" in workflow
observe_marker="      - name: Observe disabled bytes without production authority"
assert observe_marker in workflow
observe_block = workflow.split(observe_marker, 1)[1].split("      - name:", 1)[0]
assert "TMDB_API_KEY: ${{ secrets.TMDB_API_KEY }}" in observe_block
assert "TMDB_ACCESS_TOKEN: ${{ secrets.TMDB_ACCESS_TOKEN }}" in observe_block
assert "tailscale/github-action@064b10558093f38325e838ddea35486bdc6b1d5c" in workflow
assert "id-token: write" in workflow
assert "server_pid=$!" in workflow
assert "seq 1 300" in workflow
assert 'reason=process_exited' in workflow
assert "Clear residential exit before Brain model bootstrap" in workflow
assert "sudo tailscale set --exit-node=" in workflow
assert "Restore residential exit for provider recovery replay" in workflow
assert "FIELD_DISABLED_RECOVERY_RESIDENTIAL_RESTORED active=true" in workflow
attest_block = workflow.split("      - name: Attest optional residential exit egress", 1)[1].split("      - name:", 1)[0]
assert "continue-on-error: true" in attest_block
assert "fail_open baseline-missing" in attest_block
assert "fail_open egress-unverified" in attest_block
assert "reason=$1" in attest_block
assert "fail_open()" in attest_block
assert "exit 0" in attest_block
assert "exit 1" not in attest_block
assert "--ephemeral-overrides" in workflow
assert 'next_action="exact_playback_identity_replay"' in classifier
assert 'next_action="bounded_learning_repair"' in classifier
assert 'next_action="identity_inconclusive_replay"' in classifier
assert 'next_action="transport_inconclusive_replay"' in classifier
assert "guidanceSuppressedByTransport" in classifier
assert "guidanceSuppressedByPayloadConflict" in classifier
assert "crossFixtureDuplicateDuration" in classifier
assert "guidanceSuppressedByBaselineMismatch" in classifier
assert "baselineCandidateMismatch" in classifier
assert "TRANSPORT_INCONCLUSIVE_STATUSES" in classifier
assert "TRANSPORT_INCONCLUSIVE_FAILURES" in classifier
assert "steps.brain_guidance.outputs.has_guidance == 'true'" in workflow
assert 'd.get("repairRequired") is True' in workflow
assert '== "bounded_learning_repair"' in workflow
assert "FIELD_DISABLED_RECOVERY_LEARNING_GATE" in workflow
assert "--candidate-sha" in workflow
assert '"staging-disabled-recovery-reconstruction/candidates.json"' in workflow
assert "missing or ambiguous learning candidate" in workflow
assert "invalid learning candidate sha" in workflow
assert "Verify repaired candidate proof on exact candidate bytes" in workflow
assert "scripts/verify_disabled_recovery_candidate_proof.py" in workflow
assert "--disabled-stage staging-disabled-recovery" in workflow
assert "brain-disabled-recovery/candidate-proof.json" in workflow
assert 'next_action="candidate_baseline_replay"' in classifier
assert 'next_action="cross_fixture_payload_conflict"' in classifier
assert "duplicate playable payload duration across fixtures" in reactivation
assert "publicationAuthority" in classifier and "directMutationAuthority" in classifier
assert "id-token: write" in workflow
assert 'row.get("canonical_id")' in integrity
assert "--ephemeral-overrides-output staging-disabled-recovery-reconstruction/provider-overrides.ephemeral.json" in workflow
assert "--overrides staging-disabled-recovery-reconstruction/provider-overrides.ephemeral.json" in workflow
assert "--config staging-disabled-recovery-reconstruction/provider-overrides.ephemeral.json" in workflow
queue=json.loads((ROOT/"automation/provider-disabled-recovery-queue.json").read_text(encoding="utf-8"))
assert queue.get("proofAuthority") is False
assert queue.get("executionAuthority") is False
assert queue.get("publicationAuthority") is False
assert int(queue.get("eligibleCount") or 0)==len(queue.get("providers") or [])
with tempfile.TemporaryDirectory() as tmp:
    stage=Path(tmp)/"recovery"
    subprocess.run([sys.executable,str(script),"--stage",str(stage),"--max-providers","2"],cwd=ROOT,check=True)
    registry=json.loads((stage/"candidates.json").read_text(encoding="utf-8"))
    assert registry["candidate_count"]==2
    assert registry["productionExecutionAllowed"] is False
    assert registry["publicationAllowed"] is False
    assert registry["proofAuthority"] is False
    for row in registry["candidates"]:
        assert row["disabled_recovery_exact_bytes"] is True
        assert row["repair_allowed"] is True
        assert row["production_execution_allowed"] is False
        assert row["publication_allowed"] is False
        assert (stage/row["local_path"]).is_file()
    live_script=ROOT/"scripts/build_disabled_recovery_live_context.py"
    health_path=Path(tmp)/"health.json"
    live_path=Path(tmp)/"live-context.json"
    health_payload={"results":[{
        "canonical_id":"4khdhub","status":"no_streams",
        "candidate_profile":{"required_fixture_categories":["movie","tv"]},
        "evidence":{"streams_playable":0,"identity_contradiction_count":0},
        "tests":[
            {"fixture":{"label":"Interstellar","tmdbId":"157336","mediaType":"movie","category":"movie","expectedDurationMinutes":169},
             "streams_returned":0,"streams_playable":0,"status":"no_streams","streams_probed":0,"network_observations":[]},
            {"fixture":{"label":"Breaking Bad S01E01","tmdbId":"1396","mediaType":"tv","category":"tv","season":1,"episode":1,"expectedDurationMinutes":58},
             "streams_returned":0,"streams_playable":0,"status":"no_streams","streams_probed":0,"network_observations":[]},
        ],
    }]}
    health_path.write_text(json.dumps(health_payload),encoding="utf-8")
    subprocess.run([sys.executable,str(live_script),"--provider","4khdhub","--stage",str(stage),
                    "--health",str(health_path),"--output",str(live_path)],cwd=ROOT,check=True)
    live=json.loads(live_path.read_text(encoding="utf-8"))
    assert live["provider"]=="4khdhub" and len(live["sourceSha"])==40,live
    assert live["fixture_selection_complete"] is True,live
    assert live["publicationAuthority"] is False and live["proofAuthority"] is False and live["mutationAuthority"] is False,live
    assert live["expected_fixture_count"]==2,live
    assert "http://" not in live_path.read_text(encoding="utf-8").lower()
    assert "https://" not in live_path.read_text(encoding="utf-8").lower()
    health_payload["results"][0]["tests"]=health_payload["results"][0]["tests"][:1]
    health_path.write_text(json.dumps(health_payload),encoding="utf-8")
    subprocess.run([sys.executable,str(live_script),"--provider","4khdhub","--stage",str(stage),
                    "--health",str(health_path),"--output",str(live_path)],cwd=ROOT,check=True)
    assert json.loads(live_path.read_text(encoding="utf-8"))["fixture_selection_complete"] is False
    brain_script=ROOT/"scripts/prepare_disabled_recovery_brain_root.py"
    live=json.loads(live_path.read_text(encoding="utf-8"))
    live["fixture_selection_complete"]=True
    live["fixture_evidence"]=[{"fixture":"Interstellar","category":"movie","status":"no_streams","streamsPlayable":0,"streamsReturned":0}]
    live["network_evidence"]=[{"fixture":"Interstellar","stage":"player","status":200,"functions":["resolve"],"http_observation":{}}]
    live["sourceSha"]=subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=ROOT).strip()
    live_path.write_text(json.dumps(live),encoding="utf-8")
    shadow=Path(tmp)/"brain-root"
    census_before=(ROOT/"automation/provider-census-status.json").read_bytes()
    subprocess.run([sys.executable,str(brain_script),"--root",str(ROOT),"--provider","4khdhub",
                    "--live-evidence",str(live_path),"--health",str(health_path),"--output-root",str(shadow)],cwd=ROOT,check=True)
    assert (ROOT/"automation/provider-census-status.json").read_bytes()==census_before
    shadow_census=json.loads((shadow/"automation/provider-census-status.json").read_text(encoding="utf-8"))
    target=next(row for row in shadow_census["providers"] if row.get("provider")=="4khdhub")
    assert target["status"]=="CURRENT FAILURE",target
    assert target["failureClass"]=="chain_terminal_gap",target
    assert target["brainCheckRequired"] is True,target
    assert subprocess.check_output(["git","rev-parse","HEAD"],text=True,cwd=shadow).strip()==live["sourceSha"]
    assert (shadow/"automation/provider-census-status.json").is_file()
    assert (shadow/"providers").is_symlink()
    healthy_health=json.loads(health_path.read_text(encoding="utf-8"))
    healthy_health["results"][0]["status"]="healthy"
    healthy_health["results"][0]["evidence"]["streams_playable"]=1
    healthy_health["results"][0]["evidence"]["identity_verified_streams"]=0
    healthy_health_path=Path(tmp)/"health-identity-gap.json"
    healthy_health_path.write_text(json.dumps(healthy_health),encoding="utf-8")
    shadow_identity=Path(tmp)/"brain-root-identity"
    subprocess.run([sys.executable,str(brain_script),"--root",str(ROOT),"--provider","4khdhub",
                    "--live-evidence",str(live_path),"--health",str(healthy_health_path),"--output-root",str(shadow_identity)],cwd=ROOT,check=True)
    identity_census=json.loads((shadow_identity/"automation/provider-census-status.json").read_text(encoding="utf-8"))
    identity_target=next(row for row in identity_census["providers"] if row.get("provider")=="4khdhub")
    assert identity_target["status"]=="CURRENT FAILURE",identity_target
    assert identity_target["failureClass"]=="content_identity_gap",identity_target
    assert identity_target["brainCheckRequired"] is True,identity_target
with tempfile.TemporaryDirectory() as tmp:
    # Step 17 must rebuild archived providers that are absent from every
    # upstream manifest and the active catalogue, using the observation stage
    # as static knowledge only (never as an executable legacy seed).
    cases = {
        "kehflix": {
            "name": "Kehflix",
            "supportedTypes": ["movie", "tv", "anime"],
            "canonicalSupportedTypes": ["movie", "tv", "anime"],
            "recoveryScopes": ["france", "global"],
            "disabledFamily": "current-architecture-nonfunctional",
            "disabledReason": "auto_off_current_architecture_nonfunctional",
        },
        "chillflix": {
            "name": "Chillflix",
            "supportedTypes": ["movie", "tv"],
            "canonicalSupportedTypes": ["movie", "tv"],
            "recoveryScopes": ["global"],
            "disabledFamily": "current-architecture-nonfunctional",
            "disabledReason": "auto_off_current_architecture_nonfunctional",
        },
    }
    for provider, expected_metadata in cases.items():
        recovery = Path(tmp) / f"recovery-{provider}"
        subprocess.run(
            [sys.executable, str(script), "--stage", str(recovery), "--provider", provider],
            cwd=ROOT, check=True,
        )
        observation = json.loads((recovery / "candidates.json").read_text(encoding="utf-8"))
        observation_row = observation["candidates"][0]
        reconstructed = Path(tmp) / f"reconstructed-{provider}"
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "discover_candidates.py"),
             "--stage", str(reconstructed), "--clean-reconstruction", "--local-catalog-only",
             "--provider", provider, "--disabled-recovery-stage", str(recovery)],
            cwd=ROOT, text=True, capture_output=True, timeout=120,
        )
        assert result.returncode == 0, result.stdout[-1500:] + "\n" + result.stderr[-1500:]
        stage = json.loads((reconstructed / "candidates.json").read_text(encoding="utf-8"))
        assert stage["candidate_count"] == 1, stage
        row = stage["candidates"][0]
        assert row["key"] == f"disabled-recovery:{provider}"
        assert row["canonical_id"] == provider
        assert row["source"] == "disabled-recovery"
        assert row["candidate_code_origin"] == "new-niakvio-clean-seed"
        assert row["catalogue_disabled"] is True
        assert row["repair_allowed"] is False
        assert row["publication_allowed"] is False
        assert row["upstream_code_executed"] is False
        assert row["baseline_origin"] == "disabled_recovery_stage_static_learning"
        assert row["metadata"]["id"] == provider
        assert row["metadata"]["enabled"] is False
        assert row["metadata"]["disabledRecovery"] is True
        for key, value in expected_metadata.items():
            assert row["metadata"].get(key) == value, (provider, key, row["metadata"].get(key))
        assert row["disabled_recovery_source_sha256"] == observation_row["sha256"]
        candidate_data = (reconstructed / row["local_path"]).read_bytes()
        observation_data = (recovery / observation_row["local_path"]).read_bytes()
        assert candidate_data != observation_data, "disabled observation bytes were reused as executable seed"
        assert hashlib.sha256(candidate_data).hexdigest() == row["sha256"]
        assert row["sha256"] != observation_row["sha256"]
        assert b"NIAKVIO_PROVIDER_BASE_OWNED_V3" in candidate_data
        assert f"/* NIAKVIO_PROVIDER_ID:{provider} */".encode() in candidate_data
        assert f"PROVIDER.{provider.upper()}.CONFIG.V1".encode() in candidate_data

print("Disabled provider recovery stage is exact-byte, isolated and non-publishing")

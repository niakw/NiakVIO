#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"brain_llm_guidance.py"
spec=importlib.util.spec_from_file_location("brain_llm_guidance",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

rows=[
    {
        "ok":True,
        "provider":"mallumv",
        "failure_class":"chain_terminal_gap",
        "proposal":{
            "provider_id":"mallumv",
            "strategy":"terminal_media_extractor_with_playback_validation",
            "confidence":0.93,
            "target_layer":"provider",
            "abstain":False,
            "diagnosis":"PRIVATE TEXT MUST NOT PERSIST",
            "mutations":[{"content":"SECRET MUTATION MUST NOT PERSIST"}],
            "evidence":["PRIVATE EVIDENCE MUST NOT PERSIST"],
            "tests":["PRIVATE TEST MUST NOT PERSIST"],
        },
    },
    {
        "ok":True,
        "provider":"allwish",
        "failure_class":"transport_environment_gap",
        "proposal":{
            "provider_id":"allwish",
            "strategy":"compare_browser_native_residential_profiles_without_provider_mutation",
            "confidence":0.99,
            "target_layer":"harness",
            "abstain":False,
        },
    },
    {
        "ok":True,
        "provider":"4khdhub",
        "failure_class":"route_proven_gap",
        "proposal":{
            "provider_id":"4khdhub",
            "strategy":"search_detail_player_terminal_traversal",
            "confidence":0.62,
            "target_layer":"provider",
            "abstain":False,
        },
    },
    {
        "ok":True,
        "provider":"animevostfr",
        "failure_class":"candidate_replay_gap",
        "proposal":{
            "provider_id":"animevostfr",
            "strategy":"same_provider_candidate_program_replay",
            "confidence":0.94,
            "target_layer":"provider",
            "abstain":True,
        },
    },
]
report=mod.sanitize(
    rows,
    source_sha="a"*40,
    brain_llm_sha="b"*40,
    min_confidence=0.80,
)
assert report["publicationAuthority"] is False,report
assert report["directMutationAuthority"] is False,report
assert report["proofAuthority"] is False,report
assert report["rawMutationContentRetained"] is False,report
assert report["schemaVersion"]==2,report
assert report["providerCount"]==1,report
assert len(report["rows"])==1,report
row=report["rows"][0]
assert row["providerId"]=="mallumv",row
assert row["profile"]=="chain_terminal_extractor_v1",row
assert row["experiment"]["terminalOnly"] is True,row
assert row["experiment"]["responseSalvage"] is True,row
assert row["experiment"]["routePolicy"]=="owned_plus_peer",row
assert len(row["experimentFingerprint"])==64,row
assert set(row)=={"providerId","failureClass","targetLayer","strategy","profile","confidence","priorOnly","experiment","experimentFingerprint"},row
encoded=json.dumps(report,sort_keys=True)
for forbidden in ("PRIVATE TEXT","SECRET MUTATION","PRIVATE EVIDENCE","PRIVATE TEST"):
    assert forbidden not in encoded,encoded

# The public mapping vocabulary must be bounded and executable by NiakVIO.
assert set(mod.STRATEGY_TO_PROFILE.values())=={
    "provider_origin_failover_v1",
    "proven_route_terminal_traversal_v1",
    "chain_terminal_extractor_v1",
    "retained_candidate_replay_v1",
    "player_media_extractor_v1",
    "search_contract_inference_v1",
    "identity_alias_search_traversal_v1",
}

# The pinned Qwen advisor exposes this source-owned identity strategy and
# the production Brain has the matching installed executor. The guidance bridge
# must neither discard it nor silently replace its contract with generic knobs.
identity_report=mod.sanitize(
    [{
        "ok":True,
        "provider":"shuttletv",
        "failure_class":"content_identity_gap",
        "proposal":{
            "provider_id":"shuttletv",
            "strategy":"bind-catalogue-result-to-requested-identity",
            "confidence":0.95,
            "target_layer":"provider",
            "abstain":False,
        },
    }],
    source_sha="a"*40,
    brain_llm_sha="b"*40,
    min_confidence=0.80,
)
assert identity_report["providerCount"] == 1, identity_report
identity_row=identity_report["rows"][0]
assert identity_row["profile"] == "identity_alias_search_traversal_v1", identity_row
assert identity_row["failureClass"] == "content-identity-gap", identity_row
assert identity_row["experiment"]["routePolicy"] == "owned_plus_peer_generic", identity_row
assert identity_row["experiment"]["recipePolicy"] == "current_plus_provider_peer", identity_row
assert identity_row["experiment"]["roleOrder"] == ["search","detail","api","episode","player","source","other"], identity_row
assert identity_row["experiment"]["aliasSearch"] is True, identity_row
assert identity_row["experiment"]["responseSalvage"] is True, identity_row
assert identity_row["experiment"]["documentRequestMining"] is True, identity_row
assert identity_row["experiment"]["maxDepth"] == 5, identity_row
assert identity_row["experiment"]["maxPages"] == 28, identity_row
assert identity_row["experiment"]["maxEmbeds"] == 18, identity_row
assert identity_row["experiment"]["maxRecipePasses"] == 5, identity_row
assert identity_row["experimentFingerprint"] == mod.fingerprint(identity_row["experiment"]), identity_row
assert identity_report["publicationAuthority"] is False
assert identity_report["directMutationAuthority"] is False
assert identity_report["proofAuthority"] is False

# None of the new vocabulary relaxes provider binding, abstention, confidence
# or target layer; identity claims remain sandbox-only until native proof.
base_identity={
    "ok":True, "provider":"shuttletv", "failure_class":"content_identity_gap",
    "proposal":{
        "provider_id":"shuttletv",
        "strategy":"bind-catalogue-result-to-requested-identity",
        "confidence":0.95,
        "target_layer":"provider",
        "abstain":False,
    },
}
for variation in (
    {"provider_id":"other"},
    {"abstain":True},
    {"confidence":0.79},
    {"target_layer":"harness"},
):
    bad={**base_identity,"proposal":{**base_identity["proposal"],**variation}}
    denied=mod.sanitize([bad],source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=0.8)
    assert denied["rows"] == [], (variation,denied)

# variant-coverage advisor mapping contract
variant_report=mod.sanitize(
    [{
        "ok":True,
        "provider":"coflix",
        "failure_class":"variant_coverage_gap",
        "proposal":{
            "provider_id":"coflix",
            "strategy":"enumerate_stream_variants_before_global_cap",
            "confidence":0.99,
            "target_layer":"provider",
            "experiment":{"max_embeds":32,"max_pages":24,"response_salvage":True},
            "abstain":False,
        },
    }],
    source_sha="a"*40,
    brain_llm_sha="b"*40,
    min_confidence=0.80,
)
assert variant_report["providerCount"]==1,variant_report
variant_row=variant_report["rows"][0]
assert variant_row["providerId"]=="coflix",variant_row
assert variant_row["failureClass"]=="variant-coverage-gap",variant_row
assert variant_row["strategy"]=="enumerate-stream-variants-before-global-cap",variant_row
assert variant_row["profile"]=="player_media_extractor_v1",variant_row

# A hallucinated non-finite score must never be treated as confidence=1.0.
for invalid in (float("nan"), float("inf"), float("-inf"), True):
    contaminated={**rows[0], "proposal":{**rows[0]["proposal"], "confidence":invalid}}
    rejected=mod.sanitize([contaminated],source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=.8)
    assert rejected["rows"]==[],(invalid,rejected)
for invalid_floor in (float("nan"),float("inf"),float("-inf"),True):
    try:
        mod.sanitize(rows,source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=invalid_floor)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid minimum accepted")
# Strict experiment scalar contract: malformed model data must not be coerced.
from brain_llm_experiment import from_proposal, validate_public, fingerprint, validated_public_or_empty

for invalid in ("false", 0, 1, None, [], {}):
    try:
        from_proposal({"terminal_only": invalid}, strategy="")
    except ValueError:
        pass
    else:
        raise AssertionError(("invalid boolean accepted", invalid))

for invalid in (True, 3.5, "4", float("inf"), float("nan"), [], {}):
    try:
        from_proposal({"max_depth": invalid}, strategy="")
    except ValueError:
        pass
    else:
        raise AssertionError(("invalid budget accepted", invalid))

valid = from_proposal({"terminal_only": False, "max_depth": 4}, strategy="")
assert valid["terminalOnly"] is False
assert validate_public(valid, fingerprint(valid))[0] == valid
assert validated_public_or_empty({**valid, "roleOrder": [{}]}, "a"*64) == {}
assert validated_public_or_empty(valid, "a"*64) == {}

# The pinned Qwen advisor schema requires abstain:false, not a missing or
# string-coerced false flag.
for invalid_abstain in (None, "false", 0, 1, [], {}, True):
    bad={**rows[0], "proposal": {**rows[0]["proposal"], "abstain": invalid_abstain}}
    result=mod.sanitize([bad],source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=.8)
    assert result["rows"]==[],(invalid_abstain,result)
missing_abstain={**rows[0]["proposal"]}
del missing_abstain["abstain"]
result=mod.sanitize([{**rows[0], "proposal": missing_abstain}],source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=.8)
assert result["rows"]==[],result

# Strategies without a specialized DEFAULTS entry still have bounded base
# budgets; missing keys are not the same as explicit nulls.
unprofiled=from_proposal({},strategy="enumerate-stream-variants-before-global-cap")
assert (unprofiled["maxDepth"],unprofiled["maxPages"],unprofiled["maxEmbeds"],unprofiled["maxRecipePasses"]) == (4,18,20,4), unprofiled
partial=from_proposal({"max_embeds":32,"max_pages":24,"response_salvage":True},strategy="enumerate-stream-variants-before-global-cap")
assert (partial["maxDepth"],partial["maxPages"],partial["maxEmbeds"],partial["maxRecipePasses"]) == (4,24,32,4),partial

# Missing experiment is legitimate; explicit malformed values are not.
assert from_proposal(None, strategy="") == from_proposal({}, strategy="")
assert from_proposal({"role_order": ["PLAYER", "player", "api"]}, strategy="")["roleOrder"] == ["player", "api"]
for invalid_proposal in ("text", [], 4, True):
    try:
        from_proposal(invalid_proposal, strategy="")
    except ValueError:
        pass
    else:
        raise AssertionError(("non-object experiment accepted", invalid_proposal))
for field, invalid in [
    ("terminal_only", "false"), ("max_depth", None),
    ("route_policy", None), ("route_policy", False), ("route_policy", ""),
    ("recipe_policy", None), ("recipe_policy", 0), ("role_order", ""),
    ("role_order", []), ("role_order", [None]), ("role_order", [{}]),
    ("role_order", "api"), ("max_pages", "24"), ("unrecognized", 1),
]:
    try:
        from_proposal({field: invalid}, strategy="search-detail-player-terminal-traversal")
    except ValueError:
        pass
    else:
        raise AssertionError(("malformed experiment accepted", field, invalid))
try:
    from_proposal({1: "other"}, strategy="")
except ValueError:
    pass
else:
    raise AssertionError("non-string experiment key accepted")

# One malformed row must neither crash the cohort nor hide a later valid row
# (including a healthy second proposal for the same provider/profile).
for malformed in [
    {"max_depth": None}, {"max_depth": float("inf")},
    {"terminal_only": "false"}, {"route_policy": ""},
    {"role_order": [{}]}, {"role_order": []},
]:
    bad = {**rows[0], "proposal": {**rows[0]["proposal"], "experiment": malformed}}
    recovered = mod.sanitize([bad, None, rows[0]], source_sha="a"*40, brain_llm_sha="b"*40, min_confidence=.8)
    assert recovered["providerCount"] == 1 and len(recovered["rows"]) == 1, (malformed, recovered)
    assert recovered["rows"][0]["experimentFingerprint"] == row["experimentFingerprint"], recovered
for malformed in [None, "text", 7, []]:
    bad = {**rows[0], "proposal": {**rows[0]["proposal"], "experiment": malformed}}
    recovered = mod.sanitize([bad, rows[0]], source_sha="a"*40, brain_llm_sha="b"*40, min_confidence=.8)
    assert len(recovered["rows"]) == 1, (malformed, recovered)

# Rejection codes explain zero model guidance without exposing the model's
# diagnosis, private context, prompt or malformed response payload.
assert mod.rejection_reason(None, .8) == "upstream_model_error"
assert mod.rejection_reason({"ok": False}, .8) == "upstream_model_error"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"provider_id":"other"}}, .8) == "provider_binding_rejected"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"strategy":"unregistered-proposal"}}, .8) == "unmapped_strategy"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"target_layer":"harness"}}, .8) == "non_provider_layer"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"confidence":0.2}}, .8) == "low_confidence"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"abstain":True}}, .8) == "abstained_or_missing_boolean"
assert mod.rejection_reason({**base_identity,"proposal":{**base_identity["proposal"],"experiment":{"max_depth":None}}}, .8) == "invalid_experiment"
# Real 67movies Learning entered Qwen at causal layer=unknown. The
# rejection's first reason must be that layer/abstention, not a misleading
# unmapped strategy name. No executable provider output is ever admitted.
for unsafe,expected in (
    ({"strategy":"nonexistent-profile","target_layer":"unknown"}, "non_provider_layer"),
    ({"strategy":"nonexistent-profile","abstain":True}, "abstained_or_missing_boolean"),
    ({"strategy":"nonexistent-profile","confidence":0.2}, "low_confidence"),
):
    combined={**base_identity,"proposal":{**base_identity["proposal"],**unsafe}}
    assert mod.rejection_reason(combined,.8)==expected, (unsafe, expected)
    assert mod.sanitize([combined],source_sha="a"*40,brain_llm_sha="b"*40,min_confidence=.8)["rows"]==[], combined
assert mod.rejection_reason(base_identity, .8) == "eligible_or_duplicate"
assert "FIELD_BRAIN_LLM_GUIDANCE_FILTER" in SCRIPT.read_text(encoding="utf-8")
assert "private_content_retained=false" in SCRIPT.read_text(encoding="utf-8")

print("Brain LLM guidance contract passed")


workflow=(ROOT/".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
assert "repository: niakw/NiakVIO-Brain-LLM" in workflow
assert "id: brain_llm_pin" in workflow
assert "cache_policy=stale-guidance-ignored" in workflow
assert "source=validated-gitlink freshness=source-pinned" in workflow
assert "scripts/resolve_validated_brain_pin.py" in workflow
assert "automation/brain-pinned-source.json" in workflow
assert "refs/heads/main:refs/remotes/origin/main" not in workflow
assert "ref: ${{ steps.brain_llm_pin.outputs.sha }}" in workflow
assert '--brain-llm-sha "${{ steps.brain_llm_pin.outputs.sha }}"' in workflow
assert "repository: niakw/niakvio-private" in workflow
assert "NIAKVIO_PRIVATE_READ_TOKEN" in workflow
assert "raw/chatgpt-project" in workflow
assert "g-p-" not in workflow
assert "Expected at most one private ChatGPT project directory" in workflow
assert "persist-credentials: false" in workflow
assert "NIAKVIO_BRAIN_LLM_GUIDANCE=" in workflow
assert "brain_llm_guidance.py" in workflow
assert "brain_llm_experiment.py" in workflow
assert "Qwen/Qwen2.5-Coder-3B-Instruct-GGUF:Q4_K_M" in workflow
assert "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF:Q4_K_M" in workflow
assert "model_ctx=8192" in workflow
assert "model_ctx=16384" in workflow
assert "model_parallel=2" in workflow
assert "model_parallel=1" in workflow
assert '--workers "$model_workers"' in workflow
assert "model_workers=2" in workflow
assert "--advisor-only" in workflow
assert "--max-hypotheses 1" in workflow
assert '--max-tokens "$max_tokens"' in workflow
assert "max_tokens=160" in workflow
# Targeted Fast-Handoff deliberately uses 160 tokens with bounded retry logic;
# the removed 256-token tier must not silently return as a third budget shape.
assert "max_tokens=256" not in workflow
assert "cache_policy=stale-guidance-ignored" in workflow
assert '--timeout-seconds "$model_timeout"' in workflow
assert 'model_name="qwen2.5-coder-7b"' in workflow
assert 'model_name="qwen2.5-coder-3b"' in workflow
assert "max_tokens=512" in workflow
assert "model_timeout=240" in workflow
assert "model_workers=1" in workflow
assert "--model qwen2.5-coder-7b" in workflow
assert "qwen25-coder-7b-q4-km-v1" in workflow
# Ephemeral private documents may feed the model but must never be uploaded.
upload_tail=workflow[workflow.find("Upload sanitized learning and proposal state"):]
assert "private-documents.jsonl" not in upload_tail
assert "brain-llm-private" not in upload_tail

assert '--brain-llm-sha "${{ steps.brain_llm_pin.outputs.sha }}"' in workflow
assert workflow.count('--brain-llm-sha "${{ steps.brain_llm_pin.outputs.sha }}"') >= 2
assert "stale-guidance-ignored" in workflow

assert 'FIELD_BRAIN_LLM_TARGETED_BUDGET' in workflow
assert 'model_timeout=45' in workflow
targeted_budget = workflow[workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'):workflow.index("          fi", workflow.index('elif [ "${FAST_HANDOFF:-false}" = "true" ] && [ -n "${FAST_MISSING_PROVIDERS:-}" ]; then'))]
assert 'model_workers=2' in targeted_budget
# Targeted first-pass Qwen JSON needs ~225 tokens in real Learning runs.
# Retain 160 for unrelated throughput; avoid a guaranteed 160->320 retry.
assert 'model_timeout=105' in targeted_budget
assert 'max_tokens=320' in targeted_budget
assert 'max_tokens=160' not in targeted_budget
assert 'max_tokens=256' not in targeted_budget

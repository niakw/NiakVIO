#!/usr/bin/env python3
"""Proof that Fast->Learning never substitutes stale or unproven child bytes."""
from __future__ import annotations
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from restore_fast_player_frontier import restore_exact_fast_player_parent
from brain_causal_followup import sanitize_followup_metadata
from run_brain_learning_queue import fast_exact_child_successor_blocked

with TemporaryDirectory() as td:
    stage=Path(td)/"stage"
    (stage/"providers").mkdir(parents=True)
    source=stage/"providers"/"example.js"
    source.write_text("// published safe provider\n",encoding="utf-8")
    parent_sha=hashlib.sha256(source.read_bytes()).hexdigest()
    generated_bytes=b"// deterministic generated player prerequisite\n"
    child_sha=hashlib.sha256(generated_bytes).hexdigest()
    registry_path=stage/"candidates.json"
    baseline={"candidates":[{"canonical_id":"example",
                 "metadata":{"baseUrl":"https://example.test"},
                 "key":"published:example",
                 "sha256":parent_sha,"local_path":"providers/example.js"}]}
    registry_path.write_text(json.dumps(baseline),encoding="utf-8")
    safe=dict(owner="LEARN",status="pending",sourceLane="FAST_REPAIR",reason="brain-strategy-exhausted",
              publicationAllowed=False,preferredProfile="external_player_script_request_bootstrap_v1",
              preferredFailureClass="media_extraction_gap",
              preferredReason="player_html_has_unfetched_same_origin_script_resources",
              preferredSourceProfile="adaptive_runtime_recovery",
              sourceProviderArtifactSha256=parent_sha,preferredSourceParentSha256=parent_sha,
              preferredSourceChildSha256=child_sha,preferredSourceChildRound=1,
              preferredSourceFailureClass="chain_terminal_gap",
              preferredSourceExperimentVariant=0,preferredSourceExperimentGeneration=1,
              preferredSourceTargetCategories=[], preferredSourceNegativeMemoryMatches=2,
              sourceCensusSha="f"*40,sourceCensusRunId="48306329055",lastRepairRunId="48306329055")
    calls=[]
    def creator(root, candidate, profile, round_number):
        calls.append((profile,round_number,candidate["sha256"]))
        target=root/"providers"/"runtime-repairs"/"example-child.js"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(generated_bytes)
        return ({**candidate,"sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                 "local_path":str(target.relative_to(root)),"runtime_repair":{
                     "profile":profile,"round":round_number,"parent_sha256":candidate["sha256"]}},None)
    restored=restore_exact_fast_player_parent(stage,registry_path,"example",safe,creator=creator)
    assert restored["status"]=="restored_sandbox_only",restored
    assert restored["proofAuthority"] is False and restored["publicationAuthority"] is False
    assert restored["requiresBaselineRetest"] is True
    assert calls==[("adaptive_runtime_recovery",1,parent_sha)]

    assert source.read_bytes()==b"// published safe provider\n"
    child=json.loads(registry_path.read_text())["candidates"][0]
    assert child["sha256"]==child_sha and child["key"]=="published:example"
    assert child["learning_exact_fast_parent"]["publicationAuthority"] is False
    assert "brain_exploration_parent" not in child, "Do not invent retested exploration authority"
    # A source-observed recipe is preserved as an exact safe template and used
    # to reconstruct the byte-identical child; it is NOT playback authority.
    from fast_child_observation_context import safe_observation_recipes
    source_template = {
        "route":"/search?q={query}", "role":"search", "method":"GET",
        "bodyKind":"none", "body":{}, "headerNames":[], "response":"html-or-text",
        "semanticType":"movie", "streamProof":False, "requiredBindings":[],
        "executable":True, "source":"current-observation", "origin":"https://example.test",
    }
    assert safe_observation_recipes([source_template]) == [source_template]
    assert safe_observation_recipes([{**source_template, "route":"/video?token=secret"}]) == []
    assert safe_observation_recipes([{**source_template, "origin":"https://a:b@example.test"}]) == []
    assert safe_observation_recipes([{**source_template, "body":{"Authorization":"secret"}}]) == []
    template_child_bytes = (b"// child from safely observed source template\\n" +
                            json.dumps([source_template],sort_keys=True).encode())
    template_child_sha = hashlib.sha256(template_child_bytes).hexdigest()
    def creator_with_observation(root,candidate,profile,round_number):
        recipes=candidate.get("brain_observed_request_recipes")
        if recipes != [source_template]:
            return (None,"missing_observed_templates")
        target=root/"providers"/"runtime-repairs"/"example-observed.js"
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(template_child_bytes)
        return ({**candidate,"sha256":template_child_sha,
                 "local_path":str(target.relative_to(root)),"runtime_repair":{
                     "profile":profile,"round":round_number,
                     "parent_sha256":candidate["sha256"]}},None)
    reset_registry_for_recipe=baseline
    registry_path.write_text(json.dumps(reset_registry_for_recipe),encoding="utf-8")
    safe_recipe_handoff={**safe,"preferredSourceChildSha256":template_child_sha,
                         "preferredSourceObservedRequestRecipes":[source_template]}
    matched=restore_exact_fast_player_parent(
        stage,registry_path,"example",safe_recipe_handoff,creator=creator_with_observation)
    assert matched["status"]=="restored_sandbox_only",matched
    assert matched["proofAuthority"] is False
    registry_path.write_text(json.dumps(baseline),encoding="utf-8")
    unsafe=restore_exact_fast_player_parent(
        stage,registry_path,"example",
        {**safe_recipe_handoff,"preferredSourceObservedRequestRecipes":[{
            **source_template,"route":"/player?access_token=secret"}]},
        creator=creator_with_observation)
    assert unsafe["reason"]=="unsafe_observation_recipe_context",unsafe
    assert json.loads(registry_path.read_text())==baseline
    # A source-executed installed evolved strategy must reach the SAME
    # generator options on Learning. Without this field, historical child
    # bytes differ even though the source profile string is correct.
    registry_path.write_text(json.dumps(baseline),encoding="utf-8")
    evolved_handoff = {
        **safe_recipe_handoff,
        "preferredSourceProfile":"route_transition_graph_v2",
        "preferredSourcePostExhaustionStrategyProfile":"route_transition_graph_v2",
    }
    def evolved_creator(root,candidate,profile,round_number):
        plan = candidate.get("brain_repair_plan") or {}
        if plan.get("postExhaustionStrategyProfile") != profile:
            return None,"missing_installed_evolved_profile"
        return creator_with_observation(root,candidate,profile,round_number)
    evolved_rebuilt=restore_exact_fast_player_parent(
        stage,registry_path,"example",evolved_handoff,creator=evolved_creator)
    assert evolved_rebuilt["status"]=="restored_sandbox_only",evolved_rebuilt
    evolved_row=json.loads(registry_path.read_text())["candidates"][0]
    assert evolved_row["learning_exact_fast_parent"]["sourcePostExhaustionStrategyProfile"]=="route_transition_graph_v2"
    for altered in (
        {"preferredSourcePostExhaustionStrategyProfile":"route_transition_graph_v99"},
        {"preferredSourcePostExhaustionStrategyProfile":"adaptive_runtime_recovery"},
        {"preferredSourceProfile":"route_transition_graph_v99",
         "preferredSourcePostExhaustionStrategyProfile":"route_transition_graph_v99"},
    ):
        registry_path.write_text(json.dumps(baseline),encoding="utf-8")
        refused=restore_exact_fast_player_parent(
            stage,registry_path,"example",{**evolved_handoff,**altered},creator=evolved_creator)
        assert refused["status"]=="not_restored",(altered,refused)
        assert json.loads(registry_path.read_text())==baseline
    def reset():
        registry_path.write_text(json.dumps(baseline),encoding="utf-8")
        calls.clear()
    for changed in (
        {"sourceProviderArtifactSha256":"a"*64},
        {"preferredSourceParentSha256":"a"*64},
        {"preferredSourceChildRound":0},
        {"preferredSourceChildRound":True},
        {"preferredSourceFailureClass":"https://unsafe.example"},
        {"preferredSourceExperimentVariant":True},
        {"preferredSourceExperimentVariant":5},
        {"preferredSourceNegativeMemoryMatches":True},
        {"preferredSourceNegativeMemoryMatches":-1},
        {"preferredSourceExperimentGeneration":0},
        {"preferredSourceTargetCategories":["unknown"]},
        {"preferredSourceProfile":"https://unsafe.example"},
        {"publicationAllowed":True},
        {"proofAuthority":True},
        {"nativePlaybackAuthority":True},
        {"sourceCensusSha":""},
        {"sourceFastSha":"https://unsafe.example/source"},
        {"lastRepairRunId":"oops"},
        {"preferredProfile":"unrelated_v1"},
        {"preferredSourceChildSha256":"0"*64},
    ):
        reset()
        result=restore_exact_fast_player_parent(stage,registry_path,"example",{**safe,**changed},creator=creator)
        assert result["status"]=="not_restored",(changed,result)
        assert json.loads(registry_path.read_text())==baseline
        if changed.get("preferredSourceChildSha256") == "0"*64:
            assert not (stage/"providers"/"runtime-repairs"/"example-child.js").exists()
    reset()
    source.write_text("// changed published provider\n")
    drift=restore_exact_fast_player_parent(stage,registry_path,"example",safe,creator=creator)
    assert drift["reason"]=="published_byte_drift"
    assert not calls and json.loads(registry_path.read_text())==baseline

safe_followup=sanitize_followup_metadata({
    "profile":"external_player_script_request_bootstrap_v1",
    "failureClass":"media_extraction_gap",
    "reason":"player_html_has_unfetched_same_origin_script_resources",
    "sourceProfile":"adaptive_runtime_recovery",
    "sourceChildSha256":"b"*64,
    "sourceParentSha256":"a"*64,
    "sourceChildRound":1,
    "sourceFailureClass":"chain_terminal_gap",
    "sourceExperimentVariant":0,
    "sourceExperimentGeneration":1,
    "sourceTargetCategories":[],
    "sourceNegativeMemoryMatches":2,
    "url":"https://never.persist.invalid/path?secret=1",
})
assert safe_followup["sourceChildSha256"]=="b"*64
assert safe_followup["sourceParentSha256"]=="a"*64
assert safe_followup["sourceChildRound"]==1
assert safe_followup["sourceFailureClass"]=="chain_terminal_gap"
assert safe_followup["sourceExperimentVariant"]==0
assert safe_followup["sourceExperimentGeneration"]==1
assert safe_followup["sourceTargetCategories"]==[]
assert safe_followup["sourceNegativeMemoryMatches"]==2
assert "never.persist" not in json.dumps(safe_followup)
assert "sourceChildSha256" not in sanitize_followup_metadata({
    **safe_followup,"profile":"player_response_continuation_v1"})
blocked_handoff = {
    "preferredProfile": "external_player_script_request_bootstrap_v1",
    "sourceProviderArtifactSha256": "a" * 64,
    "preferredSourceChildSha256": "b" * 64,
}
assert fast_exact_child_successor_blocked(
    blocked_handoff, {"status": "not_restored", "reason": "generated_child_sha_or_provenance_mismatch"},
    "a" * 64,
)
assert not fast_exact_child_successor_blocked(
    blocked_handoff, {"status": "restored_sandbox_only"}, "a" * 64,
)
assert not fast_exact_child_successor_blocked(
    blocked_handoff, {"status": "not_restored"}, "c" * 64,
)
assert not fast_exact_child_successor_blocked(
    {**blocked_handoff, "preferredSourceChildSha256": ""},
    {"status": "not_restored"}, "a" * 64,
)
assert not fast_exact_child_successor_blocked(
    {**blocked_handoff, "preferredProfile": "player_response_continuation_v1"},
    {"status": "not_restored"}, "a" * 64,
)
print("brain cross-run exact player parent sandbox restore contract passed")

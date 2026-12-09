#!/usr/bin/env python3
"""Real Deep source-context freeze: valid executed plan/recipes survive N+1.

No provider network requests, no result/publisher authority, no private URLs.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import deep_repair_loop as deep

PROVIDER = "controlled-family-representative"
PROFILE = "search_contract_inference_v1"
PARENT = hashlib.sha256(b"controlled parent for source-freeze").hexdigest()
original_recipe = {
    "route":"/search?q={query}", "role":"search", "method":"GET",
    "bodyKind":"none", "body":{}, "headerNames":[], "response":"html-or-text",
    "semanticType":"movie", "streamProof":False, "requiredBindings":[],
    "executable":True, "source":"current-observation",
    "origin":"https://controlled.example",
}
original_plan = {
    "providerId":PROVIDER, "parentArtifactSha256":PARENT,
    "action":"probe-targeted-repair", "allowedProfiles":[PROFILE],
    "failureClass":"chain_terminal_gap", "experimentVariant":2,
    "experimentGeneration":3, "targetCategories":["movie"],
    "negativeMemoryMatches":1, "llmAdvisorApplied":False,
    "historicalStrategyProfile":"", "postExhaustionStrategyProfile":"",
}
candidate = {
    "canonical_id":PROVIDER, "metadata":{"baseUrl":"https://controlled.example"},
    "brain_repair_plan":dict(original_plan),
    "brain_observed_request_recipes":[dict(original_recipe)],
}
event = {"profile":PROFILE, "parent_sha256":PARENT, "round":1}
frozen = deep.freeze_exploration_generation_context(candidate,event)
assert frozen["source_generation_plan"]["experimentVariant"] == 2, frozen
assert frozen["source_generation_plan"]["experimentGeneration"] == 3, frozen
assert frozen["source_generation_plan"]["parentArtifactSha256"] == PARENT, frozen
assert frozen["source_observed_request_recipes"] == [original_recipe], frozen

# The next speculative round changes the live candidate even if no new
# child is selected. The frozen executed event must still reflect round one.
candidate["brain_repair_plan"]["parentArtifactSha256"] = "b" * 64
candidate["brain_repair_plan"]["experimentVariant"] = 4
candidate["brain_observed_request_recipes"][0]["route"] = "/wrong?q={query}"
assert frozen["source_generation_plan"]["experimentVariant"] == 2
assert frozen["source_observed_request_recipes"] == [original_recipe]
assert not deep.freeze_exploration_generation_context(
    candidate,event
).get("source_generation_plan"), "wrong parent must not become source plan"

# Tampered or unsafe inputs never become source-executable context.
unsafe = {**original_recipe, "route":"/play?token=private"}
candidate["brain_observed_request_recipes"] = [unsafe]
candidate["brain_repair_plan"] = dict(original_plan)
assert "source_observed_request_recipes" not in deep.freeze_exploration_generation_context(candidate,event)
for invalid in (
    {**original_plan, "llmAdvisorApplied":True},
    {**original_plan, "targetCategories":["movie","movie"]},
    {**original_plan, "parentArtifactSha256":"0"*64},
):
    candidate["brain_repair_plan"] = invalid
    assert "source_generation_plan" not in deep.freeze_exploration_generation_context(candidate,event)
assert not any("private" in str(v) for v in frozen.values())

# An installed, exact child-owned evolved strategy is deterministic source
# context, distinct from arbitrary/missing profiles or explicit FORCE.
evolved = {**original_plan, "postExhaustionStrategyProfile":PROFILE}
candidate["brain_repair_plan"] = evolved
candidate["brain_observed_request_recipes"] = [dict(original_recipe)]
exact_evolved = deep.freeze_exploration_generation_context(candidate,event)
assert exact_evolved["source_generation_plan"]["postExhaustionStrategyProfile"] == PROFILE
for unsafe_evolved in (
    {**evolved, "postExhaustionStrategyProfile":"route_transition_graph_v99"},
    {**evolved, "forcePreferredRequested":PROFILE},
    {**evolved, "postExhaustionStrategyProfile":"route_transition_graph_v2"},
):
    candidate["brain_repair_plan"] = unsafe_evolved
    assert "source_generation_plan" not in deep.freeze_exploration_generation_context(candidate,event)

print("FIELD_BRAIN_DEEP_FROZEN_EXECUTED_CONTEXT "
      "old_mutable_candidate_drift_rejected=true frozen_parent_sha=true "
      "frozen_plan_round1=true frozen_recipes_round1=true "
      "private_token_rejected=true publication=false native_playback=false repairs=0")

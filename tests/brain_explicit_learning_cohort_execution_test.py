#!/usr/bin/env python3
"""Explicit Brain Learning cohorts execute strongest family oracles then their siblings."""
from __future__ import annotations
import ast
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "scripts/run_brain_learning_queue.py").read_text(encoding="utf-8")
tree = ast.parse(source)
main = next(x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == "main")
snippet = ast.get_source_segment(source, main)
assert snippet is not None
assert 'p.add_argument("--provider-filter", default=""' in snippet
assert "brain_owned_repair, brain_owner_authority = brain_owned_current_repair_providers(" in snippet
assert "learning_scope = repair_learning_scope(" in snippet
assert "family_deferred = []" not in snippet
assert "order = unique([*family_frontier, *family_deferred])" in snippet
assert "fair_handoff = bool(learning_scope) and (not bool(args.provider) or bool(explicit_cohort))" in snippet
assert 'queue["brainOwnedCurrentRepairProviders"] = brain_owned_repair' in snippet
assert 'queue["repairLearningScopeProviders"] = learning_scope' in snippet
assert 'queue["repairLearningDeferredPortfolioProviders"] = portfolio_deferred' in snippet
assert '"strongest-representatives-first-then-siblings-with-phase-memory"' in snippet
assert "if provider_id not in staged_candidates or provider_id not in info_by_id" in snippet
assert "fastRepairHandoffParallelExecutionEnabled" in snippet
assert "if fair_handoff and attempts_this_phase >= 1" in snippet
assert "FAIR_HANDOFF_MIN_SECONDS = 30" in source
assert "FAIR_HANDOFF_MULTI_MAX_SECONDS = 60" in source
assert "FAIR_HANDOFF_SINGLE_ORACLE_SECONDS = 360" in source
assert "FAIR_HANDOFF_SMALL_COHORT_SECONDS = 120" in source
# Exercise the exact allocation expression, not a copied implementation.
fair_assignment = next(
    n for n in ast.walk(main)
    if isinstance(n, ast.Assign)
    and any(isinstance(target, ast.Name) and target.id == "fair_cap" for target in n.targets)
)
fair_expression = compile(ast.Expression(body=fair_assignment.value), "<fair-handoff>", "eval")
def allocation(order, provider_id, frontier):
    return eval(fair_expression, {"__builtins__": {}}, {
        "order": order,
        "provider_id": provider_id,
        "family_frontier": frontier,
        "set": set,
        "len": len,
        "FAIR_HANDOFF_SINGLE_ORACLE_SECONDS": 360,
        "FAIR_HANDOFF_SMALL_COHORT_SECONDS": 120,
        "FAIR_HANDOFF_MULTI_MAX_SECONDS": 60,
    })
assert allocation(["oracle"], "oracle", ["oracle"]) == 360
assert allocation(["oracle", "sibling"], "sibling", ["oracle"]) == 120
assert allocation(["oracle", "second", "sibling"], "sibling", ["oracle", "second"]) == 120
assert allocation(["oracle", "second", "sibling"], "second", ["oracle", "second"]) == 360
assert allocation(["oracle", "second", "third", "sibling"], "sibling", ["oracle", "second"]) == 60
assert "FIELD_BRAIN_ORACLE_CONVERGENCE_RESERVE" in snippet
assert "last_attempt_causal_progress=last_attempt_causal_progress" in snippet
assert "FAIR_HANDOFF_MIN_SECONDS" in snippet
assert "FAIR_HANDOFF_MULTI_MAX_SECONDS" in snippet
assert "FAIR_HANDOFF_SINGLE_ORACLE_SECONDS" in snippet
assert "if len(order) == 1 or provider_id in set(family_frontier)" in snippet
assert "strongest representative is the family's causal oracle" in snippet
workflow = (root / ".github/workflows/brain-learning-lab.yml").read_text(encoding="utf-8")
assert 'args+=(--provider-filter "$TARGET_PROVIDER_COHORT")' in workflow
assert "or bool(explicit_cohort)" in snippet
print("Brain explicit Learning multi-provider cohort contract passed")

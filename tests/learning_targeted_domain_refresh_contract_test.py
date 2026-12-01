#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
resolver=(ROOT/"scripts/resolve_provider_hubs.py").read_text(encoding="utf-8")
queue=(ROOT/"scripts/run_brain_learning_queue.py").read_text(encoding="utf-8")

selected=resolver.index('selected_ids = {canonical_provider_id(item) for item in args.provider}')
sanitize=resolver.index('sanitize_unsafe_published_routes(config, sanitize_hubs, history_providers)')
work=resolver.index('work: list[tuple[str, dict[str, Any], dict[str, Any]]] = []')
assert selected < sanitize < work
assert 'if selected_ids\n        else hubs' in resolver

refresh=queue.index('def refresh_stage_routes')
reconcile=queue.index('reconcile_provider_domain_metadata.py',refresh)
profiles=queue.index('build_provider_runtime_profiles.py',refresh)
validate=queue.index('validate_override_pipeline.py',refresh)
assert refresh < reconcile < profiles < validate
assert '"--rebuild", "--provider", provider_id' in queue
reconciler=(ROOT/"scripts/reconcile_provider_domain_metadata.py").read_text(encoding="utf-8")
assert 'parser.add_argument("--provider"' in reconciler
assert 'if selected_provider and provider_id.casefold() != selected_provider' in reconciler
profiles_script=(ROOT/"scripts/build_provider_runtime_profiles.py").read_text(encoding="utf-8")
assert 'parser.add_argument("--provider", action="append"' in profiles_script
collect_stage=profiles_script.index("def collect_staged")
reapply_stage=profiles_script.index("def reapply_stage")
main_stage=profiles_script.index("def main()")
target_guard=profiles_script.index("if target_ids and provider_id not in target_ids")
assert collect_stage < reapply_stage < target_guard < main_stage
assert "target_ids" not in profiles_script[collect_stage:reapply_stage]
assert '"last_refresh_scope": "targeted"' in profiles_script
assert 'build_provider_runtime_profiles.py"), "--stage", str(stage), "--apply-stage", "--provider", provider_id' in queue
assert queue.count("route_refresh_with_budget_scope(") >= 3
assert "return route, refresh(stage, provider_deadline, provider_id)" in queue
assert "refresh_stage_routes(stage, work_deadline, provider_id)" not in queue
assert "FIELD_BRAIN_PROVIDER_REFRESH_ISOLATED" in queue
assert '"isolatedProviderRefreshFailures"' in queue
assert 'route_refresh.get("ok") is False' in queue

# A child that really fetched its player must not discard that route and
# chase new domains merely because the native Lab returned no terminal stream.
# A transport failure, unexecuted mutation or content-only response still
# qualifies for the original domain refresh.
import importlib.util

spec = importlib.util.spec_from_file_location("learning_route_guard", ROOT / "scripts/run_brain_learning_queue.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def executed(stage="player", player_success=2, provider_success=3, validated=True):
    return {
        "validationStatus": "validated" if validated else "failed",
        "report": {"rounds": [{
            "exploration_progress": [{
                "profile": "external_player_script_request_bootstrap_v1",
                "network_execution": {
                    "deepestStage": stage,
                    "providerRequestCount": 4,
                    "successfulProviderRequestCount": provider_success,
                    "successfulPlayerResponseCount": player_success,
                },
            }],
        }]},
    }

assert mod.repair_has_successful_player_frontier(executed()) is True
assert mod.repair_has_successful_player_frontier(executed(stage="content_lookup")) is False
assert mod.repair_has_successful_player_frontier(executed(player_success=0)) is False
assert mod.repair_has_successful_player_frontier(executed(provider_success=0)) is False
assert mod.repair_has_successful_player_frontier(executed(validated=False)) is False
assert 'not player_frontier and route is None' in queue
assert 'FIELD_BRAIN_ROUTE_REFRESH_SKIPPED' in queue

print("Learning targeted domain-refresh scope contract passed")
assert '"--stage", str(stage), "--provider", provider_id' in queue
validator=(ROOT/"scripts/validate_override_pipeline.py").read_text(encoding="utf-8")
assert 'parser.add_argument("--provider"' in validator
assert 'if selected_provider and provider_id != selected_provider' in validator

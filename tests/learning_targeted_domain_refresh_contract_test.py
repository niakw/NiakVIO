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

# A first Quick candidate can return positive streams even if a separate
# 12s client replay returns zero. This is a parity diagnostic, not permission
# to update site domains, publish the candidate, or claim decoded playback.
def provisional_child(*, after=2, reason="provisional_quick_runtime_improvement",
                      validated=True, promotable=False):
    return {
        "validationStatus": "validated" if validated else "failed",
        "report": {"rounds": [{"accepted": [{
            "reason": reason, "durable_promotion_eligible": promotable,
            "streams_playable_before": 0, "streams_playable_after": after,
        }]}]},
    }
empty_client_lab = {
    "status": "runtime_empty",
    "clients": {device: {"runtimeStreams": 0} for device in ("tv", "desktop", "mobile")},
}
assert mod.quick_candidate_client_parity_gap(
    provisional_child(), empty_client_lab) is True
aligned = provisional_child()
aligned["report"]["rounds"][0]["accepted"][0]["quickPositiveFixtureCoordinates"]=["anime:12345:1:1"]
assert mod.quick_source_fixture_matches_lab(
    aligned,{**empty_client_lab,"fixtureCoordinate":"anime:12345:1:1"})
assert not mod.quick_source_fixture_matches_lab(
    aligned,{**empty_client_lab,"fixtureCoordinate":"anime:12345:1:2"})
assert not mod.quick_source_fixture_matches_lab(provisional_child(),empty_client_lab)
assert mod.matching_quick_source_fixture(
    aligned,{"fixtures":{"anime":[
        {"tmdbId":"12345","mediaType":"anime","season":1,"episode":1},
        {"tmdbId":"12345","mediaType":"anime","season":1,"episode":2},
    ]}},["anime"])["episode"]==1
assert mod.matching_quick_source_fixture(
    aligned,{"fixtures":{"anime":[
        {"tmdbId":"12345","mediaType":"anime","season":1,"episode":1},
    ]}},["movie"]) is None

assert mod.quick_candidate_client_parity_gap(
    provisional_child(after=0), empty_client_lab) is False
assert mod.quick_candidate_client_parity_gap(
    provisional_child(reason="no_quick_runtime_improvement"), empty_client_lab) is False
assert mod.quick_candidate_client_parity_gap(
    provisional_child(validated=False), empty_client_lab) is False
assert mod.quick_candidate_client_parity_gap(
    provisional_child(promotable=True), empty_client_lab) is False
assert mod.quick_candidate_client_parity_gap(
    provisional_child(), {"status": "playable",
                          "clients": {"tv": {"runtimeStreams": 2}}}) is False
assert mod.quick_candidate_client_parity_gap(
    provisional_child(), {"status": "runtime_empty", "clients": {}}) is False

# The same exact fixture and candidate JS are exercised under two independently
# recorded client timeouts; neither outcome changes native-playback authority.
import tempfile
class FakeSession:
    def __init__(self): self.requests = []
    def request(self, payload, deadline):
        self.requests.append(payload)
        return {"report": {"providers": []}, "markdown": ""}
old_summary = mod.summarize_lab
mod.summarize_lab = lambda *_args: dict(empty_client_lab)
try:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        stage = base / "stage"
        stage.mkdir()
        registry = stage / "candidates.json"
        registry.write_text('{"candidates":[]}')
        target = {"tmdbId":"12345","mediaType":"anime","title":"Test","season":1,"episode":1}
        session = FakeSession()
        short = mod.run_lab(session, "example", registry, stage, target,
                            base / "short", 9999999999.0, 40)
        long = mod.run_lab(session, "example", registry, stage, target,
                           base / "long", 9999999999.0, 40, True,
                           provider_timeout_ms=45000)
        assert [x["config"]["provider_timeout_ms"] for x in session.requests] == [12000,45000]
        assert [x["config"]["fixture"] for x in session.requests] == [session.requests[0]["config"]["fixture"]]*2
        assert short["providerTimeoutMs"]==12000 and long["providerTimeoutMs"]==45000
        assert long["variantCoverageProbe"] is True
finally:
    mod.summarize_lab = old_summary

assert mod.repair_has_successful_player_frontier(executed()) is True
assert mod.repair_has_successful_player_frontier(executed(stage="content_lookup")) is False
assert mod.repair_has_successful_player_frontier(executed(player_success=0)) is False
assert mod.repair_has_successful_player_frontier(executed(provider_success=0)) is False
assert mod.repair_has_successful_player_frontier(executed(validated=False)) is False
assert 'not player_frontier and route is None' in queue
assert 'FIELD_BRAIN_QUICK_CLIENT_PARITY_GAP' in queue
assert '"quick_candidate_client_parity_gap"' in queue
assert '"quick_candidate_fixture_scope_unmatched"' in queue
assert 'provider_timeout_ms=45000' in queue
assert 'FIELD_BRAIN_ROUTE_REFRESH_SKIPPED' in queue

print("Learning targeted domain-refresh scope contract passed")
assert '"--stage", str(stage), "--provider", provider_id' in queue
validator=(ROOT/"scripts/validate_override_pipeline.py").read_text(encoding="utf-8")
assert 'parser.add_argument("--provider"' in validator
assert 'if selected_provider and provider_id != selected_provider' in validator

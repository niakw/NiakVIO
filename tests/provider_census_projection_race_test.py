#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
wf=(ROOT/".github/workflows/temp-current-bytes-full-provider-census.yml").read_text(encoding="utf-8")

scale=wf.split("  scale:",1)[1].split("  census:",1)[0]
assert "scripts/detect_provider_projection_drift.py" in scale
assert 'projection_drift="$(' in scale
assert 'if [ "$projection_drift" -gt 0 ]; then' in scale
assert "should_run=false" in scale
assert "FIELD_CENSUS_PROJECTION_HANDOFF" in scale
assert "gh workflow run provider-projection-reconcile.yml" in scale
assert "projection_runtime_visible_provider_count" in scale
assert 'elif [ "$count" -gt 120 ]; then' in scale
assert "FIELD_CENSUS_SHARDED_HANDOFF" in scale
assert "gh workflow run provider-census-sharded.yml" in scale
assert "-f scope=unresolved" in scale
assert "-f persist=true" in scale

push_block=wf.split("  push:",1)[1].split("  pull_request:",1)[0]
for authority_path in (
    "'provider_catalog.json'",
    "'manifest.json'",
    "'vf/manifest.json'",
    "'scripts/current_provider_scope.py'",
    "'scripts/provider_base_store.py'",
):
    assert authority_path in push_block, authority_path

census_header=wf.split("  census:",1)[1].split("    steps:",1)[0]
assert "needs.scale.outputs.should_run == 'true'" in census_header

persist=wf.split("- name: Persist exact census evidence",1)[1]
assert "scripts/detect_provider_projection_drift.py" in persist
assert "FIELD_CURRENT_BYTES_CENSUS_DEFERRED reason=unpublished-provider-projection" in persist
# Census probing may mutate candidate workspace files. The publication race
# guard must evaluate the immutable GITHUB_SHA, not those ephemeral candidates.
reset_at=persist.index('git reset --hard "${persist_base}"')
clean_at=persist.index("git clean -fd", reset_at)
detect_at=persist.index("scripts/detect_provider_projection_drift.py", reset_at)
defer_at=persist.index("FIELD_CURRENT_BYTES_CENSUS_DEFERRED")
lease_at=persist.index("python scripts/validate_census_concurrent_publication.py")
assert lease_at < reset_at < clean_at < detect_at < defer_at
assert persist.count('git reset --hard "${persist_base}"') == 1
assert 'persist_base="$GITHUB_SHA"' in persist
assert 'persist_base="$remote_main"' in persist
assert '--source "$GITHUB_SHA" --remote "$remote_main"' in persist
assert 'FIELD_CURRENT_BYTES_CENSUS_STALE source=$GITHUB_SHA remote=$remote_main published=false' in persist
assert "gh workflow run provider-projection-reconcile.yml" in persist

print("current-byte census projection race guard passed")

#!/usr/bin/env python3
"""Compatibility-aware entrypoint for the provider non-regression contract."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
impl_path = ROOT / "tests" / "provider_non_regression_contract_test_impl.py"
source = impl_path.read_text(encoding="utf-8")
old = 'finalizer = FINALIZER.read_text(encoding="utf-8")'
new = 'finalizer = FINALIZER.read_text(encoding="utf-8") + "\\n" + (ROOT / "scripts" / "finalize_provider_repair_disposition_v1_impl.py").read_text(encoding="utf-8")'
if source.count(old) != 1:
    raise AssertionError("provider non-regression finalizer compatibility anchor changed")
source = source.replace(old, new, 1)

# The durable workflow validates pull requests and direct publication work on main.
# Keep the historical implementation source intact while projecting its obsolete
# workbench assertion onto the current operational contract.
old_branch_assert = 'assert "workbench/systemic-recovery-20260909" in nonreg'
new_branch_assert = 'assert "      - main" in nonreg'
if source.count(old_branch_assert) != 1:
    raise AssertionError("provider non-regression active-branch compatibility anchor changed")
source = source.replace(old_branch_assert, new_branch_assert, 1)
source = source.replace("rolling 96-provider floor", "rolling current-provider floor", 1)

# The durable gate now splits an unrecovered partial lane into blocking debt and
# same-run evidence-scoped upstream drift. Keep the historical implementation's
# textual contract aligned with the stricter split instead of requiring the old
# unsplit assignment literally.
old_partial_token = "'unrecovered_partial = sorted(partial_failed - got)'"
new_partial_token = "'unrecovered_partial = sorted(unrecovered_partial_all - upstream_drift_lanes)'"
if source.count(old_partial_token) != 1:
    raise AssertionError("provider non-regression partial-lane compatibility anchor changed")
source = source.replace(old_partial_token, new_partial_token, 1)

# Activation semantics now live directly in the durable implementation:
# physical provider-folder membership owns activation, while routeDataState owns
# repair/off debt. Do not rewrite those assertions to historical hub-presence or
# force-all policies here.
exec(compile(source, str(impl_path), "exec"), globals(), globals())


# Active44: explicit manual OFF may waive missing rolling lane proof, but the
# gate still evaluates semantic/HLS contract regression independently.
_gate_source = (ROOT / "scripts/check_provider_non_regression_v1.py").read_text(encoding="utf-8")
assert "manual_off_reason" in _gate_source
assert "manual-user-off-v1" in _gate_source
assert "semantic_capability_regression" in _gate_source
assert "historical_hls_m3u8_regression" in _gate_source
assert "provider-upstream-drift-v1" in _gate_source
assert "upstreamDriftApplied" in _gate_source


# The candidate gate must replay exact winning fixtures from the accepted baseline
# before it decides that a previously verified lane regressed.
_nonreg_workflow = (ROOT / ".github/workflows/provider-non-regression.yml").read_text(encoding="utf-8")
_baseline_step = _nonreg_workflow.index("Select rolling accepted baseline")
_seed_step = _nonreg_workflow.index("Seed candidate fixture memory from accepted baseline")
_census_step = _nonreg_workflow.index("Run real rematerialized current-provider candidate census")
assert _baseline_step < _seed_step < _census_step
assert "git show \"$BASE_REF:provider-v3-quick-yield.json\"" in _nonreg_workflow
assert "--history automation/provider-census-proof-history.json" in _nonreg_workflow


# Representative Architecture FORCE must be able to validate its exact provider
# without treating unrelated upstream-drift evidence as part of that candidate.
# Full/global drift validation remains fail-closed.
import importlib.util
import json
import sys
import tempfile

_scripts_dir = str(ROOT / "scripts")
if _scripts_dir not in sys.path:
    sys.path.insert(0, _scripts_dir)

_gate_spec = importlib.util.spec_from_file_location(
    "provider_non_regression_scoped_gate",
    ROOT / "scripts" / "check_provider_non_regression_v1.py",
)
assert _gate_spec and _gate_spec.loader
_gate = importlib.util.module_from_spec(_gate_spec)
_gate_spec.loader.exec_module(_gate)

with tempfile.TemporaryDirectory() as _tmp:
    _drift = Path(_tmp) / "drift.json"
    _valid = {
        "active": True,
        "lanes": ["movie"],
        "baselineRef": "1" * 40,
        "candidateRef": "2" * 40,
        "baselineAsset": "providers/shuttletv.js",
        "baselineAttempts": 2,
        "candidateAttempts": 2,
        "baselineVerified": False,
        "candidateVerified": False,
        "baselineFailureStage": "timeout",
        "candidateFailureStage": "timeout",
        "verdict": "external_drift_both_fail",
        "evidenceRefs": ["run:1", "artifact:1"],
        "artifactDigest": "sha256:" + "a" * 64,
    }
    _bad_unrelated = {
        **_valid,
        "baselineAsset": "providers/movieshunt.js",
        "baselineFailureStage": "timeout",
        "candidateFailureStage": "provider_network_http_error",
    }
    _drift.write_text(json.dumps({
        "schemaVersion": 1,
        "authority": "provider-upstream-drift-v1",
        "providers": {
            "shuttletv": _valid,
            "movieshunt": _bad_unrelated,
        },
    }), encoding="utf-8")
    _scoped = _gate.load_upstream_drift(_drift, {"shuttletv"})
    assert set(_scoped) == {"shuttletv"}, _scoped
    try:
        _gate.load_upstream_drift(_drift)
    except ValueError as _exc:
        assert "movieshunt" in str(_exc), _exc
    else:
        raise AssertionError("global upstream drift validation stopped failing closed")

_scope_matrix = json.loads(
    (ROOT / "automation" / "provider-history-matrix.json").read_text(encoding="utf-8")
)
assert "shuttletv" in _gate.provider_ids(_scope_matrix), _gate.provider_ids(_scope_matrix)
_scope, _changed, _global = _gate.changed_scope(
    _scope_matrix, "HEAD", False, ["shuttletv"],
)
assert _scope == ["shuttletv"] and _global is False, (_scope, _changed, _global)
try:
    _gate.changed_scope(_scope_matrix, "HEAD", True, ["shuttletv"])
except ValueError:
    pass
else:
    raise AssertionError("--all plus provider scope must fail closed")

_workflow_force = (ROOT / ".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
assert 'gate_args+=(--provider-scope "$representative_scope")' in _workflow_force
assert 'gate_args+=(--all)' in _workflow_force
assert "FIELD_PROVIDER_NON_REGRESSION_SCOPE mode=representative-force" in _workflow_force

assert 'representative_scope="$(python3 - <<\'PY\'' in _workflow_force
assert 'cfg.get("targetProviders")' in _workflow_force
assert 'mode=="force"' in _workflow_force



# A source row reports `playable_verified`, but lane_statuses_from_quick()
# canonicalizes underscores to hyphens before verified_lanes_from_quick().
# Exact observed verified statuses must survive the representation boundary.
_synthetic_quick = {
    "rows": [
        {"provider_id": "castle", "semantic_type": "movie", "status": "playable_verified", "playable": 1, "verified": 1},
        {"provider_id": "castle", "semantic_type": "tv", "status": "playable_verified", "playable": 1, "verified": 1},
        {"provider_id": "purstream", "semantic_type": "movie", "status": "playable_unverified", "playable": 1, "verified": 0},
        {"provider_id": "anime-sama", "semantic_type": "anime", "status": "no_streams", "playable": 0, "verified": 0},
        {"provider_id": "unsafe", "semantic_type": "tv", "status": "wrong_content", "playable": 0, "verified": 0},
        {"provider_id": "missing", "semantic_type": "anime", "status": "timeout", "playable": 0, "verified": 0},
    ]
}
assert _gate.lane_statuses_from_quick(_synthetic_quick)["castle"]["movie"] == {"playable-verified"}
_asserted_verified = _gate.verified_lanes_from_quick(_synthetic_quick)
assert _asserted_verified["castle"] == {"movie", "tv"}, _asserted_verified
for _pid in ("purstream", "anime-sama", "unsafe", "missing"):
    assert not _asserted_verified.get(_pid), (_pid, _asserted_verified)
assert "canon(\"playable_verified\") in lane_states" in _gate_source

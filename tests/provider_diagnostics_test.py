#!/usr/bin/env python3
from pathlib import Path
import json

root=Path(__file__).resolve().parents[1]
health=(root/'scripts/health_check.mjs').read_text()
worker=(root/'scripts/provider_worker.cjs').read_text()
config=json.loads((root/'health-config.json').read_text())
overrides=json.loads((root/'provider-overrides.json').read_text())
workflow=(root/'.github/workflows/sync.yml').read_text()
assert 'provider_diagnostics' not in config
assert 'diagnosticOrigins' not in health
assert 'probeDiagnosticOrigins' not in worker
assert 'syntheticTmdbResponse' in worker
assert 'fixtureMetadata: fixture' in health
assert 'synthetic_fixture_fallback' in worker
for patch in overrides.get('provider_patches',{}).values():
    assert 'diagnostic_origins' not in patch

# ARCHI2 now resolves provider routes centrally before discovery/repair rather
# than coupling a French-ISP DNS preflight to every health runtime. Keep the
# current-route stage ordered ahead of provider mutation and diagnostics.
assert 'dns_preflight' not in config
assert 'dnsPreflightForCandidate' not in health
assert 'runtime_skipped_by_dns_preflight' not in health
route_stage = 'Deep - read-only authoritative hub observation'
observe_stage = 'Deep - observe all exact published providers'
reproject_stage = 'Deep - reproject manifests and integrity inventories'
publish_stage = 'Deep - publish reports, manifests and hashes'
assert route_stage in workflow and observe_stage in workflow and reproject_stage in workflow and publish_stage in workflow
assert workflow.index(route_stage) < workflow.index(observe_stage) < workflow.index(reproject_stage) < workflow.index(publish_stage)
assert 'python scripts/resolve_provider_hubs.py' in workflow
assert 'resolve_provider_hubs.py --apply' not in workflow
assert '--include-disabled' in workflow
assert '--output health-output/provider-hub-report.json' in workflow
assert 'python scripts/build_observational_health_report.py' in workflow
assert 'python scripts/generate_diagnostics.py' in workflow
assert 'run_adaptive_quick_repair.py' not in workflow
assert 'run_adaptive_deep_repair.py' not in workflow

assert 'fixture_status_counts' in health
assert 'failure_class' in health
assert 'error_details' in health
assert 'sanitizeStructuredError' in health
assert 'runtime_errors: Array.isArray(worker.runtime_errors) ? worker.runtime_errors.map(sanitizeStructuredError)' in health
assert 'score=${result.score}' in health
assert "stream_count: streams.length" in health
assert 'maxSettingsProfiles' in health
assert 'NUVIO_INVALID_REQUEST_ARGUMENT' in worker
assert 'runtime_errors: profileErrors' in worker
assert 'fixture_metadata' not in worker
assert overrides['runtime_repair']['require_playable_stream_proof'] is True
assert 'metadata_context_recovery' not in (overrides.get('patch_profiles') or {})


# Production Deep validates current executable/LKG ProviderBases. Clean-v2 seeds
# belong to the separate Learning/Lab reconstruction proposal flow.
assert 'discover_candidates.py --require-all-upstreams --clean-reconstruction' not in workflow

print('provider diagnostics tests passed')

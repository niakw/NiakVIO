#!/usr/bin/env python3
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
wf=(ROOT/".github/workflows/provider-waf-browser-session.yml").read_text(encoding="utf-8")
import json

architecture=(ROOT/"automation/provider-v3-architecture.json")
validation=(ROOT/"VALIDATION.json")
arch_md=(ROOT/"ARCHITECTURE.md").read_text(encoding="utf-8")
machine=json.loads(architecture.read_text(encoding="utf-8"))
validation_machine=json.loads(validation.read_text(encoding="utf-8"))

assert machine["schema_version"] >= 24
oracle=machine["network_oracle"]
assert oracle["macbridge_repository"] == "niakw/NiakGH-MacBridge"
assert oracle["primary_residential_oracle"] == "tailscale-residential-exit"
assert "optional" in oracle["macbridge_role"]
assert "indeterminate" in oracle["oracle_unavailable_policy"]
assert "tailscale residential browser/client profiles" in oracle["evidence_precedence"]
assert oracle["require_non_github_replay_for_network_failures"] is True
assert oracle["provider_mutation_requires_cross_environment_evidence_when_network_ambiguous"] is True
assert oracle["provider_disable_requires_cross_environment_evidence_when_network_ambiguous"] is True
assert oracle["domain_mutation_requires_cross_environment_evidence_when_network_ambiguous"] is True
assert oracle["deterministic_tests_do_not_require_macbridge"] is True
assert "403" in oracle["triggers"] and "dns" in oracle["triggers"]

assert validation_machine["schema_version"] >= 82
net=validation_machine["network_origin_validation"]
assert net["github_only_network_failure_is_provider_failure"] is False
assert net["residential_crosscheck_required_before_provider_or_domain_failure"] is True
assert "NiakGH-MacBridge" in net["residential_oracles"]
assert net["macbridge_required_when"] == ["operator_explicitly_requires_mac_user_network_comparison"]
assert "Tailscale" in net["residential_oracle_choice"]
assert "MacBridge" in net["residential_oracle_choice"]
assert "defer provider/domain mutation" in net["oracle_exhaustion_policy"]
assert "Tailscale residential browser/client profiles" in net["stronger_evidence_precedence"]
assert "deterministic_code_contracts" in net["macbridge_not_required_for"]

assert "Oracle réseau résidentiel indépendant" in arch_md
assert "échec réseau GitHub-hosted seul" in arch_md
assert "exact-byte native playback > full provider replay résidentiel" in arch_md
assert "Tailscale" in arch_md

macbridge_evidence=json.loads((ROOT/"automation/macbridge-network-oracle-latest.json").read_text(encoding="utf-8"))
assert macbridge_evidence["role"] == "residential-network-contradiction-oracle"
assert macbridge_evidence["policy"]["githubOnlyNetworkFailureMayNotDisableProvider"] is True
assert macbridge_evidence["policy"]["networkAmbiguityRequiresResidentialReplay"] is True
assert macbridge_evidence["observations"]["hianime"]["residentialRedirect"] == "https://hianime.fm/"
assert macbridge_evidence["observations"]["purstream"]["directResidential"] == "dns-failure"


required=[
    "id-token: write",
    "TS_OAUTH_CLIENT_ID: ${{ secrets.TS_OAUTH_CLIENT_ID }}",
    "TS_AUDIENCE: ${{ secrets.TS_AUDIENCE }}",
    "TS_EXIT_NODE: ${{ secrets.TS_EXIT_NODE }}",
    "TS_TAG_NAME: ${{ secrets.TS_TAG_NAME }}",
    "NIAKVIO_TMDB_METADATA_TIMEOUT_MS: \"15000\"",
    "Normalize private Tailscale CI tag",
    'raw="${TS_TAG_NAME:-niakvio-ci}"',
    '*) normalized="tag:$raw" ;;',
    "TS_ACTION_TAG=%s",
    "tailscale/github-action@064b10558093f38325e838ddea35486bdc6b1d5c",
    "oauth-client-id: ${{ env.TS_OAUTH_CLIENT_ID }}",
    "audience: ${{ env.TS_AUDIENCE }}",
    "args: --accept-dns=false",
    'scripts/verify_waf_exit_route.py select --exit-node "$TS_EXIT_NODE" --attempts 3',
    "tag:niakvio-ci -> autogroup:internet policy",
    "Capture GitHub egress baseline before Tailscale",
    "WAF_EGRESS_STATE=$state",
    "baseline-egress-unavailable",
    "id: tailscale_connect",
    "continue-on-error: true",
    "timeout-minutes: 4",
    "steps.tailscale_connect.outcome == 'success'",
    "id: select_residential_exit",
    "id: residential_probe",
    "scripts/verify_waf_exit_route.py baseline",
    "scripts/verify_waf_exit_route.py verify",
    "scripts/verify_waf_exit_route.py clear",
    "failure_reason=$reason",
    "exit-selected-public-internet-unavailable",
    "exit-node-offline",
    "post-exit-public-ip-unavailable",
    "--unavailable-reason \"$reason\"",
    "tailscale-connect-failed",
    "exit-node-unavailable",
    "residential-probe-failed",
    "scripts/merge_waf_network_profiles.py",
    "--status automation/provider-census-status.json",
    "Resolve explicit transport target cohort",
    "push-triggered WAF qualification requires targetProviders",
    "targeted WAF cohort is capped at 12",
    "FIELD_WAF_EXPLICIT_TARGETS",
    "WAF_ATTEMPTS=2",
    "WAF_WORKERS=4",
    "Merge targeted refresh into complete WAF evidence ledger",
    "scripts/merge_targeted_waf_refresh.py",
    "actions/setup-node@949feb2413d6458794dcd2491c4babbbce0c15c1",
    "node-version: '24'",
    "Verify TMDB API access through private residential exit",
    "scripts/verify_waf_tmdb_access.py",
    "NIAKVIO_TMDB_METADATA_TIMEOUT_MS:-15000",
    "NIAKVIO_QUICK_YIELD_TIMEOUT: \"90\"",
    "NIAKVIO_QUICK_YIELD_PROVIDER_BUDGET: \"240\"",
]
for needle in required:
    assert needle in wf, f"missing Tailscale WAF contract: {needle}"

assert "for attempt in 1 2 3 4 5" not in wf
for forbidden in (
    "oauth-secret:",
    "ifconfig.me",
    "api.ipify.org",
    "icanhazip",
    "curl -s https://ip",
    "tailscale status --json",
    "tailscale ping --timeout",
    "log-mode:",
    'echo "$TS_EXIT_NODE"',
):
    assert forbidden not in wf, f"privacy/security regression: {forbidden}"

baseline=wf.index("Reprobe persisted WAF lanes on GitHub-hosted network")
egress_baseline=wf.index("Capture GitHub egress baseline before Tailscale")
connect=wf.index("Connect ephemeral Tailscale diagnostic node")
activate=wf.index("Select private residential exit node")
residential=wf.index("Reprobe WAF lanes through private residential exit")
merge=wf.index("Merge residential exit evidence without node identity")
select_full_replay = wf.index("Select full providers for residential replay")
tmdb_access = wf.index("Verify TMDB API access through private residential exit")
provider_replay = wf.index("Replay full providers through private residential exit")
assert baseline < egress_baseline < connect < activate < residential < merge
assert select_full_replay < tmdb_access < provider_replay
assert wf.count("verify_waf_exit_route.py baseline") == 1
assert wf.count("scripts/verify_waf_tmdb_access.py") == 1

print("Tailscale residential WAF workflow contract passed")

# The GitHub OIDC claims log is advisory. Intermittent GitHub-hosted 503s
# must never abort 10-provider WAF cohorts before independent HTTP/OkHttp
# probes. Authentication and actual residential egress remain mandatory:
# do not simulate verified exit or turn claims inspection into authority.
oidc=wf.split("- name: Inspect bounded GitHub OIDC claims",1)[1].split(
    "- name: Record nonauthoritative OIDC claims inspection outage",1)[0]
assert "id: github_oidc_observation" in oidc
assert "continue-on-error: true" in oidc
assert "timeout-minutes: 2" in oidc
assert "--retry 3 --retry-all-errors --retry-delay 2 --max-time 10" in oidc
assert "ACTIONS_ID_TOKEN_REQUEST_TOKEN" in oidc
assert "FIELD_WAF_GITHUB_OIDC_DIAGNOSTIC status=unavailable" in wf
assert "steps.github_oidc_observation.outcome == 'failure'" in wf
assert "residential_attestation=false independent_tailscale_gate=unchanged" in wf
assert wf.index("Record nonauthoritative OIDC claims inspection outage") < wf.index(
    "Reprobe persisted WAF lanes on GitHub-hosted network"
)
assert "steps.tailscale_connect.outcome == 'success'" in wf
assert "steps.select_residential_exit.outcome == 'success'" in wf
assert "verify_waf_exit_route.py verify" in wf
assert "NIAKVIO_RESIDENTIAL_EXIT_ACTIVE=1" in wf
assert "if: ${{ steps.select_residential_exit.outcome == 'success' && env.NIAKVIO_RESIDENTIAL_EXIT_ACTIVE == '1' }}" in wf

assert wf.count("--network-report provider-v3-quick-yield.json") == 2

# WAF/Tailscale is now its own explicit transport lane. Full/sharded census
# may still serialize census work, but they no longer own the canonical WAF
# latest and must not block residential qualification.
temp=(ROOT/".github/workflows/temp-current-bytes-full-provider-census.yml").read_text(encoding="utf-8")
sharded=(ROOT/".github/workflows/provider-census-sharded.yml").read_text(encoding="utf-8")
repair=(ROOT/".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
assert "provider-waf-transport-target-{0}" in wf
assert "github.run_id" in wf
assert "provider-waf-transport-main" in wf
assert "cancel-in-progress: ${{ github.event_name != 'workflow_dispatch' }}" in wf
assert "group: provider-census-waf-main" in temp
assert "cancel-in-progress: true" in temp
assert "group: provider-census-" in sharded
assert "'routine' || 'proof' }}-main" in sharded
assert "group: provider-census-waf-main" not in sharded
assert "cancel-in-progress: false" in sharded
assert "group: provider-repair-main-v3" in repair, repair[:600]
assert "cancel-in-progress: ${{ github.event_name == 'push' }}" in repair, repair[:600]
assert "workflow_dispatch:" in temp
assert "FIELD_REPAIR_CANONICAL_LEDGER_STALE" in repair
assert "FIELD_REPAIR_CANONICAL_LEDGER_SKIPPED" in repair
assert "FIELD_REPAIR_FRESH_CENSUS_DISPATCH" in repair
assert "gh workflow run temp-current-bytes-full-provider-census.yml" in repair
assert "gh workflow run provider-waf-browser-session.yml --ref main" not in temp
assert "gh workflow run provider-waf-browser-session.yml --ref main" not in sharded
assert "Prepare integrated Repair WAF/network qualification" in repair
assert "residentialExitNodeLastAttempt" in repair
assert 'replay.get("lastAttempt")' in repair
assert "if: ${{ github.ref == 'refs/heads/main' }}" in wf

# WAF evidence persistence must satisfy the main branch rule that requires the
# GitHub Actions `guard` check. Publish the evidence commit on a temporary
# automation branch, run the exact guard validation on that commit, report the
# required `guard` commit status from GitHub Actions (workflow_dispatch checks
# are not eligible for branch-rule required checks), then fast-forward main and
# remove the branch.
for permission in ("contents: write", "id-token: write", "statuses: write"):
    assert permission in wf.split("permissions:", 1)[1].split("concurrency:", 1)[0]
persist = wf.split("- name: Persist WAF evidence and refresh census transport state", 1)[1]
assert 'GH_TOKEN: ${{ github.token }}' in persist
assert 'git push origin "HEAD:refs/heads/$branch"' in persist
assert "gh workflow run" not in persist
assert "python3 tests/direct_manifest_version_bump_guard_test.py" in persist
assert 'python3 scripts/check_direct_manifest_version_bumps.py --base "$base"' in persist
assert 'gh api --method POST "repos/$GITHUB_REPOSITORY/statuses/$sha"' in persist
assert "-f state=success" in persist
assert "-f context=guard" in persist
assert "repos/$GITHUB_REPOSITORY/commits/$sha/status?per_page=100" in persist
assert 'any(.statuses[]; .context == "guard" and .state == "success")' in persist
assert 'git push origin "HEAD:refs/heads/main"' in persist
assert "if ! validate_and_report_guard \"$branch\" \"$sha\"; then" in persist
assert "FIELD_WAF_PERSIST_GUARD_VALIDATE" in persist
assert "FIELD_WAF_PERSIST_GUARD_STATUS_REPORTED" in persist
assert "FIELD_WAF_PERSIST_MAIN_PUSHED" in persist
assert "FIELD_WAF_PERSIST_SCOPE_REJECTED" in persist
assert "automation/provider-waf-browser-session-latest.json|automation/provider-census-status.json|automation/provider-repair-batch-plan-latest.json|automation/provider-execution-plan-latest.json|automation/provider-brain-recovery-coverage.json|PROVIDER_CENSUS_STATUS.md" in persist
assert "scripts/build_provider_execution_plan.py" in persist
assert "scripts/build_brain_recovery_coverage.py" in persist
assert "git fetch origin main" in persist
assert "git reset --hard FETCH_HEAD" in persist
assert 'git push origin HEAD:main' not in wf
branch_push = persist.index('git push origin "HEAD:refs/heads/$branch"')
guard_call = persist.index('if ! validate_and_report_guard "$branch" "$sha"; then')
main_push = persist.index('git push origin "HEAD:refs/heads/main"')
assert branch_push < guard_call < main_push
assert 'gh api --method POST "repos/$GITHUB_REPOSITORY/statuses/$sha"' in persist[
    persist.index("validate_and_report_guard() {"):persist.index("persist_through_guarded_branch() {")
]
assert "providers/" not in persist

assert "FIELD_REPAIR_SUPERSEDED_EARLY" in repair

# WAF remains explicit: manual or a dedicated trigger-file push only. Ordinary
# repository pushes still cannot start transport qualification.
assert "workflow_dispatch:" in wf
header=wf.split("permissions:",1)[0]
assert "\n  push:" in header
assert "'.github/triggers/provider-waf-browser-session'" in header

# A Repair run may survive concurrent evidence/docs state commits only when the
# committed-only materialization classifier proves zero provider input drift.
# Provider/Core drift remains fail-closed.
assert "repair-early-concurrent-scope.json" in repair
assert '--committed-only' in repair
assert 'FIELD_REPAIR_SUPERSEDED_EARLY neutral=true mode=none' in repair
assert 'FIELD_REPAIR_SUPERSEDED_EARLY neutral=false mode=$provider_drift_mode' in repair

#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / ".github/triggers/nuvio-client-lab.json").read_text(encoding="utf-8"))
SCRIPT = ROOT / "scripts/rank_provider_portfolio.cjs"
SCRIPT_SOURCE = SCRIPT.read_text(encoding="utf-8")
POLICY = json.loads((ROOT / ".github/provider-portfolio-policy.json").read_text(encoding="utf-8"))
WORKFLOW_GATE = (ROOT / ".github/workflows/github-actions-gate.yml").read_text(encoding="utf-8")

MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
ACTIVE_PROVIDER = next(
    str(row.get("id") or "").strip().casefold()
    for row in MANIFEST.get("scrapers") or []
    if isinstance(row, dict)
    and row.get("enabled") is not False
    and str(row.get("id") or "").strip()
)


def b64(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def emit(log: list[str], client: str, fixture_slug: str, provider: str, title: str, duration_seconds: int, *, source_tmdb_id: str | None = None) -> None:
    identity_fields = (
        f" identity_authority64={b64('provider-source-catalogue-id-v1')} identity_tmdb64={b64(source_tmdb_id)}"
        if source_tmdb_id else ""
    )
    log.append(
        "FIELD_NATIVE_RESULT "
        f"client={client} fixture={fixture_slug} provider64={b64(provider)} enabled=true duration_ms=2500 count=1"
    )
    log.append(
        "FIELD_NATIVE_ROW "
        f"client={client} fixture={fixture_slug} provider64={b64(provider)} index=0 "
        f"host64={b64('media.example')} media_hint64={b64('master.m3u8')} "
        f"title64={b64(title)} name64={b64(provider)} quality64={b64('1080p')} language64={b64('fr')} type64={b64('hls')}{identity_fields}"
    )
    log.append(
        "FIELD_NATIVE_TRANSPORT "
        f"client={client} fixture={fixture_slug} provider64={b64(provider)} state=ok kind=hls status=200 "
        f"content_type64={b64('application/vnd.apple.mpegurl')} extm3u=true duration_seconds={duration_seconds} "
        f"host64={b64('media.example')} media_hint64={b64('master.m3u8')}"
    )


with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    lines: list[str] = []
    for row in CONFIG["fixtures"]:
        fixture = row["fixture"]
        duration = int(fixture.get("expectedDurationMinutes") or 1) * 60
        for client in ("desktop", "mobile", "tv"):
            emit(lines, client, row["slug"], ACTIVE_PROVIDER, fixture["title"], duration)
            # Only a source-owned *catalogue ID* mismatch proves wrong content.
            # A translated/incorrect title alone must never convict a provider.
            wrong_tmdb = str(int(fixture["tmdbId"]) + 100000) if fixture.get("tmdbId") else None
            emit(lines, client, row["slug"], "1shows", "Ben 10 Ultimate Alien", duration,
                 source_tmdb_id=wrong_tmdb)
            # A provider with correct content but a native runtime defect is a
            # repair target, not an unsafe-content quarantine candidate.
            emit(lines, client, row["slug"], "runtime-flaky", fixture["title"], duration)
    lines.append(
        "FIELD_NATIVE_ERROR "
        f"client=tv fixture=mon-ninja-et-moi-3 provider64={b64('runtime-flaky')} error64={b64('native bridge timeout')}"
    )
    (tmp_path / "desktop-native-corpus-synthetic.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    output = tmp_path / "portfolio.json"
    result = subprocess.run(
        ["node", str(SCRIPT), "--dir", str(tmp_path), "--output", str(output)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    data = json.loads(output.read_text(encoding="utf-8"))
    providers = {row["provider"]: row for row in data["providers"]}

    assert providers[ACTIVE_PROVIDER]["qualityEligible"] is True, providers[ACTIVE_PROVIDER]
    assert providers[ACTIVE_PROVIDER]["recommendation"] == "active_core", providers[ACTIVE_PROVIDER]
    assert providers[ACTIVE_PROVIDER]["catalogueCoverageRate"] == 1, providers[ACTIVE_PROVIDER]
    assert providers[ACTIVE_PROVIDER]["crossPlatformFixtureRate"] == 1, providers[ACTIVE_PROVIDER]
    assert providers[ACTIVE_PROVIDER]["streamRowCount"] > 0, providers[ACTIVE_PROVIDER]
    assert 85 <= providers[ACTIVE_PROVIDER]["meanStreamScore"] <= 90, providers[ACTIVE_PROVIDER]["meanStreamScore"]
    assert POLICY["score_weights"]["catalogue_coverage"] == 50
    assert POLICY["score_weights"]["mean_stream_score"] == 20
    assert sum(int(value) for value in POLICY["score_weights"].values()) == 100

    assert providers["1shows"]["identityContradictions"] > 0, providers["1shows"]
    assert providers["1shows"]["contentSafetyEligible"] is False, providers["1shows"]
    assert providers["1shows"]["safetyEligible"] is False, providers["1shows"]
    assert providers["1shows"]["recommendation"] == "quarantine_unsafe", providers["1shows"]
    assert "1shows" not in data["selected"], data["selected"]

    # A title is not a universal identifier. Even a completely different title
    # is inconclusive unless a trusted source-owned ID contradicts the fixture.
    title_only_probe = subprocess.run(
        ["node", "-e", (
            "const {compareCatalogueIdentity}=require('./scripts/canonical_media_identity.cjs');"
            "const result=compareCatalogueIdentity({title:'Different work'},"
            "{tmdbId:'157336',title:'Interstellar'});"
            "if(result.status!=='unknown')process.exit(1);"
        )], cwd=ROOT, text=True, capture_output=True, check=False,
    )
    assert title_only_probe.returncode == 0, title_only_probe.stderr

    flaky = providers["runtime-flaky"]
    assert flaky["identityContradictions"] == 0, flaky
    assert flaky["contentSafetyEligible"] is True, flaky
    assert flaky["safetyEligible"] is True, flaky
    assert flaky["nativeReliabilityEligible"] is False, flaky
    assert flaky["runtimeErrors"] == 1, flaky
    assert flaky["qualityEligible"] is False, flaky
    assert flaky["recommendation"] == "repair_runtime_or_transport", flaky
    assert "runtime-flaky" not in data["selected"], data["selected"]

    # Portfolio capacity is projection-based: 60 Global + 60 France.
    # Overlap satisfies both projections once; there is no 120-unique target.
    portfolio_policy = POLICY["portfolio"]
    assert "target_unique_active" not in portfolio_policy
    assert "minimum_vf_unique" not in portfolio_policy
    assert portfolio_policy["unique_active_semantics"] == "derived_union_of_global_and_france_targets"
    assert int(portfolio_policy["target_global_active"]) == 60
    assert int(portfolio_policy["target_france_active"]) == 60
    normal_max = int(portfolio_policy["normal_max_unique_active"])
    hard_max = int(portfolio_policy["hard_max_unique_active"])
    assert normal_max == 120
    assert hard_max == 120
    assert "target_unique_active" not in SCRIPT_SOURCE
    assert "ensure((r) => manifestMap.has(r.provider), targetGlobal)" in SCRIPT_SOURCE
    assert "ensure((r) => r.vf, targetFrance)" in SCRIPT_SOURCE
    assert data["targetGlobal"] == 60
    assert data["targetFrance"] == 60
    assert data["recommendedActive"] <= hard_max
    assert data["recommendedGlobal"] <= 60
    assert data["recommendedFrance"] <= 60
    assert POLICY["coverage_preservation"]["allow_active_above_normal_max_when_needed"] is True
    assert POLICY["coverage_preservation"]["never_delete_for_redundancy_without_coverage_evidence"] is True
    assert POLICY["coverage_preservation"]["repair_before_retire_when_unique_or_vf"] is True

    # The six-work native corpus is a strong regression/runtime gate, not enough
    # evidence by itself to retire a provider with potentially unique catalogue.
    retirement = POLICY["retirement_guard"]
    assert retirement["portfolio_ranking_is_advisory"] is True
    assert retirement["automatic_deactivation_from_portfolio"] is False
    assert retirement["require_broad_catalogue_evidence_before_redundancy_deactivation"] is True
    assert int(retirement["minimum_breadth_fixtures_before_redundancy_deactivation"]) >= 20
    assert retirement["require_no_unique_fixture_coverage"] is True
    assert retirement["require_no_unique_vf_fixture_coverage"] is True
    assert retirement["runtime_or_transport_failure_means_repair_not_unsafe"] is True

for required in (
    '".github/provider-portfolio-policy.json"',
    '"tests/provider_portfolio_ranking_test.py"',
    '"tests/provider_coverage_preservation_test.py"',
    "python3 tests/provider_portfolio_ranking_test.py",
    "python3 tests/provider_coverage_preservation_test.py",
):
    assert required in WORKFLOW_GATE, required

print("provider portfolio quality-first ranking tests passed")

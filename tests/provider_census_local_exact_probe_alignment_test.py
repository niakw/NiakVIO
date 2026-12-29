#!/usr/bin/env python3
"""Keep PROVIDER_CENSUS_STATUS.md aligned with the durable local probe report."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "automation" / "provider-census-local-exact-probe-latest.json"
DOC = ROOT / "PROVIDER_CENSUS_LOCAL_EXACT_PROBE.md"
RENDERER = ROOT / "scripts" / "render_provider_census_status.py"


def main() -> int:
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    doc = DOC.read_text(encoding="utf-8")
    provenance = report.get("provenance") or {}

    assert provenance.get("isOfficialTmdbCensus") is False
    assert provenance.get("sourceOfTruth") == "automation/provider-census-local-exact-probe-latest.json"
    assert provenance.get("officialTmdbCensusSource") == "automation/provider-census-status.json"
    assert re.fullmatch(r"[0-9a-f]{40}", str(provenance.get("sourceSha") or ""))

    rows = report.get("rows") or []
    row_providers = {str(row.get("provider_id") or "").casefold() for row in rows if isinstance(row, dict)}
    declared_providers = {str(provider).casefold() for provider in report.get("selected_providers") or []}
    playable = {str(provider).casefold() for provider in report.get("playable_providers") or []}
    failed = {str(provider).casefold() for provider in report.get("failed_providers") or []}
    active_providers = set()
    for manifest_path in ("manifest.json", "vf/manifest.json", "no-anime/manifest.json", "vf-no-anime/manifest.json"):
        manifest = json.loads((ROOT / manifest_path).read_text(encoding="utf-8"))
        for scraper in manifest.get("scrapers") or []:
            if isinstance(scraper, dict) and scraper.get("enabled") is not False and str(scraper.get("id") or "").strip():
                active_providers.add(str(scraper["id"]).strip().casefold())
    assert len(active_providers) == 65, active_providers
    assert "animeonsen" not in active_providers and "dulourd" not in active_providers
    assert row_providers == declared_providers == active_providers
    assert report.get("provider_count") == len(declared_providers) == 65
    assert report.get("resolved_scope") == "all-active-65"
    assert not failed and not (report.get("failed_providers") or [])
    assert playable == declared_providers
    assert len(playable) == report.get("playable_provider_count") == 65
    assert report.get("task_count") == len(rows) == 141
    provenance_counts = provenance.get("counts") if isinstance(provenance.get("counts"), dict) else {}
    assert provenance_counts.get("active") == 65
    assert provenance_counts.get("fullOk") == len(playable)
    assert provenance_counts.get("failed") == 0

    assert "Résultat local — probe exact local" in doc
    assert "Ce n'est pas le census TMDB officiel" in doc
    assert f"**🟢 {len(playable)} FULL OK" in doc
    assert f"across **{len(declared_providers)} providers**" in doc
    assert "`automation/provider-census-local-exact-probe-latest.json`" in doc
    assert "`automation/provider-census-status.json`" in doc
    assert "/tmp/" not in doc

    failure_heading = "## Échecs du census réel — 0/65"
    assert failure_heading in doc
    failure_section = doc.split(failure_heading, 1)[1].split("Providers avec au moins un flux lisible", 1)[0]
    documented_failed = {
        match.group(1)
        for line in failure_section.splitlines()
        if line.startswith("| **")
        for match in [re.match(r"\|\s*\*\*(.+?)\*\*\s*\|", line)]
        if match
    }
    assert not documented_failed
    assert "Aucun échec" in failure_section
    documented_playable = {
        name for name in re.findall(r"`([^`]+)`", doc.split("Providers avec au moins un flux lisible", 1)[1].split("\n", 1)[0])
    }
    assert documented_playable == playable

    assert "animeonsen" not in row_providers and "dulourd" not in row_providers
    blocked_items = [item for item in (provenance.get("blockedProviders") or []) if isinstance(item, dict)]
    blocked_ids = {str(item.get("provider") or "").strip().casefold() for item in blocked_items if str(item.get("provider") or "").strip()}
    assert blocked_ids == {"animeonsen", "dulourd"}, blocked_ids
    assert set(provenance.get("retiredProviders") or []) == {"animeonsen", "dulourd"}
    for item in blocked_items:
        assert str(item.get("reason") or "").strip()
        assert str(item.get("evidence") or "").strip()
        assert str(item.get("status") or "") == "archived-provider-old"
        assert "provider-old" in str(item.get("decision") or "").casefold()
        assert "sans contournement" in str(item.get("decision") or "").casefold()
    blockers_heading = "## Blocages documentés — sans contournement"
    assert blockers_heading in doc
    blockers_section = doc.split(blockers_heading, 1)[1].split("Source de vérité durable", 1)[0]
    assert "provider-old" in blockers_section
    for provider in blocked_ids:
        assert f"| **{provider}** |" in blockers_section, blockers_section
    animeonsen_block = next(line for line in blockers_section.splitlines() if line.startswith("| **animeonsen** |"))
    dulourd_block = next(line for line in blockers_section.splitlines() if line.startswith("| **dulourd** |"))
    assert "DASH" in animeonsen_block and "MPD" in animeonsen_block, animeonsen_block
    assert "media_observation.cjs" in animeonsen_block, animeonsen_block
    assert "Turnstile" in dulourd_block and "600010" in dulourd_block, dulourd_block
    assert "403" in dulourd_block, dulourd_block
    assert "sans contournement" in doc.casefold()

    command = [
        sys.executable,
        str(RENDERER),
        "automation/provider-census-local-exact-probe-latest.json",
        "--local-exact-probe",
        "--output",
        str(DOC),
        "--check",
    ]
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "PROVIDER_CENSUS_STATUS_ALIGNED" in proc.stdout
    assert "scripts/render_provider_census_status.py automation/provider-census-local-exact-probe-latest.json --local-exact-probe --output PROVIDER_CENSUS_LOCAL_EXACT_PROBE.md" in doc

    print("provider census local exact-probe document/source alignment passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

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
DOC = ROOT / "PROVIDER_CENSUS_STATUS.md"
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
    assert row_providers == declared_providers
    assert report.get("provider_count") == len(declared_providers) == 67
    assert playable.isdisjoint(failed)
    assert playable | failed == declared_providers
    assert len(playable) == report.get("playable_provider_count")
    assert len(failed) == len(report.get("failed_providers") or [])
    assert len(playable) + len(failed) == 67
    provenance_counts = provenance.get("counts") if isinstance(provenance.get("counts"), dict) else {}
    assert provenance_counts.get("active") == 67
    assert provenance_counts.get("fullOk") == len(playable)
    assert provenance_counts.get("failed") == len(failed)

    assert "Résultat local — probe exact local" in doc
    assert "Ce n'est pas le census TMDB officiel" in doc
    assert f"**🟢 {len(playable)} FULL OK" in doc
    assert f"across **{len(declared_providers)} providers**" in doc
    assert "`automation/provider-census-local-exact-probe-latest.json`" in doc
    assert "`automation/provider-census-status.json`" in doc
    assert "/tmp/" not in doc

    failure_heading = f"## Échecs du census réel — {len(failed)}/{len(declared_providers)}"
    assert failure_heading in doc
    failure_section = doc.split(failure_heading, 1)[1].split("Providers avec au moins un flux lisible", 1)[0]
    documented_failed = {
        match.group(1)
        for line in failure_section.splitlines()
        if line.startswith("| **")
        for match in [re.match(r"\|\s*\*\*(.+?)\*\*\s*\|", line)]
        if match
    }
    assert documented_failed == failed
    documented_playable = {
        name for name in re.findall(r"`([^`]+)`", doc.split("Providers avec au moins un flux lisible", 1)[1].split("\n", 1)[0])
    }
    assert documented_playable == playable

    command = [
        sys.executable,
        str(RENDERER),
        "automation/provider-census-local-exact-probe-latest.json",
        "--local-exact-probe",
        "--check",
    ]
    proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    assert "PROVIDER_CENSUS_STATUS_ALIGNED" in proc.stdout
    assert "scripts/render_provider_census_status.py automation/provider-census-local-exact-probe-latest.json --local-exact-probe" in doc

    print("provider census local exact-probe document/source alignment passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

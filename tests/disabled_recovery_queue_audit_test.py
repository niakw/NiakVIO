#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import audit_disabled_recovery_queue as audit_module


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def queue_row(provider: str, asset: str, digest: str, *, eligible: bool = True) -> dict:
    return {
        "provider": provider,
        "family": "test",
        "disabledReason": "test",
        "disabledAt": "2026-12-25",
        "purgeAfter": "2027-01-01",
        "scopes": ["global"],
        "asset": asset,
        "assetSha256": digest,
        "lastCensusStatus": "DISABLED",
        "lastDominantIssue": "timeout×2",
        "lastLaneVerdicts": ["movie=timeout"],
        "brainLabEligible": eligible,
        "productionExecutionAllowed": False,
        "publicationAllowed": False,
    }


real = audit_module.audit(ROOT)
assert real["readOnly"] is True
for key in ("proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority"):
    assert real[key] is False, key
summary = real["summary"]
assert summary["queueCount"] == 24, summary
assert summary["classificationCounts"] == {
    "current_disabled_catalog": 0,
    "historical_asset_only": 24,
    "needs_repair_or_retire": 0,
}, summary
assert summary["validAssetCount"] == 24, summary
assert summary["missingAssetCount"] == 0 and summary["shaMismatchCount"] == 0, summary
assert summary["observedCount"] == 6, summary
assert summary["unobservedCount"] == 18, summary
assert summary["observedProviders"] == ["allwish", "coflix", "moviesmod", "vidfast", "vostfree", "wookafr"], summary
assert summary["presentInCatalogCount"] == 0
assert summary["presentInManifestCount"] == 0
assert summary["presentInVfManifestCount"] == 0
assert summary["lifecycleCounts"] == {"disabled": 0, "archived": 24, "absent": 0}, summary
assert sum(summary["causeCounts"].values()) == 24, summary
assert sum(summary["rawIssueCounts"].values()) == 24, summary
assert summary["causeCounts"].get("timeout") == 3, summary["causeCounts"]
assert "×" not in " ".join(summary["causeCounts"])

providers = {row["provider"]: row for row in real["providers"]}
assert len(providers) == 24
for row in providers.values():
    assert row["classification"] == "historical_asset_only", row
    assert row["asset"]["exists"] is True and row["asset"]["shaMatches"] is True, row
    assert row["presence"]["lifecycle"] is True, row
    assert row["presence"]["lifecycleState"] == "archived", row
    assert row["presence"]["currentDisabledLifecycle"] is False, row
    assert row["brainLabEligible"] is True, row
    if row["observed"]:
        assert row["nextAction"] == "review_observed_history_then_retire_or_reobserve", row
    else:
        assert row["nextAction"] == "bounded_observation_only_or_retire", row
assert providers["wookafr"]["observed"] is True
assert providers["wookafr"]["latestObservation"]["runId"] == "51826159881"
assert providers["wookafr"]["latestObservation"]["disposition"] == "bounded_learning_repair"
assert providers["wookafr"]["latestObservation"]["learningLaunched"] is True
assert providers["allwish"]["latestObservation"]["runId"] == "51816152141"
assert providers["moviesmod"]["latestObservation"]["runId"] == "51822928358"
assert providers["moviesmod"]["latestObservation"]["disposition"] == "transport_inconclusive_replay"
assert providers["coflix"]["latestObservation"]["runId"] == "51826159844"
assert providers["coflix"]["latestObservation"]["disposition"] == "transport_inconclusive_replay"
assert providers["vostfree"]["latestObservation"]["runId"] == "51826159933"
assert providers["vostfree"]["latestObservation"]["disposition"] == "transport_inconclusive_replay"
assert providers["vidfast"]["latestObservation"]["runId"] == "51826160064"
assert providers["vidfast"]["latestObservation"]["disposition"] == "transport_inconclusive_replay"
assert providers["4khdhub"]["observed"] is False and providers["4khdhub"]["latestObservation"] is None

recorded = json.loads((ROOT / "automation/disabled-recovery-queue-audit.json").read_text(encoding="utf-8"))
assert recorded == real
markdown = audit_module.render_markdown(real)
assert markdown == (ROOT / "docs/DISABLED_RECOVERY_QUEUE_AUDIT_2026-12-25.md").read_text(encoding="utf-8")
assert "historical_asset_only" in markdown and "`historical_asset_only` : 24" in markdown
assert "Aucune entrée n'est modifiée" in markdown

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "provider-disabled").mkdir()
    good = b"console.log('disabled static knowledge');\n"
    (root / "provider-disabled/cur--nuvio--good.js").write_bytes(good)
    (root / "provider-disabled/hist--nuvio--good.js").write_bytes(good)
    (root / "provider-disabled/drift--nuvio--good.js").write_bytes(b"different bytes")
    import hashlib
    good_sha = hashlib.sha256(good).hexdigest()
    write(root / "automation/provider-disabled-recovery-queue.json", {
        "schemaVersion": 1,
        "authority": "test",
        "proofAuthority": False,
        "executionAuthority": False,
        "publicationAuthority": False,
        "eligibleCount": 5,
        "providers": [
            queue_row("cur", "provider-disabled/cur--nuvio--good.js", good_sha),
            queue_row("hist", "provider-disabled/hist--nuvio--good.js", good_sha),
            queue_row("missing", "provider-disabled/missing.js", good_sha),
            queue_row("drift", "provider-disabled/drift--nuvio--good.js", good_sha),
            queue_row("ineligible", "provider-disabled/hist--nuvio--good.js", good_sha, eligible=False),
        ],
    })
    write(root / "provider_catalog.json", {
        "providers": [{
            "canonicalId": "cur",
            "scraper": {
                "id": "cur",
                "enabled": False,
                "filename": "provider-disabled/cur--nuvio--good.js",
            },
        }]
    })
    write(root / "manifest.json", {"scrapers": [{"id": "active", "enabled": True, "filename": "providers/active.js"}]})
    write(root / "vf/manifest.json", {"scrapers": []})
    write(root / "PROVENANCE.json", {"providers": {}})
    write(root / "automation/provider-disabled-lifecycle.json", {"disabled": {}, "archived": {}})
    write(root / "automation/disabled-recovery-observations.json", {
        "schemaVersion": 1,
        "authority": "test",
        "proofAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "observations": [{
            "provider": "hist",
            "runId": "100",
            "sourceCommit": "a" * 40,
            "healthStatus": "healthy",
            "disposition": "identity_inconclusive_replay",
            "learningLaunched": False,
        }],
    })

    synthetic = audit_module.audit(root)
    assert synthetic["summary"]["classificationCounts"] == {
        "current_disabled_catalog": 1,
        "historical_asset_only": 1,
        "needs_repair_or_retire": 3,
    }, synthetic["summary"]
    assert synthetic["summary"]["observedCount"] == 1
    rows = {row["provider"]: row for row in synthetic["providers"]}
    assert rows["cur"]["classification"] == "current_disabled_catalog"
    assert rows["cur"]["nextAction"] == "schedule_bounded_current_disabled_observation"
    assert rows["hist"]["classification"] == "historical_asset_only"
    assert rows["hist"]["nextAction"] == "review_observed_history_then_retire_or_reobserve"
    assert rows["missing"]["classification"] == "needs_repair_or_retire"
    assert "asset_missing" in rows["missing"]["reasons"]
    assert rows["drift"]["classification"] == "needs_repair_or_retire"
    assert "asset_sha_mismatch" in rows["drift"]["reasons"]
    assert rows["ineligible"]["classification"] == "needs_repair_or_retire"
    assert "brain_lab_ineligible" in rows["ineligible"]["reasons"]

    queue_path = root / "automation/provider-disabled-recovery-queue.json"
    unsafe = json.loads(queue_path.read_text(encoding="utf-8"))
    unsafe["publicationAuthority"] = True
    write(queue_path, unsafe)
    try:
        audit_module.audit(root)
    except ValueError as exc:
        assert "unsafe publicationAuthority" in str(exc), exc
    else:
        raise AssertionError("unsafe queue publication authority was accepted")

    unsafe = json.loads(queue_path.read_text(encoding="utf-8"))
    unsafe["publicationAuthority"] = False
    unsafe["providers"][0]["productionExecutionAllowed"] = True
    write(queue_path, unsafe)
    try:
        audit_module.audit(root)
    except ValueError as exc:
        assert "unsafe productionExecutionAllowed" in str(exc), exc
    else:
        raise AssertionError("unsafe row production authority was accepted")

    json_out = root / "out/audit.json"
    md_out = root / "out/audit.md"
    env = dict(os.environ)
    # The synthetic queue is intentionally left unsafe; generate the real repo output via CLI.
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/audit_disabled_recovery_queue.py"),
            "--root",
            str(ROOT),
            "--json-output",
            str(json_out),
            "--markdown-output",
            str(md_out),
        ],
        check=True,
        cwd=ROOT,
        env=env,
    )
    assert json.loads(json_out.read_text(encoding="utf-8")) == real
    assert md_out.read_text(encoding="utf-8") == markdown

print("Disabled recovery queue audit tests passed")

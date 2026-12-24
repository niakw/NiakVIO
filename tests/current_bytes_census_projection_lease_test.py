#!/usr/bin/env python3
"""Lease tests use real temp Git commits; they never modify production artifacts."""
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("census_lease", ROOT / "scripts/validate_census_concurrent_publication.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, stderr=subprocess.PIPE, text=True).strip()


def write(root, path, value):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(value) if isinstance(value, dict) else value, encoding="utf-8")


def commit(root, msg):
    git(root, "add", ".")
    git(root, "commit", "-qm", msg)
    return git(root, "rev-parse", "HEAD")


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    git(root, "init", "-q")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "Census Test")
    status = {
        "runId": "123-post-repair-candidate", "triggerSha": "a" * 40,
        "counts": {"FULL OK": 1, "PROVIDER JS BROKEN": 1},
        "repairQueue": ["mixed"],
        "providers": [{"provider": "green", "status": "FULL OK",
                       "currentVerifiedLanes": ["movie"], "latestLaneVerdicts": ["movie=OK"]},
                      {"provider": "mixed", "status": "PROVIDER JS BROKEN",
                       "currentVerifiedLanes": [], "mediaResponseTier": "PARTIAL OK",
                       "latestLaneVerdicts": ["movie=playable_unverified/provider_returned_streams"]}],
    }
    write(root, "automation/provider-census-status.json", status)
    write(root, "PROVIDER_CENSUS_STATUS.md", "initial\n")
    write(root, "providers/demo.js", "module.exports={};\n")
    write(root, "ARCHITECTURE.md", "source\n")
    handoff = {
        "schemaVersion": 1, "policy": "diagnostic-only",
        "providerCount": 1, "publicationAllowed": False,
        "providers": {"mixed": {
            "owner": "LEARN", "status": "pending",
            "reason": "target-not-verified", "publicationAllowed": False,
            "repairObservations": 2, "lastRepairRunId": "123",
        }},
    }
    write(root, mod.LEARN_HANDOFF, handoff)

    base = commit(root, "source")
    assert mod.check(root, base, base) == (False, "no-concurrent-diff")
    updated = json.loads(json.dumps(status))
    updated["mediaEvidence"] = {"mediaResponseFullOkCount": 1, "mediaResponsePartialOkCount": 1}
    updated["providers"][1]["mediaPositiveLanes"] = ["movie"]
    write(root, "automation/provider-census-status.json", updated)
    write(root, "PROVIDER_CENSUS_STATUS.md", "projected\n")
    display = commit(root, "display-only")
    assert mod.check(root, base, display) == (True, "safe-display-only-concurrent-commit")
    # Repair/LEARN is allowed to persist non-publishing negative observations
    # while the exact provider bytes are being tested. This must not evict
    # that valid source-pinned census. It remains a fail-closed exception.
    later_learning = json.loads(json.dumps(handoff))
    later_learning["providers"]["mixed"]["repairObservations"] = 3
    later_learning["providers"]["mixed"]["lastRepairRunId"] = "124"
    write(root, mod.LEARN_HANDOFF, later_learning)
    learn = commit(root, "LEARN-only diagnostic update")
    assert mod.check(root, base, learn) == (
        True, "safe-display-only-concurrent-commit")

    for bad in (
        {"publicationAllowed": True},
        {"providerCount": 9999},
    ):
        altered = json.loads(json.dumps(later_learning))
        altered.update(bad)
        write(root, mod.LEARN_HANDOFF, altered)
        unsafe = commit(root, "untrusted LEARN top authority")
        assert mod.check(root, base, unsafe) == (
            False, "learning-handoff-authority-changed")
        git(root, "reset", "--hard", learn)

    for bad in (
        {"publicationAllowed": True},
        {"owner": "REPAIR"},
        {"status": "accepted"},
        {"reason": "unsafe-publish"},
    ):
        altered = json.loads(json.dumps(later_learning))
        altered["providers"]["mixed"].update(bad)
        write(root, mod.LEARN_HANDOFF, altered)
        unsafe = commit(root, "untrusted LEARN row authority")
        assert mod.check(root, base, unsafe) == (
            False, "learning-handoff-authority-changed")
        git(root, "reset", "--hard", learn)

    git(root, "reset", "--hard", display)
    broken = json.loads(json.dumps(updated))
    broken["providers"][1]["status"] = "PARTIAL OK"
    write(root, "automation/provider-census-status.json", broken)
    changed_status = commit(root, "illicit strict status promotion")
    assert mod.check(root, base, changed_status) == (
        False, "census-source-or-diagnostic-authority-changed")
    git(root, "reset", "--hard", display)
    write(root, "providers/demo.js", "module.exports={getStreams:()=>[]};\n")
    changed_code = commit(root, "changed code")
    assert mod.check(root, base, changed_code) == (
        False, "executable-or-provider-source-changed")
    git(root, "reset", "--hard", display)
    write(root, "ARCHITECTURE.md", "documentation only\n")
    doc = commit(root, "documentation")
    assert mod.check(root, base, doc) == (True, "safe-display-only-concurrent-commit")
    assert not mod.check(root, doc, base)[0]
    # Routine derived evidence bots must not evict a valid source-pinned census.
    git(root, "reset", "--hard", base)
    write(root, "automation/PROVIDER-HISTORY-MATRIX.md", "matrix\n")
    write(root, "automation/provider-history-matrix.json", {"schemaVersion": 3})
    write(root, "availability-report.json", {"generatedAt": "2026-12-24T19:00:00Z"})
    write(root, "availability-history.json", {"entries": []})
    evidence = commit(root, "derived evidence refresh")
    assert mod.check(root, base, evidence) == (
        True, "safe-display-only-concurrent-commit")
    assert not mod.check(root, evidence, base)[0]
print("FIELD_CENSUS_PERSIST_LEASE_TEST passed=true display_only=true strict_diagnosis_protected=true")

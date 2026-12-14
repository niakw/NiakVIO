#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/import_completed_remat_qualification.py"
spec = importlib.util.spec_from_file_location("remat_qualification", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / "providers").mkdir()
    first = b"ProviderBase generated executable v1"
    before = b"Prior published JS"
    candidate = root / "providers" / "sample-generated.js"
    candidate.write_bytes(first)
    digest = hashlib.sha256(first).hexdigest()
    old = hashlib.sha256(before).hexdigest()
    summary = {
        "schemaVersion": 1,
        "publicationAllowed": False,
        "candidateProgramReplayPerformed": False,
        "sourceCensusRunId": "49398902805",
        "sourceCensusSha": "a" * 40,
        "selectedProviders": ["sample", "unverified"],
        "changedByteProviders": ["sample"],
        "before": {"sample": {"sha256": old}},
        "after": {"sample": {"sha256": digest, "filename": "providers/sample-generated.js"}},
        "statusesAfterRemat": {"sample": "FULL OK", "unverified": "FULL OK"},
    }
    retest = {"verified_providers": ["sample"]}
    def attempt(s=summary, t=retest, *, source_run="49404157057", source_sha="b"*40):
        return mod.eligible_rows(s, t, root, source_run, source_sha)

    valid = attempt()
    assert len(valid) == 1, valid
    record = valid[0]
    assert record["providerId"] == "sample" and record["candidateJsSha256"] == digest
    assert record["publishedBaselineSha256"] == old
    assert record["officialNativeExecutionProven"] is False
    assert record["generatedByBrainProgram"] is False
    assert record["publicationAuthority"] is False

    persisted = mod.merged_ledger({}, valid)
    repeated = mod.merged_ledger(persisted, valid)
    assert repeated == persisted
    assert repeated["rowCount"] == 1
    assert "http" not in json.dumps(repeated).casefold()

    # Real mixed-source cohorts can pass a source quick-yield gate while other
    # providers fail. A status "FULL OK" alone must never create a witness.
    assert attempt(t={"verified_providers": []}) == []
    assert attempt(s={**summary, "changedByteProviders": []}) == []
    assert attempt(s={**summary, "statusesAfterRemat": {"sample": "PARTIAL OK"}}) == []

    for changes in (
        {"publicationAllowed": True},
        {"candidateProgramReplayPerformed": True},
        {"sourceCensusSha": ""},
        {"selectedProviders": ["sample", "SAMPLE"]},
        {"after": {"sample": {"sha256": "f" * 64, "filename": "providers/sample-generated.js"}}},
        {"after": {"sample": {"sha256": digest, "filename": "../unsafe.js"}}},
        {"after": {"sample": {"sha256": digest, "filename": "https://unsafe.test/code.js"}}},
        {"before": {"sample": {"sha256": digest}}},
    ):
        try:
            attempt(s={**summary, **changes})
        except (ValueError, FileNotFoundError):
            pass
        else:
            raise AssertionError(f"untrusted positive Remat lineage was accepted: {list(changes)}")
    candidate.write_bytes(b"tampered candidate")
    try:
        attempt()
    except ValueError:
        pass
    else:
        raise AssertionError("tampered archived JS received positive authority")

    for forged in (
        {"publicationAuthority": True},
        {"nativePlaybackAuthority": True},
        {"providerMutationAuthority": True},
        {"officialNativeExecutionProven": True},
        {"candidateJsSha256": "not-a-digest"},
    ):
        try:
            mod.merged_ledger({}, [{**record, **forged}])
        except ValueError:
            pass
        else:
            raise AssertionError(f"forged qualification got authority: {forged}")

workflow = (ROOT / ".github/workflows/provider-repair-learn-handoff.yml").read_text(encoding="utf-8")
assert "scripts/import_completed_remat_qualification.py" in workflow
assert "tests/remat_positive_candidate_qualification_test.py" in workflow
assert "automation/provider-remat-qualified-candidates.json" in workflow
assert "steps.source.outputs.source_sha" in workflow
assert "steps.source.outputs.source_workflow == 'PROVIDERS - Remat Test'" in workflow
print("Source-remat positive qualification: exact archived candidate verified, no native/publication authority")

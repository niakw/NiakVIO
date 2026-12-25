#!/usr/bin/env python3
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build_nuvio_client_contract_block_decision.py"
DECISION_PATH = ROOT / "automation/nuvio-client-contract-review-decision.json"
DOC_PATH = ROOT / "docs/NUVIO_CLIENT_CONTRACT_BLOCK_2026-12-25.md"

spec = importlib.util.spec_from_file_location("nuvio_block", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)

config = json.loads((ROOT / "automation/nuvio-client-upstreams.json").read_text(encoding="utf-8"))
sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
states = sources["nuvio_client_compatibility"]["clients"]
synthetic_clients = {}
for client_id, cfg in config["clients"].items():
    state = states[client_id]
    synthetic_clients[client_id] = {
        "status": "contract_review_required",
        "verified_ref": cfg["verified_ref"],
        "contract_ref": state["contract_ref"],
        "accepted_ref": state["accepted_ref"],
        "current_head": "e" * 40,
        "compare_status": "ahead",
        "auto_advance_safe": False,
        "contract_changed_files": ["hard/path.kt"],
        "semantic_changed_files": ["player/Reader.kt"],
    }
report = {
    "schema_version": 4,
    "generated_at": "2026-12-25T17:09:59Z",
    "clients": synthetic_clients,
}
decision = module.build_decision(
    report, config, sources, decided_date="2026-12-25", review_date="2027-01-08"
)
assert decision["decision"] == "maintain-blocked-until-native-reader-reaudit", decision
assert decision["reviewDate"] == "2027-01-08", decision
assert decision["releaseGateAllowed"] is False
assert decision["autoAdvanceAllowed"] is False
assert decision["nativeReaderReauditCompleted"] is False
assert decision["publicationAuthority"] is False
assert decision["mutationAuthority"] is False
assert set(decision["clients"]) == set(config["clients"]), decision
for client_id, row in decision["clients"].items():
    assert row["status"] == "contract_review_required", row
    assert row["pinnedAuditRef"] == config["clients"][client_id]["verified_ref"], row
    assert row["contractRef"] == states[client_id]["contract_ref"], row
    assert row["acceptedRef"] == states[client_id]["accepted_ref"], row
    assert row["observedHead"] == "e" * 40, row
    assert row["autoAdvanceSafe"] is False, row
    assert row["hardContractChangedFileCount"] == 1, row
    assert row["semanticSensitiveChangedFileCount"] == 1, row
    assert len(row["hardContractChangedFilesDigest"]) == 64, row
    assert len(row["semanticSensitiveChangedFilesDigest"]) == 64, row
    assert row["nativeReaderReauditRequired"] is True, row

for mutate in (
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("status", "verified"),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("auto_advance_safe", True),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("verified_ref", "f" * 40),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("contract_ref", "f" * 40),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("accepted_ref", "f" * 40),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("current_head", states["nuvio-mobile"]["accepted_ref"]),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("contract_changed_files", []),
    lambda r: r["clients"]["nuvio-mobile"].__setitem__("semantic_changed_files", []),
):
    broken = copy.deepcopy(report)
    mutate(broken)
    try:
        module.build_decision(
            broken, config, sources, decided_date="2026-12-25", review_date="2027-01-08"
        )
    except ValueError:
        pass
    else:
        raise AssertionError("invalid report was accepted")

for decided, review in (("2026-12-25", "2026-12-25"), ("2026-12-25", "2026-12-24")):
    try:
        module.build_decision(
            report, config, sources, decided_date=decided, review_date=review
        )
    except ValueError:
        pass
    else:
        raise AssertionError("invalid review date was accepted")

assert DECISION_PATH.is_file(), DECISION_PATH
recorded = json.loads(DECISION_PATH.read_text(encoding="utf-8"))
assert recorded["decision"] == "maintain-blocked-until-native-reader-reaudit", recorded
assert recorded["decidedAt"] == "2026-12-25", recorded
assert recorded["reviewDate"] == "2027-01-08", recorded
assert recorded["reviewDueAt"] == "2027-01-08T00:00:00Z", recorded
assert recorded["releaseGateAllowed"] is False
assert recorded["autoAdvanceAllowed"] is False
assert recorded["nativeReaderReauditCompleted"] is False
assert recorded["auditAcceptance"] == "not-accepted", recorded
assert recorded["publicationAuthority"] is False
assert recorded["mutationAuthority"] is False
assert any(
    "CORE - Finalize Accepted Release" in value and "contract_review_required" in value
    for value in recorded["forbiddenWhileBlocked"]
), recorded["forbiddenWhileBlocked"]
assert recorded["sourceReport"]["generatedAt"] == "2026-12-25T17:09:59.769924+00:00", recorded["sourceReport"]
for client_id in ("nuvio-mobile", "nuvio-desktop", "nuvio-tv"):
    row = recorded["clients"][client_id]
    assert row["pinnedAuditRef"] == config["clients"][client_id]["verified_ref"], (client_id, row)
    assert row["contractRef"] == states[client_id]["contract_ref"], (client_id, row)
    assert row["acceptedRef"] == states[client_id]["accepted_ref"], (client_id, row)
    assert len(row["observedHead"]) == 40, (client_id, row)
    assert row["hardContractChangedFileCount"] > 0, (client_id, row)
    assert row["semanticSensitiveChangedFileCount"] > 0, (client_id, row)
    assert row["nativeReaderReauditRequired"] is True, (client_id, row)

assert DOC_PATH.is_file(), DOC_PATH
doc = DOC_PATH.read_text(encoding="utf-8")
assert "8 janvier 2027" in doc, doc
assert "maintenir le blocage" in doc, doc
assert "ré-audit native" in doc, doc
for client_id in ("nuvio-mobile", "nuvio-desktop", "nuvio-tv"):
    assert recorded["clients"][client_id]["pinnedAuditRef"] in doc, client_id
assert "automation/nuvio-client-contract-review-decision.json" in doc

print("Nuvio client contract block decision passed")

#!/usr/bin/env python3
"""Source-pinned official-TV archive versus current-byte Brain integration.

Use the actual sanitized archival source and the actual pinned Brain adapter,
never a simulated success. Historical provider bytes are diagnostic ONLY.
When current provider bytes differ, the normal adapter must exclude that old
observation from its current source. No playback or mutation authority.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain-llm" / "src"))
from niakvio_brain_llm.niakvio_adapter import (  # noqa: E402
    request_from_checkout,
    _provider_android_tv_emulator_observations,
)
from niakvio_brain_llm.routing import route_request  # noqa: E402

PROVIDER = "purstream"  # historical source-pinned diagnostic representative, not a provider override
NATIVE_RUN = "46796598068"
SOURCE_SHA = "b1353812efce409e6b4e87878874ed7e59fc78b1"
STRATEGY = "discriminate_official_tv_fetch_transport_without_provider_mutation"

pin = json.loads((ROOT / "automation/brain-pinned-source.json").read_text(encoding="utf-8"))
pin_sha = str(pin.get("sha") or "")
assert re.fullmatch(r"[a-f0-9]{40}", pin_sha)
assert pin.get("brainCiConclusion") == "success"
assert pin.get("brainSecurityConclusion") == "success"
assert pin.get("proofAuthority") is False
assert pin.get("publicationAuthority") is False
gitlink = subprocess.check_output(
    ["git", "ls-files", "-s", "brain-llm"], cwd=ROOT, text=True
).split()[1]
actual_brain = subprocess.check_output(
    ["git", "-C", str(ROOT / "brain-llm"), "rev-parse", "HEAD"], text=True
).strip()
assert pin_sha == gitlink == actual_brain, (pin_sha, gitlink, actual_brain)

manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
rows = [x for x in manifest.get("scrapers") or []
        if isinstance(x, dict) and str(x.get("id") or "").lower() == PROVIDER
        and x.get("enabled") is True]
assert len(rows) == 1
filename = str(rows[0].get("filename") or "")
assert filename.startswith("providers/") and filename.endswith(".js")
provider_path = (ROOT / filename).resolve()
assert provider_path.is_relative_to(ROOT / "providers")
digest = hashlib.sha256(provider_path.read_bytes()).hexdigest()

# Source ledger preserves the original digest; current Purstream has evolved.
# Verify the historical digest's unambiguous provenance before routing it in
# an isolated read-only request. Do NOT pass it as current bundle evidence.
ledger = json.loads((ROOT / "automation/brain-android-tv-emulator-history.json").read_text(
    encoding="utf-8"
))
original_rows = [
    row for row in ledger.get("rows", [])
    if isinstance(row, dict)
    and str(row.get("provider") or "").lower() == PROVIDER
    and row.get("nativeRunId") == NATIVE_RUN
    and row.get("sourceNiakvioSha") == SOURCE_SHA
    and row.get("manifestScope") == "manifest.json"
    and row.get("appSelected") is True
    and row.get("nativeExtractionZeroObserved") is True
    and all(row.get(flag) is False for flag in (
        "proofAuthority", "publicationAuthority",
        "nativePlaybackAuthority", "providerMutationAuthority",
    ))
]
archive_digests = {str(row.get("providerArtifactSha256") or "")
                   for row in original_rows}
assert len(archive_digests) == 1, "ambiguous or missing archived provider bytes"
archive_digest = next(iter(archive_digests))
assert re.fullmatch(r"[a-f0-9]{64}", archive_digest)
archival = _provider_android_tv_emulator_observations(
    ledger, PROVIDER,
    current_bundle_sha256=archive_digest,
    active_manifest_scopes=["manifest.json"],
)
matching = [
    row for row in archival
    if row.get("client") == "tv"
    and row.get("sourceRunId") == NATIVE_RUN
    and row.get("sourceNiakvioSha") == SOURCE_SHA
    and row.get("providerArtifactSha256") == archive_digest
    and row.get("manifestScope") == "manifest.json"
    and row.get("appSelected") is True
    and row.get("nativeExtractionZeroObserved") is True
    and row.get("historicalOnly") is True
    and all(row.get(flag) is False for flag in (
        "proofAuthority", "publicationAuthority",
        "nativePlaybackAuthority", "providerMutationAuthority",
    ))
]
assert matching, "archived native zero not preserved by actual Brain adapter"

# A changed provider cannot inherit the old native failure as current-byte
# proof. Use the same normal adapter and real checkout to test fail-closed.
request = request_from_checkout(ROOT, PROVIDER)
native = [
    x.get("value") for x in (request.observations or [])
    if isinstance(x, dict) and x.get("source") == "official-android-tv-emulator"
    and isinstance(x.get("value"), dict)
]
current_archive_matches = [
    row for row in native
    if row.get("sourceRunId") == NATIVE_RUN
    and row.get("sourceNiakvioSha") == SOURCE_SHA
    and row.get("providerArtifactSha256") == archive_digest
]
if digest != archive_digest:
    assert not current_archive_matches, (
        "Brain reused an outdated source-pinned Purstream native observation"
    )
else:
    assert current_archive_matches, "unchanged source-pinned native evidence lost"
unattributed = [
    row for row in matching
    if "call" in (row.get("quickJsPhases") or [])
    and "result" in (row.get("quickJsPhases") or [])
    and "fetch_error" in (row.get("nativeRuntimeUnattributedPhases") or [])
    and "unclassified_runtime_error" in (row.get("nativeRuntimeUnattributedCategories") or [])
]
assert unattributed, "canonical source-pinned fetch error still not reaching the real Brain adapter"

# Route the current request independently. Different current-byte evidence
# may warrant a provider diagnosis; only the old archive must not cause it.
request.advisor_only = True
decision = route_request(request)
assert decision.allowed_mutations == [], (
    "advisor-only current source unexpectedly authorized an executable mutation"
)
# Now route only the real sanitized original official-TV observation from its
# own archived bytes; this tests historical diagnostic strategy, NOT current
# source authorization or playback.
from niakvio_brain_llm.contracts import RepairRequest  # noqa: E402
source_only = RepairRequest(
    provider_id=PROVIDER,
    status=request.status,
    failure_class=request.failure_class,
    advisor_only=True,
    observations=[{"source": "official-android-tv-emulator", "value": row}
                  for row in matching],
)
focal = route_request(source_only)
assert focal.mode == "llm_diagnose"
assert focal.target_layer == "client"
assert focal.strategy == STRATEGY, (focal.strategy, focal.target_layer)
assert focal.allowed_mutations == []
assert focal.requires_llm is True
for name in ("proofAuthority", "publicationAuthority",
             "nativePlaybackAuthority", "providerMutationAuthority"):
    assert all(row.get(name) is False for row in matching)

print(
    "FIELD_BRAIN_NATIVE_TRANSPORT_MEMORY_INTEGRATION"
    f" pin={pin_sha} provider={PROVIDER} source_run={NATIVE_RUN}"
    f" historical_js={archive_digest[:16]} current_js={digest[:16]}"
    f" current_byte_match={str(digest == archive_digest).lower()}"
    f" native_rows={len(matching)}"
    f" confirmed_fetch_ambiguity={len(unattributed)}"
    f" actual_route={decision.strategy} focal_route={focal.strategy}"
    " historical_only=true provider_mutation=false current_playback_proof=false"
)

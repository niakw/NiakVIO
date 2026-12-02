#!/usr/bin/env python3
"""Real current-byte official-TV -> pinned Brain diagnostic integration.

No network, media playback, mutation, provider override, cache fixture or
acceptance shortcut. This is diagnostic only: a full native player identity
gate remains separate.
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
from niakvio_brain_llm.niakvio_adapter import request_from_checkout  # noqa: E402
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

request = request_from_checkout(ROOT, PROVIDER)
native = [
    x.get("value") for x in (request.observations or [])
    if isinstance(x, dict) and x.get("source") == "official-android-tv-emulator"
    and isinstance(x.get("value"), dict)
]
matching = [
    row for row in native
    if row.get("client") == "tv"
    and row.get("sourceRunId") == NATIVE_RUN
    and row.get("sourceNiakvioSha") == SOURCE_SHA
    and row.get("providerArtifactSha256") == digest
    and row.get("manifestScope") == "manifest.json"
    and row.get("appSelected") is True
    and row.get("nativeExtractionZeroObserved") is True
    and row.get("historicalOnly") is True
    and all(row.get(flag) is False for flag in (
        "proofAuthority", "publicationAuthority",
        "nativePlaybackAuthority", "providerMutationAuthority",
    ))
]
assert matching, "missing same-provider JS, manifest and official-source native zero in actual Brain request"
unattributed = [
    row for row in matching
    if "call" in (row.get("quickJsPhases") or [])
    and "result" in (row.get("quickJsPhases") or [])
    and "fetch_error" in (row.get("nativeRuntimeUnattributedPhases") or [])
    and "unclassified_runtime_error" in (row.get("nativeRuntimeUnattributedCategories") or [])
]
assert unattributed, "canonical source-pinned fetch error still not reaching the real Brain adapter"

# Real routing of the actual request. No fabricated media, user status, or
# resolved provider source overrides are introduced by this contract.
request.advisor_only = True
decision = route_request(request)
assert decision.target_layer in {"client", "core", "unknown"}, (
    f"actual Brain promoted unproven transport into provider ownership: {decision.target_layer}"
)
assert decision.allowed_mutations == [], (
    "Brain selected provider mutation despite unresolved native transport"
)
# Narrow the already-valid request to its *real* official data alone to
# exercise the specific decision strategy without other independent priors.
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
    f" same_js={digest[:16]} native_rows={len(matching)}"
    f" confirmed_fetch_ambiguity={len(unattributed)}"
    f" actual_route={decision.strategy} focal_route={focal.strategy}"
    " provider_mutation=false current_playback_proof=false"
)

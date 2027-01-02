#!/usr/bin/env python3
"""Current provider artifacts must materialize the Core terminal stream sanitizer.

Global and France providers are sourced from canonical ``provider_catalog.json``; active files remain under ``providers/``. Lifecycle-disabled providers
may remain visible under ``provider-disabled/`` during retention. Bulk-pending
onboarding also lives under ``provider-disabled/``, but it is staging rather than
retention and deliberately has no disabledAt/purgeAfter. No fixed provider census is
a test invariant.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from apply_provider_overrides import apply_overrides  # noqa: E402
from current_provider_scope import pending_provider_ids  # noqa: E402

# Keep the historical legacy-guard removal contract too.
result = subprocess.run([sys.executable, str(ROOT / "tests/provider_capabilities_test.py")], check=False)
if result.returncode:
    raise SystemExit(result.returncode)

catalog = json.loads((ROOT / "provider_catalog.json").read_text(encoding="utf-8"))
assert catalog.get("sourceOfTruth") is True, "provider_catalog.json must remain the canonical Global+France authority"
rows = []
seen_catalog_ids = set()
for entry in catalog.get("providers") or []:
    if not isinstance(entry, dict) or not isinstance(entry.get("scraper"), dict):
        continue
    canonical_id = str(entry.get("canonicalId") or "").strip().casefold().replace("_", "-")
    assert canonical_id and canonical_id not in seen_catalog_ids, entry
    seen_catalog_ids.add(canonical_id)
    row = dict(entry["scraper"])
    row["_canonicalId"] = canonical_id
    rows.append(row)
assert rows, "current Global+France provider catalogue must not be empty"

provider_filter = {
    str(value or "").strip().casefold().replace("_", "-")
    for value in str(os.environ.get("NUVIO_PROVIDER_FILTER") or "").split(",")
    if str(value or "").strip()
}
if provider_filter:
    all_ids = {str(row.get("_canonicalId") or "") for row in rows}
    missing_filter = sorted(provider_filter - all_ids)
    assert not missing_filter, f"unknown provider filter ids: {missing_filter}"
    rows = [
        row for row in rows
        if str(row.get("_canonicalId") or "") in provider_filter
    ]

active_rows = [row for row in rows if row.get("enabled") is not False]
disabled_rows = [row for row in rows if row.get("enabled") is False]
pending_ids = pending_provider_ids()
pending_rows = [row for row in disabled_rows if str(row.get("_canonicalId") or "") in pending_ids]
retained_rows = [row for row in disabled_rows if str(row.get("_canonicalId") or "") not in pending_ids]
assert active_rows, "current active provider publication must not be empty"

missing = []
weak = []
for row in rows:
    provider_id = str(row.get("_canonicalId") or "").strip()
    relative = str(row.get("filename") or "").strip()
    assert provider_id and str(row.get("id") or "").strip(), row
    if row.get("enabled") is False:
        assert relative.startswith("provider-disabled/"), row
        canonical_id = provider_id
        if canonical_id in pending_ids:
            assert not row.get("disabledAt") and not row.get("purgeAfter"), row
        else:
            assert row.get("disabledAt") and row.get("purgeAfter"), row
    else:
        assert relative.startswith("providers/"), row
    target = ROOT / relative
    assert target.is_file(), (provider_id, relative)
    source = target.read_bytes()
    patched, _records = apply_overrides(provider_id, source, phase="discovery")
    text = patched.decode("utf-8")
    sanitizer_start = "/* STARTFIX:CORE.STREAM_SANITIZER.V6 */"
    sanitizer_close = "/* CLOSEFIX:CORE.STREAM_SANITIZER.V6 */"
    if text.count(sanitizer_start) != 1 or text.count(sanitizer_close) != 1:
        missing.append(provider_id)
    if "/* START NIAKVIO_FIX:CORE.STREAM_SANITIZER.V6 */" in text:
        weak.append(provider_id)
    if "NUVIO_STREAM_OUTPUT_SANITIZER_ALL_URL_FAIL_CLOSED_V6" in text:
        weak.append(provider_id)
    branding = text.rfind("/* STARTFIX:CORE.PROVIDER_BRANDING.V1 */")
    sanitizer = text.rfind(sanitizer_start)
    if branding >= 0 and branding <= sanitizer:
        weak.append(provider_id)

    compact = "".join(text.split())
    current_v6_hook = (
        "if(coreMediaProof(item.stream,item.url))returnclearCoreMediaProof(item.stream);"
        "if(!item.probe)returnconfig.probeAllUrls?null:clearCoreMediaProof(item.stream);"
    )
    legacy_v6_hook = "if(!item.probe)returnconfig.probeAllUrls?null:item.stream;"
    current_v7_hook = (
        "if(genericAppShellMedia(item.url))returnnull;"
        "if(correlatedPlayerFallback(item.stream,item.url))returnclearPrivateProofs(item.stream);"
        "if(coreMediaProof(item.stream,item.url)){"
        "if(concreteStreamQuality(item.stream)||!item.probe)returnclearPrivateProofs(item.stream);"
        "try{awaitprobe(item.stream,item.url)}catch(_e){}"
        "returnclearPrivateProofs(item.stream);}"
        "if(!item.probe)returnconfig.probeAllUrls?null:clearPrivateProofs(item.stream);"
    )
    supported_hook = current_v6_hook in compact or legacy_v6_hook in compact or current_v7_hook in compact
    if not supported_hook:
        weak.append(provider_id)
    if current_v7_hook in compact:
        for v7_required in (
            "NUVIO_STREAM_OUTPUT_CORRELATED_PLAYER_FALLBACK_V7",
            "functioncorrelatedPlayerFallback(stream,url)",
            "functionclearPrivateProofs(stream)",
            "delete stream.__nuvioCorrelatedPlayerFallbackV1",
        ):
            if "".join(v7_required.split()) not in compact:
                weak.append(provider_id)
    if '"probeAllUrls":true' not in compact:
        weak.append(provider_id)

assert not missing, f"providers missing terminal sanitizer V6: {missing}"
assert not weak, f"providers missing current V6/V7 fail-closed ownership/policy: {sorted(set(weak))}"
print(
    "global stream output guard passed: "
    f"scope={'targeted' if provider_filter else 'full'} "
    f"active={len(active_rows)} disabled_retained={len(retained_rows)} pending={len(pending_rows)} visible={len(rows)} "
    f"managed_media_sanitizer={len(rows)} startfix_v3=true fail_closed_v6=true v7_extension_accepted=true final_branding_after_media=true"
)

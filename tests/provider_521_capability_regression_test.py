#!/usr/bin/env python3
"""Preserve trustworthy 5.21.0 capability evidence without reviving archived providers.

The 5.21.0 fixture is a historical capability floor. Current production identities are
owned by the runtime-visible provider set (active plus lifecycle-retained disabled);
bulk-pending catalogue staging has never entered production and therefore receives
no synthetic historical floor. Providers absent from runtime may still remain in
provider-old/ as historical evidence.

The old fixture predates the strict semantic/transport split. Its `types` field
can therefore contain transport aliases that are not semantic capability proof.
Only explicit `semanticTypes` remains a semantic floor.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from current_provider_scope import (
    projection_runtime_visible_provider_ids,
    projection_runtime_visible_provider_rows,
)

HISTORICAL_PROVIDER_COUNT = 50
FIXTURE = json.loads(
    (ROOT / "tests/fixtures/provider-production-5.21.0-capabilities.json").read_text(encoding="utf-8")
)
OVERRIDES = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
LIFECYCLE = json.loads((ROOT / "automation/provider-disabled-lifecycle.json").read_text(encoding="utf-8"))
CURRENT_IDS = projection_runtime_visible_provider_ids()

rows = {
    str(row.get("id") or "").strip().casefold(): row
    for row in projection_runtime_visible_provider_rows()
    if isinstance(row, dict)
    and str(row.get("id") or "").strip().casefold() in CURRENT_IDS
}
caps = OVERRIDES.get("provider_capabilities") or {}
archive_dir = ROOT / "provider-old"
frozen_archived_ids = {
    path.name.split("--base--", 1)[0].casefold()
    for path in archive_dir.glob("*--base--*.js")
    if "--base--" in path.name
}
lifecycle_archived = {
    str(provider).strip().casefold(): row
    for provider, row in (LIFECYCLE.get("archived") or {}).items()
    if str(provider).strip() and isinstance(row, dict)
}
lifecycle_archived_ids = {
    provider for provider, row in lifecycle_archived.items()
    if row.get("state") == "archived-provider-old"
}
archived_ids = frozen_archived_ids | lifecycle_archived_ids
assert not (CURRENT_IDS & lifecycle_archived_ids), (
    "lifecycle-archived providers leaked back into current catalogue",
    sorted(CURRENT_IDS & lifecycle_archived_ids),
)
assert len(frozen_archived_ids) == HISTORICAL_PROVIDER_COUNT, (
    f"frozen 5.21 historical archive drift: expected {HISTORICAL_PROVIDER_COUNT}, "
    f"got {len(frozen_archived_ids)}"
)


def norm_types(values: object) -> set[str]:
    source = values if isinstance(values, list) else []
    return {
        str(value).strip().casefold()
        for value in source
        if str(value).strip().casefold() in {"movie", "tv", "anime"}
    }


def semantic_types(row: dict) -> set[str]:
    canonical = norm_types(row.get("canonicalSupportedTypes"))
    return canonical or norm_types(row.get("supportedTypes"))


errors: list[str] = []
hls_count = 0
archived_count = 0
current_fixture_count = 0

assert set(rows) == CURRENT_IDS, (
    f"current manifest/folder identity mismatch: "
    f"manifest_only={sorted(set(rows) - CURRENT_IDS)} folder_only={sorted(CURRENT_IDS - set(rows))}"
)
fixture_providers = FIXTURE.get("providers") or {}
fixture_ids = {str(value).strip().casefold() for value in fixture_providers}
current_ids = set(rows)
fixture_archived = fixture_ids - current_ids
current_new = current_ids - fixture_ids
current_overlap = current_ids & fixture_ids

assert int(FIXTURE.get("provider_count") or 0) == len(fixture_providers), "5.21.0 capability fixture count drift"
unexpected_archived = sorted(fixture_archived - archived_ids)
assert not unexpected_archived, (
    "5.21 providers disappeared from current scope without frozen/lifecycle archive proof: "
    + ",".join(unexpected_archived)
)
expected_overlap = len(fixture_ids) - len(fixture_archived)
assert len(current_overlap) == expected_overlap, (
    f"5.21 overlap drift: expected {expected_overlap}, got {len(current_overlap)}"
)
assert len(current_new) == len(CURRENT_IDS) - expected_overlap, (
    f"post-5.21 current provider count drift: {sorted(current_new)}"
)
for provider_id in sorted(fixture_archived & lifecycle_archived_ids):
    base_files = list((archive_dir / "provider-bases").glob(f"{provider_id}--base--*.js")) + list(
        archive_dir.glob(f"{provider_id}--base--*.js")
    )
    provider_files = list((archive_dir / "providers").glob(f"{provider_id}*.js"))
    assert base_files or provider_files, (
        provider_id,
        "lifecycle archive state exists without provider-old bytes",
    )

for provider_id, floor in fixture_providers.items():
    provider_id = str(provider_id).strip().casefold()
    current = rows.get(provider_id)
    if current is None:
        archived_count += 1
        if provider_id not in archived_ids:
            errors.append(f"{provider_id}: absent from current release and missing from provider-old history")
        continue

    current_fixture_count += 1
    current_types = semantic_types(current)
    if not current_types:
        errors.append(f"{provider_id}: current semantic capability is empty")

    explicit_semantic = norm_types(floor.get("semanticTypes"))
    if explicit_semantic and current_types != explicit_semantic:
        errors.append(
            f"{provider_id}: semantic type contract drift "
            f"required={sorted(explicit_semantic)} current={sorted(current_types)}"
        )

    old_formats = {str(value).strip().casefold() for value in floor.get("formats") or []}
    current_formats = {str(value).strip().casefold() for value in current.get("formats") or []}
    if "m3u8" in old_formats:
        hls_count += 1
        if "m3u8" not in current_formats:
            errors.append(
                f"{provider_id}: HLS regression, 5.21.0 advertised m3u8 "
                f"but current formats={sorted(current_formats)}"
            )

    if isinstance(floor.get("capability"), dict) and not isinstance(caps.get(provider_id), dict):
        errors.append(f"{provider_id}: current provider capability contract disappeared")

# Providers introduced after the 5.21.0 fixture have no historical floor. They
# must still have a complete current semantic + capability contract.
for provider_id in sorted(current_new):
    current_types = semantic_types(rows[provider_id])
    if not current_types:
        errors.append(f"{provider_id}: post-5.21 provider has empty semantic capability")
    if not isinstance(caps.get(provider_id), dict):
        errors.append(f"{provider_id}: post-5.21 provider is missing current capability contract")

playback = OVERRIDES.get("playback_integrity_policy") or {}
pre = [str(value) for value in playback.get("pre_media_discovery_hooks") or []]
post = [str(value) for value in playback.get("post_media_discovery_hooks") or []]
global_hooks = [str(value) for value in playback.get("global_discovery_hooks") or []]
if pre:
    errors.append(f"pre-media Core must not own HLS validation: {pre!r}")
if post != ["scripts/provider_patches/hls_runtime_integrity_v1.py"]:
    errors.append(f"single post-media HLS owner missing or duplicated: {post!r}")
if "scripts/provider_patches/hls_master_audio_preserver_v1.py" in global_hooks:
    errors.append("retired HLS audio cross-mutator reappeared in global Core")
if "scripts/provider_patches/native_hls_integrity_budget_v1.py" in pre + post + global_hooks:
    errors.append("retired native HLS cross-mutator reappeared in Core")

assert current_fixture_count == expected_overlap, current_fixture_count
assert archived_count == len(fixture_archived), (archived_count, len(fixture_archived))
assert not errors, "5.21.0 production capability regressions:\n- " + "\n- ".join(errors)

print(
    "5.21.0 capability/history regression gate passed: "
    f"current={len(CURRENT_IDS)} current_with_5_21_floor={current_fixture_count} "
    f"current_post_5_21={len(current_new)} historical_fixture_absent={archived_count} "
    f"frozen_historical={HISTORICAL_PROVIDER_COUNT} lifecycle_archived={len(lifecycle_archived_ids)} "
    f"hls_current={hls_count} "
    f"post_5_21={','.join(sorted(current_new))}"
)

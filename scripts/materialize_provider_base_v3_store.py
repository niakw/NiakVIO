#!/usr/bin/env python3
'''Create the canonical current ProviderBase v3 store from the owned common skeleton.

Before importing the ProviderBase generator, apply the deterministic execution
route sanitizer, cumulative common runtime upgrades, the fail-closed HTML text
hardening pass, provider-agnostic movie/episode identity guards, the live manual-TV
V34 common fixes, and the durable Mugiwara episodic fail-closed migration. This
ordering guarantees that all current active generated bundles use the same repaired
DATA/runtime contract and that provider-specific repaired runtime Lego cannot
silently regress. Historical provider knowledge may remain archived, but its
cardinality is never policy and it is never materialized into the current release.
'''
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from current_provider_scope import projection_active_provider_ids, projection_active_provider_rows
OVERRIDES = ROOT / "provider-overrides.json"
CURRENT_RUNTIME_READER_VERSION = 10


def current_stream_sanitizer_version() -> int:
    source = (ROOT / "scripts" / "apply_provider_overrides.py").read_text(encoding="utf-8")
    match = re.search(
        r'GLOBAL_STREAM_SANITIZER = "scripts/provider_patches/stream_output_sanitizer_v(\d+)\.py"',
        source,
    )
    if not match:
        raise RuntimeError("current Core stream sanitizer selection is missing")
    version = int(match.group(1))
    if version < 8:
        raise RuntimeError(f"current Core stream sanitizer fell below V8 floor: v{version}")
    return version


SOURCE_MIGRATION_PATHS = (
    ROOT / "scripts" / "provider_base_store.py",
    ROOT / "scripts" / "apply_provider_overrides.py",
    ROOT / "scripts" / "provider_patches" / "global_stream_presentation_v1.py",
    ROOT / "scripts" / "provider_patches" / "mugiwarastream_packed_runtime_v1.py",
)


def _source_migration_snapshot() -> dict[Path, bytes]:
    missing = [path for path in SOURCE_MIGRATION_PATHS if not path.is_file()]
    if missing:
        raise SystemExit(
            "ProviderBase source-migration authority missing: "
            + ",".join(str(path.relative_to(ROOT)) for path in missing)
        )
    return {path: path.read_bytes() for path in SOURCE_MIGRATION_PATHS}


def prepare_runtime() -> None:
    # Structured DATA sanitization is a normal materialization input and may
    # converge provider-v3-static-knowledge.json. Common runtime/source
    # migrations are different: routine materialization may validate them but
    # must never silently manufacture source that is absent from the checked-in
    # revision.
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "sanitize_provider_v3_execution_routes_v1.py")],
        cwd=ROOT,
        check=True,
    )

    before = _source_migration_snapshot()
    source_migrations = (
        ROOT / "scripts" / "upgrade_provider_base_runtime_v5.py",
        ROOT / "scripts" / "upgrade_provider_base_runtime_v10.py",
        ROOT / "scripts" / "harden_provider_base_html_text.py",
        ROOT / "scripts" / "upgrade_provider_movie_catalogue_identity_v21_10.py",
        ROOT / "scripts" / "upgrade_provider_episode_identity_guard_v22_1.py",
        ROOT / "scripts" / "upgrade_mugiwara_episode_failclosed_v2.py",
        ROOT / "scripts" / "upgrade_manual_tv_live_regressions_v34.py",
        ROOT / "scripts" / "upgrade_provider_route_media_binding_v35.py",
        ROOT / "scripts" / "upgrade_provider_episode_source_identity_v36.py",
    )
    for script in source_migrations:
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)

    changed = [
        str(path.relative_to(ROOT))
        for path, raw in before.items()
        if path.read_bytes() != raw
    ]
    if changed:
        raise SystemExit(
            "ProviderBase source migrations are not fixed-point on checked-in authority: "
            + ",".join(changed)
        )


def main() -> int:
    prepare_runtime()

    # Import after runtime preparation. Importing earlier would cache the old
    # ProviderBase module and silently materialize stale bytes.
    sys.path.insert(0, str(ROOT / "scripts"))
    from materialize_provider_v3_all import load, provider_model
    from provider_base_store import (
        CLEAN_RECONSTRUCTION_AUTHORING_VERSION,
        CLEAN_RECONSTRUCTION_SOURCE,
        PROVENANCE,
        canonical_id,
        persist_clean_provider_seed,
        provider_base_store_metadata,
    )

    overrides = load(OVERRIDES)
    provenance = load(PROVENANCE)
    patches = overrides.get("provider_patches")
    capabilities = overrides.get("provider_capabilities")
    rows = provenance.get("providers")
    if not isinstance(patches, dict) or not isinstance(capabilities, dict) or not isinstance(rows, dict):
        raise SystemExit("ProviderBase v3 store requires patches/capabilities/provenance maps")

    current_ids = projection_active_provider_ids()
    entries = projection_active_provider_rows()
    if not entries or {canonical_id(str(entry.get("id") or "")) for entry in entries} != current_ids:
        raise SystemExit("ProviderBase v3 active identity set differs from Global+France execution authority")
    static_knowledge = load(ROOT / "automation" / "provider-v3-static-knowledge.json")
    static_rows = static_knowledge.get("providers")
    if not isinstance(static_rows, dict):
        raise SystemExit("sanitized Provider v3 static knowledge must contain a providers map")
    missing_static = sorted(pid for pid in current_ids if not isinstance(static_rows.get(pid), dict))
    if missing_static:
        raise SystemExit(f"sanitized Provider v3 static knowledge is missing current providers: {missing_static}")

    now = datetime.now(timezone.utc).isoformat()
    created = []
    unique = set()
    for entry in entries:
        pid = canonical_id(str(entry.get("id") or ""))
        patch = patches.get(pid)
        capability = capabilities.get(pid)
        row = rows.get(pid)
        static_row = static_rows.get(pid)
        if not isinstance(patch, dict) or not isinstance(capability, dict) or not isinstance(row, dict) or not isinstance(static_row, dict):
            raise SystemExit(f"{pid}: incomplete ProviderBase source metadata")

        model = provider_model(pid, patch, capability, static_row)
        old_file = str(row.get("base_filename") or "").strip()
        old_sha = str(row.get("base_sha256") or "").strip().casefold()
        relative, digest, _ = persist_clean_provider_seed(
            pid,
            entry,
            known_site=model.get("knownSite"),
            provider_model=model,
            overrides_path=OVERRIDES,
        )
        if old_file and old_file != relative and not row.get("legacy_base_filename_before_clean_v3"):
            row["legacy_base_filename_before_clean_v3"] = old_file
            if old_sha:
                row["legacy_base_sha256_before_clean_v3"] = old_sha

        row["base_filename"] = relative
        row["base_sha256"] = digest
        row["base_source"] = CLEAN_RECONSTRUCTION_SOURCE
        row["clean_reconstruction_verified"] = True
        row["clean_reconstruction_candidate"] = False
        row["clean_reconstruction_required"] = False
        row["clean_reconstruction_authoring_version"] = CLEAN_RECONSTRUCTION_AUTHORING_VERSION
        row["clean_reconstruction_verified_at"] = now
        row["provider_base_role"] = "canonical-v3-common-skeleton"
        row["legacy_provider_js_role"] = "knowledge-only"
        row["legacy_provider_js_executed_for_reconstruction"] = False
        row["upstream_code_executed_for_reconstruction"] = False
        row.pop("clean_reconstruction_candidate_role", None)
        unique.add(relative)
        created.append(pid)

    store = provenance.get("provider_base_store")
    if not isinstance(store, dict):
        store = {}
        provenance["provider_base_store"] = store
    store.update(provider_base_store_metadata(
        provider_count=len(created),
        unique_base_count=len(unique),
        clean_reconstructed=len(created),
        reconstruction_required=0,
        previous_store=store,
    ))
    store["materialization_mode"] = "owned-common-v3-skeleton"
    store["provider_js_seed_used"] = False
    store["upstream_js_seed_used"] = False
    store["materialized_at"] = now
    store["runtime_reader_version"] = CURRENT_RUNTIME_READER_VERSION
    store["execution_route_sanitizer_version"] = 1
    store["html_text_hardening"] = "deterministic-scanner-v1"
    store["movie_catalogue_identity_guard"] = "v21.10"
    store["episode_identity_guard"] = "v22.1"
    store["manual_tv_live_regressions"] = "v34"
    store["mugiwara_episode_fail_closed"] = "v2"
    store["provider_media_transport"] = "canonical-anime-v32"
    store["html_search_identity_coverage"] = "v33"
    store["dle_episode_variant_coverage"] = "v34"
    store["episode_source_identity"] = "v36"
    sanitizer_version = current_stream_sanitizer_version()
    store["stream_sanitizer"] = f"v{sanitizer_version}"
    store["historical_static_knowledge_retained"] = max(0, len(static_rows) - len(current_ids))

    PROVENANCE.write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"FIELD_PROVIDER_BASE_V3_STORE providers={len(created)} "
        f"unique_paths={len(unique)} reconstruction_required=0 "
        f"historical_static_rows={max(0, len(static_rows) - len(current_ids))} "
        f"provider_js_seed=false upstream_js_seed=false runtime_reader=v{CURRENT_RUNTIME_READER_VERSION} "
        "route_sanitizer=v1 html_text_hardening=deterministic-scanner-v1 "
        f"movie_identity=v21.10 episode_identity=v22.1 manual_tv=v34 mugiwara_episode=v2 "
        f"provider_media=canonical-anime-v32 html_search=v33 dle_episode_variants=v34 "
        f"episode_source_identity=v36 sanitizer=v{sanitizer_version}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
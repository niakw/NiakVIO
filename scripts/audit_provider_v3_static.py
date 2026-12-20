#!/usr/bin/env python3
"""Read-only audit of exact current active Provider v3 bytes; never reconstructs."""
from __future__ import annotations
import hashlib, json, re, sys
from pathlib import Path
from provider_patch_blocks import decode_managed_data, owned_span, validate_managed_fixes
from provider_base_store import build_provider_data_model
from materialize_provider_v3_all import provider_model, normalize_anime_transport_compatibility
from provider_v3_filename_policy import matches_provider_v3_filename
from current_provider_scope import (
    projection_active_provider_ids,
    projection_active_provider_rows,
    projection_runtime_visible_provider_ids,
)

ROOT=Path(__file__).resolve().parents[1]
DOMAIN_ONLY="--domain-only" in sys.argv
DOMAIN_DATA_KEYS=("officialSite","knownSite","officialHub","domainSubstitutions")

def _domain_projection(value):
    def norm_url(raw): return str(raw or "").strip().rstrip("/")
    mapping=value.get("domainSubstitutions") if isinstance(value,dict) else {}
    if not isinstance(mapping,dict): mapping={}
    return {
        "officialSite": norm_url(value.get("officialSite")),
        "knownSite": norm_url(value.get("knownSite")),
        "officialHub": norm_url(value.get("officialHub")),
        "domainSubstitutions": {
            str(k or "").strip().casefold(): str(v or "").strip().casefold()
            for k,v in mapping.items() if str(k or "").strip() and str(v or "").strip()
        },
    }

def load(p): return json.loads(Path(p).read_text(encoding="utf-8"))
def canon(v): return str(v or "").strip().casefold().replace("_","-")

overrides=load(ROOT/"provider-overrides.json"); material=load(ROOT/"provider-v3-materialization.json"); static=load(ROOT/"automation/provider-v3-static-knowledge.json")
rows=projection_active_provider_rows(); active={canon(r.get("id")) for r in rows}; reports=[r for r in material.get("providers") or [] if isinstance(r,dict) and canon(r.get("provider")) in active]
assert active==projection_active_provider_ids(), (len(active),len(projection_active_provider_ids()))
assert {canon(r.get("provider")) for r in reports}==active, (len(reports),len(active))
rb={canon(r.get("provider")):r for r in reports if isinstance(r,dict)}
patches=overrides.get("provider_patches") or {}; capabilities=overrides.get("provider_capabilities") or {}; static_rows=static.get("providers") or {}; seen=set()
runtime_visible_ids=projection_runtime_visible_provider_ids()
static_ids={canon(value) for value in static_rows}
assert static_ids==runtime_visible_ids, (
    "runtime-visible-static-identity-drift",
    sorted(runtime_visible_ids-static_ids),
    sorted(static_ids-runtime_visible_ids),
)

# Filename stage is per-provider compatibility metadata, not activation
# authority. During a rolling materialization/publication transition, valid
# workspace and publication names may coexist in the same manifest. Each row
# still has to satisfy the exact content-addressed filename contract for its
# own stage. Provider activation remains owned by the literal providers/ tree.
def _filename_stage(pid: str, name: str) -> str:
    if pid and re.fullmatch(rf"{re.escape(pid)}-[0-9a-f]{{16}}\.js",name,re.I):
        return "workspace"
    if pid and re.fullmatch(rf"{re.escape(pid)}--[A-Za-z0-9._-]+--[0-9a-f]{{16}}\.js",name,re.I):
        return "publication"
    raise AssertionError((pid,name,"invalid-provider-v3-filename-shape"))

stage_counts={"workspace":0,"publication":0}
for row in rows:
    pid=canon(row.get("id")); assert pid and pid not in seen, pid; seen.add(pid)
    rel=str(row.get("filename") or ""); path=ROOT/rel
    assert rel.startswith("providers/") and path.is_file(), (pid,rel)
    raw=path.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
    stage=_filename_stage(pid,path.name); stage_counts[stage]+=1
    assert matches_provider_v3_filename(pid,path.name,sha,material,execution_context=stage), (
        pid,path.name,sha[:16],stage,material.get("context"),material.get("publication")
    )
    rep=rb.get(pid); assert rep, pid
    text=raw.decode("utf-8")
    assert text.count("/* BEGIN NIAKVIO_PROVIDER */")==1 and text.count("/* END NIAKVIO_PROVIDER */")==1, pid
    assert text.rstrip().endswith("/* END NIAKVIO_PROVIDER */"), pid
    ids=validate_managed_fixes(text)
    comp=re.sub(r"[^A-Z0-9_.:-]+","_",pid.upper()).strip("_.:-"); cfg=f"PROVIDER.{comp}.CONFIG.V1"
    assert cfg in ids, pid
    spans={}
    for fix_id in ids:
        span=owned_span(text,fix_id)
        assert span is not None, (pid,fix_id)
        spans[fix_id]=span
    post_core_ids={"PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1"}
    ordered=sorted(ids,key=lambda fix_id:spans[fix_id][0])
    pre_core_order=[x for x in ordered if x not in post_core_ids]
    first_core=next((i for i,x in enumerate(pre_core_order) if x.startswith("CORE.")),len(pre_core_order))
    assert all(x.startswith("PROVIDER.") for x in pre_core_order[:first_core]), (pid,ordered)
    assert all(x.startswith("CORE.") for x in pre_core_order[first_core:]), (pid,ordered)
    boundary="/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
    assert text.count(boundary)==1, (pid,text.count(boundary))
    boundary_at=text.index(boundary)
    provider_positions=[spans[fix_id][0] for fix_id in ids if fix_id.startswith("PROVIDER.") and fix_id not in post_core_ids]
    core_positions=[spans[fix_id][0] for fix_id in ids if fix_id.startswith("CORE.")]
    assert not provider_positions or max(provider_positions)<boundary_at, (pid,ordered)
    assert core_positions and min(core_positions)>boundary_at, (pid,ordered)
    # Legacy accepted runtimes precede the boundary; the current materializer
    # places them directly after it so no later CORE wrapper can bypass the
    # verified recovery path. Both layouts remain valid managed fixes.
    data=decode_managed_data(text,cfg); assert canon(data.get("providerId"))==pid, pid
    expected=str((patches.get(pid) or {}).get("official_site") or "").rstrip("/")
    if expected: assert str(data.get("officialSite") or "").rstrip("/")==expected, pid

    # Final CONFIG is authoritative only when it is a deterministic projection
    # of the *current* structured sources. The materialization report is earlier
    # stage evidence and may legitimately retain an older providerDataSha256
    # after Domain Refresh / CONFIG reconciliation (Flemmix exposed this drift).
    # Never compare final publication DATA to that historical stage hash.
    patch=patches.get(pid); capability=capabilities.get(pid); static_row=static_rows.get(pid)
    assert isinstance(patch,dict) and isinstance(capability,dict) and isinstance(static_row,dict), pid
    entry=json.loads(json.dumps(row))
    normalize_anime_transport_compatibility(entry)
    current_model=provider_model(pid,patch,capability,static_row)
    expected_data=build_provider_data_model(pid,entry,known_site=current_model.get("knownSite"),provider_model=current_model)
    # A legacy migration or a proof-bound activation may publish valid
    # NiakVIO-owned Provider-v3 bytes whose exact managed CONFIG is the persisted
    # static authority. Both recovery paths decode that CONFIG without executing
    # provider JS; neither may invent a replacement model during audit.
    # Until that provider is deliberately rematerialized and replayed, audit the
    # recovered current bytes against that exact CONFIG rather than inventing a
    # different configuration and invalidating the only published proof.
    recovery_sources = static_row.get("sources") if isinstance(static_row,dict) else []
    exact_recovery = any(
        isinstance(source,dict)
        and str(source.get("source") or "") in {
            "current-published-config-recovery",
            "activation-static-config",
        }
        and str(source.get("upstreamKnowledgeSource") or "") == "managed-config-lego"
        for source in (recovery_sources or [])
    )
    if exact_recovery and isinstance(static_row.get("model"),dict):
        recovered_expected = json.loads(json.dumps(static_row["model"]))
        recovered_expected["providerId"] = pid
        # Recovery authority is transitional: accept the exact recovered CONFIG
        # only while those exact bytes are still published. Once the canonical
        # finalizer deterministically rematerializes the provider from current
        # patch/capability/static inputs, the current projection becomes the
        # authority instead of pinning publication forever to recovery bytes.
        if DOMAIN_ONLY:
            if _domain_projection(data) == _domain_projection(recovered_expected):
                expected_data = recovered_expected
        elif data == recovered_expected:
            expected_data = recovered_expected
    if DOMAIN_ONLY:
        published_domain=_domain_projection(data)
        expected_domain=_domain_projection(expected_data)
        if published_domain != expected_domain:
            raise AssertionError((pid,"provider-domain-data-drift",{
                key: {"published": published_domain.get(key), "expected": expected_domain.get(key)}
                for key in DOMAIN_DATA_KEYS
                if published_domain.get(key) != expected_domain.get(key)
            }))
    elif data != expected_data:
        keys=sorted(set(data)|set(expected_data))
        diff={
            key: {"published": data.get(key), "expected": expected_data.get(key)}
            for key in keys
            if data.get(key) != expected_data.get(key)
        }
        raise AssertionError((pid,"provider-data-drift",diff))

assert set(rb)==seen
# Materialization is executable authority and therefore tracks ACTIVE providers
# only. Static knowledge is shared authority for the current Global + France
# runtime-visible union (including disabled-but-visible identities, excluding
# onboarding-pending rows), so it must be audited against projection scope.
visible=len(runtime_visible_ids)
active_count=len(active)
assert int(material.get("providerCount") or 0)==active_count, (material.get("providerCount"),active_count)
if "activeProviderIdentityCount" in material:
    assert int(material.get("activeProviderIdentityCount") or 0)==active_count, (
        material.get("activeProviderIdentityCount"),active_count
    )
if "expectedProviderCount" in material:
    assert int(material.get("expectedProviderCount") or 0)==active_count, (
        material.get("expectedProviderCount"),active_count
    )
if "staticKnowledgeProviderCount" in material:
    assert int(material.get("staticKnowledgeProviderCount") or 0)==visible, (
        material.get("staticKnowledgeProviderCount"),visible
    )
print(
    f"PROVIDER_V3_STATIC_AUDIT_OK active={active_count} visible={visible} reconstruction=false "
    f"filename_stage=per-row workspace={stage_counts['workspace']} publication={stage_counts['publication']} "
    f"structured_data={'domain-current' if DOMAIN_ONLY else 'current'}"
)

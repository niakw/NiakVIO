#!/usr/bin/env python3
"""Public cultural library exclusion is a current *product-scope* contract."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_materialization_generation import materialization_generation

policy = json.loads((ROOT / "provider-exclusion-policy.json").read_text(encoding="utf-8"))
ids = {row["id"] for row in policy["providers"]}
assert ids == {"internet-archive", "cinematheque-de-bretagne"}
assert policy["reentryAllowed"] is False
assert {"public_library", "cinematheque", "digital_library"}.issubset(set(policy["excludedEntityKinds"]))

def obj(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8"))

manifest_names = (
    "manifest.json", "vf/manifest.json",
    "no-anime/manifest.json", "vf-no-anime/manifest.json",
)
manifests = {name: obj(name) for name in manifest_names}
assert len({doc["version"] for doc in manifests.values()}) == 1
for path, doc in manifests.items():
    assert not (ids & {row["id"].lower() for row in doc["scrapers"]}), path
global_ids = {row["id"].lower() for row in manifests["manifest.json"]["scrapers"]}
vf_ids = {row["id"].lower() for row in manifests["vf/manifest.json"]["scrapers"]}
assert {row["id"].lower() for row in manifests["no-anime/manifest.json"]["scrapers"]} <= global_ids
assert {row["id"].lower() for row in manifests["vf-no-anime/manifest.json"]["scrapers"]} <= vf_ids

catalog = obj("provider_catalog.json")
assert not (ids & {row["canonicalId"] for row in catalog["providers"]})
for order in catalog["manifestOrder"].values():
    assert not (ids & set(order))
assert {row["canonicalId"] for row in catalog["providers"]} == global_ids | vf_ids
assert len(catalog["providers"]) == len(global_ids | vf_ids)

active = {row["id"].lower() for path in ("manifest.json", "vf/manifest.json")
          for row in manifests[path]["scrapers"] if row["enabled"] is True}
for path in ("provider-hubs.json", "provider-type-policy.json", "provider-version-floors.json",
             "automation/provider-v3-static-knowledge.json", "nuvio-client-id-state.json"):
    doc = obj(path)
    assert not (ids & set(doc["providers"])), path
for part in obj("provider-overrides.json").values():
    if isinstance(part, dict):
        assert not (ids & set(part))

native = obj("nuvio-client-id-state.json")
assert native["active_count"] == sum(x["enabled"] is True for x in manifests["manifest.json"]["scrapers"])
assert native["vf_active_count"] == sum(x["enabled"] is True for x in manifests["vf/manifest.json"]["scrapers"])
assert native["visible_count"] == len(catalog["providers"])
assert native["france_only_count"] == len(vf_ids-global_ids)

static = obj("automation/provider-v3-static-knowledge.json")
assert static["providerCount"] == len(static["providers"])

material = obj("provider-v3-materialization.json")
assert material["providerCount"] == len(material["providers"]) == len(active)
assert material["activeProviderIdentityCount"] == len(active)
assert material["expectedProviderCount"] == len(active)
assert material["staticKnowledgeProviderCount"] == static["providerCount"]
assert {x["provider"] for x in material["providers"]} == active
assert material["generation"] == materialization_generation(material["providers"])

provenance = obj("PROVENANCE.json")
assert provenance["provider_base_store"]["provider_count"] == len(active)
assert provenance["provider_base_store"]["unique_base_count"] == len(active)
assert provenance["provider_base_store"]["initial_reconstruction_scope"] == len(active)
assert provenance["provider_base_store"]["clean_reconstructed"] == len(active)
# The architectural helper, not a bespoke 4-key lifecycle write, must own
# all count-bearing and policy-bearing ProviderBase metadata fields.
from provider_base_store import provider_base_store_metadata
store_meta = provenance["provider_base_store"]
canonical_store = provider_base_store_metadata(
    provider_count=len(active), unique_base_count=len(active),
    clean_reconstructed=len(active), reconstruction_required=0,
    previous_store=store_meta,
)
assert all(store_meta[key] == value for key, value in canonical_store.items())
assert "provider_base_store_metadata(" in (ROOT / "scripts/reconcile_excluded_provider_scope.py").read_text(encoding="utf-8")
lifecycle = obj("automation/provider-disabled-lifecycle.json")
assert all(lifecycle["archived"][id]["permanentlyExcluded"] for id in ids)
assert all(id not in lifecycle["disabled"] for id in ids)

for folder in ("providers", "provider-bases"):
    assert not any(path.is_file() for id in ids for path in (ROOT / folder).glob(id + "-*.js"))
for folder in ("provider-old/providers", "provider-old/provider-bases"):
    assert any(path.is_file() for id in ids for path in (ROOT / folder).glob(id + "-*.js"))

for path in ("providers/.generation-retention.json", "provider-bases/.generation-retention.json"):
    doc = obj(path)
    assert not (ids & set(doc["order"])), path
    assert not any(any(key.startswith(prefix + id + "-") for id in ids)
                   for key in doc.get("referenced", {}) for prefix in ("providers/", "provider-bases/")), path

for path, field in (
    (".github/triggers/provider-retest.json", "targetProviders"),
    (".github/triggers/native-residential-transport-targeted.json", "targetProviders"),
    ("automation/provider-retest-targets-latest.json", "providers"),
):
    assert not (ids & set(obj(path).get(field) or [])), path

readme = (ROOT / "README.fr.md").read_text(encoding="utf-8")
assert not any("assets/providers/72x32/" + id + ".webp" in readme for id in ids)

# Actual generated Engine v2 catalog validator must reject recreation, not
# merely rely on current manifests being empty for retired identities.
node_script = r"""
import fs from 'node:fs';
import {validateProviderCatalog} from './engine_v2/src/provider-catalog.mjs';
const catalog = JSON.parse(fs.readFileSync('provider_catalog.json', 'utf8'));
validateProviderCatalog(catalog);
for(const id of ['internet-archive','cinematheque-de-bretagne']){
 const test = structuredClone(catalog);
 test.providers.push({
   canonicalId:id, scraper:{id:id, filename:'providers/'+id+'--fake.js',
   disabledPlatforms:[], supportedTypes:['movie']}, projections:{general:true, vf:false}
 });
 let rejected = false;
 try { validateProviderCatalog(test); }
 catch(error){ rejected=String(error).includes('excluded public library'); }
 if(!rejected)throw new Error('retired public media archive unexpectedly admitted: '+id);
}
for (const name of ['Cinémathèque régionale','Bibliothèque municipale','Médiathèque vidéo','Public Digital Library']) {
 const test = structuredClone(catalog);
 test.providers.push({
   canonicalId:'new-institutional-source', scraper:{id:'new-institutional-source', name,
     filename:'providers/fake--source.js', disabledPlatforms:[], supportedTypes:['movie']},
   projections:{general:true,vf:false}
 });
 let rejected = false;
 try { validateProviderCatalog(test); }
 catch(error){ rejected=String(error).includes('excluded public library'); }
 if(!rejected)throw new Error('new public institution was readmitted by name: '+name);
}
"""
subprocess.run(["node", "--input-type=module", "-e", node_script],
               cwd=ROOT, timeout=30, check=True)

import add_provider
for row in policy["providers"]:
    for request in (
        {"id": row["id"], "name": row["id"]},
        {"id": "neutral-future-provider", "entityKind": row["entityKind"]},
        {"id": "neutral-future-provider", "direct": "https://" + row["blockedHosts"][0]},
    ):
        try:
            add_provider.refuse_non_provider_archive(request["id"], request)
        except ValueError as exc:
            assert "outside NiakVIO" in str(exc), exc
        else:
            raise AssertionError(f"disallowed public institution source admitted: {request}")
for institution_name in ("Cinémathèque régionale", "Bibliothèque municipale", "Médiathèque vidéo", "Public Digital Library"):
    try:
        add_provider.refuse_non_provider_archive("new-institutional-source", {
            "id": "new-institutional-source", "name": institution_name,
            "direct": "https://stream.example",
        })
    except ValueError as exc:
        assert "outside NiakVIO" in str(exc)
    else:
        raise AssertionError("unrecognized new institutional source: " + institution_name)

# A generic movie site using the word "archive" in an unrelated context is
# not automatically an institution. The exclusion is deliberately narrow.
add_provider.refuse_non_provider_archive(
    "neutral-episodic-streamer",
    {"id": "neutral-episodic-streamer", "name": "Movie Archive Streaming",
     "direct": "https://episodic.example"},
)

# Test the SAME exclusion rule in upstream manifest discovery, NOT just in
# onboarding. No external manifest fetch or provider JS is executed here.
import importlib.util
spec = importlib.util.spec_from_file_location(
    "public_institution_discovery", ROOT / "scripts" / "discover_candidates.py"
)
assert spec and spec.loader
discovery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(discovery)
exclusions = obj("sources.json").get("exclusions") or {}
for entry in (
    {"id": "cinematheque-de-bretagne", "name": "Media Clips"},
    {"id": "internet-archive", "name": "Provider"},
    {"id": "fresh-institutional-source", "name": "Bibliothèque municipale"},
    {"id": "fresh-institutional-source", "name": "Cinémathèque régionale"},
    {"id": "fresh-institutional-source", "name": "Médiathèque vidéo"},
    {"id": "fresh-institutional-source", "name": "Public Digital Library"},
    {"id": "fresh-institutional-source", "entityKind": "public_film_archive"},
    {"id": "fresh-institutional-source", "direct": "https://archive.org"},
):
    assert discovery.exclusion_reason(entry, None, exclusions) == (
        "public_institution_outside_product_scope"
    ), entry
assert discovery.exclusion_reason(
    {"id": "new-archive-alias", "name": "Ordinary Streaming Source"},
    None, exclusions, observed_site="https://media.cinematheque-bretagne.bzh"
) == "public_institution_outside_product_scope"
for entry in (
    {"id": "legitimate-stream", "name": "Movie Archive Streaming",
     "direct": "https://video-stream.example"},
    {"id": "new-legal-provider", "name": "Modern Series Streaming",
     "entityKind": "streaming_site"},
):
    assert discovery.exclusion_reason(entry, None, exclusions) is None, entry
assert discovery.exclusion_reason({"id": "torrentio"}, None, exclusions) == (
    "explicitly excluded P2P/torrent-only provider id"
)
source = (ROOT / "scripts/discover_candidates.py").read_text(encoding="utf-8")
assert "from add_provider import refuse_non_provider_archive" in source
assert source.index("preliminary_reason = exclusion_reason(entry, None, exclusions)") < source.index(
    "data = fetch_bytes(", source.index("for index, entry in enumerate(manifest")
)
assert "scope_reason = exclusion_reason(" in source
assert "observed_site=observed_site" in source
assert "excluded non-provider escaped discovery-stage admission" in source
assert "excluded institutional source cannot be targeted for Brain discovery" in source

print("PROVIDER_PUBLIC_INSTITUTION_SCOPE_OK catalog=" + str(len(catalog["providers"])) + " active=" + str(len(active)) +
      " exclusions=2 manifests=4 historical_bytes=archived readmission=blocked")

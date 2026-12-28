#!/usr/bin/env python3
from __future__ import annotations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from current_provider_scope import projection_visible_provider_ids

EXPECTED = len(projection_visible_provider_ids())
CANONICAL = {"movie", "tv", "anime"}
TRANSPORT = CANONICAL


def values(raw: object, label: str, allowed: set[str]) -> list[str]:
    assert isinstance(raw, list) and raw, f"{label}: non-empty media type list required"
    out: list[str] = []
    for value in raw:
        item = str(value or "").strip().casefold()
        assert item in allowed, f"{label}: invalid media type {item!r}"
        assert item not in out, f"{label}: duplicate media type {item!r}"
        out.append(item)
    return out


def transport_for(canonical: list[str]) -> list[str]:
    wanted = list(canonical)
    if "anime" in canonical and "tv" not in wanted:
        wanted.append("tv")
    return wanted


catalog = json.loads((ROOT / "provider_catalog.json").read_text(encoding="utf-8"))
assert catalog.get("sourceOfTruth") is True
semantics: dict[str, list[str]] = {}
for provider in catalog.get("providers") or []:
    scraper = provider.get("scraper") if isinstance(provider, dict) else None
    assert isinstance(scraper, dict)
    provider_id = str(scraper.get("id") or provider.get("canonicalId") or "").strip().casefold()
    assert provider_id and provider_id not in semantics
    semantics[provider_id] = values(
        scraper.get("canonicalSupportedTypes") or scraper.get("supportedTypes"),
        f"provider_catalog.json:{provider_id}",
        CANONICAL,
    )
assert len(semantics) == EXPECTED, (len(semantics), EXPECTED)

projected = 0
anime_only = 0
canonical_movie_anime = 0
for relative in ("manifest.json", "vf/manifest.json", "no-anime/manifest.json", "vf-no-anime/manifest.json"):
    path = ROOT / relative
    if not path.is_file():
        continue
    manifest = json.loads(path.read_text(encoding="utf-8"))
    no_anime = relative in ("no-anime/manifest.json", "vf-no-anime/manifest.json")
    ids: set[str] = set()
    for row in manifest.get("scrapers") or []:
        provider_id = str(row.get("id") or "").strip().casefold()
        assert provider_id and provider_id not in ids, f"{relative}: duplicate provider {provider_id}"
        ids.add(provider_id)
        assert provider_id in semantics, f"{relative}:{provider_id}: missing current semantics"
        canonical = semantics[provider_id]
        expected_canonical = [value for value in canonical if not (no_anime and value == "anime")]
        transport = values(row.get("supportedTypes"), f"{relative}:{provider_id}:supportedTypes", TRANSPORT)
        explicit = row.get("canonicalSupportedTypes")
        if explicit:
            assert values(
                explicit,
                f"{relative}:{provider_id}:canonicalSupportedTypes",
                CANONICAL,
            ) == expected_canonical
        wanted = transport_for(expected_canonical)
        assert transport == wanted, (relative, provider_id, canonical, transport, wanted)
        assert ("movie" in transport) == ("movie" in expected_canonical), (
            relative,
            provider_id,
            canonical,
            transport,
        )
        if no_anime:
            assert "anime" not in transport, (relative, provider_id, transport)
        if "anime" in expected_canonical:
            assert "tv" in transport, (relative, provider_id, transport)
        projected += 1
        anime_only += int(canonical == ["anime"])
        canonical_movie_anime += int("movie" in canonical and "anime" in canonical)
    assert ids <= set(semantics), f"{relative}: projection escaped current visible catalogue"

assert projected >= EXPECTED
assert anime_only > 0

materializer = (ROOT / "scripts/materialize_provider_v3_all.py").read_text(encoding="utf-8")
assert 'if "anime" in canonical and "tv" not in wanted:' in materializer
assert 'wanted.append("tv")' in materializer
assert 'wanted.append("series")' not in materializer
assert 'item in {"movie", "tv", "anime", "series"}' not in materializer
assert 'for compatible in ("tv", "movie"):' not in materializer
assert 'wanted = ["anime", "tv", "movie"]' not in materializer

enforcer = (ROOT / "scripts/enforce_provider_v3_semantic_transport_contract_v5.py").read_text(encoding="utf-8")
assert 'def project_launch_types(canonical: list[str]) -> list[str]:' in enforcer
launch_projection_body = enforcer.split('def project_launch_types(canonical: list[str]) -> list[str]:', 1)[1].split('\ndef catalog_semantic_types()', 1)[0]
assert 'if "anime" in canonical and "tv" not in wanted:' in launch_projection_body
assert 'wanted.append("tv")' in launch_projection_body
assert 'wanted.append("series")' not in launch_projection_body
assert 'def normalized_launch_types(values: object) -> list[str]:' in enforcer
assert 'def normalized_transport_types(values: object) -> list[str]:' not in enforcer
assert 'supportedTypes launch aliases only' in enforcer
assert '"series"' not in launch_projection_body
assert 'expected=46' not in enforcer
assert 'projection_visible_provider_ids()' in enforcer

media_migration = enforcer.split('def patch_media_transport() -> bool:', 1)[1].split('\ndef patch_materializer() -> bool:', 1)[0]
assert 'NUVIO_GLOBAL_CANONICAL_ANIME_PROVIDER_ABI_V35' in media_migration
assert 'if(canonical==="anime")return"anime";' in media_migration
assert 'tmdb-data-contract-launch-gate-v35-canonical-anime-provider-abi' in media_migration
media_source = (ROOT / "scripts/provider_patches/global_media_type_resolution_v1.py").read_text(encoding="utf-8")
provider_transport = media_source.split("function providerTransport(canonical,namespace){", 1)[1].split("function namespaceCandidates", 1)[0]
assert 'if(canonical==="anime")return namespace==="movie"?"movie":"tv";' not in provider_transport
assert 'if(semantic.indexOf(ns)>=0)return ns;' not in provider_transport
assert 'if(canonical==="anime")return namespace==="movie"?"movie":"tv";' in media_migration, "migration must keep detecting the retired rewrite"
assert "return False" in media_migration, "media migration must remain validation-only"
assert 'anime semantic/TV transport split failed' not in enforcer
assert 'canonical anime provider ABI lost' in enforcer
assert 'declared anime->tv provider alias not honored' in enforcer

reapply = (ROOT / "scripts/reapply_published_overrides.py").read_text(encoding="utf-8")
assert 'def projected_transport_types(semantic_types: object) -> list[str]:' in reapply
reapply_transport_body = reapply.split('def projected_transport_types(semantic_types: object) -> list[str]:', 1)[1].split('\ndef semantic_manifest_types(', 1)[0]
assert 'if "anime" in semantic and "tv" not in transport:' in reapply_transport_body
assert 'transport.append("tv")' in reapply_transport_body
assert 'transport.append("series")' not in reapply_transport_body
assert '"series"' not in reapply_transport_body

reconciler = (ROOT / "scripts/reconcile_provider_catalog_media_types.py").read_text(encoding="utf-8")
assert 'provider_catalog.json must remain sourceOfTruth' in reconciler
migration = (ROOT / "scripts/enforce_provider_v3_semantic_transport_contract_v5.py").read_text(encoding="utf-8")
assert "canonicalSupportedTypes is manifest-only transport metadata" in migration
assert 'canonical = normalized_types(scraper.get("supportedTypes"))' in migration
assert 'ROOT / "vf" / "manifest.json": ("vf", False)' in reconciler
assert 'ROOT / "vf-no-anime" / "manifest.json": ("vf", True)' in reconciler
assert 'visible_provider_count' not in reconciler
assert 'TRANSPORT = CANONICAL | {"series"}' not in reconciler
assert 'out.append("series")' not in reconciler
assert 'no_series_synthesis=true' in reconciler

machine = json.loads((ROOT / "automation/provider-v3-architecture.json").read_text(encoding="utf-8"))
assert machine["media_types"]["anime_only_transport_compatibility"] == ["anime", "tv"]

print(
    "provider anime semantic/transport contract passed "
    f"providers={len(semantics)} projected_rows={projected} anime_only={anime_only} movie_anime={canonical_movie_anime} "
    "rule=no-artificial-movie+anime-tv-alias+no-series-synthesis"
)

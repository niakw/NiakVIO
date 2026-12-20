#!/usr/bin/env python3
"""Materialize every clean Provider v3 bundle from one cross-device source of truth.

Provider JavaScript is device-agnostic. TV, Mobile and Desktop manifests may select
or disable providers, but they must all reference the exact same materialized JS
bytes for a given provider/version.

Source:
  ProviderBase v3 + structured provider DATA + owned PROVIDER.* / CORE.* Lego.

Forbidden as executable seeds:
  published legacy provider JS, upstream provider JS, per-device JS forks.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from provider_base_store import (  # noqa: E402
    build_base_from_seed,
    build_clean_provider_seed,
    build_provider_data_model,
    canonical_id,
    compose_provider_bundle,
    NON_EXECUTABLE_KNOWLEDGE_HOSTS,
    provider_model_has_executable_plan,
    provider_model_has_identity_execution_plan,
    provider_route_has_fixed_content_identity,
)
from apply_provider_overrides import apply_overrides  # noqa: E402
from provider_patch_blocks import owned_span, validate_managed_fixes  # noqa: E402
from provider_byte_stability import verify_bytes  # noqa: E402
from provider_v3_minimizer import minimize_text, validate_transform  # noqa: E402
from current_provider_scope import projection_active_provider_ids  # noqa: E402
from provider_materialization_generation import materialization_generation  # noqa: E402

DEFAULT_SOURCE_MANIFEST = ROOT / "manifest.json"
DEFAULT_SOURCE_CATALOG = ROOT / "provider_catalog.json"
DEFAULT_OVERRIDES = ROOT / "provider-overrides.json"
DEFAULT_STATIC_KNOWLEDGE = ROOT / "automation" / "provider-v3-static-knowledge.json"
DEFAULT_OUT = ROOT / "providers"
DEFAULT_REPORT = ROOT / "provider-v3-materialization.json"

# PROVIDER_V3_FINAL_STAGE_MINIMIZER_GATE_V1
FINAL_MINIMIZER_ENV = "NIAKVIO_PROVIDER_V3_FINAL_MINIMIZE"
MATERIALIZE_VALIDATION_CONCURRENCY_ENV = "NUVIO_MATERIALIZE_VALIDATION_CONCURRENCY"


def materialization_validation_concurrency(provider_count: int) -> int:
    """Bound independent syntax validators without weakening their isolation."""
    # PROVIDER_V3_PARALLEL_BYTE_VALIDATION_V1
    count = max(1, int(provider_count))
    raw = str(os.environ.get(MATERIALIZE_VALIDATION_CONCURRENCY_ENV) or "").strip()
    if raw:
        try:
            requested = int(raw)
        except ValueError as exc:
            raise ValueError(f"invalid {MATERIALIZE_VALIDATION_CONCURRENCY_ENV}: {raw}") from exc
        return max(1, min(requested, 8, count))
    cpu = max(1, int(os.cpu_count() or 1))
    # Each task preserves the canonical validator process + nested node --check.
    # Keep the default conservative on GitHub runners while allowing larger hosts
    # to amortize catalogue-wide validation without one process chain per provider
    # being serialized behind the previous provider.
    return max(1, min(4, count, max(2, cpu)))

def materialization_context() -> str:
    context = str(os.environ.get("NUVIO_PROVIDER_V3_CONTEXT") or "workspace").strip().casefold()
    if context not in {"workspace", "release", "main"}:
        raise ValueError(f"invalid NUVIO_PROVIDER_V3_CONTEXT: {context}")
    return context

def final_minimizer_enabled(context: str | None = None) -> bool:
    current = str(context or materialization_context()).strip().casefold()
    raw = str(os.environ.get(FINAL_MINIMIZER_ENV) or "").strip().casefold()
    false_values = {"", "0", "false", "no", "off"}
    true_values = {"1", "true", "yes", "on"}
    if raw not in false_values | true_values:
        raise ValueError(f"invalid {FINAL_MINIMIZER_ENV}: {raw}")
    requested = raw in true_values
    if requested and current not in {"release", "main"}:
        raise ValueError(
            f"{FINAL_MINIMIZER_ENV}=1 is forbidden in {current} context; "
            "minimization is final-stage only"
        )
    return requested and current in {"release", "main"}


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: object required")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def origin(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        parsed = urlparse(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return ""
        return f"{parsed.scheme}://{parsed.hostname.casefold()}"
    except ValueError:
        return ""


def _identity_route_allowed(value: object) -> bool:
    text = str(value or "").strip()
    lowered = text.casefold()
    if not text or "${" in text or "encodeuricomponent(" in lowered:
        return False
    if re.search(r"(?:[?&])q=ponyfill(?:&|$)", lowered):
        return False
    return lowered.rstrip("/") not in {"/license", "license"}


def _identity_mode_from_plan(
    routes: list[str],
    api_recipe: dict[str, Any] | None,
) -> str:
    candidates: list[str] = []
    if isinstance(api_recipe, dict):
        for key in ("searchRoute", "search_route", "directRoute", "direct_route"):
            value = str(api_recipe.get(key) or "").strip()
            if value:
                candidates.append(value)
    candidates.extend(str(value or "").strip() for value in routes)
    candidates = [value for value in candidates if _identity_route_allowed(value)]

    # External identifiers are derived by Core from the same authoritative TMDB
    # metadata request. They therefore need metadata before the provider runs.
    if any(
        re.search(r"\{imdb(?:_?id)?\}|(?:[?&])imdb(?:_?id)?=", value, re.I)
        for value in candidates
    ):
        return "external_id"

    # Only plans that actually consume title/query/slug metadata are catalogue
    # plans. Merely knowing an official site/API must never force a TMDB
    # preflight across every provider.
    if any(
        re.search(
            r"\{(?:query|title|slug)\}"
            r"|/(?:search|recherche)(?:[/?#]|$)"
            r"|(?:[?&])(?:s|q|query|keyword|search|story)="
            r"|/template-php/[^?#]*fetch\.php(?:[?#]|$)",
            value,
            re.I,
        )
        for value in candidates
    ):
        return "catalog_search"

    return "tmdb_direct"


def identity_input(
    patch: dict[str, Any],
    routes: list[str] | None = None,
    api_recipe: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # PROVIDER_TYPED_RESOLVER_IDENTITY_V8
    # Fresh terminal stream proof for a typed TMDB resolver is stronger than
    # stale catalogue/search routes carried as historical candidate knowledge.
    if isinstance(api_recipe, dict) and str(api_recipe.get("recipeKind") or "") == "typed-resolver-api":
        return {
            "mode": "tmdb_direct",
            "requiresTmdbBeforeRun": False,
            "requiredFields": ["tmdbId", "mediaType"],
        }
    raw = patch.get("identity_input")
    if not isinstance(raw, dict):
        mode = _identity_mode_from_plan(list(routes or []), api_recipe)
        return {
            "mode": mode,
            "requiresTmdbBeforeRun": mode != "tmdb_direct",
            "requiredFields": (
                ["title", "mediaType"]
                if mode == "catalog_search"
                else ["tmdbId", "mediaType"]
            ),
        }
    mode = str(raw.get("mode") or "tmdb_direct").strip().casefold()
    # Pre-Provider-v3 onboarding briefly emitted tmdb_title_year for
    # title/year-hydrated catalogue resolvers. Preserve that execution meaning
    # during migration instead of letting stale structured DATA abort a full
    # rematerialization transaction.
    legacy_aliases = {"tmdb_title_year": "catalog_search"}
    mode = legacy_aliases.get(mode, mode)
    if mode not in {"tmdb_direct", "catalog_search", "external_id"}:
        raise ValueError(f"invalid identity mode: {mode}")
    required = [
        str(v).strip()
        for v in raw.get("required_fields") or raw.get("requiredFields") or []
        if str(v).strip()
    ]
    return {
        "mode": mode,
        "requiresTmdbBeforeRun": bool(
            raw.get(
                "requires_tmdb_before_run",
                raw.get("requiresTmdbBeforeRun", mode != "tmdb_direct"),
            )
        ),
        "requiredFields": required or (
            ["title", "mediaType"]
            if mode == "catalog_search"
            else ["tmdbId", "mediaType"]
        ),
    }


# NIAKVIO_PROVIDER_SOURCE_PLAN_V10
def _runtime_domain_substitutions(patch: dict[str, Any], static_model: dict[str, Any] | None = None) -> dict[str, str]:
    out: dict[str, str] = {}
    # PROVIDER_SEARCH_REQUEST_PLAN_V14: current positive HTTP proof outranks stale
    # historical replacement knowledge for runtime execution.
    protected = {
        str(value or "").strip().casefold()
        for value in [
            *(patch.get("proof_protected_hosts") or []),
            *((static_model or {}).get("proofProtectedHosts") or []),
        ]
        if str(value or "").strip()
    }
    # runtime_domain_replacements is explicit execution DATA. Historical generic
    # replacements remain candidate knowledge unless already promoted there.
    # NIAKVIO_PROVIDER_RUNTIME_DOMAIN_AUTHORITY_V10_1: candidate/history maps are non-executable knowledge.
    for key in ("runtime_domain_replacements",):
        mapping = patch.get(key)
        if not isinstance(mapping, dict):
            continue
        for source, target in mapping.items():
            old = str(source or "").strip().casefold()
            new = str(target or "").strip().casefold()
            if "://" in old:
                old = (urlparse(old).hostname or "").casefold()
            if "://" in new:
                new = (urlparse(new).hostname or "").casefold()
            if old and new and old not in protected:
                out[old] = new
    return out


def _api_recipe_execution_allowed(recipe: dict[str, Any] | None) -> bool:
    """Reject metadata/helper recipes from provider execution authority."""
    if not isinstance(recipe, dict):
        return False
    bases: list[str] = []
    for key in ("base", "api", "baseUrl", "endpoint"):
        value = str(recipe.get(key) or "").strip()
        if value:
            bases.append(value)
    for key in ("directRoute", "movieRoute", "episodeRoute", "searchRoute"):
        value = str(recipe.get(key) or "").strip()
        if value.startswith(("http://", "https://")):
            bases.append(value)
    for value in bases:
        try:
            host = (urlparse(value).hostname or "").casefold().rstrip(".")
        except ValueError:
            return False
        if host and host in NON_EXECUTABLE_KNOWLEDGE_HOSTS:
            return False
    return True


def provider_patch_has_owned_identity_lego_execution(patch: dict[str, Any]) -> bool:
    """Return whether current provider-owned Lego + identity DATA is executable authority.

    This is execution authority only. It does not create route-proof/runtime
    evidence or claim playback. The same predicate is shared by full and
    targeted materialization so canonical rebuilds cannot strip a runtime that
    targeted publication already validated.
    """
    scripts = [
        str(value).strip()
        for value in (patch.get("provider_lego_scripts") or [])
        if str(value).strip()
    ]
    identity = patch.get("identity_input") if isinstance(patch.get("identity_input"), dict) else {}
    required = {
        str(value).strip()
        for value in (identity.get("required_fields") or [])
        if str(value).strip()
    }
    mode = str(identity.get("mode") or "").strip().casefold()
    # Provider-owned Legos consume the same identity contract as ProviderBase.
    # Catalogue search is title-driven after Core's TMDB preflight; requiring a
    # tmdbId here made valid title+mediaType Legos impossible to rematerialize.
    required_by_mode = {
        "tmdb_direct": {"tmdbId", "mediaType"},
        "catalog_search": {"title", "mediaType"},
        # Preserve the existing minimum external-id contract. Individual Legos
        # may require additional IDs (IMDb, etc.) in their own DATA.
        "external_id": {"tmdbId", "mediaType"},
    }
    preflight_required_by_mode = {
        # Direct TMDB execution already receives tmdbId+mediaType from Core.
        "tmdb_direct": False,
        # Search/external modes need the declared metadata-hydration preflight.
        "catalog_search": True,
        "external_id": True,
    }
    required_identity = required_by_mode.get(mode)
    expected_preflight = preflight_required_by_mode.get(mode)
    return bool(
        scripts
        and all(value.startswith("scripts/provider_patches/") for value in scripts)
        and required_identity is not None
        and expected_preflight is not None
        and (identity.get("requires_tmdb_before_run") is True) == expected_preflight
        and required_identity <= required
    )


def provider_model(
    provider_id: str,
    patch: dict[str, Any],
    capability: dict[str, Any],
    static_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    fixed = patch.get("fixed_endpoint")
    fixed = fixed if isinstance(fixed, dict) else {}
    static_model = static_row.get("model") if isinstance(static_row, dict) and isinstance(static_row.get("model"), dict) else {}

    official_site = str(patch.get("official_site") or static_model.get("officialSite") or static_model.get("knownSite") or "").strip() or None
    official_hub = str(patch.get("official_hub") or static_model.get("officialHub") or "").strip() or None
    official_api = str(patch.get("official_api") or static_model.get("officialApi") or "").strip() or None
    fixed_api = str(fixed.get("api") or static_model.get("fixedApi") or "").strip() or None

    # NIAKVIO_PROVIDER_RUNTIME_ORIGIN_HUB_SEPARATION_V21
    # A hub is discovery/address knowledge, not an execution backend. Keep its
    # origin only when the same origin is independently authoritative as the
    # provider site/API/fixed API. This prevents Telegram/status hubs from
    # receiving provider-relative player/API routes.
    runtime_authorities: list[str] = []
    for value in (official_site, official_api, fixed_api):
        item = origin(value)
        if item and not item.endswith(".invalid") and item not in runtime_authorities:
            runtime_authorities.append(item)
    hub_origin = origin(official_hub)
    origins: list[str] = list(runtime_authorities)
    for value in (static_model.get("origins") or []):
        item = origin(value)
        if not item or item.endswith(".invalid"):
            continue
        if item == hub_origin and item not in runtime_authorities:
            continue
        if item not in origins:
            origins.append(item)

    observed_urls: list[str] = []
    for value in [*(patch.get("learned_urls") or []), *(static_model.get("observedUrls") or [])]:
        item = str(value).strip()
        if item and "old.invalid" not in item and item not in observed_urls:
            observed_urls.append(item)
    # Explicit current endpoints are safe provenance facts and help generic
    # route expansion without importing historical/upstream executable code.
    for value in (official_site, official_api, fixed_api):
        item = str(value or "").strip()
        if item and item not in observed_urls:
            observed_urls.append(item)

    # PROVIDER_V3_ROUTE_PROOF_AUTHORITY_V5
    patch_proof = int(patch.get("route_proof_version") or 0)
    static_proof = int(static_model.get("routeProofVersion") or 0)

    def proof5_rows(value: object) -> list[dict[str, Any]]:
        return [
            dict(row) for row in (value or [])
            if isinstance(row, dict) and int(row.get("proofModelVersion") or 0) >= 5
        ] if isinstance(value, list) else []

    patch_routes = [
        str(value).strip() for value in (patch.get("learned_routes") or [])
        if str(value).strip()
        and str(value).strip() != "/"
        and not provider_route_has_fixed_content_identity(value)
    ]
    patch_recipe = patch.get("api_recipe") if isinstance(patch.get("api_recipe"), dict) else None
    patch_recipe_proof = int(patch_recipe.get("proofModelVersion") or 0) if isinstance(patch_recipe, dict) else 0
    patch_search_plan = proof5_rows(patch.get("search_request_plan"))
    patch_provider_value_plan = proof5_rows(patch.get("provider_value_plan"))
    patch_external_identity_plan = proof5_rows(patch.get("external_identity_plan"))
    # MATERIALIZER_EXECUTION_AUTHORITY_MONOTONIC_V25
    patch_has_execution_authority = bool(
        patch_proof >= 5 and (
            patch_routes
            or (patch_recipe is not None and patch_recipe_proof >= 5)
            or patch_search_plan
            or patch_provider_value_plan
            or patch_external_identity_plan
        )
    )
    proof_version = max(patch_proof, static_proof)

    # BULK_OFFLINE_LIVE_UNVERIFIED_EXECUTION_AUTHORITY_V1
    # The WAF-limited onboarding path already validates the exact staged Provider
    # v3 model with provider_model_has_executable_plan() and
    # provider_model_has_identity_execution_plan() before activation.  It must
    # remain executable after canonical rematerialization even though it
    # deliberately has no live route proof yet.  Preserve the same provider-owned
    # learned routes as *execution authority only*; never promote routeProofVersion
    # or runtime evidence from this condition.
    offline_live_unverified = (
        str(capability.get("validation") or "").strip().casefold()
        == "bulk_offline_contract_live_unverified"
    )
    offline_route_model = {"routes": list(patch_routes)}
    offline_routes_executable = bool(
        offline_live_unverified
        and patch_routes
        and provider_model_has_executable_plan(offline_route_model)
        and provider_model_has_identity_execution_plan(offline_route_model)
    )
    owned_identity_lego_routes_executable = bool(
        provider_patch_has_owned_identity_lego_execution(patch)
        and patch_routes
        and provider_model_has_executable_plan(offline_route_model)
        and provider_model_has_identity_execution_plan(offline_route_model)
    )

    routes: list[str] = []
    route_values = patch_routes if (
        patch_has_execution_authority
        or offline_routes_executable
        or owned_identity_lego_routes_executable
    ) else [
        *(patch.get("learned_routes") or []), *(static_model.get("routes") or [])
    ]
    if proof_version >= 5 or offline_routes_executable or owned_identity_lego_routes_executable:
        for value in route_values:
            item = str(value).strip()
            if (
                item
                and item != "/"
                and not provider_route_has_fixed_content_identity(item)
                and item not in routes
            ):
                routes.append(item)

    static_recipe = static_model.get("apiRecipe") if isinstance(static_model.get("apiRecipe"), dict) else None
    candidate_recipe = patch_recipe if patch_recipe is not None else (None if patch_has_execution_authority else static_recipe)
    recipe_proof = int(candidate_recipe.get("proofModelVersion") or 0) if isinstance(candidate_recipe, dict) else 0
    recipe_allowed = _api_recipe_execution_allowed(candidate_recipe)
    api_recipe = candidate_recipe if proof_version >= 5 and recipe_proof >= 5 and recipe_allowed else None
    if isinstance(candidate_recipe, dict) and not recipe_allowed:
        helper_routes = {
            str(candidate_recipe.get(key) or "").strip()
            for key in ("directRoute", "movieRoute", "episodeRoute", "searchRoute")
            if str(candidate_recipe.get(key) or "").strip()
        }
        routes = [route for route in routes if route not in helper_routes]

    def execution_list(patch_key: str, static_key: str) -> list[dict[str, Any]]:
        if patch_has_execution_authority:
            value = patch.get(patch_key)
        else:
            value = patch.get(patch_key) or static_model.get(static_key)
        return [dict(row) for row in (value or []) if isinstance(row, dict)] if isinstance(value, list) else []

    def execution_strings(patch_key: str, static_key: str, limit: int) -> list[str]:
        if patch_has_execution_authority:
            value = patch.get(patch_key)
        else:
            value = patch.get(patch_key) or static_model.get(static_key)
        return [str(item).strip() for item in (value or []) if str(item).strip()][:limit] if isinstance(value, list) else []

    return {
        "knownSite": official_site,
        "strategy": str(
            patch.get("capability")
            or capability.get("strategy")
            or capability.get("capability")
            or static_model.get("strategy")
            or "unknown"
        ).strip().casefold(),
        "officialSite": official_site,
        "officialHub": official_hub,
        "officialApi": official_api,
        "fixedApi": fixed_api,
        "origins": origins,
        "observedUrls": observed_urls,
        "routes": routes,
        "apiRecipe": api_recipe,
        "routeProofVersion": proof_version,
        "proofSearchBases": execution_strings("proof_search_bases", "proofSearchBases", 6),
        # PROVIDER_EXTERNAL_IDENTITY_BASE_V11
        "proofDetailBases": execution_strings("proof_detail_bases", "proofDetailBases", 6),
        # PROVIDER_SEARCH_REQUEST_PLAN_V14
        "proofProtectedHosts": [value.casefold() for value in execution_strings("proof_protected_hosts", "proofProtectedHosts", 24)],
        "searchRequestPlan": execution_list("search_request_plan", "searchRequestPlan")[:6],
        # PROVIDER_RESPONSE_VALUE_CORRELATION_V20
        # PROVIDER_CORRELATED_VALUE_PLAN_V18
        # PROVIDER_VALUE_CAUSAL_DEPTH_V20_5
        "providerValuePlan": execution_list("provider_value_plan", "providerValuePlan")[:12],
        # PROVIDER_STRUCTURED_EXTERNAL_ID_V13
        "externalIdentityPlan": execution_list("external_identity_plan", "externalIdentityPlan")[:4],
        "sourceRuntimeFamily": str(static_model.get("sourceRuntimeFamily") or "unknown"),
        "identityInput": identity_input(patch, routes, api_recipe),
        "strictIdentity": bool(patch.get("strict_identity", False)),
        "strictHtmlIdentity": bool(patch.get("strict_html_identity", False)),
        "outputUrlHostRewrites": patch.get("output_url_host_rewrites") or [],
        "outputLanguageRules": patch.get("output_language_rules") or [],
        "domainSubstitutions": _runtime_domain_substitutions(patch, static_model),
    }


def project_published_semantic_types(entry: dict[str, Any], patch: dict[str, Any]) -> bool:
    """Project provider-owned published capability before transport aliases."""
    values = patch.get("published_types")
    if not isinstance(values, list) or not values:
        return False
    canonical: list[str] = []
    for value in values:
        item = str(value or "").strip().casefold()
        if item in {"movie", "tv", "anime"} and item not in canonical:
            canonical.append(item)
    if not canonical:
        raise ValueError("published_types must contain at least one canonical media type")
    current = [
        str(value or "").strip().casefold()
        for value in (entry.get("canonicalSupportedTypes") or entry.get("supportedTypes") or [])
        if str(value or "").strip().casefold() in {"movie", "tv", "anime"}
    ]
    changed = current != canonical
    entry["canonicalSupportedTypes"] = canonical
    entry["supportedTypes"] = list(canonical)
    return changed


def normalize_anime_transport_compatibility(entry: dict[str, Any]) -> bool:
    """Project canonical media capability onto Nuvio transport aliases."""
    canonical = []
    source = entry.get("canonicalSupportedTypes") or entry.get("supportedTypes") or []
    for value in source:
        item = str(value or "").strip().casefold()
        if item in {"movie", "tv", "anime"} and item not in canonical:
            canonical.append(item)
    if not canonical:
        return False

    wanted = list(canonical)
    if "anime" in canonical and "tv" not in wanted:
        wanted.append("tv")

    current = []
    for value in entry.get("supportedTypes") or []:
        item = str(value or "").strip().casefold()
        if item in {"movie", "tv", "anime"} and item not in current:
            current.append(item)

    before_canonical = [
        str(value or "").strip().casefold()
        for value in entry.get("canonicalSupportedTypes") or []
        if str(value or "").strip().casefold() in {"movie", "tv", "anime"}
    ]
    if current == wanted and before_canonical == canonical:
        return False

    entry["supportedTypes"] = wanted
    if wanted != canonical or "canonicalSupportedTypes" in entry:
        entry["canonicalSupportedTypes"] = canonical
    return True


def base_version(value: object) -> str:
    raw = str(value or "0.0.0").strip() or "0.0.0"
    for token in ("-v3-all-", "-tv-native", "-tv-lab", "-tv-strict"):
        if token in raw:
            return raw.split(token, 1)[0]
    return raw


def active_materialization_rows(
    manifest: dict[str, Any],
    catalog: dict[str, Any] | None,
    *,
    validate_repository_scope: bool,
) -> tuple[list[dict[str, Any]], dict[str, tuple[str, dict[str, Any]]]]:
    """Build the active Global+France materialization input without leaking projections.

    Global rows are materialized directly from manifest.json. Strict France-only
    rows are copied from provider_catalog.json so transport projection can be
    applied to the working copy without polluting the catalogue's semantic
    supportedTypes. Only filename/version are written back to the France-only
    catalogue authority after bytes are produced.
    """
    rows_by_id: dict[str, dict[str, Any]] = {}
    authority: dict[str, tuple[str, dict[str, Any]]] = {}

    for row in manifest.get("scrapers") or []:
        if not isinstance(row, dict) or row.get("enabled") is False:
            continue
        provider_id = canonical_id(str(row.get("id") or ""))
        if not provider_id or provider_id in rows_by_id:
            raise ValueError(f"invalid/duplicate active Global provider id: {provider_id!r}")
        rows_by_id[provider_id] = row
        authority[provider_id] = ("global-manifest", row)

    if isinstance(catalog, dict):
        for record in catalog.get("providers") or []:
            if not isinstance(record, dict):
                continue
            scraper = record.get("scraper")
            projections = record.get("projections")
            if not isinstance(scraper, dict) or not isinstance(projections, dict):
                continue
            if projections.get("general") is not False or projections.get("vf") is not True:
                continue
            if scraper.get("enabled") is False:
                continue
            provider_id = canonical_id(str(record.get("canonicalId") or scraper.get("id") or ""))
            if not provider_id:
                raise ValueError("France-only catalogue row has no provider id")
            if provider_id in rows_by_id:
                raise ValueError(f"{provider_id}: France-only identity collides with Global")
            # Materialization mutates supportedTypes into the Nuvio transport
            # surface. Keep that mutation off the canonical semantic catalogue.
            rows_by_id[provider_id] = dict(scraper)
            authority[provider_id] = ("france-only-catalog", scraper)

    active_ids = set(rows_by_id)
    if validate_repository_scope:
        expected = set(projection_active_provider_ids())
        if active_ids != expected:
            raise ValueError(
                "Global+France active materialization scope mismatch "
                f"missing={sorted(expected-active_ids)} extra={sorted(active_ids-expected)}"
            )

    rows = [rows_by_id[provider_id] for provider_id in sorted(active_ids)]
    return rows, authority


def strict_projection(
    source_manifest: dict[str, Any],
    ids: list[str],
    generation: str,
) -> dict[str, Any]:
    wanted = [canonical_id(v) for v in ids if canonical_id(v)]
    rows_by_id = {
        canonical_id(str(row.get("id") or "")): row
        for row in source_manifest.get("scrapers") or []
        if isinstance(row, dict)
    }
    missing = [provider_id for provider_id in wanted if provider_id not in rows_by_id]
    if missing:
        raise ValueError(f"projection missing providers: {missing}")
    rows = [dict(rows_by_id[provider_id]) for provider_id in wanted]
    return {
        "name": "NiakVIO STRICT CLIENT LAB",
        "version": f"{source_manifest.get('version', '0')}-projection-{generation[:10]}",
        "scrapers": rows,
        "description": (
            "Client validation projection only. Provider JS bytes are the same "
            "cross-device global v3 artifacts used by TV, Mobile and Desktop."
        ),
    }


POST_CORE_FIX_IDS = {"PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1"}


def materialize_all(
    *,
    source_manifest_path: Path = DEFAULT_SOURCE_MANIFEST,
    source_catalog_path: Path | None = None,
    overrides_path: Path = DEFAULT_OVERRIDES,
    output_dir: Path = DEFAULT_OUT,
    report_path: Path = DEFAULT_REPORT,
    static_knowledge_path: Path = DEFAULT_STATIC_KNOWLEDGE,
    project_manifest_path: Path | None = None,
    project_ids: list[str] | None = None,
) -> dict[str, Any]:
    manifest = load(source_manifest_path)
    if source_catalog_path is None and source_manifest_path.resolve() == DEFAULT_SOURCE_MANIFEST.resolve():
        source_catalog_path = DEFAULT_SOURCE_CATALOG
    catalog = (
        load(source_catalog_path)
        if source_catalog_path is not None and source_catalog_path.is_file()
        else None
    )
    overrides = load(overrides_path)
    static_knowledge = load(static_knowledge_path)
    static_rows = static_knowledge.get("providers")
    if static_knowledge.get("legacyProviderJsExecuted") is not False or static_knowledge.get("upstreamJsExecuted") is not False:
        raise ValueError("static Provider v3 knowledge must be knowledge-only")
    if not isinstance(static_rows, dict):
        raise ValueError("static Provider v3 knowledge providers map required")
    patches = overrides.get("provider_patches")
    capabilities = overrides.get("provider_capabilities")
    if not isinstance(patches, dict) or not isinstance(capabilities, dict):
        raise ValueError("provider override maps required")

    context = materialization_context()
    minimize_enabled = final_minimizer_enabled(context)

    validate_repository_scope = source_manifest_path.resolve() == DEFAULT_SOURCE_MANIFEST.resolve()
    rows, authority_by_id = active_materialization_rows(
        manifest,
        catalog,
        validate_repository_scope=validate_repository_scope,
    )
    ids = [canonical_id(str(row.get("id") or "")) for row in rows]
    active_ids = set(ids)
    if not rows or len(set(ids)) != len(ids):
        raise ValueError(
            f"Global+France active identity mismatch rows={len(rows)} unique={len(set(ids))}"
        )

    patch_ids = {canonical_id(v) for v in patches}
    capability_ids = {canonical_id(v) for v in capabilities}
    missing_patches = sorted(set(ids) - patch_ids)
    missing_capabilities = sorted(set(ids) - capability_ids)
    static_ids = {canonical_id(v) for v in static_rows}
    missing_static = sorted(set(ids) - static_ids)
    if missing_patches or missing_capabilities or missing_static:
        raise ValueError(
            f"structured DATA incomplete patches={missing_patches} "
            f"capabilities={missing_capabilities} static={missing_static}"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    report_rows: list[dict[str, Any]] = []
    validation_workers = materialization_validation_concurrency(len(rows))
    pending_validation: list[dict[str, Any]] = []
    print(
        "FIELD_PROVIDER_V3_VALIDATION_POOL "
        f"providers={len(rows)} workers={validation_workers} validator=node-check-isolated",
        flush=True,
    )

    validation_pool = concurrent.futures.ThreadPoolExecutor(max_workers=validation_workers)
    try:
        for index, entry in enumerate(rows, start=1):
            provider_id = canonical_id(str(entry.get("id") or ""))
            patch = patches.get(provider_id)
            capability = capabilities.get(provider_id)
            if not isinstance(patch, dict) or not isinstance(capability, dict):
                raise ValueError(f"{provider_id}: missing structured DATA")
            projected_types = project_published_semantic_types(entry, patch)
            normalize_anime_transport_compatibility(entry)
            print(
                "FIELD_PROVIDER_V3_MATERIALIZE_BEGIN "
                f"index={index} total={len(rows)} provider={provider_id} "
                f"published_types_projected={str(projected_types).lower()}",
                flush=True,
            )

            static_row = static_rows.get(provider_id)
            if not isinstance(static_row, dict):
                raise ValueError(f"{provider_id}: missing durable static knowledge")
            model = provider_model(provider_id, patch, capability, static_row)
            seed = build_clean_provider_seed(
                provider_id,
                entry,
                known_site=model.get("knownSite"),
                provider_model=model,
            )
            base, stripped = build_base_from_seed(
                provider_id,
                seed,
                overrides_path=overrides_path,
            )
            data = build_provider_data_model(
                provider_id,
                entry,
                known_site=model.get("knownSite"),
                provider_model=model,
            )
            bundle = compose_provider_bundle(provider_id, base, data)
            bundle, applied = apply_overrides(
                provider_id,
                bundle,
                phase="discovery",
                include_global_core=True,
                config_path=overrides_path,
            )
            text = bundle.decode("utf-8", errors="strict")

            if text.count("/* BEGIN NIAKVIO_PROVIDER */") != 1:
                raise ValueError(f"{provider_id}: BEGIN PROVIDER cardinality")
            if text.count("/* END NIAKVIO_PROVIDER */") != 1:
                raise ValueError(f"{provider_id}: END PROVIDER cardinality")
            if not text.rstrip().endswith("/* END NIAKVIO_PROVIDER */"):
                raise ValueError(f"{provider_id}: bytes after END PROVIDER")
            if "searchParams.set(" in text or "searchParams.delete(" in text:
                raise ValueError(f"{provider_id}: QuickJS URLSearchParams mutation remains")

            fix_ids = validate_managed_fixes(text)
            config_id = f"PROVIDER.{provider_id.upper()}.CONFIG.V1"
            if config_id not in fix_ids:
                raise ValueError(f"{provider_id}: provider CONFIG Lego missing")
            core_ids = [fix_id for fix_id in fix_ids if fix_id.startswith("CORE.")]
            if not core_ids:
                raise ValueError(f"{provider_id}: no Core Lego materialized")
            boundary = "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
            if text.count(boundary) != 1:
                raise ValueError(
                    f"{provider_id}: Core boundary count={text.count(boundary)} expected=1"
                )
            boundary_at = text.index(boundary)
            provider_fix_positions = []
            core_fix_positions = []
            for fix_id in fix_ids:
                span = owned_span(text, fix_id)
                if span is None:
                    raise ValueError(f"{provider_id}: managed Lego span missing: {fix_id}")
                if fix_id.startswith("PROVIDER.") and fix_id not in POST_CORE_FIX_IDS:
                    provider_fix_positions.append(span[0])
                elif fix_id.startswith("CORE."):
                    core_fix_positions.append(span[0])
            if provider_fix_positions and max(provider_fix_positions) >= boundary_at:
                raise ValueError(f"{provider_id}: Provider Lego found after Core boundary")
            if core_fix_positions and min(core_fix_positions) <= boundary_at:
                raise ValueError(f"{provider_id}: Core Lego found before Core boundary")

            minimizer_report = {
                "enabled": False,
                "savedBytes": 0,
                "transformedLines": 0,
                "skippedReason": "final-stage-only",
            }
            if minimize_enabled:
                minimized = minimize_text(text)
                validate_transform(text, minimized.text)
                text = minimized.text
                minimizer_report = {
                    "enabled": True,
                    "savedBytes": minimized.saved_bytes,
                    "transformedLines": minimized.transformed_lines,
                    "skippedReason": minimized.skipped_reason,
                }

                # Prove final-stage minimization kept Lego ownership and envelope byte-addressable.
                minimized_fix_ids = validate_managed_fixes(text)
                if minimized_fix_ids != fix_ids:
                    raise ValueError(f"{provider_id}: minimizer changed managed Lego ownership")
                if text.count("/* BEGIN NIAKVIO_PROVIDER */") != 1 or text.count("/* END NIAKVIO_PROVIDER */") != 1:
                    raise ValueError(f"{provider_id}: minimizer changed Provider v3 envelope")
                if text.count(boundary) != 1:
                    raise ValueError(f"{provider_id}: minimizer changed Core boundary")
            bundle = text.encode("utf-8")
            pending_validation.append({
                "provider_id": provider_id,
                "entry": entry,
                "authority": authority_by_id[provider_id],
                "bundle": bundle,
                "data": data,
                "stripped": stripped,
                "fix_ids": fix_ids,
                "core_ids": core_ids,
                "applied": applied,
                "minimizer_report": minimizer_report,
                "future": validation_pool.submit(verify_bytes, bundle),
            })

        # Resolve futures in original catalogue order. Validation itself overlaps,
        # while filenames, manifest rows, generation hash and report ordering remain
        # byte-for-byte deterministic relative to sequential materialization.
        for pending in pending_validation:
            provider_id = str(pending["provider_id"])
            entry = pending["entry"]
            bundle = pending["bundle"]
            future = pending["future"]
            try:
                verified_bundle, byte_validation = future.result()
            except Exception as exc:
                raise RuntimeError(
                    f"{provider_id}: materialized provider artifact validation failed: {exc}"
                ) from exc
            if verified_bundle != bundle:
                raise AssertionError(
                    f"{provider_id}: materialized byte validator rewrote provider bytes"
                )
            bundle = verified_bundle

            digest = hashlib.sha256(bundle).hexdigest()
            filename = f"{provider_id}-{digest[:16]}.js"
            relative = f"providers/{filename}"
            (output_dir / filename).write_bytes(bundle)

            entry["filename"] = relative
            entry["version"] = base_version(entry.get("version"))
            authority_name, authority_row = pending["authority"]
            if authority_name == "france-only-catalog":
                # Keep catalogue semantics untouched; only publication identity
                # belongs to this materialization transaction.
                authority_row["filename"] = relative
                authority_row["version"] = base_version(authority_row.get("version"))
            elif authority_name != "global-manifest":
                raise ValueError(f"{provider_id}: unknown materialization authority {authority_name!r}")

            data = pending["data"]
            fix_ids = pending["fix_ids"]
            core_ids = pending["core_ids"]
            report_rows.append({
                "provider": provider_id,
                "file": relative,
                "sha256": digest,
                "providerDataSha256": hashlib.sha256(
                    json.dumps(
                        data,
                        ensure_ascii=False,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ).hexdigest(),
                "baseStrippedGeneratedCore": bool(pending["stripped"]),
                "fixIds": fix_ids,
                "coreCount": len(core_ids),
                "applied": pending["applied"],
                "deviceSpecificJs": False,
                "devices": ["tv", "mobile", "desktop"],
                "legacyProviderJsExecuted": False,
                "upstreamJsExecuted": False,
                "byteValidation": {
                    "tool": byte_validation.get("tool"),
                    "toolVersion": byte_validation.get("toolVersion"),
                    "phase": byte_validation.get("phase"),
                    "sourceSha256": byte_validation.get("sourceSha256"),
                    "fixedPointVerified": bool(byte_validation.get("fixedPointVerified")),
                },
                "minimizer": pending["minimizer_report"],
            })
    finally:
        validation_pool.shutdown(wait=True, cancel_futures=True)

    generation = materialization_generation(report_rows)
    manifest["version"] = str(manifest.get("version") or "0")
    manifest["description"] = (
        "NiakVIO Provider v3 production artifacts. One Provider JS per provider/version "
        "for TV, Mobile and Desktop; client manifests only project these same bytes."
    )
    write_json(source_manifest_path, manifest)
    if catalog is not None and source_catalog_path is not None:
        write_json(source_catalog_path, catalog)

    context = str(os.environ.get("NUVIO_PROVIDER_V3_CONTEXT") or "workspace").strip().casefold()
    if context not in {"workspace", "release", "main"}:
        raise ValueError(f"invalid NUVIO_PROVIDER_V3_CONTEXT: {context}")
    report = {
        "schemaVersion": 3,
        "sourceSha": os.environ.get("GITHUB_SHA") or "",
        "context": context,
        "generation": generation,
        "providerCount": len(report_rows),
        "activeProviderIdentityCount": len(active_ids),
        "expectedProviderCount": len(active_ids),
        "byteValidationConcurrency": validation_workers,
        "providers": report_rows,
        "devicePolicy": {
            "providerJsIsDeviceAgnostic": True,
            "devices": ["tv", "mobile", "desktop"],
            "perDeviceProviderForkAllowed": False,
            "clientManifestProjectionAllowed": True,
        },
        "publication": context in {"release", "main"},
        "mainTouched": context == "main",
        "legacyProviderJsExecuted": False,
        "upstreamJsExecuted": False,
        "staticKnowledgeFile": static_knowledge_path.relative_to(ROOT).as_posix(),
        "staticKnowledgeProviderCount": len(static_rows),
    }
    write_json(report_path, report)

    if project_manifest_path is not None:
        ids_for_projection = project_ids or []
        if not ids_for_projection:
            raise ValueError("project manifest requested without project ids")
        write_json(
            project_manifest_path,
            strict_projection(
                {
                    "version": manifest.get("version"),
                    "scrapers": rows,
                },
                ids_for_projection,
                generation,
            ),
        )

    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-manifest", type=Path, default=DEFAULT_SOURCE_MANIFEST)
    parser.add_argument("--source-catalog", type=Path)
    parser.add_argument("--overrides", type=Path, default=DEFAULT_OVERRIDES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--static-knowledge", type=Path, default=DEFAULT_STATIC_KNOWLEDGE)
    parser.add_argument("--project-manifest", type=Path)
    parser.add_argument("--project-ids", default="")
    args = parser.parse_args()

    project_ids = [
        value.strip()
        for value in str(args.project_ids or "").split(",")
        if value.strip()
    ]
    report = materialize_all(
        source_manifest_path=args.source_manifest.resolve(),
        source_catalog_path=(
            args.source_catalog.resolve()
            if args.source_catalog is not None
            else None
        ),
        overrides_path=args.overrides.resolve(),
        output_dir=args.output_dir.resolve(),
        report_path=args.report.resolve(),
        static_knowledge_path=args.static_knowledge.resolve(),
        project_manifest_path=(
            args.project_manifest.resolve()
            if args.project_manifest is not None
            else None
        ),
        project_ids=project_ids,
    )
    print(
        "FIELD_PROVIDER_V3_ALL_MATERIALIZED "
        f"providers={report['providerCount']} generation={report['generation'][:16]} "
        "devices=tv,mobile,desktop"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

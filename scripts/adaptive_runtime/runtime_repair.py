#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Provider-agnostic adaptive layer for the strict runtime repair engine."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlparse

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from brain_positive_program_memory import (
    provider_program_fingerprint as positive_program_fingerprint,
    provider_request_recipes as positive_program_request_recipes,
    provider_routes as positive_program_routes,
    provider_user_agent as positive_program_user_agent,
)
BASE_PATH = ROOT / "scripts" / "runtime_repair.py"
_spec = importlib.util.spec_from_file_location("_nuvio_runtime_repair_base", BASE_PATH)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"cannot load base runtime repair engine: {BASE_PATH}")
_base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base)
for _name in dir(_base):
    if not _name.startswith("__"):
        globals()[_name] = getattr(_base, _name)

DEFAULT_WORKER_USER_AGENT = (
    "Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
)
INFRASTRUCTURE_HOSTS = {
    "api.themoviedb.org", "graphql.anilist.co", "kitsu.io",
    "arm.haglund.dev", "v3-cinemeta.strem.io", "raw.githubusercontent.com",
    "github.com", "npms.io", "lodash.com", "openjsf.org", "underscorejs.org",
    "google.com", "google.co.in", "support.google.com", "www.google.com", "www.google.co.in",
    "bing.com", "www.bing.com", "duckduckgo.com", "html.duckduckgo.com",
    "yandex.com", "www.yandex.com", "googletagmanager.com", "google-analytics.com",
    "gstatic.com", "www.gstatic.com",
    "static.cloudflareinsights.com", "cloudflareinsights.com", "connect.facebook.net",
    "doubleclick.net", "googlesyndication.com",
}
ADAPTIVE_MARKERS = (
    "/* NUVIO_ADAPTIVE_RUNTIME_RECOVERY_V",
    "/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5",
)
ADAPTIVE_CALL = '})(typeof globalThis!=="undefined"?globalThis:this,'
SAFE_STRUCTURED_PARSE_PROFILE = "safe_structured_parse"
HTML_CLASS_TOKEN_PROFILE = "html_class_token_exact_v1"
CAUSAL_STRATEGY_BASES = {
    "provider_transport_gap": "provider_origin_failover_v1",
    "transport_blocked": "provider_origin_failover_v1",
    "route_proven_gap": "proven_route_terminal_traversal_v1",
    "search_gap": "search_contract_inference_v1",
    "content_identity_gap": "identity_alias_search_traversal_v1",
    "chain_terminal_gap": "chain_terminal_extractor_v1",
    "candidate_replay_gap": "retained_candidate_replay_v1",
    "media_extraction_gap": "player_media_extractor_v1",
    "variant_coverage_gap": "player_media_extractor_v1",
    "playback_context_gap": "player_media_extractor_v1",
    "unknown_failure": "adaptive_runtime_recovery",
}
POST_EXHAUSTION_STRATEGY_PROFILES = {
    "provider_positive_program_replay_v1",
    "transport_request_differential_v1",
    "transport_request_differential_v2",
    "route_transition_graph_v1",
    "route_transition_graph_v2",
    "route_transition_graph_v3",
    "route_transition_graph_v4",
    "route_transition_graph_v5",
    "route_transition_graph_v6",
    "route_transition_graph_v7",
    "route_transition_graph_v8",
    "route_transition_graph_v9",
    "route_transition_graph_v10",
    "route_transition_graph_v11",
    "route_transition_graph_v12",
    "route_transition_graph_v13",
    "route_transition_graph_v14",
    "route_transition_graph_v15",
    "route_transition_graph_v16",
    "route_transition_graph_v17",
    "route_transition_graph_v18",
    "route_transition_graph_v19",
    "route_transition_graph_v20",
    "route_transition_graph_v21",
    "route_transition_graph_v22",
    "route_transition_graph_v23",
    "route_transition_graph_v24",
    "route_transition_graph_v25",
    "route_transition_graph_v26",
    "route_transition_graph_v27",
    "route_transition_graph_v28",
    "route_transition_graph_v29",
    "route_transition_graph_v30",
    "route_transition_graph_v31",
    "route_transition_graph_v32",
    "route_transition_graph_v33",
    "route_transition_graph_v34",
    "route_transition_graph_v35",
    "route_transition_graph_v36",
    "route_transition_graph_v37",
    "route_transition_graph_v38",
    "route_transition_graph_v39",
    "route_transition_graph_v40",
    "route_transition_graph_v41",
    "route_transition_graph_v42",
    "route_transition_graph_v43",
    "route_transition_graph_v44",
    "route_transition_graph_v45",
    "route_transition_graph_v46",
    "route_transition_graph_v47",
    "route_transition_graph_v48",
    "route_transition_graph_v49",
    "route_transition_graph_v50",
    "route_transition_graph_v51",
    "route_transition_graph_v52",
    "route_peer_transition_replay_v1",
    "terminal_transition_graph_v1",
    "terminal_transition_graph_v2",
    "terminal_transition_graph_v3",
    "terminal_transition_graph_v4",
    "terminal_transition_graph_v5",
    "terminal_transition_graph_v6",
    "terminal_transition_graph_v7",
    "terminal_transition_graph_v8",
    "terminal_transition_graph_v9",
    "terminal_transition_graph_v10",
    "terminal_transition_graph_v11",
    "terminal_transition_graph_v12",
    "terminal_transition_graph_v13",
    "terminal_transition_graph_v14",
    "terminal_request_program_inference_v1",
    "candidate_divergence_trace_v1",
    "candidate_request_program_replay_v1",
    "player_protocol_family_replay_v1",
    "media_response_shape_inference_v1",
    "search_contract_inference_v1",
    "search_response_route_binding_v1",
    "identity_alias_search_traversal_v1",
    "runtime_response_salvage_v1",
    "catalogue_inline_token_resolver_v2",
    "document_request_contract_mining_v1",
    "document_request_contract_mining_v2",
    "external_player_script_request_bootstrap_v1",
    "player_response_continuation_v1",
    "player_script_request_bootstrap_v1",
    "document_request_contract_mining_v6",
    "document_request_contract_mining_v5",
    "document_request_contract_mining_v4",
    "document_request_contract_mining_v3",
    "provider_session_bootstrap_replay_v1",
    HTML_CLASS_TOKEN_PROFILE,
}
# `excluded` is not an availability/runtime failure. It represents a deliberate
# policy/safety exclusion and therefore must not be turned into an unattended
# network-repair attempt. Every other non-healthy/non-playable observation is a
# repair input; the repair loop remains bounded and still requires strict
# before/after playable evidence before accepting a generated candidate.
NON_REPAIRABLE_POLICY_STATUSES = {"excluded"}
EXPERIENCE_PATH = ROOT / "automation" / "brain-repair-experience.json"
CENSUS_STATUS_PATH = ROOT / "automation" / "provider-census-status.json"
# Only an exact source-Fast reconstruction may temporarily set this.
# New repairs continue to compile against the currently installed generator.
SOURCE_PINNED_PATCH_SCRIPT_PATH: Path | None = None
ROUTE_KEYS = ("documented_routes", "candidate_learned_routes", "learned_routes", "candidate_routes", "routes")
_ROUTE_PLACEHOLDER = re.compile(r"\{(?:query|slug|id|tmdbId|imdbId|year|season|episode|mediaType|type|binding:[A-Za-z0-9_.-]+)\}", re.I)
_REQUEST_PLACEHOLDER = re.compile(r"\{(?:query|queryDots|slug|id|tmdbId|imdbId|year|season|episode|mediaType|type|binding:[A-Za-z0-9_.-]+)\}", re.I)
_ROUTE_OPAQUE = re.compile(r"(?:[A-Za-z0-9+/]{72,}={0,2}|[A-Fa-f0-9]{96,})")
_SAFE_REQUEST_HEADERS = {"accept", "accept-language", "content-type", "origin", "referer", "user-agent"}


def _census_runtime_focus(provider_id: str) -> dict[str, Any]:
    try:
        status = json.loads(CENSUS_STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    wanted = str(provider_id or "").strip().casefold()
    for row in status.get("providers") or []:
        if not isinstance(row, dict) or str(row.get("provider") or "").strip().casefold() != wanted:
            continue
        state = str(row.get("status") or "")
        dominant_issue = str(row.get("dominantIssue") or "")[:240]
        issue = dominant_issue.casefold()
        evidence_depth = " ".join(
            str(value or "").casefold() for value in row.get("evidenceDepth") or []
        )
        profiles = {
            "CHAIN REACHED": {
                "focus": "terminal-chain",
                "direct_role_order": ["player", "api", "episode", "detail", "other"],
                "max_pages": 16, "max_embeds": 20, "max_depth": 4,
            },
            "ROUTE PROVEN": {
                "focus": "proven-route-chain",
                "direct_role_order": ["detail", "episode", "player", "api", "other"],
                "max_pages": 16, "max_embeds": 16, "max_depth": 4,
            },
            "CANDIDATE OK": {
                "focus": "candidate-replay",
                "direct_role_order": ["player", "api", "detail", "episode", "other"],
                "max_pages": 18, "max_embeds": 20, "max_depth": 4,
            },
            "PROVIDER NETWORK BLOCKED": {
                "focus": "transport-first",
                "direct_role_order": ["api", "detail", "player", "episode", "other"],
                "max_pages": 8, "max_embeds": 8, "max_depth": 2,
            },
        }
        identity_failure = any(token in issue for token in (
            "wrong_content",
            "content_identity_mismatch",
            "identity_mismatch",
            "identity_contradiction",
        ))
        candidate_state = state == "CANDIDATE OK"
        chain_evidence = state == "CHAIN REACHED" or "chain_reached" in evidence_depth
        route_state = state == "ROUTE PROVEN"
        structural_state = candidate_state or chain_evidence or route_state
        blocker_class = str(row.get("blockerClass") or "").strip().casefold()
        # BRAIN_TRANSPORT_BARE_TIMEOUT_V1: census may emit the compact
        # dominantIssue "timeout"; it has the same causal owner as
        # provider_network_timeout and must receive transport-first runtime focus.
        network_regression = (
            state in {"REGRESSION PROVIDER", "PROVIDER NETWORK BLOCKED"}
            and any(token in issue for token in (
                "provider_network_exception",
                "provider_network_http_error",
                "provider_network_timeout",
                "timeout",
                "provider_network_dns_error",
                "provider_network_tls_error",
            ))
        )
        if identity_failure:
            result = {
                "focus": "content-identity",
                "direct_role_order": ["search", "detail", "api", "episode", "player", "source", "other"],
                "max_pages": 18,
                "max_embeds": 14,
                "max_depth": 4,
            }
        elif candidate_state:
            result = dict(profiles["CANDIDATE OK"])
        elif chain_evidence:
            # The declarative gap classifier gives chain evidence precedence over
            # a downstream HTTP/timeout symptom. Keep runtime focus on terminal
            # extraction when a REGRESSION row still proves chain_reached.
            result = dict(profiles["CHAIN REACHED"])
        elif route_state:
            result = dict(profiles["ROUTE PROVEN"])
        elif not structural_state and blocker_class == "cloudflare-challenge":
            # The runtime pre-clears the navigation challenge with the browser
            # session and injects bounded cookies. Keep focus on the provider
            # chain instead of re-diagnosing the same WAF wall as transport.
            result = {
                "focus": "cloudflare-cleared-chain",
                "direct_role_order": ["api", "detail", "search", "player", "episode", "other"],
                "max_pages": 14,
                "max_embeds": 12,
                "max_depth": 3,
            }
        elif not structural_state and blocker_class in {"client-js-wasm", "site-antibot-protocol"}:
            result = {
                "focus": "protocol-runtime-chain",
                "direct_role_order": ["api", "detail", "player", "search", "episode", "other"],
                "max_pages": 16,
                "max_embeds": 14,
                "max_depth": 4,
            }
        elif not structural_state and (
            any(token in issue for token in ("waf", "challenge", "blocked"))
            or network_regression
        ):
            # A bare/current transport signal owns NO PROOF / blocked states.
            # Once the census has stronger structural proof (route, chain or
            # retained candidate), do not erase that causal depth merely
            # because one downstream observation also contains a WAF label.
            # The richer Brain adapter can still route a proven persistent
            # transport differential outside provider mutation when its full
            # evidence says so.
            result = {
                "focus": "transport-first",
                "direct_role_order": ["api", "detail", "search", "player", "episode", "other"],
                "max_pages": 10,
                "max_embeds": 10,
                "max_depth": 3,
            }
        elif state == "NO PROOF":
            # NO PROOF without a current transport signal remains discovery
            # debt. Do not silently coerce it into a route/terminal family.
            result = {
                "focus": "authority-discovery",
                "direct_role_order": ["search", "api", "detail", "player", "episode", "other"],
                "max_pages": 12,
                "max_embeds": 10,
                "max_depth": 3,
            }
        else:
            result = dict(profiles.get(state) or {})
        result["status"] = state
        result["dominant_issue"] = dominant_issue
        return result
    return {}


def _load_experience() -> dict[str, Any]:
    try:
        value = json.loads(EXPERIENCE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


TERMINAL_MEDIA_ROLES = {"player", "source", "api"}


def _route_role(route: str) -> str:
    value = route.casefold()
    if "{query}" in value or re.search(r"(?:^|[/?&_=.-])search(?:[/?&_=.-]|$)", value) or re.search(r"[?&]s=", value):
        return "search"
    if "{episode}" in value or "{season}" in value or re.search(r"(?:episode|episodes|season|saison)", value):
        return "episode"
    if re.search(r"(?:player|embed|watch|lecteur|iframe|/e/|/v/)", value):
        return "player"
    # Terminal download hosts commonly expose a provider-owned intermediate
    # source page (for example /file/<id> or /drive/<token>) before the actual
    # media URL. Keep this distinct from catalogue/detail pages such as
    # /download-<title>-..., which remain detail routes.
    if re.search(r"(?:^|/)(?:file|drive|source|download)(?:/|[?&]|$)", value):
        return "source"
    if re.search(r"(?:^|/)(?:api|ajax|stream|streams|sources|servers|links|load)(?:/|[?&]|$)", value):
        return "api"
    if "{slug}" in value or re.search(r"(?:^|/)(?:movie|film|films|serie|series|anime|title|download-)", value):
        return "detail"
    return "other"


def _safe_route(raw: Any) -> str | None:
    route = str(raw or "").strip()
    if not route or len(route) > 360 or not route.startswith("/") or route.startswith("//"):
        return None
    lower = route.casefold()
    if _ROUTE_OPAQUE.search(route):
        return None
    if any(token in lower for token in ("cdn-cgi/email-protection", "/gtag/", "/track", "/report", "/beacon")):
        return None
    if lower in {"/favicon.ico", "/robots.txt", "/sitemap.xml"}:
        return None
    if re.search(r"[?&](?:sid|token|auth|signature|hash)=", lower) and not _ROUTE_PLACEHOLDER.search(route):
        return None
    return route


def _patch_routes(patch: dict[str, Any]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for key in ROUTE_KEYS:
        values = patch.get(key)
        if not isinstance(values, list):
            continue
        for raw in values:
            route = _safe_route(raw)
            if route and route not in seen:
                seen.add(route)
                output.append(route)
    # Templates are more reusable than fixture literals. Generic API/player
    # endpoints come next; exact historical fixture routes remain last and are
    # still useful for the same provider when the catalogue is stable.
    return sorted(
        output,
        key=lambda route: (
            0 if _ROUTE_PLACEHOLDER.search(route) else 1,
            0 if _route_role(route) in {"search", "api", "player", "source", "episode", "detail"} else 1,
            len(route),
            route,
        ),
    )[:64]


def _peer_routes(strategy: str) -> list[str]:
    experience = _load_experience()
    patterns = experience.get("strategyPatterns")
    if not isinstance(patterns, dict):
        return []
    row = patterns.get(strategy)
    if not isinstance(row, dict):
        return []
    output: list[str] = []
    for item in row.get("commonRouteTemplates") or []:
        if not isinstance(item, dict) or int(item.get("providerSupport") or 0) < 2:
            continue
        route = _safe_route(item.get("route"))
        if route and route not in output:
            output.append(route)
    return output[:48]


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left and not right:
        return 1.0
    union = left | right
    if not union:
        return 0.0
    return len(left & right) / len(union)


def _nearest_archetype_peers(
    provider_id: str,
    strategy: str,
    media_types: list[str],
    provider_routes: list[str],
    provider_recipes: list[dict[str, Any]],
    *,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Rank operational NiakVIO peers by structural similarity, not provider name."""
    experience = _load_experience()
    providers = experience.get("providers")
    if not isinstance(providers, dict):
        return []
    wanted_strategy = str(strategy or "").strip().casefold()
    wanted_types = {str(value).casefold() for value in media_types if str(value).casefold()}
    wanted_roles = {_route_role(route) for route in provider_routes}
    wanted_roles.update(
        str(recipe.get("role") or "").casefold()
        for recipe in provider_recipes
        if str(recipe.get("role") or "").strip()
    )
    wanted_methods = {
        str(recipe.get("method") or "GET").upper()
        for recipe in provider_recipes
        if isinstance(recipe, dict)
    }
    wanted_responses = {
        str(recipe.get("response") or "html-or-text").casefold()
        for recipe in provider_recipes
        if isinstance(recipe, dict)
    }

    ranked: list[dict[str, Any]] = []
    for peer_id, row in providers.items():
        if (
            not isinstance(row, dict)
            or row.get("operational") is not True
            or str(peer_id).casefold() == str(provider_id).casefold()
        ):
            continue
        peer_strategy = str(row.get("strategy") or "").strip().casefold()
        if wanted_strategy and wanted_strategy != "unknown" and peer_strategy != wanted_strategy:
            continue
        peer_types = {str(value).casefold() for value in row.get("mediaTypes") or [] if str(value)}
        peer_roles = {str(value).casefold() for value in row.get("routeFamilies") or [] if str(value)}
        peer_roles.update(str(value).casefold() for value in row.get("recipeRoles") or [] if str(value))
        peer_methods = {str(value).upper() for value in row.get("recipeMethods") or [] if str(value)}
        peer_responses = {str(value).casefold() for value in row.get("recipeResponses") or [] if str(value)}

        score = 0.0
        if wanted_strategy and peer_strategy == wanted_strategy:
            score += 6.0
        score += 4.0 * _jaccard(wanted_types, peer_types)
        score += 5.0 * _jaccard(wanted_roles, peer_roles)
        score += 2.0 * _jaccard(wanted_methods, peer_methods)
        score += 2.0 * _jaccard(wanted_responses, peer_responses)
        if not wanted_roles and not wanted_methods and wanted_strategy == peer_strategy:
            score += 1.0
        if score <= 0:
            continue

        routes: list[str] = []
        for raw in row.get("peerRouteTemplates") or []:
            route = _safe_route(raw)
            if route and route not in routes:
                routes.append(route)
        recipes: list[dict[str, Any]] = []
        seen: set[str] = set()
        for raw in row.get("peerRequestRecipes") or []:
            recipe = _safe_request_recipe(raw, peer=True)
            if not recipe:
                continue
            key = json.dumps(recipe, sort_keys=True, separators=(",", ":"))
            if key in seen:
                continue
            seen.add(key)
            recipes.append(recipe)
        ranked.append({
            "providerId": str(peer_id).casefold(),
            "strategy": peer_strategy,
            "score": round(score, 4),
            "routes": routes[:24],
            "requestRecipes": recipes[:16],
        })
    ranked.sort(key=lambda row: (-float(row["score"]), str(row["providerId"])))
    return ranked[: max(1, min(int(limit), 5))]


def _safe_request_recipe(raw: Any, *, peer: bool = False) -> dict[str, Any] | None:
    if not isinstance(raw, dict) or raw.get("executable") is not True:
        return None
    route = _safe_route(raw.get("route"))
    if not route:
        return None
    method = str(raw.get("method") or "GET").upper()
    if method not in {"GET", "POST"}:
        return None
    body_kind = str(raw.get("bodyKind") or "none").casefold()
    if body_kind not in {"none", "form", "json"}:
        return None
    body: dict[str, str] = {}
    for key, value in (raw.get("body") or {}).items():
        safe_key = str(key or "").strip()
        safe_value = str(value or "")
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", safe_key):
            return None
        if len(safe_value) > 160 or _ROUTE_OPAQUE.search(safe_value):
            return None
        if "{" in safe_value or "}" in safe_value:
            leftovers = re.sub(_REQUEST_PLACEHOLDER, "", safe_value)
            if "{" in leftovers or "}" in leftovers:
                return None
        elif not re.fullmatch(r"[A-Za-z0-9_.:+/-]{1,48}", safe_value):
            return None
        body[safe_key] = safe_value
    if method == "POST" and (body_kind == "none" or not body):
        return None
    header_names = sorted({
        str(name).casefold()
        for name in raw.get("headerNames") or []
        if str(name).casefold() in _SAFE_REQUEST_HEADERS
    })
    template_values = [route, *body.values()]
    referenced_bindings = sorted({
        match.group(1).casefold()
        for value in template_values
        for match in _BINDING_PLACEHOLDER.finditer(str(value))
    })
    declared_bindings = sorted({
        str(value).strip().casefold()
        for value in raw.get("requiredBindings") or []
        if re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", str(value).strip())
    })
    if referenced_bindings != declared_bindings and (referenced_bindings or declared_bindings):
        return None
    recipe = {
        "route": route,
        "role": str(raw.get("role") or _route_role(route)).casefold(),
        "method": method,
        "bodyKind": body_kind,
        "body": body,
        "headerNames": header_names,
        "response": str(raw.get("response") or "html-or-text").casefold(),
        "semanticType": str(raw.get("semanticType") or "").casefold(),
        "streamProof": raw.get("streamProof") is True,
        "requiredBindings": referenced_bindings,
        "executable": True,
        "source": "peer-experience" if peer else "provider-experience",
    }
    if not peer:
        origin = str(raw.get("origin") or "").strip().rstrip("/")
        if origin.startswith(("http://", "https://")):
            normalized = _origin(origin)
            if not normalized:
                return None
            host = (urlparse(normalized).hostname or "").casefold()
            if host in INFRASTRUCTURE_HOSTS or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS):
                return None
            recipe["origin"] = normalized
    return recipe



_SENSITIVE_REQUEST_KEY = re.compile(r"(?:api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce|hash)", re.I)
_QUERY_KEYS = {"q", "query", "search", "keyword", "term", "story", "title", "name"}
_SAFE_CONSTANT_KEYS = {"page", "limit", "offset", "action", "do", "subaction", "sort", "order", "lang", "language", "locale", "quality"}
_BINDABLE_RESPONSE_KEYS = {
    "id", "_id", "pid", "media_id", "mediaid", "post_id", "postid", "content_id", "contentid",
    "movie_id", "movieid", "series_id", "seriesid", "show_id", "showid", "slug",
}
_BINDING_PLACEHOLDER = re.compile(r"\{binding:([A-Za-z0-9_.-]+)\}", re.I)


def _fixture_context(raw_test: dict[str, Any]) -> dict[str, str]:
    fixture = raw_test.get("fixture") if isinstance(raw_test.get("fixture"), dict) else {}
    title = str(fixture.get("title") or fixture.get("label") or "").strip()
    media_type = str(fixture.get("mediaType") or fixture.get("type") or "").strip().casefold()
    category = str(fixture.get("category") or "").strip().casefold()
    if category == "anime":
        media_type = "anime"
    slug = re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-")
    return {
        "title": title,
        "title_cf": title.casefold(),
        "slug": slug,
        "tmdbId": str(fixture.get("tmdbId") or fixture.get("id") or "").strip(),
        "imdbId": str(fixture.get("imdbId") or fixture.get("imdb_id") or "").strip(),
        "year": str(fixture.get("year") or "").strip(),
        # Season zero is a real specials coordinate, not a missing value.
        # `or ""` silently erased numeric 0 and prevented any observed
        # S00E01 request template from being reconstructed.
        "season": str(fixture.get("season") if fixture.get("season") is not None else "").strip(),
        "episode": str(fixture.get("episode") if fixture.get("episode") is not None else "").strip(),
        "mediaType": media_type,
    }


def _binding_name(raw: Any) -> str | None:
    key = str(raw or "").strip().casefold().replace("-", "_")
    if key not in _BINDABLE_RESPONSE_KEYS:
        return None
    key = re.sub(r"[^a-z0-9_.-]+", "_", key).strip("_")
    return key or None


def _response_binding_candidates(raw: dict[str, Any]) -> dict[str, str]:
    """Return every safe response value that has an unambiguous binding key.

    A multi-result search may expose many different id values. We do not choose
    one here. A later observed request may prove that one exact value was
    consumed; runtime replay must then independently recover the correct value
    from the new fixture by identity correlation before the dependent request
    can execute.
    """
    by_value: dict[str, set[str]] = {}
    for hint in raw.get("response_value_hints") or []:
        if not isinstance(hint, dict):
            continue
        name = _binding_name(hint.get("key"))
        value = str(hint.get("value") or "").strip()
        if not name or not value or len(value) > 160 or value == "<redacted>":
            continue
        if _ROUTE_OPAQUE.search(value) or _SENSITIVE_REQUEST_KEY.search(name):
            continue
        by_value.setdefault(value, set()).add(name)
    output: dict[str, str] = {}
    for value, names in by_value.items():
        if len(names) == 1:
            output[value] = next(iter(names))
    return output


def _unique_response_bindings(raw: dict[str, Any]) -> dict[str, str]:
    """Backward-compatible conservative subset used by older contracts."""
    candidates = _response_binding_candidates(raw)
    grouped: dict[str, set[str]] = {}
    for value, name in candidates.items():
        grouped.setdefault(name, set()).add(value)
    return {
        value: name
        for value, name in candidates.items()
        if len(grouped.get(name) or ()) == 1
    }


def _abstract_observed_value(
    key: str,
    raw: Any,
    fixture: dict[str, str],
    *,
    allow_constant: bool,
    bindings: dict[str, str] | None = None,
) -> str | None:
    name = str(key or "").strip()
    value = str(raw if raw is not None else "").strip()
    if not name or not value or value == "<redacted>" or _SENSITIVE_REQUEST_KEY.search(name):
        return None
    if len(value) > 160 or _ROUTE_OPAQUE.search(value):
        return None
    folded = value.casefold()
    if fixture.get("title_cf") and folded == fixture["title_cf"]:
        return "{query}"
    if fixture.get("slug") and folded.strip("/") == fixture["slug"]:
        return "{slug}"

    lowered = name.casefold()
    # The common S01E01 fixture makes numeric season and episode identical.
    # Respect the *observed parameter name* before comparing fixture values:
    # the previous value-first lookup silently rewrote episode=1 as
    # episode={season}, requesting a wrong episode on S02E05.
    episode_keys = {"episode", "ep", "episodes", "episode_number", "episodenumber"}
    season_keys = {"season", "saison", "seasons", "season_number", "seasonnumber"}
    if lowered in episode_keys | season_keys:
        field = "episode" if lowered in episode_keys else "season"
        known = fixture.get(field) or ""
        return "{" + field + "}" if known and folded == known.casefold() else None

    # Pagination, language and quality constants are not season/episode
    # placeholders merely because their numeric values coincide with S01E01.
    if allow_constant and lowered in _SAFE_CONSTANT_KEYS:
        return value if re.fullmatch(r"[A-Za-z0-9_.:+/-]{1,48}", value) else None

    # An explicit previously-observed response binding is stronger than an
    # accidental equal-number fixture match (such as a provider's ID=1).
    if bindings and value in bindings:
        bind_name = _binding_name(bindings[value])
        if bind_name:
            return "{binding:" + bind_name + "}"

    matches = [
        placeholder
        for field, placeholder in (
            ("tmdbId", "{tmdbId}"),
            ("imdbId", "{imdbId}"),
            ("year", "{year}"),
            ("season", "{season}"),
            ("episode", "{episode}"),
            ("mediaType", "{mediaType}"),
        )
        if (fixture.get(field) or "") and folded == fixture[field].casefold()
    ]
    # A path segment or anonymous parameter matching two different fixture
    # fields has no proven role. Fail closed instead of guessing season first.
    if len(matches) > 1:
        return None
    if matches:
        return matches[0]
    if lowered in _QUERY_KEYS:
        return "{query}"
    if lowered in {"tmdb", "tmdbid", "tmdb_id"}:
        return "{tmdbId}" if fixture.get("tmdbId") else None
    if lowered in {"imdb", "imdbid", "imdb_id"}:
        return "{imdbId}" if fixture.get("imdbId") else None
    if lowered in {"season", "saison"}:
        return "{season}" if fixture.get("season") else None
    if lowered in {"episode", "ep"}:
        return "{episode}" if fixture.get("episode") else None
    if lowered == "year":
        return "{year}" if fixture.get("year") else None
    if lowered in {"mediatype", "media_type", "type"} and fixture.get("mediaType") and folded == fixture["mediaType"]:
        return "{mediaType}"
    # Generic provider IDs are NEVER mapped to TMDB. They become executable only
    # after an earlier response exposed the exact same unique value.
    if lowered in {"id", "_id", "pid", "media_id", "post_id", "content_id", "movie_id", "series_id", "show_id"}:
        return None
    if allow_constant and lowered in _SAFE_CONSTANT_KEYS and re.fullmatch(r"[A-Za-z0-9_.:+/-]{1,48}", value):
        return value
    return None


def _observed_route(
    raw: dict[str, Any],
    fixture: dict[str, str],
    bindings: dict[str, str] | None = None,
) -> tuple[str | None, str | None]:
    proof_url = str(raw.get("proof_url") or "").strip()
    if proof_url:
        try:
            parsed = urlparse(proof_url)
        except ValueError:
            return None, None
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None, None
        observed_host = str(raw.get("host") or "").strip().casefold()
        if observed_host and parsed.hostname.casefold() != observed_host:
            return None, None
        segments: list[str] = []
        for segment_raw in parsed.path.split("/"):
            if not segment_raw:
                continue
            segment = unquote(segment_raw)
            # Labelled paths can disambiguate equal S/E numbers; unlabelled
            # numeric paths have no role proof and must not be replayed.
            preceding = segments[-1].casefold() if segments else ""
            segment_key = (
                "season" if preceding in {"season", "seasons", "saison"}
                else "episode" if preceding in {"episode", "episodes", "ep"}
                else "path"
            )
            abstracted = _abstract_observed_value(
                segment_key, segment, fixture, allow_constant=False, bindings=bindings
            )
            if abstracted:
                segments.append(abstracted)
                continue
            if re.fullmatch(r"\d+", segment) or _ROUTE_OPAQUE.search(segment) or len(segment) > 64:
                return None, None
            if not re.fullmatch(r"[A-Za-z0-9._~+%-]{1,64}", segment):
                return None, None
            segments.append(segment)
        route = "/" + "/".join(segments)
        if parsed.path.endswith("/") and route != "/":
            route += "/"
        query_parts: list[str] = []
        try:
            pairs = list(parse_qsl(parsed.query, keep_blank_values=True))
        except Exception:
            pairs = []
        for key, value in pairs[:20]:
            if _SENSITIVE_REQUEST_KEY.search(str(key)):
                return None, None
            abstracted = _abstract_observed_value(
                key, value, fixture, allow_constant=True, bindings=bindings
            )
            if abstracted is None:
                return None, None
            if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,64}", str(key)):
                return None, None
            query_parts.append(f"{key}={abstracted}")
        if query_parts:
            route += "?" + "&".join(query_parts)
        return _safe_route(route), f"{parsed.scheme}://{parsed.netloc}"

    # Without the raw safe URL, only already-reusable normalized patterns are
    # executable. Ambiguous worker placeholders remain evidence-only.
    pattern = str(raw.get("path_pattern") or "").strip()
    if not pattern or "{token}" in pattern or re.search(r"/\{(?:id|value)\}(?:/|$)", pattern):
        return None, None
    if "?" in pattern:
        path, query = pattern.split("?", 1)
        converted: list[str] = []
        for part in query.split("&"):
            if "=" not in part:
                return None, None
            key, value = part.split("=", 1)
            if _SENSITIVE_REQUEST_KEY.search(key):
                return None, None
            if value == "{value}":
                placeholder = _abstract_observed_value(
                    key, "observed", fixture, allow_constant=False, bindings=bindings
                )
                if not placeholder:
                    return None, None
                value = placeholder
            converted.append(f"{key}={value}")
        pattern = path + "?" + "&".join(converted)
    return _safe_route(pattern), None



def provider_owned_observation_origins(
    candidate: dict[str, Any], config: dict[str, Any] | None = None,
) -> set[str]:
    """Declared provider origins, never inferred from untrusted network traffic.

    A successful external HTTP response is not evidence that the external
    host belongs to the provider. Keep these origins distinct from media CDNs,
    external players and environment/WAF diagnostics.
    """
    if not isinstance(candidate, dict):
        return set()
    provider = str(candidate.get("canonical_id") or candidate.get("upstream_id") or "").strip().casefold()
    if not provider:
        return set()
    config = load_overrides() if config is None else config
    patch = _mapping_entry(config.get("provider_patches"), provider)
    metadata = _provider_metadata(candidate)
    canonical = candidate.get("canonical") if isinstance(candidate.get("canonical"), dict) else {}
    endpoint = patch.get("fixed_endpoint") if isinstance(patch.get("fixed_endpoint"), dict) else {}
    fields = (
        metadata.get("baseUrl"), metadata.get("base_url"), metadata.get("url"),
        canonical.get("baseUrl"), canonical.get("base_url"), canonical.get("url"),
        patch.get("official_site"), patch.get("official_hub"), patch.get("official_api"),
        endpoint.get("api"),
    )
    owned: set[str] = set()
    for raw in fields:
        if not isinstance(raw, str) or not raw.strip():
            continue
        normalized = _origin(raw)
        if not normalized:
            continue
        parsed = urlparse(normalized)
        host = (parsed.hostname or "").casefold()
        if (not host or parsed.username or parsed.password or host in INFRASTRUCTURE_HOSTS
                or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS)):
            continue
        owned.add(host)
    return owned


def provider_owned_observation_origin(origin: Any, owned_hosts: set[str]) -> bool:
    """Only explicit provider site/API/hub hosts and their DNS descendants."""
    if not isinstance(origin, str) or not origin or not owned_hosts:
        return False
    parsed = urlparse(origin)
    host = (parsed.hostname or "").casefold()
    return bool(
        parsed.scheme in {"http", "https"} and host
        and not (parsed.username or parsed.password or parsed.query or parsed.fragment)
        and parsed.path in {"", "/"}
        and any(host == owned or host.endswith("." + owned) for owned in owned_hosts)
    )


def _declared_transport_origin_hosts(config: dict[str, Any], provider_id: str) -> set[str]:
    """Current explicitly declared transport origins for one provider."""
    patch = _mapping_entry((config or {}).get("provider_patches"), provider_id)
    endpoint = patch.get("fixed_endpoint") if isinstance(patch.get("fixed_endpoint"), dict) else {}
    owned: set[str] = set()
    for raw in (
        patch.get("official_site"), patch.get("official_hub"),
        patch.get("official_api"), endpoint.get("api"),
    ):
        if not isinstance(raw, str) or not raw.strip():
            continue
        normalized = _origin(raw)
        if not normalized:
            continue
        parsed = urlparse(normalized)
        host = (parsed.hostname or "").casefold()
        if (
            not host or parsed.username or parsed.password
            or host in INFRASTRUCTURE_HOSTS
            or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS)
        ):
            continue
        owned.add(host)
    return owned


def _recipe_origin_allowed(
    recipe: dict[str, Any], owned_hosts: set[str],
) -> bool:
    if not owned_hosts:
        return True
    origin = recipe.get("origin")
    if not origin:
        return True
    return provider_owned_observation_origin(origin, owned_hosts)


def observed_request_recipes(candidate: dict[str, Any], result: dict[str, Any]) -> list[dict[str, Any]]:
    """Synthesize current provider request programs from current-run evidence.

    Provider-local response values may flow into a later request only when the
    preceding response exposed one unique safe value for that key and the later
    request consumed that exact value. This is causal binding, not ID guessing.
    """
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    owned_hosts = provider_owned_observation_origins(candidate)
    if not owned_hosts:
        return []
    for raw_test in result.get("tests") or []:
        if not isinstance(raw_test, dict):
            continue
        fixture = _fixture_context(raw_test)
        semantic_type = fixture.get("mediaType") or ""
        available_bindings: dict[str, str] = {}
        for raw in raw_test.get("network_observations") or []:
            if not isinstance(raw, dict) or raw.get("infrastructure") is True:
                continue
            status = raw.get("status")
            if not isinstance(status, int) or not (200 <= status < 400):
                continue
            if raw.get("synthetic_fixture_fallback") is True:
                continue
            method = str(raw.get("method") or "GET").upper()
            if method not in {"GET", "POST"}:
                continue
            route, origin = _observed_route(raw, fixture, available_bindings)
            recipe: dict[str, Any] | None = None
            if route:
                stage = str(raw.get("stage") or "").strip().casefold()
                role = {
                    "search": "search",
                    "player": "player",
                    "episode": "episode",
                    "content_lookup": "detail",
                    "origin_probe": "other",
                }.get(stage, _route_role(route))
                body_kind = str(raw.get("proof_body_kind") or "none").casefold()
                body: dict[str, str] = {}
                if method == "POST":
                    if body_kind not in {"form", "json"}:
                        route = None
                    else:
                        values = raw.get("proof_body_values") if isinstance(raw.get("proof_body_values"), dict) else {}
                        fields = [str(value) for value in raw.get("proof_body_fields") or []][:40]
                        if not fields:
                            fields = list(values)[:40]
                        valid = True
                        for key in fields:
                            if key == "$text":
                                valid = False
                                break
                            abstracted = _abstract_observed_value(
                                key,
                                values.get(key),
                                fixture,
                                allow_constant=True,
                                bindings=available_bindings,
                            )
                            if abstracted is None:
                                valid = False
                                break
                            body[key] = abstracted
                        if not valid or not body:
                            route = None
                else:
                    body_kind = "none"

                if route:
                    header_names = sorted({
                        str(name).casefold()
                        for name in (raw.get("proof_headers") or {}).keys()
                        if str(name).casefold() in _SAFE_REQUEST_HEADERS
                    })
                    content_type = str(raw.get("content_type") or "").casefold()
                    template_values = [route, *body.values()]
                    required_bindings = sorted({
                        match.group(1).casefold()
                        for value in template_values
                        for match in _BINDING_PLACEHOLDER.finditer(str(value))
                    })
                    recipe_raw = {
                        "route": route,
                        "origin": origin or "",
                        "role": role,
                        "method": method,
                        "bodyKind": body_kind,
                        "body": body,
                        "headerNames": header_names,
                        "response": "json" if "json" in content_type else "html-or-text",
                        "semanticType": semantic_type,
                        "streamProof": bool(stage == "player" and any(token in content_type for token in ("mpegurl", "dash", "video/"))),
                        "requiredBindings": required_bindings,
                        "executable": True,
                    }
                    recipe = _safe_request_recipe(recipe_raw, peer=False)
                    if recipe and not provider_owned_observation_origin(
                        recipe.get("origin"), owned_hosts,
                    ):
                        recipe = None

            # Bindings are learned only from a response we can replay. This
            # prevents a dependent player recipe from relying on an unreachable
            # native-only search/detail request.
            if recipe:
                recipe["source"] = "current-observation"
                fingerprint = json.dumps(recipe, sort_keys=True, separators=(",", ":"))
                if fingerprint not in seen:
                    seen.add(fingerprint)
                    output.append(recipe)
                    if len(output) >= 32:
                        return output
                for value, name in _response_binding_candidates(raw).items():
                    available_bindings.setdefault(value, name)
    return output


def _provider_request_recipes(provider_id: str) -> list[dict[str, Any]]:
    experience = _load_experience()
    providers = experience.get("providers")
    if not isinstance(providers, dict):
        return []
    row = providers.get(provider_id)
    if not isinstance(row, dict):
        return []
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in row.get("requestRecipes") or []:
        recipe = _safe_request_recipe(raw, peer=False)
        if not recipe:
            continue
        key = json.dumps(recipe, sort_keys=True, separators=(",", ":"))
        if key in seen:
            continue
        seen.add(key)
        output.append(recipe)
    return output[:32]


def _peer_request_recipes(strategy: str) -> list[dict[str, Any]]:
    experience = _load_experience()
    patterns = experience.get("strategyPatterns")
    if not isinstance(patterns, dict):
        return []
    row = patterns.get(strategy)
    if not isinstance(row, dict):
        return []
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in row.get("commonRequestRecipes") or []:
        if not isinstance(raw, dict) or int(raw.get("providerSupport") or 0) < 2:
            continue
        recipe = _safe_request_recipe(raw, peer=True)
        if not recipe:
            continue
        key = json.dumps(recipe, sort_keys=True, separators=(",", ":"))
        if key in seen:
            continue
        seen.add(key)
        output.append(recipe)
    return output[:24]


def _unique_request_recipes(*groups: list[dict[str, Any]], limit: int = 32) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for group in groups:
        for recipe in group:
            key = json.dumps(recipe, sort_keys=True, separators=(",", ":"))
            if key in seen:
                continue
            seen.add(key)
            output.append(recipe)
            if len(output) >= limit:
                return output
    return output


def _unique_routes(*groups: list[str], limit: int = 32) -> list[str]:
    output: list[str] = []
    for group in groups:
        for raw in group:
            route = _safe_route(raw)
            if route and route not in output:
                output.append(route)
                if len(output) >= limit:
                    return output
    return output


def _owned_transition_prefixes(routes: list[str], *, limit: int = 24) -> list[str]:
    """Compile bounded same-origin transition hints from provider-owned route DATA.

    These are not executable guessed routes. They are literal prefixes used only
    to recognize URLs that are actually present in successful provider responses.
    This lets a CHAIN REACHED repair follow provider-specific intermediate steps
    (confirm/internal/go/etc.) without teaching the Brain provider names or IDs.
    """
    output: list[str] = []
    for raw in routes:
        route = _safe_route(raw)
        if not route or _route_role(route) == "search":
            continue
        literal = route.split("{", 1)[0]
        path = literal.split("?", 1)[0]
        # _route_role() intentionally treats any {slug} route as detail-like.
        # Neutral post-detail transitions can also carry {slug}; do not discard
        # them merely because of that placeholder. Exclude only conventional
        # catalogue-entry families whose literal path itself identifies a title
        # page. Everything retained here is still recognition-only: the runtime
        # follows it only when the exact URL is observed in a successful response.
        if re.match(
            r"^/(?:movie|film|films|serie|series|anime|title)(?:/|$)|^/download-",
            path.casefold(),
        ):
            continue
        if not path.startswith("/") or path in {"", "/"}:
            continue
        # Require at least one meaningful path segment so root-query templates
        # cannot turn the bounded transition miner into a site-wide crawler.
        if len(path.strip("/")) < 2:
            continue
        prefix = literal
        if prefix not in output:
            output.append(prefix)
            if len(output) >= limit:
                break
    return output


def _runtime_network_hints(patch: dict[str, Any]) -> dict[str, Any]:
    bases: list[str] = []
    user_agent = ""
    blocked_hosts: list[str] = []
    blocked_paths: list[str] = []
    for options in (patch.get("provider_lego_options") or {}).values():
        if not isinstance(options, dict):
            continue
        for key in ("base", "base_url", "origin", "site_ref", "api", "api_base"):
            value = options.get(key)
            if isinstance(value, str) and value.startswith(("http://", "https://")) and value not in bases:
                bases.append(value)
        for value in options.get("fallbackBases") or []:
            if isinstance(value, str) and value.startswith(("http://", "https://")) and value not in bases:
                bases.append(value)
        if not user_agent:
            value = options.get("user_agent") or options.get("userAgent")
            if isinstance(value, str) and value.strip():
                user_agent = value.strip()[:320]
    core_options = patch.get("core_options") if isinstance(patch.get("core_options"), dict) else {}
    sanitizer = core_options.get("stream_sanitizer") if isinstance(core_options.get("stream_sanitizer"), dict) else {}
    blocked_hosts.extend(str(value).casefold().lstrip(".") for value in sanitizer.get("blocked_hosts") or [] if str(value).strip())
    blocked_paths.extend(str(value).casefold() for value in sanitizer.get("blocked_path_patterns") or [] if str(value).strip())
    return {
        "bases": bases[:16],
        "user_agent": user_agent or DEFAULT_WORKER_USER_AGENT,
        "blocked_hosts": blocked_hosts,
        "blocked_paths": blocked_paths,
    }


def _mapping_entry(mapping: Any, provider_id: str) -> dict[str, Any]:
    if not isinstance(mapping, dict):
        return {}
    direct = mapping.get(provider_id)
    if isinstance(direct, dict):
        return direct
    wanted = provider_id.casefold()
    for key, value in mapping.items():
        if str(key).casefold() == wanted and isinstance(value, dict):
            return value
    return {}


def _origin(raw: Any) -> str | None:
    value = str(raw or "").strip()
    if not value:
        return None
    if not value.startswith(("http://", "https://")):
        value = "https://" + value.lstrip("/")
    try:
        parsed = urlparse(value)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


def _provider_metadata(candidate: dict[str, Any]) -> dict[str, Any]:
    for key in ("manifest_provider", "metadata", "canonical_metadata", "manifest"):
        value = candidate.get(key)
        if isinstance(value, dict):
            return value
    return {}


def _experiment_role_preferences(
    census_focus: dict[str, Any],
    failure_class: str,
    variant: int,
) -> list[str]:
    """Choose a materially different exploration order for each failure family."""
    failure = str(failure_class or "").strip().casefold()
    variant = max(0, min(int(variant), 4))
    by_failure = {
        "provider_transport_gap": [
            ["api", "detail", "search", "player", "episode", "other"],
            ["api", "search", "detail", "player", "episode", "other"],
            ["detail", "api", "player", "search", "episode", "other"],
            ["search", "detail", "api", "player", "episode", "other"],
            ["search", "api", "detail", "player", "episode", "other"],
        ],
        "route_proven_gap": [
            ["detail", "episode", "player", "source", "api", "other"],
            ["player", "source", "detail", "episode", "api", "other"],
            ["api", "source", "player", "detail", "episode", "other"],
            ["episode", "detail", "player", "source", "api", "other"],
            ["player", "source", "api", "episode", "detail", "other"],
        ],
        "chain_terminal_gap": [
            ["player", "source", "api", "episode", "detail", "other"],
            ["api", "source", "player", "episode", "detail", "other"],
            ["player", "source", "episode", "api", "detail", "other"],
            ["detail", "player", "source", "api", "episode", "other"],
            ["player", "source", "api", "other", "episode", "detail"],
        ],
        "candidate_replay_gap": [
            ["player", "source", "api", "detail", "episode", "other"],
            ["api", "source", "player", "detail", "episode", "other"],
            ["detail", "player", "source", "api", "episode", "other"],
            ["episode", "detail", "player", "source", "api", "other"],
            ["player", "source", "api", "detail", "episode", "search", "other"],
        ],
        "media_extraction_gap": [
            ["player", "source", "api", "other", "episode", "detail", "search"],
            ["source", "api", "player", "other", "episode", "detail", "search"],
            ["player", "source", "api", "episode", "other", "detail", "search"],
            ["api", "source", "player", "episode", "other", "detail", "search"],
            ["player", "source", "api", "other", "episode", "detail", "search"],
        ],
    }
    if failure in by_failure:
        return list(by_failure[failure][variant])
    default = list(census_focus.get("direct_role_order") or [])
    fallbacks = [
        default,
        ["player", "source", "api", "episode", "detail", "other"],
        ["api", "source", "player", "detail", "episode", "other"],
        ["detail", "episode", "player", "source", "api", "other"],
        ["player", "source", "api", "detail", "episode", "search", "other"],
    ]
    return list(fallbacks[variant] or fallbacks[1])


def _historical_failure_priors(provider_id: str, failure_class: str) -> list[dict[str, Any]]:
    experience = _load_experience()
    wanted_provider = str(provider_id or "").strip().casefold()
    wanted_failure = str(failure_class or "").strip().casefold()
    if not wanted_failure:
        return []
    output: list[dict[str, Any]] = []
    for row in experience.get("historicalCases") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("failureClass") or "").strip().casefold() != wanted_failure:
            continue
        providers = {
            str(value or "").strip().casefold()
            for value in row.get("providers") or []
            if str(value or "").strip()
        }
        if providers and "global" not in providers and wanted_provider not in providers:
            continue
        case_id = str(row.get("id") or "").strip()
        solution = str(row.get("solutionClass") or "").strip()
        if case_id and solution:
            output.append({
                "id": case_id,
                "solutionClass": solution,
                "providers": sorted(providers),
                "priorOnly": True,
            })
    return output[:16]


def _peer_route_min_variant(failure_class: str) -> int:
    failure = str(failure_class or "").strip().casefold()
    if failure in {"candidate_replay_gap", "media_extraction_gap"}:
        return 3
    if failure == "provider_transport_gap":
        return 2
    return 1


def _peer_recipe_min_variant(failure_class: str) -> int:
    failure = str(failure_class or "").strip().casefold()
    if failure in {"candidate_replay_gap", "media_extraction_gap"}:
        return 3
    return 2


def _same_run_source_first_profile(candidate: dict[str, Any], brain_plan: dict[str, Any]) -> str:
    """Honor Brain's causal strategy on the current published JS.

    File digests are retained for integrity/diagnostics, not to choose which
    provider version to repair. HTTP 2xx never proves playable media.
    """
    profile = str(brain_plan.get("sameRunSourceProfile") or "").strip().casefold()
    allowed = brain_plan.get("allowedProfiles")
    failure = str(brain_plan.get("failureClass") or "").strip().casefold()
    expected = {
        "search_gap": "search_contract_inference_v1",
        "player_gap": "proven_route_terminal_traversal_v1",
        "chain_terminal_gap": "chain_terminal_extractor_v1",
        "media_extraction_gap": "player_media_extractor_v1",
        "variant_coverage_gap": "player_protocol_family_replay_v1",
        "playback_context_gap": "player_response_continuation_v1",
    }.get(failure, "")
    if (
        brain_plan.get("sameRunSourceProfileSelected") is True
        and brain_plan.get("action") == "probe-targeted-repair"
        and brain_plan.get("parentAuthority") == "published-exact-current-bytes"
        and brain_plan.get("strategyEscalated") is not True
        and brain_plan.get("llmAdvisorApplied") is not True
        and brain_plan.get("forcePreferredSelected") is not True
        and brain_plan.get("learningPreferredSelected") is not True
        and isinstance(allowed, list)
        and bool(allowed) and allowed[0] == profile
        and profile and profile == expected and _is_causal_strategy_profile(profile)
    ):
        return profile
    return ""


def _new_strategy_id(failure_class: str, variant: int, generation: int = 1) -> str:
    if int(variant) != 4:
        return ""
    base = CAUSAL_STRATEGY_BASES.get(str(failure_class or "").strip().casefold())
    if not base:
        return ""
    generation = max(1, int(generation or 1))
    # Generation 2 is the current production-safe final strategy. Higher
    # generations are Learning-only planner outputs and must correspond to
    # materially different sandbox exploration, never a relabelled retry.
    return base if generation <= 2 else f"{base}_g{generation}"


def _generated_route_profile_preserves_v2_capabilities(profile_name: str) -> bool:
    """Future Brain-generated route v3+ must inherit its v2 media/owned-route capabilities.

    This flag changes only generic runtime composition. A provider still needs
    identity-matched, actually playable media before any publication.
    """
    matched = re.fullmatch(r"route_transition_graph_v([0-9]+)", str(profile_name or ""))
    return bool(matched and int(matched.group(1)) >= 3)


def _generated_document_request_profile_preserves_v2_capabilities(profile_name: str) -> bool:
    """A generated document-request v3+ evolves v2 instead of silently dropping it."""
    matched = re.fullmatch(
        r"document_request_contract_mining_v([0-9]+)",
        str(profile_name or ""),
    )
    return bool(matched and int(matched.group(1)) >= 3)


def _is_causal_strategy_profile(profile_name: str) -> bool:
    value = str(profile_name or "").strip()
    if not value:
        return False
    if value in POST_EXHAUSTION_STRATEGY_PROFILES:
        return True
    for base in CAUSAL_STRATEGY_BASES.values():
        if value == base or re.fullmatch(re.escape(base) + r"_g[3-9][0-9]*", value):
            return True
    return False


def _curated_source_reader_origins(provider_id: str, *, limit: int = 3) -> list[str]:
    """Only explicit inventory terminal candidates may seed JS-reader discovery.

    Registry directories (FMHY/LinkMap), historical host redirects and generic
    search hits are not executable source authority. This is a bounded Brain
    candidate lane: it never changes the published provider's official_site,
    rewrites or four manifests.
    """
    try:
        registry = json.loads((ROOT / "provider-hubs.json").read_text(encoding="utf-8"))
        row = (registry.get("providers") or {}).get(str(provider_id).casefold())
    except (OSError, ValueError, TypeError):
        return []
    if not isinstance(row, dict):
        return []
    allowed = {
        str(host).strip().lower().strip(".")
        for host in (row.get("allowed_terminal_hosts") or [])
        if isinstance(host, str)
    }
    out: list[str] = []
    for value in (row.get("direct_candidates") or [])[:12]:
        if not isinstance(value, str):
            continue
        parsed = urlparse(value)
        host = (parsed.hostname or "").casefold()
        if (parsed.scheme != "https" or parsed.username or parsed.password
                or not host or (allowed and host not in allowed)
                or host in INFRASTRUCTURE_HOSTS
                or host.endswith((".local", ".localhost", ".internal", ".invalid"))
                or parsed.port is not None):
            continue
        peer = f"https://{host}"
        if peer not in out:
            out.append(peer)
        if len(out) >= limit:
            break
    return out


def _adaptive_runtime_options(candidate: dict[str, Any], config: dict[str, Any]) -> dict[str, Any] | None:
    provider_id = str(candidate.get("canonical_id") or candidate.get("upstream_id") or "").casefold()
    if not provider_id:
        return None
    current_structure = (
        candidate.get("brain_current_structure_evidence")
        if isinstance(candidate.get("brain_current_structure_evidence"), dict)
        and candidate["brain_current_structure_evidence"].get("proofAuthority") is False
        and candidate["brain_current_structure_evidence"].get("executionAuthority") is False
        else {}
    )
    structure_host = str(current_structure.get("originHost") or "").strip().casefold()
    structure_origin = _origin(structure_host) if structure_host else None
    structure_routes = [
        str(row.get("path") or "")
        for row in (current_structure.get("routes") or [])[:12]
        if isinstance(row, dict) and str(row.get("path") or "").startswith("/")
    ]
    structure_request_keys = [
        str(value).strip()
        for value in (current_structure.get("requestKeys") or [])[:24]
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", str(value).strip())
        and not _SENSITIVE_REQUEST_KEY.search(str(value))
    ]
    structure_contract_probes: list[dict[str, Any]] = []
    if structure_origin and structure_request_keys:
        for row in (current_structure.get("routes") or [])[:12]:
            if not isinstance(row, dict):
                continue
            route = _safe_route(row.get("path"))
            method = str(row.get("method") or "UNKNOWN").strip().upper()
            if not route or method not in {"", "UNKNOWN"}:
                continue
            structure_contract_probes.append({
                "origin": structure_origin,
                "route": route,
                "role": str(row.get("role") or _route_role(route)).strip().casefold()[:80],
                "requestKeys": list(structure_request_keys),
                "methodCandidates": ["POST", "GET"],
                "bodyKindCandidates": ["form", "json"],
                "proofAuthority": False,
                "executionAuthority": False,
                "executable": False,
                "source": "current-structure-observation",
            })
            if len(structure_contract_probes) >= 6:
                break
    structure_fanout = (
        current_structure.get("fanout")
        if isinstance(current_structure.get("fanout"), dict)
        else {}
    )
    try:
        structure_variant_count = max(
            0,
            min(int(structure_fanout.get("indexedVariantCount") or 0), 512),
        )
    except (TypeError, ValueError):
        structure_variant_count = 0
    patch = _mapping_entry(config.get("provider_patches"), provider_id)
    capability = _mapping_entry(config.get("provider_capabilities"), provider_id)
    metadata = _provider_metadata(candidate)
    canonical = candidate.get("canonical") if isinstance(candidate.get("canonical"), dict) else {}
    if str(capability.get("strategy") or patch.get("capability") or "") == "official_domain_hub" and not patch.get("official_site"):
        return None

    recovery_options: dict[str, Any] = {}
    core_options = patch.get("core_options") if isinstance(patch.get("core_options"), dict) else {}
    catalogue_core = core_options.get("catalogue_alias_recovery")
    if isinstance(catalogue_core, dict):
        recovery_options.update(catalogue_core)
    script_options = patch.get("patch_script_options")
    if isinstance(script_options, dict):
        for key, value in script_options.items():
            if str(key).endswith("vf_catalogue_recovery.py") and isinstance(value, dict):
                recovery_options.update(value)
                break

    network_hints = _runtime_network_hints(patch)
    validated_positive_user_agent = positive_program_user_agent(provider_id)
    owned_current_hosts = provider_owned_observation_origins(candidate, config)
    current_request_recipes = [
        recipe for recipe in candidate.get("brain_observed_request_recipes") or []
        if isinstance(recipe, dict) and recipe.get("source") == "current-observation"
        and provider_owned_observation_origin(recipe.get("origin"), owned_current_hosts)
    ]
    # Historical/provider-local experience must not resurrect an obsolete host
    # after the provider declares its current official site/hub. When explicit
    # transport origins exist, use them as the filter; otherwise fall back to
    # the full provider-owned origin set (e.g. API-only providers).
    declared_transport_hosts = _declared_transport_origin_hosts(config, provider_id) or owned_current_hosts
    positive_request_recipes = [
        recipe for recipe in positive_program_request_recipes(provider_id)
        if isinstance(recipe, dict) and _recipe_origin_allowed(recipe, declared_transport_hosts)
    ]
    historical_provider_request_recipes = [
        recipe for recipe in _provider_request_recipes(provider_id)
        if isinstance(recipe, dict) and _recipe_origin_allowed(recipe, declared_transport_hosts)
    ]
    provider_recipe_origins = [
        str(recipe.get("origin") or "").strip()
        for recipe in [
            *current_request_recipes,
            *positive_request_recipes,
            *historical_provider_request_recipes,
        ]
        if str(recipe.get("origin") or "").strip()
    ]
    explicit = [
        structure_origin,
        recovery_options.get("base_url"), patch.get("official_site"),
        *network_hints["bases"],
        metadata.get("baseUrl"), metadata.get("base_url"), metadata.get("url"),
        canonical.get("baseUrl"), canonical.get("base_url"), canonical.get("url"),
    ]
    explicit.extend((metadata.get("logo"), canonical.get("logo")))
    observed = capability.get("observed_origins") if isinstance(capability.get("observed_origins"), list) else []

    provider_token = re.sub(r"[^a-z0-9]+", "", provider_id)
    base_url = None
    trusted_recipe_origins = {
        _origin(raw)
        for raw in provider_recipe_origins
        if _origin(raw)
    }
    for raw in [*explicit, *list(observed), *provider_recipe_origins]:
        peer = _origin(raw)
        if not peer:
            continue
        host = (urlparse(peer).hostname or "").casefold()
        if host in INFRASTRUCTURE_HOSTS or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS):
            continue
        compact_host = re.sub(r"[^a-z0-9]+", "", host)
        if (
            raw in {patch.get("official_site"), recovery_options.get("base_url")}
            or peer in trusted_recipe_origins
            or (provider_token and provider_token in compact_host)
        ):
            base_url = peer
            break
    if not base_url:
        return None

    types: list[str] = []
    for source in (
        recovery_options.get("types"), patch.get("published_types"),
        metadata.get("supportedTypes"), canonical.get("supportedTypes"),
        capability.get("catalogue_types"),
    ):
        if isinstance(source, list):
            for value in source:
                item = str(value).casefold()
                if item in {"movie", "tv", "anime"} and item not in types:
                    types.append(item)
    if not types:
        types = ["movie", "tv", "anime"]

    brain_plan = candidate.get("brain_repair_plan") if isinstance(candidate.get("brain_repair_plan"), dict) else {}
    target_categories = [
        str(value).strip().casefold()
        for value in (brain_plan.get("targetCategories") or [])
        if str(value).strip().casefold() in {"movie", "tv", "anime"}
    ]
    if target_categories:
        # Preserve already-healthy lanes in the parent bytes and scope only the
        # newly generated adaptive fallback to unresolved declared lanes.
        scoped = [value for value in target_categories if value in types]
        types = scoped or target_categories[:3]

    learned_routes = _unique_routes(
        structure_routes,
        positive_program_routes(provider_id),
        _patch_routes(patch),
        limit=64,
    )
    learned_search = [route for route in learned_routes if _route_role(route) == "search"]
    learned_direct = [route for route in learned_routes if _route_role(route) != "search"]
    strategy = str(capability.get("strategy") or patch.get("capability") or "unknown").strip().casefold()
    census_focus = _census_runtime_focus(provider_id)
    expected_positive_program_fingerprint = str(
        brain_plan.get("positiveProgramFingerprint") or ""
    ).strip().casefold()
    current_positive_program_fingerprint = positive_program_fingerprint(provider_id)
    experiment_variant = max(0, min(int(brain_plan.get("experimentVariant") or 0), 4))
    experiment_generation = max(1, int(brain_plan.get("experimentGeneration") or 1))
    experiment_failure = str(brain_plan.get("failureClass") or "").strip()
    historical_priors = _historical_failure_priors(provider_id, experiment_failure)
    provider_request_recipes = _unique_request_recipes(
        positive_request_recipes,
        historical_provider_request_recipes,
        limit=32,
    )
    nearest_peers = _nearest_archetype_peers(
        provider_id,
        strategy,
        types,
        learned_routes,
        provider_request_recipes,
        limit=3,
    )
    peer_route_min_variant = _peer_route_min_variant(experiment_failure)
    peer_recipe_min_variant = _peer_recipe_min_variant(experiment_failure)
    peer_sensitive_late_failures = {"candidate_replay_gap", "media_extraction_gap"}
    if (
        (historical_priors or nearest_peers)
        and experiment_failure.casefold() not in peer_sensitive_late_failures
    ):
        # NiakVIO experience is a prior only: it may reach structurally similar
        # peer DATA one failed variant earlier for broad route/transport gaps.
        # Retained-candidate and terminal-media extraction already have stronger
        # provider/current-observation evidence; keep their conservative v3
        # peer-transfer floor so a historical peer cannot contaminate v2.
        peer_route_min_variant = max(1, peer_route_min_variant - 1)
        peer_recipe_min_variant = max(1, peer_recipe_min_variant - 1)
    nearest_peer_routes = _unique_routes(
        *[row.get("routes") or [] for row in nearest_peers],
        limit=48,
    )
    broad_peer_routes = _peer_routes(strategy)
    peer_routes = _unique_routes(nearest_peer_routes, broad_peer_routes, limit=48) if experiment_variant >= peer_route_min_variant else []
    nearest_peer_recipes = _unique_request_recipes(
        *[row.get("requestRecipes") or [] for row in nearest_peers],
        limit=24,
    )
    broad_peer_recipes = _peer_request_recipes(strategy)
    peer_request_recipes = _unique_request_recipes(
        nearest_peer_recipes,
        broad_peer_recipes,
        limit=24,
    )
    # Current provider structure is observation-only, but it outranks peer
    # request contracts. If the current page exposes one or more provider-owned
    # routes while no executable current/provider request recipe proves how to
    # call them yet (for example method=UNKNOWN), keep peer routes as discovery
    # hints but do not silently promote a peer's executable request recipe.
    # Otherwise Brain can mutate toward an unrelated GET/POST contract merely
    # because a structurally similar provider used it.
    unresolved_current_request_contract = bool(
        structure_routes
        and not current_request_recipes
        and not provider_request_recipes
    )
    contract_probes = structure_contract_probes if unresolved_current_request_contract else []
    request_recipes = _unique_request_recipes(
        current_request_recipes,
        provider_request_recipes,
        (
            peer_request_recipes
            if experiment_variant >= peer_recipe_min_variant
            and not unresolved_current_request_contract
            else []
        ),
        limit=32,
    )
    historical_strategy_profile = str(brain_plan.get("historicalStrategyProfile") or "").strip()
    source_first_strategy_profile = _same_run_source_first_profile(candidate, brain_plan)
    post_exhaustion_strategy_profile = str(
        brain_plan.get("postExhaustionStrategyProfile") or ""
    ).strip()
    force_preferred_requested = str(
        brain_plan.get("forcePreferredRequested") or ""
    ).strip().casefold()
    if force_preferred_requested and (
        brain_plan.get("forcePreferredSelected") is not True
        or post_exhaustion_strategy_profile.casefold() != force_preferred_requested
    ):
        # Explicit FORCE is an exact experiment, not a hint. If the planner
        # vetoes or substitutes the requested profile, generate no child at all.
        # Keep the rejection as planning evidence instead of executing unrelated
        # bytes under the requested experiment's provenance.
        return None
    llm_advisor_profile = str(brain_plan.get("llmAdvisorProfile") or "").strip()
    if (
        brain_plan.get("llmAdvisorApplied") is not True
        or not _is_causal_strategy_profile(llm_advisor_profile)
    ):
        llm_advisor_profile = ""
    strict_positive_replay_requested = (
        brain_plan.get("providerPositiveProgramReplay") is True
        and post_exhaustion_strategy_profile == "provider_positive_program_replay_v1"
    )
    # Once the planner has selected a post-exhaustion/evolved strategy,
    # that strategy owns the executable attempt. The advisor profile remains
    # hypothesis provenance only and must not shadow the planner's allowed
    # profile, otherwise matching sees one profile while generation builds
    # another and records a false profile_unavailable.
    # Node's selected source-first experiment must be the same program Deep
    # generates and executes. Non-selected historical hints cannot shadow it.
    new_strategy_id = (
        source_first_strategy_profile
        or post_exhaustion_strategy_profile
        or llm_advisor_profile
        or historical_strategy_profile
        or _new_strategy_id(
            experiment_failure,
            experiment_variant,
            experiment_generation,
        )
    )
    strict_positive_replay = new_strategy_id == "provider_positive_program_replay_v1"
    if strict_positive_replay and (
        not expected_positive_program_fingerprint
        or expected_positive_program_fingerprint != current_positive_program_fingerprint
    ):
        # A replay is valid only for the exact positive-program set selected by
        # the planner. Memory drift must fail closed rather than silently
        # executing a different historical program under the old fingerprint.
        return None
    if experiment_variant == 4 and experiment_failure in {"candidate_replay_gap", "media_extraction_gap"}:
        # Production g2 stays conservative and prioritizes current/provider-owned
        # terminal evidence. Learning g3+ deliberately fuses peer recipes again:
        # that is a new causal strategy, still bounded by identity/media gates.
        if experiment_generation <= 2:
            request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, limit=32)
        else:
            request_recipes = _unique_request_recipes(
                current_request_recipes,
                provider_request_recipes,
                peer_request_recipes,
                limit=32,
            )
    peer_search = [route for route in peer_routes if _route_role(route) == "search"]
    peer_direct = [route for route in peer_routes if _route_role(route) != "search"]
    configured_search = [str(v) for v in recovery_options.get("search_paths") or [] if str(v).strip()]
    configured_direct = [str(v) for v in recovery_options.get("direct_paths") or [] if str(v).strip()]
    generic_search = [
        "/?s={query}", "/search?q={query}",
        "/index.php?do=search&subaction=search&story={query}",
    ]
    generic_direct = [
        "/{slug}", "/film/{slug}", "/films/{slug}",
        "/anime/{slug}", "/serie/{slug}", "/series/{slug}",
    ]
    if experiment_variant >= 3:
        generic_search.extend([
            "/search/{query}", "/search/{slug}",
            "/recherche?q={query}", "/recherche/{slug}",
            "/api/search?q={query}", "/api/search/{query}",
            "/ajax/search?query={query}",
        ])
        generic_direct.extend([
            "/watch/{slug}", "/movie/{id}", "/film/{id}", "/title/{id}",
            "/player/{id}", "/embed/{id}", "/api/sources/{id}",
            "/api/stream/{id}", "/api/servers/{id}",
            "/episode/{id}/{season}/{episode}",
        ])
    search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=24)
    direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, generic_direct, limit=32)
    if experiment_failure == "media_extraction_gap":
        # Current bytes have already reached a player. From variant 0 onward,
        # keep exploration at/after that causal frontier: owned search recipes
        # may still be needed to reacquire a fresh player, but generic catalogue
        # guesses and TMDB-as-provider-id terminal routes are no longer useful.
        terminal_owned = [
            route for route in learned_direct
            if _route_role(route) in TERMINAL_MEDIA_ROLES
        ]
        terminal_configured = [
            route for route in configured_direct
            if _route_role(route) in TERMINAL_MEDIA_ROLES
        ]
        terminal_peer = [
            route for route in peer_direct
            if experiment_variant >= peer_route_min_variant
            and _route_role(route) in TERMINAL_MEDIA_ROLES
        ]
        search_paths = _unique_routes(configured_search, learned_search, limit=12)
        direct_paths = _unique_routes(
            terminal_owned,
            terminal_configured,
            terminal_peer,
            limit=24,
        )
    if experiment_variant == 4:
        terminal_generic = [
            "/player/{id}", "/embed/{id}", "/watch/{slug}",
            "/api/sources/{id}", "/api/stream/{id}", "/api/servers/{id}",
            "/episode/{id}/{season}/{episode}",
        ]
        terminal_peer = [
            route for route in peer_direct
            if _route_role(route) in {"player", "source", "api", "episode"}
        ]
        if experiment_failure == "route_proven_gap":
            search_paths = _unique_routes(configured_search, learned_search, limit=16)
            direct_paths = _unique_routes(
                learned_direct, configured_direct, terminal_peer, terminal_generic, limit=32
            )
        elif experiment_failure == "chain_terminal_gap":
            search_paths = _unique_routes(configured_search, learned_search, limit=12)
            direct_paths = _unique_routes(
                [
                    route for route in learned_direct
                    if _route_role(route) in {"player", "source", "api", "episode"}
                ],
                configured_direct, terminal_peer, terminal_generic, learned_direct,
                limit=32,
            )
        elif experiment_failure == "candidate_replay_gap":
            exact_search = [route for route in learned_search if not _ROUTE_PLACEHOLDER.search(route)]
            templated_search = [route for route in learned_search if _ROUTE_PLACEHOLDER.search(route)]
            exact_direct = [route for route in learned_direct if not _ROUTE_PLACEHOLDER.search(route)]
            templated_direct = [route for route in learned_direct if _ROUTE_PLACEHOLDER.search(route)]
            search_paths = _unique_routes(exact_search, templated_search, configured_search, limit=20)
            direct_paths = _unique_routes(exact_direct, templated_direct, configured_direct, limit=32)
        elif experiment_failure == "media_extraction_gap":
            # The current run already proved the player. Do not regress into
            # catalogue discovery and do not synthesize provider-local IDs from
            # TMDB placeholders. Replay owned recipes and only proven terminal
            # route shapes.
            search_paths = _unique_routes(configured_search, learned_search, limit=12)
            direct_paths = _unique_routes(
                [
                    route for route in learned_direct
                    if _route_role(route) in TERMINAL_MEDIA_ROLES
                ],
                [
                    route for route in configured_direct
                    if _route_role(route) in TERMINAL_MEDIA_ROLES
                ],
                limit=24,
            )
        elif experiment_failure == "provider_transport_gap":
            search_paths = _unique_routes(
                learned_search, configured_search, peer_search, generic_search, limit=24
            )
            direct_paths = _unique_routes(
                learned_direct, configured_direct, peer_direct, generic_direct, limit=32
            )
    # Final-strategy Learning generations are deliberately different programs:
    # g3 = evidence fusion, g4 = broader terminal traversal, g5 = bounded broad
    # fallback. Production never emits >g2.
    if experiment_variant == 4 and experiment_generation >= 3:
        search_paths = _unique_routes(search_paths, peer_search, limit=28)
        direct_paths = _unique_routes(direct_paths, peer_direct, limit=36)
    if experiment_variant == 4 and experiment_generation >= 4:
        direct_paths = _unique_routes(
            direct_paths,
            [
                "/player/{id}", "/embed/{id}", "/watch/{slug}",
                "/api/sources/{id}", "/api/stream/{id}", "/api/servers/{id}",
                "/episode/{id}/{season}/{episode}",
            ],
            limit=40,
        )
    if experiment_variant == 4 and experiment_generation >= 5:
        search_paths = _unique_routes(
            search_paths,
            generic_search,
            [
                "/api/search?q={query}",
                "/ajax/search?query={query}",
                "/index.php?do=search&subaction=search&story={query}",
            ],
            limit=32,
        )
        direct_paths = _unique_routes(direct_paths, generic_direct, limit=40)

    # Second-order strategies are not another wider gN pass. They deliberately
    # change which evidence is trusted and which graph is traversed after the
    # bounded g2..g5 family is exhausted.
    second_order_role_preferences: list[str] | None = None
    transition_prefixes: list[str] = []
    inline_token_resolver_contract = ""
    if new_strategy_id == "provider_positive_program_replay_v1":
        # This is an exact same-provider replay, not a generic recovery wave.
        # Do not mix peer/generic routes or recipes into the same bounded
        # experiment: the selected positive-program fingerprint owns the trial.
        positive_routes = _unique_routes(positive_program_routes(provider_id), limit=64)
        search_paths = [
            route for route in positive_routes
            if _route_role(route) == "search"
        ][:24]
        direct_paths = [
            route for route in positive_routes
            if _route_role(route) != "search"
        ][:32]
        request_recipes = _unique_request_recipes(
            positive_request_recipes,
            limit=32,
        )
        transition_prefixes = _owned_transition_prefixes(direct_paths)
        second_order_role_preferences = [
            "player", "source", "api", "episode", "detail", "other", "search"
        ]
    elif new_strategy_id == "route_transition_graph_v1":
        search_paths = _unique_routes(configured_search, learned_search, limit=12)
        direct_paths = _unique_routes(
            learned_direct,
            [route for route in peer_direct if _route_role(route) in {"detail", "episode", "player", "source", "api"}],
            limit=36,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, peer_request_recipes, limit=36
        )
        second_order_role_preferences = ["detail", "episode", "player", "source", "api", "other"]
    elif new_strategy_id == "route_transition_graph_v2":
        # Manual oracle promoted into reusable Brain infrastructure after the
        # FORCE materializer repeatedly merged v1/v2 instead of synthesizing a
        # distinct executor. v2 is intentionally same-provider-first: it uses
        # retained positive/current/historical request programs and follows only
        # transition prefixes literally observed in provider-owned route DATA.
        # Runtime-response salvage then mines terminal/player URLs from successful
        # text/json responses without inventing provider-local routes.
        positive_routes = _unique_routes(
            positive_program_routes(provider_id),
            learned_direct,
            configured_direct,
            limit=64,
        )
        search_paths = _unique_routes(
            configured_search,
            learned_search,
            [route for route in positive_program_routes(provider_id) if _route_role(route) == "search"],
            limit=16,
        )
        direct_paths = _unique_routes(
            [
                route for route in positive_routes
                if _route_role(route) in {"detail", "episode", "player", "source", "api", "other"}
            ],
            limit=40,
        )
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=24)
        request_recipes = _unique_request_recipes(
            positive_request_recipes,
            current_request_recipes,
            historical_provider_request_recipes,
            provider_request_recipes,
            limit=48,
        )
        second_order_role_preferences = ["detail", "episode", "player", "source", "api", "other"]
    elif new_strategy_id == "route_transition_graph_v3":
        search_paths = _unique_routes(peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(peer_direct, positive_program_routes(provider_id), limit=36)
        request_recipes = _unique_request_recipes(current_request_recipes, positive_request_recipes, historical_provider_request_recipes, provider_request_recipes, peer_request_recipes, limit=36)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v4":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=36)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=36)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=36), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v5":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=36)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=36)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=36), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v6":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=30)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=30), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v7":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=15), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v8":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v9":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=30)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=20)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=50)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=20), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v10":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=15), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v11":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=30), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v12":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, positive_program_routes(provider_id), limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=30), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v13":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=15), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v14":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, positive_program_routes(provider_id), limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v15":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=25)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=10), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v16":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=25)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=10), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v17":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=30), limit=15)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v18":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v19":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=30)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v20":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=30)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=30), limit=30)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v21":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v22":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v23":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=15)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=30)
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=5)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v24":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=30)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "route_transition_graph_v25":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v26":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v27":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v28":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v29":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v30":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v31":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v32":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v33":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v34":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v35":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v36":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v37":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v38":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v39":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v40":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v41":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v42":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v43":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v44":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v45":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v46":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v47":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v48":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v49":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v50":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(direct_paths, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_transition_graph_v51":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["episode", "source", "player", "api", "detail"]
    elif new_strategy_id == "route_transition_graph_v52":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "route_peer_transition_replay_v1":
        search_paths = _unique_routes(learned_search, peer_search, limit=18)
        direct_paths = _unique_routes(peer_direct, learned_direct, limit=40)
        request_recipes = _unique_request_recipes(
            peer_request_recipes, current_request_recipes, provider_request_recipes, limit=40
        )
        second_order_role_preferences = ["player", "source", "api", "detail", "episode", "other"]
    elif new_strategy_id == "terminal_transition_graph_v1":
        search_paths = _unique_routes(configured_search, learned_search, limit=8)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}],
            [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}],
            limit=36,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, peer_request_recipes, limit=40
        )
        # Provider-owned route DATA may contain intermediate post-detail route
        # families that are intentionally not classified as player/api routes.
        # Mine them only when they are observed in successful response bodies.
        transition_prefixes = _owned_transition_prefixes(learned_direct)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v2":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=20)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=30)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v3":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v4":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=30)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=20)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=50)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=20), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v5":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=10), limit=5)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v6":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=5)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=5)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v7":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=30)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=20)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=50)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=20), limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "terminal_transition_graph_v8":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v9":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["player", "source", "episode", "api", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v10":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v11":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["player", "source", "episode", "api", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v12":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v13":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "terminal_transition_graph_v14":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["player", "source", "episode", "api", "detail"]
    elif new_strategy_id == "terminal_request_program_inference_v1":
        search_paths = _unique_routes(learned_search, configured_search, limit=8)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}],
            limit=28,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, positive_request_recipes, historical_provider_request_recipes,
            peer_request_recipes, limit=48
        )
        second_order_role_preferences = ["api", "source", "player", "episode", "other", "detail"]
    elif new_strategy_id == "candidate_divergence_trace_v1":
        retained_routes = _unique_routes(positive_program_routes(provider_id), _patch_routes(patch), limit=48)
        search_paths = [route for route in retained_routes if _route_role(route) == "search"][:12]
        direct_paths = [route for route in retained_routes if _route_role(route) != "search"][:32]
        request_recipes = _unique_request_recipes(
            current_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=36
        )
        second_order_role_preferences = ["player", "source", "api", "detail", "episode", "other"]
    elif new_strategy_id == "candidate_request_program_replay_v1":
        retained_routes = _unique_routes(positive_program_routes(provider_id), learned_routes, limit=48)
        search_paths = [route for route in retained_routes if _route_role(route) == "search"][:12]
        direct_paths = [route for route in retained_routes if _route_role(route) != "search"][:32]
        request_recipes = _unique_request_recipes(
            positive_request_recipes, current_request_recipes, provider_request_recipes, limit=48
        )
        second_order_role_preferences = ["api", "player", "source", "detail", "episode", "other"]
    elif new_strategy_id == "player_protocol_family_replay_v1":
        search_paths = _unique_routes(learned_search, configured_search, limit=8)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES],
            [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES],
            limit=32,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, peer_request_recipes, limit=48
        )
        second_order_role_preferences = ["source", "api", "player", "other", "episode", "detail"]
    elif new_strategy_id == "media_response_shape_inference_v1":
        search_paths = _unique_routes(learned_search, limit=6)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES],
            limit=24,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, positive_request_recipes, provider_request_recipes, limit=48
        )
        second_order_role_preferences = ["api", "source", "player", "other", "episode", "detail"]
    elif new_strategy_id == "search_contract_inference_v1":
        search_paths = _unique_routes(learned_search, peer_search, configured_search, generic_search, limit=32)
        direct_paths = _unique_routes(learned_direct, peer_direct, limit=24)
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, peer_request_recipes, limit=40
        )
        second_order_role_preferences = ["search", "detail", "episode", "player", "source", "api", "other"]
    elif new_strategy_id == "search_response_route_binding_v1":
        search_paths = _unique_routes(peer_search, learned_search, configured_search, limit=28)
        direct_paths = _unique_routes(peer_direct, learned_direct, limit=32)
        request_recipes = _unique_request_recipes(
            peer_request_recipes, current_request_recipes, provider_request_recipes, limit=48
        )
        second_order_role_preferences = ["search", "api", "detail", "player", "source", "episode", "other"]
    elif new_strategy_id == "transport_request_differential_v1":
        search_paths = _unique_routes(learned_search, configured_search, limit=12)
        direct_paths = _unique_routes(learned_direct, configured_direct, limit=24)
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, limit=32
        )
        second_order_role_preferences = ["api", "detail", "search", "player", "source", "episode", "other"]
    elif new_strategy_id == "transport_request_differential_v2":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail"]
    elif new_strategy_id == "identity_alias_search_traversal_v1":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, generic_search, limit=32)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in {"detail", "episode", "player", "source", "api"}],
            peer_direct,
            limit=32,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, peer_request_recipes, limit=40
        )
        second_order_role_preferences = ["search", "detail", "episode", "player", "source", "api", "other"]
    elif new_strategy_id == "runtime_response_salvage_v1":
        search_paths = _unique_routes(configured_search, learned_search, limit=16)
        direct_paths = _unique_routes(learned_direct, configured_direct, limit=28)
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
        )
        second_order_role_preferences = ["api", "source", "player", "detail", "episode", "search", "other"]
    elif new_strategy_id == "catalogue_inline_token_resolver_v2":
        search_paths = _unique_routes(learned_search, configured_search, limit=12)
        direct_paths = _unique_routes(learned_direct, configured_direct, limit=28)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, limit=32)
        second_order_role_preferences = ["api", "player", "source", "episode", "detail", "other"]
        inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
    elif new_strategy_id == "document_request_contract_mining_v1":
        search_paths = _unique_routes(learned_search, configured_search, limit=12)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            limit=32,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
        )
        second_order_role_preferences = ["player", "source", "api", "episode", "detail", "other"]
    elif new_strategy_id == "document_request_contract_mining_v2":
        search_paths = _unique_routes(learned_search, configured_search, limit=12)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            limit=32,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
        )
        second_order_role_preferences = ["player", "source", "api", "episode", "detail", "other"]
        # media_extraction_gap is downstream of an observed player target. Keep
        # the source-family resolver capability in the same candidate so the
        # request-contract miner runs on the player page that established this
        # frontier instead of silently falling back to the published parent path.
        if experiment_failure == "media_extraction_gap":
            inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
    elif new_strategy_id == "external_player_script_request_bootstrap_v1":
        # The FORCE planner may have accepted an exact-parent, identity-safe
        # player frontier even when the fresh census still says search_gap.
        # Preserve the V2 player-reaching resolver and current-owned request
        # contracts in that narrowly proven case; otherwise the new script
        # parser can never see the player page it is meant to analyze.
        external_player_followup = (
            (
                brain_plan.get("forcePreferredSelected") is True
                or (
                    brain_plan.get("crossWaveCausalSelected") is True
                    and str(brain_plan.get("crossWaveCausalProfile") or "")
                    == "external_player_script_request_bootstrap_v1"
                    and post_exhaustion_strategy_profile
                    == "external_player_script_request_bootstrap_v1"
                )
                or (
                    brain_plan.get("learningPreferredSelected") is True
                    and str(brain_plan.get("learningPreferredFailureClass") or "")
                    == "media_extraction_gap"
                )
            )
            and str(brain_plan.get("postExhaustionSourceFailureClass") or "")
            == "media_extraction_gap"
        )
        if external_player_followup:
            search_paths = _unique_routes(learned_search, configured_search, limit=12)
            direct_paths = _unique_routes(
                [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
                [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
                limit=32,
            )
            request_recipes = _unique_request_recipes(
                current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
            )
            second_order_role_preferences = ["player", "source", "api", "episode", "detail", "other"]
            inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
        else:
            search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=10)
            direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=5)
            request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, historical_provider_request_recipes, peer_request_recipes, limit=20)
            second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "player_response_continuation_v1":
        # Preserve the exact player-reaching capability that authorized this
        # successor. The fresh census can still report search_gap even though
        # exact-parent FORCE evidence has refined the causal frontier to
        # media_extraction_gap. Losing the resolver here makes continuation run
        # against search/content pages and it can never exercise its own request.
        continuation_player_followup = (
            brain_plan.get("forcePreferredSelected") is True
            and str(brain_plan.get("postExhaustionSourceFailureClass") or "") == "media_extraction_gap"
        )
        search_paths = _unique_routes(learned_search, configured_search, limit=12)
        direct_paths = _unique_routes(
            [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
            limit=32,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
        )
        second_order_role_preferences = ["player", "source", "api", "episode", "detail", "other"]
        if experiment_failure == "media_extraction_gap" or continuation_player_followup:
            inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
    elif new_strategy_id == "player_script_request_bootstrap_v1":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=10)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=10)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, limit=20)
        second_order_role_preferences = ["source", "api", "player", "episode", "detail", "other"]
    elif new_strategy_id == "document_request_contract_mining_v6":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, positive_program_routes(provider_id), peer_direct, limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "document_request_contract_mining_v5":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, peer_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["player", "source", "api", "episode", "detail"]
    elif new_strategy_id == "document_request_contract_mining_v4":
        search_paths = _unique_routes(configured_search, learned_search, peer_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(_unique_routes(direct_paths, learned_direct, limit=16), limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "document_request_contract_mining_v3":
        search_paths = _unique_routes(configured_search, learned_search, generic_search, limit=12)
        direct_paths = _unique_routes(configured_direct, learned_direct, [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in positive_program_routes(provider_id) if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], [route for route in peer_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}], limit=16)
        request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, positive_request_recipes, historical_provider_request_recipes, limit=20)
        transition_prefixes = _owned_transition_prefixes(learned_direct, limit=10)
        second_order_role_preferences = ["source", "player", "api", "episode", "detail"]
    elif new_strategy_id == "provider_session_bootstrap_replay_v1":
        if experiment_failure == "media_extraction_gap":
            # Compose the already-proven scripted request-contract miner with
            # session establishment. Replacing V2 here would regress the exact
            # capability that reached provider requests and make the follow-up
            # causally meaningless.
            search_paths = _unique_routes(learned_search, configured_search, limit=12)
            direct_paths = _unique_routes(
                [route for route in learned_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
                [route for route in configured_direct if _route_role(route) in TERMINAL_MEDIA_ROLES | {"detail", "episode"}],
                limit=32,
            )
            request_recipes = _unique_request_recipes(
                current_request_recipes, provider_request_recipes, positive_request_recipes, limit=40
            )
            second_order_role_preferences = ["player", "source", "api", "episode", "detail", "other"]
            inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
        else:
            search_paths = _unique_routes(learned_search, configured_search, limit=12)
            direct_paths = _unique_routes(learned_direct, configured_direct, limit=24)
            request_recipes = _unique_request_recipes(
                current_request_recipes, provider_request_recipes, limit=32
            )
            second_order_role_preferences = ["detail", "search", "api", "player", "source", "episode", "other"]

    # A planner-selected post-exhaustion strategy is a distinct causal
    # program, not a relabelled advisor experiment. Keep advisor metadata on
    # the plan for provenance, but do not let its route/recipe knobs overwrite
    # the evolved strategy's own bounded program.
    post_exhaustion_owns_program = bool(post_exhaustion_strategy_profile)
    llm_experiment = (
        brain_plan.get("llmAdvisorExperiment")
        if not post_exhaustion_owns_program
        and isinstance(brain_plan.get("llmAdvisorExperiment"), dict)
        else {}
    )
    llm_experiment_fingerprint = (
        str(brain_plan.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        if not post_exhaustion_owns_program
        else ""
    )
    llm_roles: list[str] | None = None
    if llm_experiment and llm_experiment_fingerprint:
        route_policy = str(llm_experiment.get("routePolicy") or "owned_only")
        recipe_policy = str(llm_experiment.get("recipePolicy") or "current_only")
        owned_search = _unique_routes(configured_search, learned_search, limit=32)
        owned_direct = _unique_routes(configured_direct, learned_direct, limit=40)
        if route_policy == "owned_plus_peer":
            search_paths = _unique_routes(owned_search, peer_search, limit=32)
            direct_paths = _unique_routes(owned_direct, peer_direct, limit=40)
        elif route_policy == "owned_plus_peer_generic":
            search_paths = _unique_routes(owned_search, peer_search, generic_search, limit=32)
            direct_paths = _unique_routes(owned_direct, peer_direct, generic_direct, limit=40)
        else:
            search_paths = owned_search
            direct_paths = owned_direct

        if recipe_policy == "current_plus_provider_peer":
            request_recipes = _unique_request_recipes(
                current_request_recipes, provider_request_recipes, peer_request_recipes, limit=48
            )
        elif recipe_policy == "current_plus_provider":
            request_recipes = _unique_request_recipes(
                current_request_recipes, provider_request_recipes, limit=40
            )
        else:
            request_recipes = _unique_request_recipes(current_request_recipes, limit=32)

        if llm_experiment.get("terminalOnly") is True:
            direct_paths = [
                route for route in direct_paths
                if _route_role(route) in TERMINAL_MEDIA_ROLES | {"episode"}
            ]
        raw_roles = llm_experiment.get("roleOrder")
        if isinstance(raw_roles, list):
            allowed_roles = {"search", "detail", "episode", "player", "source", "api", "other"}
            llm_roles = [
                str(role) for role in raw_roles
                if str(role) in allowed_roles
            ] or None

    if _generated_route_profile_preserves_v2_capabilities(new_strategy_id):
        # A novel LLM strategy may prioritize new peer/semantic evidence, but
        # must not discard the provider's own known/observed search, detail and
        # request vocabulary. This restores v2's trusted fallback *without*
        # editing an individual provider or overriding model-authored strategy.
        search_paths = _unique_routes(
            configured_search, learned_search, search_paths, limit=32,
        )
        direct_paths = _unique_routes(
            configured_direct, learned_direct, direct_paths, limit=48,
        )
        request_recipes = _unique_request_recipes(
            current_request_recipes, provider_request_recipes, request_recipes,
            limit=48,
        )

    role_preferences = llm_roles or second_order_role_preferences or _experiment_role_preferences(
        census_focus,
        experiment_failure,
        experiment_variant,
    )
    role_order = {role: index for index, role in enumerate(role_preferences)}
    # Binding placeholders are causal request-program inputs, not standalone
    # direct paths. They become executable only after an earlier response has
    # produced the binding value.
    direct_paths = [
        route for route in direct_paths
        if not _BINDING_PLACEHOLDER.search(route)
    ]
    if role_order:
        direct_paths = sorted(
            direct_paths,
            key=lambda route: (
                role_order.get(_route_role(route), len(role_order)),
                0 if _ROUTE_PLACEHOLDER.search(route) else 1,
                len(route),
                route,
            ),
        )
    blocked_hosts = set(INFRASTRUCTURE_HOSTS)
    blocked_hosts.add("fstream.top")
    blocked_hosts.update(str(v).casefold().lstrip(".") for v in recovery_options.get("blocked_hosts") or [] if str(v).strip())
    blocked_hosts.update(network_hints["blocked_hosts"])
    blocked_paths = {"/gtag/js", "/cdn-cgi/rum", "/beacon.min.js", "/troll/"}
    blocked_paths.update(str(v).casefold() for v in recovery_options.get("blocked_path_patterns") or [] if str(v).strip())
    blocked_paths.update(network_hints["blocked_paths"])

    endpoint_origins: list[str] = []
    recipe_origins = [
        str(recipe.get("origin") or "")
        for recipe in request_recipes
        if str(recipe.get("origin") or "").startswith(("http://", "https://"))
    ]
    fixed_endpoint = patch.get("fixed_endpoint") if isinstance(patch.get("fixed_endpoint"), dict) else {}
    origin_inputs = (
        [
            base_url,
            patch.get("official_site"),
            *recipe_origins,
        ]
        if strict_positive_replay
        else [
            base_url,
            structure_origin,
            patch.get("official_site"),
            patch.get("official_api"),
            fixed_endpoint.get("api"),
            *observed,
            *network_hints["bases"],
            *recipe_origins,
        ]
    )
    for raw in origin_inputs:
        peer = _origin(raw)
        if not peer:
            continue
        host = (urlparse(peer).hostname or "").casefold()
        if host in INFRASTRUCTURE_HOSTS or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS):
            continue
        if peer not in endpoint_origins:
            endpoint_origins.append(peer)

    if experiment_variant == 4 and experiment_failure == "provider_transport_gap":
        alternates = [origin for origin in endpoint_origins if origin != base_url]
        if alternates:
            # g2 keeps the established first failover. Learning g3+ rotates the
            # provider-owned origin deterministically so repeated generations do
            # not probe the same transport topology under a different label.
            alternate_index = 0 if experiment_generation <= 2 else (experiment_generation - 2) % len(alternates)
            base_url = alternates[alternate_index]

    default_max_recipe_passes = (
        3 if experiment_generation <= 2
        else 4 if experiment_generation == 3
        else 5 if experiment_generation == 4
        else 6
    )
    default_max_pages = max(
        int(census_focus.get("max_pages") or 10),
        14 if experiment_variant == 1
        else 12 if experiment_variant == 2
        else 20 if experiment_variant == 3
        else (
            24 if experiment_generation <= 2
            else 28 if experiment_generation == 3
            else 32 if experiment_generation == 4
            else 36
        ) if experiment_variant == 4
        else 10,
    )
    default_max_embeds = max(
        min(40, structure_variant_count) if structure_variant_count else 0,
        int(census_focus.get("max_embeds") or 10),
        (
            24 if experiment_generation <= 2
            else 28 if experiment_generation == 3
            else 32 if experiment_generation == 4
            else 36
        ) if experiment_variant == 4
        else 24 if experiment_variant in {1, 2, 3}
        else 10,
    )
    default_max_depth = max(
        int(census_focus.get("max_depth") or 3),
        (
            4 if experiment_generation <= 2
            else 5 if experiment_generation in {3, 4}
            else 6
        ) if experiment_variant == 4
        else 4 if experiment_variant in {1, 2, 3}
        else 3,
    )
    max_recipe_passes = max(1, min(6, int(llm_experiment.get("maxRecipePasses") or default_max_recipe_passes)))
    max_pages = max(6, min(36, int(llm_experiment.get("maxPages") or default_max_pages)))
    max_embeds = max(6, min(36, int(llm_experiment.get("maxEmbeds") or default_max_embeds)))
    max_depth = max(2, min(6, int(llm_experiment.get("maxDepth") or default_max_depth)))
    # A generated search/route recovery must be able to query the canonical
    # title aliases already supplied by TMDB (e.g. localized title vs source
    # catalogue title). No alias itself grants a new content identity.
    alias_search = (
        new_strategy_id == "identity_alias_search_traversal_v1"
        or (
            _generated_route_profile_preserves_v2_capabilities(new_strategy_id)
            and experiment_failure in {"search_gap", "route_proven_gap"}
        )
        or llm_experiment.get("aliasSearch") is True
    )
    runtime_response_salvage = (
        new_strategy_id in {
            "runtime_response_salvage_v1",
            "media_response_shape_inference_v1",
            "terminal_transition_graph_v1",
            "route_transition_graph_v2",
        }
        or _generated_route_profile_preserves_v2_capabilities(new_strategy_id)
        or llm_experiment.get("responseSalvage") is True
    )
    session_bootstrap_media_followup = (
        new_strategy_id == "provider_session_bootstrap_replay_v1"
        and experiment_failure == "media_extraction_gap"
    )
    generated_document_request = (
        _generated_document_request_profile_preserves_v2_capabilities(new_strategy_id)
    )
    if generated_document_request and experiment_failure == "media_extraction_gap":
        # v2 established the player/source resolver composition for this family.
        # New architecture-generated children add a distinct request strategy;
        # they must not accidentally regress the inherited resolver primitive.
        inline_token_resolver_contract = "same-origin-api-lien-j-l-v1"
    document_request_mining = (
        new_strategy_id in {"document_request_contract_mining_v1", "document_request_contract_mining_v2"}
        or generated_document_request
        or session_bootstrap_media_followup
        or new_strategy_id == "external_player_script_request_bootstrap_v1"
        or new_strategy_id == "player_response_continuation_v1"
        or llm_experiment.get("documentRequestMining") is True
    )
    scripted_request_mining = (
        new_strategy_id == "document_request_contract_mining_v2"
        or (
            new_strategy_id == "document_request_contract_mining_v1"
            and experiment_failure in {
                "search_gap", "route_proven_gap", "provider_transport_gap",
                "transport_blocked", "chain_terminal_gap",
            }
        )
        or generated_document_request
        or session_bootstrap_media_followup
        or new_strategy_id == "external_player_script_request_bootstrap_v1"
        or new_strategy_id == "player_response_continuation_v1"
    )
    session_bootstrap = new_strategy_id == "provider_session_bootstrap_replay_v1" or llm_experiment.get("sessionBootstrap") is True
    lego_scripts = patch.get("provider_lego_scripts") if isinstance(patch.get("provider_lego_scripts"), list) else []
    dle_signal_routes = [
        str(route)
        for route in [*configured_search, *configured_direct, *learned_search, *learned_direct]
    ]
    dle_live_search = any("dle" in str(script).casefold() for script in lego_scripts) or any(
        marker in route.casefold()
        for route in dle_signal_routes
        for marker in ("do=search", "newsid=", "engine/ajax/")
    )

    return {
        "provider_name": str(metadata.get("name") or provider_id or "Provider"),
        "base_url": base_url,
        "endpoint_origins": endpoint_origins[:32],
        "source_reader_origins": (
            _curated_source_reader_origins(provider_id)
            if scripted_request_mining and not strict_positive_replay else []
        ),
        "max_reader_attempts": 24,
        "types": types,
        "search_paths": search_paths,
        "direct_paths": direct_paths,
        "transition_prefixes": transition_prefixes,
        "request_recipes": request_recipes,
        "contract_probes": contract_probes,
        "historical_prior_ids": [row["id"] for row in historical_priors],
        "historical_solution_classes": [row["solutionClass"] for row in historical_priors],
        "nearest_archetype_peers": [
            {"providerId": row["providerId"], "score": row["score"], "strategy": row["strategy"]}
            for row in nearest_peers
        ],
        "route_prior_counts": {
            "historicalCases": len(historical_priors),
            "nearestArchetypePeers": len(nearest_peers),
            "provider": len(learned_routes),
            "currentStructureRoutes": len(structure_routes),
            "currentStructureVariantCount": structure_variant_count,
            "peer": len(peer_routes),
            "search": len(search_paths),
            "direct": len(direct_paths),
            "requestRecipes": len(request_recipes),
            "currentContractProbes": len(contract_probes),
            "currentObservationRequestRecipes": len(current_request_recipes),
            "providerRequestRecipes": len(provider_request_recipes),
            "positiveProgramRequestRecipes": len(positive_program_request_recipes(provider_id)),
            "positiveProgramRoutes": len(positive_program_routes(provider_id)),
            "positiveProgramUserAgent": bool(validated_positive_user_agent),
            "peerRequestRecipes": len(peer_request_recipes),
        },
        "repair_focus": (
            f"lane:{','.join(target_categories)}"
            if target_categories
            else "variant-coverage"
            if experiment_failure == "variant_coverage_gap"
            else "media-extraction"
            if experiment_failure == "media_extraction_gap"
            else census_focus.get("focus") or "generic"
        ),
        "census_status": census_focus.get("status") or "",
        "experiment_variant": experiment_variant,
        "experiment_generation": experiment_generation,
        "experiment_failure_class": experiment_failure,
        "experiment_strategy": (
            "owned-evidence"
            if experiment_variant == 0
            else "route-shape-transfer"
            if experiment_variant == 1
            else "request-recipe-transfer"
            if experiment_variant == 2
            else "expanded-discovery"
            if experiment_variant == 3
            else "learned-family-new-strategy"
        ),
        "new_strategy_id": new_strategy_id,
        "inline_token_resolver_contract": inline_token_resolver_contract,
        "positive_program_replay": strict_positive_replay,
        "positive_program_fingerprint": (
            expected_positive_program_fingerprint if strict_positive_replay else ""
        ),
        "alias_search": alias_search,
        "llm_experiment_fingerprint": llm_experiment_fingerprint,
        "llm_experiment_applied": bool(llm_experiment and llm_experiment_fingerprint),
        "runtime_response_salvage": runtime_response_salvage,
        "document_request_mining": document_request_mining,
        "scripted_request_mining": scripted_request_mining,
        "dle_live_search": dle_live_search,
        "session_bootstrap": session_bootstrap,
        "historical_strategy_profile": historical_strategy_profile,
        "historical_strategy_case": str(brain_plan.get("historicalStrategyCase") or ""),
        "post_exhaustion_strategy_profile": post_exhaustion_strategy_profile,
        "post_exhaustion_strategy_method": str(brain_plan.get("postExhaustionStrategyMethod") or ""),
        "peer_route_min_variant": peer_route_min_variant,
        "peer_recipe_min_variant": peer_recipe_min_variant,
        "negative_memory_matches": max(0, int(brain_plan.get("negativeMemoryMatches") or 0)),
        "max_recipe_passes": max_recipe_passes,
        "max_pages": max_pages,
        "max_embeds": max_embeds,
        "max_depth": max_depth,
        "timeout_ms": max(2000, min(int(recovery_options.get("timeout_ms") or 9000), 20000)),
        "user_agent": validated_positive_user_agent or network_hints["user_agent"],
        "blocked_hosts": sorted(blocked_hosts),
        "blocked_path_patterns": sorted(blocked_paths),
    }



def augment_accepted_runtime_program(
    candidate: dict[str, Any],
    result: dict[str, Any] | None,
    program: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Merge only replayable current-run winning requests into accepted DATA.

    The repair options describe what the generator intended to try. The winning
    health result is higher-authority evidence of what actually executed. Reuse
    the same conservative observation->recipe compiler used by Brain exploration
    so secrets/opaque values stay excluded and dependent requests require an
    observed causal binding.
    """
    if not isinstance(program, dict) or not isinstance(result, dict):
        return program
    options = program.get("options")
    if not isinstance(options, dict):
        return program
    observed = observed_request_recipes(candidate, result)
    if not observed:
        return program

    existing = [
        row for row in options.get("request_recipes") or []
        if isinstance(row, dict)
    ]
    options["request_recipes"] = _unique_request_recipes(
        observed,
        existing,
        limit=32,
    )

    search_paths = [
        str(value) for value in options.get("search_paths") or []
        if _safe_route(value)
    ]
    direct_paths = [
        str(value) for value in options.get("direct_paths") or []
        if _safe_route(value)
    ]
    for recipe in observed:
        route = _safe_route(recipe.get("route"))
        if not route:
            continue
        role = str(recipe.get("role") or "").casefold()
        target = search_paths if role == "search" else direct_paths
        if route not in target:
            target.append(route)
    options["search_paths"] = search_paths[:16]
    options["direct_paths"] = direct_paths[:32]
    return program


def _fixture_category_gap(result: dict[str, Any]) -> bool:
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    required = {
        str(value).strip().casefold()
        for value in evidence.get("required_fixture_categories") or []
        if str(value).strip()
    }
    healthy = {
        str(value).strip().casefold()
        for value in evidence.get("healthy_fixture_categories") or []
        if str(value).strip()
    }
    return bool(required and not required.issubset(healthy))


def _adaptive_failure(result: dict[str, Any]) -> bool:
    """Return whether a runtime observation must enter bounded repair.

    Availability labels are observations, not terminal decisions. A provider can
    be aggregate-healthy while still missing a declared movie/TV/anime lane; that
    category debt must remain repairable until the strict promotion gate proves
    every required category. Otherwise anything that is both healthy and backed
    by at least one playable stream may stop bounded repair.
    """
    status = str(result.get("status") or "runtime_error")
    if status in NON_REPAIRABLE_POLICY_STATUSES:
        return False
    playable = _base.playable_stream_count(result)
    if not (status == "healthy" and playable > 0):
        return True
    # Any playable stream whose identity is explicitly unverified is still a
    # content identity gap, even when another stream on the same provider is
    # already verified. Keep it repairable so a Brain identity plan can select
    # the causal identity executor instead of stopping on the coarse healthy
    # label. Absent identity counters remain conservative; contradictions and
    # duration mismatches still stop bounded repair.
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    unverified = evidence.get("identity_unverified_streams")
    def _zero(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value == 0
    def _positive(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value > 0
    return bool(
        _positive(unverified)
        and _zero(evidence.get("identity_contradiction_count", 0))
        and _zero(evidence.get("duration_identity_mismatch_count", 0))
    )


def _load_safe_structured_parse_module():
    script = ROOT / "scripts" / "adaptive_runtime" / "safe_structured_parse_v1.py"
    spec = importlib.util.spec_from_file_location("nuvio_safe_structured_parse", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _safe_structured_parse_applicable(source_text: str) -> bool:
    try:
        patched = _load_safe_structured_parse_module().apply(source_text)
    except Exception:
        return False
    return isinstance(patched, str) and patched != source_text


def _load_html_class_token_module():
    script = ROOT / "scripts" / "adaptive_runtime" / "html_class_token_exact_v1.py"
    spec = importlib.util.spec_from_file_location("nuvio_html_class_token_exact", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _html_class_token_applicable(source_text: str) -> bool:
    try:
        patched = _load_html_class_token_module().apply(source_text)
    except Exception:
        return False
    return isinstance(patched, str) and patched != source_text


def adaptive_successor_layer_limit(
    source_text: str,
    new_options: dict[str, Any],
    candidate: dict[str, Any],
) -> bool:
    """Fail closed before generation when an attested second wrapper is full.

    This mirrors the exact provenance check in _apply_adaptive. It does NOT
    relax the two-layer safety guard or treat a wrapper/URL as playable media.
    Brain can instead route the unresolved family to a new architecture
    strategy; repeated unexecuted third-layer mutations teach nothing.
    """
    if not isinstance(source_text, str) or not isinstance(new_options, dict):
        return False
    inherited = inherited_compiled_player_frontier(
        source_text, new_options, candidate,
    ).get("inherited_compiled_frontier")
    return bool(
        isinstance(inherited, dict)
        and inherited.get("sourceMarkerVerified") is True
        and type(inherited.get("parentLayerCount")) is int
        and inherited["parentLayerCount"] >= 2
    )


def matching_profiles(candidate: dict[str, Any], result: dict[str, Any], source_text: str, config: dict[str, Any] | None = None) -> list[str]:
    config = config or load_overrides()
    matches = list(_base.matching_profiles(candidate, result, source_text, config))
    if (
        str(result.get("status") or "") == "runtime_error"
        and _safe_structured_parse_applicable(source_text)
        and SAFE_STRUCTURED_PARSE_PROFILE not in matches
    ):
        matches.append(SAFE_STRUCTURED_PARSE_PROFILE)
    if (
        _adaptive_failure(result)
        and _html_class_token_applicable(source_text)
        and HTML_CLASS_TOKEN_PROFILE not in matches
    ):
        matches.append(HTML_CLASS_TOKEN_PROFILE)
    if _adaptive_failure(result):
        options = _adaptive_runtime_options(candidate, config)
        if options is not None:
            if adaptive_successor_layer_limit(source_text, options, candidate):
                # The generator would reject every additive adaptive/causal
                # candidate before producing any bytes. Do not spend Learning
                # attempts on the same structurally impossible third layer.
                # Preserve structurally independent non-adaptive profiles.
                matches = [
                    value for value in matches
                    if value != "adaptive_runtime_recovery"
                    and not _is_causal_strategy_profile(value)
                ]
                candidate["brain_runtime_layer_exhaustion"] = {
                    "reason": "adaptive_successor_layer_budget_exhausted",
                    "sourceMarkerVerified": True,
                    "maxExecutableLayers": 2,
                    "requiresNewArchitecture": True,
                    "proofAuthority": False,
                    "publicationAuthority": False,
                }
                return matches
            causal = str(options.get("new_strategy_id") or "").strip()
            # The final causal strategy is addressable as its own profile so
            # success/failure memory is attributed to the actual strategy rather
            # than collapsing every experiment into adaptive_runtime_recovery.
            if causal and _is_causal_strategy_profile(causal) and causal not in matches:
                matches.append(causal)
            if "adaptive_runtime_recovery" not in matches:
                matches.append("adaptive_runtime_recovery")
    return matches


def _strip_generated_adaptive_wrapper(source_text: str) -> str:
    """Remove repository-generated V1-V5 adaptive wrappers before peer inference."""
    cursor = 0
    parts: list[str] = []
    while True:
        starts = [source_text.find(marker, cursor) for marker in ADAPTIVE_MARKERS]
        starts = [value for value in starts if value >= 0]
        if not starts:
            parts.append(source_text[cursor:])
            break
        start = min(starts)
        parts.append(source_text[cursor:start])
        call = source_text.find(ADAPTIVE_CALL, start)
        end = source_text.find(");", call) if call >= 0 else -1
        if call < 0 or end < 0:
            raise ValueError("unterminated adaptive runtime recovery wrapper")
        cursor = end + 2
    return "".join(parts)



def inherited_compiled_player_frontier(
    source_text: str,
    new_options: dict[str, Any],
    candidate: dict[str, Any],
) -> dict[str, Any]:
    """Carry trusted, bounded current-parent navigation into a new Brain program.

    Replacing a generated V5 wrapper removes the executable routes of its
    current-source predecessor. A media successor must extend that predecessor,
    not silently reconstruct navigation from a stale published catalogue.
    Only a digest-matching NiakVIO V7 configuration with the SAME base origin
    qualifies. All request templates are revalidated; no terminal-media proof
    or publication authority is transferred.
    """
    base = _origin(new_options.get("base_url"))
    marker_call = ADAPTIVE_CALL
    idx = source_text.rfind(marker_call)
    if not base or idx < 0:
        return new_options
    pos = idx + len(marker_call)
    # The embedded configuration is a small JSON object, not executable JS.
    try:
        prior, end = json.JSONDecoder().raw_decode(source_text[pos:pos + 65536])
    except (ValueError, TypeError):
        return new_options
    if not isinstance(prior, dict) or not source_text[pos + end:].lstrip().startswith(");"):
        return new_options
    source_json = source_text[pos:pos + end]
    # V7's core generator embeds its checksum before the V5 hardener
    # changes runtimeRevision from the generated V4/V3 label to generic-core-v3
    # and renames the marker to NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5.
    # Check that *exact audited transformation* rather than treating a V5
    # checksum as a bare untrusted comment. Keep legacy source variants bounded.
    signatures = {
        "NUVIO_ADAPTIVE_RUNTIME_CORE_V7:"
        + hashlib.sha256(source_json.encode("utf-8")).hexdigest()[:12]
    }
    hardening_label = '"runtimeRevision":"generic-core-v3"'
    if hardening_label in source_json:
        for original in (
            "generic-core-v4-current-contract-probe",
            "generic-core-v3-census-focus",
            "generic-core-v2",
        ):
            original_json = source_json.replace(
                hardening_label, f'"runtimeRevision":"{original}"', 1
            )
            signatures.add(
                "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:"
                + hashlib.sha256(original_json.encode("utf-8")).hexdigest()[:12]
            )
    if not any(signature in source_text[:idx] for signature in signatures):
        return new_options
    old_base = _origin(prior.get("baseUrl"))
    if old_base != base:
        return new_options
    current = dict(new_options)
    current_types = [str(x) for x in current.get("types") or [] if x in {"movie", "tv", "anime"}]
    old_types = [str(x) for x in prior.get("types") or [] if x in current_types]
    if old_types:
        current["types"] = list(dict.fromkeys([*old_types, *current_types]))
    for camel, snake, maximum in (
        ("searchPaths", "search_paths", 36),
        ("directPaths", "direct_paths", 36),
        ("transitionPrefixes", "transition_prefixes", 24),
    ):
        old = prior.get(camel)
        if isinstance(old, list):
            current[snake] = _unique_routes(
                [x for x in old if isinstance(x, str)],
                [x for x in current.get(snake) or [] if isinstance(x, str)],
                limit=maximum,
            )
    # A formerly executable POST/GET recipe cannot acquire a new origin,
    # credential parameter or opaque response token by inheritance.
    owned = provider_owned_observation_origins(candidate)
    inherited_recipes: list[dict[str, Any]] = []
    for raw in (prior.get("requestRecipes") or [])[:32]:
        if not isinstance(raw, dict):
            continue
        if any(_SENSITIVE_REQUEST_KEY.search(str(k)) for k in (raw.get("body") or {})):
            continue
        recipe = _safe_request_recipe(raw, peer=False)
        if not recipe:
            continue
        peer = _origin(recipe.get("origin") or base)
        if peer != base and not provider_owned_observation_origin(peer, owned):
            continue
        inherited_recipes.append(recipe)
    current["request_recipes"] = _unique_request_recipes(
        inherited_recipes,
        [v for v in current.get("request_recipes") or [] if isinstance(v, dict)],
        limit=32,
    )
    origins = []
    for value in [*(prior.get("endpointOrigins") or []), *(current.get("endpoint_origins") or [])]:
        if not isinstance(value, str):
            continue
        peer = _origin(value)
        if peer and (peer == base or provider_owned_observation_origin(peer, owned)) and peer not in origins:
            origins.append(peer)
    current["endpoint_origins"] = origins[:32]
    # Preserve the previously exercised capabilities and depth, never reduce
    # security blocklists or substitute the new strategy identity.
    for camel, snake in (
        ("runtimeResponseSalvage", "runtime_response_salvage"),
        ("documentRequestMining", "document_request_mining"),
        ("scriptedRequestMining", "scripted_request_mining"),
        ("sessionBootstrap", "session_bootstrap"),
    ):
        current[snake] = bool(prior.get(camel) is True or current.get(snake) is True)
    for camel, snake, bound in (
        ("maxPages", "max_pages", 40),
        ("maxEmbeds", "max_embeds", 40),
        ("maxDepth", "max_depth", 6),
        ("maxRecipePasses", "max_recipe_passes", 6),
    ):
        old = prior.get(camel)
        if type(old) is int and 0 < old <= bound:
            current[snake] = min(bound, max(old, int(current.get(snake) or 0)))
    for camel, snake, bound in (
        ("blockedHosts", "blocked_hosts", 64),
        ("blockedPaths", "blocked_path_patterns", 64),
    ):
        old = prior.get(camel)
        if not isinstance(old, list):
            continue
        retained = [
            str(value) for value in old
            if isinstance(value, str) and len(value) <= 180
            and not re.search(r"[\s?#@]", value)
        ]
        current[snake] = list(dict.fromkeys([
            *[str(v) for v in current.get(snake) or [] if isinstance(v, str)],
            *retained,
        ]))[:bound]
    current["inherited_compiled_frontier"] = {
        "searchPaths": len(current.get("search_paths") or []),
        "directPaths": len(current.get("direct_paths") or []),
        "requestRecipes": len(current.get("request_recipes") or []),
        "sourceMarkerVerified": True,
        "parentLayerCount": 2 if prior.get("retainVerifiedPredecessor") is True else 1,
        "proofAuthority": False,
        "publicationAuthority": False,
    }
    return current



def compose_verified_player_runtime(
    parent_source: str, stripped_native: str, successor_source: str,
) -> str:
    """Add one bounded successor to the SHA-attested previous V5 runtime.

    The predecessor stays executable. The successor may inspect the original
    player's network responses and extend it only after that reader returns no
    playable media. This avoids forcing a new strategy to rediscover an already
    reached page. No arbitrary JS from the network is executed by the Brain.
    """
    base = stripped_native.rstrip()
    if not base or not successor_source.startswith(base + "\n"):
        raise ValueError("adaptive_successor_source_prefix_mismatch")
    follower = successor_source[len(base):].lstrip("\r\n")
    if not follower.startswith("/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:"):
        raise ValueError("adaptive_successor_wrapper_unverified")
    if not parent_source.rstrip().endswith(");"):
        raise ValueError("adaptive_parent_wrapper_unterminated")
    return parent_source.rstrip() + "\n" + follower


def _source_endpoint_origins(source_text: str) -> list[str]:
    output: list[str] = []
    for raw in re.findall(r"https?://[A-Za-z0-9.-]+(?::\d+)?", source_text):
        peer = _origin(raw)
        if not peer:
            continue
        host = (urlparse(peer).hostname or "").casefold()
        if host in INFRASTRUCTURE_HOSTS or any(host.endswith("." + item) for item in INFRASTRUCTURE_HOSTS):
            continue
        if peer not in output:
            output.append(peer)
        if len(output) >= 32:
            break
    return output


def _apply_inline_token_resolver_contract(
    parent_data: bytes, contract: str,
) -> tuple[bytes, list[dict[str, Any]]]:
    """Compile the bounded source-family resolver into matching provider bytes.

    The mechanism is provider-ID agnostic and intentionally requires all three
    structural anchors. Missing anchors produce no mutation. Tokens, ids and
    resolved URLs exist only at provider runtime and are never persisted here.
    """
    if contract != "same-origin-api-lien-j-l-v1":
        raise ValueError("unsupported inline token resolver contract")
    source = parent_data.decode("utf-8", errors="strict")
    token_filter = 'if(/^https?:\\/\\//i.test(x[1]))vals.push(x[1])'
    token_filter_v2 = (
        'if(/^https?:\\/\\//i.test(x[1])||/^lien:/i.test(x[1]))vals.push(x[1])'
    )
    direct_anchor = 'async function direct(player,referer)'
    episode_anchor = (
        'var player=groups[i][idx];if(!player)continue;'
        'var rows=await direct(player,origin+"/");'
    )
    if (
        source.count(token_filter) != 1
        or source.count(direct_anchor) != 1
        or source.count(episode_anchor) != 1
        or "same-origin-api-lien-j-l-v1" in source
    ):
        return parent_data, []
    helpers = (
        'function opaqueJeton(js){var m=/\\b(?:var|let|const)\\s+epsJeton\\s*=\\s*["\\\']'
        '([^"\\\']{1,200})["\\\']/i.exec(txt(js));return m?m[1]:""} '
        'async function resolveOpaque(player,origin,js){'
        'if(!/^lien:[a-zA-Z0-9_.:-]{1,200}$/i.test(txt(player)))return player;'
        'var j=opaqueJeton(js),id=txt(player).slice(5);'
        'if(!j||!/^[a-zA-Z0-9_.:-]{1,200}$/.test(j)||'
        '!/^[a-zA-Z0-9_.:-]{1,200}$/.test(id)||!/^https?:\\/\\//i.test(origin))return "";'
        'var raw=await text(origin+"/api/lien.php?j="+encodeURIComponent(j)+"&l="+encodeURIComponent(id),'
        '{headers:{Referer:origin+"/"}});if(!raw)return "";try{var obj=JSON.parse(raw),u=txt(obj&&obj.u);'
        'return /^https:\\/\\//i.test(u)?u:""}catch(_e){return ""}} '
        '/* NIAKVIO_SOURCE_RESOLVER_CONTRACT same-origin-api-lien-j-l-v1 */ '
    )
    patched = source.replace(token_filter, token_filter_v2, 1)
    patched = patched.replace(direct_anchor, helpers + direct_anchor, 1)
    patched = patched.replace(
        episode_anchor,
        'var player=groups[i][idx];if(!player)continue;'
        'if(/^lien:/i.test(txt(player))){player=await resolveOpaque(player,origin,body);'
        'if(!player)continue}var rows=await direct(player,origin+"/");',
        1,
    )
    if patched == source:
        return parent_data, []
    return patched.encode("utf-8"), [{
        "type": "patch_profile",
        "profile": "inline_token_resolver_contract",
        "phase": "runtime",
        "revision": 2,
        "scope": "generic_inline_opaque_token_resolver",
        "contract": contract,
    }]


def _apply_adaptive(
    parent_data: bytes,
    candidate: dict[str, Any],
    *,
    profile_name: str = "adaptive_runtime_recovery",
) -> tuple[bytes, list[dict[str, Any]]]:
    options = _adaptive_runtime_options(candidate, load_overrides())
    if options is None:
        return parent_data, []
    expected = str(options.get("new_strategy_id") or "").strip()
    if profile_name != "adaptive_runtime_recovery":
        if not _is_causal_strategy_profile(profile_name) or profile_name != expected:
            raise ValueError(
                f"causal profile does not match current Brain plan: requested={profile_name} expected={expected or 'none'}"
            )
    source_text = parent_data.decode("utf-8", errors="strict")
    options = inherited_compiled_player_frontier(source_text, options, candidate)
    resolver_contract = str(options.get("inline_token_resolver_contract") or "")
    resolver_records: list[dict[str, Any]] = []
    working_data = parent_data
    if resolver_contract:
        working_data, resolver_records = _apply_inline_token_resolver_contract(
            parent_data, resolver_contract
        )
        # The resolver profile itself remains a bounded resolver-only mutation.
        # Downstream media-extraction profiles, however, must preserve this
        # upstream capability and continue compiling their own runtime on top.
        if expected == "catalogue_inline_token_resolver_v2":
            return working_data, resolver_records
        source_text = working_data.decode("utf-8", errors="strict")
    native_source = _strip_generated_adaptive_wrapper(source_text)
    options = dict(options)
    inherited = options.get("inherited_compiled_frontier")
    attested_parent = isinstance(inherited, dict) and inherited.get("sourceMarkerVerified") is True
    layer_count = int(inherited.get("parentLayerCount") or 0) if attested_parent else 0
    if layer_count > 1:
        # A third runtime layer may be expensive or cause recursive hooks.
        # Let Brain choose a distinct program instead of silently no-oping.
        raise ValueError("adaptive_successor_layer_budget_exhausted")
    retain_parent = bool(
        attested_parent and layer_count == 1
        and str(options.get("new_strategy_id") or "").strip()
        and "/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" in source_text
    )
    if retain_parent:
        options["retain_verified_predecessor_runtime"] = True
    peers = list(options.get("endpoint_origins") or [])
    for peer in _source_endpoint_origins(native_source):
        if peer not in peers:
            peers.append(peer)
    options["endpoint_origins"] = peers[:32]
    script = SOURCE_PINNED_PATCH_SCRIPT_PATH or ROOT / "scripts" / "provider_patches" / "adaptive_runtime_recovery_v5.py"
    spec = importlib.util.spec_from_file_location("nuvio_adaptive_runtime_recovery", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    emitted = module.apply(native_source if retain_parent else source_text, options=options)
    if retain_parent:
        emitted = compose_verified_player_runtime(source_text, native_source, emitted)
    patched = emitted.encode("utf-8")
    if patched == parent_data:
        return parent_data, []
    adaptive_record = {
        "type": "patch_profile",
        "profile": profile_name,
        "strategy": expected or "adaptive_runtime_recovery",
        "engine": "adaptive_runtime_recovery",
        "phase": "runtime",
        "revision": 5,
        "retained_verified_predecessor_runtime": retain_parent,
        "runtime_layer_count": 2 if retain_parent else 1,
        "options": options,
    }
    return patched, [*resolver_records, adaptive_record]


def _apply_safe_structured_parse(parent_data: bytes) -> tuple[bytes, list[dict[str, Any]]]:
    source_text = parent_data.decode("utf-8", errors="strict")
    patched_text = _load_safe_structured_parse_module().apply(source_text)
    if not isinstance(patched_text, str):
        raise TypeError("safe_structured_parse_v1.apply() must return str")
    patched = patched_text.encode("utf-8")
    if patched == parent_data:
        return parent_data, []
    return patched, [{
        "type": "patch_profile",
        "profile": SAFE_STRUCTURED_PARSE_PROFILE,
        "phase": "runtime",
        "revision": 1,
        "scope": "global_structured_parse",
    }]


def _apply_html_class_token_exact(parent_data: bytes) -> tuple[bytes, list[dict[str, Any]]]:
    source_text = parent_data.decode("utf-8", errors="strict")
    patched_text = _load_html_class_token_module().apply(source_text)
    if not isinstance(patched_text, str):
        raise TypeError("html_class_token_exact_v1.apply() must return str")
    patched = patched_text.encode("utf-8")
    if patched == parent_data:
        return parent_data, []
    return patched, [{
        "type": "patch_profile",
        "profile": HTML_CLASS_TOKEN_PROFILE,
        "phase": "runtime",
        "revision": 1,
        "scope": "generic_html_class_token_contract",
    }]


def _materialize_repair(
    stage: Path,
    candidate: dict[str, Any],
    profile_name: str,
    round_number: int,
    parent_data: bytes,
    patched: bytes,
    records: list[dict[str, Any]],
    revision: int,
) -> tuple[dict[str, Any] | None, str | None]:
    if patched == parent_data or not records:
        return None, "structural_profile_made_no_change"

    digest = hashlib.sha256(patched).hexdigest()
    parent_digest = hashlib.sha256(parent_data).hexdigest()
    repair_dir = stage / "providers" / "runtime-repairs" / _base._safe_fragment(str(candidate.get("source") or "source"))
    repair_dir.mkdir(parents=True, exist_ok=True)
    target = repair_dir / (
        f"{_base._safe_fragment(str(candidate.get('canonical_id') or 'provider'))}--"
        f"r{round_number}--{_base._safe_fragment(profile_name)}--{digest[:16]}.js"
    )
    target.write_bytes(patched)
    try:
        _base._validate_artifact(target)
    except Exception as exc:
        target.unlink(missing_ok=True)
        return None, f"artifact_validation_failed:{type(exc).__name__}:{exc}"

    repaired = copy.deepcopy(candidate)
    parent_key = str(candidate.get("key"))
    repaired["key"] = f"{parent_key}::repair:r{round_number}:{profile_name}:{digest[:8]}"
    repaired["local_path"] = target.relative_to(stage).as_posix()
    repaired["sha256"] = digest
    repaired["bytes"] = len(patched)
    repaired["local_patches"] = list(candidate.get("local_patches") or []) + records
    runtime_profile = "" if profile_name == "adaptive_runtime_recovery" else profile_name
    repaired["runtime_repair"] = {
        "parent_key": parent_key,
        "parent_sha256": parent_digest,
        "round": round_number,
        "profile": runtime_profile,
        "strategy": profile_name,
        "revision": revision,
    }
    return repaired, None


def create_repair_candidate(stage: Path, candidate: dict[str, Any], profile_name: str, round_number: int) -> tuple[dict[str, Any] | None, str | None]:
    adaptive_profile = (
        profile_name == "adaptive_runtime_recovery"
        or _is_causal_strategy_profile(profile_name)
    )
    structural_profile = profile_name in {SAFE_STRUCTURED_PARSE_PROFILE, HTML_CLASS_TOKEN_PROFILE}
    if not adaptive_profile and not structural_profile:
        return _base.create_repair_candidate(stage, candidate, profile_name, round_number)
    source_path = (stage / str(candidate.get("local_path") or "")).resolve()
    providers_root = (stage / "providers").resolve()
    try:
        source_path.relative_to(providers_root)
    except ValueError:
        return None, "unsafe_parent_path"
    if not source_path.is_file():
        return None, "missing_parent_artifact"
    parent_data = source_path.read_bytes()
    try:
        if profile_name == SAFE_STRUCTURED_PARSE_PROFILE:
            patched, records = _apply_safe_structured_parse(parent_data)
            revision = 1
        elif profile_name == HTML_CLASS_TOKEN_PROFILE:
            patched, records = _apply_html_class_token_exact(parent_data)
            revision = 1
        else:
            patched, records = _apply_adaptive(
                parent_data,
                candidate,
                profile_name=profile_name,
            )
            revision = 5
    except Exception as exc:
        return None, f"patch_exception:{type(exc).__name__}:{exc}"
    return _materialize_repair(
        stage,
        candidate,
        profile_name,
        round_number,
        parent_data,
        patched,
        records,
        revision,
    )

#!/usr/bin/env python3
"""Inspect targeted materialized bundles for structured repair-plan projection.

Diagnostic only. This does not alter provider DATA or publication state.
Besides plan projection, print bounded control-flow excerpts from the exact bundle
that the targeted Nuvio probe executes. This prevents reasoning from an abstract
ProviderBase source when a materializer/wrapper has changed call ownership.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from current_provider_scope import projection_active_provider_rows

ROOT = Path(__file__).resolve().parents[1]
OVERRIDES = ROOT / "provider-overrides.json"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def active_bundle_rows(root: Path = ROOT) -> dict[str, dict]:
    """Select the same audited Global+France executable union as the sweep.

    France-only paths are normalized to providers/ by current_provider_scope.
    Missing/escaped/discrepant assets still fail at that shared authority gate.
    """
    return {
        cid(row.get("id")): row
        for row in projection_active_provider_rows(root)
        if isinstance(row, dict) and cid(row.get("id"))
    }


def compact(value: str, limit: int = 900) -> str:
    row = re.sub(r"\s+", " ", value).strip()
    return row[:limit] + ("…" if len(row) > limit else "")


def function_excerpt(text: str, name: str, limit: int = 1400) -> str:
    match = re.search(rf"(?:async\s+)?function\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", text)
    if not match:
        return "<missing>"
    start = match.start()
    brace = text.find("{", match.start(), match.end())
    depth = 0
    quote = ""
    escaped = False
    end = min(len(text), start + 18000)
    for index in range(brace, end):
        ch = text[index]
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = ""
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return compact(text[start:index + 1], limit)
    return compact(text[start:start + limit], limit)


def marker_pos(text: str, needle: str) -> int:
    return text.find(needle)


def terminal_excerpt(text: str) -> str:
    candidates = []
    for pattern in (
        r"getStreams\s*:\s*[^,}\n]+",
        r"getStreams\s*=\s*[^;\n]+",
        r"exports\.[A-Za-z0-9_]*getStreams[^;\n]*",
        r"return\s+await\s+_spv4GetStreams\([^;]+;",
        r"return\s+_spv4GetStreams\([^;]+;",
    ):
        for match in re.finditer(pattern, text):
            candidates.append((match.start(), match.group(0)))
    if not candidates:
        return "<no-terminal-pattern>"
    candidates.sort()
    return " || ".join(compact(value, 350) for _, value in candidates[-3:])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", action="append", required=True)
    args = parser.parse_args()

    rows = active_bundle_rows()
    overrides = load(OVERRIDES)
    patches = overrides.get("provider_patches") if isinstance(overrides.get("provider_patches"), dict) else {}
    failed: list[str] = []

    for raw in args.provider:
        provider = cid(raw)
        row = rows.get(provider) or {}
        patch = patches.get(provider) if isinstance(patches.get(provider), dict) else {}
        filename = str(row.get("filename") or "")
        path = ROOT / filename
        if not filename or not path.exists():
            failed.append(provider + ":bundle-missing")
            continue
        text = path.read_text(encoding="utf-8")

        plans = patch.get("search_request_plan") if isinstance(patch.get("search_request_plan"), list) else []
        expected_bases = [str(plan.get("base") or "").strip() for plan in plans if isinstance(plan, dict) and str(plan.get("base") or "").strip()]
        marker = '"searchRequestPlan"' in text
        projected_bases = [base for base in expected_bases if base in text]
        print(
            "FIELD_PROVIDER_FAST_BUNDLE_PLAN "
            f"provider={provider} file={filename} expected_search_plan={len(plans)} "
            f"marker={str(marker).lower()} projected_bases={len(projected_bases)}/{len(expected_bases)} "
            f"bases={','.join(expected_bases)}",
            flush=True,
        )

        value_plans = patch.get("provider_value_plan") if isinstance(patch.get("provider_value_plan"), list) else []
        value_bases: list[str] = []
        value_routes: list[str] = []
        for plan in value_plans:
            if not isinstance(plan, dict):
                continue
            base = str(plan.get("searchBase") or "").strip()
            route = str(plan.get("searchRoute") or "").strip()
            if base:
                value_bases.append(base)
            if route:
                value_routes.append(route)
            for step in plan.get("steps") or []:
                if not isinstance(step, dict):
                    continue
                step_base = str(step.get("base") or "").strip()
                step_route = str(step.get("route") or "").strip()
                if step_base:
                    value_bases.append(step_base)
                if step_route:
                    value_routes.append(step_route)
        value_marker = '"providerValuePlan"' in text
        projected_value_bases = [base for base in value_bases if base in text]
        projected_value_routes = [route for route in value_routes if route in text]
        print(
            "FIELD_PROVIDER_FAST_VALUE_PLAN "
            f"provider={provider} expected_value_plan={len(value_plans)} marker={str(value_marker).lower()} "
            f"projected_bases={len(projected_value_bases)}/{len(value_bases)} "
            f"projected_routes={len(projected_value_routes)}/{len(value_routes)} "
            f"bases={','.join(value_bases)} routes={','.join(value_routes)}",
            flush=True,
        )

        positions = {
            "v16": marker_pos(text, "NIAKVIO_PROVIDER_EXECUTION_AUTHORITY_V16"),
            "value": marker_pos(text, "_resolveProviderValuePlan(providerValueMeta"),
            "recipe": marker_pos(text, "_resolveApiRecipe(proofMeta"),
            "search": marker_pos(text, "_resolveSearchRequestPlan(proofMeta"),
            "family": marker_pos(text, 'if (family === "stremio-json")'),
            "generic": marker_pos(text, "await getStreams(tmdbId"),
        }
        player_markers = {
            "v18_6": text.count("NIAKVIO_PROVIDER_PACKED_PLAYER_V18_6"),
            "v18_7": text.count("NIAKVIO_PROVIDER_PLAYER_ROUTE_VARIANT_V18_7"),
            "v18_8": text.count("NIAKVIO_PROVIDER_PLAYER_FORM_HANDOFF_V18_8"),
            "variant_call": text.count("_spv187PlayerRouteVariants(responseUrl)"),
            "form_call": text.count("_spv188PlayerForm(playerText, responseUrl)"),
        }
        print(
            "FIELD_PROVIDER_FAST_CONTROL_ORDER "
            f"provider={provider} " + " ".join(f"{key}={value}" for key, value in positions.items()),
            flush=True,
        )
        print(
            "FIELD_PROVIDER_FAST_PLAYER_WIRING "
            f"provider={provider} " + " ".join(f"{key}={value}" for key, value in player_markers.items()),
            flush=True,
        )
        print(f"FIELD_PROVIDER_FAST_TERMINAL provider={provider} code={terminal_excerpt(text)}", flush=True)
        for name in (
            "getStreams", "_spv4GetStreams", "_resolveProviderValuePlan",
            "_resolveSearchRequestPlan", "_resolveApiRecipe", "_substituteDomain",
            "_spv187PlayerRouteVariants", "_spv188PlayerForm", "_crawlDirectMedia",
        ):
            print(
                f"FIELD_PROVIDER_FAST_FUNCTION provider={provider} name={name} code={function_excerpt(text, name, 2600 if name == '_crawlDirectMedia' else 1600)}",
                flush=True,
            )

        if plans and (not marker or len(projected_bases) != len(expected_bases)):
            failed.append(provider + ":search-plan-not-projected")
        if value_plans and (
            not value_marker
            or len(projected_value_bases) != len(value_bases)
            or len(projected_value_routes) != len(value_routes)
        ):
            failed.append(provider + ":provider-value-plan-not-projected")
        if positions["v16"] >= 0:
            ordered = [value for value in (positions["value"], positions["recipe"], positions["search"], positions["family"]) if value >= 0]
            if ordered != sorted(ordered):
                failed.append(provider + ":v16-authority-order-invalid")
        # V18.6+ player capabilities are expected in every freshly materialized
        # workbench bundle once the V17 chain has run. Fail closed on projection drift.
        if any(player_markers[key] != 1 for key in ("v18_6", "v18_7", "v18_8")):
            failed.append(provider + ":player-capability-marker-projection-invalid")
        if player_markers["variant_call"] != 1 or player_markers["form_call"] != 1:
            failed.append(provider + ":player-capability-call-projection-invalid")

    if failed:
        raise SystemExit("materialized structured-plan/control-flow projection failed: " + ",".join(failed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

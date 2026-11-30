#!/usr/bin/env python3
"""Materialize a bounded Brain architecture proposal during explicit FORCE.

The model may only edit allowlisted Brain/Core/Lab architecture surfaces.
Provider bundles, manifests, ProviderBase and publication files are forbidden.
Every edit is exact find/replace or a new isolated Brain layer/test file.
"""
from __future__ import annotations

import argparse
import ast
import copy
import hashlib
import json
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from brain_force_runtime_branch_body import branch_body_edit
from brain_force_strategy_program import compile_recovery_program

FORBIDDEN_PREFIXES = (
    "providers/", "provider-disabled/", "provider-bases/", "vf/",
)
FORBIDDEN_EXACT = {"manifest.json", "PROVENANCE.json", "provider-overrides.json"}
CREATE_PREFIXES = ("scripts/brain_layers/", "tests/brain_")
MAX_EDITS = 3
MAX_FIND = 600
MAX_REPLACE = 5000
MAX_CREATE = 12000
MAX_SOURCE_SNIPPET = 4200
MAX_TOTAL_SOURCE_CONTEXT = 10500
MAX_MODEL_TOKENS = 512
MODEL_TIMEOUT_SECONDS = 180
RETRY_MODEL_TOKENS = 640
RETRY_MODEL_TIMEOUT_SECONDS = 240
VALIDATION_RETRY_MODEL_TOKENS = 512
VALIDATION_RETRY_TIMEOUT_SECONDS = 180
VALIDATION_FORMAT_RETRY_MODEL_TOKENS = 768
VALIDATION_FORMAT_RETRY_TIMEOUT_SECONDS = 240
RETRY_SOURCE_CONTEXT = 3600
MINIMAL_SOURCE_CONTEXT = 1800
NEW_PROFILE_SOURCE_CONTEXT_PER_SURFACE = 2600
NEW_PROFILE_MODEL_TOKENS = 1024
NEW_PROFILE_MODEL_TIMEOUT_SECONDS = 240
NEW_PROFILE_RETRY_MODEL_TOKENS = 1280
NEW_PROFILE_RETRY_TIMEOUT_SECONDS = 300
# A new protocol needs a pure parser, runtime wiring AND a multi-episode test.
# Generic 512-token retries cannot represent this three-edit source transaction.
SOURCE_FAMILY_MODEL_TOKENS = 2048
SOURCE_FAMILY_MODEL_TIMEOUT_SECONDS = 480
SOURCE_FAMILY_RETRY_MODEL_TOKENS = 2560
SOURCE_FAMILY_RETRY_TIMEOUT_SECONDS = 600
SOURCE_FAMILY_CORRECTION_MODEL_TOKENS = 2048
SOURCE_FAMILY_CORRECTION_TIMEOUT_SECONDS = 480
SOURCE_FAMILY_CORRECTION_RETRY_MODEL_TOKENS = 2560
SOURCE_FAMILY_CORRECTION_RETRY_TIMEOUT_SECONDS = 600
EDIT_VALIDATION_CORRECTION_ROUNDS = 2
MATERIALIZED_CORRECTION_ROUNDS = 3
MAX_MATERIALIZED_FAILURE_CONTEXT = 3200
# The model may extend the Brain diagnostic body, never rewrite its signature.
SOURCE_FAMILY_RUNTIME_ANCHOR = '        source_text = source_bytes.decode("utf-8")'
SOURCE_MATRIX_CONTRACT = "reader-matrix-v2"
SOURCE_RESOLVER_COMPILER_CONTRACT = "opaque-token-resolver-v1"
SOURCE_RESOLVER_RUNTIME_CONTRACT = "same-origin-api-lien-j-l-v1"
EXISTING_PRIMITIVE_COMPILER_CONTRACT = "bounded-player-path-intent-v1"
EXISTING_PRIMITIVE_RUNTIME_PATH = "scripts/adaptive_runtime/runtime_recovery_generator.py"
EXISTING_PRIMITIVE_TEST_PATH = "tests/brain_player_response_continuation_test.py"
EXISTING_PRIMITIVE_RUNTIME_FIND = '''function bootstrapMediaIntent(url,body){try{var parsed=new URL(url),path=(parsed.pathname+parsed.search).toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path))return false;if(/(?:api|ajax|source|stream|player|video|link|server|load|resolve|episode|file|media|manifest|playlist)/i.test(path))return true;'''
EXISTING_PRIMITIVE_RUNTIME_REPLACE = '''function bootstrapPlayerPathIntent(path){return /(?:^|[\\/._-])(?:watch|embed|play)(?:[\\/?#._-]|$)/i.test(s(path))}
function bootstrapMediaIntent(url,body){try{var parsed=new URL(url),path=(parsed.pathname+parsed.search).toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path))return false;if(/(?:api|ajax|source|stream|player|video|link|server|load|resolve|episode|file|media|manifest|playlist)/i.test(path)||bootstrapPlayerPathIntent(path))return true;'''
EXISTING_PRIMITIVE_TEST_FIND = '''player_path_calls = [row for row in new["calls"] if row["url"] in {
    "https://player.example/watch/bootstrap", "https://player.example/embed/bootstrap",
}]
assert not player_path_calls, new'''
EXISTING_PRIMITIVE_TEST_REPLACE = '''player_path_calls = [row for row in new["calls"] if row["url"] in {
    "https://player.example/watch/bootstrap", "https://player.example/embed/bootstrap",
}]
assert {row["url"] for row in player_path_calls} == {
    "https://player.example/watch/bootstrap", "https://player.example/embed/bootstrap",
}, new
assert all(
    row["method"] == "GET" and row["redirect"] == "manual"
    for row in player_path_calls
), new'''
EXISTING_PRIMITIVE_COUNTER_FIND = 'assert new["causal"].get("continuation_external_intent_player_path_rejected", 0) >= 2, new'
EXISTING_PRIMITIVE_COUNTER_REPLACE = 'assert new["causal"].get("continuation_external_intent_player_path_rejected", 0) == 0, new'
SOURCE_MATRIX_RUNTIME_PATH = "scripts/brain_oracles/catalogue_inline_episode_source.py"
SOURCE_MATRIX_RUNTIME_ANCHOR = (
    '    return {\n'
    '        "schemaVersion": 1,\n'
    '        "source": "read-only-catalogue-episode-shape-oracle",'
)


def _uses_source_matrix_compiler(value: dict[str, Any]) -> bool:
    blueprint = value.get("blueprint", value) if isinstance(value, dict) else {}
    return isinstance(blueprint, dict) and blueprint.get("sourceCompilerContract") == SOURCE_MATRIX_CONTRACT


def _uses_source_resolver_compiler(value: dict[str, Any]) -> bool:
    blueprint = value.get("blueprint", value) if isinstance(value, dict) else {}
    return (
        isinstance(blueprint, dict)
        and blueprint.get("sourceCompilerContract") == SOURCE_RESOLVER_COMPILER_CONTRACT
    )


def _source_family_anchor(payload: dict[str, Any]) -> str:
    return SOURCE_MATRIX_RUNTIME_ANCHOR if _uses_source_matrix_compiler(payload) else SOURCE_FAMILY_RUNTIME_ANCHOR


class MaterializedValidationError(ValueError):
    def __init__(
        self,
        message: str,
        candidate_sources: dict[str, str],
        baseline_sources: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.candidate_sources = candidate_sources
        self.baseline_sources = baseline_sources or {}


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected object")
    return value


def allowed_patterns(config: dict[str, Any]) -> list[str]:
    force = config.get("forceArchitecture") if isinstance(config.get("forceArchitecture"), dict) else {}
    generated = force.get("generatedEditAllowlist") if isinstance(force.get("generatedEditAllowlist"), list) else []
    values = generated or config.get("structuralProposalSurfaces") or []
    return [str(x) for x in values if str(x)]


def path_allowed(path: str, patterns: list[str]) -> bool:
    if not path or path.startswith("/") or ".." in Path(path).parts:
        return False
    if path in FORBIDDEN_EXACT or any(path.startswith(prefix) for prefix in FORBIDDEN_PREFIXES):
        return False
    for pattern in patterns:
        if pattern.endswith("*") and path.startswith(pattern[:-1]):
            return True
        if path == pattern:
            return True
    return any(path.startswith(prefix) for prefix in CREATE_PREFIXES)



def _strategy_block_find_offset(
    snippet: str,
    find: str,
    payload: dict[str, Any],
) -> int | None:
    """Bind a repeated find to the exact prior-strategy implementation block."""
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    strategy_values = [
        str(blueprint.get("evolvesFromStrategyId") or "").strip(),
        str(blueprint.get("strategyId") or "").strip(),
    ]
    for value in strategy_values:
        if not value:
            continue
        patterns = (
            rf'(?m)^(?P<indent>[ \t]*)(?:if|elif)\s+new_strategy_id\s*==\s*"{re.escape(value)}"\s*:\s*$',
            rf"(?m)^(?P<indent>[ \t]*)(?:if|elif)\s+new_strategy_id\s*==\s*'{re.escape(value)}'\s*:\s*$",
        )
        for pattern in patterns:
            for match in re.finditer(pattern, snippet):
                indent = match.group("indent")
                boundary = re.search(
                    rf"(?m)^{re.escape(indent)}(?:elif\s+new_strategy_id\b|else\s*:)",
                    snippet[match.end():],
                )
                block_end = match.end() + boundary.start() if boundary else len(snippet)
                block = snippet[match.start():block_end]
                local_positions: list[int] = []
                cursor = 0
                while True:
                    pos = block.find(find, cursor)
                    if pos < 0:
                        break
                    local_positions.append(pos)
                    cursor = pos + max(1, len(find))
                if len(local_positions) == 1:
                    return match.start() + local_positions[0]
    return None


def _focused_find_offset(
    snippet: str,
    find: str,
    payload: dict[str, Any],
) -> int | None:
    """Select one repeated find occurrence from the blueprint's strategy anchor."""
    positions: list[int] = []
    start = 0
    while True:
        pos = snippet.find(find, start)
        if pos < 0:
            break
        positions.append(pos)
        start = pos + max(1, len(find))
    if len(positions) == 1:
        return positions[0]
    if not positions:
        return None

    block_offset = _strategy_block_find_offset(snippet, find, payload)
    if block_offset is not None:
        return block_offset

    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    anchor_values = [
        str(blueprint.get("evolvesFromStrategyId") or "").strip(),
        str(blueprint.get("strategyId") or "").strip(),
    ]
    anchors: list[int] = []
    lowered = snippet.casefold()
    for value in anchor_values:
        if not value:
            continue
        needle = value.casefold()
        cursor = 0
        while True:
            pos = lowered.find(needle, cursor)
            if pos < 0:
                break
            anchors.append(pos)
            cursor = pos + max(1, len(needle))
    if not anchors:
        return None

    ranked = sorted(
        (
            min(abs((pos + len(find) // 2) - anchor) for anchor in anchors),
            pos,
        )
        for pos in positions
    )
    if len(ranked) > 1 and ranked[0][0] == ranked[1][0]:
        return None
    return ranked[0][1]


def _resolve_non_unique_replace_edits(
    edits: list[dict[str, Any]],
    payload: dict[str, Any],
    patterns: list[str],
    *,
    root: Path = ROOT,
) -> list[dict[str, Any]]:
    """Bind a repeated model find to the exact focused source occurrence.

    Architecture FORCE already chooses and sends a bounded exact source snippet
    to the model. If the model returns a replace whose find is repeated in the
    full file but occurs exactly once inside that exact snippet, Brain can
    deterministically widen the anchor with unchanged neighboring bytes until
    it is unique. The replacement receives the same unchanged prefix/suffix, so
    only the model's intended inner edit changes behavior. Any uncertainty
    remains fail-closed and is left for normal validation/correction.
    """
    focused_sources: dict[str, list[str]] = {}
    for source_key in (
        "sources",
        "materializedBaselineSources",
        "materializedFailureSources",
    ):
        values = payload.get(source_key)
        if not isinstance(values, dict):
            continue
        for path, snippet in values.items():
            text = str(snippet or "")
            if text:
                focused_sources.setdefault(str(path), []).append(text)
    if not focused_sources:
        return [dict(edit) for edit in edits]

    resolved: list[dict[str, Any]] = []
    for raw_edit in edits:
        edit = dict(raw_edit)
        if str(edit.get("operation") or "") != "replace":
            resolved.append(edit)
            continue
        path = str(edit.get("path") or "")
        find = str(edit.get("find") or "")
        replace = str(edit.get("replace") or "")
        target = root / path
        if (
            not path_allowed(path, patterns)
            or not target.is_file()
            or not find
            or len(find) > MAX_FIND
            or len(replace) > MAX_REPLACE
        ):
            resolved.append(edit)
            continue

        source = target.read_text(encoding="utf-8")
        occurrence_count = source.count(find)
        if occurrence_count <= 1:
            resolved.append(edit)
            continue

        absolute_start: int | None = None
        for candidate_snippet in focused_sources.get(path, []):
            if not candidate_snippet or source.count(candidate_snippet) != 1:
                continue
            candidate_offset = _focused_find_offset(candidate_snippet, find, payload)
            if candidate_offset is None:
                continue
            absolute_start = source.index(candidate_snippet) + candidate_offset
            break

        # A compact corrective payload may truncate the exact source window.
        # Re-run the same blueprint-aware resolver against the complete current
        # file. Runtime branches bind to the exact parent strategy block first;
        # registry/planner surfaces bind only when one repeated occurrence is
        # uniquely nearest to the blueprint strategy id. Ties remain fail-closed.
        if absolute_start is None:
            absolute_start = _focused_find_offset(source, find, payload)

        if absolute_start is None:
            blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
            preview = json.dumps(find[:160], ensure_ascii=True)
            print(
                "FIELD_BRAIN_ARCH_FORCE_ANCHOR_UNRESOLVED "
                f"path={path} repeated={occurrence_count} "
                f"strategy={str(blueprint.get('strategyId') or '')} "
                f"evolves_from={str(blueprint.get('evolvesFromStrategyId') or '')} "
                f"find_chars={len(find)} find_preview={preview}",
                flush=True,
            )
            resolved.append(edit)
            continue

        if source[absolute_start:absolute_start + len(find)] != find:
            resolved.append(edit)
            continue

        available_extra = min(
            MAX_FIND - len(find),
            MAX_REPLACE - len(replace),
        )
        if available_extra <= 0:
            resolved.append(edit)
            continue

        unique_find = ""
        unique_replace = ""
        widths = list(range(16, available_extra + 1, 16))
        if not widths or widths[-1] != available_extra:
            widths.append(available_extra)
        for width in widths:
            left_budget = width // 2
            right_budget = width - left_budget
            left = min(left_budget, absolute_start)
            right = min(
                right_budget,
                len(source) - (absolute_start + len(find)),
            )
            missing = width - left - right
            if missing > 0:
                add_left = min(missing, absolute_start - left)
                left += add_left
                missing -= add_left
            if missing > 0:
                right += min(
                    missing,
                    len(source) - (absolute_start + len(find)) - right,
                )

            prefix = source[absolute_start - left:absolute_start]
            suffix = source[
                absolute_start + len(find):
                absolute_start + len(find) + right
            ]
            candidate_find = prefix + find + suffix
            candidate_replace = prefix + replace + suffix
            if (
                len(candidate_find) <= MAX_FIND
                and len(candidate_replace) <= MAX_REPLACE
                and source.count(candidate_find) == 1
            ):
                unique_find = candidate_find
                unique_replace = candidate_replace
                break

        if unique_find:
            edit["find"] = unique_find
            edit["replace"] = unique_replace
            print(
                "FIELD_BRAIN_ARCH_FORCE_ANCHOR_RESOLVED "
                f"path={path} repeated={occurrence_count} "
                f"find_chars={len(find)} anchored_chars={len(unique_find)}",
                flush=True,
            )
        resolved.append(edit)
    return resolved


def _bounded_unique_replace_from_sources(before: str, after: str) -> tuple[str, str] | None:
    """Collapse a full-file correction into one bounded unique baseline replace.

    Corrective Qwen turns may describe bytes from the rejected materialized
    candidate instead of the restored checkout.  Once the desired full source
    is known, reduce baseline -> desired back to the exact bounded replace
    contract used by FORCE.  Uncertainty or an oversized diff remains
    fail-closed.
    """
    if before == after:
        return None

    prefix = 0
    prefix_max = min(len(before), len(after))
    while prefix < prefix_max and before[prefix] == after[prefix]:
        prefix += 1

    suffix = 0
    suffix_max = min(len(before) - prefix, len(after) - prefix)
    while (
        suffix < suffix_max
        and before[len(before) - 1 - suffix] == after[len(after) - 1 - suffix]
    ):
        suffix += 1

    before_end = len(before) - suffix if suffix else len(before)
    after_end = len(after) - suffix if suffix else len(after)
    find_core = before[prefix:before_end]
    replace_core = after[prefix:after_end]

    # Exact find/replace cannot express a pure insertion. Bind one unchanged
    # neighboring byte into both sides so the operation remains reversible.
    if not find_core:
        if prefix > 0:
            prefix -= 1
            find_core = before[prefix:before_end]
            replace_core = after[prefix:after_end]
        elif before_end < len(before):
            before_end += 1
            after_end += 1
            find_core = before[prefix:before_end]
            replace_core = after[prefix:after_end]
        else:
            return None

    if len(find_core) > MAX_FIND or len(replace_core) > MAX_REPLACE:
        return None

    available_extra = min(
        MAX_FIND - len(find_core),
        MAX_REPLACE - len(replace_core),
    )
    widths = [0]
    if available_extra > 0:
        widths.extend(range(16, available_extra + 1, 16))
        if widths[-1] != available_extra:
            widths.append(available_extra)

    for width in widths:
        left_budget = width // 2
        right_budget = width - left_budget
        left = min(left_budget, prefix)
        right = min(right_budget, len(before) - before_end)
        missing = width - left - right
        if missing > 0:
            add_left = min(missing, prefix - left)
            left += add_left
            missing -= add_left
        if missing > 0:
            right += min(missing, len(before) - before_end - right)

        stable_prefix = before[prefix - left:prefix]
        stable_suffix = before[before_end:before_end + right]
        candidate_find = stable_prefix + find_core + stable_suffix
        candidate_replace = stable_prefix + replace_core + stable_suffix
        if (
            candidate_find
            and len(candidate_find) <= MAX_FIND
            and len(candidate_replace) <= MAX_REPLACE
            and before.count(candidate_find) == 1
        ):
            return candidate_find, candidate_replace
    return None


def _rebase_candidate_relative_replace_edits(
    corrected_edits: list[dict[str, Any]],
    rejected_edits: list[dict[str, Any]],
    patterns: list[str],
    *,
    root: Path = ROOT,
) -> list[dict[str, Any]]:
    """Project candidate-relative correction edits back onto restored bytes.

    Materialized validation is transactional: after a candidate fails, the
    checkout is restored before Qwen receives the failure. Qwen can correctly
    say "replace this byte from the rejected candidate", but that find string
    then occurs zero times in the restored baseline. Reconstruct the rejected
    candidate in memory, apply the correction there, and collapse the resulting
    desired source back into one exact unique baseline replace. Provider paths
    and ambiguous transformations remain untouched so normal validation fails
    closed.
    """
    corrected = [dict(edit) for edit in corrected_edits]
    candidate_paths: set[str] = set()
    for edit in corrected:
        if str(edit.get("operation") or "") != "replace":
            continue
        path = str(edit.get("path") or "")
        find = str(edit.get("find") or "")
        target = root / path
        if (
            path_allowed(path, patterns)
            and target.is_file()
            and find
            and target.read_text(encoding="utf-8").count(find) != 1
        ):
            candidate_paths.add(path)

    rebased: dict[str, dict[str, Any]] = {}
    for path in sorted(candidate_paths):
        target = root / path
        baseline = target.read_text(encoding="utf-8")
        rejected_for_path = [
            edit for edit in rejected_edits
            if str(edit.get("path") or "") == path
        ]
        corrected_for_path = [
            edit for edit in corrected
            if str(edit.get("path") or "") == path
        ]
        if (
            not rejected_for_path
            or not corrected_for_path
            or any(str(edit.get("operation") or "") != "replace" for edit in rejected_for_path)
            or any(str(edit.get("operation") or "") != "replace" for edit in corrected_for_path)
        ):
            continue

        candidate = baseline
        reconstructable = True
        for edit in rejected_for_path:
            find = str(edit.get("find") or "")
            replace = str(edit.get("replace") or "")
            if not find or candidate.count(find) != 1:
                reconstructable = False
                break
            candidate = candidate.replace(find, replace, 1)
        if not reconstructable:
            continue

        desired = candidate
        for edit in corrected_for_path:
            find = str(edit.get("find") or "")
            replace = str(edit.get("replace") or "")
            if not find or desired.count(find) != 1:
                reconstructable = False
                break
            desired = desired.replace(find, replace, 1)
        if not reconstructable:
            continue

        bounded = _bounded_unique_replace_from_sources(baseline, desired)
        if not bounded:
            continue
        find, replace = bounded
        rebased[path] = {
            "operation": "replace",
            "path": path,
            "find": find,
            "replace": replace,
        }
        print(
            "FIELD_BRAIN_ARCH_FORCE_CORRECTION_REBASED "
            f"path={path} rejected_edits={len(rejected_for_path)} "
            f"corrected_edits={len(corrected_for_path)} "
            f"find_chars={len(find)} replace_chars={len(replace)}",
            flush=True,
        )

    if not rebased:
        return corrected

    out: list[dict[str, Any]] = []
    emitted: set[str] = set()
    for edit in corrected:
        path = str(edit.get("path") or "")
        if path in rebased:
            if path not in emitted:
                out.append(rebased[path])
                emitted.add(path)
            continue
        out.append(edit)
    return out


def validate_edits(edits: list[dict[str, Any]], patterns: list[str], root: Path = ROOT) -> None:
    if not edits or len(edits) > MAX_EDITS:
        raise ValueError("architecture FORCE requires 1..3 bounded edits")
    code_edits = 0
    for edit in edits:
        op = str(edit.get("operation") or "")
        path = str(edit.get("path") or "")
        if not path_allowed(path, patterns):
            raise ValueError(f"architecture FORCE path outside allowlist: {path}")
        if not path.startswith("tests/"):
            code_edits += 1
        target = root / path
        if op == "replace":
            find = str(edit.get("find") or "")
            replace = str(edit.get("replace") or "")
            if not target.is_file():
                raise ValueError(f"replace target missing: {path}")
            if not find or len(find) > MAX_FIND or len(replace) > MAX_REPLACE:
                raise ValueError("invalid bounded replace")
            source = target.read_text(encoding="utf-8")
            if source.count(find) != 1:
                raise ValueError(f"replace find must occur exactly once: {path}")
            if find == replace:
                raise ValueError("architecture FORCE no-op")
        elif op == "create":
            body = str(edit.get("content") or "")
            if target.exists():
                raise ValueError(f"create target already exists: {path}")
            if not any(path.startswith(prefix) for prefix in CREATE_PREFIXES):
                raise ValueError("new files restricted to Brain layers/tests")
            if not body or len(body) > MAX_CREATE:
                raise ValueError("invalid bounded create")
        else:
            raise ValueError(f"unsupported architecture FORCE operation: {op}")
    if code_edits <= 0:
        raise ValueError("architecture FORCE must include an executable non-test change")


def _register_generated_runtime_profile(root: Path, strategy_id: str, parent_id: str) -> None:
    """Wire the adaptive runtime's fourth execution gate on the generated bytes."""
    target = root / "scripts/adaptive_runtime/runtime_repair.py"
    source = target.read_text(encoding="utf-8")
    begin = source.find("POST_EXHAUSTION_STRATEGY_PROFILES = {")
    end = source.find("\n}", begin)
    if begin < 0 or end < 0:
        raise ValueError("architecture FORCE adaptive runtime profile registry missing")
    registry = source[begin:end + 1]
    parent_line = f'    "{parent_id}",\n'
    child_line = f'    "{strategy_id}",\n'
    # Identifiers also occur in legitimate runtime priorities / diagnostics.
    # Never require the literal line to be unique across the entire module:
    # the authority for selectable profiles is this one registry only.
    if registry.count(parent_line) != 1:
        raise ValueError("architecture FORCE adaptive runtime parent registry anchor ambiguous")
    child_count = registry.count(child_line)
    if child_count == 1:
        return
    if child_count != 0:
        raise ValueError("architecture FORCE adaptive runtime child registry anchor ambiguous")
    updated_registry = registry.replace(parent_line, parent_line + child_line, 1)
    target.write_text(source[:begin] + updated_registry + source[end + 1:], encoding="utf-8")


def apply_edits(
    edits: list[dict[str, Any]],
    root: Path = ROOT,
    *,
    blueprint: dict[str, Any] | None = None,
) -> list[str]:
    changed: list[str] = []
    for edit in edits:
        path = str(edit["path"])
        target = root / path
        if edit["operation"] == "replace":
            source = target.read_text(encoding="utf-8")
            target.write_text(source.replace(str(edit["find"]), str(edit.get("replace") or ""), 1), encoding="utf-8")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(edit["content"]), encoding="utf-8")
        changed.append(path)
    blueprint = blueprint if isinstance(blueprint, dict) else {}
    if (
        blueprint.get("requiresNewExecutableRepairProfile") is True
        and "scripts/adaptive_runtime/runtime_repair.py" in changed
    ):
        _register_generated_runtime_profile(
            root,
            str(blueprint.get("strategyId") or "").strip(),
            str(blueprint.get("evolvesFromStrategyId") or "").strip(),
        )
    return changed


def validate_changed_syntax(changed: list[str], root: Path = ROOT) -> None:
    """Fail closed when a generated architecture edit cannot even parse/compile."""
    for path in changed:
        target = root / path
        suffix = target.suffix.casefold()
        if suffix == ".py":
            try:
                ast.parse(target.read_text(encoding="utf-8"), filename=path)
            except (SyntaxError, UnicodeError) as exc:
                detail = getattr(exc, "msg", None) or str(exc)
                line = getattr(exc, "lineno", None)
                where = f" line {line}" if line else ""
                raise ValueError(
                    f"materialized syntax validation failed: {path}{where}: {detail}"
                ) from exc
        elif suffix == ".json":
            try:
                json.loads(target.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeError) as exc:
                raise ValueError(
                    f"materialized JSON validation failed: {path}: {exc}"
                ) from exc
        elif suffix in {".js", ".mjs", ".cjs"}:
            result = subprocess.run(
                ["node", "--check", str(target)],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if result.returncode != 0:
                detail = (result.stderr or result.stdout or "node --check failed").strip()
                raise ValueError(
                    f"materialized JavaScript validation failed: {path}: {detail[:800]}"
                )


NEW_REPAIR_PROFILE_SURFACES = (
    "scripts/brain_repair_runtime.py",
    "engine_v2/scripts/plan-repairs.mjs",
    "scripts/adaptive_runtime/runtime_repair.py",
)

PLANNER_FAILURE_BY_REPAIR_SCOPE = {
    "route-to-terminal": "route_proven_gap",
    "search": "search_gap",
    "content-identity": "content_identity_gap",
    "terminal-extraction": "chain_terminal_gap",
    "candidate-replay": "candidate_replay_gap",
    "transport": "provider_transport_gap",
    "variant-coverage": "variant_coverage_gap",
    "media-extraction": "media_extraction_gap",
}


def _numeric_erased_strategy_body(statements: list[ast.stmt]) -> str:
    """Fingerprint *behavior*, not numeric search quotas or raw source text."""

    class StripNumericBudgets(ast.NodeTransformer):
        def visit_Constant(self, node: ast.Constant) -> ast.AST:
            if type(node.value) in (int, float):
                return ast.copy_location(ast.Constant(value=0), node)
            return node

        def visit_Call(self, node: ast.Call) -> ast.AST:
            node = self.generic_visit(node)
            # The order of an identical source pool can change traversal
            # priority, but it is not a new causal Repair mechanism. Only
            # canonicalize simple source-name arguments of these two known
            # combinators; keep all other expressions and control flow intact.
            if (
                isinstance(node.func, ast.Name)
                and node.func.id in {"_unique_routes", "_unique_request_recipes"}
                and len(node.args) > 1
                and all(isinstance(arg, ast.Name) for arg in node.args)
            ):
                node.args.sort(key=lambda arg: arg.id)
            return node

        def visit_Assign(self, node: ast.Assign) -> ast.AST:
            node = self.generic_visit(node)
            if (
                len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "second_order_role_preferences"
                and isinstance(node.value, (ast.List, ast.Tuple))
                and all(
                    isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    for elt in node.value.elts
                )
            ):
                # Reordering identical roles is prioritization, not evidence
                # of a newly synthesized search/terminal transition algorithm.
                node.value.elts.sort(key=lambda elt: elt.value)
            return node

    isolated = ast.Module(body=copy.deepcopy(statements), type_ignores=[])
    return ast.dump(
        StripNumericBudgets().visit(isolated), include_attributes=False,
    )


def _installed_strategy_shapes(runtime_source: str, strategy_id: str) -> dict[str, str]:
    """Index executable same-family siblings from parsed, current Brain source."""
    family = re.sub(r"_v[0-9]+$", "_v", strategy_id)
    if family == strategy_id:
        return {}
    tree = ast.parse(runtime_source)
    shapes: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if (
            not isinstance(test, ast.Compare)
            or not isinstance(test.left, ast.Name)
            or test.left.id != "new_strategy_id"
            or len(test.ops) != 1
            or not isinstance(test.ops[0], ast.Eq)
            or len(test.comparators) != 1
            or not isinstance(test.comparators[0], ast.Constant)
            or not isinstance(test.comparators[0].value, str)
        ):
            continue
        profile = test.comparators[0].value
        if not re.fullmatch(re.escape(family) + r"[0-9]+", profile):
            continue
        shapes[profile] = _numeric_erased_strategy_body(node.body)
    return shapes


def installed_family_mechanisms(
    runtime_source: str, strategy_id: str, *, limit: int = 16,
) -> list[dict[str, Any]]:
    """Bounded, source-derived evidence for Qwen's next causal hypothesis.

    The earlier prompt showed only the immediate parent. Qwen then repeatedly
    reinvented older same-family v14/v15 algorithms as v25 with new quotas.
    Give it a bounded summary of installed sibling *mechanisms*, not source
    code, numerical budgets, URLs, credentials, or playback authority.
    """
    family = re.sub(r"_v[0-9]+$", "_v", strategy_id)
    if family == strategy_id:
        return []
    tree = ast.parse(runtime_source)
    entries: list[tuple[int, dict[str, Any]]] = []
    wanted = {
        "search_paths": "search",
        "direct_paths": "direct",
        "request_recipes": "requests",
        "transition_prefixes": "transition",
        "second_order_role_preferences": "roles",
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if (
            not isinstance(test, ast.Compare)
            or not isinstance(test.left, ast.Name)
            or test.left.id != "new_strategy_id"
            or len(test.ops) != 1
            or not isinstance(test.ops[0], ast.Eq)
            or len(test.comparators) != 1
            or not isinstance(test.comparators[0], ast.Constant)
            or not isinstance(test.comparators[0].value, str)
        ):
            continue
        name = test.comparators[0].value
        match = re.fullmatch(re.escape(family) + r"([0-9]+)", name)
        if not match or name == strategy_id:
            continue
        summary: dict[str, Any] = {"strategyId": name}
        for statement in node.body:
            if not isinstance(statement, (ast.Assign, ast.AnnAssign)):
                continue
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            if len(targets) != 1 or not isinstance(targets[0], ast.Name):
                continue
            field = wanted.get(targets[0].id)
            if not field or statement.value is None:
                continue
            # Diagnostic only: trim expressions and erase numeric quotas. The
            # full source and model inputs remain untrusted non-proof priors.
            expression = ast.unparse(statement.value)
            expression = re.sub(r"\blimit\s*=\s*[0-9]+", "limit=*", expression)
            expression = re.sub(r"\s+", " ", expression).strip()
            summary[field] = expression[:155]
        if len(summary) > 1:
            entries.append((int(match.group(1)), summary))
    entries.sort(key=lambda x: x[0])
    if len(entries) > limit:
        keep_old = min(4, limit // 3)
        entries = entries[:keep_old] + entries[-(limit - keep_old):]
    return [entry for _, entry in entries]


def reject_numeric_only_strategy_clone(runtime_source: str, strategy_id: str) -> None:
    """Final materialized-byte guard: no numeric-only strategy evolution."""
    shapes = _installed_strategy_shapes(runtime_source, strategy_id)
    child_shape = shapes.get(strategy_id)
    if child_shape is None:
        return  # The distinct-executable-branch guard checks its absence.
    clones = sorted(
        profile for profile, shape in shapes.items()
        if profile != strategy_id and shape == child_shape
    )
    if clones:
        raise ValueError(
            "architecture FORCE numeric-only strategy clone: "
            + strategy_id + " repeats " + ",".join(clones[:5])
            + "; synthesize a distinct causal algorithm, not changed route quotas"
        )


def reject_recovery_program_clone(
    program_body: str, strategy_id: str, runtime_source: str,
) -> None:
    """Preflight *before* expensive apply/materialization/model corrections.

    The same AST-normalization guard used by the final runtime proof is used
    on the typed Lego compiler output. A 7B retry cannot evade it by merely
    changing budgets, adding comments or renumbering a vN family.
    """
    siblings = _installed_strategy_shapes(runtime_source, strategy_id)
    if not siblings:
        return
    candidate = ast.parse("if True:\n" + textwrap.indent(program_body, "    "))
    if len(candidate.body) != 1 or not isinstance(candidate.body[0], ast.If):
        raise ValueError("architecture FORCE typed recoveryProgram not executable")
    shape = _numeric_erased_strategy_body(candidate.body[0].body)
    duplicates = sorted(name for name, old in siblings.items() if old == shape)
    if duplicates:
        raise ValueError(
            "architecture FORCE recoveryProgram numeric-only strategy clone: "
            + strategy_id + " repeats " + ",".join(duplicates[:5])
            + "; choose different evidence/transition primitives, not numeric quotas"
        )


def validate_blueprint_implementation(
    changed: list[str],
    blueprint: dict[str, Any] | None,
    *,
    root: Path = ROOT,
    baseline_sources: dict[str, bytes] | None = None,
) -> None:
    blueprint = blueprint if isinstance(blueprint, dict) else {}
    if blueprint.get("requiresNewExecutableRepairProfile") is not True:
        return
    strategy_id = str(blueprint.get("strategyId") or "").strip()
    evolves_from = str(blueprint.get("evolvesFromStrategyId") or "").strip()
    if not strategy_id or not evolves_from or strategy_id == evolves_from:
        raise ValueError("architecture FORCE evolved strategy requires a distinct new strategyId")
    baselines = baseline_sources or {}
    for path in NEW_REPAIR_PROFILE_SURFACES:
        before = baselines.get(path)
        if before is not None and strategy_id.encode("utf-8") in before:
            raise ValueError(
                f"architecture FORCE new Repair profile already existed before materialization: {strategy_id}"
            )
    changed_set = {str(path) for path in changed}
    missing_changed = [path for path in NEW_REPAIR_PROFILE_SURFACES if path not in changed_set]
    if missing_changed:
        raise ValueError(
            "architecture FORCE new Repair profile must wire planner/runtime surfaces: "
            + ",".join(missing_changed)
        )
    # Semantic gate: route recipe reshuffles cannot impersonate a new
    # response-continuation Bloc. FORCE 46322985681 previously promoted
    # a registry + quota-only change with both mining flags disabled.
    if strategy_id == "player_response_continuation_v1":
        generator = root / "scripts/adaptive_runtime/runtime_recovery_generator.py"
        gen_source = generator.read_text(encoding="utf-8") if generator.is_file() else ""
        runtime = root / "scripts/adaptive_runtime/runtime_repair.py"
        runtime_source = runtime.read_text(encoding="utf-8") if runtime.is_file() else ""
        for required in (
            "function playerResponseContinuationRows(",
            "async function playerResponseContinuation(",
            "var rows=playerResponseContinuationRows(doc)",
            'if(c.newStrategyId==="player_response_continuation_v1"&&docs.length<6)',
        ):
            if required not in gen_source:
                raise ValueError(
                    "architecture FORCE response continuation lacks executable "
                    "response-body-to-followup-request operation: " + required
                )
        if runtime_source.count('or new_strategy_id == "player_response_continuation_v1"') < 2:
            raise ValueError(
                "architecture FORCE response continuation selected but "
                "document/scripted request mining remains disabled"
            )
    missing_strategy = []
    for path in NEW_REPAIR_PROFILE_SURFACES:
        target = root / path
        text = target.read_text(encoding="utf-8") if target.is_file() else ""
        if strategy_id not in text:
            missing_strategy.append(path)
    if missing_strategy:
        raise ValueError(
            f"architecture FORCE new Repair profile {strategy_id} missing executable wiring in: "
            + ",".join(missing_strategy)
        )

    # Adaptive runtime has a fourth execution gate. A generated strategy absent
    # from its local selector is unreachable even when the sibling branch exists.
    runtime_path = "scripts/adaptive_runtime/runtime_repair.py"
    runtime_target = root / runtime_path
    runtime_text = runtime_target.read_text(encoding="utf-8") if runtime_target.is_file() else ""
    begin = runtime_text.find("POST_EXHAUSTION_STRATEGY_PROFILES = {")
    end = runtime_text.find("\n}", begin)
    if begin < 0 or end < 0:
        raise ValueError("architecture FORCE adaptive runtime profile registry missing")
    child_line = f'    "{strategy_id}",\n'
    # Scope this membership proof to the executable profile registry. The
    # strategy may legitimately be mentioned by another runtime list.
    if runtime_text[begin:end + 1].count(child_line) != 1:
        raise ValueError("architecture FORCE generated strategy not selectable by adaptive runtime")
    # Evolution is additive: a new profile must never broaden, rename or replace
    # the exhausted parent runtime branch. Keeping the exact parent guard lets
    # negative memory remain truthful and prevents v2 behavior from silently
    # changing v1 replays.
    runtime_path = "scripts/adaptive_runtime/runtime_repair.py"
    runtime_target = root / runtime_path
    runtime_text = runtime_target.read_text(encoding="utf-8") if runtime_target.is_file() else ""
    parent_guard = re.compile(
        rf'(?m)^[ \t]*(?:if|elif)\s+new_strategy_id\s*==\s*["\']{re.escape(evolves_from)}["\']\s*:\s*$'
    )
    if not parent_guard.search(runtime_text):
        raise ValueError(
            "architecture FORCE new Repair profile must preserve evolved strategy parent guard "
            f"{evolves_from} unchanged in {runtime_path}; add {strategy_id} as a separate sibling branch"
        )

    child_guard = re.compile(
        rf'(?m)^[ \t]*(?:if|elif)\s+new_strategy_id\s*==\s*["\']{re.escape(strategy_id)}["\']\s*:\s*$'
    )
    if not child_guard.search(runtime_text):
        raise ValueError("architecture FORCE generated strategy missing distinct runtime guard")
    reject_numeric_only_strategy_clone(runtime_text, strategy_id)



MATERIALIZED_CONTRACT_TESTS = (
    "tests/brain_meta_learning_gap_synthesis_test.py",
    "tests/brain_architecture_force_materializer_test.py",
    "tests/brain_self_architecture_test.py",
    "tests/brain_llm_advisor_execution_test.py",
    "tests/brain_source_resolver_runtime_profile_test.py",
)


def validate_materialized_contracts(
    changed: list[str],
    *,
    root: Path = ROOT,
) -> None:
    """Run the same focused Brain contracts before a generated edit is accepted.

    Architecture FORCE previously syntax-checked transactionally, then applied
    the edit permanently and only afterwards ran these tests in the workflow.
    That prevented same-run model correction for semantically invalid but
    parseable changes. Keep the tests bounded and fail closed inside the
    transaction so their exact failure becomes corrective feedback.
    """
    if not any(not str(path).startswith("tests/") for path in changed):
        return
    for relative in MATERIALIZED_CONTRACT_TESTS:
        test = root / relative
        if not test.is_file():
            continue
        result = subprocess.run(
            [sys.executable, str(test)],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "contract test failed").strip()
            raise ValueError(
                f"materialized contract validation failed: {relative}: {detail[:1200]}"
            )


def _materialized_failure_snippet(before: str, after: str, limit: int) -> str:
    """Return exact bounded context centered on bytes changed by a candidate."""
    if limit <= 0 or not after:
        return ""
    if before == after:
        return after[:limit]
    prefix = 0
    prefix_max = min(len(before), len(after))
    while prefix < prefix_max and before[prefix] == after[prefix]:
        prefix += 1
    suffix = 0
    suffix_max = min(len(before) - prefix, len(after) - prefix)
    while (
        suffix < suffix_max
        and before[len(before) - 1 - suffix] == after[len(after) - 1 - suffix]
    ):
        suffix += 1
    changed_end = len(after) - suffix if suffix else len(after)
    changed_end = max(prefix + 1, changed_end)
    changed_len = max(1, changed_end - prefix)
    if changed_len >= limit:
        return after[prefix:prefix + limit]
    spare = limit - changed_len
    left = min(prefix, spare // 2)
    right = min(len(after) - changed_end, spare - left)
    missing = spare - left - right
    if missing > 0:
        add_left = min(prefix - left, missing)
        left += add_left
        missing -= add_left
    if missing > 0:
        right += min(len(after) - changed_end - right, missing)
    return after[prefix - left:changed_end + right]


def validate_materialized_edits(
    edits: list[dict[str, Any]],
    *,
    root: Path = ROOT,
    blueprint: dict[str, Any] | None = None,
) -> list[str]:
    """Apply edits transactionally, validate syntax/contracts, then restore baseline."""
    snapshots: dict[str, tuple[bool, bytes]] = {}
    for edit in edits:
        path = str(edit.get("path") or "")
        target = root / path
        snapshots[path] = (target.exists(), target.read_bytes() if target.exists() else b"")
    profile_baselines: dict[str, bytes] = {}
    if isinstance(blueprint, dict) and blueprint.get("requiresNewExecutableRepairProfile") is True:
        for path in NEW_REPAIR_PROFILE_SURFACES:
            target = root / path
            if target.is_file():
                profile_baselines[path] = target.read_bytes()

    changed: list[str] = []
    try:
        changed = apply_edits(edits, root=root, blueprint=blueprint)
        validate_changed_syntax(changed, root=root)
        validate_blueprint_implementation(
            changed,
            blueprint,
            root=root,
            baseline_sources=profile_baselines,
        )
        validate_source_family_implementation(changed, blueprint, root=root)
        validate_materialized_contracts(changed, root=root)
        return changed
    except ValueError as exc:
        remaining = MAX_MATERIALIZED_FAILURE_CONTEXT
        candidate_sources: dict[str, str] = {}
        baseline_sources: dict[str, str] = {}
        for path in changed:
            if remaining <= 0:
                break
            target = root / path
            if not target.is_file():
                continue
            try:
                text = target.read_text(encoding="utf-8")
                baseline = snapshots.get(path, (False, b""))[1].decode("utf-8")
            except (UnicodeError, OSError):
                continue
            limit = min(remaining, 2200)
            snippet = _materialized_failure_snippet(
                baseline,
                text,
                limit,
            )
            baseline_snippet = _materialized_failure_snippet(
                text,
                baseline,
                limit,
            )
            if snippet:
                candidate_sources[path] = snippet
                remaining -= len(snippet)
            if baseline_snippet:
                baseline_sources[path] = baseline_snippet
        raise MaterializedValidationError(
            str(exc),
            candidate_sources,
            baseline_sources,
        ) from exc
    finally:
        for path, (existed, content) in snapshots.items():
            target = root / path
            if existed:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content)
            elif target.exists():
                target.unlink()


def validate_source_family_implementation(
    changed: list[str],
    blueprint: dict[str, Any] | None,
    *,
    root: Path = ROOT,
) -> None:
    """Do not promote an orphan Brain Lego, a test-only edit, or old route glue.

    A source-family FORCE must materialize a new parser, actively wire it into
    the existing Brain diagnostic path, and execute at least one bounded
    synthetic multi-episode regression test. It never publishes provider JS.
    """
    if not _requires_new_source_family_lego(blueprint or {}):
        return
    modules = [
        p for p in changed
        if re.fullmatch(r"scripts/brain_layers/[a-z][a-z0-9_]{1,70}\.py", p)
    ]
    tests = [
        p for p in changed
        if re.fullmatch(r"tests/brain_[a-z][a-z0-9_]{1,70}_test\.py", p)
    ]
    matrix_contract = _uses_source_matrix_compiler(blueprint or {})
    runtime_path = SOURCE_MATRIX_RUNTIME_PATH if matrix_contract else "scripts/brain_repair_runtime.py"
    if (
        len(modules) != 1 or len(tests) != 1
        or runtime_path not in changed
        or len(changed) != 3
    ):
        raise ValueError(
            "source-family FORCE requires 3 executable edits: new Brain "
            "layer + real brain_repair_runtime wiring + synthetic regression test"
        )
    mod_path = root / modules[0]
    test_path = root / tests[0]
    module_name = Path(modules[0]).stem
    mod_src = mod_path.read_text(encoding="utf-8")
    test_src = test_path.read_text(encoding="utf-8")
    # Brain compiles the regression test, not the model. Still replay both
    # episodes independently against actual model-generated parser bytes.
    layer = ast.parse(mod_src, filename=modules[0])
    if not any(
        isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "parse_episode_source"
        for node in layer.body
    ):
        raise ValueError("source-family module lacks parse_episode_source executable API")
    allowed_imports = {"re", "json", "typing", "dataclasses", "urllib.parse"}
    for node in ast.walk(layer):
        if isinstance(node, ast.Import):
            if any(alias.name not in allowed_imports for alias in node.names):
                raise ValueError("source-family Lego may only import pure parser primitives")
        elif isinstance(node, ast.ImportFrom):
            if node.module == "html_script_blocks":
                # The matrix compiler owns this exact bounded parser primitive.
                # Do not widen this into arbitrary internal-module imports.
                if any(
                    alias.name != "extract_script_blocks" or alias.asname
                    for alias in node.names
                ):
                    raise ValueError("source-family Lego may only import extract_script_blocks from html_script_blocks")
            elif node.module not in allowed_imports:
                raise ValueError("source-family Lego may only import pure parser primitives")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id in {
                "eval", "exec", "compile", "open", "__import__", "globals", "locals"
            }:
                raise ValueError("source-family Lego may not execute dynamic code or file I/O")
    runtime = ast.parse(
        (root / runtime_path).read_text(encoding="utf-8"),
        filename=runtime_path,
    )
    wired = False
    for node in ast.walk(runtime):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        allowed_hook = {"classify"} if matrix_contract else {"_current_source_structural_repair_evidence", "update_plans"}
        if node.name not in allowed_hook:
            continue
        imports = [
            alias.asname or alias.name
            for unit in ast.walk(node)
            if isinstance(unit, ast.ImportFrom)
            and unit.module == f"brain_layers.{module_name}"
            for alias in unit.names
            if alias.name == "parse_episode_source"
        ]
        if imports and any(
            isinstance(unit, ast.Call)
            and isinstance(unit.func, ast.Name)
            and unit.func.id in imports
            for unit in ast.walk(node)
        ):
            wired = True
    if not wired:
        raise ValueError(
            "source-family module is orphaned: existing Brain planning path "
            "must import and call its parser"
        )

    # No network, credentials or working-tree changes should be necessary to
    # prove the isolated parser contract. A failing test rejects the candidate.
    test_tree = ast.parse(test_src, filename=tests[0])
    for node in ast.walk(test_tree):
        if isinstance(node, ast.Import):
            if any(
                alias.name not in {
                    "sys", "json", "re", "pathlib", "importlib",
                    "importlib.util", f"brain_layers.{module_name}"
                }
                for alias in node.names
            ):
                raise ValueError("source-family synthetic test uses forbidden dependencies")
        elif isinstance(node, ast.ImportFrom):
            if node.module not in {
                "pathlib", "importlib", "importlib.util",
                f"brain_layers.{module_name}"
            }:
                raise ValueError("source-family synthetic test uses forbidden dependencies")
    result = subprocess.run(
        [sys.executable, str(test_path)],
        cwd=root, capture_output=True, text=True, timeout=35,
        env={
            "PATH": str(__import__("os").environ.get("PATH") or "/usr/bin"),
            "PYTHONPATH": str(root / "scripts"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    if result.returncode != 0:
        raise ValueError(
            "source-family synthetic parser replay failed: "
            + (result.stderr or result.stdout or "nonzero exit")[-350:]
        )
    _validate_independent_source_family_episodes(root, module_name)
    if matrix_contract:
        # Execute the real read-only classifier, not only the new module.
        oracle = r'''
import json
from catalogue_inline_episode_source import classify
html = ('<!doctype html><html><script>'
        'var eps2 = ["lien:OPAQUE_B1", "lien:OPAQUE_B2"];'
        'var eps1 = ["", "lien:OPAQUE_A2"];'
        'var epsJeton = "PRIVATE_TEST_JETON";'
        '</script></html>')
row = classify(200, html)
assert row["episodeMatrixSampleCounts"] == [1, 2], row
assert "OPAQUE" not in json.dumps(row) and "PRIVATE" not in json.dumps(row)
assert all(row[k] is False for k in ("proofAuthority", "publicationAuthority",
                                     "nativePlaybackAuthority", "providerMutationAuthority"))
'''
        result = subprocess.run(
            [sys.executable, "-c", oracle], cwd=root, capture_output=True, text=True,
            timeout=35, env={
                "PATH": str(__import__("os").environ.get("PATH") or "/usr/bin"),
                "PYTHONPATH": str(root / "scripts") + __import__("os").pathsep + str(root / "scripts/brain_oracles"),
                "PYTHONDONTWRITEBYTECODE": "1",
            },
        )
        if result.returncode != 0:
            raise ValueError("source-family real classifier replay failed: " + (result.stderr or result.stdout)[-350:])


def _validate_independent_source_family_episodes(root: Path, module_name: str) -> None:
    """Replay distinct episode indices and reader groups on *generated bytes*.

    Qwen owns the parser, never the regression fixture. This trusted
    harness independently verifies episode indices and token groups.
    """
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,70}", module_name):
        raise ValueError("source-family independent episode oracle invalid module")
    oracle = r'''
import importlib
import re
import sys

module = importlib.import_module("brain_layers." + sys.argv[1])
parser = module.parse_episode_source
fixture = (
    '<!doctype html><html><script>'
    'var eps1 = ["lien:LEGOTEST_ALPHA_1","lien:LEGOTEST_BETA_1"];'
    'var eps2 = ["lien:LEGOTEST_ALPHA_2","lien:LEGOTEST_BETA_2"];'
    'var epsJeton = "PRIVATE_TEST_JETON";'
    '</script></html>'
)
first = repr(parser(fixture, 1))
second = repr(parser(fixture, 2))
for token in ("LEGOTEST_ALPHA_1", "LEGOTEST_ALPHA_2"):
    assert token in first, "episode 1 omitted its reader group"
    assert token not in second, "episode 1 leaked into episode 2"
for token in ("LEGOTEST_BETA_1", "LEGOTEST_BETA_2"):
    assert token in second, "episode 2 omitted its reader group"
    assert token not in first, "episode 2 leaked into episode 1"
assert first != second, "both episode indices produced the same source output"
assert "PRIVATE_TEST_JETON" not in first + second, "token credential returned"
assert not re.search(r"https?://", first + second), "invented media URL returned"
'''
    result = subprocess.run(
        [sys.executable, "-c", oracle, module_name],
        cwd=root, capture_output=True, text=True, timeout=35,
        env={
            "PATH": str(__import__("os").environ.get("PATH") or "/usr/bin"),
            "PYTHONPATH": str(root / "scripts"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    if result.returncode != 0:
        raise ValueError(
            "source-family independent episode oracle failed: "
            + (result.stderr or result.stdout or "nonzero exit")[-380:]
        )


def select_blueprint(
    proposal: dict[str, Any], *, target_provider: str = "",
) -> dict[str, Any]:
    """Fail closed for an explicitly targeted FORCE instead of evolving another provider."""
    rows = [x for x in proposal.get("strategyBlueprints") or [] if isinstance(x, dict)]
    eligible = [x for x in rows if x.get("forcePromotionEligible") is True]
    target = target_provider.strip().casefold()
    if target:
        eligible = [
            row for row in eligible
            if target in {
                str(provider).strip().casefold()
                for provider in row.get("providers") or []
            }
        ]
    if not eligible:
        suffix = f" for target provider {target}" if target else ""
        raise ValueError(f"no FORCE-promotable architecture blueprint{suffix}")
    return eligible[0]


def _blueprint_focus_terms(blueprint: dict[str, Any]) -> list[str]:
    """Return bounded source-search terms that describe the executable strategy."""
    raw = [
        str(blueprint.get(key) or "").strip().casefold()
        for key in (
            "strategyId",
            "evolvesFromStrategyId",
            "repairScope",
            "capabilityStrategy",
            "groupId",
            "causalTrigger",
            "method",
        )
    ]
    ignored = {
        "provider", "core", "repair", "strategy", "runtime", "current",
        "bounded", "evidence", "provider-owned", "not-applicable",
    }
    terms: list[str] = []
    for value in raw:
        if not value:
            continue
        candidates = [value]
        candidates.extend(re.findall(r"[a-z0-9_][a-z0-9_-]{3,}", value))
        for term in candidates:
            term = term.strip(" -_")
            if len(term) < 4 or term in ignored or term in terms:
                continue
            terms.append(term)
            if len(terms) >= 24:
                return terms
    return terms


def _focused_source_snippet(text: str, blueprint: dict[str, Any], limit: int) -> str:
    """Prefer executable strategy neighborhoods over unrelated file prefixes."""
    if limit <= 0 or not text:
        return ""
    if len(text) <= limit:
        return text

    strategy_id = str(blueprint.get("strategyId") or "").strip()
    evolves_from = str(blueprint.get("evolvesFromStrategyId") or "").strip()
    # Exact line match is intentionally preferred over fuzzy scoring:
    # v1/v10 naming collisions and growing history can shift the model/test
    # context away from the requested executable guard.
    focus_order = (
        (evolves_from, strategy_id)
        if blueprint.get("requiresNewExecutableRepairProfile") is True
        else (strategy_id, evolves_from)
    )
    for profile in focus_order:
        if not profile:
            continue
        guards = {
            f'if new_strategy_id == "{profile}":',
            f'elif new_strategy_id == "{profile}":',
            f"if new_strategy_id == '{profile}':",
            f"elif new_strategy_id == '{profile}':",
        }
        positions = []
        offset = 0
        for line in text.splitlines(keepends=True):
            if line.strip() in guards:
                positions.append(offset + len(line) - len(line.lstrip()))
            offset += len(line)
        if len(positions) == 1:
            pos = positions[0]
            start = max(0, pos - min(120, limit // 8))
            end = min(len(text), start + limit)
            start = max(0, end - limit)
            return text[start:end]
    anchors: list[str] = []
    for profile_id in (strategy_id, evolves_from):
        if profile_id:
            anchors.extend([
                f'new_strategy_id == "{profile_id}"',
                f"new_strategy_id == '{profile_id}'",
                f'"{profile_id}"',
                f"'{profile_id}'",
                profile_id,
            ])
    anchors.extend(_blueprint_focus_terms(blueprint))

    lowered = text.casefold()
    terms = _blueprint_focus_terms(blueprint)
    candidates: list[tuple[int, int, str]] = []
    seen_positions: set[int] = set()
    for anchor_rank, anchor in enumerate(anchors):
        needle = anchor.casefold()
        if not needle:
            continue
        start_at = 0
        while True:
            pos = lowered.find(needle, start_at)
            if pos < 0:
                break
            start_at = pos + max(1, len(needle))
            if pos in seen_positions:
                continue
            seen_positions.add(pos)
            start = max(0, pos - limit // 3)
            end = min(len(text), start + limit)
            start = max(0, end - limit)
            window = text[start:end]
            window_lower = window.casefold()
            score = max(0, 20 - anchor_rank)
            if "new_strategy_id ==" in window:
                score += 30
            if strategy_id:
                score += min(30, 10 * window_lower.count(strategy_id.casefold()))
            score += sum(min(3, window_lower.count(term)) for term in terms[:12])
            candidates.append((score, pos, window))

    if not candidates:
        return text[:limit]
    candidates.sort(key=lambda row: (-row[0], row[1]))
    return candidates[0][2]


def _requires_new_source_family_lego(value: dict[str, Any]) -> bool:
    """A new source protocol needs a new compiler/Lego, not old route sources."""
    blueprint = value.get("blueprint", value) if isinstance(value, dict) else {}
    return (
        isinstance(blueprint, dict)
        and blueprint.get("requiresNewSourceFamilyLego") is True
        and blueprint.get("gapKind") == "missing_source_contract_family_executable"
        and blueprint.get("targetLayer") == "brain"
        and blueprint.get("requiresNewExecutableRepairProfile") is False
    )


def _requires_existing_repair_primitive_evolution(value: dict[str, Any]) -> bool:
    blueprint = value.get("blueprint", value) if isinstance(value, dict) else {}
    return (
        isinstance(blueprint, dict)
        and blueprint.get("requiresExistingRepairPrimitiveEvolution") is True
        and blueprint.get("primitiveCompilerContract")
            == EXISTING_PRIMITIVE_COMPILER_CONTRACT
        and blueprint.get("strategyId") == "player_response_continuation_v1"
        and blueprint.get("evolvesFromStrategyId")
            == "player_response_continuation_v1"
        and blueprint.get("requiresNewExecutableRepairProfile") is False
        and blueprint.get("targetLayer") == "brain"
    )


def source_context(blueprint: dict[str, Any], patterns: list[str]) -> dict[str, str]:
    layer = str(blueprint.get("targetLayer") or "")
    requires_new_profile = blueprint.get("requiresNewExecutableRepairProfile") is True
    if _requires_existing_repair_primitive_evolution(blueprint):
        candidates = [
            EXISTING_PRIMITIVE_RUNTIME_PATH,
            EXISTING_PRIMITIVE_TEST_PATH,
        ]
    elif _requires_new_source_family_lego(blueprint):
        candidates = [
            SOURCE_MATRIX_RUNTIME_PATH if _uses_source_matrix_compiler(blueprint) else "scripts/brain_repair_runtime.py",
            "scripts/brain_layers/declarative_gap_strategy.py",
        ]
    elif requires_new_profile:
        candidates = [
            "scripts/brain_repair_runtime.py",
            "engine_v2/scripts/plan-repairs.mjs",
            "scripts/adaptive_runtime/runtime_repair.py",
        ]
    else:
        candidates = ["scripts/brain_meta_learning.py", "scripts/brain_repair_runtime.py"]
        if layer in {"provider", "core"}:
            candidates.append("scripts/adaptive_runtime/runtime_repair.py")
        elif layer in {"harness", "network", "client-runtime"}:
            candidates.append("scripts/nuvio_client_lab.cjs")
        else:
            candidates.append("scripts/run_brain_learning_sandbox.py")
    out: dict[str, str] = {}
    remaining = MAX_TOTAL_SOURCE_CONTEXT
    for path in candidates:
        if remaining <= 0:
            break
        if path_allowed(path, patterns) and (ROOT / path).is_file():
            text = (ROOT / path).read_text(encoding="utf-8")
            if (
                _requires_new_source_family_lego(blueprint)
                and path == "scripts/brain_repair_runtime.py"
            ):
                start = text.find("def _current_source_structural_repair_evidence(")
                stop = text.find("\ndef update_plans(", start)
                snippet = text[start:stop][:min(MAX_SOURCE_SNIPPET, remaining)] if start >= 0 and stop > start else ""
            else:
                snippet = _focused_source_snippet(
                    text,
                    blueprint,
                    min(MAX_SOURCE_SNIPPET, remaining),
                )
            if snippet:
                out[path] = snippet
                remaining -= len(snippet)
    return out


def _response_format(exact_paths: list[str] | None = None) -> dict[str, Any]:
    path_schema: dict[str, Any] = {"type": "string", "minLength": 1}
    if exact_paths:
        path_schema["enum"] = sorted({str(path) for path in exact_paths if str(path)})
    return {
        "type": "json_object",
        "schema": {
            "type": "object",
            "properties": {
                "edits": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": MAX_EDITS,
                    "items": {
                        "type": "object",
                        "properties": {
                            "operation": {
                                "type": "string",
                                "enum": ["replace", "create"],
                            },
                            "path": path_schema,
                            "find": {"type": "string", "maxLength": MAX_FIND},
                            "replace": {"type": "string", "maxLength": MAX_REPLACE},
                            "content": {"type": "string", "maxLength": MAX_CREATE},
                        },
                        "required": ["operation", "path"],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["edits"],
            "additionalProperties": False,
        },
    }



def _source_family_response_format(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """The current family uses a bounded data grammar; legacy offline fixtures remain readable."""
    if _uses_source_matrix_compiler(payload or {}):
        fields = {
            "slotPrefix": {"type": "string", "enum": ["eps"]},
            "declarations": {"type": "array", "minItems": 1, "maxItems": 3,
                             "items": {"type": "string", "enum": ["var", "let", "const"]}},
            "matrixAxis": {"type": "string", "enum": ["reader-slots"]},
            "slotOrder": {"type": "string", "enum": ["numeric"]},
            "valuePrefix": {"type": "string", "enum": ["lien:"]},
        }
        return {"type": "json_object", "schema": {
            "type": "object", "properties": {"sourceFamilyProgram": {
                "type": "object", "properties": fields, "required": list(fields),
                "additionalProperties": False,
            }}, "required": ["sourceFamilyProgram"], "additionalProperties": False,
        }}
    return {"type": "json_object", "schema": {
        "type": "object",
        "properties": {
            "sourceFamilyProgram": {
                "type": "object",
                "properties": {
                    "moduleCode": {"type": "string", "minLength": 1, "maxLength": MAX_CREATE},
                    "runtimeFind": {"type": "string", "minLength": 1, "maxLength": MAX_FIND},
                    "runtimeReplace": {"type": "string", "minLength": 1, "maxLength": MAX_REPLACE},
                },
                "required": ["moduleCode", "runtimeFind", "runtimeReplace"],
                "additionalProperties": False,
            },
        },
        "required": ["sourceFamilyProgram"],
        "additionalProperties": False,
    }}


def _source_resolver_response_format() -> dict[str, Any]:
    fields = {
        "resolverContract": {"type": "string", "enum": [SOURCE_RESOLVER_RUNTIME_CONTRACT]},
        "opaquePrefix": {"type": "string", "enum": ["lien:"]},
        "tokenVariable": {"type": "string", "enum": ["epsJeton"]},
        "endpointPath": {"type": "string", "enum": ["/api/lien.php"]},
        "tokenQueryParam": {"type": "string", "enum": ["j"]},
        "idQueryParam": {"type": "string", "enum": ["l"]},
        "responseField": {"type": "string", "enum": ["u"]},
    }
    return {"type": "json_object", "schema": {
        "type": "object",
        "properties": {"resolverProgram": {
            "type": "object", "properties": fields, "required": list(fields),
            "additionalProperties": False,
        }},
        "required": ["resolverProgram"], "additionalProperties": False,
    }}


def _compile_source_resolver_program(
    program: dict[str, Any], payload: dict[str, Any], *, root: Path = ROOT,
) -> list[dict[str, Any]]:
    expected = {
        "resolverContract": SOURCE_RESOLVER_RUNTIME_CONTRACT,
        "opaquePrefix": "lien:",
        "tokenVariable": "epsJeton",
        "endpointPath": "/api/lien.php",
        "tokenQueryParam": "j",
        "idQueryParam": "l",
        "responseField": "u",
    }
    if not isinstance(program, dict) or set(program) != set(expected):
        raise ValueError("source resolver program must contain the exact typed contract fields")
    mismatch = [key for key, value in expected.items() if program.get(key) != value]
    if mismatch:
        raise ValueError("source resolver typed contract mismatch: " + ",".join(mismatch))
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    body = (
        'search_paths = _unique_routes(learned_search, configured_search, limit=12)\n'
        'direct_paths = _unique_routes(learned_direct, configured_direct, limit=28)\n'
        'request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, limit=32)\n'
        'second_order_role_preferences = ["api", "player", "source", "episode", "detail", "other"]\n'
        f'inline_token_resolver_contract = "{SOURCE_RESOLVER_RUNTIME_CONTRACT}"'
    )
    return [branch_body_edit(
        body, blueprint, root=root, max_find=MAX_FIND, max_replace=MAX_REPLACE,
    )]


def _branch_body_response_format() -> dict[str, Any]:
    """Typed Lego program: 7B chooses strategy, Brain writes executable bytes."""
    src = lambda values: {
        "type": "array", "items": {"type": "string", "enum": values},
        "minItems": 1, "maxItems": 5,
    }
    return {"type": "json_object", "schema": {
        "type": "object",
        "properties": {
            "recoveryProgram": {
                "type": "object",
                "properties": {
                    "searchSources": src(["configured", "learned", "peer", "generic"]),
                    "directSources": src(["configured", "learned", "peer", "positive"]),
                    "requestSources": src(["current", "positive", "historical", "provider", "peer"]),
                    "roleOrder": {
                        "type": "array",
                        "items": {"type": "string", "enum": ["source","api","player","episode","detail","other"]},
                        "minItems": 2, "maxItems": 6,
                    },
                    "transitionMode": {
                        "type": "string",
                        "enum": ["none", "owned-direct", "owned-learned", "owned-combined"],
                    },
                    "terminalRoleFilter": {"type": "boolean"},
                    "budgets": {
                        "type": "object",
                        "properties": {
                            "search": {"type": "integer", "minimum": 4, "maximum": 40},
                            "direct": {"type": "integer", "minimum": 4, "maximum": 72},
                            "requests": {"type": "integer", "minimum": 4, "maximum": 72},
                            "transitions": {"type": "integer", "minimum": 4, "maximum": 32},
                        },
                        "required": ["search", "direct", "requests", "transitions"],
                        "additionalProperties": False,
                    },
                },
                "required": [
                    "searchSources", "directSources", "requestSources",
                    "roleOrder", "transitionMode", "terminalRoleFilter", "budgets",
                ],
                "additionalProperties": False,
            },
        },
        "required": ["recoveryProgram"], "additionalProperties": False,
    }}



def _source_family_artifact_paths(payload: dict[str, Any]) -> dict[str, str]:
    """Brain, not Qwen, owns artifact paths and filesystem operations."""
    blueprint = payload.get("blueprint", payload)
    strategy = str(blueprint.get("strategyId") or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{2,79}", strategy):
        raise ValueError("new source-family strategy ID is not a bounded identifier")
    normalized = re.sub(r"[^a-z0-9_]", "_", strategy)
    name = "source_" + normalized[:42] + "_" + hashlib.sha256(
        strategy.encode("utf-8")).hexdigest()[:8]
    return {
        "modulePath": f"scripts/brain_layers/{name}.py",
        "moduleImport": f"brain_layers.{name}",
        "moduleName": name,
        "runtimePath": SOURCE_MATRIX_RUNTIME_PATH if _uses_source_matrix_compiler(payload) else "scripts/brain_repair_runtime.py",
        "testPath": f"tests/brain_{name}_test.py",
    }


def _source_family_contract_test(module_name: str) -> str:
    """Brain-owned parser regression: synthesize Python, never model-authored tests.

    Use repr() for embedded JS so quotation marks cannot corrupt the fixture.
    A separate trusted oracle also replays both episodes against model bytes.
    """
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,70}", module_name):
        raise ValueError("source-family generated test module identifier invalid")
    fixture = (
        '<html><script>'
        'var eps1 = ["lien:LEGOTEST_ALPHA_1","lien:LEGOTEST_BETA_1"];'
        'var eps2 = ["lien:LEGOTEST_ALPHA_2","lien:LEGOTEST_BETA_2"];'
        'var epsJeton = "PRIVATE_TEST_JETON";'
        '</script></html>'
    )
    source = "\n".join([
        f"from brain_layers.{module_name} import parse_episode_source",
        f"html = {fixture!r}",
        "first = repr(parse_episode_source(html, 1))",
        "second = repr(parse_episode_source(html, 2))",
        "for token in ('LEGOTEST_ALPHA_1', 'LEGOTEST_ALPHA_2'):",
        "    assert token in first and token not in second, token",
        "for token in ('LEGOTEST_BETA_1', 'LEGOTEST_BETA_2'):",
        "    assert token in second and token not in first, token",
        "assert first != second",
        "assert 'PRIVATE_TEST_JETON' not in first + second",
        "assert 'http://' not in first + second and 'https://' not in first + second",
    ]) + "\n"
    ast.parse(source, filename=f"tests/brain_{module_name}_test.py")
    return source


def _compile_source_matrix_program(program: Any, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Compile model-selected matrix grammar into pure parser and real source-observation hook."""
    required = {"slotPrefix", "declarations", "matrixAxis", "slotOrder", "valuePrefix"}
    if not isinstance(program, dict) or set(program) != required:
        raise ValueError("source-family matrix program requires exactly five typed grammar fields")
    prefix, tag = program["slotPrefix"], program["valuePrefix"]
    declarations = program["declarations"]
    axis, order = program["matrixAxis"], program["slotOrder"]
    if (not isinstance(prefix, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,15}", prefix)
            or not isinstance(tag, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,15}:", tag)
            or tag.casefold() in {"http:", "https:", "file:", "data:", "javascript:", "ftp:"}
            or not isinstance(declarations, list) or not 1 <= len(declarations) <= 3
            or any(not isinstance(x, str) or x not in {"var", "let", "const"} for x in declarations)
            or len(set(declarations)) != len(declarations)
            or axis not in ("reader-slots", "episode-slots") or order not in ("numeric", "source")):
        raise ValueError("source-family matrix grammar outside bounded compiler contract")
    print(
        "FIELD_BRAIN_SOURCE_MATRIX_GRAMMAR "
        f"slot_prefix={prefix} declarations={','.join(declarations)} "
        f"matrix_axis={axis} slot_order={order} value_prefix={tag}",
        flush=True,
    )
    mismatches = []
    if prefix != "eps":
        mismatches.append("slotPrefix must be eps")
    if tag != "lien:":
        mismatches.append("valuePrefix must be lien:")
    if "var" not in declarations:
        mismatches.append("declarations must include var")
    if axis != "reader-slots":
        mismatches.append("matrixAxis must be reader-slots")
    if order != "numeric":
        mismatches.append("slotOrder must be numeric")
    if mismatches:
        raise ValueError(
            "source-family reader-matrix-v2 grammar mismatch: " + "; ".join(mismatches)
        )
    # The model controls only grammar data within the attested v2 contract;
    # Brain owns executable code, paths, hooks and tests.
    header = (
        "import json\nimport re\nfrom html_script_blocks import extract_script_blocks\n"
        f"SLOT_PREFIX = {prefix!r}\nVALUE_PREFIX = {tag!r}\n"
        f"DECLARATIONS = {tuple(declarations)!r}\nAXIS = {axis!r}\nORDER = {order!r}\n"
    )
    module = header + r'''
def parse_episode_source(html, episode):
    if type(episode) is not int or not 1 <= episode <= 4096:
        return []
    if not isinstance(html, str) or len(html) > 1048576:
        return []
    chunks = extract_script_blocks(html)
    pattern = re.compile(r"\b(?:" + "|".join(DECLARATIONS) + r")\s+" +
                         re.escape(SLOT_PREFIX) + r"([1-9][0-9]{0,3})\s*=\s*")
    rows = {}
    decoder = json.JSONDecoder()
    for chunk in chunks:
        for match in pattern.finditer(chunk):
            slot = int(match.group(1))
            if slot in rows or len(rows) >= 128:
                return []
            try:
                values, _ = decoder.raw_decode(chunk[match.end():])
            except ValueError:
                return []
            if not isinstance(values, list) or len(values) > 4096:
                return []
            if any(x is not None and not isinstance(x, str) for x in values):
                return []
            rows[slot] = values
    keys = sorted(rows) if ORDER == "numeric" else list(rows)
    if AXIS == "reader-slots":
        selected = [rows[k][episode - 1] for k in keys if episode <= len(rows[k])]
    else:
        selected = rows.get(episode, [])
    # Preserve matrix position before filtering blanks, never shift episode indices.
    out = []
    for value in selected:
        if (isinstance(value, str) and value.startswith(VALUE_PREFIX)
                and re.fullmatch(r"[A-Za-z0-9_.:-]{1,200}", value[len(VALUE_PREFIX):])
                and value not in out):
            out.append(value)
    return out
'''
    ast.parse(module)
    paths = _source_family_artifact_paths(payload)
    anchor = SOURCE_MATRIX_RUNTIME_ANCHOR
    hook = (
        "    matrix_counts = []\n"
        '    if shape == "catalogue_inline_token_episode":\n'
        f"        from {paths['moduleImport']} import parse_episode_source\n"
        "        matrix_counts = [len(parse_episode_source(body, pos)) for pos in (1, 2)]\n"
        + anchor + '\n        "episodeMatrixSampleCounts": matrix_counts,'
    )
    return [
        {"operation": "create", "path": paths["modulePath"], "content": module},
        {"operation": "replace", "path": paths["runtimePath"], "find": anchor, "replace": hook},
        {"operation": "create", "path": paths["testPath"],
         "content": _source_family_contract_test(paths["moduleName"])},
    ]


def _compile_source_family_program(
    program: Any, payload: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compile the current typed grammar, or read historical raw-code fixtures."""
    if _uses_source_matrix_compiler(payload):
        return _compile_source_matrix_program(program, payload)
    if not isinstance(program, dict):
        raise ValueError("source-family model must emit sourceFamilyProgram object")
    required = ("moduleCode", "runtimeFind", "runtimeReplace")
    if set(program) != set(required):
        raise ValueError("source-family program requires exactly three typed algorithm fields")
    values = {key: program[key] for key in required}
    for key, value in values.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"source-family program field missing: {key}")
    if (len(values["moduleCode"]) > MAX_CREATE
            or len(values["runtimeFind"]) > MAX_FIND
            or len(values["runtimeReplace"]) > MAX_REPLACE):
        raise ValueError("source-family program exceeds bounded edit limits")
    # Make the splice Brain-owned: never let Qwen remove a function signature,
    # change source decoding, or choose an unrelated runtime edit target.
    anchor = SOURCE_FAMILY_RUNTIME_ANCHOR
    if values["runtimeFind"] != anchor:
        raise ValueError(
            "source-family runtimeFind must equal the Brain-owned decode anchor; "
            "never replace a def header or unrelated source"
        )
    if (not values["runtimeReplace"].startswith(anchor + "\n")
            or values["runtimeReplace"].count(anchor) != 1
            or not values["runtimeReplace"][len(anchor):].strip()):
        raise ValueError(
            "source-family runtimeReplace must retain the exact decode anchor "
            "once, followed by the additional indented Brain hook"
        )
    paths = _source_family_artifact_paths(payload)
    test_code = _source_family_contract_test(paths["moduleName"])
    return [
        {"operation": "create", "path": paths["modulePath"],
         "content": values["moduleCode"]},
        {"operation": "replace", "path": paths["runtimePath"],
         "find": values["runtimeFind"], "replace": values["runtimeReplace"]},
        {"operation": "create", "path": paths["testPath"],
         "content": test_code},
    ]


def _model_edits(
    planned: dict[str, Any], payload: dict[str, Any], *, root: Path = ROOT,
) -> list[dict[str, Any]]:
    if _requires_new_source_family_lego(payload):
        if "recoveryProgram" in planned or "branchBody" in planned:
            raise ValueError(
                "new source family cannot be represented as legacy route recoveryProgram"
            )
        if "sourceFamilyProgram" in planned:
            return _compile_source_family_program(planned["sourceFamilyProgram"], payload)
        # Live Qwen responses are never permitted to choose a filesystem
        # operation or path. Only the --response-file offline replay branch
        # below may inspect historical allowlisted edit fixtures.
        raise ValueError("new source-family model must return typed sourceFamilyProgram")
    if _requires_new_repair_profile(payload):
        if _uses_source_resolver_compiler(payload):
            program = planned.get("resolverProgram")
            if not isinstance(program, dict):
                raise ValueError("source resolver architecture requires typed resolverProgram")
            return _compile_source_resolver_program(program, payload, root=root)
        if isinstance(planned.get("recoveryProgram"), dict):
            body = compile_recovery_program(planned["recoveryProgram"], max_chars=4200)
            runtime_path = root / NEW_REPAIR_PROFILE_SURFACES[2]
            if runtime_path.is_file():
                reject_recovery_program_clone(
                    body, str(payload["blueprint"].get("strategyId") or ""),
                    runtime_path.read_text(encoding="utf-8"),
                )
            return [branch_body_edit(
                body, payload["blueprint"], root=root,
                max_find=MAX_FIND, max_replace=MAX_REPLACE,
            )]
        if isinstance(planned.get("branchBody"), str):
            # Older saved algorithms remain replayable, never promoted by
            # themselves. New 7B requests use typed recoveryProgram only.
            return [branch_body_edit(
                planned["branchBody"], payload["blueprint"], root=root,
                max_find=MAX_FIND, max_replace=MAX_REPLACE,
            )]
        raise ValueError("architecture FORCE novel strategy requires executable typed recoveryProgram")
    return [dict(row) for row in planned.get("edits") or [] if isinstance(row, dict)]


def _force_generation_temperature(payload: dict[str, Any]) -> float:
    """Avoid repeating deterministic 7B failure during genuine FORCE corrections.

    The first proposal is deterministic. Only a *rejected* model response may
    explore a different valid algorithm; all safety and playback gates remain
    identical, and no provider content is ever patched by this helper.
    """
    return 0.2 if (
        (_requires_new_repair_profile(payload)
         or _requires_new_source_family_lego(payload))
        and str(payload.get("correctionReason") or "").strip()
    ) else 0.0


def _model_request(
    endpoint: str,
    model: str,
    payload: dict[str, Any],
    *,
    max_tokens: int,
    timeout: int,
    compact: bool = False,
) -> dict[str, Any]:
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    requires_new_profile = blueprint.get("requiresNewExecutableRepairProfile") is True
    source_family = _requires_new_source_family_lego(payload)
    if requires_new_profile and _uses_source_resolver_compiler(payload):
        system = (
            "You are NiakVIO Brain's typed opaque source-token resolver designer. "
            "Return exactly one resolverProgram object using only the supplied enum values. "
            "The current exact-parent diagnostics observed lien: identifiers, epsJeton and "
            "the same-origin resolver contract; they are diagnostic evidence, not playback proof. "
            "Do not emit Python/JavaScript, provider IDs, hosts, full URLs, tokens, identifiers, "
            "responses, file paths, test code, explanation or Markdown. Brain owns executable code "
            "and all filesystem edits. Preserve episode/voice selection and existing validation gates."
        )
        if payload.get("validationError"):
            system += " Correct the typed contract according to validationError."
    elif requires_new_profile:
        child = str(blueprint.get("strategyId") or "")
        parent = str(blueprint.get("evolvesFromStrategyId") or "")
        system = (
            "You are NiakVIO Brain's strategy designer, not a raw Python code writer. "
            "Return exactly one JSON recoveryProgram object following the supplied schema. "
            "Choose the order of EXISTING reusable Brain Lego recovery sources from observed "
            "provider failure signatures, negative experience and exhausted parent behavior. "
            "searchSources: configured/learned/peer/generic; directSources: "
            "configured/learned/peer/positive; requestSources: current/positive/historical/"
            "provider/peer. roleOrder: source/api/player/episode/detail/other. "
            "transitionMode: none/owned-direct/owned-learned/owned-combined. "
            "terminalRoleFilter is boolean; budgets are bounded integer counts. "
            "Pick a causally DIFFERENT behavior from the exhausted prior: use a peer "
            "or generic source, terminal-focused routing, or new observed transition "
            "primitives. Do not merely relabel or reorder an exhausted strategy. "
            "A numeric-only change to search/request/transition budgets is a "
            "rejected clone EVEN IF those numbers differ; choose genuinely "
            "different evidence sources, terminal-role filtering or transition "
            "logic from every installed same-family sibling. "
            "The installedFamilyMechanisms list records previous sibling "
            "search/direct/request/transition/role algorithms, with quotas masked. "
            "Do not replay those mechanisms under a new vN label. "
            "The Brain compiles and wires all four executor selection gates. "
            "Never generate Python code, selector conditions, provider edits, routes, "
            "URLs, secrets, explanation or Markdown. A rejected plan must CHANGE the "
            "causal recovery mechanism, not repeat the same JSON."
        )
        if compact:
            system += " Keep the JSON short and schema-exact."
        if payload.get("correctionReason"):
            system += " Correct the strategy according to validationError. No code."
    elif source_family and _uses_source_matrix_compiler(payload):
        system = (
            "You are NiakVIO Brain's NEW SOURCE FAMILY grammar designer. "
            "Return sourceFamilyProgram with exactly slotPrefix, declarations, matrixAxis, "
            "slotOrder, valuePrefix. Use only the observed declaration/prefix grammar. "
            "The independent reference describes reader slots, each array position is "
            "one requested episode (one-based). Preserve missing cells before selecting. "
            "The Brain owns all executable parser code, source-observation hook and tests. "
            "Never emit code, URLs, tokens, file paths or test assertions. "
            "This generates only a bounded pure parser and diagnostic counts, never playback proof."
        )
        if payload.get("validationError"):
            system += " Correct the grammar using the validation error; do not repeat a rejected axis."
    elif source_family:
        system = (
            "You are NiakVIO Brain's NEW SOURCE FAMILY Lego generator, NOT a "
            "route traversal tuner. Return JSON sourceFamilyProgram with exactly "
            "moduleCode, runtimeFind, runtimeReplace, NO testCode. "
            "Brain compiles the bounded regression test from a trusted "
            "fixture; never author test fixtures or assertions. "
            "Never output file paths or create/replace operations: Brain "
            "compiles those deterministically from sourceFamilyArtifactPaths. "
            "The old recoveryProgram cannot parse inline epsN, lien: tokens "
            "or epsJeton; it is INVALID for this task. Make a reusable "
            "network-free Brain layer under scripts/brain_layers/ with a "
            "parse_episode_source(html,episode) function, handling multiple "
            "episodes. Use only pure re and json parsing; do not use eval, "
            "exec, compile, open, globals, locals, __import__, filesystem, "
            "network or upstream JavaScript execution. Define exactly "
            "def parse_episode_source(html, episode): as a top-level function. "
            "Add a real import/use by the existing Brain repair runtime "
            "in scripts/brain_repair_runtime.py. Brain generates the separate "
            "tests/brain_..._test.py and validates all three edits. "
            "In addition, Brain independently executes a trusted two-episode "
            "fixture: eps1 contains ALPHA_1 and BETA_1, eps2 contains "
            "ALPHA_2 and BETA_2. Parsing episode=1 must return both "
            "ALPHA opaque reader identifiers but no BETA identifiers; "
            "episode=2 must return both BETA identifiers but no ALPHA. "
            "Reference contract: epsN identifies a READER SLOT, not an "
            "episode. The requested episode selects an item in each reader "
            "array. Preserve empty cells and do not shift episode indexes. "
            "A missing cell must not cause a fallback to a different episode. "
            "This reference is a hypothesis until current source/client replay. Avoid returning "
            "epsJeton or fabricating URLs. "
            "Code must preserve season, episode index and language, return "
            "opaque tokens only, never invent player URLs, media proof, "
            "hosts, secrets, signed links, or author provider JS. "
            "Use sourceFamilyRuntimeAnchor EXACTLY as runtimeFind, including "
            "its indentation. runtimeReplace MUST begin with that unchanged "
            "anchor followed by a newline and correctly indented new Python "
            "hook statements. Never replace an existing def header, "
            "function signature or unrelated runtime source. Module, Brain "
            "hook and independent episode test must pass. No claimed playback."
        )
    else:
        system = (
            "You are NiakVIO Brain architecture FORCE materializer. "
            "Return JSON only: {edits:[...]}. Create a minimal executable architecture edit. "
            "Never edit providers, manifests, ProviderBase, publication or secrets. "
            "Only exact source snippets supplied may be replaced, with max three edits. "
            "Create new files only under scripts/brain_layers/ or tests/brain_. "
            "The resulting source must compile and pass contracts. No prose."
        )
        if compact:
            system += " Prefer one small replace edit."
    if not requires_new_profile:
        exact_paths = [str(path) for path in payload.get("exactAllowedPaths") or [] if str(path)]
        if exact_paths:
            system += (
                " Correct only existingAllowedPaths via replace or newAllowedPaths via create. "
                "Do not invent or relocate paths."
            )
    body = {
        "model": model,
        "temperature": _force_generation_temperature(payload),
        "max_tokens": max_tokens,
        "response_format": (
            _source_resolver_response_format()
            if requires_new_profile and _uses_source_resolver_compiler(payload)
            else _branch_body_response_format() if requires_new_profile
            else _source_family_response_format(payload) if source_family
            else _response_format(exact_paths)
        ),
        "messages": [
            {"role": "system", "content": system},
            {
                "role": "user",
                "content": json.dumps(payload, ensure_ascii=True, separators=(",", ":")),
            },
        ],
    }
    req = Request(
        endpoint.rstrip("/") + "/v1/chat/completions",
        data=json.dumps(body, separators=(",", ":")).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        error_body = ""
        try:
            error_body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            error_body = ""
        raise RuntimeError(
            f"architecture model HTTP {exc.code}: {error_body[:1200] or exc.reason}"
        ) from exc


def _requires_new_repair_profile(payload: dict[str, Any]) -> bool:
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    return blueprint.get("requiresNewExecutableRepairProfile") is True


def _bounded_force_negative_evidence(
    blueprint: dict[str, Any], *, root: Path = ROOT,
) -> dict[str, Any]:
    """Give the 7B executor real causal failure memory, not just strategy names.

    Only schema-stable, sanitized status/failure labels enter the local prompt.
    Raw requests, hosts, tokens, URLs, cookies and provider pages are never read
    or forwarded. Negative prior outcomes are diagnostics, not proof authority.
    """
    providers = [
        str(pid).strip().casefold()
        for pid in blueprint.get("providers") or []
        if str(pid).strip()
    ][:3]
    if not providers:
        return {}
    provider_set = set(providers)
    status_path = root / "automation/provider-census-status.json"
    memory_path = root / "automation/brain-repair-memory.json"
    def safe_label(value: Any, limit: int = 100) -> str:
        raw = str(value or "").strip()[:limit].replace("×", "x")
        if (
            len(raw) > limit
            or re.search(r"https?[:/]|(?:authorization|cookie|token|password|secret)[=:]", raw, re.I)
            or not re.fullmatch(r"[a-zA-Z0-9_.,:|+ /()\\-]*", raw)
        ):
            return ""
        return raw
    try:
        status = load(status_path)
    except (OSError, ValueError, json.JSONDecodeError):
        status = {}
    observation = []
    for row in status.get("providers") or []:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("provider") or "").strip().casefold()
        if pid not in provider_set:
            continue
        observation.append({
            "provider": pid,
            "status": safe_label(row.get("status")),
            "dominantFailure": safe_label(row.get("dominantIssue")),
            "repairEligible": row.get("repairEligible") is True,
        })
    try:
        memory = load(memory_path)
    except (OSError, ValueError, json.JSONDecodeError):
        memory = {}
    negative = []
    seen = set()
    for row in memory.get("entries") or []:
        if not isinstance(row, dict) or row.get("executionObserved") is not True:
            continue
        pid = str(row.get("providerId") or "").strip().casefold()
        if pid not in provider_set or str(row.get("lastOutcome") or "") not in {
            "rejected", "failed", "no_progress",
        }:
            continue
        signature = (
            pid, safe_label(row.get("profile")), safe_label(row.get("lastReason")),
        )
        if not all(signature) or signature in seen:
            continue
        seen.add(signature)
        negative.append({
            "provider": pid,
            "profile": signature[1],
            "failureClass": safe_label(row.get("failureClass")),
            "pipelineStage": safe_label(row.get("observedPipelineStage")),
            "observedFailure": signature[2],
        })
        if len(negative) >= 9:
            break
    return {
        "authority": "sanitized-negatives-only-not-playback-proof",
        "currentProviderObservations": observation[:3],
        "previouslyExecutedFailures": negative,
    }


def _parent_algorithm_context(
    source: str, blueprint: dict[str, Any], limit: int,
) -> str:
    """Expose prior algorithm vocabulary without exposing its selection guard.

    Only the local Qwen context changes. Original source bytes are untouched.
    A unique exhausted-parent branch and its following sibling are required.
    """
    parent = str(blueprint.get("evolvesFromStrategyId") or "").strip()
    if not parent or not source or limit <= 0:
        return source[:max(0, limit)]
    guard = re.compile(
        rf'(?m)^(?P<indent>[ \t]*)(?:if|elif)\s+new_strategy_id\s*==\s*["\']{re.escape(parent)}["\']\s*:\s*$'
    )
    hits = list(guard.finditer(source))
    if len(hits) != 1:
        return _focused_source_snippet(source, blueprint, limit)
    match = hits[0]
    following = re.search(
        rf'(?m)^{re.escape(match.group("indent"))}(?:elif\s+new_strategy_id\b|else\s*:)',
        source[match.end():],
    )
    if following is None:
        return _focused_source_snippet(source, blueprint, limit)
    body = textwrap.dedent(source[match.end():match.end() + following.start()]).strip()
    if not body:
        return _focused_source_snippet(source, blueprint, limit)
    prefix = "# Old exhausted algorithm, for variables and helper vocabulary only. Produce a NEW algorithm.\n"
    return prefix + body[:max(0, limit - len(prefix))]


def _novel_recovery_lego_menu(
    payload: dict[str, Any], *, root: Path = ROOT, limit: int = 6,
) -> list[dict[str, Any]]:
    """Choose viable semantic Lego combinations from installed Brain evidence.

    A 7B model repeatedly emitted v25 clones of installed v14/v15 with only
    numeric quotas changed. Do not spend further corrections on such clones:
    pre-screen a small, generic, executable set of recovery programs against
    *all* installed sibling ASTs, not merely the immediate parent. The menu
    is a generation prior, not a validated provider fix or publication grant.
    """
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    strategy_id = str(blueprint.get("strategyId") or "").strip()
    if not _requires_new_repair_profile(payload) or not re.fullmatch(r"[a-z][a-z0-9_]*_v\d+", strategy_id):
        return []
    runtime_path = root / NEW_REPAIR_PROFILE_SURFACES[2]
    if not runtime_path.is_file():
        return []  # no reliable source AST: never invent an execution baseline
    runtime = runtime_path.read_text(encoding="utf-8")
    siblings = _installed_strategy_shapes(runtime, strategy_id)
    if not siblings:
        return []  # generated novelty requires an installed family as oracle
    installed = set(siblings.values())
    chosen: set[str] = set()
    programs: list[dict[str, Any]] = []
    scope = str(blueprint.get("repairScope") or "").strip().casefold()
    terminal_first = scope in {"terminal-extraction", "candidate-replay", "media-extraction"}
    search_choices = (
        [["configured", "learned", "peer"], ["configured", "generic"],
         ["configured", "learned", "generic"], ["configured", "peer", "generic"]]
    )
    direct_choices = (
        [["configured", "positive", "peer"], ["learned", "peer"],
         ["configured", "learned", "positive"], ["configured", "peer"]]
    )
    request_choices = (
        [["current", "positive", "historical"], ["provider", "peer"],
         ["current", "provider", "peer"], ["current", "historical", "peer"]]
    )
    role_choices = (
        [["source", "player", "api", "episode", "detail"],
         ["player", "source", "episode", "api", "detail"]]
        if terminal_first else
        [["source", "api", "player", "episode", "detail"],
         ["episode", "source", "player", "api", "detail"]]
    )
    # Rotate causal source families and role priorities, not numeric budgets.
    # Fixed safe budgets make it impossible for this menu to "innovate" just
    # by lifting retry counts or expanding the number of destinations.
    for i in range(48):
        program = {
            "searchSources": search_choices[i % len(search_choices)],
            "directSources": direct_choices[(i // 2) % len(direct_choices)],
            "requestSources": request_choices[(i // 3) % len(request_choices)],
            "roleOrder": role_choices[(i // 4) % len(role_choices)],
            "transitionMode": ("owned-combined", "owned-learned", "owned-direct")[i % 3],
            "terminalRoleFilter": (i % 4 != 0) if terminal_first else (i % 3 == 0),
            "budgets": {"search": 12, "direct": 16, "requests": 20, "transitions": 10},
        }
        body = compile_recovery_program(program, max_chars=4200)
        node = ast.parse("if True:\n" + textwrap.indent(body, "    ")).body[0]
        if not isinstance(node, ast.If):
            continue
        shape = _numeric_erased_strategy_body(node.body)
        if shape in installed or shape in chosen:
            continue
        chosen.add(shape)
        programs.append(program)
        if len(programs) >= max(1, min(12, int(limit))):
            break
    return programs


def _brain_lego_recovery_fallback(
    payload: dict[str, Any], *, root: Path = ROOT,
) -> dict[str, Any] | None:
    """Return a distinct Brain-composed executor after repeated 7B clones.

    No provider is changed here. The ordinary edit, materialized syntax,
    sandbox playback/identity and non-regression gates remain mandatory.
    """
    for program in _novel_recovery_lego_menu(payload, root=root):
        try:
            body = compile_recovery_program(program, max_chars=4200)
            reject_recovery_program_clone(
                body,
                str(payload["blueprint"].get("strategyId") or ""),
                (root / NEW_REPAIR_PROFILE_SURFACES[2]).read_text(encoding="utf-8"),
            )
        except ValueError:
            continue
        return {
            "recoveryProgram": program,
            "generatorOrigin": "brain-causal-lego-novelty-fallback",
        }
    return None


def _new_repair_profile_payload(
    payload: dict[str, Any],
    *,
    per_surface_limit: int = NEW_PROFILE_SOURCE_CONTEXT_PER_SURFACE,
    root: Path = ROOT,
) -> dict[str, Any]:
    """Send Qwen only the runtime algorithm it owns, not deterministic boilerplate.

    The complete three-surface transaction is still assembled and validated by
    complete_evolved_profile_wiring and validate_blueprint_implementation.
    Re-focus the source after bounding it: slicing its prefix can hide the
    exhausted parent branch and teach the 7B model to modify the wrong code.
    """
    runtime_path = NEW_REPAIR_PROFILE_SURFACES[2]
    blueprint = payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else {}
    source_map = payload.get("sources") if isinstance(payload.get("sources"), dict) else {}
    runtime_source = str(source_map.get(runtime_path) or "")
    # The focused context can hide old siblings (e.g. v14/v15) whose exact
    # numeric-only clones the model must not propose again. Use immutable
    # on-disk Brain source for bounded, sanitized mechanism summaries.
    current_runtime = root / runtime_path
    installed_source = (
        current_runtime.read_text(encoding="utf-8")
        if current_runtime.is_file() else runtime_source
    )
    return {
        "blueprint": blueprint,
        "allowedPaths": [runtime_path],
        "contract": payload.get("contract") or {},
        "exactAllowedPaths": [runtime_path],
        "existingAllowedPaths": [runtime_path],
        "newAllowedPaths": [],
        "sources": {
            runtime_path: _parent_algorithm_context(
                _focused_source_snippet(runtime_source, blueprint, per_surface_limit),
                blueprint, per_surface_limit,
            )
        } if runtime_source else {},
        "deterministicWiring": list(NEW_REPAIR_PROFILE_SURFACES[:2]),
        "causalNegativeEvidence": _bounded_force_negative_evidence(blueprint, root=root),
        "installedFamilyMechanisms": installed_family_mechanisms(
            installed_source, str(blueprint.get("strategyId") or ""),
        ) if installed_source else [],
        "novelRecoveryPrograms": _novel_recovery_lego_menu(payload, root=root),
        "semanticNoveltyRequired": (
            "new evidence or transition primitives; numeric budgets and profile IDs "
            "do not establish a new algorithm"
        ),
    }


def _compact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    compact = dict(payload)
    remaining = RETRY_SOURCE_CONTEXT
    sources: dict[str, str] = {}
    for path, text in (payload.get("sources") or {}).items():
        if remaining <= 0:
            break
        snippet = str(text)[: min(2600, remaining)]
        if snippet:
            sources[str(path)] = snippet
            remaining -= len(snippet)
    compact["sources"] = sources
    if _requires_new_source_family_lego(payload):
        compact["sourceFamilyArtifactPaths"] = _source_family_artifact_paths(payload)
        compact["sourceFamilyRuntimeAnchor"] = _source_family_anchor(payload)
    keep = {
        "capability_gap_detector",
        "meta_learning_gap_synthesis",
        "architecture_layer_synthesis",
        "verification_contract_synthesis",
    }
    compact["architectureLayers"] = [
        row
        for row in (payload.get("architectureLayers") or [])
        if isinstance(row, dict) and str(row.get("id") or "") in keep
    ]
    return compact


def _minimal_payload(payload: dict[str, Any]) -> dict[str, Any]:
    minimal = {
        "blueprint": payload.get("blueprint") or {},
        "allowedPaths": payload.get("allowedPaths") or [],
        "contract": payload.get("contract") or {},
    }
    remaining = MINIMAL_SOURCE_CONTEXT
    sources: dict[str, str] = {}
    for path, text in (payload.get("sources") or {}).items():
        if remaining <= 0:
            break
        snippet = str(text)[: min(1800, remaining)]
        if snippet:
            sources[str(path)] = snippet
            remaining -= len(snippet)
    minimal["sources"] = sources
    if _requires_new_source_family_lego(payload):
        minimal["sourceFamilyArtifactPaths"] = _source_family_artifact_paths(payload)
        minimal["sourceFamilyRuntimeAnchor"] = _source_family_anchor(payload)
    return minimal


def _validation_retry_payload(
    payload: dict[str, Any],
    error: Exception,
    edits: list[dict[str, Any]],
    *,
    extra_exact_paths: list[str] | None = None,
    restrict_to_extra_paths: bool = False,
    root: Path = ROOT,
) -> dict[str, Any]:
    retry = (
        _new_repair_profile_payload(payload, root=root)
        if _requires_new_repair_profile(payload)
        else _minimal_payload(payload)
    )
    source_paths = {
        str(path)
        for path in (retry.get("sources") or {}).keys()
        if str(path)
    }
    extra_paths = {
        str(path)
        for path in (extra_exact_paths or [])
        if str(path)
    }
    if _requires_new_repair_profile(payload):
        # Generation only owns the new runtime branch. Planner and registry are
        # bound to that branch deterministically after the model responds.
        extra_paths = {NEW_REPAIR_PROFILE_SURFACES[2]}
    exact_paths = sorted(extra_paths if restrict_to_extra_paths and extra_paths else source_paths | extra_paths)
    if restrict_to_extra_paths and extra_paths:
        retry["sources"] = {
            path: text
            for path, text in (retry.get("sources") or {}).items()
            if path in extra_paths
        }
    existing_paths = [path for path in exact_paths if (root / path).is_file()]
    new_paths = [
        path for path in exact_paths
        if not (root / path).exists()
        and any(path.startswith(prefix) for prefix in CREATE_PREFIXES)
    ]
    retry["exactAllowedPaths"] = exact_paths
    retry["existingAllowedPaths"] = existing_paths
    retry["newAllowedPaths"] = new_paths
    retry["validationError"] = str(error)[:800]
    retry["rejectedEditIntent"] = [
        {
            "operation": str(edit.get("operation") or ""),
            "find": str(edit.get("find") or "")[:400],
            "replace": str(edit.get("replace") or "")[:900],
            "content": str(edit.get("content") or "")[:900],
        }
        for edit in edits[:MAX_EDITS]
    ]
    requires_new_profile = _requires_new_repair_profile(payload)
    retry["correctionContract"] = {
        "pathMustBeOneOfExactAllowedPaths": True,
        "existingPathsMustUseReplace": True,
        "createOnlyForNewAllowedPaths": True,
        "doNotInventPaths": True,
        "doNotRelocatePaths": True,
        "changeOnlyWhatValidationRejected": not requires_new_profile,
        "preferSingleSmallReplace": True,
        "reuseRejectedIntentWhenValid": True,
        "maxEdits": MAX_EDITS,
        "mustPreserveEvolvesFromStrategy": requires_new_profile,
        "mustUseAllRequiredRepairProfileSurfaces": False,
        "modelEditsRuntimeOnly": requires_new_profile,
        "plannerAndRegistryAutowired": requires_new_profile,
        "requiredRepairProfileSurfaces": (
            list(NEW_REPAIR_PROFILE_SURFACES) if requires_new_profile else []
        ),
    }
    return retry


def _extract_balanced_object(raw: str) -> str:
    start = raw.find("{")
    if start < 0:
        raise ValueError("architecture model output contains no object")
    depth = 0
    in_string = False
    escaped = False
    quote = ""
    for index in range(start, len(raw)):
        char = raw[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                in_string = False
            continue
        if char in {'"', "'"}:
            in_string = True
            quote = char
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return raw[start:index + 1]
    raise ValueError("architecture model output contains an unbalanced object")


def _parse_model_value(value: dict[str, Any]) -> dict[str, Any]:
    raw = str(value["choices"][0]["message"]["content"]).strip()
    if raw.startswith("~~~") or raw.startswith(chr(96) * 3):
        raw = "\n".join(raw.splitlines()[1:-1]).strip()
        if raw.casefold().startswith("json"):
            raw = raw[4:].lstrip()

    candidate = _extract_balanced_object(raw)
    attempts = [candidate]
    no_trailing_commas = re.sub(r",\s*([}\]])", r"\1", candidate)
    if no_trailing_commas != candidate:
        attempts.append(no_trailing_commas)

    for attempt in attempts:
        try:
            parsed = json.loads(attempt)
        except json.JSONDecodeError:
            continue
        if not isinstance(parsed, dict):
            raise ValueError("architecture model output must be object")
        return parsed

    # Qwen occasionally emits a Python-style dict (single quotes) despite the
    # JSON-only instruction. literal_eval parses literals only and never runs
    # arbitrary code; all returned edits are still validated by the allowlist.
    try:
        parsed = ast.literal_eval(no_trailing_commas)
    except (ValueError, SyntaxError) as exc:
        raise ValueError("architecture model output is not valid bounded JSON/object") from exc
    if not isinstance(parsed, dict):
        raise ValueError("architecture model output must be object")
    return parsed


def call_model(endpoint: str, model: str, payload: dict[str, Any]) -> dict[str, Any]:
    # New executable Repair profiles are a mandatory three-surface transaction.
    # Never starve that request down to the generic one-file/minimal fallback.
    if _requires_new_repair_profile(payload):
        try:
            value = _model_request(
                endpoint,
                model,
                _new_repair_profile_payload(payload),
                max_tokens=NEW_PROFILE_MODEL_TOKENS,
                timeout=NEW_PROFILE_MODEL_TIMEOUT_SECONDS,
                compact=True,
            )
            return _parse_model_value(value)
        except (TimeoutError, ValueError) as exc:
            reason = "timeout" if isinstance(exc, TimeoutError) else "invalid-json"
            print(
                f"FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY reason={reason} mode=new-profile-minimal",
                flush=True,
            )
            value = _model_request(
                endpoint,
                model,
                _new_repair_profile_payload(payload, per_surface_limit=1800),
                max_tokens=NEW_PROFILE_RETRY_MODEL_TOKENS,
                timeout=NEW_PROFILE_RETRY_TIMEOUT_SECONDS,
                compact=True,
            )
            return _parse_model_value(value)

    # A genuinely new protocol cannot fit into the legacy recovery-program
    # schema or a short generic architecture response. Give a bounded 7B
    # source-Lego generation slot; the three edits still need real tests.
    if _requires_new_source_family_lego(payload):
        try:
            value = _model_request(
                endpoint, model, _compact_payload(payload),
                max_tokens=SOURCE_FAMILY_MODEL_TOKENS,
                timeout=SOURCE_FAMILY_MODEL_TIMEOUT_SECONDS,
                compact=True,
            )
            return _parse_model_value(value)
        except (TimeoutError, ValueError) as exc:
            reason = "timeout" if isinstance(exc, TimeoutError) else "invalid-json"
            print(
                "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
                f"reason={reason} mode=source-family-lego "
                f"primary_max_tokens={SOURCE_FAMILY_MODEL_TOKENS} "
                f"retry_max_tokens={SOURCE_FAMILY_RETRY_MODEL_TOKENS}",
                flush=True,
            )
            retry = _minimal_payload(payload)
            retry["correctionReason"] = "source-family-generation-format"
            retry["validationError"] = str(exc)[:180]
            retry["correctionContract"] = {
                "mustGenerateNewBrainSourceModule": True,
                "mustWireRealBrainRuntime": True,
                "mustGenerateTwoEpisodeRegression": True,
                "compilerExpandsToThreeEdits": True,
                "mustReturnSourceFamilyProgram": True,
                "mustNotEmitRecoveryProgram": True,
                "providerPublicationAuthority": False,
            }
            value = _model_request(
                endpoint, model, retry,
                max_tokens=SOURCE_FAMILY_RETRY_MODEL_TOKENS,
                timeout=SOURCE_FAMILY_RETRY_TIMEOUT_SECONDS,
                compact=True,
            )
            return _parse_model_value(value)

    # Generic architecture edits remain small and bounded.
    try:
        value = _model_request(
            endpoint,
            model,
            _compact_payload(payload),
            max_tokens=MAX_MODEL_TOKENS,
            timeout=MODEL_TIMEOUT_SECONDS,
            compact=True,
        )
        return _parse_model_value(value)
    except (TimeoutError, ValueError) as exc:
        reason = "timeout" if isinstance(exc, TimeoutError) else "invalid-json"
        print(
            f"FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY reason={reason} mode=minimal",
            flush=True,
        )
        value = _model_request(
            endpoint,
            model,
            _minimal_payload(payload),
            max_tokens=RETRY_MODEL_TOKENS,
            timeout=RETRY_MODEL_TIMEOUT_SECONDS,
            compact=True,
        )
        return _parse_model_value(value)

def _request_corrected_plan(
    endpoint: str,
    model: str,
    correction_payload: dict[str, Any],
) -> dict[str, Any]:
    requires_new_profile = _requires_new_repair_profile(correction_payload)
    source_family = _requires_new_source_family_lego(correction_payload)
    primary_tokens = (
        NEW_PROFILE_MODEL_TOKENS if requires_new_profile
        else SOURCE_FAMILY_CORRECTION_MODEL_TOKENS if source_family
        else VALIDATION_RETRY_MODEL_TOKENS
    )
    primary_timeout = (
        NEW_PROFILE_MODEL_TIMEOUT_SECONDS if requires_new_profile
        else SOURCE_FAMILY_CORRECTION_TIMEOUT_SECONDS if source_family
        else VALIDATION_RETRY_TIMEOUT_SECONDS
    )
    fallback_tokens = (
        NEW_PROFILE_RETRY_MODEL_TOKENS if requires_new_profile
        else SOURCE_FAMILY_CORRECTION_RETRY_MODEL_TOKENS if source_family
        else VALIDATION_FORMAT_RETRY_MODEL_TOKENS
    )
    fallback_timeout = (
        NEW_PROFILE_RETRY_TIMEOUT_SECONDS if requires_new_profile
        else SOURCE_FAMILY_CORRECTION_RETRY_TIMEOUT_SECONDS if source_family
        else VALIDATION_FORMAT_RETRY_TIMEOUT_SECONDS
    )
    try:
        value = _model_request(
            endpoint,
            model,
            correction_payload,
            max_tokens=primary_tokens,
            timeout=primary_timeout,
            compact=True,
        )
        return _parse_model_value(value)
    except (TimeoutError, ValueError) as correction_exc:
        reason = "timeout" if isinstance(correction_exc, TimeoutError) else "invalid-json"
        print(
            "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
            f"reason=corrective-{reason} mode=corrective-format-retry",
            flush=True,
        )
        value = _model_request(
            endpoint,
            model,
            correction_payload,
            max_tokens=fallback_tokens,
            timeout=fallback_timeout,
            compact=True,
        )
        return _parse_model_value(value)



def complete_evolved_profile_wiring(
    edits: list[dict[str, Any]],
    blueprint: dict[str, Any] | None,
    *,
    root: Path = ROOT,
) -> list[dict[str, Any]]:
    """Finish deterministic registration around an LLM-generated runtime branch.

    Qwen's responsibility is the new executable mechanism, not copying
    unrelated registry/planner boilerplate. This reduces a three-surface LLM
    transaction to one actual algorithm edit while retaining the strict
    three-file validator. Anything ambiguous still fails closed.
    """
    blueprint = blueprint if isinstance(blueprint, dict) else {}
    if blueprint.get("requiresNewExecutableRepairProfile") is not True:
        return [dict(row) for row in edits]
    target_id = str(blueprint.get("strategyId") or "").strip()
    parent_id = str(blueprint.get("evolvesFromStrategyId") or "").strip()
    if (
        not re.fullmatch(r"[a-z][a-z0-9_]*_v\d+", target_id)
        or not re.fullmatch(r"[a-z][a-z0-9_]*_v\d+", parent_id)
        or target_id == parent_id
    ):
        return [dict(row) for row in edits]

    result = [dict(row) for row in edits]
    paths = [str(row.get("path") or "") for row in result]
    if any(path not in NEW_REPAIR_PROFILE_SURFACES for path in paths):
        return result
    if len(set(paths)) != len(paths):
        return result
    runtime_path = NEW_REPAIR_PROFILE_SURFACES[2]
    if runtime_path not in paths or len(result) > len(NEW_REPAIR_PROFILE_SURFACES):
        return result

    registry_path, planner_path = NEW_REPAIR_PROFILE_SURFACES[:2]
    if registry_path not in paths:
        source = (root / registry_path).read_text(encoding="utf-8")
        begin = source.find("POST_EXHAUSTION_STRATEGY_PROFILES = {")
        end = source.find("\n}", begin)
        if begin < 0 or end < 0:
            raise ValueError("architecture FORCE registry profile set missing")
        parent_line = f'    "{parent_id}",\n'
        child_line = f'    "{target_id}",\n'
        block = source[begin:end + 1]
        if block.count(parent_line) != 1:
            raise ValueError("architecture FORCE registry parent anchor ambiguous")
        row_start = block.index(parent_line)
        row_end = row_start + len(parent_line)
        find = parent_line
        # The same profile id can legitimately appear in other registries
        # (advisor allowlists, causal maps, etc.). Widen backwards only inside
        # POST_EXHAUSTION_STRATEGY_PROFILES until the replacement anchor is
        # unique in the source, just like the planner autowiring below.
        while source.count(find) != 1 and row_start > 0:
            previous_newline = block.rfind("\n", 0, max(0, row_start - 1))
            next_start = previous_newline + 1
            if next_start >= row_start or row_end - next_start > MAX_FIND:
                break
            row_start = next_start
            find = block[row_start:row_end]
        if len(find) > MAX_FIND or source.count(find) != 1:
            raise ValueError("architecture FORCE registry parent anchor ambiguous")
        result.append({
            "operation": "replace",
            "path": registry_path,
            "find": find,
            "replace": find + child_line,
        })
    if planner_path not in paths:
        source = (root / planner_path).read_text(encoding="utf-8")
        family = PLANNER_FAILURE_BY_REPAIR_SCOPE.get(
            str(blueprint.get("repairScope") or "").strip().casefold()
        )
        if not family:
            raise ValueError("architecture FORCE unknown planner repair scope")
        group = re.search(
            rf"(?ms)^  {re.escape(family)}: \[\n.*?^  \],\n",
            source,
        )
        if group is None:
            raise ValueError("architecture FORCE planner group missing")
        parent_row = re.search(
            rf'(?m)^    \{{ profile: "{re.escape(parent_id)}", method: "[^"]+" \}},\n',
            group.group(0),
        )
        if parent_row is None:
            raise ValueError("architecture FORCE planner parent strategy missing in causal group")
        # Never make the replacement anchor grow with the entire strategy
        # family. Every generated vN previously appended ~93 characters to
        # this prefix, eventually exceeding MAX_FIND=600 and aborting FORCE.
        # Anchor at the exact parent row and widen backwards *within its
        # causal group* only if that row is duplicated elsewhere in the file.
        group_text = group.group(0)
        row_start, row_end = parent_row.span()
        find = group_text[row_start:row_end]
        while source.count(find) != 1 and row_start > 0:
            previous_newline = group_text.rfind("\n", 0, max(0, row_start - 1))
            next_start = previous_newline + 1
            if next_start >= row_start or row_end - next_start > MAX_FIND:
                break
            row_start = next_start
            find = group_text[row_start:row_end]
        new_row = f'    {{ profile: "{target_id}", method: "brain-evolved-executable-transition" }},\n'
        if len(find) > MAX_FIND or source.count(find) != 1:
            raise ValueError("architecture FORCE planner parent edit exceeds bounded unique anchor")
        if group_text.count(f'profile: "{target_id}"') != 0:
            raise ValueError("architecture FORCE planner child strategy already registered")
        result.append({
            "operation": "replace",
            "path": planner_path,
            "find": find,
            "replace": find + new_row,
        })
    return result


def _validated_generated_edits(
    endpoint: str,
    model: str,
    payload: dict[str, Any],
    planned: dict[str, Any],
    *,
    root: Path = ROOT,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Correct invalid 7B executor bodies before edit/transaction validation.

    A 7B may repeat an already installed family member with only numeric
    changes even after model correction. After one corrective attempt, the
    Brain can compose an AST-novel program from the existing typed Lego menu.
    This is architecture-only generation; all materialized and playback
    validation gates remain mandatory and can reject every candidate.
    """
    new_profile = _requires_new_repair_profile(payload)
    source_family = _requires_new_source_family_lego(payload)
    max_corrections = 2 if new_profile else 1 if source_family else 0
    for round_index in range(max_corrections + 1):
        try:
            return planned, _model_edits(planned, payload, root=root)
        except ValueError as error:
            if source_family:
                if round_index >= max_corrections:
                    raise
                print(
                    "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
                    f"reason=source-family-typed-contract round={round_index + 1} "
                    f"error={str(error)[:220]}",
                    flush=True,
                )
                correction = _minimal_payload(payload)
                correction["correctionReason"] = "source-family-typed-contract"
                correction["validationError"] = str(error)[:400]
                rejected_program = (
                    planned.get("sourceFamilyProgram")
                    if isinstance(planned.get("sourceFamilyProgram"), dict) else {}
                )
                if _uses_source_matrix_compiler(payload) and rejected_program:
                    allowed = {"slotPrefix", "declarations", "matrixAxis", "slotOrder", "valuePrefix"}
                    correction["rejectedSourceFamilyProgram"] = {
                        key: rejected_program[key]
                        for key in allowed
                        if key in rejected_program
                    }
                correction["correctionContract"] = {
                    "keepExactRuntimeDecodeAnchor": _source_family_anchor(payload),
                    "neverReplaceFunctionHeader": True,
                    "mustProducePureParserAndExecutableHook": True,
                    "mustReturnSourceFamilyProgram": True,
                    "mustDifferFromRejectedSourceFamilyProgram": bool(
                        correction.get("rejectedSourceFamilyProgram")
                    ),
                    "providerPublicationAuthority": False,
                }
                planned = _request_corrected_plan(endpoint, model, correction)
                continue
            numeric_clone = "numeric-only strategy clone" in str(error).casefold()
            if new_profile and numeric_clone and round_index >= 1:
                fallback = _brain_lego_recovery_fallback(payload, root=root)
                if fallback is not None:
                    print(
                        "FIELD_BRAIN_ARCH_FORCE_LEGO_SELECTION "
                        "strategy=ast-novel program=typed recovery "
                        "model_clones_rejected=true publication=false",
                        flush=True,
                    )
                    return fallback, _model_edits(fallback, payload, root=root)
            if round_index >= max_corrections:
                raise
            print(
                "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
                f"reason=branch-body-validation round={round_index + 1} "
                f"error={str(error)[:200]}",
                flush=True,
            )
            correction_payload = _new_repair_profile_payload(payload, per_surface_limit=1800)
            correction_payload["correctionReason"] = "branch-body-validation"
            correction_payload["validationError"] = str(error)[:400]
            # Do not show Qwen its previous rejected code: it was repeatedly
            # copying the same invalid selector from its correction payload.
            correction_payload["rejectedBodyReason"] = (
                "typed-program-invalid" if "recoveryProgram" in str(error)
                else "selector-owned-by-Brain" if "selector" in str(error).casefold()
                else "invalid-algorithm"
            )
            correction_payload["correctionContract"] = {
                "branchBodyOnly": True,
                "noParentGuardChanges": True,
                "generateActualExecutableAlgorithm": True,
                "noFileEditsOrProviderMutations": True,
                "correctionRound": round_index + 1,
            }
            try:
                planned = _request_corrected_plan(endpoint, model, correction_payload)
            except TimeoutError:
                # The earlier model proposal was demonstrably a numeric clone,
                # and the corrective model failed to return. Reuse Brain's
                # already-verified distinct Lego menu instead of looping on
                # another long 7B timeout. Not an accepted provider repair.
                if new_profile and numeric_clone:
                    fallback = _brain_lego_recovery_fallback(payload, root=root)
                    if fallback is not None:
                        print(
                            "FIELD_BRAIN_ARCH_FORCE_LEGO_SELECTION "
                            "strategy=ast-novel model_timeout=true publication=false",
                            flush=True,
                        )
                        return fallback, _model_edits(fallback, payload, root=root)
                raise
    raise AssertionError("unreachable branch-body recovery")


def _deterministic_brain_scaffold_failure(error: BaseException) -> bool:
    """An LLM cannot repair errors in the Brain-owned autowiring anchors."""
    message = str(error).casefold()
    return any(message.startswith(prefix) for prefix in (
        "architecture force adaptive runtime parent registry anchor ambiguous",
        "architecture force adaptive runtime child registry anchor ambiguous",
        "architecture force adaptive runtime profile registry missing",
        "architecture force registry parent anchor ambiguous",
        "architecture force registry profile set missing",
        "architecture force planner group missing",
        "architecture force planner parent strategy missing in causal group",
        "architecture force planner parent edit exceeds bounded unique anchor",
        "architecture force unknown planner repair scope",
    ))


def validated_model_plan(
    endpoint: str,
    model: str,
    payload: dict[str, Any],
    patterns: list[str],
    *,
    root: Path = ROOT,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    # A stale baseline unit test cannot be fixed by asking the 7B to regenerate
    # an unrelated strategy. Check the pristine Brain before any model calls.
    if _requires_new_repair_profile(payload):
        try:
            validate_materialized_contracts(list(NEW_REPAIR_PROFILE_SURFACES), root=root)
        except ValueError as exc:
            print(
                "FIELD_BRAIN_ARCH_FORCE_OWNER owner=baseline-brain-contract "
                f"model_calls_skipped=true error={str(exc)[:220]}",
                flush=True,
            )
            raise
    planned = call_model(endpoint, model, payload)
    planned, generated_edits = _validated_generated_edits(
        endpoint, model, payload, planned, root=root,
    )
    edits = complete_evolved_profile_wiring(
        generated_edits,
        payload.get("blueprint"),
        root=root,
    )
    validation_payload = payload
    for correction_round in range(0, EDIT_VALIDATION_CORRECTION_ROUNDS + 1):
        edits = _resolve_non_unique_replace_edits(
            edits,
            validation_payload,
            patterns,
            root=root,
        )
        try:
            validate_edits(edits, patterns, root=root)
            break
        except ValueError as exc:
            if correction_round >= EDIT_VALIDATION_CORRECTION_ROUNDS:
                raise
            print(
                "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
                f"reason=edit-validation mode=corrective round={correction_round + 1} "
                f"error={str(exc)[:240]}",
                flush=True,
            )
            exact_paths = [
                str(edit.get("path") or "")
                for edit in edits
                if str(edit.get("path") or "")
                and path_allowed(str(edit.get("path") or ""), patterns)
            ]
            correction_payload = _validation_retry_payload(
                validation_payload,
                exc,
                edits,
                extra_exact_paths=exact_paths,
                root=root,
            )
            correction_payload["correctionReason"] = "edit-validation"
            correction_payload["correctionContract"].update({
                "editValidationCorrectionRound": correction_round + 1,
                "editValidationCorrectionRounds": EDIT_VALIDATION_CORRECTION_ROUNDS,
            })
            planned = _request_corrected_plan(endpoint, model, correction_payload)
            planned, generated_edits = _validated_generated_edits(
                endpoint, model, payload, planned, root=root,
            )
            edits = complete_evolved_profile_wiring(
                generated_edits,
                payload.get("blueprint"),
                root=root,
            )
            validation_payload = correction_payload

    try:
        validate_materialized_edits(
            edits,
            root=root,
            blueprint=payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else None,
        )
        return planned, edits
    except ValueError as exc:
        if _uses_source_matrix_compiler(payload):
            print(
                "FIELD_BRAIN_ARCH_FORCE_OWNER owner=brain-source-compiler "
                f"model_corrections_skipped=true error={str(exc)[:240]}",
                flush=True,
            )
            raise
        if _deterministic_brain_scaffold_failure(exc):
            print(
                "FIELD_BRAIN_ARCH_FORCE_OWNER owner=brain-scaffold "
                f"model_corrections_skipped=true error={str(exc)[:240]}",
                flush=True,
            )
            raise
        current_error: ValueError = exc
        current_edits = edits

    for correction_round in range(1, MATERIALIZED_CORRECTION_ROUNDS + 1):
        print(
            "FIELD_BRAIN_ARCH_FORCE_MODEL_RETRY "
            f"reason=materialized-validation mode=corrective round={correction_round} "
            f"error={str(current_error)[:240]}",
            flush=True,
        )
        validation_text = str(current_error).casefold()
        implementation_failure = (
            _requires_new_repair_profile(payload)
            or "new repair profile" in validation_text
            or "evolved strategy" in validation_text
        )
        exact_paths = (
            [NEW_REPAIR_PROFILE_SURFACES[2]]
            if implementation_failure
            else [
                str(edit.get("path") or "")
                for edit in current_edits
                if str(edit.get("path") or "")
                and path_allowed(str(edit.get("path") or ""), patterns)
            ]
        )
        correction_payload = _validation_retry_payload(
            payload,
            current_error,
            current_edits,
            extra_exact_paths=exact_paths,
            restrict_to_extra_paths=True,
            root=root,
        )
        candidate_sources = getattr(current_error, "candidate_sources", {})
        baseline_sources = getattr(current_error, "baseline_sources", {})
        if isinstance(candidate_sources, dict) and candidate_sources:
            correction_payload["materializedFailureSources"] = candidate_sources
        if isinstance(baseline_sources, dict) and baseline_sources:
            correction_payload["materializedBaselineSources"] = baseline_sources
        validation_text = str(current_error).casefold()
        syntax_failure = any(marker in validation_text for marker in (
            "syntax validation failed",
            "json validation failed",
            "javascript validation failed",
        ))
        correction_payload["correctionReason"] = (
            "materialized-repair-profile-wiring"
            if implementation_failure
            else "materialized-syntax-validation"
            if syntax_failure
            else "materialized-source-validation"
        )
        correction_payload["correctionContract"].update({
            "mustPassMaterializedSyntaxValidation": True,
            "mustPassMaterializedContractValidation": True,
            "doNotRepeatRejectedReplacement": True,
            "useMaterializedFailureSources": bool(candidate_sources),
            "useMaterializedBaselineSources": bool(baseline_sources),
            "materializedCorrectionRound": correction_round,
            "materializedCorrectionRounds": MATERIALIZED_CORRECTION_ROUNDS,
            "syntaxRepairOnly": syntax_failure,
            "preserveValidatedIntent": syntax_failure,
            "doNotConcatenateCandidateAndBaseline": syntax_failure,
            "doNotDuplicateSurroundingTokens": syntax_failure,
            "mustWireNewRepairProfile": implementation_failure,
            "requiredRepairProfileSurfaces": (
                list(NEW_REPAIR_PROFILE_SURFACES) if implementation_failure else []
            ),
            "newStrategyId": (
                str((payload.get("blueprint") or {}).get("strategyId") or "")
                if implementation_failure else ""
            ),
        })

        corrected = _request_corrected_plan(endpoint, model, correction_payload)
        corrected, corrected_edits = _validated_generated_edits(
            endpoint, model, payload, corrected, root=root,
        )
        corrected_edits = _resolve_non_unique_replace_edits(
            corrected_edits,
            correction_payload,
            patterns,
            root=root,
        )
        corrected_edits = _rebase_candidate_relative_replace_edits(
            corrected_edits,
            current_edits,
            patterns,
            root=root,
        )
        corrected_edits = complete_evolved_profile_wiring(
            corrected_edits,
            payload.get("blueprint"),
            root=root,
        )
        try:
            validate_edits(corrected_edits, patterns, root=root)
            validate_materialized_edits(
                corrected_edits,
                root=root,
                blueprint=payload.get("blueprint") if isinstance(payload.get("blueprint"), dict) else None,
            )
            return corrected, corrected_edits
        except ValueError as correction_error:
            if _uses_source_matrix_compiler(payload):
                print(
                    "FIELD_BRAIN_ARCH_FORCE_OWNER owner=brain-source-compiler "
                    f"model_corrections_skipped=true error={str(correction_error)[:240]}",
                    flush=True,
                )
                raise
            if _deterministic_brain_scaffold_failure(correction_error):
                print(
                    "FIELD_BRAIN_ARCH_FORCE_OWNER owner=brain-scaffold "
                    f"model_corrections_skipped=true error={str(correction_error)[:240]}",
                    flush=True,
                )
                raise
            current_error = correction_error
            current_edits = corrected_edits

    raise current_error


def _compile_existing_repair_primitive_evolution(
    blueprint: dict[str, Any], *, root: Path = ROOT,
) -> list[dict[str, Any]]:
    """Compile the evidence-selected player-path primitive into exact bytes."""
    if not _requires_existing_repair_primitive_evolution(blueprint):
        raise ValueError("unsupported existing Repair primitive evolution")
    runtime = (root / EXISTING_PRIMITIVE_RUNTIME_PATH).read_text(encoding="utf-8")
    test = (root / EXISTING_PRIMITIVE_TEST_PATH).read_text(encoding="utf-8")

    runtime_find = EXISTING_PRIMITIVE_RUNTIME_FIND
    runtime_replace = EXISTING_PRIMITIVE_RUNTIME_REPLACE
    test_find = EXISTING_PRIMITIVE_TEST_FIND
    test_replace = EXISTING_PRIMITIVE_TEST_REPLACE
    counter_find = EXISTING_PRIMITIVE_COUNTER_FIND
    counter_replace = EXISTING_PRIMITIVE_COUNTER_REPLACE

    for source, needle, label in (
        (runtime, runtime_find, "runtime media-intent anchor"),
        (test, test_find, "player-path execution assertion"),
        (test, counter_find, "player-path causal counter assertion"),
    ):
        if source.count(needle) != 1:
            raise ValueError(f"existing Repair primitive compiler lost exact {label}")

    edits = [
        {
            "operation": "replace",
            "path": EXISTING_PRIMITIVE_RUNTIME_PATH,
            "find": runtime_find,
            "replace": runtime_replace,
        },
        {
            "operation": "replace",
            "path": EXISTING_PRIMITIVE_TEST_PATH,
            "find": test_find,
            "replace": test_replace,
        },
        {
            "operation": "replace",
            "path": EXISTING_PRIMITIVE_TEST_PATH,
            "find": counter_find,
            "replace": counter_replace,
        },
    ]
    if any(
        len(str(edit.get("find") or "")) > MAX_FIND
        or len(str(edit.get("replace") or "")) > MAX_REPLACE
        for edit in edits
    ):
        raise ValueError("existing Repair primitive compiler exceeded edit bounds")
    return edits


def _program_provenance(
    planned: dict[str, Any], blueprint: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist non-sensitive program/diff fingerprints, never private media."""
    if _requires_existing_repair_primitive_evolution(blueprint or {}):
        program = planned.get("primitiveProgram")
        if not isinstance(program, dict):
            raise ValueError("existing Repair primitive provenance missing typed program")
        encoded = json.dumps(program, sort_keys=True, separators=(",", ":"))
        return {
            "generatorFormat": "existing-repair-primitive-typed-compiler",
            "primitiveCompilerContract": EXISTING_PRIMITIVE_COMPILER_CONTRACT,
            "programFingerprint": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "existingRepairPrimitiveEvolution": True,
            "providerMutationAuthority": False,
            "nativePlaybackAuthority": False,
            "priorOnlyUntilAppliedPlayback": True,
        }
    if _requires_new_source_family_lego(blueprint or {}):
        if isinstance(planned.get("sourceFamilyProgram"), dict):
            edits = _model_edits(planned, {"blueprint": blueprint or {}})
        else:
            # Offline historical --response-file fixture only; the live model
            # path has already rejected legacy edits in _model_edits.
            edits = [
                dict(row) for row in (planned.get("edits") or [])
                if isinstance(row, dict)
            ]
        descriptors = [
            {
                "operation": str(row.get("operation") or ""),
                "path": str(row.get("path") or ""),
                "contentSha256": hashlib.sha256(
                    str(row.get("replace") or row.get("content") or "").encode("utf-8")
                ).hexdigest(),
            }
            for row in edits
        ]
        encoded = json.dumps(descriptors, sort_keys=True, separators=(",", ":"))
        return {
            "generatorFormat": (
                "source-family-brain-typed-compiler"
                if isinstance(planned.get("sourceFamilyProgram"), dict)
                else "source-family-brain-allowlisted-edits"
            ),
            "programFingerprint": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "editCount": len(descriptors),
            "editDescriptors": descriptors,
            "generatedSourceFamilyLego": True,
            "providerMutationAuthority": False,
            "nativePlaybackAuthority": False,
            "priorOnlyUntilAppliedPlayback": True,
        }
    program = planned.get("recoveryProgram")
    if isinstance(program, dict):
        compile_recovery_program(program)
        encoded = json.dumps(program, sort_keys=True, separators=(",", ":"))
        return {
            "generatorFormat": (
                "typed-brain-causal-lego-selection"
                if planned.get("generatorOrigin") == "brain-causal-lego-novelty-fallback"
                else "typed-recovery-program"
            ),
            "strategyProgram": program,
            "programFingerprint": hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
            "priorOnlyUntilAppliedPlayback": True,
        }
    return {
        "generatorFormat": "legacy-branch-body" if isinstance(planned.get("branchBody"), str)
        else "allowlisted-edits",
        "priorOnlyUntilAppliedPlayback": True,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--proposal", type=Path, required=True)
    p.add_argument("--target-provider", default="", help="Optional exact provider ID for fail-closed FORCE selection")
    p.add_argument("--self-config", type=Path, required=True)
    p.add_argument("--endpoint", default="http://127.0.0.1:8080")
    p.add_argument("--model", default="qwen2.5-coder-3b")
    p.add_argument("--response-file", type=Path)
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--apply", action="store_true")
    a = p.parse_args()

    proposal = load(a.proposal)
    config = load(a.self_config)
    force = config.get("forceArchitecture") if isinstance(config.get("forceArchitecture"), dict) else {}
    if force.get("enabled") is not True:
        raise SystemExit("architecture FORCE disabled")
    blueprint = select_blueprint(proposal, target_provider=a.target_provider)
    patterns = allowed_patterns(config)
    payload = {
        "blueprint": blueprint,
        "architectureLayers": proposal.get("architectureLayers") or [],
        "allowedPaths": patterns,
        "sources": source_context(blueprint, patterns),
        "contract": {
            "providerPublicationAuthority": False,
            "productionProviderWritesAllowed": False,
            "requireExecutableDiff": True,
            "requireTargetedTests": True,
        },
    }
    if _requires_existing_repair_primitive_evolution(blueprint):
        if a.response_file:
            raise SystemExit(
                "existing Repair primitive evolution is deterministic; response-file forbidden"
            )
        planned = {
            "primitiveProgram": {
                "contract": EXISTING_PRIMITIVE_COMPILER_CONTRACT,
                "strategyId": "player_response_continuation_v1",
                "causalEvidence": copy.deepcopy(blueprint.get("causalEvidence") or {}),
            }
        }
        edits = _compile_existing_repair_primitive_evolution(blueprint)
        validate_edits(edits, patterns)
        validate_materialized_edits(edits, blueprint=blueprint)
    elif a.response_file:
        planned = load(a.response_file)
        if (isinstance(planned.get("recoveryProgram"), dict)
                or isinstance(planned.get("branchBody"), str)
                or isinstance(planned.get("sourceFamilyProgram"), dict)):
            edits = _model_edits(planned, payload)
        else:
            # Preserve strict legacy approved-edit replay while typed Lego
            # programs become the default for all new 7B generations.
            edits = [dict(x) for x in planned.get("edits") or [] if isinstance(x, dict)]
        edits = complete_evolved_profile_wiring(edits, blueprint)
        validate_edits(edits, patterns)
        validate_materialized_edits(edits, blueprint=blueprint)
    else:
        planned, edits = validated_model_plan(
            a.endpoint,
            a.model,
            payload,
            patterns,
        )
    changed = apply_edits(edits, blueprint=blueprint) if a.apply else [str(x.get("path") or "") for x in edits]
    changed = list(dict.fromkeys(changed))
    report = {
        "schemaVersion": 1,
        "strategyId": blueprint.get("strategyId"),
        "targetLayer": blueprint.get("targetLayer"),
        "changedFiles": changed,
        "editCount": len(edits),
        "applied": bool(a.apply),
        "targetProvider": a.target_provider.strip().casefold(),
        "materializedSha256": {
            path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            for path in changed
        } if a.apply else {},
        "providerPublicationAuthority": False,
        "productionProviderWritesAllowed": False,
        "requiresTargetedTests": True,
        "requiresRequiredCi": True,
        **_program_provenance(planned, blueprint),
    }
    a.report.parent.mkdir(parents=True, exist_ok=True)
    a.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_ARCH_FORCE_MATERIALIZED edits=%d files=%s" % (len(edits), ",".join(changed)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

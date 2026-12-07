#!/usr/bin/env python3
"""Real typed Brain compiler -> rematerialized executable -> local replay.

All source inputs and observations are synthetic, local and explicitly known.
This is NOT LLM output, a provider repair, a media test, or release authority.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPILER = ROOT / "scripts/brain_force_strategy_program.py"
spec = importlib.util.spec_from_file_location("brain_typed_compiler", COMPILER)
assert spec is not None and spec.loader is not None
brain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brain)

BASE_PROGRAM = """search_paths = _unique_routes(configured_search, learned_search, limit=16)
direct_paths = _unique_routes(configured_direct, learned_direct, limit=16)
request_recipes = _unique_request_recipes(current_request_recipes, provider_request_recipes, limit=16)
"""
BEGIN = "# BEGIN_TYPED_BRAIN\n"
END = "# END_TYPED_BRAIN\n"
SOURCE = '''
import json
import sys

def _unique_routes(*values, limit=16):
    result = []
    for value in values:
        for route in value:
            if route not in result and len(result) < limit:
                result.append(route)
    return result

def _unique_request_recipes(*values, limit=16):
    return _unique_routes(*values, limit=limit)

def _route_role(route):
    return "player" if "play" in route else "source"

TERMINAL_MEDIA_ROLES = {"player", "source"}
def _owned_transition_prefixes(values, limit=16):
    return _unique_routes(values, limit=limit)

def positive_program_routes(provider_id):
    return []

fixtures = {
    "owned-movie": {"route": "/controlled/catalogue", "media": "movie"},
    "owned-series": {"route": "/controlled/catalogue", "media": "tv"},
    "unrelated": {"route": "/controlled/unrelated", "media": "movie"},
}
fixture = fixtures[sys.argv[1]]
provider_id = "controlled-test"
configured_search = ["/historical/nonmatching"]
learned_search = []
peer_search = ["/controlled/catalogue"]
generic_search = []
configured_direct = ["/historical/player"]
learned_direct = []
peer_direct = []
positive_request_recipes = []
current_request_recipes = []
provider_request_recipes = []
historical_provider_request_recipes = []
peer_request_recipes = []
''' + BEGIN + BASE_PROGRAM + END + '''
matching = fixture["route"] in search_paths
print(json.dumps({
    "fixture": sys.argv[1],
    "media": fixture["media"],
    "matched": matching,
    "searched": len(search_paths),
    "generated": "second_order_role_preferences" in globals(),
}, sort_keys=True))
'''

PROGRAM = {
    "searchSources": ["configured", "peer"],
    "directSources": ["configured", "learned"],
    "requestSources": ["current", "provider"],
    "roleOrder": ["source", "player", "api", "detail"],
    "transitionMode": "owned-direct",
    "terminalRoleFilter": False,
    "budgets": {"search": 16, "direct": 16, "requests": 16, "transitions": 16},
}

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def check(path: Path, fixture: str) -> dict:
    run = subprocess.run(
        [sys.executable, "-I", str(path), fixture],
        text=True, capture_output=True, timeout=10,
    )
    assert run.returncode == 0, (fixture, run.stderr)
    return json.loads(run.stdout)

def main() -> None:
    assert SOURCE.count(BEGIN) == SOURCE.count(END) == 1
    assert SOURCE.count(BASE_PROGRAM) == 1
    compiled = brain.compile_recovery_program(PROGRAM)
    assert compiled == brain.compile_recovery_program(dict(PROGRAM)), "nondeterministic compiler"
    assert compiled != BASE_PROGRAM
    assert "peer_search" in compiled
    assert len(compiled) <= 4200
    import ast
    ast.parse("if True:\n" + "".join("    " + line + "\n" for line in compiled.splitlines()))
    mutated = SOURCE.replace(BASE_PROGRAM, compiled, 1)
    assert mutated != SOURCE
    assert mutated.replace(compiled, BASE_PROGRAM, 1) == SOURCE, "unexpected source mutation"

    with tempfile.TemporaryDirectory(prefix="controlled-brain-replay-") as directory:
        root = Path(directory)
        before = root / "controlled_before.py"
        after = root / "controlled_after.py"
        before.write_bytes(SOURCE.encode("utf-8"))
        after.write_bytes(mutated.encode("utf-8"))
        before_sha = digest(before.read_bytes())
        after_sha = digest(after.read_bytes())
        assert before_sha != after_sha
        assert after.read_bytes().decode("utf-8") == mutated

        original = {key: check(before, key) for key in ("owned-movie", "owned-series", "unrelated")}
        corrected = {key: check(after, key) for key in ("owned-movie", "owned-series", "unrelated")}
        assert all(not row["matched"] for row in original.values())
        assert corrected["owned-movie"]["matched"] and corrected["owned-series"]["matched"]
        assert corrected["owned-movie"]["generated"] and corrected["owned-series"]["generated"]
        assert corrected["owned-movie"]["media"] == "movie"
        assert corrected["owned-series"]["media"] == "tv"
        assert corrected["unrelated"]["matched"] is False, "wrong fixture accepted"
        assert corrected["unrelated"]["generated"] is True

        # A compiler input is not proof: invalid and implementation-identical
        # blueprints must remain rejected.
        invalid = dict(PROGRAM)
        invalid["searchSources"] = ["peer", "peer"]
        try:
            brain.compile_recovery_program(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid duplicated strategy accepted")
        invalid = {**PROGRAM, "searchSources": ["configured"], "transitionMode": "none"}
        try:
            brain.compile_recovery_program(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError("tautological strategy accepted")

        record = {
            "scope": "controlled_local_only",
            "generator": "production_brain_typed_recovery_compiler",
            "modelGeneratedBlueprint": False,
            "networkRequests": 0,
            "providerChanges": 0,
            "beforeSha256": before_sha,
            "afterSha256": after_sha,
            "compiledProgramSha256": digest(compiled.encode("utf-8")),
            "beforePassingFixtures": sum(v["matched"] for v in original.values()),
            "afterPassingFixtures": sum(v["matched"] for v in corrected.values()),
            "siblingFixes": 2,
            "wrongFixtureRejected": True,
            "compiled": True,
            "rematerialized": True,
            "replayedOnNewBytes": True,
            "newProductionRepairs": 0,
            "nativeClientTested": False,
            "publicationAuthority": False,
        }
        report = root / "controlled-experiment.json"
        report.write_text(json.dumps(record, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        assert json.loads(report.read_text()) == record
        print("FIELD_BRAIN_CONTROLLED_CLOSED_LOOP " + json.dumps(record, sort_keys=True))

if __name__ == "__main__":
    main()

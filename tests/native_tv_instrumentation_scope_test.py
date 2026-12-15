#!/usr/bin/env python3
"""The targeted official NuvioTV lab only executes the exact generated corpus class.

The native client, Gradle task, provider JS and all NiakVIO corpus test methods
remain unchanged. This test exercises the actual bash selector branches.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "scripts/run_native_corpus_tv_suite.sh"
FALLBACK = ROOT / "scripts/run_native_catalog_fallback_tv.sh"
GENERATED = ROOT / "scripts/prepare_native_corpus_validation.py"
PLAYER = ROOT / "scripts/native_player_diagnostics_codegen.py"
PROPERTY = (
    "-Pandroid.testInstrumentationRunnerArguments.class="
    "com.nuvio.tv.core.plugin.NiakvioNativeCorpusTvTest"
)

# Only the generated NiakVIO class, never a user-defined test class string.
source = GENERATED.read_text(encoding="utf-8")
assert 'package = "com.nuvio.tv.core.plugin"' in source
assert 'klass = "NiakvioNativeCorpusTvTest"' in source
assert "class {klass}" in source
assert "selectedFixtureAcrossEveryProvider()" in source
assert "    @Test" in source
assert "TEST_ANCHOR = \"    @Test\\n\"" in PLAYER.read_text(encoding="utf-8")


def selection(path: Path, *, provider: str, targeted: bool) -> tuple[str, list[str]]:
    code = path.read_text(encoding="utf-8")
    # Use the same exact class selector consumed by the production shell.
    first = code.index("GRADLE_TEST_CLASS_ARGS=()")
    command = 'timeout --signal=TERM --kill-after=2m "${ROUTE_TIMEOUT_MINUTES}m" "$TV_ROOT/gradlew" -p "$TV_ROOT" :app:connectedFullDebugAndroidTest "${GRADLE_TEST_CLASS_ARGS[@]}"'
    assert command in code, path
    assert code.count(":app:connectedFullDebugAndroidTest") == 1, path
    # The selector must be before the ONLY Gradle invocation.
    assert first < code.index(":app:connectedFullDebugAndroidTest"), path
    # Fallback has one space before timeout, the main suite has two. Match
    # the executable task boundary, not a hardcoded indentation width: a
    # later command must never leak into the isolated Bash selector test.
    boundary = re.search(r"(?m)^[ \\t]*timeout --signal=TERM --kill-after=2m ", code[first:])
    assert boundary is not None, path
    select = code[first:first + boundary.start()]
    env = dict(os.environ, TARGET_PROVIDER=provider, TARGETED=str(targeted).lower())
    run = subprocess.run(
        ["bash", "-c",
         "set -euo pipefail\n" + select
         + '\nif (( ${#GRADLE_TEST_CLASS_ARGS[@]} > 0 )); then printf "SELECTED=%s\\n" "${GRADLE_TEST_CLASS_ARGS[@]}"; fi'],
        env=env, cwd=ROOT, text=True, capture_output=True, check=True,
    )
    lines = run.stdout.splitlines()
    scope = [value for value in lines if value.startswith("FIELD_NATIVE_TV_INSTRUMENTATION_SCOPE ")]
    args = [value.partition("=")[2] for value in lines if value.startswith("SELECTED=")]
    assert len(scope) == 1, run.stdout
    assert "official_client_unmodified=true" in scope[0]
    assert "full_niakvio_test_class=true" in scope[0]
    return scope[0], args


for path in (MAIN, FALLBACK):
    subprocess.run(["bash", "-n", str(path)], cwd=ROOT, check=True)

for provider in ("purstream", "webflix", "mugiwarastream", "neko-sama"):
    scope, args = selection(MAIN, provider=provider, targeted=True)
    assert args == [PROPERTY], (provider, args)
    assert "class_only=true" in scope, (provider, scope)

for provider in ("", "all", "fixture", "declared-type"):
    scope, args = selection(MAIN, provider=provider, targeted=False)
    assert args == [], (provider, args)
    assert "class_only=false" in scope, (provider, scope)

scope, args = selection(FALLBACK, provider="purstream", targeted=True)
assert args == [PROPERTY] and "class_only=true" in scope
for provider in ("", "all", "fixture", "declared-type", "purstream"):
    scope, args = selection(FALLBACK, provider=provider, targeted=False)
    assert args == [] and "class_only=false" in scope, (provider, scope)

print(
    "NATIVE_TV_INSTRUMENTATION_SCOPE_OK targeted_generated_class_only=true "
    "full_baseline_unchanged=true upstream_tests_not_run_on_targeted=true "
    "native_playback_proof=false"
)

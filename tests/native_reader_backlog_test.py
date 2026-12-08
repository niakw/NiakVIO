#!/usr/bin/env python3
from __future__ import annotations

import json
import importlib.util
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MERGE = ROOT / "scripts/merge_native_reader_backlog.py"
SYNC = ROOT / ".github/workflows/native-reader-learning-sync.yml"
CANONICAL = ROOT / ".github/workflows/canonical-media-types.yml"

# A native QuickJS zero-result or exception is an unresolved client/provider
# differential, not proof that a provider JS patch should be accepted.
spec = importlib.util.spec_from_file_location("native_backlog", MERGE)
assert spec and spec.loader
native_backlog = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native_backlog)
for failure in (
    "native_quickjs_zero_stream",
    "native_quickjs_exception",
    "native_quickjs_missing_export",
):
    contract = native_backlog.classification(failure)
    assert contract["layer"] == "client_provider_execution_unresolved"
    assert contract["providerJsMutationAllowed"] is False
    assert contract["externalCandidate"] is False



def backlog_of(state: dict) -> dict:
    memory = state.get("nativeReaderRepairMemory") if isinstance(state.get("nativeReaderRepairMemory"), dict) else {}
    backlog = memory.get("readerBacklog") if isinstance(memory.get("readerBacklog"), dict) else {}
    return backlog


def run_merge(
    state: Path,
    root: Path,
    run_id: str,
    output: Path,
    md_in: Path,
    md_out: Path,
    previous: Path | None = None,
) -> dict:
    command = [
        "python3", str(MERGE),
        "--state", str(state),
        "--diagnostics-root", str(root),
        "--run-id", run_id,
        "--output", str(output),
        "--markdown-input", str(md_in),
        "--markdown-output", str(md_out),
    ]
    if previous is not None:
        command.extend(["--previous-state", str(previous)])
    run = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    assert run.returncode == 0, run.stdout + run.stderr
    assert "FIELD_NATIVE_READER_BACKLOG" in run.stdout, run.stdout
    return json.loads(output.read_text(encoding="utf-8"))


sync_text = SYNC.read_text(encoding="utf-8")
canonical_text = CANONICAL.read_text(encoding="utf-8")
# Full reader evidence remains manually importable by exact run. Targeted native
# client diagnostics are additionally imported automatically from the trusted
# main-only Device Corpus workflow so one-off transport/player evidence is not lost.
assert "workflow_dispatch:" in sync_text
assert "Exact completed native reader run ID to import manually" in sync_text
assert "workflow_run:" in sync_text
assert 'workflows: ["NATIVE - Device Corpus Tests"]' in sync_text
assert "github.event.workflow_run.head_repository.full_name == github.repository" in sync_text
assert "github.event.workflow_run.head_branch == 'main'" in sync_text
assert '"native-tv-full-$RUN_ID"' in sync_text
assert '"native-mobile-android-full-$RUN_ID"' in sync_text
assert '"native-mobile-ios-full-$RUN_ID"' in sync_text
assert '"native-desktop-full-*-$RUN_ID"' in sync_text
assert '"native-corpus-*-$RUN_ID"' in sync_text
assert "steps.diagnoses.outputs.has_diagnostics == 'true'" in sync_text
assert "merge_native_reader_backlog.py" in sync_text
assert "--previous-state reader-learning-input/latest.json" in sync_text
assert "--state reader-learning-output/latest.json" in sync_text
assert "--output reader-learning-output/latest.json" in sync_text
assert "native-reader-backlog.json" not in sync_text
assert "native-reader-backlog.md" not in sync_text
assert "--diagnostics-root reader-learning-input/diagnostics" in sync_text
assert 'gh run download "$RUN_ID" --pattern' in sync_text
assert "brain-learning/proposals" in sync_text
# Exact native reader imports must preserve the branch-owned dispatch ledger
# and guidance. Resetting from main with a force push would erase both.
assert 'git fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"' in sync_text
assert 'git switch -C "$BRANCH" "refs/remotes/origin/$BRANCH"' in sync_text
assert 'git switch -C "$BRANCH" main' not in sync_text
assert 'git push --force-with-lease' not in sync_text
assert 'git push origin HEAD:"$BRANCH"' in sync_text
assert sync_text.index('git show "refs/remotes/origin/$BRANCH:engine_v2/learning/latest.json"') < sync_text.index('git switch -C "$BRANCH" "refs/remotes/origin/$BRANCH"')
assert sync_text.count('python3 scripts/merge_native_reader_backlog.py') == 2
assert sync_text.count('python3 scripts/merge_native_reader_learning_failures.py') == 2
assert sync_text.index('git fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"') < sync_text.rindex('git push origin HEAD:"$BRANCH"')
# A rejected non-force push is a concurrent Learning write, not proof that
# the native diagnosis has been persisted. Replay the exact run's merge against
# the fresh remote snapshot and never erase other writers' guidance/ledger.
writer_step = sync_text.split("      - name: Update the single Brain memory branch", 1)[1]
assert 'TRUSTED_MAIN="$(git rev-parse HEAD)"' in writer_step
assert "for attempt in 1 2 3 4 5 6; do" in writer_step
assert 'git switch --detach "$TRUSTED_MAIN"' in writer_step
assert 'if git push origin HEAD:"$BRANCH"; then' in writer_step
assert 'if [ "$attempt" -eq 6 ]; then' in writer_step
assert "FIELD_NATIVE_READER_MEMORY_SYNC concurrent_write=true" in writer_step
# The previous real native corpus 47984143900 imported 40 diagnostics
# and successfully pushed the sanitized Learning branch, but an orphaned
# trailing 'fi' made the workflow red *after* publication. Static substring
# checks missed it. Parse the actual Bash step, not a rewritten mock body.
import textwrap
writer_script = writer_step.split("        run: |\\n", 1)[1]
writer_script = textwrap.dedent(writer_script)
syntax = subprocess.run(
    ["bash", "-n"], input=writer_script, text=True, capture_output=True,
)
assert syntax.returncode == 0, (syntax.stdout, syntax.stderr)

assert writer_step.index('git switch --detach "$TRUSTED_MAIN"') < writer_step.index('git fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"')
assert writer_step.index('git fetch --quiet origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"') < writer_step.index('python3 scripts/merge_native_reader_backlog.py')
assert writer_step.index('python3 scripts/merge_native_reader_learning_failures.py') < writer_step.index('git switch -C "$BRANCH" "refs/remotes/origin/$BRANCH"')
assert writer_step.index('git switch -C "$BRANCH" "refs/remotes/origin/$BRANCH"') < writer_step.index('if git push origin HEAD:"$BRANCH"; then')
assert "find reader-learning-input/diagnostics -type f -name '*brain.json'" in sync_text
assert "merge_native_reader_backlog.py" in canonical_text
assert "tests/native_reader_backlog_test.py" in canonical_text
assert "Validate automatic native reader bug backlog" in canonical_text

with tempfile.TemporaryDirectory(dir=ROOT) as tmp_raw:
    tmp = Path(tmp_raw)
    state = tmp / "state.json"
    state.write_text(json.dumps({
        "publicationAllowed": False,
        "productionWritesAllowed": False,
        "proposals": [],
        "nativeReaderRepairMemory": {"schemaVersion": 1, "entries": [], "importedRunIds": []},
    }), encoding="utf-8")
    md = tmp / "latest.md"
    md.write_text("# NiakVIO Brain Learning\n", encoding="utf-8")
    evidence = tmp / "evidence"
    evidence.mkdir()
    diag = evidence / "tv-route-sinners-2025-brain.json"

    first_diag = {
        "generatedAt": "2026-08-19T17:00:00Z",
        "evidenceComplete": True,
        "readerObserved": 3,
        "readerFailures": 2,
        "providerLoadObservedFailures": 1,
        "observations": [
            {
                "provider": "moviesdrive", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "routeMode": "declared", "failureClass": "playback_http_access",
            },
            {
                "provider": "videasy", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "routeMode": "declared", "failureClass": "healthy",
            },
            {
                "provider": "anime-sama", "client": "tv", "fixture": "jujutsu-kaisen-s01e01",
                "requestType": "tv", "routeMode": "capability_probe", "failureClass": "playback_parser",
            },
        ],
        "providerLoadIssues": [
            {
                "provider": "goated", "client": "tv", "fixture": "sinners-2025",
                "failureClass": "provider_repository_load_error", "layer": "repository",
                "reason": "https://unsafe.example/signed?token=secret",
            }
        ],
        "plans": [
            {
                "provider": "moviesdrive", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "failureClass": "playback_http_access",
                "hypotheses": [{"id": "replay-native-request-context"}],
            }
        ],
        "providerOutcomes": [],
    }
    diag.write_text(json.dumps(first_diag), encoding="utf-8")

    first_out = tmp / "first.json"
    first_md = tmp / "first.md"
    first = run_merge(state, evidence, "100", first_out, md, first_md)
    backlog = backlog_of(first)
    assert backlog["openCount"] == 2, backlog
    assert backlog["resolvedCount"] == 0, backlog
    assert backlog["externalCandidateOpenCount"] == 1, backlog
    assert backlog["importedRunIds"] == ["100"], backlog
    assert len(backlog["importedEvidenceIds"]) == 1, backlog
    assert all(row["providerId"] != "anime-sama" for row in backlog["entries"]), backlog["entries"]

    movie = next(row for row in backlog["entries"] if row["providerId"] == "moviesdrive")
    assert movie["failureClass"] == "playback_http_access"
    assert movie["scope"] == "external_or_context"
    assert movie["externalCandidate"] is True
    assert movie["providerJsMutationAllowed"] is False
    assert movie["hypotheses"] == ["replay-native-request-context"]

    load = next(row for row in backlog["entries"] if row["providerId"] == "goated")
    assert load["requestType"] == "repository"
    assert load["providerJsMutationAllowed"] is False
    assert "http" not in json.dumps(load).lower(), load

    # Exact same diagnosis artifact is idempotent.
    duplicate_out = tmp / "duplicate.json"
    duplicate_md = tmp / "duplicate.md"
    duplicate = run_merge(first_out, evidence, "100", duplicate_out, first_md, duplicate_md)
    duplicate_backlog = backlog_of(duplicate)
    assert duplicate_backlog["importedRunIds"] == ["100"], duplicate_backlog
    assert next(row for row in duplicate_backlog["entries"] if row["providerId"] == "moviesdrive")["occurrences"] == 1

    # Simulate a repair-memory merger rebuilding nativeReaderRepairMemory without
    # carrying readerBacklog. --previous-state must recover it before new evidence.
    rebuilt = tmp / "rebuilt.json"
    rebuilt_payload = json.loads(duplicate_out.read_text(encoding="utf-8"))
    rebuilt_payload["nativeReaderRepairMemory"] = {
        "schemaVersion": 1,
        "entries": [{"providerId": "moviesdrive", "fixture": "sinners-2025", "failureClass": "playback_http_access", "skill": "x"}],
        "importedRunIds": ["100"],
    }
    rebuilt.write_text(json.dumps(rebuilt_payload), encoding="utf-8")

    second_diag = {
        "generatedAt": "2026-08-19T17:30:00Z",
        "evidenceComplete": True,
        "readerObserved": 3,
        "readerFailures": 1,
        "providerLoadObservedFailures": 0,
        "observations": [
            {
                "provider": "moviesdrive", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "routeMode": "declared", "failureClass": "healthy",
            },
            {
                "provider": "goated", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "routeMode": "declared", "failureClass": "healthy",
            },
            {
                "provider": "videasy", "client": "tv", "fixture": "sinners-2025",
                "requestType": "movie", "routeMode": "declared", "failureClass": "playback_parser",
            },
        ],
        "providerLoadIssues": [],
        "plans": [],
        "providerOutcomes": [],
    }
    diag.write_text(json.dumps(second_diag), encoding="utf-8")
    second_out = tmp / "second.json"
    second_md = tmp / "second.md"
    second = run_merge(rebuilt, evidence, "102", second_out, duplicate_md, second_md, previous=duplicate_out)
    second_backlog = backlog_of(second)
    assert second["nativeReaderRepairMemory"]["entries"][0]["skill"] == "x"
    assert second_backlog["importedRunIds"] == ["100", "102"], second_backlog
    assert len(second_backlog["importedEvidenceIds"]) == 2, second_backlog
    assert second_backlog["openCount"] == 1, second_backlog
    assert second_backlog["resolvedCount"] == 2, second_backlog
    assert next(row for row in second_backlog["entries"] if row["providerId"] == "moviesdrive")["status"] == "resolved"
    assert next(row for row in second_backlog["entries"] if row["providerId"] == "goated")["status"] == "resolved"
    parser = next(row for row in second_backlog["entries"] if row["providerId"] == "videasy" and row["failureClass"] == "playback_parser")
    assert parser["status"] == "open" and parser["providerJsMutationAllowed"] is True, parser
    assert "Native reader bug backlog" in second_md.read_text(encoding="utf-8")

    # Incomplete evidence is fail-closed and does not consume run/evidence IDs.
    diag.write_text(json.dumps({
        "generatedAt": "2026-08-19T18:00:00Z",
        "evidenceComplete": False,
        "evidenceProblems": ["missing_player_end"],
        "observations": [{
            "provider": "videasy", "client": "tv", "fixture": "sinners-2025",
            "requestType": "movie", "routeMode": "declared", "failureClass": "healthy",
        }],
    }), encoding="utf-8")
    incomplete_out = tmp / "incomplete.json"
    incomplete_md = tmp / "incomplete.md"
    incomplete = run_merge(second_out, evidence, "101", incomplete_out, second_md, incomplete_md, previous=second_out)
    incomplete_backlog = backlog_of(incomplete)
    assert incomplete_backlog["openCount"] == 1, incomplete_backlog
    assert incomplete_backlog["importedRunIds"] == ["100", "102"], incomplete_backlog
    assert incomplete_backlog["skippedIncompleteThisRun"] == 1, incomplete_backlog
    assert len(incomplete_backlog["importedEvidenceIds"]) == 2, incomplete_backlog

print("native reader automatic backlog lifecycle, persistence and workflow topology tests passed")

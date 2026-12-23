#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = {
    "tv": ROOT / ".github/workflows/native-mobile-android-reader.yml",
    "mobile_android": ROOT / ".github/workflows/native-mobile-android-reader.yml",
    "mobile_ios": ROOT / ".github/workflows/native-mobile-ios-reader.yml",
    "desktop": ROOT / ".github/workflows/native-desktop-reader-acceptance.yml",
}

texts = {name: path.read_text(encoding="utf-8") for name, path in WORKFLOWS.items()}
for name, workflow in texts.items():
    assert "\n  pull_request:" not in workflow, f"{name} native Lab must not block PR flow"
    if "\n  push:" in workflow:
        assert ".github/triggers/full-native-lab-validation.json" in workflow, f"{name} full Lab push trigger must be validation-marker-only"
    assert "\n  schedule:" in workflow and "cron:" in workflow, f"{name} full native Lab must keep weekly evidence"
    assert "workflow_dispatch:" in workflow, f"{name} native Lab must remain manually runnable"
    assert "github.event.pull_request" not in workflow, f"{name} retained PR-only logic"

# The native corpus rotates through lanes instead of pinning three static
# fixture names in every workflow.
for name in ("tv", "mobile_android"):
    assert "rotating_corpus.py select --lane all --count-per-lane 1" in texts[name], name
    assert "NIAKVIO_REPRESENTATIVE_FIXTURES" in texts[name], name
assert "rotating_corpus.py" in texts["mobile_android"]
assert "rotating_corpus.py" in texts["desktop"]
assert "select --lane movie --count-per-lane 1" in texts["desktop"]
assert "select --lane all --count-per-lane 1" in texts["desktop"]
ios_prepare = (ROOT / "scripts/prepare_native_ios_reader_acceptance.py").read_text(encoding="utf-8")
assert "from rotating_corpus import rotated_candidates, select_fixtures" in ios_prepare
assert "NIAKVIO_MANIFEST_URL" in texts["mobile_ios"]

assert texts["tv"].count("tv-route-reader:") == 1
assert "matrix:" in texts["tv"] and "projection" in texts["tv"]
assert "brain-reader-repair" not in texts["tv"]
assert "brain-reader-repair" not in texts["mobile_android"]
assert "brain-reader-repair" not in texts["mobile_ios"]

learning = (ROOT / ".github/workflows/native-reader-learning-sync.yml").read_text(encoding="utf-8")
assert "workflow_run:" in learning, "sanitized native evidence must not be lost after trusted main runs"
assert 'workflows: ["NATIVE - Device Corpus Tests"]' in learning
assert "github.event.workflow_run.head_repository.full_name == github.repository" in learning
assert "github.event.workflow_run.head_branch == 'main'" in learning
assert "permissions: {}" in learning
assert "productionWritesAllowed===true||x.publicationAllowed===true" in learning
assert "workflow_dispatch:" in learning
assert "run_id:" in learning

print("native Lab nonblocking contract passed: weekly+manual=true routine_push=false android_tv_mobile=combined ios=separate brain=decoupled-learning-sync")

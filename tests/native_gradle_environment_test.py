#!/usr/bin/env python3
"""Source-bounded native Gradle 429 -> gate -> Brain regression.

No network, no provider JS execution and no media URL. The negative control
shows the old digest mismatch on missing official load; the positive control
proves an exact Gradle-HTTP-429 diagnostic can replace that misleading label
without granting any playback or publication authority.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts/native_gradle_environment_probe.py"
GATE = ROOT / "scripts/gate_native_identity_playback_join.cjs"
BRAIN = ROOT / "engine_v2/scripts/diagnose-native-reader.mjs"
FIXTURE = "mushoku-tensei-jobless-reincarnation-2021-s01e01"
PROVIDER = "kurage"
SOURCE_SHA = "a" * 40
HTTP_429 = """
FAILURE: Build failed with an exception.
* What went wrong:
Could not resolve all artifacts for configuration 'classpath'.
> Could not resolve com.google.code.gson:gson:2.10.1.
  > Could not GET 'https://repo.maven.apache.org/maven2/com/google/code/gson/gson/2.10.1/gson-2.10.1.pom'.
    Received status code 429 from server: Too Many Requests
BUILD FAILED in 49s
""".strip()


def require(condition, note):
    assert condition, note


with tempfile.TemporaryDirectory(prefix="niakvio-native-gradle-block-") as directory:
    work = Path(directory)
    gradle = work / "gradle.log"
    log = work / f"tv-native-corpus-{FIXTURE}.log"
    sidecar = work / "provider-identity.json"
    sidecar.write_text(json.dumps({
        "schemaVersion": 1, "authority": "current-byte-provider-identity-sidecar",
        "sourceNiakvioSha": SOURCE_SHA, "provider": PROVIDER,
        "fixture": FIXTURE, "providerArtifactSha256": "b" * 64,
        "rows": [], "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "rawAddressRetained": False,
    }), encoding="utf-8")
    gradle.write_text(HTTP_429 + "\n"
                      + "Bearer PVT_SECRET never write to Brain\n", encoding="utf-8")
    log.write_text("FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv\n", encoding="utf-8")

    def probe(runtime=1):
        return subprocess.run(
            [sys.executable, str(HELPER), "--gradle-log", str(gradle),
             "--fixture-log", str(log), "--fixture", FIXTURE,
             "--provider", PROVIDER, "--runtime-status", str(runtime)],
            cwd=ROOT, capture_output=True, text=True, timeout=10,
        )

    def gate():
        return subprocess.run([
            "node", str(GATE), "--sidecar", str(sidecar), "--log", str(log),
            "--client", "tv", "--provider", PROVIDER, "--fixture", FIXTURE,
            "--source-sha", SOURCE_SHA,
        ], cwd=ROOT, capture_output=True, text=True, timeout=15)

    def brain():
        output = work / "brain.json"
        status = subprocess.run([
            "node", str(BRAIN), "--output", str(output), str(log),
        ], cwd=ROOT, capture_output=True, text=True, timeout=15,
            env={**os.environ, "NIAKVIO_BRAIN_NONBLOCKING": "1"})
        require(status.returncode == 0, status.stderr[:500])
        return json.loads(output.read_text(encoding="utf-8"))

    old = gate()
    require(old.returncode != 0
            and "reason=loaded_provider_digest_mismatch" in old.stderr, old.stderr)
    helper = probe()
    require(helper.returncode == 0, helper.stderr)
    marker = helper.stdout.strip()
    require(marker.startswith("FIELD_NATIVE_BUILD_BLOCK client=tv ")
            and f"fixture={FIXTURE} provider={PROVIDER}" in marker
            and "cause=gradle_dependency_http_429" in marker
            and "provider_executed=false" in marker
            and "publication_authority=false" in marker
            and "raw_address_retained=false" in marker, marker)
    require("repo.maven" not in marker and "PVT_SECRET" not in marker,
            "compiler raw URL or credential leaked into Brain")
    with log.open("a", encoding="utf-8") as destination:
        destination.write(marker + "\n")
    actual = gate()
    require(actual.returncode != 0
            and "blocking_stage=environment_blocked_gradle_dependency_http_429" in actual.stdout
            and "exact_provider_bytes=false" in actual.stdout
            and "reason=loaded_provider_digest_mismatch" not in actual.stderr,
            actual.stdout + actual.stderr)
    with log.open("a", encoding="utf-8") as destination:
        destination.write(actual.stdout)
    record = brain()
    require(record["nativeBuildEnvironmentBlockObserved"] == 1, record.get("nativeBuildEnvironmentBlockDiagnostics"))
    require(record["nativeProofDebtTaskCount"] == 0
            and record["providerOutcomes"] == []
            and record["readerObserved"] == 0
            and record["nativeIdentityJoinIncomplete"] == 1
            and record["evidenceComplete"] is False
            and record["policy"]["productionWritesAllowed"] is False
            and record["policy"]["nativeBuildEnvironmentBlockProviderMutationAllowed"] is False
            and record["policy"]["nativeBuildEnvironmentBlockPublicationAuthority"] is False,
            "Gradle infra block became provider/media repair authority")
    row = record["nativeBuildEnvironmentBlockDiagnostics"][0]
    require(row["provider"] == PROVIDER and row["fixture"] == FIXTURE
            and row["providerExecuted"] is False
            and row["publicationAuthority"] is False
            and row["proofAuthority"] is False, row)
    require("PVT_SECRET" not in json.dumps(record)
            and "repo.maven" not in json.dumps(record),
            "Brain output contains raw Gradle evidence")

    # A probe must refuse to claim a no-run blocker when native events exist.
    log.write_text("FIELD_NATIVE_RESULT client=tv fixture=" + FIXTURE + "\n")
    require(probe().stdout == "", "observed native result cannot be reclassified as unexecuted")
    # Other network statuses and successful Gradle cannot be silently promoted.
    log.write_text("")
    gradle.write_text(HTTP_429.replace("status code 429", "status code 503"))
    require(probe().stdout == "", "HTTP 503 cannot be relabeled Maven 429")
    gradle.write_text(HTTP_429)
    require(probe(runtime=0).stdout == "", "a successful Gradle run cannot be called blocked")
    require(probe(runtime=1).stdout.startswith("FIELD_NATIVE_BUILD_BLOCK "), "missing original 429 after negatives")

for path in ("scripts/run_native_corpus_tv_suite.sh",
             "scripts/run_native_catalog_fallback_tv.sh"):
    shell = (ROOT / path).read_text(encoding="utf-8")
    require("native_gradle_environment_probe.py" in shell
            and shell.index("native_gradle_environment_probe.py") <
            shell.index("gate_native_identity_playback_join.cjs") if
            "gate_native_identity_playback_join.cjs" in shell else True,
            "native Gradle blocker must precede strict identity gate")
    require(subprocess.run(["bash", "-n", str(ROOT / path)], capture_output=True).returncode == 0,
            f"broken {path} shell syntax")
workflow = (ROOT / ".github/workflows/native-corpus-device-targeted.yml").read_text()
require("max-parallel: 2" in workflow, "unbounded parallel cold Gradle downloads")
require("cache-disabled: false" in workflow, "missing Gradle dependency cache")

print("NATIVE_GRADLE_429_ENV_TEST_OK blocked_provider_execution=true exact_gate_reason=true")
print("NATIVE_GRADLE_429_BRAIN_TEST_OK native_build_block=1 content_debts=0 provider_mutations=0 repairs_certified=0")

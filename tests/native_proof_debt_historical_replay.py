#!/usr/bin/env python3
"""Replay *completed* official TV artifacts through current Brain, without network.

This qualifies parser/decision behavior against real historical log bytes only.
It NEVER certifies current media playback, retries a signed HLS URL, mutates a
provider, or grants publication rights.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Finished native executions only. Exact source SHA + literal fixture census
# prevent accidental comparison with current unexecuted JS or a different run.
PROVEN_RUNS = {
    48172573874: {
        "sourceSha": "d8ec20fd8f176d3e49b1c1c8b4da4ed61d54dfb5",
        "cohorts": {
            "67movies": (
                "interstellar-2014", "avengers-endgame-2019", "oppenheimer-2023",
                "joker-2019", "captain-america-civil-war-2016",
            ),
            "hindmoviez": ("interstellar-2014", "avengers-endgame-2019"),
            "purstream": ("interstellar-2014",),
        },
    },
    48079287382: {
        "sourceSha": "23e0bebe0d0368ba67f380a982ca3013543c95c4",
        "cohorts": {
            "neko-sama": ("high-school-of-the-dead-2010-s01e01", "boruto-naruto-next-generations-2017-s01e01"),
            "purstream": ("health-movie-157336", "inception-2010", "fallout-2024-s01e01"),
            "french-manga": ("health-anime-95479-s1e1", "boruto-naruto-next-generations-2017-s01e01"),
            "kurage": ("black-clover-2017-s01e01", "boruto-naruto-next-generations-2017-s01e01",
                       "jujutsu-kaisen-2020-s01e01", "maid-sama-2010-s01e01"),
        },
    },
    48096224489: {
        "sourceSha": "02f6524228690d15fddde1386030525d30d93cc9",
        # French-Manga runner stopped during Kotlin compilation; no artifact.
        "cohorts": {
            "neko-sama": ("high-school-of-the-dead-2010-s01e01", "super-dragon-ball-heroes-2018-s01e01"),
            "purstream": ("health-movie-157336", "the-queen-s-gambit-2020-s01e01",
                         "the-wolf-of-wall-street-2013"),
            "kurage": ("black-clover-2017-s01e01", "dr-stone-2019-s01e01",
                       "super-dragon-ball-heroes-2018-s01e01"),
        },
    },
    48157147510: {
        "sourceSha": "028513e5ba1cf8f057a2725dfe876d065b4cabba",
        "cohorts": {
            "neko-sama": ("high-school-of-the-dead-2010-s01e01", "hunter-x-hunter-2011-s01e01",
                          "my-hero-academia-2016-s01e01"),
            "kurage": ("black-clover-2017-s01e01", "hunter-x-hunter-2011-s01e01",
                       "maid-sama-2010-s01e01", "darling-in-the-franxx-2018-s01e01",
                       "my-hero-academia-2016-s01e01"),
        },
    },
}
SHA40 = re.compile(r"[0-9a-f]{40}\Z")


def require(ok: bool, message: str) -> None:
    if not ok:
        raise AssertionError(message)


def replay(provider: str, archive: Path, scratch: Path, *,
           source_run: int, source_sha: str, fixtures: tuple[str, ...],
           reports_out: Path | None = None) -> dict:
    projection = "global-interstellar-2014" if source_run == 48172573874 else "global-all"
    folder = archive / f"native-corpus-tv-{provider}-{projection}-{source_run}"
    original = folder / "native-evidence" / "tv"
    require(original.is_dir(), f"{provider}: missing original official TV evidence")
    copy_logs = scratch / f"{provider}-logs"
    copy_logs.mkdir()
    logfiles = []
    observed_join_stages = {}
    rederived_join_stages = {}
    recomputed_strict_joins = 0
    refreshed_context_markers = 0
    recovered_context_markers = 0
    for fixture in fixtures:
        original_log = folder / f"tv-native-corpus-{fixture}.log"
        original_sidecar = original / fixture / "provider-identity.json"
        require(original_log.is_file() and original_sidecar.is_file(),
                f"{provider}: incomplete historical fixture {fixture}")
        sidecar = json.loads(original_sidecar.read_text(encoding="utf-8"))
        require(sidecar.get("schemaVersion") == 1
                and sidecar.get("sourceNiakvioSha") == source_sha
                and sidecar.get("provider", "").casefold() == provider
                and sidecar.get("fixture") == fixture
                and sidecar.get("proofAuthority") is False
                and sidecar.get("publicationAuthority") is False,
                f"{provider}: mismatched or untrusted sidecar provenance")
        original_text = original_log.read_text(encoding="utf-8", errors="replace")
        join = [l for l in original_text.splitlines()
                if "FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN " in l
                and f"fixture={fixture} " in l
                and f"provider={provider} " in l
                and "complete=false" in l]
        require(len(join) == 1, f"{provider}: expected one strict failed join for {fixture}")
        stage = re.search(r"\bblocking_stage=([a-z0-9_]+)\b", join[0])
        require(stage is not None, f"{provider}: missing exact join failure stage")
        observed_join_stages[fixture] = stage.group(1)
        # Re-evaluate the exact original player/stream/sidecar facts through the
        # CURRENT strict gate, retaining the immutable archived log separately.
        # This is a diagnosis replay, never a new Android playback witness.
        if source_run in (48157147510, 48172573874):
            verified = subprocess.run(
                ["node", str(ROOT / "scripts/gate_native_identity_playback_join.cjs"),
                 "--sidecar", str(original_sidecar), "--log", str(original_log),
                 "--provider", provider, "--fixture", fixture,
                 "--client", "tv", "--source-sha", source_sha],
                cwd=ROOT, capture_output=True, text=True, timeout=15, check=False,
            )
            current_markers = [line for line in verified.stdout.splitlines()
                               if line.startswith("FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN ")]
            require(verified.returncode == 2 and len(current_markers) == 1
                    and f"provider={provider} " in current_markers[0]
                    and f"fixture={fixture} " in current_markers[0]
                    and "complete=false" in current_markers[0]
                    and "exact_provider_bytes=true" in current_markers[0]
                    and "raw_address_retained=false" in current_markers[0],
                    f"{provider}/{fixture}: unsafe current strict join re-evaluation")
            new_stage = re.search(r"\bblocking_stage=([a-z0-9_]+)\b",
                                  current_markers[0])
            require(new_stage is not None, f"{provider}/{fixture}: absent current stage")
            rederived_join_stages[fixture] = new_stage.group(1)
            if source_run == 48172573874:
                # The ORIGINAL Android TV marker lacks request_type; do not
                # replace it or we'd conceal the exact legacy Brain defect.
                expected_native_type = "movie" if (
                    provider == "purstream" or
                    (provider == "hindmoviez" and fixture == "avengers-endgame-2019")
                ) else "unknown"
                require(f"request_type={expected_native_type} " in current_markers[0],
                        f"{provider}/{fixture}: current strict gate lost native route type")
                require(" request_type=" not in join[0],
                        f"{provider}/{fixture}: historical join unexpectedly already typed")
            else:
                original_text = original_text.replace(join[0], current_markers[0], 1)
            recomputed_strict_joins += 1
        copied = copy_logs / original_log.name
        # Reconstruct only MISSING diagnostic markers from the same
        # source-pinned, private sidecar that the actual native runner wrote.
        # The old adaptive runner forgot to deliver them to rotated fixture
        # logs; this copies no signed URL and grants no playback authority.
        if (source_run == 48157147510
                or "FIELD_NATIVE_NODE_CONTEXT_DIFF " not in original_text):
            emitted = subprocess.run(
                ["python3", str(ROOT / "scripts/emit_native_node_context_marker.py"),
                 "--sidecar", str(original_sidecar), "--provider", provider,
                 "--fixture", fixture, "--source-sha", source_sha],
                cwd=ROOT, capture_output=True, text=True, timeout=15, check=False,
            )
            marker = emitted.stdout.strip()
            require(emitted.returncode == 0 and
                    marker.startswith("FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv ") and
                    "raw_address_retained=false" in marker and
                    "publication_authority=false" in marker,
                    f"{provider}: unsafe original context marker reconstruction")
            if " state=unavailable " not in f" {marker} ":
                if source_run == 48157147510:
                    older = [line for line in original_text.splitlines()
                             if "FIELD_NATIVE_NODE_CONTEXT_DIFF " in line]
                    require(len(older) <= 1,
                            f"{provider}/{fixture}: contradictory original context markers")
                    if older:
                        original_text = original_text.replace(older[0], marker, 1)
                        refreshed_context_markers += 1
                    else:
                        original_text += "\n" + marker + "\n"
                        recovered_context_markers += 1
                else:
                    original_text += "\n" + marker + "\n"
                    recovered_context_markers += 1
        # Preserve the downloaded original log as an immutable archive.
        copied.write_text(original_text, encoding="utf-8")
        logfiles.append(copied)

    # Re-diagnose archived official screenshots using the CURRENT visual
    # evidence parser, binding each screenshot to its exact historic TV READY.
    visual_json = scratch / f"{provider}-visual.json"
    visual = subprocess.run(
        ["python3", str(ROOT / "scripts/native_tv_visual_probe.py"),
         "--root", str(original), "--logs-dir", str(copy_logs),
         "--provider", provider, "--output", str(visual_json)],
        cwd=ROOT, capture_output=True, text=True, timeout=40, check=False,
    )
    require(visual.returncode == 0, f"{provider}: visual diagnosis runtime failed")
    visual_markers = [line for line in visual.stdout.splitlines()
                      if line.startswith("FIELD_NATIVE_VISUAL_REUSE_SUSPECT ")]
    visual_report = json.loads(visual_json.read_text(encoding="utf-8"))
    require(visual_report.get("proofAuthority") is False
            and visual_report.get("publicationAuthority") is False,
            f"{provider}: visual diagnosis elevated itself")
    for marker in visual_markers:
        require("proof_authority=false" in marker and "http" not in marker.lower(),
                f"{provider}: unsafe visual diagnostic marker")
    # Real native workflow distributes the same cross-fixture marker to each
    # fixture log at suite end; mirror that same exact behavior.
    for copied in logfiles:
        with copied.open("a", encoding="utf-8") as stream:
            for marker in visual_markers:
                stream.write(marker + "\n")

    brain_json = scratch / f"{provider}-brain.json"
    brain = subprocess.run(
        ["node", str(ROOT / "engine_v2/scripts/diagnose-native-reader.mjs"),
         "--output", str(brain_json), *map(str, logfiles)],
        cwd=ROOT, capture_output=True, text=True, timeout=60, check=False,
        # Historical one-family slices may lack global native evidence gates.
        # Keep their incompleteness visible; disable only the noninteractive
        # process exit, never identity/proof/Repair gate requirements.
        env={**os.environ, "NIAKVIO_BRAIN_NONBLOCKING": "1"},
    )
    require(brain.returncode == 0, f"{provider}: current Brain failed to parse historical official logs")
    data = json.loads(brain_json.read_text(encoding="utf-8"))
    if reports_out is not None:
        # Keep the re-diagnosed report private to the runner: persist only
        # through NiakVIO's separate whitelist-based Learning sanitizer.
        reports_out.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(brain_json, reports_out / f"tv-{provider}-movie-replay-brain.json")
    tasks = data.get("nativeProofDebtTasks")
    require(isinstance(tasks, list), f"{provider}: no actionable content-proof-debt list")
    require(data.get("nativeIdentityJoinIncomplete") >= len(fixtures),
            f"{provider}: Brain silently erased old strict identity failures")
    require(data.get("nativeProofDebtTaskCount") >= len(fixtures),
            f"{provider}: Brain left official TV identity failures unactionable")
    by_fixture = {t.get("fixture") for t in tasks
                  if t.get("kind") == "missing_media_identity_or_transport_proof"}
    require(set(fixtures).issubset(by_fixture),
            f"{provider}: one or more official fixtures disappeared from the Brain")
    for task in tasks:
        require(task.get("provider") == provider
                and task.get("providerJsMutationAllowed") is False
                and task.get("proofAuthority") is False
                and task.get("nativePlaybackAuthority") is False
                and task.get("publicationAuthority") is False
                and task.get("rawAddressRetained") is False,
                f"{provider}: tainted or unauthorized task")
    require(data.get("policy", {}).get("nonblockingSmoke") is True
            and data.get("policy", {}).get("providerMutationRequiresCrossClientConsensus") is True,
            f"{provider}: historical diagnostic acquired production authority")
    require(data.get("policy", {}).get("proofDebtTaskProviderMutationAllowed") is False
            and data.get("policy", {}).get("proofDebtTaskPublicationAuthority") is False
            and data.get("policy", {}).get("productionWritesAllowed") is False,
            f"{provider}: diagnostic became publication authority")
    identity_actions_reprioritized = 0
    if source_run == 48172573874:
        # Eight source-pinned, truly executed official TV films. An empty
        # extraction is not an identity failure and a static image outranks
        # a title-provenance task; never count HLS 200 as decoded content.
        expected = {
            "67movies": {slug: "official_client_extraction_trace" for slug in fixtures},
            "hindmoviez": {
                "interstellar-2014": "official_client_extraction_trace",
                "avengers-endgame-2019": "official_player_terminal_frame_probe",
            },
            "purstream": {"interstellar-2014": "provider_owned_movie_title_and_runtime"},
        }[provider]
        debt = {t["fixture"]: t for t in tasks
                if t.get("kind") == "missing_media_identity_or_transport_proof"}
        joins = {j["fixture"]: j for j in data["nativeIdentityJoinDiagnostics"]}
        require(len(joins) == len(fixtures), f"{provider}: lost native join scopes")
        for fixture, tool in expected.items():
            task = debt.get(fixture)
            marker = joins.get(fixture)
            require(task is not None and marker is not None
                    and task.get("requestType") == "movie"
                    and marker.get("requestType") == "movie"
                    and marker.get("complete") is False
                    and marker.get("blockingStage") == observed_join_stages[fixture]
                    and task.get("blockedStage") == observed_join_stages[fixture]
                    and task.get("nextEvidenceTool") == tool
                    and task.get("providerJsMutationAllowed") is False
                    and task.get("publicationAuthority") is False,
                    f"{provider}/{fixture}: archived movie evidence was not correctly prioritized")
            identity_actions_reprioritized += 1
    if source_run == 48157147510:
        # Exact two-family actual PixelCopy artefact observations, not synthetic
        # media successes. Strict gate still rejects every fixture.
        expected = {
            "neko-sama": {
                "high-school-of-the-dead-2010-s01e01": "source_episode_identity_coordinate",
                "my-hero-academia-2016-s01e01": "source_episode_identity_coordinate",
            },
            "kurage": {
                "black-clover-2017-s01e01": "official_vs_node_request_context",
                "my-hero-academia-2016-s01e01": "source_episode_identity_coordinate",
                "darling-in-the-franxx-2018-s01e01": "official_player_timeout_trace",
            },
        }[provider]
        debt = {t["fixture"]: t for t in tasks
                if t.get("kind") == "missing_media_identity_or_transport_proof"}
        for fixture, tool in expected.items():
            task = debt.get(fixture)
            require(task is not None and task.get("nextEvidenceTool") == tool
                    and task.get("blockedStage") == rederived_join_stages[fixture]
                    and task.get("providerJsMutationAllowed") is False
                    and task.get("publicationAuthority") is False,
                    f"{provider}/{fixture}: real archived evidence failed current Brain triage")
            identity_actions_reprioritized += 1
    return {
        "provider": provider,
        "historicalFixtures": len(fixtures),
        "strictIdentityJoinIncomplete": data["nativeIdentityJoinIncomplete"],
        "contentProofDebts": len(tasks),
        "visualReuseSuspected": data.get("nativeVisualReuseSuspected"),
        "nodeContextMarkersRecovered": recovered_context_markers,
        "nodeContextMarkersRefreshed": refreshed_context_markers,
        "strictJoinsRecomputed": recomputed_strict_joins,
        "identityActionsReprioritized": identity_actions_reprioritized,
        "currentBlockingStages": sorted(set(rederived_join_stages.values())),
        "nodeContextDiagnosticsObserved": data.get("nativeNodeContextDiagnosticObserved"),
        "blockingStages": sorted(set(observed_join_stages.values())),
        "proofAuthority": False,
        "newNativePlaybackCertified": False,
        "repairsCertified": 0,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--archive-root", type=Path, required=True)
    p.add_argument("--source-run", type=int, required=True)
    p.add_argument("--source-sha", required=True)
    p.add_argument("--reports-out", type=Path, default=None)
    args = p.parse_args()
    pinned = PROVEN_RUNS.get(args.source_run)
    require(pinned is not None and
            args.source_sha == pinned["sourceSha"] and
            SHA40.fullmatch(args.source_sha) is not None,
            "historical run/source mismatch")
    with tempfile.TemporaryDirectory(prefix="niakvio-native-brain-replay-") as directory:
        root = Path(directory)
        results = [replay(provider, args.archive_root, root,
                          source_run=args.source_run, source_sha=args.source_sha,
                          fixtures=fixtures, reports_out=args.reports_out)
                   for provider, fixtures in pinned["cohorts"].items()]
    # No URLs, signatures, media content, filenames or key material.
    for row in results:
        print("FIELD_NATIVE_REAL_ARTIFACT_BRAIN_REPLAY " +
              " ".join(f"{key}={','.join(v) if isinstance(v, list) else str(v).lower() if isinstance(v, bool) else v}"
                       for key, v in row.items()))
    print(f"FIELD_NATIVE_REAL_ARTIFACT_BRAIN_SUMMARY source_run={args.source_run} providers={len(results)} "
          f"fixtures={sum(x['historicalFixtures'] for x in results)} "
          f"context_markers_recovered={sum(x['nodeContextMarkersRecovered'] for x in results)} "
          f"context_markers_refreshed={sum(x['nodeContextMarkersRefreshed'] for x in results)} "
          f"strict_joins_recomputed={sum(x['strictJoinsRecomputed'] for x in results)} "
          f"source_reprioritized={sum(x['identityActionsReprioritized'] for x in results)} "
          f"proof_debts={sum(x['contentProofDebts'] for x in results)} "
          "source=pinned_completed_native_artifacts current_native_playback=false "
          "publication_authority=false certified_repairs=0")


if __name__ == "__main__":
    main()

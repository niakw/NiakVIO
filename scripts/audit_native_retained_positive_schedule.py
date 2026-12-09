#!/usr/bin/env python3
"""Read-only, source-pinned cross-provider native fixture scheduler diagnosis.

This checks the exact published provider bytes and source-attributed Retest
evidence. Historical positive works select *fixtures*, NEVER stream/proof/status.
"""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from native_manifest_projection import active_provider_manifest
from rotating_corpus import fixture_by_slug, canonical_lane
from select_native_target_fixtures import (
    select_with_retest, replay_positive_retest_fixtures,
    replay_archived_positive_fixtures, select,
)

PROVIDERS = (
    "french-manga", "kurage", "mugiwarastream", "nakios",
    "neko-sama", "papadustream", "purstream",
)

def run() -> dict:
    report = json.loads((ROOT / "automation/provider-retest-latest.json").read_text())
    evidence = json.loads((ROOT / "automation/provider-retest-brain-evidence-latest.json").read_text())
    archived = json.loads((ROOT / "automation/provider-retest-brain-evidence-history.json").read_text())
    raw = subprocess.check_output([
        sys.executable, str(ROOT / "scripts/rotating_corpus.py"),
        "select", "--lane", "all", "--count-per-lane", "2",
    ], cwd=ROOT, text=True)
    rotating = [x.strip() for x in raw.splitlines() if x.strip()]
    if len(rotating) != 6:
        raise ValueError("rotating corpus not deterministic at six canonical works")
    entries = []
    for provider in PROVIDERS:
        manifest = active_provider_manifest(provider)
        location = ROOT / manifest
        data = json.loads(location.read_text())
        baseline = select(data, provider, rotating)
        selected, exact = select_with_retest(
            data, provider, rotating, location, report, evidence, root=ROOT,
            retest_history=archived,
        )
        historical = replay_positive_retest_fixtures(
            data, provider, location, report, evidence,
            root=ROOT, historical_scheduling_only=True,
        )
        candidate = [x for x in historical if x in selected and x not in exact]
        archived_candidates = [
            x for x in replay_archived_positive_fixtures(
                data, provider, location, archived, root=ROOT
            ) if x in selected and x not in exact and x not in candidate
        ]
        if selected[:len(exact)] != exact:
            raise ValueError(provider + ": exact current positives not first")
        if any(x not in selected for x in baseline):
            raise ValueError(provider + ": independent baseline lost")
        if len(selected) != len(set(selected)):
            raise ValueError(provider + ": duplicated fixtures")
        if any(canonical_lane(fixture_by_slug(x)) not in {"movie", "tv", "anime"}
               for x in selected):
            raise ValueError(provider + ": unsupported semantic fixture")
        result = {
            "provider": provider,
            "manifest": manifest,
            "sourcePinned": True,
            "exactCurrentPositiveWorks": exact,
            "priorPositiveWorksForSchedulingOnly": candidate,
            "archivedPositiveWorksForSchedulingOnly": archived_candidates,
            "independentRotatingWorks": baseline,
            "selectedCanonicalWorks": selected,
            "sourceIdentityOrNativeDecodeProven": False,
            "providerMutationAllowed": False,
            "publicationAuthority": False,
        }
        entries.append(result)
        print("FIELD_NATIVE_POSITIVE_SCHEDULE"
              + f" provider={provider} exact={len(exact)}"
              + f" prior_works_only={len(candidate)}"
              + f" archive_only={len(archived_candidates)}"
              + f" baseline={len(baseline)}"
              + f" selected={','.join(selected)}"
              + " historical_proof_reused=false native_playback_claim=false")
    return {
        "schemaVersion": 1,
        "sourceAuthority": "published-provider-bytes-plus-last-observed-retest",
        "sourceNiakvioSha": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "providerCount": len(entries),
        "nativePlaybackAuthority": False,
        "publicationAuthority": False,
        "providers": entries,
    }

if __name__ == "__main__":
    output = run()
    filename = ROOT / "native-positive-fixture-schedule-diagnostic.json"
    filename.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n")
    print("FIELD_NATIVE_POSITIVE_SCHEDULE_COMPLETE"
          + f" providers={output['providerCount']}"
          + " test_assets=published read_only=true proof_granted=0")

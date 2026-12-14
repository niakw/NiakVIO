#!/usr/bin/env python3
"""Source-exact anime JSON family can enter native TV only as an isolated candidate."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/provider_patches"))

import prepare_native_candidate_remat as native  # noqa: E402
from provider_patches.neko_sama_runtime_v1 import _neko_wrapper  # noqa: E402

MARKER = "NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1"
FIXTURE = "jujutsu-kaisen-2020-s01e01"
PRIOR = "jujutsu-kaisen-s01e01"
assert MARKER == native.ANIME_JSON_FAMILY_MARKER
assert MARKER in native.REQUIRED_MARKERS
assert native._canonical_episode_fixture(FIXTURE) == PRIOR
assert native._canonical_episode_fixture(PRIOR) == PRIOR
assert native._canonical_episode_fixture("one-piece-2020-s01e01") != PRIOR
assert native._canonical_episode_fixture("jujutsu-kaisen-2020-s02e01") != PRIOR
for invalid in ("", "jujutsu-kaisen", "jujutsu-kaisen-s01e01?q=evil",
                "jujutsu-kaisen-2020-s01e01-evil"):
    assert not native._canonical_episode_fixture(invalid), invalid
assert MARKER in _neko_wrapper()
assert 'c.mode==="catalogue_json_seasons_v1"' in _neko_wrapper()

overrides = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
registry = json.loads((ROOT / "automation/provider-route-proof-lkg.json").read_text(encoding="utf-8"))
lego = "scripts/provider_patches/neko_sama_runtime_v1.py"
assert overrides["provider_patches"]["neko-sama"]["provider_lego_options"][lego].get("mode") != "catalogue_json_seasons_v1"

with tempfile.TemporaryDirectory(prefix="native-anime-json-prior-") as raw:
    temporary = Path(raw)
    (temporary / "automation").mkdir(parents=True)
    (temporary / "provider-overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
    (temporary / "automation/provider-route-proof-lkg.json").write_text(
        json.dumps(registry), encoding="utf-8"
    )
    prior_root = native.ROOT
    try:
        native.ROOT = temporary
        for wrong in ("one-piece-2020-s01e01", "jujutsu-kaisen-2020-s02e01"):
            try:
                native._stage_pinned_anime_json_family("neko-sama", wrong)
            except ValueError:
                pass
            else:
                raise AssertionError("an unrelated native work/episode reused the prior: " + wrong)
        original = (temporary / "provider-overrides.json").read_bytes()
        assert json.loads(original) == overrides

        witness = native._stage_pinned_anime_json_family("neko-sama", FIXTURE)
        assert witness["provider"] == "neko-sama"
        assert witness["sourceFixture"] == PRIOR
        assert witness["candidateOnlyPrior"] is True
        assert witness["freshPlaybackEvidence"] is False
        assert witness["nativePlaybackCertified"] is False
        assert witness["liveRevalidationRequired"] is True
        assert witness["sourceEvidence"] == "persisted-exact-source-route-proof-lkg"
        opts = json.loads((temporary / "provider-overrides.json").read_text())["provider_patches"]["neko-sama"]["provider_lego_options"][lego]
        assert opts["mode"] == "catalogue_json_seasons_v1"
        assert opts["base"] == "https://neko-sama.fr"
        assert json.loads((ROOT / "provider-overrides.json").read_text()) == overrides

        # No sibling can borrow Neko source routes; absent or tampered routes
        # must fail closed instead of falling back to provider-specific hacks.
        (temporary / "provider-overrides.json").write_text(json.dumps(overrides), encoding="utf-8")
        try:
            native._stage_pinned_anime_json_family("anime-sama", FIXTURE)
        except ValueError:
            pass
        else:
            raise AssertionError("different provider borrowed the Neko source")
        tampered = json.loads(json.dumps(registry))
        tampered["providers"]["neko-sama"]["routeData"][0]["source"]["sha256"] = "0"*64
        (temporary / "automation/provider-route-proof-lkg.json").write_text(
            json.dumps(tampered), encoding="utf-8"
        )
        try:
            native._stage_pinned_anime_json_family("neko-sama", FIXTURE)
        except ValueError:
            pass
        else:
            raise AssertionError("tampered source route accepted")
    finally:
        native.ROOT = prior_root

workflow = (ROOT / ".github/workflows/native-corpus-device-targeted.yml").read_text(encoding="utf-8")
for needle in (
    MARKER,
    'python3 scripts/prepare_native_candidate_remat.py',
    '--target-fixture "$NIAKVIO_TARGET_FIXTURE"',
    "Verify candidate bytes in official TV instrumentation assets",
    "candidate_asset_local=true playback_authority=false",
    "native-candidate-",
):
    assert needle in workflow, needle
script = (ROOT / "scripts/prepare_native_candidate_remat.py").read_text(encoding="utf-8")
assert "familyPriorRevalidationRequired" in script
assert '"publicationAllowed": False' in script
assert "source_owned_candidate: ${{ steps.resolve.outputs.source_owned_candidate }}" in workflow
assert "needs.resolve.outputs.source_owned_candidate == 'true'" in workflow
assert "source_owned_candidate=" in workflow
candidate_job = workflow[workflow.index("  brain-candidate-feedback:"):workflow.index("  cross-runtime-gate:")]
assert "inputs.candidate_rematerialize == true" not in candidate_job
assert "needs.native-corpus.result != 'cancelled'" in candidate_job
assert "source-pinned JSON family selection did not reach executable candidate" in script
print("NATIVE_ANIME_JSON_FAMILY_CANDIDATE_OK source_pair_pinned=true isolated=true tv_revalidation_required=true")

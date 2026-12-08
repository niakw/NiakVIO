#!/usr/bin/env python3
"""Real cross-wave shadow-parent identity versus published source identity.

This tests the shared Brain planner input on exact inert synthetic bytes.
It NEVER marks a real provider fixed, healthy, native-decoded or publishable.
"""
from __future__ import annotations

import copy
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import brain_repair_runtime as brain

published_bytes=b"// inert original published provider\n"
child_bytes=b"// inert, generated, sandbox-only player frontier\n"
published_sha=hashlib.sha256(published_bytes).hexdigest()
child_sha=hashlib.sha256(child_bytes).hexdigest()
assert child_sha!=published_sha
regular={
  "key":"published:representative",
  "canonical_id":"representative",
  "sha256":published_sha,
  "learning_parent_published_sha256":published_sha,
  "learning_parent_authority":"published-exact-current-bytes",
  "published_exact_bytes":True,
  "metadata":{"supportedTypes":["movie"]},
}
assert brain._candidate_parent_identity(regular)==(
  published_sha,"published-exact-current-bytes"
)
child={**regular,
  "sha256":child_sha,
  "brain_exploration_parent":{
    "round":1,"productionAccepted":False,
    "reason":"sandbox_diagnostic_progress:provider-frontier:player,provider-requests",
  },
  "brain_cross_wave_exploration_parent":{
    "sourceWave":1,"targetWave":3,
    "sandboxOnly":True,
    "publicationAuthority":False,
    "requiresBaselineRetest":True,
  },
}
identity=brain._candidate_parent_identity(child)
assert identity==(child_sha,"sandbox-cross-wave-nonpublishable"),identity
planner=brain._planner_candidate(child)
assert planner["parentArtifactSha256"]==child_sha,planner
assert planner["parentAuthority"]=="sandbox-cross-wave-nonpublishable",planner
assert "published" not in planner["parentAuthority"]
assert "brain_cross_wave_exploration_parent" not in planner
assert "brain_exploration_parent" not in planner
assert child["learning_parent_published_sha256"]==published_sha
assert child["learning_parent_authority"]=="published-exact-current-bytes"

for label,change in (
  ("missing-marker",lambda c:c.__setitem__("brain_cross_wave_exploration_parent",None)),
  ("wrong-child-sha",lambda c:c.__setitem__("sha256","0"*65)),
  ("truncated-sha",lambda c:c.__setitem__("sha256","f"*20)),
  ("production-accepted",lambda c:c["brain_exploration_parent"].__setitem__("productionAccepted",True)),
  ("missing-deep-proof",lambda c:c.__setitem__("brain_exploration_parent",None)),
  ("sandbox-false",lambda c:c["brain_cross_wave_exploration_parent"].__setitem__("sandboxOnly",False)),
  ("publication-true",lambda c:c["brain_cross_wave_exploration_parent"].__setitem__("publicationAuthority",True)),
  ("no-baseline-retest",lambda c:c["brain_cross_wave_exploration_parent"].__setitem__("requiresBaselineRetest",False)),
  ("wave-backwards",lambda c:c["brain_cross_wave_exploration_parent"].__setitem__("targetWave",1)),
  ("bool-wave",lambda c:c["brain_cross_wave_exploration_parent"].__setitem__("sourceWave",True)),
  ("unauthorized-provider-base",lambda c:c.__setitem__("provider_base_change_authorized",True)),
):
    forged=copy.deepcopy(child)
    change(forged)
    assert brain._candidate_parent_identity(forged)==(
      "","sandbox-cross-wave-invalid",
    ),(label,brain._candidate_parent_identity(forged))
    safe=brain._planner_candidate(forged)
    assert safe["parentAuthority"]=="sandbox-cross-wave-invalid",label
    assert safe["parentArtifactSha256"]=="",label
    assert safe["parentAuthority"]!="published-exact-current-bytes"

assert brain._candidate_parent_identity(regular)==(
  published_sha,"published-exact-current-bytes"
)
print(
 "FIELD_BRAIN_CROSS_WAVE_PARENT_PROVENANCE accepted_sandbox_child=1 "
 "admitted_published_authority=0 malformed_cases=11 original_published_unchanged=true "
 "different_parent_shas=true native_playback=false production_repairs=0"
)

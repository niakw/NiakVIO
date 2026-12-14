#!/usr/bin/env python3
"""Neko source-owner selection case must reach the Brain compiled priors, prior only."""
from __future__ import annotations
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from build_brain_repair_experience import load_historical_cases

case_id="hist-2026-12-14-neko-catalogue-cross-title-default-search"
seed=json.loads((ROOT/"automation/brain-historical-experience-seed.json").read_text(encoding="utf-8"))
experience=json.loads((ROOT/"automation/brain-repair-experience.json").read_text(encoding="utf-8"))
loaded=load_historical_cases()
assert sum(row["id"]==case_id for row in seed["cases"])==1
assert sum(row["id"]==case_id for row in loaded)==1
assert sum(row["id"]==case_id for row in experience["historicalCases"])==1
row=next(row for row in loaded if row["id"]==case_id)
persisted=next(row for row in experience["historicalCases"] if row["id"]==case_id)
assert row==persisted,(row,persisted)
assert row["providers"]==["neko-sama"]
assert row["solutionClass"]=="source_owned_catalogue_title_gate"
assert row["evidence"]==["repo-history"]
assert "wrong_content" in row["symptomFamilies"]
assert experience["role"]=="repair-prior-only"
assert experience["safety"]["directMutationAuthority"] is False
assert seed["safety"]["publicationAuthority"] is False
shared=(ROOT/"scripts/provider_patches/anime_catalogue_runtime_common.py").read_text(encoding="utf-8")
neko=(ROOT/"scripts/provider_patches/neko_sama_runtime_v1.py").read_text(encoding="utf-8")
assert "NIAKVIO_ANIME_CATALOGUE_SOURCE_TITLE_GATE_V1" in shared
assert "catalogueSourceTitle(h,meta.aliases)" in neko
assert "tests/neko_catalogue_source_identity_v4_test.py" in (ROOT/"scripts/run_provider_repair_fast_targeted_v1.py").read_text(encoding="utf-8")
print("BRAIN_NEKO_SOURCE_TITLE_PRIOR_OK source_pinned_negative=true publication_authority=false")

# A second independently observed current-site solution, not an overwrite of the
# older WordPress wrong-title negative: preserve both in Brain causal memory.
new_id="hist-2026-12-14-neko-json-source-pinned-redirect-real-two-hls"
assert sum(c["id"]==new_id for c in seed["cases"])==1
assert sum(c["id"]==new_id for c in loaded)==1
assert sum(c["id"]==new_id for c in experience["historicalCases"])==1
new_row=next(c for c in loaded if c["id"]==new_id)
assert new_row==next(c for c in experience["historicalCases"] if c["id"]==new_id)
assert new_row["providers"]==["neko-sama"]
assert new_row["evidence"]==["repo-history"]
assert new_row["solutionClass"]=="source_pinned_json_catalogue_and_bounded_detail_redirect_v2"
assert "2 playable HLS HTTP 200" in new_row["transferableSignals"][1]
assert experience["role"]=="repair-prior-only"
assert experience["safety"]["directMutationAuthority"] is False
print("BRAIN_NEKO_JSON_REAL_TWO_HLS_PRIOR_OK native_authority=false publication=false")


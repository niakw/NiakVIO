#!/usr/bin/env python3
"""Pin executed causal repair in Brain prior store, without granting publication."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_brain_repair_experience import load_historical_cases

case_id = "hist-2026-12-14-source-owned-api-catalogue-episode-identity"
seed = json.loads((ROOT / "automation/brain-historical-experience-seed.json").read_text(encoding="utf-8"))
experience = json.loads((ROOT / "automation/brain-repair-experience.json").read_text(encoding="utf-8"))
loaded = load_historical_cases()
assert experience["role"] == "repair-prior-only"
assert experience["safety"]["directMutationAuthority"] is False
assert seed["safety"]["directMutationAuthority"] is False
assert sum(row["id"] == case_id for row in seed["cases"]) == 1
assert sum(row["id"] == case_id for row in loaded) == 1
assert sum(row["id"] == case_id for row in experience["historicalCases"]) == 1
source = next(row for row in loaded if row["id"] == case_id)
persisted = next(row for row in experience["historicalCases"] if row["id"] == case_id)
assert source == persisted, (source, persisted)
assert source["providers"] == ["purstream"]
assert source["solutionClass"] == "source_owned_api_recipe_coordinate_preservation_v22"
assert "source_owned_catalogue_fields_dropped" in source["symptomFamilies"]
assert source["evidence"] == ["repo-history"]
assert "NuvioTV-native terminal visual playback was not checked." in source["transferableSignals"][-1]
generator = (ROOT / "scripts/provider_base_store.py").read_text(encoding="utf-8")
assert generator.count("/* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_COORDINATE_V22") == 1
assert generator.count("return _spv36ApiRecipeProvenEpisode(rows, providerMatch, meta, media, season, episode);") == 2
assert "provider_api_recipe_source_coordinate_v22_test.py" in (ROOT / ".github/workflows/provider-repair-fast-targeted.yml").read_text(encoding="utf-8")
print("BRAIN_API_SOURCE_CAUSAL_EXPERIENCE_OK prior=1 provider=purstream native_authority=false seven_negative_runtime_contract=true")

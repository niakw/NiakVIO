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
# A new real Android TV diagnosis must be loadable by Learning, not just appear
# as a free-text MEMORY.md entry. Its evidence sources are strict allowlist enums.
movie_case_id = "hist-2026-12-16-castle-purstream-source-pinned-asynchronous-visual-duration"
assert sum(row["id"] == movie_case_id for row in seed["cases"]) == 1
assert sum(row["id"] == movie_case_id for row in loaded) == 1
assert sum(row["id"] == movie_case_id for row in experience["historicalCases"]) == 1
movie_source = next(row for row in loaded if row["id"] == movie_case_id)
movie_compiled = next(row for row in experience["historicalCases"] if row["id"] == movie_case_id)
assert movie_source == movie_compiled
assert movie_source["providers"] == ["castle", "purstream"]
assert movie_source["evidence"] == ["native-labs", "repo-history"]
assert movie_source["solutionClass"] == "published_native_independent_host_duration_and_time_offset_visual_shape_diagnostic"
assert "no work identity" in movie_source["lesson"].lower()
assert "not" in movie_source["lesson"].lower() or "false" in " ".join(movie_source["transferableSignals"]).lower()
assert experience["safety"]["directMutationAuthority"] is False

source = next(row for row in loaded if row["id"] == case_id)
persisted = next(row for row in experience["historicalCases"] if row["id"] == case_id)
assert source == persisted, (source, persisted)
# Real published byte/time differential: worker-only repair of source movie
# metadata proof must survive the historical-case schema whitelist.
worker_case_id = "hist-2026-12-16-purstream-source-owned-movie-metadata-worker"
assert sum(x["id"] == worker_case_id for x in seed["cases"]) == 1
assert sum(x["id"] == worker_case_id for x in loaded) == 1
assert sum(x["id"] == worker_case_id for x in experience["historicalCases"]) == 1
worker_prior = next(x for x in loaded if x["id"] == worker_case_id)
worker_compiled = next(x for x in experience["historicalCases"] if x["id"] == worker_case_id)
assert worker_prior == worker_compiled
assert worker_prior["providers"] == ["purstream"]
assert worker_prior["evidence"] == ["native-labs","repo-history"]
assert worker_prior["solutionClass"] == "provider_base_source_movie_title_year_catalogue_id_and_worker_v45_provenance"
assert any("SAME published Purstream JS" in s for s in worker_prior["transferableSignals"])
assert "not a provider functional repair" in worker_prior["lesson"].lower()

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

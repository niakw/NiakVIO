#!/usr/bin/env python3
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
source = (SCRIPTS / "run_provider_repair_pipeline_v6.py").read_text(encoding="utf-8")
spec = importlib.util.spec_from_file_location("provider_repair_pipeline_v6", SCRIPTS / "run_provider_repair_pipeline_v6.py")
assert spec and spec.loader
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)

for required in (
    'brain_rounds_per_batch = 1',
    '"--max-rounds-per-batch", str(brain_rounds_per_batch)',
    'targeted_repair = args.mode == "repair" and 1 <= len(targets) <= 2',
    'brain_waves = 2 if targeted_repair else (1 if args.mode == "repair" or targeted_force else 3)',
    '"--waves", str(brain_waves)',
    'brain_cmd.append("--strict-wave-cap")',
    'targeted_only=args.mode in {"repair", "force"}',
    '"FIELD_PROVIDER_REPAIR_BRAIN_ROUNDS "',
):
    assert required in source, required

# A one/two-provider Repair may execute one source-attested child successor
# in a second bounded wave; broad Repair and representative FORCE stay at one.
# Broader FORCE retains the three-wave rotation budget.
assert 'args.mode == "repair" or targeted_force' in source
assert 'else 3' in source
assert '600 if args.mode == "repair" or targeted_force' in source
assert 'else 360 if targeted_force' not in source
assert 'if args.mode == "repair" or targeted_force:' in source

all_scope = {"mode": "all", "providers": [], "reasons": ["global:scripts/provider_base_store.py"]}
selected = pipeline.effective_repair_materialization_scope(
    all_scope,
    ["alpha", "beta"],
    targeted_only=True,
)
assert selected["mode"] == "providers", selected
assert selected["providers"] == ["alpha", "beta"], selected
assert selected["narrowed"] is True, selected

provider_scope = {"mode": "providers", "providers": ["alpha", "gamma"], "reasons": []}
selected = pipeline.effective_repair_materialization_scope(
    provider_scope,
    ["alpha", "beta"],
    targeted_only=True,
)
assert selected["providers"] == ["alpha"], selected

force_scope = pipeline.effective_repair_materialization_scope(
    all_scope,
    ["alpha"],
    targeted_only=True,
)
assert force_scope["mode"] == "providers", force_scope
assert force_scope["providers"] == ["alpha"], force_scope

print("provider canonical Repair return round/materialization contract passed")

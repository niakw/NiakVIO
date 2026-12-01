#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_queue.py"

spec = importlib.util.spec_from_file_location("brain_learning_queue_rotation", SCRIPT)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def report(variant: int, generation: int = 1) -> dict:
    return {
        "brain": {
            "plans": {
                "aio:demo": {
                    "providerId": "demo",
                    "failureClass": "search_gap",
                    "signature": "search-gap:route-proven",
                    "experimentVariant": variant,
                    "experimentGeneration": generation,
                    "action": "probe-targeted-repair",
                    "allowedProfiles": ["adaptive_runtime_recovery"],
                }
            }
        }
    }


v0 = module.repair_method_fingerprints(report(0), ["adaptive_runtime_recovery"])
v1 = module.repair_method_fingerprints(report(1), ["adaptive_runtime_recovery"])
g2 = module.repair_method_fingerprints(report(0, 2), ["adaptive_runtime_recovery"])
assert v0 and v1 and g2
assert v0 != v1, (v0, v1)
assert v0 != g2, (v0, g2)
assert v0 == module.repair_method_fingerprints(report(0), ["adaptive_runtime_recovery"])
assert module.repair_method_fingerprints({}, ["adaptive_runtime_recovery"]) == [
    "profile:adaptive_runtime_recovery"
]
architecture_debt = report(5, 5)
architecture_plan = next(iter(architecture_debt["brain"]["plans"].values()))
architecture_plan["action"] = "collect-more-evidence"
architecture_plan["allowedProfiles"] = []
assert module.repair_method_fingerprints(architecture_debt, []) == []

# The anti-loop guard now compares causal experiment identities (variant,
# generation, strategy fingerprints), not just method names.
plan0 = report(0)["brain"]["plans"]["aio:demo"]
plan1 = report(1)["brain"]["plans"]["aio:demo"]
plan2 = report(0, 2)["brain"]["plans"]["aio:demo"]
attempt = {
    "attemptedProfiles": ["adaptive_runtime_recovery"],
    "attemptedMethods": ["mutation-a"],
}
identity0 = module.learning_attempt_identity(plan0, attempt)
assert identity0
assert identity0 == module.learning_attempt_identity(plan0, attempt)
assert identity0 != module.learning_attempt_identity(plan1, attempt)
assert identity0 != module.learning_attempt_identity(plan2, attempt)
assert identity0 != module.learning_attempt_identity(
    plan0, {**attempt, "attemptedMethods": ["mutation-b"]}
)
assert module.learning_attempt_identity(architecture_plan, {
    "attemptedProfiles": [], "attemptedMethods": [],
}) == ()

source = SCRIPT.read_text(encoding="utf-8")
assert "experiment_identity = learning_attempt_identity(provider_plan, repair)" in source
assert "if not experiment_identity or experiment_identity in seen_experiment_identities:" in source
assert "seen_experiment_identities.add(experiment_identity)" in source
assert '"attemptedMethods": repair["attemptedMethods"]' in source
assert 'if repair["accepted"] == 0:\n                    continue' in source
assert 'if repair["accepted"] == 0:\n                    break' not in source

print("Brain Learning same-run causal hypothesis rotation contract passed")

#!/usr/bin/env python3
"""Execute FORCE singleton oracle selection with a fake planner, no network."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/select_force_architecture_oracle.sh"
assert SCRIPT.is_file()
assert shutil.which("jq"), "jq required for exact singleton/fail-closed contract"

FAKE_PYTHON = """#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

args = sys.argv[1:]
assert args[0] == "scripts/plan_learning_family_dispatch.py", args
assert args[args.index("--max-cohorts") + 1] == "1", args
assert args[args.index("--max-family-providers") + 1] == "1", args
assert args[args.index("--providers") + 1] == "fixture-provider", args
expected_learning = os.environ.get("EXPECT_LEARNING") == "1"
assert ("--learning-memory" in args) == expected_learning, args
if expected_learning:
    assert args[args.index("--learning-memory") + 1].endswith("brain-learning-latest.json")
output = Path(args[args.index("--output") + 1])
assert output.parent == Path(os.environ["RUNNER_TEMP"])
output.write_text(json.dumps({"cohorts": json.loads(os.environ["MOCK_COHORTS"])}), encoding="utf-8")
"""

good = {"provider": "fixture-provider",
        "providerFilter": "fixture-provider",
        "cohortProviderCount": 1,
        "cohortProviders": ["fixture-provider"]}

with TemporaryDirectory() as tmp:
    bin_dir = Path(tmp, "bin")
    bin_dir.mkdir()
    fake = bin_dir / "python"
    fake.write_text(FAKE_PYTHON, encoding="utf-8")
    fake.chmod(0o755)
    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""),
               RUNNER_TEMP=tmp, GITHUB_RUN_ID="777", EXPECT_LEARNING="0")

    def run(cohorts, *, expected_ok=False):
        env["MOCK_COHORTS"] = json.dumps(cohorts)
        observed = subprocess.run(
            ["bash", str(SCRIPT), "fixture-provider"],
            cwd=ROOT, env=env, text=True, capture_output=True, check=False,
        )
        if expected_ok:
            assert observed.returncode == 0, (observed.returncode, observed.stderr)
            assert observed.stdout.strip() == "fixture-provider", observed.stdout
        else:
            assert observed.returncode != 0, (cohorts, observed.stdout)
            assert not observed.stdout.strip(), observed.stdout

    run([good], expected_ok=True)
    env["EXPECT_LEARNING"] = "1"
    Path(tmp, "brain-learning-latest.json").write_text("{}", encoding="utf-8")
    run([good], expected_ok=True)
    env["EXPECT_LEARNING"] = "0"
    Path(tmp, "brain-learning-latest.json").unlink()

    bad_cases = [
        [],
        [good, good],
        [{**good, "cohortProviderCount": 2}],
        [{**good, "cohortProviders": ["fixture-provider", "other"]}],
        [{**good, "providerFilter": "fixture-provider,other"}],
        [{**good, "provider": "../../unsafe"}],
        [{**good, "provider": 7, "providerFilter": 7, "cohortProviders": [7]}],
    ]
    for bad in bad_cases:
        run(bad)

    missing = subprocess.run(
        ["bash", str(SCRIPT)], cwd=ROOT, env=env, capture_output=True, check=False,
    )
    assert missing.returncode == 2, missing.returncode

print("FORCE architecture oracle: singleton, current Learning memory, fail-closed planner cases passed")

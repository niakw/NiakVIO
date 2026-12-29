#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
workflow = (
    ROOT / ".github/workflows/temp-current-bytes-full-provider-census.yml"
).read_text(encoding="utf-8")

persist = workflow.index("- name: Persist exact census evidence")
push = workflow.index("git push origin HEAD:main", persist)
dispatch = workflow.index("gh workflow run provider-disabled-lifecycle.yml", push)
field = workflow.index("FIELD_CURRENT_BYTES_CENSUS_LIFECYCLE", dispatch)
assert persist < push < dispatch < field
assert "--ref main" in workflow[dispatch:field]
assert "actions: write" in workflow
assert "statuses: write" in workflow.split("permissions:", 1)[1].split("concurrency:", 1)[0]
persisted = workflow[persist:]
for token in (
    'git push origin "HEAD:refs/heads/$branch"',
    "repos/$GITHUB_REPOSITORY/statuses/$sha",
    "-f context=guard",
    'any(.statuses[]; .context == "guard" and .state == "success")',
    "git push origin HEAD:main",
    "FIELD_CURRENT_BYTES_CENSUS_PUBLISH_BLOCKED",
):
    assert token in persisted, token
print("current bytes census explicitly hands persisted proof to Provider Disabled Lifecycle")

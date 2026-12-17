#!/usr/bin/env python3
"""All durable ProviderBase preparation migrations must be byte-idempotent on main."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from materialize_provider_base_v3_store import prepare_runtime  # noqa: E402


def git_surface() -> tuple[str, str]:
    diff = subprocess.run(
        ["git", "diff", "--no-ext-diff", "--binary", "--", "scripts"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    untracked = subprocess.run(
        ["git", "ls-files", "--others", "--exclude-standard", "--", "scripts"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    return diff, untracked


def check_form_handoff_compatibility() -> None:
    from upgrade_provider_player_form_handoff_v18_8 import validate

    current = (ROOT / "scripts" / "provider_base_store.py").read_text(encoding="utf-8")
    marker = "NIAKVIO_PROVIDER_MEDIA_MIME_BEFORE_URL_V33"
    narrow = "const postDirect = postUrls.filter(_crawlMediaFileUrl);"
    broad = "const postDirect = postUrls.filter(_directMedia);"
    structured = "streams.push(..._spv26ExplicitMediaRows(postDecoded, postUrl, postUrl));"
    output = "streams.push(..._streams(postDirect, postUrl));"
    for token in (marker, narrow, structured, output):
        assert current.count(token) == 1, token
    validate(current)
    validate(current.replace(marker, "HISTORICAL_FORM_HANDOFF_FIXTURE").replace(narrow, broad))
    for label, bad in (
        ("V33 broad filter", current.replace(narrow, broad)),
        ("V33 missing filter", current.replace(narrow, "")),
        ("V33 missing structured evidence", current.replace(structured, "")),
        ("V33 missing output", current.replace(output, "")),
        ("V33 missing helper", current.replace("function _crawlMediaFileUrl(url)", "function _missingPredicate(url)")),
        ("V33 duplicate marker", current.replace(marker, marker + " " + marker)),
    ):
        try:
            validate(bad)
        except AssertionError:
            pass
        else:
            raise AssertionError(f"V18.8 migration accepted {label}")
    print("FAST_V18_8_V33_COMPATIBILITY_OK positive=2 negative=6")


before = git_surface()
prepare_runtime()
check_form_handoff_compatibility()
# An already migrated checkout must neither report nor perform a rewrite.
import upgrade_provider_route_authority_v5 as route_authority

route_authority.validate()
for patch, path in (
    (route_authority.patch_discover, route_authority.DISCOVER),
    (route_authority.patch_materialize, route_authority.MATERIALIZE),
    (route_authority.patch_base, route_authority.BASE),
    (route_authority.patch_sequential, route_authority.SEQUENTIAL),
):
    before_stat = path.stat()
    assert patch() is False, f"obsolete migration still changes {path.name}"
    assert path.stat().st_mtime_ns == before_stat.st_mtime_ns, path.name
# The Fast runner calls this legacy migration chain, whereas normal
# materialization does not. A green materialization gate alone cannot
# establish that the actual Fast preparation path is executable.
subprocess.run(
    [sys.executable, str(ROOT / "scripts" / "upgrade_provider_search_detail_bridge_v17.py")],
    cwd=ROOT, check=True,
)
after = git_surface()

assert after == before, (
    "ProviderBase preparation migrations must already be at a fixed point; "
    "running prepare_runtime() changed tracked/untracked scripts",
    {"before": before, "after": after},
)

print("provider base migration fixed-point contract passed")

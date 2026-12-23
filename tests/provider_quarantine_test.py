#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from quarantine_provider_v1 import MANAGED_FIX_ID, MARKER, apply as quarantine_apply  # noqa: E402

source = "module.exports={getStreams:async function(){return [{url:'https://wrong.example/content.mp4'}]}};"

for reason in (
    "cross_title_content_mismatch",
    "cross_title_media_filename_mismatch",
    "revenant_episode_duration_mismatch",
    "interstellar_duration_mismatch",
    "non_playable_html_output",
    "cross_title_search_identity_mismatch",
):
    text = quarantine_apply(source, {"reason": reason})
    assert MARKER in text
    assert reason in text
    assert f"STARTFIX:{MANAGED_FIX_ID}" in text
    assert quarantine_apply(text, {"reason": reason}) == text

    with tempfile.NamedTemporaryFile("w", suffix=".cjs", encoding="utf-8", delete=False) as handle:
        handle.write(text)
        handle.write(
            "\nPromise.resolve(module.exports.getStreams('1396','tv',1,1))"
            ".then(r=>{if(!Array.isArray(r)||r.length)process.exit(2)})"
            ".catch(()=>process.exit(3));\n"
        )
        path = Path(handle.name)
    try:
        result = subprocess.run(["node", str(path)], capture_output=True, text=True, timeout=10)
        assert result.returncode == 0, result.stdout + result.stderr
    finally:
        path.unlink(missing_ok=True)

print("provider safety quarantine tests passed")

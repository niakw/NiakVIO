#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runtime = load_module("vuflix_runtime_quality", ROOT / "scripts/provider_patches/vuflix_runtime_v1.py")
wrapper = runtime.WRAPPER
start = wrapper.index("function pickQuality(")
end = wrapper.index("\n", start)
function_source = wrapper[start:end]

cases = [
    ({"quality": "Japanese"}, "https://www.chillflix.pw/api/cinepro/proxy?px=x", "HD"),
    ({"quality": "1080p"}, "https://www.chillflix.pw/api/cinepro/proxy?px=x", "1080p"),
    ({"quality": "720P"}, "https://www.chillflix.pw/api/cinepro/proxy?px=x", "720P"),
    ({"quality": "480p"}, "https://www.chillflix.pw/api/cinepro/proxy?px=x", "480p"),
    ({"quality": "Japanese"}, "https://cdn.example/720p.mp4", "720p"),
    ({"quality": ""}, "https://cdn.example/master.m3u8", "HD"),
    ({"quality": ""}, "https://cdn.example/video.mp4", "MP4"),
]
script = (
    "function s(v){return String(v==null?'':v).trim()}\n"
    + function_source
    + "\nconst cases=" + json.dumps(cases, ensure_ascii=False) + ";\n"
    + "console.log(JSON.stringify(cases.map(([row,url])=>pickQuality(row,url))));\n"
)
result = subprocess.run(["node", "-e", script], text=True, capture_output=True, timeout=10)
assert result.returncode == 0, result.stderr or result.stdout
actual = json.loads(result.stdout)
expected = [row[2] for row in cases]
assert actual == expected, (actual, expected)

# The provider's API uses the audio language in row.quality; that label must
# never replace the real resolution or leak into the stream identity label.
assert "if(q)return q" not in function_source
print("vuflix quality identity contract passed")

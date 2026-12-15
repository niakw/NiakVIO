#!/usr/bin/env python3
"""Replay the source of the generated JS decoders: HTML entities decode once.

Decoding &amp; FIRST turns &amp;quot; into a raw quote on the same pass,
which can change subsequent HTML/URL interpretation. The shared Lego code
must decode &amp; LAST, regardless of website/provider.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))

targets=[
    ("cinegram_runtime_v1","htmlDecode",[
        ("&quot;", '"'), ("&#39;", "&#39;"), ("&apos;", "'"),
        ("&lt;", "<"), ("&gt;", ">"), ("Tom &amp; Jerry", "Tom & Jerry"),
        ("&amp;quot;", "&quot;"), ("&amp;lt;", "&lt;"),
        ("&amp;amp;", "&amp;"),
    ]),
    ("tmdb_catalog_direct_embed_runtime_v1","htmlDecode",[
        ("&quot;", '"'), ("&apos;", "'"), ("&lt;", "<"), ("&gt;", ">"),
        ("&amp;quot;", "&quot;"), ("&amp;lt;", "&lt;"),
        ("&amp;amp;", "&amp;"),
    ]),
    ("papadustream_site_runtime_v1","decode",[
        ("&quot;", '"'), ("&#x2F;", "/"), ("&amp;", "&"),
        ("&amp;quot;", "&quot;"), ("&amp;#x2F;", "&#x2F;"),
        ("&amp;amp;", "&amp;"),
    ]),
]

def extract(js: str, name: str) -> str:
    start=js.index(f"function {name}(v)")
    end=js.index("\nfunction ",start+1)
    return js[start:end]

with tempfile.TemporaryDirectory() as td:
    for module_name, function_name, cases in targets:
        p=ROOT/"scripts/provider_patches"/(module_name+".py")
        spec=importlib.util.spec_from_file_location(module_name,p)
        assert spec and spec.loader
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        wrapper=module.WRAPPER
        source=extract(wrapper,"s")+"\n"+extract(wrapper,function_name)
        source+="\nconst cases="+json.dumps(cases)+";\n"
        source+=(f"for(const [input,expected] of cases){{"
                 f"const observed={function_name}(input);"
                 "if(observed!==expected){"
                 "console.error('ENTITY_DECODE_ORDER_MISMATCH');process.exit(2);"
                 "}}\n")
        target=Path(td)/(module_name+".cjs")
        target.write_text(source,encoding="utf-8")
        run=subprocess.run(["node",str(target)],capture_output=True,text=True,timeout=8)
        assert run.returncode==0,(module_name,run.stderr[:300])
print("GENERATED_HTML_ENTITY_DECODE_ORDER_OK generators=3 double_decoding_rejected=true native_playback=false publication=false")

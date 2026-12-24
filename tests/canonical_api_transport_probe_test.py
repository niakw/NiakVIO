#!/usr/bin/env python3
"""No-network tests for published-API direct transport diagnostic safety."""
import importlib.util
import json
import tempfile
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "scripts/probe_canonical_provider_api_transport.py"
spec = importlib.util.spec_from_file_location("source_api_transport", MODULE)
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "providers").mkdir()
    (root / ".github/triggers").mkdir(parents=True)
    model = {
        "providerId": "demo",
        "apiRecipe": {
            "strictIdentity": True, "proofModelVersion": 5,
            "allowGenericFallback": False,
            "base": "https://api.example.org/api/v1",
            "searchRoute": "/search-bar/search/{query}",
            "requestHeaders": {
                "Accept": "application/json",
                "Origin": "https://example.org",
                "Referer": "https://example.org/",
                "User-Agent": "DemoAgent/1.0",
            },
        },
    }
    source = lambda: "const NIAKVIO_PROVIDER_MODEL = Object.freeze(" + json.dumps(model) + ");"
    js = root / "providers/demo.js"
    js.write_text(source(), encoding="utf-8")
    (root / "manifest.json").write_text(json.dumps({"scrapers": [
        {"id": "demo", "filename": "providers/demo.js", "enabled": True},
    ]}), encoding="utf-8")
    lab = {"fixtures": [{"slug": "one-movie", "providers": ["DEMO"],
                         "fixture": {"title": "A Good Film", "mediaType": "movie"}}]}
    (root / ".github/triggers/nuvio-client-lab.json").write_text(json.dumps(lab), encoding="utf-8")
    p = mod.prepare(root, "demo", "one-movie", "a" * 40)
    assert p["searchUrl"] == "https://api.example.org/api/v1/search-bar/search/A%20Good%20Film"
    assert p["headers"]["user-agent"] == "DemoAgent/1.0"
    assert p["mediaPlaybackAuthority"] is False
    node = {"sourceNiakvioSha": "a" * 40, "providerArtifactSha256": p["providerArtifactSha256"],
            "provider": "demo", "fixture": "one-movie", "streamCount": 1,
            "proofAuthority": False, "nativePlaybackAuthority": False, "publicationAuthority": False}
    jvm = ('NIAKVIO_WAF_OKHTTP=' + json.dumps({"outcome": "okhttp_jvm_inconclusive",
            "attempts": [{"status": 200, "outcome": "okhttp_jvm_inconclusive"}]}) + "\n")
    report = mod.classify(p, jvm, node)
    assert report["nodeWorkerStreamCount"] == 1
    assert report["jvm"][0]["httpStatus"] == 200
    assert report["rawAddressRetained"] is False and report["proofAuthority"] is False
    assert "api.example.org" not in json.dumps(report)
    assert "A Good Film" not in json.dumps(report)
    try:
        mod.classify(p, jvm, {**node, "sourceNiakvioSha": "b" * 40})
        assert False, "wrong JS source SHA must be rejected"
    except ValueError:
        pass
    for invalid in ("http://127.0.0.1/", "https://localhost/", "https://api.example.org/?token=PRIVATE",
                    "https://169.254.169.254/", "https://admin:secret@api.example.org/"):
        try:
            mod.public_https(invalid)
            assert False, invalid
        except ValueError:
            pass
    for bad_route in ("/search?token=PRIVATE/{query}", "/../private/{query}",
                      "//internal/{query}", "/search/{query}/extra/{query}"):
        model["apiRecipe"]["searchRoute"] = bad_route
        js.write_text(source(), encoding="utf-8")
        try:
            mod.prepare(root, "demo", "one-movie", "a" * 40)
            assert False, bad_route
        except ValueError:
            pass
    model["apiRecipe"]["searchRoute"] = "/search-bar/search/{query}"
    model["apiRecipe"]["requestHeaders"]["Authorization"] = "SECRET"
    js.write_text(source(), encoding="utf-8")
    try:
        mod.prepare(root, "demo", "one-movie", "a" * 40)
        assert False, "untrusted auth header must be rejected"
    except ValueError:
        pass


    # A transport HTTP 200 is not an API/identity/content success. Verify
    # bounded JSON schema and exact-title candidates without publishing source
    # addresses, raw records, request headers, tokens or media links.
    exact = mod.inspect_api_search_body(json.dumps({
        "data": [{"id": 2466, "title": "A Good Film", "year": 2025,
                  "stream_url":"https://private.example/hls?token=SECRET"}],
        "status": "ok",
    }).encode(), status=200, title="A Good Film",
        id_fields=["id"], title_fields=["title"], content_type="application/json")
    assert exact["result"] == "json_exact_title_candidate"
    assert exact["exactTitleRows"] == 1 and exact["completeCandidateRows"] == 1
    assert "private.example" not in json.dumps(exact)
    assert "A Good Film" not in json.dumps(exact)
    assert "SECRET" not in json.dumps(exact)
    wrong = mod.inspect_api_search_body(json.dumps({
        "results":[{"id":77,"title":"Another Film"}]
    }).encode(),status=200,title="A Good Film",
        id_fields=["id"],title_fields=["title"],content_type="application/json")
    assert wrong["result"] == "json_candidates_other_title"
    assert wrong["exactTitleRows"] == 0
    empty = mod.inspect_api_search_body(
        b'{"error":"SECRET","message":"not ready"}',status=200,title="A Good Film",
        id_fields=["id"],title_fields=["title"],content_type="application/json")
    assert empty["result"] == "json_no_candidate"
    html = mod.inspect_api_search_body(
        b"<html><body>SECRET token=private</body></html>",status=200,
        title="A Good Film",id_fields=["id"],title_fields=["title"],content_type="text/html")
    assert html["result"] == "html_instead_of_json"
    assert "SECRET" not in json.dumps(html)
    large = mod.inspect_api_search_body(b"x"*(mod.MAX_API_SHAPE_BYTES+1),
        status=200,title="A Good Film",id_fields=["id"],title_fields=["title"])
    assert large["bodyTruncated"] is True and large["result"] == "bounded_body_exceeded"
    malicious = {**p, "searchUrlSha256": "0"*64}
    try:
        mod.live_api_search_shape(malicious)
        assert False, "source URL must be hashed before network access"
    except ValueError as ex:
        assert "hash mismatch" in str(ex)

    # France-only providers live in vf/manifest.json with a ../providers path.
    # The probe must resolve the exact published bytes from that canonical row.
    vf_model = {**model, "providerId": "vfdemo", "apiRecipe": {
        **model["apiRecipe"],
        "requestHeaders": {k: v for k, v in model["apiRecipe"]["requestHeaders"].items()
                           if k.lower() != "authorization"},
    }}
    vf_js = root / "providers/vfdemo.js"
    vf_js.write_text("const NIAKVIO_PROVIDER_MODEL = Object.freeze(" + json.dumps(vf_model) + ");", encoding="utf-8")
    (root / "vf").mkdir()
    (root / "vf/manifest.json").write_text(json.dumps({"scrapers": [
        {"id": "vfdemo", "filename": "../providers/vfdemo.js", "enabled": True},
    ]}), encoding="utf-8")
    vf_lab = {"fixtures": [{"slug": "one-movie", "providers": ["VFDemo"],
                            "fixture": {"title": "A Good Film", "mediaType": "movie"}}]}
    (root / ".github/triggers/nuvio-client-lab.json").write_text(json.dumps(vf_lab), encoding="utf-8")
    vf_prepared = mod.prepare(root, "vfdemo", "one-movie", "b" * 40)
    assert vf_prepared["searchUrl"] == p["searchUrl"]
    assert vf_prepared["provider"] == "vfdemo"

print("Read-only published API recipe transport preparation/classification contract passed")

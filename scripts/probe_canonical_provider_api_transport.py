#!/usr/bin/env python3
"""Read-only, source-pinned direct-API transport comparator.

Only the canonical active provider's static, public uncredentialed search API
recipe is used. A prepared URL lives in runner-temp, never in the published
diagnostic. No playback/identity/provider mutation rights are produced.
"""
from __future__ import annotations

import argparse
import hashlib
import ipaddress
import json
import re
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

IDENT = re.compile(r"[a-z0-9][a-z0-9-]{0,80}")
SHA40 = re.compile(r"[0-9a-f]{40}")
MODEL_ANCHOR = "const NIAKVIO_PROVIDER_MODEL = Object.freeze("
HEADER_ALLOWLIST = {"accept", "origin", "referer", "user-agent"}
SAFE_OUTCOMES = {
    "okhttp_jvm_content_reached", "okhttp_jvm_challenge_observed",
    "okhttp_jvm_timeout", "okhttp_jvm_http_error",
    "okhttp_jvm_inconclusive", "okhttp_jvm_error",
}
ERROR_CLASSES = {
    "UnknownHostException", "SSLHandshakeException",
    "SSLPeerUnverifiedException", "SocketTimeoutException",
    "ConnectException", "ProtocolException", "IOException",
}


def public_https(value: str):
    value = str(value or "")
    parsed = urlsplit(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host or parsed.username or parsed.password:
        raise ValueError("only public uncredentialed HTTPS provider recipes are allowed")
    if parsed.fragment or parsed.query or parsed.port is not None:
        raise ValueError("provider recipe root must have no query, fragment or custom port")
    if not re.fullmatch(r"[a-z0-9.-]{4,253}", host) or "." not in host:
        raise ValueError("invalid public provider hostname")
    if host.endswith((".localhost", ".local", ".internal", ".invalid", ".test")):
        raise ValueError("private or test domain not admissible")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("literal IP source prohibited")
    return parsed


def extract_static_model(source: str) -> dict:
    if source.count(MODEL_ANCHOR) != 1:
        raise ValueError("no unique canonical static provider model")
    start = source.index(MODEL_ANCHOR) + len(MODEL_ANCHOR)
    model, consumed = json.JSONDecoder().raw_decode(source[start:])
    if not isinstance(model, dict) or not source[start + consumed:].lstrip().startswith(")"):
        raise ValueError("provider model is not a trusted JSON object")
    return model


def find_fixture(value, fixture: str):
    if isinstance(value, list):
        for item in value:
            found = find_fixture(item, fixture)
            if found:
                return found
    elif isinstance(value, dict):
        if value.get("slug") == fixture and isinstance(value.get("fixture"), dict):
            return value
        for item in value.values():
            found = find_fixture(item, fixture)
            if found:
                return found
    return None


def prepare(root: Path, provider: str, fixture: str, source_sha: str) -> dict:
    root = root.resolve()
    if not IDENT.fullmatch(provider) or not IDENT.fullmatch(fixture) or not SHA40.fullmatch(source_sha):
        raise ValueError("provider, fixture and source SHA must be canonical")
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    rows = [r for r in manifest.get("scrapers") or []
            if isinstance(r, dict) and str(r.get("id") or "").lower() == provider
            and r.get("enabled") is True]
    if len(rows) != 1:
        raise ValueError("one enabled canonical provider required")
    p = (root / str(rows[0].get("filename") or "")).resolve()
    if not p.is_relative_to(root / "providers") or not p.is_file():
        raise ValueError("published provider JS is not inside canonical providers/")
    payload = p.read_bytes()
    model = extract_static_model(payload.decode("utf-8"))
    if str(model.get("providerId") or "").lower() != provider:
        raise ValueError("provider model identifier is not the active source")
    recipe = model.get("apiRecipe")
    if not isinstance(recipe, dict) or recipe.get("strictIdentity") is not True:
        raise ValueError("only established strict-identity direct API recipes are supported")
    if type(recipe.get("proofModelVersion")) is not int or recipe["proofModelVersion"] < 5:
        raise ValueError("API recipe has no current route proof authority")
    if recipe.get("allowGenericFallback") is not False:
        raise ValueError("fallback API search cannot be independently attributed")
    lab = json.loads((root / ".github/triggers/nuvio-client-lab.json").read_text(encoding="utf-8"))
    test = find_fixture(lab, fixture)
    if not test or provider not in [str(x).lower() for x in test.get("providers") or []]:
        raise ValueError("requested provider is not in this official native fixture")
    media = test["fixture"]
    lane = media.get("mediaType")
    if lane not in ("movie", "tv", "anime"):
        raise ValueError("invalid native semantic lane")
    title = str(media.get("title") or "").strip()
    if not title or len(title) > 160 or re.search(r"[\x00-\x1f]", title):
        raise ValueError("invalid non-sensitive fixture search title")
    base = public_https(str(recipe.get("base") or ""))
    route = str(recipe.get("searchRoute") or "")
    if route.count("{query}") != 1 or not route.startswith("/") or re.search(
        r"[^A-Za-z0-9_/?&=+{}%.-]", route
    ):
        raise ValueError("unsupported fixed public search API contract")
    route = route.replace("{query}", quote(title, safe=""))
    if any(x in route for x in ("{", "}", "//", "..")):
        raise ValueError("unresolved or unsafe search route")
    url = urlunsplit((base.scheme, base.netloc, base.path.rstrip("/") + route, "", ""))
    public_https(url)
    headers = {}
    for key, value in (recipe.get("requestHeaders") or {}).items():
        name = str(key).lower()
        text = str(value)
        if name not in HEADER_ALLOWLIST or not text or len(text) > 500:
            raise ValueError("unexpected API recipe header")
        if any(c in text for c in "\r\n\x00"):
            raise ValueError("newline/header injection")
        if name in ("origin", "referer"):
            public_https(text)
        headers[name] = text
    digest = hashlib.sha256(payload).hexdigest()
    return {
        "schemaVersion": 1,
        "provider": provider,
        "fixture": fixture,
        "mediaType": lane,
        "sourceNiakvioSha": source_sha,
        "providerArtifactSha256": digest,
        "searchUrl": url,
        "searchUrlSha256": hashlib.sha256(url.encode()).hexdigest(),
        "headers": headers,
        "networkRequestScope": "public_source_search_only",
        "mediaPlaybackAuthority": False,
        "providerMutationAuthority": False,
    }


def classify(prepared: dict, jvm_raw: str, node: dict | None) -> dict:
    lines = [line.partition("NIAKVIO_WAF_OKHTTP=")[2] for line in jvm_raw.splitlines()
             if line.startswith("NIAKVIO_WAF_OKHTTP=")]
    if len(lines) != 1:
        raise ValueError("expected exactly one raw JVM OkHttp diagnostic envelope")
    outcome = json.loads(lines[0])
    attempts = outcome.get("attempts")
    if not isinstance(attempts, list) or not 1 <= len(attempts) <= 3:
        raise ValueError("malformed JVM attempts")
    report = []
    for row in attempts:
        status = row.get("status")
        state = row.get("outcome")
        exception = row.get("error")
        if type(status) is not int or not 0 <= status <= 599 or state not in SAFE_OUTCOMES:
            raise ValueError("untrusted JVM response classification")
        report.append({
            "httpStatus": status,
            "result": state,
            "exceptionClass": exception if exception in ERROR_CLASSES else
                ("other" if exception else "none"),
        })
    stream_count = None
    if isinstance(node, dict):
        if (node.get("sourceNiakvioSha") != prepared["sourceNiakvioSha"]
                or node.get("providerArtifactSha256") != prepared["providerArtifactSha256"]
                or node.get("provider") != prepared["provider"]
                or node.get("fixture") != prepared["fixture"]
                or any(node.get(flag) is not False for flag in (
                    "proofAuthority", "nativePlaybackAuthority", "publicationAuthority",
                ))):
            raise ValueError("Node control is not exact source/fixture non-authorizing evidence")
        if type(node.get("streamCount")) is int and 0 <= node["streamCount"] <= 40:
            stream_count = node["streamCount"]
    return {
        "schemaVersion": 1,
        "sourceNiakvioSha": prepared["sourceNiakvioSha"],
        "provider": prepared["provider"],
        "fixture": prepared["fixture"],
        "providerArtifactSha256": prepared["providerArtifactSha256"],
        "sourceSearchUrlSha256": prepared["searchUrlSha256"],
        "jvm": report,
        "nodeWorkerStreamCount": stream_count,
        "directApiContract": True,
        "networkScope": "github_runner_jvm_not_android",
        "sameRequestNetwork": False,
        "nativePlaybackAuthority": False,
        "providerMutationAuthority": False,
        "publicationAuthority": False,
        "proofAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "classify"))
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--provider", default="purstream")
    parser.add_argument("--fixture", default="interstellar")
    parser.add_argument("--source-sha", default="")
    parser.add_argument("--prepared", type=Path)
    parser.add_argument("--jvm-log", type=Path)
    parser.add_argument("--node", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    a = parser.parse_args()
    if a.command == "prepare":
        result = prepare(a.root, a.provider, a.fixture, a.source_sha)
    else:
        if not a.prepared or not a.jvm_log:
            parser.error("classify requires the temporary prepare and JVM outputs")
        prepared = json.loads(a.prepared.read_text(encoding="utf-8"))
        node = json.loads(a.node.read_text(encoding="utf-8")) if a.node and a.node.exists() else None
        result = classify(prepared, a.jvm_log.read_text(encoding="utf-8"), node)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        "FIELD_PROVIDER_API_TRANSPORT provider=" + result["provider"]
        + " fixture=" + result["fixture"]
        + (" prepared=true" if a.command == "prepare" else
           " jvm_status=" + str(result["jvm"][0]["httpStatus"])
           + " jvm_class=" + result["jvm"][0]["result"]
           + " node_streams=" + str(result["nodeWorkerStreamCount"]))
        + " source_pinned=true proof_authority=false"
    )


if __name__ == "__main__":
    main()

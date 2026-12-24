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
import socket
import ssl
import urllib.error
import urllib.request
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
    # Global and France-only providers are published in disjoint canonical
    # manifests. Resolve both so a VF-only provider (for example purstream)
    # is still read from its exact published bytes.
    matches: list[tuple[Path, dict]] = []
    for manifest_name in ("manifest.json", "vf/manifest.json"):
        manifest_path = root / manifest_name
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for row in manifest.get("scrapers") or []:
            if (isinstance(row, dict)
                    and str(row.get("id") or "").lower() == provider
                    and row.get("enabled") is True):
                matches.append((manifest_path.parent, row))
    if len(matches) != 1:
        raise ValueError("one enabled canonical provider required")
    base_dir, row = matches[0]
    p = (base_dir / str(row.get("filename") or "")).resolve()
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
        # Ephemeral only: stored in RUNNER_TEMP, NEVER copied into artifacts.
        "queryTitle": title,
        "identityIdFields": [str(x) for x in (recipe.get("idFields") or ["id"])[:8] if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,60}",str(x))],
        "identityTitleFields": [str(x) for x in (recipe.get("titleFields") or ["title"])[:8] if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,60}",str(x))],
        # Private runner-only second-hop recipe, never included in the published
        # body-shape diagnostics. All values originate in exact active JS.
        "resolverBase": str(recipe.get("base") or ""),
        "resolverMovieRoute": str(recipe.get("movieRoute") or ""),
        "resolverEpisodeRoute": str(recipe.get("episodeRoute") or ""),
        "resolverSourceFields": [str(x) for x in (recipe.get("sourceFields") or ["stream_url","url"])[:8] if re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{0,60}",str(x))],
        "fixtureSeason": media.get("season"),
        "fixtureEpisode": media.get("episode"),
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



MAX_API_SHAPE_BYTES = 262144

def _safe_label(value: str) -> str:
    return re.sub(r"[\W_]+", " ", str(value or "").casefold(), flags=re.UNICODE).strip()

def inspect_api_search_body(content: bytes, *, status: int, title: str,
                            id_fields: list[str], title_fields: list[str],
                            content_type: str = "") -> dict:
    """No body, title, raw URL, header, token or returned candidate is published."""
    shape = {
        "httpStatus": status if type(status) is int and 0 <= status <= 599 else 0,
        "result": "non_json_response",
        "rootType": "unknown",
        "idBearingRows": 0,
        "titleBearingRows": 0,
        "completeCandidateRows": 0,
        "exactTitleRows": 0,
        "bodyTruncated": False,
        "httpContentTypeClass": "json" if "json" in content_type.casefold() else
            ("html" if "html" in content_type.casefold() else "other"),
    }
    if len(content) > MAX_API_SHAPE_BYTES:
        shape["result"] = "bounded_body_exceeded"
        shape["bodyTruncated"] = True
        return shape
    try:
        data = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        prefix = content[:512].lstrip().lower()
        shape["result"] = "html_instead_of_json" if (
            prefix.startswith((b"<!doctype html",b"<html",b"<head",b"<body"))
        ) else "non_json_response"
        return shape
    shape["rootType"] = "object" if isinstance(data, dict) else (
        "array" if isinstance(data, list) else "scalar"
    )
    expected = _safe_label(title)
    # Strictly bounded tree walk, no arbitrary object values persisted.
    queue: list[tuple[object, int]] = [(data,0)]
    visited = 0
    while queue and visited < 1800:
        item,depth = queue.pop()
        visited += 1
        if isinstance(item, list) and depth < 6:
            queue.extend((x,depth+1) for x in reversed(item[:250]))
        elif isinstance(item, dict):
            has_id = any(item.get(k) is not None and str(item[k]).strip() for k in id_fields)
            has_title = any(isinstance(item.get(k),str) and item[k].strip() for k in title_fields)
            if has_id:
                shape["idBearingRows"] += 1
            if has_title:
                shape["titleBearingRows"] += 1
            if has_id and has_title:
                shape["completeCandidateRows"] += 1
                if any(_safe_label(item.get(k)) == expected for k in title_fields):
                    shape["exactTitleRows"] += 1
            if depth < 6:
                # A nested untrusted URL/HTML is never accessed; only JSON structures.
                queue.extend((x,depth+1) for x in list(item.values())[:250]
                             if isinstance(x,(dict,list)))
    if shape["exactTitleRows"] > 0:
        shape["result"] = "json_exact_title_candidate"
    elif shape["completeCandidateRows"] > 0:
        shape["result"] = "json_candidates_other_title"
    else:
        shape["result"] = "json_no_candidate"
    return shape

class _SamePublicHostRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, host: str):
        super().__init__()
        self.host = host
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = public_https(newurl)
        if parsed.hostname != self.host:
            raise ValueError("redirect_outside_canonical_public_search_host")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def live_api_search_shape(prepared: dict) -> dict:
    """One bounded NO_PROXY HTTP GET. Diagnostic evidence, never playback."""
    parsed = public_https(prepared.get("searchUrl",""))
    if prepared.get("networkRequestScope") != "public_source_search_only":
        raise ValueError("not a prepared static public search")
    if len(str(prepared.get("queryTitle") or "")) not in range(1,161):
        raise ValueError("missing private fixture title")
    if hashlib.sha256(prepared["searchUrl"].encode()).hexdigest() != prepared.get("searchUrlSha256"):
        raise ValueError("search URL hash mismatch")
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _SamePublicHostRedirect(parsed.hostname),
    )
    safe_headers = {
        k: v for k,v in (prepared.get("headers") or {}).items()
        if k in HEADER_ALLOWLIST and isinstance(v,str) and len(v) <= 500
    }
    request = urllib.request.Request(prepared["searchUrl"], headers=safe_headers, method="GET")
    status = 0
    mime = ""
    content = b""
    error_class = "none"
    try:
        with opener.open(request,timeout=12) as response:
            status = response.status
            mime = response.headers.get("content-type","")
            content = response.read(MAX_API_SHAPE_BYTES + 1)
    except urllib.error.HTTPError as ex:
        status = ex.code
        mime = ex.headers.get("content-type","")
        content = ex.read(MAX_API_SHAPE_BYTES + 1)
    except (urllib.error.URLError, TimeoutError, ValueError, ssl.SSLError, OSError) as ex:
        name = type(ex).__name__
        error_class = name if name in {
            "URLError","TimeoutError","SSLError","gaierror","ConnectionResetError",
            "ConnectionRefusedError"
        } else "other_transport_error"
    result = inspect_api_search_body(
        content, status=status, title=prepared["queryTitle"],
        id_fields=prepared.get("identityIdFields") or ["id"],
        title_fields=prepared.get("identityTitleFields") or ["title"],
        content_type=mime,
    )
    if error_class != "none":
        result["result"] = "transport_error"
    result.update({
        "schemaVersion":1,
        "transportProfile":"runner_python_stdlib_no_proxy_not_android",
        "transportErrorClass":error_class,
        "provider":prepared["provider"],
        "fixture":prepared["fixture"],
        "sourceNiakvioSha":prepared["sourceNiakvioSha"],
        "providerArtifactSha256":prepared["providerArtifactSha256"],
        "sourceSearchUrlSha256":prepared["searchUrlSha256"],
        "networkScope":"public_source_search_only",
        "proofAuthority":False,"publicationAuthority":False,
        "nativePlaybackAuthority":False,"providerMutationAuthority":False,
        "rawAddressRetained":False,"headersRetained":False,"bodyRetained":False,
        "identityProofAuthority":False,
    })
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("prepare", "classify", "shape"))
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
    elif a.command == "shape":
        if not a.prepared:
            parser.error("shape requires the private prepared recipe")
        prepared = json.loads(a.prepared.read_text(encoding="utf-8"))
        result = live_api_search_shape(prepared)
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
        + (" prepared=true" if a.command == "prepare" else (
           " response_shape=" + result["result"]
           + " status=" + str(result["httpStatus"])
           + " exact_title_candidates=" + str(result["exactTitleRows"])
           if a.command == "shape" else
           " jvm_status=" + str(result["jvm"][0]["httpStatus"])
           + " jvm_class=" + result["jvm"][0]["result"]
           + " node_streams=" + str(result["nodeWorkerStreamCount"])))
        + " source_pinned=true proof_authority=false"
    )


if __name__ == "__main__":
    main()

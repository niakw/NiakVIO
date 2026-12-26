#!/usr/bin/env python3
"""A provider that needs login or operator secrets must not enter onboarding."""
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("add_provider_credentials", ROOT / "scripts" / "add_provider.py")
assert spec and spec.loader
add_provider = importlib.util.module_from_spec(spec)
spec.loader.exec_module(add_provider)

rejected = [
    {"id": "login-flag", "requires_login": True},
    {"id": "login-camel", "requiresLogin": True},
    {"id": "account-object", "access": {"mode": "account_required"}},
    {"id": "credentials-flag", "requiresOperatorCredentials": True},
    {"id": "secret-url", "direct": "https://example.org/login"},
    {"id": "login-field", "login_url": "https://example.org/account"},
    {"id": "login-source", "sources": [{"url": "https://example.org/signin"}]},
    {"id": "login-route", "routes": ["/connexion"]},
]
for request in rejected:
    try:
        add_provider.refuse_operator_credential_provider(request["id"], request)
    except ValueError as error:
        assert "login or operator credentials" in str(error), error
        assert "history only" in str(error), error
    else:
        raise AssertionError(f"credential provider admitted: {request}")

add_provider.refuse_operator_credential_provider("normal-provider", {
    "id": "normal-provider",
    "name": "Login Streaming Guide",
    "direct": "https://stream.example",
    "description": "A harmless description that mentions login only as a word.",
    "routes": ["/search?q={query}", "/api/films?id={tmdb}"],
})
add_provider.refuse_operator_credential_provider("normal-provider", {
    "id": "normal-provider",
    "requires_login": False,
    "access": {"mode": "public"},
})

try:
    add_provider.refuse_operator_credential_provider(
        "lab-login",
        {"id": "lab-login"},
        {"providers": [{"id": "lab-login", "blocker": "requires_operator_credentials_or_login"}]},
    )
except ValueError as error:
    assert "history only" in str(error), error
else:
    raise AssertionError("lab-detected login provider admitted")

with tempfile.TemporaryDirectory() as folder:
    request_path = Path(folder) / "request.json"
    request_path.write_text(json.dumps({
        "id": "staged-login",
        "requires_login": True,
        "direct": "https://example.org",
    }), encoding="utf-8")
    try:
        add_provider.stage(request_path)
    except ValueError as error:
        assert "history only" in str(error), error
    else:
        raise AssertionError("login provider reached staging")

source = (ROOT / "scripts" / "add_provider.py").read_text(encoding="utf-8")
stage_body = source[source.index("def stage("):source.index("def refresh(")]
assert stage_body.index("refuse_non_provider_archive(provider_id, request)") < stage_body.index(
    "refuse_operator_credential_provider(provider_id, request)"
)
finalize_body = source[source.index("def finalize("):source.index("def main(")]
assert finalize_body.index("operator_credential_reason(provider_id, current, report)") < finalize_body.index(
    "active = all_playable and safety_pass"
)
assert "archive_operator_credential_provider(" in finalize_body
assert "onboarding refused, history only" in source

print("Provider onboarding credential refusal contract passed")

#!/usr/bin/env python3
"""Emit only allowlisted Node context-differential facts for the native Brain.

Input sidecar can contain untrusted strings and media URL digests: never print
the input, exceptions, URL, token, host, or digest. Publication is forbidden.
"""
import argparse
import json
import re
from pathlib import Path

SHA40 = re.compile(r"[0-9a-f]{40}\Z")
PROVIDER = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}\Z")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}\Z")
KNOWN = {
    "not_run", "minimal_failed", "invalid_comparison", "empty_context",
    "overlap_observed", "no_exact_overlap",
}


def format_marker(source, provider, fixture, sha):
    # Fail closed without logging attacker-controlled parse errors.
    try:
        if (not PROVIDER.fullmatch(provider) or not FIXTURE.fullmatch(fixture)
                or not SHA40.fullmatch(sha)):
            raise ValueError("invalid_scope")
        content = Path(source).read_text(encoding="utf-8")
        data = json.loads(content)
        if not isinstance(data, dict):
            raise ValueError("invalid_document")
        if (data.get("schemaVersion") != 1
                or data.get("authority") != "current-byte-provider-identity-sidecar"
                or data.get("provider") != provider
                or data.get("fixture") != fixture
                or data.get("sourceNiakvioSha") != sha
                or data.get("rawAddressRetained") is not False
                or data.get("proofAuthority") is not False
                or data.get("publicationAuthority") is not False):
            raise ValueError("invalid_provenance")
        comparison = data.get("nodeContextUrlComparison")
        if (not isinstance(comparison, dict)
                or comparison.get("status") not in KNOWN
                or comparison.get("proofAuthority") is not False
                or comparison.get("publicationAuthority") is not False
                or comparison.get("rawAddressRetained") is not False):
            raise ValueError("invalid_comparison")
        status = comparison["status"]
        overlap = comparison.get("exactUrlOverlap")
        if status == "overlap_observed":
            valid = type(overlap) is int and 1 <= overlap <= 40
        elif status in ("no_exact_overlap", "empty_context"):
            valid = type(overlap) is int and overlap == 0
        else:
            valid = overlap is None
        if not valid:
            raise ValueError("inconsistent_overlap")
        return (
            f"FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider={provider} "
            f"fixture={fixture} relation={status} "
            f"exact_url_overlap={overlap if overlap is not None else 'unavailable'} "
            "proof_authority=false publication_authority=false "
            "provider_mutation_allowed=false raw_address_retained=false"
        )
    except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        return ("FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv state=unavailable "
                "proof_authority=false publication_authority=false "
                "provider_mutation_allowed=false raw_address_retained=false")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sidecar", required=True, type=Path)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    print(format_marker(args.sidecar, args.provider, args.fixture, args.source_sha))


if __name__ == "__main__":
    main()

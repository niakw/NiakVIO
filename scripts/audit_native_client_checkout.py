#!/usr/bin/env python3
"""Fail closed when a native human-UX lab mutates official Nuvio runtime code.

The machine-readable source of truth is automation/native-human-ux-policy.json.
The same file also persists validated lab profiles and known job blockers so later
runs reuse proven assumptions instead of re-opening the harness after every failure.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POLICY_PATH = ROOT / "automation/native-human-ux-policy.json"
API_POST_PATH_PREFIX = "/api/"

REQUIRED_PROFILE_IDS = ("common", "tv", "mobile", "desktop")
REQUIRED_BLOCKER_IDS = {
    "stale-repository-http-instrumentation-contract",
    "stale-tv-bootstrap-wrapper-contract",
    "stale-tv-bootstrap-alias-contract",
    "reader-run-cancellation-churn",
    "repository-http-evidence-gap-after-instrumentation-disable",
    "actions-log-blob-not-ready",
    "tv-uiautomator-audit-whitelist-drift",
    "tracked-official-runtime-token-false-positive",
    "residential-macos-magicdns-bootstrap-order",
}


def load_policy() -> dict:
    if not POLICY_PATH.is_file():
        raise SystemExit(f"native human-UX policy missing: {POLICY_PATH}")
    try:
        policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    except Exception as error:
        raise SystemExit(f"native human-UX policy is invalid JSON: {error}") from error
    if int(policy.get("version") or 0) < 4:
        raise SystemExit("native human-UX policy version must include persistent profile/blocker memory")
    if policy.get("mode") != "human-ux-observation-only":
        raise SystemExit("native human-UX policy mode must remain human-ux-observation-only")

    change_control = policy.get("change_control") or {}
    for flag in (
        "policy_file_is_source_of_truth",
        "audit_must_read_this_file",
        "persistent_profiles_are_source_of_truth",
        "job_blocker_memory_is_source_of_truth",
    ):
        if change_control.get(flag) is not True:
            raise SystemExit(f"native human-UX policy must keep {flag}=true")
    if change_control.get("default_on_ambiguity") != "fail-closed":
        raise SystemExit("native human-UX policy must remain fail-closed")

    harness = policy.get("harness_change_control") or {}
    if harness.get("default") != "locked-do-not-modify":
        raise SystemExit("native harness must remain locked by default")
    if harness.get("change_policy") != "only-when-faithful-observation-is-blocked":
        raise SystemExit("native harness change policy must remain observation-blocker-only")
    required_before_change = set(harness.get("required_before_change") or [])
    if "consult persistent_profiles and job_blocker_memory" not in required_before_change:
        raise SystemExit("native harness changes must consult persistent profile/blocker memory first")

    profiles = policy.get("persistent_profiles") or {}
    if profiles.get("schema_version") != 1 or profiles.get("reuse_rule") != "reuse-before-rediagnosis":
        raise SystemExit("native persistent profile memory contract is missing or invalid")
    for profile_id in REQUIRED_PROFILE_IDS:
        profile = profiles.get(profile_id) or {}
        if profile.get("status") != "validated-and-reusable":
            raise SystemExit(f"native persistent profile is not reusable: {profile_id}")
    if profiles["common"].get("human_ux_acceptance_requires_real_ui_path") is not True:
        raise SystemExit("common native profile must require the real UI path")
    if profiles["common"].get("component_probes_are_diagnostic_only") is not True:
        raise SystemExit("common native profile must keep component probes diagnostic-only")
    if profiles["common"].get("production_player_first") is not True:
        raise SystemExit("common native profile must keep production-player-first ordering")

    blocker_memory = policy.get("job_blocker_memory") or {}
    if blocker_memory.get("schema_version") != 1:
        raise SystemExit("native job blocker memory schema is missing")
    if blocker_memory.get("consult_before_harness_change") is not True:
        raise SystemExit("native job blocker memory must be consulted before harness changes")
    entries = blocker_memory.get("entries") or []
    blocker_ids = [str(row.get("id") or "") for row in entries if isinstance(row, dict)]
    if len(blocker_ids) != len(set(blocker_ids)):
        raise SystemExit("native job blocker memory contains duplicate ids")
    missing_blockers = sorted(REQUIRED_BLOCKER_IDS - set(blocker_ids))
    if missing_blockers:
        raise SystemExit("native job blocker memory lost required entries: " + ", ".join(missing_blockers))
    for row in entries:
        if not isinstance(row, dict):
            raise SystemExit("native job blocker memory contains a non-object entry")
        for key in ("id", "status", "signature", "cause"):
            if not str(row.get(key) or "").strip():
                raise SystemExit(f"native job blocker entry missing {key}: {row.get('id') or '<unknown>'}")
        if row.get("status") == "resolved" and not str(row.get("never_repeat") or "").strip():
            raise SystemExit(f"resolved native blocker lacks never_repeat guard: {row.get('id')}")

    for key in ("allowed_checkout_changes", "allowed_gradle_additions", "forbidden_checkout_tokens"):
        if not policy.get(key):
            raise SystemExit(f"native human-UX policy missing non-empty {key}")
    guards = policy.get("diagnostic_runtime_guards") or {}
    if guards:
        if int(guards.get("schema_version") or 0) != 1:
            raise SystemExit("native diagnostic runtime guard schema is missing or invalid")
        if guards.get("authority") != "component_probe_diagnostic_only":
            raise SystemExit("diagnostic runtime guards must stay diagnostic-only")
        if guards.get("human_ux_proof_authority") is not False:
            raise SystemExit("diagnostic runtime guards cannot claim human-UX proof authority")
        if guards.get("production_promotion_authority") is not False:
            raise SystemExit("diagnostic runtime guards cannot claim production promotion authority")
        patches = guards.get("allowed_patches") or []
        if not isinstance(patches, list) or not patches:
            raise SystemExit("diagnostic runtime guards require an explicit patch list")
        for patch in patches:
            if not isinstance(patch, dict):
                raise SystemExit("diagnostic runtime guard entry must be an object")
            for key in ("id", "client", "path", "marker"):
                if not str(patch.get(key) or "").strip():
                    raise SystemExit(f"diagnostic runtime guard entry missing {key}")
            if not re.fullmatch(r"[A-Z0-9_]{8,96}", str(patch.get("marker") or "")):
                raise SystemExit("diagnostic runtime guard marker must be an uppercase token")
            if not str(patch.get("path") or "").endswith(".kt"):
                raise SystemExit("diagnostic runtime guard path must be a Kotlin source")
            timeout = patch.get("postCallTimeoutMs")
            if not isinstance(timeout, int) or isinstance(timeout, bool) or not 1000 <= timeout <= 10000:
                raise SystemExit("diagnostic runtime guard timeout must be bounded to 1-10 seconds")
            api_timeout = patch.get("postApiCallTimeoutMs")
            if (not isinstance(api_timeout, int) or isinstance(api_timeout, bool)
                    or not 1000 <= api_timeout <= 20000):
                raise SystemExit("diagnostic runtime guard API timeout must be bounded to 1-20 seconds")
            challenge_timeout = patch.get("challengeFastFailTimeoutMs")
            if (not isinstance(challenge_timeout, int) or isinstance(challenge_timeout, bool)
                    or not 100 <= challenge_timeout <= 10000):
                raise SystemExit("diagnostic runtime guard challenge fast-fail timeout must be bounded to 0.1-10 seconds")
            challenge_budget = patch.get("challengeFastFailBudget")
            if (not isinstance(challenge_budget, int) or isinstance(challenge_budget, bool)
                    or not 1 <= challenge_budget <= 4):
                raise SystemExit("diagnostic runtime guard challenge fast-fail budget must be bounded to 1-4")
            for prefix_key in ("challengeFastFailPathPrefix", "challengeFastFailResetGetPathPrefix"):
                prefix = patch.get(prefix_key)
                if not isinstance(prefix, str) or not re.fullmatch(r"/[a-z0-9/_-]{1,32}/?", prefix):
                    raise SystemExit(f"diagnostic runtime guard {prefix_key} is invalid")
    return policy


POLICY = load_policy()
ALLOWED_PREFIXES = {
    str(client): tuple(str(value) for value in values)
    for client, values in POLICY["allowed_checkout_changes"].items()
}
ALLOWED_GRADLE_ADDITIONS = {
    str(client): tuple(str(value) for value in values)
    for client, values in POLICY["allowed_gradle_additions"].items()
}
FORBIDDEN_DIFF_TOKENS = tuple(str(value) for value in POLICY["forbidden_checkout_tokens"])


def _run(repo: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    return proc.stdout


def _status_paths(repo: Path) -> list[str]:
    paths: list[str] = []
    for line in _run(repo, "status", "--porcelain=v1", "--untracked-files=all").splitlines():
        if not line.strip():
            continue
        raw = line[3:]
        if " -> " in raw:
            raw = raw.split(" -> ", 1)[1]
        paths.append(raw.strip())
    return paths


def _path_allowed(client: str, path: str) -> bool:
    return any(path == prefix or path.startswith(prefix) for prefix in ALLOWED_PREFIXES[client])


DIAGNOSTIC_GUARDS = POLICY.get("diagnostic_runtime_guards") or {}
DIAGNOSTIC_GUARD_BY_PATH = {
    (str(row.get("client") or "").strip().lower(), str(row.get("path") or "").strip()): row
    for row in (DIAGNOSTIC_GUARDS.get("allowed_patches") or [])
    if isinstance(row, dict)
}


def _diagnostic_guard_spec(client: str, path: str) -> dict | None:
    return DIAGNOSTIC_GUARD_BY_PATH.get((client, path))


def _audit_diagnostic_guard_diff(repo: Path, relative: str, spec: dict) -> None:
    diff = _run(repo, "diff", "HEAD", "--no-ext-diff", "--unified=0", "--", relative)
    if not diff.strip():
        raise SystemExit(f"diagnostic runtime guard path is not tracked or unchanged: {relative}")
    added: list[str] = []
    removed: list[str] = []
    for line in diff.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            added.append(line[1:].strip())
        elif line.startswith("-"):
            removed.append(line[1:].strip())
    timeout = int(spec["postCallTimeoutMs"])
    api_timeout = int(spec["postApiCallTimeoutMs"])
    challenge_timeout = int(spec["challengeFastFailTimeoutMs"])
    challenge_budget = int(spec["challengeFastFailBudget"])
    challenge_prefix = str(spec["challengeFastFailPathPrefix"])
    challenge_reset = str(spec["challengeFastFailResetGetPathPrefix"])
    marker = str(spec["marker"])
    diagnostic_marker = str(spec.get("failureDiagnosticMarker") or "")
    if diagnostic_marker != "NIAKVIO_TV_FETCH_FAILURE_DIAGNOSTIC_V1":
        raise SystemExit("diagnostic runtime guard failure marker is missing or invalid")
    expected_added = sorted([
        f"private const val POST_FETCH_TIMEOUT_MS = {timeout:_}L",
        f"private const val POST_API_TIMEOUT_MS = {api_timeout:_}L",
        f"private const val CHALLENGE_FAST_FAIL_TIMEOUT_MS = {challenge_timeout:_}L",
        f"private var tvChallengeFastFailRemaining = {challenge_budget}",
        f"// {marker}",
        'val fetchPath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { "" }',
        f'if (method.equals("GET", ignoreCase = true) && fetchPath.startsWith("{challenge_reset}")) {{',
        f"tvChallengeFastFailRemaining = {challenge_budget}",
        "}",
        'val isBoundedPost = method.equals("POST", ignoreCase = true)',
        f'val challengeFastFailGet = method.equals("GET", ignoreCase = true) && fetchPath.startsWith("{challenge_prefix}") && tvChallengeFastFailRemaining > 0',
        "if (challengeFastFailGet) tvChallengeFastFailRemaining -= 1",
        f'val postTimeoutMs = if (isBoundedPost && fetchPath.startsWith("{API_POST_PATH_PREFIX}")) POST_API_TIMEOUT_MS else POST_FETCH_TIMEOUT_MS',
        "val boundedClient = when {",
        "challengeFastFailGet -> client.newBuilder()",
        ".callTimeout(CHALLENGE_FAST_FAIL_TIMEOUT_MS, TimeUnit.MILLISECONDS)",
        ".build()",
        "isBoundedPost -> client.newBuilder()",
        ".callTimeout(postTimeoutMs, TimeUnit.MILLISECONDS)",
        ".build()",
        "else -> client",
        "}",
        "val call = boundedClient.newCall(request)",
        "var fetchStartedAtNs = System.nanoTime()",
        'val diagnosticHost = try { java.net.URI(url).host.orEmpty().lowercase() } catch (_e: Exception) { "" }',
        'val diagnosticPath = try { java.net.URI(url).path.orEmpty() } catch (_e: Exception) { "" }',
        'val diagnosticHostBucket = if (diagnosticHost.isEmpty()) "none" else "h" + Math.floorMod(diagnosticHost.hashCode(), 16)',
        "val diagnosticPathClass = when {",
        'diagnosticPath.endsWith(".m3u8", true) || diagnosticPath.contains("/hls", true) -> "hls_path"',
        'diagnosticPath.endsWith(".mpd", true) -> "dash_path"',
        'diagnosticPath.contains("/subs", true) -> "subs_path"',
        'diagnosticPath.contains("/streams", true) -> "streams_path"',
        'diagnosticPath.startsWith("/api/") -> "api_path"',
        'diagnosticPath.startsWith("/altcha", true) -> "altcha_path"',
        'else -> "other_path"',
        "}",
        "val diagnosticMethod = when (method.uppercase()) {",
        '"GET" -> "GET"',
        '"POST" -> "POST"',
        'else -> "OTHER"',
        "}",
        "val diagnosticErrorKind = when {",
        'e is java.net.SocketTimeoutException -> "socket_timeout"',
        'e is java.io.InterruptedIOException -> "interrupted_io"',
        'e.message?.contains("timeout", ignoreCase = true) == true -> "timeout_message"',
        'else -> "other"',
        "}",
        "val diagnosticElapsedMs = ((System.nanoTime() - fetchStartedAtNs) / 1_000_000L).coerceIn(0L, 120_000L)",
        f'Log.e(TAG, "{diagnostic_marker} method=$diagnosticMethod path_class=$diagnosticPathClass '
        f'host_bucket=$diagnosticHostBucket elapsed_ms=$diagnosticElapsedMs error_kind=$diagnosticErrorKind")',
    ])
    expected_removed = ["val call = client.newCall(request)"]
    if sorted(added) != expected_added or sorted(removed) != expected_removed:
        raise SystemExit(
            "native human-UX lab diagnostic runtime guard diff is not the exact policy patch: "
            + relative
        )
    content = _read_changed_file(repo, relative)
    if content.count(f"// {marker}") != 1:
        raise SystemExit("diagnostic runtime guard marker missing from patched runtime")
    if content.count(diagnostic_marker) != 1:
        raise SystemExit("diagnostic runtime guard failure marker missing from patched runtime")
    if content.count("val call = client.newCall(request)") != 0:
        raise SystemExit("diagnostic runtime guard left the original unbounded call")


def _audit_gradle_diff(client: str, diff: str) -> None:
    allowed = set(ALLOWED_GRADLE_ADDITIONS.get(client, ()))
    for line in diff.splitlines():
        if not line.startswith("+") or line.startswith("+++"):
            continue
        value = line[1:].strip()
        if not value or value in {"{", "}"}:
            continue
        if value not in allowed:
            raise SystemExit(f"native lab forbidden Gradle mutation ({client}): {value}")


def _read_changed_file(repo: Path, relative: str) -> str:
    path = repo / relative
    if not path.is_file():
        return ""
    if path.suffix.lower() not in {".kt", ".java", ".kts", ".xml", ".gradle", ".properties", ".txt"}:
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def _added_diff_text(diff: str) -> str:
    return "\n".join(line[1:] for line in diff.splitlines()
                      if line.startswith("+") and not line.startswith("+++"))


def audit_checkout(repo: Path, client: str) -> None:
    repo = Path(repo).resolve()
    client = str(client).strip().lower()
    if client not in ALLOWED_PREFIXES:
        raise SystemExit(f"unsupported native client audit target: {client}")
    if not (repo / ".git").exists():
        raise SystemExit(f"native client checkout is not a git repository: {repo}")

    paths = _status_paths(repo)
    guarded_paths: list[str] = []
    forbidden_paths: list[str] = []
    for path in paths:
        guard = _diagnostic_guard_spec(client, path)
        if guard is not None:
            _audit_diagnostic_guard_diff(repo, path, guard)
            guarded_paths.append(path)
        elif not _path_allowed(client, path):
            forbidden_paths.append(path)
    if forbidden_paths:
        raise SystemExit(
            "native human-UX lab mutated runtime-owned path(s): " + ", ".join(forbidden_paths[:20])
        )

    tracked_diff = _run(repo, "diff", "--no-ext-diff", "--unified=0", "--")
    untracked = {x.strip() for x in _run(repo, "ls-files", "--others", "--exclude-standard").splitlines() if x.strip()}
    changed_text = _added_diff_text(tracked_diff) + "\n" + "\n".join(
        _read_changed_file(repo, path) for path in paths if path in untracked
    )
    for token in FORBIDDEN_DIFF_TOKENS:
        if token in changed_text:
            raise SystemExit(f"native human-UX lab introduced forbidden runtime mutation: {token}")

    gradle_path = {
        "mobile": "composeApp/build.gradle.kts",
        "tv": "app/build.gradle.kts",
    }.get(client)
    if gradle_path and gradle_path in paths:
        _audit_gradle_diff(
            client,
            _run(repo, "diff", "--no-ext-diff", "--unified=0", "--", gradle_path),
        )

    blocker_count = len(POLICY["job_blocker_memory"]["entries"])
    print(
        f"FIELD_NATIVE_CHECKOUT_AUDIT client={client} changed_paths={len(paths)} "
        f"policy_version={POLICY.get('version')} persistent_profile=true "
        f"known_blockers={blocker_count} "
        f"runtime_mutation={'true' if guarded_paths else 'false'} "
        f"diagnostic_runtime_guards={len(guarded_paths)} status=ok"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("client", choices=tuple(ALLOWED_PREFIXES))
    parser.add_argument("repo")
    args = parser.parse_args()
    audit_checkout(Path(args.repo), args.client)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Import official Android-TV emulator diagnoses into source-pinned Brain memory.

The native emulator remains in its existing GitHub Actions workflow. This
consumer reads only its already-redacted *-brain.json outputs, never raw
logcat, player URLs, HTTP headers, credentials or screenshots.

All imported observations are hypotheses, not provider mutation, successful
playback, or publication authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

SHA40 = re.compile(r"[0-9a-f]{40}")
SHA64 = re.compile(r"[0-9a-f]{64}")
IDENT = re.compile(r"[a-z0-9][a-z0-9_-]{0,95}")
FIXTURE = re.compile(r"[a-z0-9][a-z0-9-]{0,95}")
HOST = re.compile(r"(?=.{1,253}$)[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?")
LANES = {"movie", "tv", "anime"}
QUICKJS_PHASES = {"call", "result", "error", "missing_export"}
NATIVE_RUNTIME_PHASES = {
    "async_fetch_error", "fetch_error", "execution_error", "result_parse_error",
    "response_decode_error", "fetch_status", "compile_error",
}
NATIVE_RUNTIME_CATEGORIES = {
    "none", "tls_error", "dns_error", "timeout", "connection_error",
    "http_error", "runtime_error", "unclassified_runtime_error",
}
NATIVE_RUNTIME_HTTP_CLASSES = {"unknown", "1xx", "2xx", "3xx", "4xx", "5xx"}
NATIVE_RUNTIME_RESOURCE_HINTS = {
    "unknown", "hls_manifest", "dash_manifest", "episode_script",
    "javascript_asset", "search_path_hint", "episode_path_hint",
    "player_path_hint", "tmdb_metadata", "tmdb_episode", "tmdb_other",
}
NATIVE_RUNTIME_RESPONSE_SHAPES = {
    "unknown", "empty_body", "hls_prefix", "xml_prefix", "html_prefix",
    "json_object_prefix", "json_array_prefix", "javascript_prefix",
}
TV_PROMISE_STATUSES = {"bridge_ok", "promise_delivery_gap", "baseline_failed"}
QUICKJS_CLASSES = {
    "none", "reference_error", "type_error", "syntax_error", "timeout",
    "network_error", "http_error", "unspecified_js_exception",
}
PLAYER_STATES = {
    "ready", "playing", "error", "short_media", "buffering", "unknown",
    "ended", "timeout", "not_reached", "paused",
}
PLAYER_FAILURES = {
    "healthy", "http_access", "playback_runtime_setup", "playback_player_error",
    "playback_decoder", "playback_video_format_unverified",
    "playback_http_access", "playback_http_gone", "playback_rate_limited",
    "playback_http_upstream", "playback_timeout", "playback_parser",
    "duration_identity", "terminal_media_gap",
    "runtime_contract_drift", "media_extraction_gap", "client_runtime_error",
    # Preserve the typed unresolved-media / TV-UI observation failures from
    # native_player_diagnostics.cjs. Dropping these made READY+real Media3
    # tracks look failure-free to Learning even though certification failed.
    "playback_audio_tracks_unverified", "playback_audio_languages_unverified",
    "playback_subtitle_tracks_unverified", "playback_subtitle_languages_unverified",
    "playback_audio_ui_observer_empty", "playback_subtitle_ui_observer_empty",
    "playback_telemetry_unresolved", "playback_duration_identity_unverified",
    "playback_independent_transport_conflict",
}
MAX_REPORT_BYTES = 2 * 1024 * 1024
MAX_PER_PROVIDER = 10
MAX_PROVIDERS = 140
MAX_ROWS = MAX_PROVIDERS * MAX_PER_PROVIDER
MAX_NATIVE_PROOF_DEBTS_PER_ROW = 4
PROOF_DEBT_STAGES = {
    "none", "native_stream_not_observed", "node_native_stream_hash_unmatched",
    "stream_identity_unverified", "official_player_unverified", "official_player_timeout",
    "terminal_transport_unverified", "missing_sidecar",
    "missing_rotated_sidecar", "conflicting_evidence", "unclassified",
}
PROOF_DEBT_CONTEXTS = {
    "not_run", "minimal_failed", "invalid_comparison", "empty_context",
    "overlap_observed", "no_exact_overlap", "conflicting_context_evidence",
    "not_applicable",
}
PROOF_DEBT_TEMPORAL_STATES = {
    "not_observed", "static_or_low_change",
    "transition_into_visible_scene_unverified",
    "changing_visible_scene_candidate", "visual_transition_unverified",
    "conflicting_visual_temporal_evidence",
}
PROOF_DEBT_CROSS_CAPTURE_STATES = {
    "not_observed", "cross_capture_visible_change_candidate",
    "conflicting_visual_cross_capture_evidence",
}
PROOF_DEBT_TOOLS = {
    "missing_media_identity_or_transport_proof": {
        "source_episode_identity_coordinate",
        "provider_owned_movie_title_and_runtime",
        "node_url_rotation_vs_native_final_media",
        "official_vs_node_request_context",
        "node_native_final_media_receipt",
        "official_client_extraction_trace",
        "official_player_terminal_frame_probe",
        "official_player_timeout_trace",
        "hls_segment_decode_and_topology",
        "identity_provenance_reconciliation",
    },
    "suspected_cross_work_visual_reuse": {
        "cross_work_segment_and_frame_identity",
    },
}


def sanitize_native_proof_debt(raw: Any) -> dict[str, Any] | None:
    """Whitelist only a Brain-proposed evidence task; no URL, host or digest.

    This cannot authorize provider mutation, claimed playback or a published
    fix, including when a previous ledger is externally altered.
    """
    if not isinstance(raw, dict):
        return None
    if any(raw.get(name) is not False for name in (
        "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
        "providerJsMutationAllowed", "rawAddressRetained",
    )):
        return None
    if raw.get("causalHypothesisStatus") != "unproven":
        return None
    kind = str(raw.get("kind") or "")
    stage = str(raw.get("blockedStage") or "")
    context = str(raw.get("contextRelation") or "")
    tool = str(raw.get("nextEvidenceTool") or "")
    temporal_state = str(raw.get("temporalState") or "not_observed")
    cross_capture_state = str(raw.get("crossCaptureVisualState") or "not_observed")
    if cross_capture_state not in PROOF_DEBT_CROSS_CAPTURE_STATES:
        return None
    if (temporal_state not in PROOF_DEBT_TEMPORAL_STATES
            or (temporal_state == "static_or_low_change"
                and stage != "official_player_timeout"
                and tool != "official_player_terminal_frame_probe")):
        return None
    if (kind not in PROOF_DEBT_TOOLS or stage not in PROOF_DEBT_STAGES
            or context not in PROOF_DEBT_CONTEXTS
            or tool not in PROOF_DEBT_TOOLS[kind]):
        return None
    # Fresh Brain uses fixtureB; durable Memory uses the canonical peerFixture.
    # Both forms must survive exact-source resanitization without accepting a
    # conflicting attacker-controlled pair.
    fresh_peer = safe_id(raw.get("fixtureB"), FIXTURE)
    durable_peer = safe_id(raw.get("peerFixture"), FIXTURE)
    if fresh_peer and durable_peer and fresh_peer != durable_peer:
        return None
    peer = fresh_peer or durable_peer
    if kind == "suspected_cross_work_visual_reuse":
        if (not peer or temporal_state != "not_observed"
                or cross_capture_state != "not_observed"
                or context != "not_applicable" or stage != "stream_identity_unverified"):
            return None
    elif peer or context == "not_applicable":
        return None
    return {
        "kind": kind, "blockedStage": stage, "contextRelation": context,
        "nextEvidenceTool": tool, "peerFixture": peer,
        "temporalState": temporal_state,
        "crossCaptureVisualState": cross_capture_state,
        "causalHypothesisStatus": "unproven",
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerMutationAuthority": False,
        "providerJsMutationAllowed": False, "rawAddressRetained": False,
    }


def safe_id(value: Any, pattern: re.Pattern[str]) -> str:
    value = str(value or "").strip().lower()
    return value if pattern.fullmatch(value) else ""


def safe_count(value: Any) -> int:
    return min(10000, max(0, value)) if type(value) is int else 0


def sanitize_native_gradle_build_block(raw: Any) -> dict[str, Any] | None:
    """Preserve typed, exact-fixture official-TV *nonexecution* in Brain memory.

    No native provider was loaded. The manifest artifact digest is a code
    identity reference only, explicitly NOT executed-byte or playback proof.
    No Maven URLs, dependency names, exception strings or credentials persist.
    """
    if not isinstance(raw, dict):
        return None
    provider = safe_id(raw.get("provider"), IDENT).replace("_", "-")
    fixture = safe_id(raw.get("fixture"), FIXTURE)
    if not provider or not fixture or raw.get("client") != "tv":
        return None
    if (raw.get("phase") != "gradle_dependency_resolution"
            or raw.get("cause") != "gradle_dependency_http_429"
            or raw.get("providerExecuted") is not False
            or raw.get("diagnosticOnly") is not True):
        return None
    if any(raw.get(name) is not False for name in (
        "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
        "providerJsMutationAllowed", "rawAddressRetained",
    )):
        return None
    return {
        "client": "tv", "provider": provider, "fixture": fixture,
        "phase": "gradle_dependency_resolution",
        "cause": "gradle_dependency_http_429",
        "providerExecuted": False, "diagnosticOnly": True,
        "providerJsMutationAllowed": False, "proofAuthority": False,
        "publicationAuthority": False, "nativePlaybackAuthority": False,
        "rawAddressRetained": False,
    }


def digest_for(source_root: Path, provider: str) -> tuple[str, str]:
    """Only active canonical Global/VF bytes are valid native test targets."""
    root = source_root.resolve()
    for manifest_name in ("manifest.json", "vf/manifest.json"):
        manifest_path = root / manifest_name
        manifest = json.loads(manifest_path.read_text("utf-8"))
        for row in manifest.get("scrapers") or []:
            if not isinstance(row, dict):
                continue
            if safe_id(row.get("id"), IDENT).replace("_", "-") != provider.replace("_", "-"):
                continue
            if row.get("enabled") is not True:
                continue
            source = (manifest_path.parent / str(row.get("filename") or "")).resolve()
            try:
                relative = source.relative_to(root).parts
            except ValueError:
                raise ValueError("active provider escapes exact source checkout") from None
            if not relative or relative[0] != "providers" or not source.is_file():
                raise ValueError("active provider must resolve into providers/")
            return hashlib.sha256(source.read_bytes()).hexdigest(), manifest_name
    return "", ""


MEDIA3_TRACK_STATES = {
    "observed", "tracks_pending", "view_missing", "player_detached",
    "command_unavailable", "bounds_exceeded", "observer_exception",
    "activity_missing",
}
MEDIA3_TRACK_TOOLS = {
    "official_player_track_menu_vs_media3",
    "official_player_track_snapshot",
}


def sanitize_native_tv_media3_track(raw: Any) -> dict[str, Any] | None:
    """Bounded same-reader witness: never a provider repair or playback proof."""
    if not isinstance(raw, dict):
        return None
    if any(raw.get(name) is not False for name in (
        "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
        "providerJsMutationAllowed", "contentIdentityAuthority",
        "rawAddressRetained",
    )):
        return None
    index = raw.get("index")
    source_index = raw.get("sourceLogIndex")
    if type(index) is not int or not 0 <= index <= 3:
        return None
    if type(source_index) is not int or not 0 <= source_index < 512:
        return None
    state = raw.get("media3TrackState")
    if state not in MEDIA3_TRACK_STATES:
        return None
    keys = (
        "media3AudioFormats", "media3AudioSupported", "media3AudioSelected",
        "media3TextFormats", "media3TextSupported", "media3TextSelected",
    )
    counts = [raw.get(key) for key in keys]
    if any(type(value) is not int or not -1 <= value <= 2048 for value in counts):
        return None
    audio_formats, audio_supported, audio_selected, text_formats, text_supported, text_selected = counts
    def coherent(formats: int, supported: int, selected: int) -> bool:
        return 0 <= selected <= supported <= formats
    observed = state == "observed"
    if observed and not (
        coherent(audio_formats, audio_supported, audio_selected)
        and coherent(text_formats, text_supported, text_selected)
    ):
        return None
    if not observed and counts != [-1] * 6:
        return None
    audio_gap = raw.get("audioUiObserverGap")
    subtitle_gap = raw.get("subtitleUiObserverGap")
    ui_audio = raw.get("uiAudioTrackCount")
    ui_subtitle = raw.get("uiSubtitleTrackCount")
    if type(audio_gap) is not bool or type(subtitle_gap) is not bool:
        return None
    if any(type(value) is not int or not -1 <= value <= 64
           for value in (ui_audio, ui_subtitle)):
        return None
    # Correlate with the exact source-log native reader before Learning.
    # A missing menu cannot be inferred merely from a Media3 stream count.
    if audio_gap != (observed and audio_supported >= 2
                     and audio_selected > 0 and ui_audio == 0):
        return None
    if subtitle_gap != (observed and text_supported > 0 and ui_subtitle == 0):
        return None
    inferred_gap = audio_gap or subtitle_gap
    if raw.get("diagnosis") != (
        "native_tracks_present_but_tv_ui_unverified" if inferred_gap
        else "native_tracks_observation_inconclusive"
    ):
        return None
    tool = raw.get("nextEvidenceTool")
    if tool != (
        "official_player_track_menu_vs_media3" if inferred_gap
        else "official_player_track_snapshot"
    ):
        return None
    def langs(key: str) -> str | None:
        value = raw.get(key)
        if not isinstance(value, str) or len(value) > 160:
            return None
        codes = value.split(",") if value else []
        if len(codes) > 32 or any(not re.fullmatch(r"[a-z]{2,3}", code)
                                or code == "und" for code in codes):
            return None
        return ",".join(sorted(set(codes)))
    audio_languages = langs("media3AudioLanguages")
    text_languages = langs("media3TextLanguages")
    if audio_languages is None or text_languages is None:
        return None
    if not observed and (audio_languages or text_languages):
        return None
    if observed and (
        (audio_languages and len(audio_languages.split(",")) > audio_formats)
        or (text_languages and len(text_languages.split(",")) > text_formats)
    ):
        return None
    return {
        "index": index,
        "sourceLogIndex": source_index,
        "media3TrackState": state,
        "media3AudioFormats": audio_formats,
        "media3AudioSupported": audio_supported,
        "media3AudioSelected": audio_selected,
        "media3AudioLanguages": audio_languages,
        "media3TextFormats": text_formats,
        "media3TextSupported": text_supported,
        "media3TextSelected": text_selected,
        "media3TextLanguages": text_languages,
        "uiAudioTrackCount": ui_audio,
        "uiSubtitleTrackCount": ui_subtitle,
        "audioUiObserverGap": audio_gap,
        "subtitleUiObserverGap": subtitle_gap,
        "diagnosis": raw["diagnosis"],
        "nextEvidenceTool": tool,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
        "contentIdentityAuthority": False, "rawAddressRetained": False,
    }


def sanitized_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    if report.get("schemaVersion") != 5:
        return []
    if type(report.get("evidenceComplete")) is not bool:
        return []
    # This is the *real official client checkout* tested by native CI, not
    # NiakVIO's source SHA and not a user-installed APK assertion.
    native_client_sha = str(report.get("officialClientSha") or "").strip().lower()
    if not SHA40.fullmatch(native_client_sha):
        native_client_sha = ""
    samples: dict[tuple[str, str, str], dict[str, Any]] = {}

    def get(raw: dict[str, Any]) -> dict[str, Any] | None:
        if raw.get("client") != "tv":
            return None
        provider = safe_id(raw.get("provider"), IDENT)
        fixture = safe_id(raw.get("fixture"), FIXTURE)
        lane = str(raw.get("requestType") or "").strip().lower()
        if not provider or not fixture or lane not in LANES:
            return None
        key = (provider.replace("_", "-"), fixture, lane)
        if key not in samples:
            samples[key] = {
                "provider": key[0], "fixture": fixture, "requestType": lane,
                "officialClientSha": native_client_sha,
                "appSelected": None, "tvPromiseControl": "not_observed", "quickJsPhases": [],
                "nativeHardTimeoutObserved": False, "nativeHardTimeoutMs": 0,
                "quickJsErrors": [], "quickJsReturned": 0,
                "nativeRuntimeUnattributedPhases": [],
                "nativeRuntimeUnattributedCategories": [],
                "nativeRuntimeUnattributedHttpClasses": [],
                "nativeRuntimeResourceKindHints": [],
                "nativeRuntimeResponseShapeHints": [],
                "nativeRuntimeResponseHintPairs": [],
                "nativeExtractionZeroObserved": False,
                "nativeExtractionPositiveObserved": False,
                "nativeExtractionReturnedCount": 0,
                "sameMediaRootSuccessThenForbidden": False,
                "hlsPlaylist2xxNearProviderBudgetZeroObserved": False,
                "nativePrePlayerHostOutcomes": [],
                "nativeSourceScriptShapePatterns": [],
                "nativeProofDebtTasks": [],
                "nativeTvMedia3TrackEvidence": [],
                "playerVideoFormatUnverified": False,
                # Actual reader readiness and content identity are independent axes.
                # READY+decoded format+HLS receipt is a diagnostic even if an
                # audio-UI observer or the independent title proof is missing.
                "nativeReaderStage": "not_observed",
                "independentTerminalHttpStatuses": [],
                "playerStates": [], "playerFailureClasses": [],
                "readerEvidenceComplete": report["evidenceComplete"],
                "proofAuthority": False, "publicationAuthority": False,
                "nativePlaybackAuthority": False,
                "providerMutationAuthority": False,
            }
        return samples[key]

    for raw in (report.get("appSelectionObservations") or [])[:200]:
        if not isinstance(raw, dict):
            continue
        row = get(raw)
        if row is not None and type(raw.get("eligible")) is bool:
            row["appSelected"] = raw["eligible"]

    for raw in (report.get("quickJsDiagnostics") or [])[:300]:
        if not isinstance(raw, dict):
            continue
        row = get(raw)
        if row is None:
            continue
        phase = str(raw.get("phase") or "")
        error = str(raw.get("category") or "")
        if phase not in QUICKJS_PHASES or error not in QUICKJS_CLASSES:
            continue
        if phase not in row["quickJsPhases"]:
            row["quickJsPhases"].append(phase)
        if phase == "error" and error not in row["quickJsErrors"]:
            row["quickJsErrors"].append(error)
        if phase == "result":
            row["quickJsReturned"] = max(row["quickJsReturned"], safe_count(raw.get("count")))

    # Native diagnosis deliberately publishes successful extraction separately
    # from failure-only "observations". Without this union the Brain saw
    # QuickJS call_count=0 even when official FIELD_NATIVE_RESULT count=2.
    # Both channels still require exact same provider/app selection.
    failure_rows = report.get("observations")
    positive_rows = report.get("extractionHealthyObservations")
    failure_rows = failure_rows if isinstance(failure_rows, list) else []
    positive_rows = positive_rows if isinstance(positive_rows, list) else []
    for raw in failure_rows[:400] + positive_rows[:128]:
        if not isinstance(raw, dict):
            continue
        layer = raw.get("observationLayer")
        if layer not in {"player", "extraction"}:
            continue
        row = get(raw)
        if row is None:
            continue
        if layer == "extraction":
            # Source-pinned FIELD_NATIVE_RESULT count=0 can prove a completed
            # empty extractor even when console only exposes QuickJS phase=call.
            # It does not prove that a media player or episode was validated.
            returned = raw.get("returnedCount")
            if (
                raw.get("routeMode") == "declared"
                and raw.get("state") == "empty"
                and raw.get("failureClass") == "media_extraction_gap"
                and type(returned) is int and returned == 0
            ):
                row["nativeExtractionZeroObserved"] = True
            elif (
                raw.get("routeMode") == "declared"
                and raw.get("state") == "non_empty"
                and raw.get("failureClass") == "healthy"
                and type(returned) is int and 0 < returned <= 10000
            ):
                row["nativeExtractionPositiveObserved"] = True
                row["nativeExtractionReturnedCount"] = max(
                    row["nativeExtractionReturnedCount"], safe_count(returned)
                )
            continue
        state = str(raw.get("state") or "")
        failure = str(raw.get("failureClass") or "")
        if state in PLAYER_STATES and state not in row["playerStates"]:
            row["playerStates"].append(state)
        if failure in PLAYER_FAILURES and failure not in row["playerFailureClasses"]:
            row["playerFailureClasses"].append(failure)
        # An official READY state can precede decoded/video-track proof. Do
        # not transmute a missing track into player health or mutation rights.
        if (
            state in {"ready", "ended"}
            and raw.get("playerVideoFormatObserved") is False
            and raw.get("routeMode") == "declared"
        ):
            row["playerVideoFormatUnverified"] = True

    # Retain exact-source, same-work reader progress even when an independent
    # identity join fails and the audio/subtitle UI makes evidenceComplete=false.
    # This never authorizes player certification, repair, status promotion or
    # publication. Require the actual positive official route and independent
    # HLS witness for the *same* provider/fixture/request type.
    joins = report.get("nativeIdentityJoinDiagnostics")
    joins = joins if isinstance(joins, list) else []
    for row in samples.values():
        if not (row["appSelected"] is True
                and row["nativeExtractionPositiveObserved"] is True
                and "ready" in row["playerStates"]):
            continue
        ready = [
            raw for raw in failure_rows[:400]
            if isinstance(raw, dict)
            and raw.get("client") == "tv"
            and raw.get("provider", "").lower().replace("_", "-") == row["provider"]
            and raw.get("fixture") == row["fixture"]
            and raw.get("requestType") == row["requestType"]
            and raw.get("observationLayer") == "player"
            and raw.get("routeMode") == "declared"
            and raw.get("state") == "ready"
            and raw.get("failureStage") == "none"
            and raw.get("playerVideoFormatObserved") is True
            and raw.get("independentTransportConflict") is False
        ]
        witnesses = [
            j for j in joins[:256]
            if isinstance(j, dict)
            and j.get("client") == "tv"
            and j.get("provider") == row["provider"]
            and j.get("fixture") == row["fixture"]
            and j.get("requestType") == row["requestType"]
            # In previous runs the same native HLS reader reached READY
            # while source identity was UNKNOWN. When source-owned movie
            # metadata becomes MATCH, the join is COMPLETE; retaining only
            # incomplete joins erroneously resets the reader stage to
            # not_observed. These are observational stages, not certification.
            and (
                (j.get("complete") is False
                 and j.get("blockingStage") == "stream_identity_unverified"
                 and j.get("nodeSourceIdentityConflicts") == 0)
                or
                (j.get("complete") is True
                 and j.get("blockingStage") == "none"
                 and type(j.get("nodeSourceIdentityMatches")) is int
                 and j["nodeSourceIdentityMatches"] > 0
                 and j.get("nodeSourceIdentityConflicts") == 0)
            )
            and j.get("diagnosticOnly") is True
            and j.get("publicationAuthority") is False
            and j.get("providerJsMutationAllowed") is False
            and j.get("rawAddressRetained") is False
        ]
        if len(ready) == 1 and len(witnesses) == 1:
            witness = witnesses[0]
            # Older reports correlate an exact native HLS stream SHA with
            # the source-side URL. A newer native analyzer also preserves a
            # same-route HLS child receipt when signed URLs rotate across
            # Node/TV sessions (e.g. actual Neko-Sama). Neither grants
            # independent film/episode identity.
            exact_hash_hls = (
                type(witness.get("hashCorrelations")) is int
                and witness["hashCorrelations"] > 0
                and type(witness.get("healthyPlayerHashCorrelations")) is int
                and witness["healthyPlayerHashCorrelations"] > 0
                and type(witness.get("hlsChainHashCorrelations")) is int
                and witness["hlsChainHashCorrelations"] > 0
            )
            same_native_route_hls = (
                ready[0].get("nativeMediaTransportKind") == "hls_media_child"
            )
            if exact_hash_hls or same_native_route_hls:
                row["nativeReaderStage"] = "hls_ready_identity_unverified"

    # Persist a bounded observation from the SAME official TV reader rather
    # than losing it between workflow logs and Learning memory. Require
    # an exact source-log/index player row and selected positive extraction.
    # An empty Compose menu with Media3 tracks is a harness/client question,
    # never an automatic provider mutation or media identity certificate.
    player_sources = report.get("observations")
    player_sources = player_sources if isinstance(player_sources, list) else []
    media3_diagnostics = report.get("nativeTvMedia3TrackDiagnostics")
    media3_diagnostics = media3_diagnostics if isinstance(media3_diagnostics, list) else []
    media3_seen: dict[tuple[str, str, str, int, int], dict[str, Any] | None] = {}
    for raw in media3_diagnostics[:256]:
        if not isinstance(raw, dict) or raw.get("client") != "tv":
            continue
        provider = safe_id(raw.get("provider"), IDENT).replace("_", "-")
        fixture = safe_id(raw.get("fixture"), FIXTURE)
        lane = raw.get("requestType")
        if not provider or not fixture or lane not in LANES:
            continue
        sample = samples.get((provider, fixture, lane))
        if sample is None or sample["appSelected"] is not True:
            continue
        if sample["nativeExtractionPositiveObserved"] is not True:
            continue
        clean = sanitize_native_tv_media3_track(raw)
        if clean is None:
            continue
        peers = [
            entry for entry in player_sources[:400]
            if isinstance(entry, dict)
            and entry.get("client") == "tv"
            and safe_id(entry.get("provider"), IDENT).replace("_", "-") == provider
            and entry.get("fixture") == fixture
            and entry.get("requestType") == lane
            and entry.get("routeMode") == "declared"
            and entry.get("index") == clean["index"]
            and entry.get("sourceLogIndex") == clean["sourceLogIndex"]
            and entry.get("state") == "ready"
            and entry.get("playerVideoFormatObserved") is True
            and entry.get("observationLayer") == "player"
        ]
        if len(peers) != 1:
            continue
        scoped = (provider, fixture, lane, clean["sourceLogIndex"], clean["index"])
        if scoped in media3_seen and media3_seen[scoped] != clean:
            media3_seen[scoped] = None  # Conflict is never repaired by later order.
        elif scoped not in media3_seen:
            media3_seen[scoped] = clean
    for (provider, fixture, lane, _, _), clean in media3_seen.items():
        if clean is None:
            continue
        sample = samples[(provider, fixture, lane)]
        if len(sample["nativeTvMedia3TrackEvidence"]) < 4:
            sample["nativeTvMedia3TrackEvidence"].append(clean)
        # Native Kurage/Black Clover reached the exact official READY player,
        # observed video format and a selected, supported Media3 audio track,
        # but had neither an independent HLS receipt nor a stable Node/native
        # stream URL. It was incorrectly persisted as "not_observed", erasing
        # the source-owned success before Learning could diagnose missing
        # episode identity. Preserve a LOWER, diagnostic-only player stage.
        # This is not HLS/media transport proof or a movie/episode certificate.
        if (sample["nativeReaderStage"] != "not_observed"
                or sample["nativeExtractionPositiveObserved"] is not True
                or clean["media3TrackState"] != "observed"
                or clean["media3AudioFormats"] < 1
                or clean["media3AudioSupported"] < 1
                or clean["media3AudioSelected"] < 1):
            continue
        selected_player = [
            entry for entry in player_sources[:400]
            if isinstance(entry, dict)
            and entry.get("client") == "tv"
            and safe_id(entry.get("provider"), IDENT).replace("_", "-") == provider
            and entry.get("fixture") == fixture
            and entry.get("requestType") == lane
            and entry.get("routeMode") == "declared"
            and entry.get("observationLayer") == "player"
            and entry.get("index") == clean["index"]
            and entry.get("sourceLogIndex") == clean["sourceLogIndex"]
            and entry.get("state") == "ready"
            and entry.get("failureStage") == "none"
            and entry.get("playerVideoFormatObserved") is True
            and entry.get("independentTransportConflict") is False
            and entry.get("nativeMediaTransportKind") == "not_observed"
        ]
        identity_debt = [
            entry for entry in joins[:256]
            if isinstance(entry, dict)
            and entry.get("client") == "tv"
            and safe_id(entry.get("provider"), IDENT).replace("_", "-") == provider
            and entry.get("fixture") == fixture
            and entry.get("requestType") == lane
            and entry.get("complete") is False
            and entry.get("blockingStage") == "stream_identity_unverified"
            and entry.get("nodeSourceIdentityConflicts") == 0
            and entry.get("diagnosticOnly") is True
            and entry.get("publicationAuthority") is False
            and entry.get("providerJsMutationAllowed") is False
            and entry.get("rawAddressRetained") is False
        ]
        if len(selected_player) == 1 and len(identity_debt) == 1:
            sample["nativeReaderStage"] = "player_ready_transport_unverified"

    # PluginRuntime is a global Android logger, not an owned provider event.
    # Admit only strict, already-redacted enums for a single observed native
    # zero fixture. Never infer provider code ownership from this diagnostic.
    runtime_log = report.get("runtimeLogUnattributedObservations")
    runtime_log = runtime_log if isinstance(runtime_log, list) else []
    for raw in runtime_log[:128]:
        if not isinstance(raw, dict):
            continue
        if not (
            raw.get("client") == "tv"
            and raw.get("failureDomain") == "client_runtime_unattributed"
            and raw.get("providerMutationEligible") is False
            and raw.get("nativePlaybackAuthority") is False
            and raw.get("proofAuthority") is False
            and raw.get("publicationAuthority") is False
        ):
            continue
        provider = safe_id(raw.get("provider"), IDENT).replace("_", "-")
        fixture = safe_id(raw.get("fixture"), FIXTURE)
        candidates = [row for (candidate, work, _lane), row in samples.items()
                      if candidate == provider and work == fixture
                      and row["nativeExtractionZeroObserved"] is True]
        if len(candidates) != 1:
            continue
        row = candidates[0]
        for field, raw_key, allowed in (
            ("nativeRuntimeUnattributedPhases", "phase", NATIVE_RUNTIME_PHASES),
            ("nativeRuntimeUnattributedCategories", "category", NATIVE_RUNTIME_CATEGORIES),
            ("nativeRuntimeUnattributedHttpClasses", "httpClass", NATIVE_RUNTIME_HTTP_CLASSES),
            ("nativeRuntimeResourceKindHints", "resourceKindHint", NATIVE_RUNTIME_RESOURCE_HINTS),
            ("nativeRuntimeResponseShapeHints", "responseShapeHint", NATIVE_RUNTIME_RESPONSE_SHAPES),
        ):
            value = str(raw.get(raw_key) or "")
            if value in allowed and value not in row[field] and len(row[field]) < 8:
                row[field].append(value)
        # Preserve *same-event* co-occurrence. Independent flat lists cannot
        # distinguish an HTML search page from an HLS playlist on a different
        # request and must never be treated as a proved request-stage chain.
        kind = raw.get("resourceKindHint")
        shape = raw.get("responseShapeHint")
        http_class = raw.get("httpClass")
        if (raw.get("phase") == "fetch_status"
                and kind in NATIVE_RUNTIME_RESOURCE_HINTS
                and shape in NATIVE_RUNTIME_RESPONSE_SHAPES
                and http_class in NATIVE_RUNTIME_HTTP_CLASSES
                and (kind != "unknown" or shape != "unknown")):
            hint = {
                "httpClass": http_class,
                "resourceKindHint": kind,
                "responseShapeHint": shape,
            }
            if (hint not in row["nativeRuntimeResponseHintPairs"]
                    and len(row["nativeRuntimeResponseHintPairs"]) < 12):
                row["nativeRuntimeResponseHintPairs"].append(hint)

    # Provider-runtime fetch sequence can reveal that the same HLS root was
    # consumed successfully and then forbidden on a later pre-player request.
    # The diagnostic intentionally contains no URL/host/token/header.
    for item in (report.get("prePlayerMediaRootTransitions") or [])[:64]:
        if not isinstance(item, dict):
            continue
        row = get(item)
        if (
            row is None
            or item.get("source") != "plugin-runtime-fetch-sequence"
            or item.get("kind") != "hls"
            or item.get("pattern") not in {
                "same_media_root_2xx_then_403",
                "hls_playlist_2xx_near_25s_zero_preplayer",
            }
            or item.get("phase") != "provider-runtime-pre-player"
            or any(item.get(key) is not False for key in (
                "proofAuthority", "publicationAuthority",
                "nativePlaybackAuthority", "providerJsMutationAllowed",
            ))
        ):
            continue
        if item["pattern"] == "same_media_root_2xx_then_403":
            row["sameMediaRootSuccessThenForbidden"] = True
        else:
            # Only an owner-unknown, non-authoritative near-budget correlation.
            row["hlsPlaylist2xxNearProviderBudgetZeroObserved"] = True

    # Preserve only route-scoped player host/status/order plus anonymous HLS
    # success/failure ordering for candidate experiment selection. Paths, query
    # strings, response bodies, headers and terminal-media hosts never enter
    # this ledger. These rows remain historical diagnosis only.
    for item in (report.get("prePlayerFetchHostOutcomes") or [])[:96]:
        if not isinstance(item, dict):
            continue
        row = get(item)
        host = str(item.get("host") or "").strip().lower()
        kind = str(item.get("kind") or "")
        status = item.get("httpStatus")
        sequence = item.get("sequence")
        host_safe = (kind == "hls" and host == "") or (kind == "player-page" and HOST.fullmatch(host))
        if (
            row is None
            or item.get("source") != "plugin-runtime-fetch-sequence"
            or item.get("phase") != "provider-runtime-pre-player"
            or kind not in {"player-page", "hls"}
            or not host_safe
            or type(status) is not int or not 200 <= status <= 599
            or type(sequence) is not int or not 1 <= sequence <= 999
            or any(item.get(key) is not False for key in (
                "proofAuthority", "publicationAuthority",
                "nativePlaybackAuthority", "providerJsMutationAllowed",
            ))
        ):
            continue
        candidate = {
            "kind": kind, "sequence": sequence,
            "host": host, "httpStatus": status,
        }
        if candidate not in row["nativePrePlayerHostOutcomes"] and len(row["nativePrePlayerHostOutcomes"]) < 12:
            row["nativePrePlayerHostOutcomes"].append(candidate)
    for row in samples.values():
        row["nativePrePlayerHostOutcomes"].sort(key=lambda value: value["sequence"])


    # Preserve only enum-only, source-scoped evidence for expected scripts:
    # HTTP 404/410 or HTTP 2xx whose body is HTML, not valid episodes.js.
    for item in (report.get("sourceScriptShapeDiagnostics") or [])[:96]:
        if not isinstance(item, dict):
            continue
        row = get(item)
        pattern = item.get("pattern")
        if (
            row is None
            or pattern not in {"script_html_2xx", "script_http_missing"}
            or item.get("phase") != "provider-runtime-pre-player"
            or item.get("expectedResource") != "javascript_episode_source"
            or item.get("httpStatusClass") != (
                "2xx" if pattern == "script_html_2xx" else "4xx"
            )
            or any(item.get(key) is not False for key in (
                "proofAuthority", "publicationAuthority",
                "nativePlaybackAuthority", "providerJsMutationAllowed",
                "coreOrManifestProposalAllowed",
            ))
        ):
            continue
        if pattern not in row["nativeSourceScriptShapePatterns"]:
            row["nativeSourceScriptShapePatterns"].append(pattern)

    # HTTP status comes from an independent network probe, NOT an observed
    # player decoder/network result; it remains a bounded negative hypothesis.
    for item in (report.get("terminalTransportDiagnostics") or [])[:128]:
        if not isinstance(item, dict):
            continue
        row = get(item)
        if (
            row is None or item.get("source") != "independent-terminal-transport-probe"
            or item.get("state") not in {"dead", "error"}
            or item.get("kind") not in {"hls", "dash", "video", "html", "unknown"}
            or any(item.get(k) is not False for k in (
                "proofAuthority", "publicationAuthority",
                "nativePlaybackAuthority", "providerJsMutationAllowed",
            ))
            or type(item.get("index")) is not int or not 0 <= item["index"] <= 40
            or type(item.get("httpStatus")) is not int
            or not 400 <= item["httpStatus"] <= 599
        ):
            continue
        if item["httpStatus"] not in row["independentTerminalHttpStatuses"]:
            row["independentTerminalHttpStatuses"].append(item["httpStatus"])
            row["independentTerminalHttpStatuses"].sort()
            row["independentTerminalHttpStatuses"] = row["independentTerminalHttpStatuses"][:8]

    for item in (report.get("nativeExecutionDiagnostics") or [])[:200]:
        if not isinstance(item, dict):
            continue
        row = get(item)
        if (
            row is None
            or item.get("failureClass") != "provider_hard_timeout"
            or any(item.get(key) is not False for key in (
                "proofAuthority", "publicationAuthority",
                "nativePlaybackAuthority", "providerJsMutationAllowed",
            ))
        ):
            continue
        duration = item.get("observedDurationMs")
        configured = item.get("configuredTimeoutMs")
        if (
            type(duration) is int and 1000 <= duration <= 180000
            and type(configured) is int and 1000 <= configured <= 180000
        ):
            row["nativeHardTimeoutObserved"] = True
            row["nativeHardTimeoutMs"] = duration

    # Synthetic control status is fixture-scoped test-harness diagnostics,
    # not proof of any actual media URL, episode or provider correction.
    controls: dict[str, str] = {}
    for item in (report.get("quickJsPromiseControls") or [])[:32]:
        if not isinstance(item, dict):
            continue
        fixture = safe_id(item.get("fixture"), FIXTURE)
        status = str(item.get("status") or "")
        if (item.get("client") != "tv" or not fixture or status not in TV_PROMISE_STATUSES):
            continue
        if any(item.get(key) is not False for key in (
            "proofAuthority", "publicationAuthority", "nativePlaybackAuthority",
            "providerJsMutationAllowed",
        )):
            continue
        controls[fixture] = status
    for row in samples.values():
        if row["appSelected"] is True:
            row["tvPromiseControl"] = controls.get(row["fixture"], "not_observed")

    # A healthy native player cannot erase media identity debt. Persist only
    # exact provider/fixture-scoped, bounded Brain evidence-collection methods.
    # An INCOMPLETE reader report may still contain an exact, negative strict
    # identity join from the official client; retain it as diagnostic only.
    # A cross-work image suspicion still requires a second
    # positively extracted, READY official fixture; a stale frame after zero
    # streams is never admissible. This is diagnostic memory, not Repair.
    scoped_joins = report.get("nativeIdentityJoinDiagnostics")
    scoped_joins = scoped_joins if isinstance(scoped_joins, list) else []
    for item in (report.get("nativeProofDebtTasks") or [])[:128]:
        sanitized = sanitize_native_proof_debt(item)
        if sanitized is None or item.get("client") != "tv":
            continue
        provider = safe_id(item.get("provider"), IDENT).replace("_", "-")
        fixture = safe_id(item.get("fixture"), FIXTURE)
        if sanitized["crossCaptureVisualState"] != "not_observed":
            # Never persist an injected cross-capture fact from a proof-debt
            # task alone. It must join an independent exact-scoped Brain
            # visual receipt from the same official native replay.
            cross = report.get("nativeVisualCrossCaptureDiagnostics")
            witnesses = [
                receipt for receipt in
                (cross if isinstance(cross, list) else [])[:256]
                if isinstance(receipt, dict)
                and receipt.get("client") == "tv"
                and receipt.get("provider") == provider
                and receipt.get("fixture") == fixture
                and receipt.get("state") == sanitized["crossCaptureVisualState"]
                and receipt.get("diagnosticOnly") is True
                and receipt.get("proofAuthority") is False
                and receipt.get("nativePlaybackAuthority") is False
                and receipt.get("contentIdentityAuthority") is False
                and receipt.get("publicationAuthority") is False
                and receipt.get("providerJsMutationAllowed") is False
                and receipt.get("rawAddressRetained") is False
                and type(receipt.get("changedFraction")) in (int, float)
                and .15 <= receipt["changedFraction"] <= 1
                and type(receipt.get("meanDelta")) in (int, float)
                and 8 <= receipt["meanDelta"] <= 255
            ]
            if len(witnesses) != 1:
                sanitized["crossCaptureVisualState"] = "not_observed"
        possible = [
            record for (pid, work, _lane), record in samples.items()
            if pid == provider and work == fixture and
            record["appSelected"] is True and (
                record["nativeExtractionZeroObserved"] is True or
                record["nativeExtractionPositiveObserved"] is True
            )
        ]
        if len(possible) != 1:
            continue
        selected = possible[0]
        if report["evidenceComplete"] is not True:
            # Incomplete harness evidence cannot prove positive media, but an
            # exact negative identity join can remain actionable in Learning.
            if sanitized["kind"] != "missing_media_identity_or_transport_proof":
                continue
            matching_joins = [
                j for j in scoped_joins[:256]
                if isinstance(j, dict)
                and j.get("client") == "tv"
                and j.get("provider") == provider
                and j.get("fixture") == fixture
            ]
            if len(matching_joins) != 1:
                continue
            joined = matching_joins[0]
            if not (
                joined.get("complete") is False
                and joined.get("requestType") == selected["requestType"]
                and joined.get("blockingStage") == sanitized["blockedStage"]
                and joined.get("diagnosticOnly") is True
                and joined.get("publicationAuthority") is False
                and joined.get("providerJsMutationAllowed") is False
                and joined.get("rawAddressRetained") is False
                and type(joined.get("sourceLogIndex")) is int
                and 0 <= joined["sourceLogIndex"] < 512
            ):
                continue
        if sanitized["kind"] == "suspected_cross_work_visual_reuse":
            peer = sanitized["peerFixture"]
            if peer == fixture or not selected["nativeExtractionPositiveObserved"]:
                continue
            peers = [
                record for (pid, work, _lane), record in samples.items()
                if pid == provider and work == peer and
                record["appSelected"] is True and
                record["nativeExtractionPositiveObserved"] is True
            ]
            if (len(peers) != 1
                    or not any(state in {"ready", "ended"}
                               for state in selected["playerStates"])
                    or not any(state in {"ready", "ended"}
                               for state in peers[0]["playerStates"])):
                continue
        tasks = selected["nativeProofDebtTasks"]
        previous = next((row for row in tasks
                         if row["kind"] == sanitized["kind"] and
                         row["peerFixture"] == sanitized["peerFixture"]), None)
        if previous is not None:
            if previous != sanitized:
                previous["blockedStage"] = "conflicting_evidence"
                previous["contextRelation"] = "conflicting_context_evidence"
                previous["nextEvidenceTool"] = "identity_provenance_reconciliation"
                # Visual suspicion cannot be re-labeled into a generic
                # task: fail closed by retaining the first exact row.
                if previous["kind"] == "suspected_cross_work_visual_reuse":
                    tasks.remove(previous)
            continue
        if len(tasks) < MAX_NATIVE_PROOF_DEBTS_PER_ROW:
            tasks.append(sanitized)

    # An extracted QuickJS/media marker without a matching official app
    # selection cannot prove the provider was eligible or executed. Preserve
    # legitimate excluded-client observations only as client selection facts.
    accepted = []
    for row in samples.values():
        if type(row["appSelected"]) is not bool:
            continue
        if row["appSelected"] is False:
            row["quickJsPhases"] = []
            row["quickJsErrors"] = []
            row["quickJsReturned"] = 0
            row["nativeRuntimeResourceKindHints"] = []
            row["nativeRuntimeResponseShapeHints"] = []
            row["nativeRuntimeResponseHintPairs"] = []
            row["nativeExtractionZeroObserved"] = False
            row["nativeExtractionPositiveObserved"] = False
            row["nativeExtractionReturnedCount"] = 0
            row["nativePrePlayerHostOutcomes"] = []
            row["nativeSourceScriptShapePatterns"] = []
            row["nativeProofDebtTasks"] = []
            row["nativeTvMedia3TrackEvidence"] = []
            row["playerVideoFormatUnverified"] = False
            row["nativeReaderStage"] = "not_observed"
            row["independentTerminalHttpStatuses"] = []
            row["nativeHardTimeoutObserved"] = False
            row["nativeHardTimeoutMs"] = 0
            row["playerStates"] = []
            row["playerFailureClasses"] = []
        accepted.append(row)
    # Preserve a complete 60-provider catalogue cohort without permitting
    # unbounded records from a single diagnostic artifact.
    return accepted[:96]


def causal_reader_history_family(row: dict[str, Any]) -> tuple[Any, ...]:
    """Bounded, sanitized failure/playback family independent of fixture name.

    First-ten-most-recent retention silently discarded a rare historical
    Purstream fetch-error witness after six new native imports; 10 other
    generic zero-stream works displaced the one independently discriminating
    source/run. Protect one representative per evidence family before filling
    remaining per-provider slots with newest same-family siblings.
    """
    return (
        tuple(row.get("nativeRuntimeUnattributedPhases") or []),
        tuple(row.get("nativeRuntimeUnattributedCategories") or []),
        tuple(row.get("nativeRuntimeUnattributedHttpClasses") or []),
        tuple(row.get("nativeRuntimeResourceKindHints") or []),
        tuple(row.get("nativeRuntimeResponseShapeHints") or []),
        tuple(sorted((x["httpClass"], x["resourceKindHint"], x["responseShapeHint"])
                     for x in row.get("nativeRuntimeResponseHintPairs") or []
                     if isinstance(x, dict))),
        tuple(row.get("quickJsErrors") or []),
        tuple(row.get("quickJsPhases") or []),
        tuple(row.get("nativeSourceScriptShapePatterns") or []),
        tuple(row.get("nativeHlsTopologyPatterns") or []),
        tuple(row.get("playerFailureClasses") or []),
        tuple(row.get("playerStates") or []),
        tuple(sorted((
            str(item.get("media3TrackState") or ""),
            bool(item.get("audioUiObserverGap")),
            bool(item.get("subtitleUiObserverGap")),
        ) for item in (row.get("nativeTvMedia3TrackEvidence") or [])
          if isinstance(item, dict))),
        row.get("nativeReaderStage") == "hls_ready_identity_unverified",
        row.get("nativeReaderStage") == "player_ready_transport_unverified",
        row.get("nativeExtractionPositiveObserved") is True,
        row.get("nativeExtractionZeroObserved") is True,
        row.get("sameMediaRootSuccessThenForbidden") is True,
        row.get("hlsPlaylist2xxNearProviderBudgetZeroObserved") is True,
        row.get("nativeHardTimeoutObserved") is True,
        tuple(sorted((
            str(item.get("kind") or ""),
            str(item.get("blockedStage") or ""),
            str(item.get("nextEvidenceTool") or ""),
        ) for item in (row.get("nativeProofDebtTasks") or [])
          if isinstance(item, dict))),
    )


def retain_native_history_families(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate by exact run/work then prefer distinct causal families.

    Input is newest-first sanitized observations. No additional content
    authority and no provider JS mutation is inferred by retaining a memory.
    """
    unique = []
    observed_keys = set()
    for row in rows:
        key = (
            row["provider"], row["providerArtifactSha256"],
            row["nativeRunId"], row["fixture"], row["requestType"],
        )
        if key in observed_keys:
            continue
        observed_keys.add(key)
        unique.append(row)

    # Base the recency decision on the immutable native run number, rather
    # than reversing an already-reversed prior ledger. The old alternating
    # reversal silently re-aged source-pinned witnesses across repeated merges.
    unique.sort(key=lambda row: -int(row["nativeRunId"]))

    # Keep one representative for each distinctive observed family. Prioritize
    # causal anomalies so a genuinely rare error survives after a large cohort
    # of generic zeros. The stable original order is used for ties.
    family_first: dict[tuple[Any, ...], tuple[int, dict[str, Any]]] = {}
    for i, row in enumerate(unique):
        key = (row["provider"], causal_reader_history_family(row))
        family_first.setdefault(key, (i, row))

    def family_priority(row: dict[str, Any]) -> tuple[int, ...]:
        # Source-pinned *positive* native extraction is an observed product
        # capability, even when the reader is short or media identity
        # contradicts the request. A globally unattributed HTTP fetch_status
        # is NOT more informative than that actual provider-owned result.
        # Old order placed generic PluginRuntime observations first and
        # silently evicted both Papadustream movie successes in a 17-work
        # native run as soon as the 10/provider budget was saturated.
        errors = set(row.get("nativeRuntimeUnattributedPhases") or [])
        errors.discard("fetch_status")
        return (
            int(row.get("nativeExtractionPositiveObserved") is True),
            int(bool(row.get("playerStates"))
                or row.get("nativeReaderStage") == "hls_ready_identity_unverified"),
            int(bool(errors or row.get("quickJsErrors"))),
            int(bool(row.get("nativeSourceScriptShapePatterns")
                     or row.get("nativeHlsTopologyPatterns"))),
            int(bool(row.get("nativeRuntimeUnattributedPhases")
                     or row.get("nativeRuntimeUnattributedCategories"))),
            int(bool(row.get("nativeProofDebtTasks"))),
            int(bool(row.get("playerFailureClasses"))),
        )

    per_provider: dict[str, int] = {}
    selected_indices = set()
    for index, row in sorted(
        family_first.values(),
        key=lambda item: (
            tuple(-v for v in family_priority(item[1])),
            item[0],
        ),
    ):
        provider = row["provider"]
        if per_provider.get(provider, 0) >= MAX_PER_PROVIDER:
            continue
        if provider not in per_provider and len(per_provider) >= MAX_PROVIDERS:
            continue
        per_provider[provider] = per_provider.get(provider, 0) + 1
        selected_indices.add(index)

    for index, row in enumerate(unique):
        if index in selected_indices:
            continue
        provider = row["provider"]
        if per_provider.get(provider, 0) >= MAX_PER_PROVIDER:
            continue
        if provider not in per_provider and len(per_provider) >= MAX_PROVIDERS:
            continue
        per_provider[provider] = per_provider.get(provider, 0) + 1
        selected_indices.add(index)
    return [row for i, row in enumerate(unique) if i in selected_indices][:MAX_ROWS]


def merge(previous: dict[str, Any], reports: list[dict[str, Any]], *,
          source_root: Path, source_sha: str, run_id: str) -> dict[str, Any]:
    if not SHA40.fullmatch(source_sha) or not run_id.isdigit():
        raise ValueError("native run requires a complete source commit and numeric run id")
    previous_rows = previous.get("rows") if isinstance(previous, dict) else []
    if not isinstance(previous_rows, list):
        previous_rows = []
    # Never trust old entries as an authority. Resanitize through exact static
    # whitelists even if a previous ledger was modified externally.
    entries: list[dict[str, Any]] = []
    for record in previous_rows[:MAX_ROWS]:
        if not isinstance(record, dict):
            continue
        provider = safe_id(record.get("provider"), IDENT)
        fixture = safe_id(record.get("fixture"), FIXTURE)
        lane = str(record.get("requestType") or "")
        digest = str(record.get("providerArtifactSha256") or "")
        sha = str(record.get("sourceNiakvioSha") or "")
        run = str(record.get("nativeRunId") or "")
        if not (provider and fixture and lane in LANES and SHA64.fullmatch(digest)
                and SHA40.fullmatch(sha) and run.isdigit()):
            continue
        sanitized = {
            "provider": provider, "fixture": fixture, "requestType": lane,
            "providerArtifactSha256": digest, "sourceNiakvioSha": sha,
            "nativeRunId": run,
            "officialClientSha": (
                str(record.get("officialClientSha") or "").lower()
                if SHA40.fullmatch(str(record.get("officialClientSha") or "").lower()) else ""
            ),
            "manifestScope": record.get("manifestScope")
                if record.get("manifestScope") in {"manifest.json", "vf/manifest.json"} else "",
            "appSelected": record.get("appSelected")
                if type(record.get("appSelected")) is bool else None,
            "tvPromiseControl": record.get("tvPromiseControl")
                if record.get("tvPromiseControl") in TV_PROMISE_STATUSES else "not_observed",
            "nativeHardTimeoutObserved": record.get("nativeHardTimeoutObserved") is True,
            "nativeHardTimeoutMs": min(180000, max(0, record.get("nativeHardTimeoutMs")))
                if record.get("nativeHardTimeoutObserved") is True
                and type(record.get("nativeHardTimeoutMs")) is int
                and record.get("nativeHardTimeoutMs") >= 1000 else 0,
            "quickJsPhases": [x for x in (record.get("quickJsPhases") or [])
                              if x in QUICKJS_PHASES][:4],
            "quickJsErrors": [x for x in (record.get("quickJsErrors") or [])
                              if x in QUICKJS_CLASSES][:8],
            "quickJsReturned": safe_count(record.get("quickJsReturned")),
            "nativeRuntimeUnattributedPhases": [
                x for x in (record.get("nativeRuntimeUnattributedPhases") or [])
                if x in NATIVE_RUNTIME_PHASES
            ][:8],
            "nativeRuntimeUnattributedCategories": [
                x for x in (record.get("nativeRuntimeUnattributedCategories") or [])
                if x in NATIVE_RUNTIME_CATEGORIES
            ][:8],
            "nativeRuntimeUnattributedHttpClasses": [
                x for x in (record.get("nativeRuntimeUnattributedHttpClasses") or [])
                if x in NATIVE_RUNTIME_HTTP_CLASSES
            ][:8],
            "nativeRuntimeResourceKindHints": [
                x for x in (record.get("nativeRuntimeResourceKindHints") or [])
                if x in NATIVE_RUNTIME_RESOURCE_HINTS
            ][:8],
            "nativeRuntimeResponseShapeHints": [
                x for x in (record.get("nativeRuntimeResponseShapeHints") or [])
                if x in NATIVE_RUNTIME_RESPONSE_SHAPES
            ][:8],
            "nativeRuntimeResponseHintPairs": [
                {
                    "httpClass": x["httpClass"],
                    "resourceKindHint": x["resourceKindHint"],
                    "responseShapeHint": x["responseShapeHint"],
                }
                for x in (record.get("nativeRuntimeResponseHintPairs") or [])[:12]
                if isinstance(x, dict)
                and x.get("httpClass") in NATIVE_RUNTIME_HTTP_CLASSES
                and x.get("resourceKindHint") in NATIVE_RUNTIME_RESOURCE_HINTS
                and x.get("responseShapeHint") in NATIVE_RUNTIME_RESPONSE_SHAPES
            ],
            "nativeExtractionZeroObserved": record.get("nativeExtractionZeroObserved") is True,
            "nativeExtractionPositiveObserved": record.get("nativeExtractionPositiveObserved") is True,
            "nativeExtractionReturnedCount": safe_count(record.get("nativeExtractionReturnedCount"))
                if record.get("nativeExtractionPositiveObserved") is True else 0,
            "sameMediaRootSuccessThenForbidden": record.get("sameMediaRootSuccessThenForbidden") is True,
            "hlsPlaylist2xxNearProviderBudgetZeroObserved": record.get("hlsPlaylist2xxNearProviderBudgetZeroObserved") is True,
            "nativePrePlayerHostOutcomes": [
                {
                    "kind": str(value.get("kind") or ""),
                    "sequence": value.get("sequence"),
                    "host": str(value.get("host") or "").strip().lower(),
                    "httpStatus": value.get("httpStatus"),
                }
                for value in (record.get("nativePrePlayerHostOutcomes") or [])[:12]
                if isinstance(value, dict)
                and value.get("kind") in {"player-page", "hls"}
                and type(value.get("sequence")) is int and 1 <= value.get("sequence") <= 999
                and (
                    (value.get("kind") == "hls" and str(value.get("host") or "") == "")
                    or (
                        value.get("kind") == "player-page"
                        and HOST.fullmatch(str(value.get("host") or "").strip().lower())
                    )
                )
                and type(value.get("httpStatus")) is int and 200 <= value.get("httpStatus") <= 599
            ],
            "nativeSourceScriptShapePatterns": [
                x for x in (record.get("nativeSourceScriptShapePatterns") or [])
                if x in {"script_html_2xx", "script_http_missing"}
            ][:2],
            "nativeProofDebtTasks": [
                clean for entry in (record.get("nativeProofDebtTasks") or [])[:8]
                if (clean := sanitize_native_proof_debt(entry)) is not None
            ][:MAX_NATIVE_PROOF_DEBTS_PER_ROW],
            "nativeTvMedia3TrackEvidence": [
                clean for entry in (record.get("nativeTvMedia3TrackEvidence") or [])[:4]
                if (clean := sanitize_native_tv_media3_track(entry)) is not None
            ][:4],
            "playerVideoFormatUnverified": record.get("playerVideoFormatUnverified") is True,
            "nativeReaderStage": record.get("nativeReaderStage")
                if record.get("nativeReaderStage") in {
                    "hls_ready_identity_unverified",
                    "player_ready_transport_unverified",
                }
                else "not_observed",
            "independentTerminalHttpStatuses": sorted({
                v for v in (record.get("independentTerminalHttpStatuses") or [])
                if type(v) is int and 400 <= v <= 599
            })[:8],
            "playerStates": [x for x in (record.get("playerStates") or [])
                             if x in PLAYER_STATES][:8],
            "playerFailureClasses": [x for x in (record.get("playerFailureClasses") or [])
                                     if x in PLAYER_FAILURES][:8],
            "readerEvidenceComplete": record.get("readerEvidenceComplete") is True,
            "proofAuthority": False, "publicationAuthority": False,
            "nativePlaybackAuthority": False, "providerMutationAuthority": False,
        }
        entries.append(sanitized)

    for report in reports[:32]:
        for row in sanitized_rows(report):
            provider = row["provider"]
            digest, scope = digest_for(source_root, provider)
            if not digest:
                continue
            entries.append({
                **row, "providerArtifactSha256": digest,
                "sourceNiakvioSha": source_sha,
                "nativeRunId": run_id, "manifestScope": scope,
            })

    result = retain_native_history_families(list(reversed(entries)))

    # Environmental nonexecution is NOT a provider media result and does not
    # consume a provider's ordinary reader/repair rows. Retain separately,
    # with strict source/run provenance and an independent 10/provider budget.
    build_entries: list[dict[str, Any]] = []
    historical_builds = previous.get("nativeBuildEnvironmentBlocks") if isinstance(previous, dict) else []
    if not isinstance(historical_builds, list):
        historical_builds = []
    for item in historical_builds[:MAX_ROWS]:
        clean = sanitize_native_gradle_build_block(item)
        if clean is None:
            continue
        old_sha = str(item.get("sourceNiakvioSha") or "")
        old_run = str(item.get("nativeRunId") or "")
        old_digest = str(item.get("manifestProviderSha256") or "")
        old_scope = item.get("manifestScope")
        if (not SHA40.fullmatch(old_sha) or not old_run.isdigit()
                or not SHA64.fullmatch(old_digest)
                or old_scope not in {"manifest.json", "vf/manifest.json"}):
            continue
        build_entries.append({
            **clean, "sourceNiakvioSha": old_sha,
            "nativeRunId": old_run, "manifestProviderSha256": old_digest,
            "manifestScope": old_scope,
            "officialClientSha": (str(item.get("officialClientSha") or "")
                if SHA40.fullmatch(str(item.get("officialClientSha") or "")) else ""),
        })
    for report in reports[:32]:
        if (not isinstance(report, dict) or report.get("schemaVersion") != 5
                or type(report.get("evidenceComplete")) is not bool):
            continue
        actual_client_sha = str(report.get("officialClientSha") or "")
        if not SHA40.fullmatch(actual_client_sha):
            actual_client_sha = ""
        for item in (report.get("nativeBuildEnvironmentBlockDiagnostics") or [])[:32]:
            clean = sanitize_native_gradle_build_block(item)
            if clean is None:
                continue
            digest, scope = digest_for(source_root, clean["provider"])
            if not digest:
                continue
            build_entries.append({
                **clean, "sourceNiakvioSha": source_sha,
                "nativeRunId": run_id, "manifestProviderSha256": digest,
                "manifestScope": scope, "officialClientSha": actual_client_sha,
            })
    build_seen: set[tuple[str, str, str, str]] = set()
    build_per_provider: dict[str, int] = {}
    durable_builds: list[dict[str, Any]] = []
    for item in reversed(build_entries):
        key = (item["provider"], item["fixture"],
               item["sourceNiakvioSha"], item["nativeRunId"])
        if (key in build_seen or
                build_per_provider.get(item["provider"], 0) >= MAX_PER_PROVIDER or
                len(durable_builds) >= MAX_ROWS):
            continue
        build_seen.add(key)
        build_per_provider[item["provider"]] = build_per_provider.get(item["provider"], 0) + 1
        durable_builds.append(item)
    return {
        "schemaVersion": 1,
        "authority": "official-android-tv-emulator-diagnostic-only",
        "primaryClient": "tv",
        "providerCount": len({row["provider"] for row in result}),
        "observationCount": len(result),
        "nativeBuildEnvironmentBlockCount": len(durable_builds),
        "nativeBuildEnvironmentBlocks": durable_builds,
        "rows": result,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerMutationAuthority": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    files = sorted(args.reports.rglob("*-brain.json")) if args.reports.is_dir() else []
    reports = []
    for path in files[:32]:
        if path.stat().st_size > MAX_REPORT_BYTES:
            raise ValueError("native diagnostic report exceeds maximum size")
        report = json.loads(path.read_text("utf-8"))
        if not isinstance(report, dict):
            raise ValueError("invalid emulator diagnostic report")
        reports.append(report)
    previous = json.loads(args.ledger.read_text("utf-8")) if args.ledger.exists() else {}
    result = merge(previous, reports,
                   source_root=args.source_root, source_sha=args.source_sha,
                   run_id=args.run_id)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", "utf-8")
    print("FIELD_BRAIN_ANDROID_TV_INGEST "
          f"reports={len(reports)} rows={result['observationCount']} "
          f"providers={result['providerCount']} mutation_authority=false "
          "native_playback_authority=false")


if __name__ == "__main__":
    main()

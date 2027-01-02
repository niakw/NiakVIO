#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from native_media_type_contract import fixture_runtime_media_type  # noqa: E402
from rotating_corpus import fixture_by_slug as rotating_fixture_by_slug  # noqa: E402
CORPUS = ROOT / ".github/triggers/nuvio-client-lab.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def kotlin_string(value: object) -> str:
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def fixture_by_slug(slug: str) -> dict:
    try:
        return rotating_fixture_by_slug(slug)
    except KeyError as error:
        raise SystemExit(str(error)) from error


def manifest_providers() -> list[dict]:
    manifest = load_json(ROOT / "manifest.json")
    providers: list[dict] = []
    seen: set[str] = set()
    for row in manifest.get("scrapers", []):
        if not isinstance(row, dict):
            continue
        provider_id = str(row.get("id") or "").strip()
        filename = str(row.get("filename") or "").strip()
        key = provider_id.casefold()
        if not provider_id or not filename or key in seen:
            continue
        source = ROOT / filename
        if not source.is_file():
            raise SystemExit(f"manifest provider bundle missing: {provider_id} -> {filename}")
        seen.add(key)
        providers.append(
            {
                "id": provider_id,
                "enabled": bool(row.get("enabled")),
                "filename": filename,
                "logo": str(row.get("logo") or "").strip(),
                "source": source,
            }
        )
    if not providers:
        raise SystemExit("manifest contains no stageable providers")
    return providers


def stage_providers(destination: Path) -> list[dict]:
    providers = manifest_providers()
    destination.mkdir(parents=True, exist_ok=True)
    staged: list[dict] = []
    for index, provider in enumerate(providers):
        asset = f"p{index:03d}.js"
        shutil.copy2(provider["source"], destination / asset)
        staged.append({**provider, "asset": asset})
    print(
        f"FIELD_NATIVE_CORPUS_STAGE providers={len(staged)} "
        f"enabled={sum(1 for row in staged if row['enabled'])} disabled={sum(1 for row in staged if not row['enabled'])}"
    )
    return staged


def provider_literal(providers: list[dict]) -> str:
    rows = []
    for provider in providers:
        rows.append(
            "ProviderSpec("
            f"id={kotlin_string(provider['id'])},"
            f"asset={kotlin_string(provider['asset'])},"
            f"enabled={'true' if provider['enabled'] else 'false'},"
            f"logo={kotlin_string(provider.get('logo') or '')}"
            ")"
        )
    return ",\n        ".join(rows)


def canonical_fixture_metadata(fixture: dict) -> dict:
    """Build the Core-shaped TMDB metadata for one canonical fixture.

    This is the fixture's own title/year identity. It never invents a language,
    genre, country or popularity score; empty structural lists satisfy Core's
    metadata contract without changing semantic facts.
    """
    tmdb_id = str(fixture.get("tmdbId") or "").strip()
    if not tmdb_id:
        return {}
    canonical_type = fixture_runtime_media_type(fixture)
    namespace = "movie" if canonical_type == "movie" else "tv"
    input_type = str(
        fixture.get("mediaType") or fixture.get("type") or fixture.get("category") or "movie"
    ).strip().lower()
    supplied = fixture.get("tmdbMetadata") or fixture.get("metadata") or {}
    if not isinstance(supplied, dict):
        supplied = {}
    title = str(
        supplied.get("title") or supplied.get("name") or fixture.get("title")
        or fixture.get("name") or fixture.get("slug") or ""
    ).strip()
    if not title:
        return {}
    metadata = dict(supplied)
    metadata["id"] = int(tmdb_id) if tmdb_id.isdigit() else tmdb_id
    metadata["title"] = title
    metadata["name"] = str(supplied.get("name") or supplied.get("title") or title).strip()
    metadata["original_title"] = str(
        supplied.get("original_title") or supplied.get("original_name") or title
    ).strip()
    metadata["original_name"] = str(
        supplied.get("original_name") or supplied.get("original_title") or metadata["name"]
    ).strip()
    raw_year = metadata.get("year") if metadata.get("year") not in (None, "") else fixture.get("year")
    try:
        year = int(raw_year)
    except (TypeError, ValueError):
        year = 0
    if year > 0:
        date = f"{year:04d}-01-01"
        metadata.setdefault("release_date", date)
        metadata.setdefault("first_air_date", date)
        if not metadata.get("year"):
            metadata["year"] = year
    aliases: list[str] = []
    supplied_aliases = supplied.get("aliases")
    alias_sources = [
        *(supplied_aliases if isinstance(supplied_aliases, list) else [supplied_aliases]),
        title, metadata["original_title"], metadata["name"], metadata["original_name"],
    ]
    for value in alias_sources:
        text = str(value or "").strip()
        if text and text not in aliases:
            aliases.append(text)
    metadata["aliases"] = aliases
    for field in ("genres", "keywords"):
        if not isinstance(metadata.get(field), list):
            metadata[field] = []
    metadata["canonicalMediaType"] = canonical_type
    metadata["nuvioInputMediaType"] = input_type
    metadata["__nuvioTmdbId"] = tmdb_id
    metadata["__nuvioTmdbNamespace"] = namespace
    return metadata


def canonical_hydration_suffix(fixture: dict) -> str:
    """Test-only JS suffix that hydrates Core's cache in place after bundle load.

    Each Core bundle owns a closure-local media cache and exposes the same
    object as __nuvioTmdbMetadataCacheV1. Replacing that global would leave the
    closure stale, so this suffix mutates the existing object after Core has
    initialized it and before the host invokes getStreams.
    """
    metadata = canonical_fixture_metadata(fixture)
    if not metadata:
        return ""
    key = f"{metadata['__nuvioTmdbNamespace']}:{metadata['__nuvioTmdbId']}"
    payload = json.dumps(metadata, ensure_ascii=False, separators=(",", ":"))
    return (
        "\n;/* NIAKVIO_CANONICAL_TMDB_HYDRATION_V1 */\n"
        "(function(g){try{"
        "var c=g.__nuvioTmdbMetadataCacheV1;"
        "if(c&&typeof c===\"object\")"
        f"c[{json.dumps(key)}]={{state:\"ok\",metadata:{payload}}};"
        "}catch(_e){}})(typeof globalThis!==\"undefined\"?globalThis:this);\n"
    )


def common_fixture_values(fixture: dict) -> dict[str, str]:
    season = fixture.get("season")
    episode = fixture.get("episode")
    config = load_json(CORPUS)
    provider_timeout_ms = max(5_000, min(int(config.get("provider_timeout_ms") or 25_000), 120_000))
    return {
        "slug": kotlin_string(fixture["slug"]),
        "tmdb": kotlin_string(fixture.get("tmdbId") or ""),
        "media_type": kotlin_string(fixture_runtime_media_type(fixture)),
        "title": kotlin_string(fixture.get("title") or fixture["slug"]),
        "season": "null" if season is None or season == "" else str(int(season)),
        "episode": "null" if episode is None or episode == "" else str(int(episode)),
        "provider_timeout_ms": str(provider_timeout_ms),
    }


TRANSPORT_HELPERS = r'''
    data class TransportProbe(
        val state: String,
        val kind: String,
        val status: Int,
        val contentType: String,
        val extm3u: Boolean,
        val durationSeconds: Double?,
        val host: String,
        val mediaHint: String,
        val audioTrackCount: Int = 0,
        val audioTrackLanguages: String = "",
        val subtitleTrackCount: Int = 0,
        val subtitleTrackLanguages: String = "",
        val audioVariantMatrix: String = "",
        val subtitleVariantMatrix: String = "",
        val variantHeights: String = "",
        val variantCodecs: String = "",
        // Independent playlist inspection is never native decode authority.
        // Keep only static enums: signed playlist/segment URLs are not logged.
        val rootPlaylistKind: String = "none",
        val childPlaylistKind: String = "none",
        val hlsChainReason: String = "none",
        val mediaSignature: String = "none",
    )

    data class LogoProbe(
        val state: String,
        val status: Int,
        val contentType: String,
        val host: String,
    )

    private fun probeLogo(raw: String, enabled: Boolean): LogoProbe {
        val host = hostOnly(raw)
        if (raw.isBlank()) return LogoProbe("missing", 0, "", host)
        if (!enabled) return LogoProbe("configured_not_probed", 0, "", host)
        return try {
            val connection = java.net.URL(raw).openConnection() as java.net.HttpURLConnection
            connection.instanceFollowRedirects = true
            connection.connectTimeout = 8_000
            connection.readTimeout = 8_000
            connection.setRequestProperty("Accept", "image/avif,image/webp,image/*,*/*;q=0.8")
            connection.setRequestProperty("Range", "bytes=0-31")
            try {
                val status = connection.responseCode
                val contentType = connection.contentType.orEmpty()
                val input = if (status in 200..299 || status == 206) connection.inputStream else connection.errorStream
                val prefix = ByteArray(16)
                val count = input?.use { it.read(prefix) } ?: 0
                val webp = count >= 12 &&
                    prefix[0].toInt() == 0x52 && prefix[1].toInt() == 0x49 &&
                    prefix[2].toInt() == 0x46 && prefix[3].toInt() == 0x46 &&
                    prefix[8].toInt() == 0x57 && prefix[9].toInt() == 0x45 &&
                    prefix[10].toInt() == 0x42 && prefix[11].toInt() == 0x50
                val png = count >= 8 &&
                    prefix[0].toInt() == 0x89 && prefix[1].toInt() == 0x50 &&
                    prefix[2].toInt() == 0x4e && prefix[3].toInt() == 0x47
                val jpeg = count >= 2 &&
                    (prefix[0].toInt() and 0xff) == 0xff && (prefix[1].toInt() and 0xff) == 0xd8
                val image = contentType.startsWith("image/", ignoreCase = true) || webp || png || jpeg
                LogoProbe(if (status in 200..299 && image) "loadable" else "unloadable", status, contentType, host)
            } finally {
                connection.disconnect()
            }
        } catch (error: Throwable) {
            LogoProbe("error", 0, error::class.simpleName.orEmpty(), host)
        }
    }

    private fun humanMediaHint(raw: String): String {
        return try {
            val path = java.net.URI(raw).path ?: return ""
            val leaf = java.net.URLDecoder.decode(path.substringAfterLast('/'), "UTF-8")
                .replace(Regex("\\.(?:m3u8|mpd|mp4|mkv|webm|m4v|ts)$", RegexOption.IGNORE_CASE), "")
            val words = leaf.split(Regex("[^A-Za-zÀ-ÿ]+"))
                .filter { it.length >= 3 && it.all { ch -> ch.isLetter() } }
            if (words.size >= 2) leaf.take(180) else ""
        } catch (_: Throwable) { "" }
    }

    private fun hostOnly(raw: String): String = try { java.net.URI(raw).host.orEmpty().lowercase() } catch (_: Throwable) { "" }

    // Keep stable route/episode segments; normalize only clearly ephemeral
    // signed tokens (long mixed alphanumeric segments or 10+ digit Unix
    // timestamps), matching Node's canonicalResourcePath exactly.
    private fun canonicalResourcePath(path: String): String =
        Regex("[^/]+").replace(path) { match ->
            val segment = match.value
            val signed = segment.length >= 16 && segment.all { ch ->
                ch in 'A'..'Z' || ch in 'a'..'z' || ch in '0'..'9' || ch == '_' || ch == '-'
            } && segment.any { it in 'A'..'Z' || it in 'a'..'z' } &&
                segment.any { it in '0'..'9' }
            val timestamp = segment.length >= 10 && segment.all { it in '0'..'9' }
            if (signed || timestamp) "~signed" else segment
        }

    // Stable source-resource digest (scheme://host[:port] + canonical path)
    // matching Node's URL.origin + canonicalResourcePath(URL.pathname).
    // Signed query/path tokens are excluded; raw URLs never emitted.
    private fun originPathSha256(raw: String): String = try {
        val uri = java.net.URI(raw)
        val scheme = uri.scheme.orEmpty().lowercase()
        if (scheme != "http" && scheme != "https") "" else {
            val host = uri.host.orEmpty().lowercase()
            val defaultPort = (scheme == "https" && uri.port == 443) || (scheme == "http" && uri.port == 80)
            val port = if (uri.port > 0 && !defaultPort) ":" + uri.port else ""
            val path = canonicalResourcePath(uri.rawPath?.takeIf { it.isNotEmpty() } ?: "/")
            sha256(scheme + "://" + host + port + path)
        }
    } catch (_: Throwable) { "" }

    private data class HttpTextResponse(
        val status: Int,
        val contentType: String,
        val body: String,
        val magicPrefix: ByteArray,
    )

    // MIME-less direct media: require an actual ISO BMFF ftyp box and a
    // recognized major brand from the same bounded post-player HTTP request.
    // HTTP 200/206 alone, HTML and arbitrary binary remain insufficient.
    private fun directContainerSignature(prefix: ByteArray): String {
        if (prefix.size < 12) return "none"
        val boxSize = (0..3).fold(0L) { total, i ->
            (total shl 8) or (prefix[i].toLong() and 255L)
        }
        if (boxSize !in 12L..1048576L ||
            String(prefix, 4, 4, Charsets.US_ASCII) != "ftyp") return "none"
        val brand = String(prefix, 8, 4, Charsets.US_ASCII).lowercase(java.util.Locale.ROOT)
        return if (brand in setOf("isom", "iso2", "iso3", "iso4", "iso5", "iso6",
                "mp41", "mp42", "avc1", "dash", "m4v ", "qt  ", "m4a ")) "mp4_ftyp" else "none"
    }

    private fun requestText(url: String, headers: Map<String, String>?, range: Boolean = false): HttpTextResponse {
        val connection = java.net.URL(url).openConnection() as java.net.HttpURLConnection
        connection.instanceFollowRedirects = true
        connection.connectTimeout = 8_000
        connection.readTimeout = 12_000
        connection.setRequestProperty("Accept", "application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*")
        if (range) connection.setRequestProperty("Range", "bytes=0-65535")
        headers.orEmpty().forEach { (key, value) -> connection.setRequestProperty(key, value) }
        return try {
            val status = connection.responseCode
            val contentType = connection.contentType.orEmpty()
            val input = if (status in 200..299) connection.inputStream else connection.errorStream
            val bytes = if (input == null) byteArrayOf() else input.use { stream ->
                val out = java.io.ByteArrayOutputStream()
                val buffer = ByteArray(8192)
                while (out.size() < 262144) {
                    val count = stream.read(buffer, 0, minOf(buffer.size, 262144 - out.size()))
                    if (count <= 0) break
                    out.write(buffer, 0, count)
                }
                out.toByteArray()
            }
            HttpTextResponse(status, contentType, String(bytes, Charsets.UTF_8),
                bytes.copyOfRange(0, minOf(64, bytes.size)))
        } finally {
            connection.disconnect()
        }
    }

    private fun firstVariant(body: String, base: String): String {
        val lines = body.lineSequence().map { it.trim() }.toList()
        for (i in lines.indices) {
            if (!lines[i].startsWith("#EXT-X-STREAM-INF", ignoreCase = true)) continue
            for (j in i + 1 until lines.size) {
                val candidate = lines[j]
                if (candidate.isBlank() || candidate.startsWith("#")) continue
                return try { java.net.URI(base).resolve(candidate).toString() } catch (_: Throwable) { "" }
            }
        }
        return ""
    }

    private data class HlsVariantGroups(
        val height: Int,
        val audioGroup: String,
        val subtitleGroup: String,
        val captionsGroup: String,
        val codecs: String,
    )

    private data class HlsTrackTopology(
        val audioTrackCount: Int = 0,
        val audioTrackLanguages: String = "",
        val subtitleTrackCount: Int = 0,
        val subtitleTrackLanguages: String = "",
        val audioVariantMatrix: String = "",
        val subtitleVariantMatrix: String = "",
        val variantHeights: String = "",
        val variantCodecs: String = "",
    )

    private fun hlsAttribute(attrs: String, name: String): String {
        val key = Regex.escape(name)
        val match = Regex(
            """(?:^|,)\s*${key}\s*=\s*(?:"([^"]*)"|([^,\s]*))""",
            RegexOption.IGNORE_CASE,
        ).find(attrs) ?: return ""
        return (match.groupValues.getOrNull(1)?.takeIf { it.isNotBlank() }
            ?: match.groupValues.getOrNull(2).orEmpty()).trim()
    }

    private fun normalizeHlsLanguage(value: String): String {
        val raw = value.trim().lowercase().replace('_', '-')
        if (raw.isBlank() || raw == "und") return ""
        val first = raw.substringBefore('-')
        val aliases = mapOf(
            "eng" to "en", "english" to "en", "anglais" to "en",
            "fra" to "fr", "fre" to "fr", "french" to "fr", "français" to "fr", "francais" to "fr",
            "hin" to "hi", "hindi" to "hi",
            "spa" to "es", "spanish" to "es", "español" to "es", "espanol" to "es",
            "jpn" to "ja", "japanese" to "ja", "japonais" to "ja",
            "kor" to "ko", "korean" to "ko", "coréen" to "ko", "coreen" to "ko",
            "deu" to "de", "ger" to "de", "german" to "de",
            "ita" to "it", "italian" to "it", "por" to "pt", "portuguese" to "pt",
            "ara" to "ar", "arabic" to "ar", "rus" to "ru", "russian" to "ru",
            "zho" to "zh", "chi" to "zh", "chinese" to "zh",
        )
        return aliases[raw] ?: aliases[first] ?: first.takeIf { it.length in 2..3 }.orEmpty()
    }

    private fun hlsTrackTopology(body: String): HlsTrackTopology {
        val audioGroups = linkedMapOf<String, MutableList<String>>()
        val textGroups = linkedMapOf<String, MutableList<String>>()
        val variants = mutableListOf<HlsVariantGroups>()
        val lines = body.lineSequence().map { it.trim() }.toList()
        fun addGroup(target: MutableMap<String, MutableList<String>>, group: String, language: String) {
            if (group.isBlank() || language.isBlank()) return
            target.getOrPut(group) { mutableListOf() }.apply { if (language !in this) add(language) }
        }
        lines.forEach { line ->
            if (!line.startsWith("#EXT-X-MEDIA", ignoreCase = true)) return@forEach
            val attrs = line.substringAfter(':', line)
            val type = hlsAttribute(attrs, "TYPE").uppercase()
            val group = hlsAttribute(attrs, "GROUP-ID")
            val language = normalizeHlsLanguage(hlsAttribute(attrs, "LANGUAGE").ifBlank { hlsAttribute(attrs, "NAME") })
            when (type) {
                "AUDIO" -> addGroup(audioGroups, group, language)
                "SUBTITLES", "CLOSED-CAPTIONS" -> addGroup(textGroups, group, language)
            }
        }
        lines.forEach { line ->
            if (!line.startsWith("#EXT-X-STREAM-INF", ignoreCase = true)) return@forEach
            val attrs = line.substringAfter(':', line)
            val height = Regex("""RESOLUTION\s*=\s*\d{2,5}\s*[xX]\s*(\d{2,5})""", RegexOption.IGNORE_CASE)
                .find(attrs)?.groupValues?.getOrNull(1)?.toIntOrNull() ?: 0
            variants += HlsVariantGroups(
                height,
                hlsAttribute(attrs, "AUDIO"),
                hlsAttribute(attrs, "SUBTITLES"),
                hlsAttribute(attrs, "CLOSED-CAPTIONS").takeUnless { it.equals("NONE", ignoreCase = true) }.orEmpty(),
                hlsAttribute(attrs, "CODECS")
                    .split(',')
                    .map { it.trim() }
                    .filter { it.matches(Regex("""[A-Za-z0-9._-]{1,64}""")) }
                    .distinct()
                    .joinToString("|"),
            )
        }
        fun union(groups: Map<String, List<String>>): List<String> = groups.values.flatten().filter { it.isNotBlank() }.distinct()
        fun matrix(selector: (HlsVariantGroups) -> List<String>): String =
            variants.filter { it.height > 0 }.joinToString(";") { variant ->
                "${variant.height}:" + selector(variant).filter { it.isNotBlank() }.distinct().joinToString("|")
            }
        val audioUnion = union(audioGroups)
        val subtitleUnion = union(textGroups)
        return HlsTrackTopology(
            audioUnion.size, audioUnion.joinToString(","),
            subtitleUnion.size, subtitleUnion.joinToString(","),
            matrix { audioGroups[it.audioGroup].orEmpty() },
            matrix { (textGroups[it.subtitleGroup].orEmpty() + textGroups[it.captionsGroup].orEmpty()).distinct() },
            variants.map { it.height }.filter { it > 0 }.distinct().joinToString(","),
            variants.filter { it.height > 0 }.joinToString(";") { variant ->
                "${variant.height}:${variant.codecs}"
            },
        )
    }

    private fun hlsPlaylistKind(body: String): String {
        val rows = body.lineSequence().map { it.trim() }.filter { it.isNotBlank() }.toList()
        if (rows.firstOrNull()?.equals("#EXTM3U", ignoreCase = true) != true) return "invalid"
        // Media3 expects a media playlist at the child of EXT-X-STREAM-INF.
        // An EXT-M3U 200 or a second multivariant is NOT a successful child.
        if (rows.any { it.startsWith("#EXT-X-STREAM-INF:", ignoreCase = true) }) {
            return "multivariant"
        }
        if (rows.any {
            it.startsWith("#EXTINF:", ignoreCase = true) ||
            it.startsWith("#EXT-X-PART:", ignoreCase = true) ||
            it.startsWith("#EXT-X-TARGETDURATION:", ignoreCase = true)
        }) return "media"
        return "unknown"
    }

    private fun hlsDuration(body: String): Double? {
        var total = 0.0
        var count = 0
        Regex("#EXTINF\\s*:\\s*([0-9]+(?:\\.[0-9]+)?)", RegexOption.IGNORE_CASE)
            .findAll(body).forEach { match ->
                match.groupValues.getOrNull(1)?.toDoubleOrNull()?.let { value ->
                    if (value > 0) { total += value; count += 1 }
                }
            }
        return if (count >= 2 && total >= 60.0) total else null
    }

    private fun probeTransport(url: String, headers: Map<String, String>?): TransportProbe {
        val host = hostOnly(url)
        val hint = humanMediaHint(url)
        return try {
            val lower = url.lowercase()
            val hlsHint = lower.contains(".m3u8") || lower.contains("/hls/") || lower.contains("/hls2/")
            val directHint = Regex("\\.(?:mp4|mkv|webm|m4v)(?:[?#]|$)", RegexOption.IGNORE_CASE).containsMatchIn(url)
            val response = requestText(url, headers, range = directHint)
            val (status, contentType, body) = response
            if (status !in 200..299) {
                TransportProbe("dead", if (hlsHint) "hls" else if (directHint) "direct" else "unknown", status, contentType, false, null, host, hint)
            } else if (hlsHint || contentType.contains("mpegurl", ignoreCase = true) || body.trimStart().startsWith("#EXTM3U", ignoreCase = true)) {
                val extm3u = body.trimStart().startsWith("#EXTM3U", ignoreCase = true)
                if (!extm3u) TransportProbe("dead", "hls", status, contentType, false, null, host, hint)
                else {
                    var duration = hlsDuration(body)
                    val rootKind = hlsPlaylistKind(body)
                    var childKind = "none"
                    var chainState = if (rootKind == "media") "ok" else "unknown"
                    var chainReason = if (rootKind == "media") "media_playlist_root" else "unverified"
                    if (rootKind == "multivariant") {
                        val child = firstVariant(body, url)
                        if (child.isBlank()) {
                            chainReason = "missing_variant_uri"
                        } else {
                            // This independent GET runs AFTER the official player
                            // attempt and cannot certify a one-shot/signed URL's
                            // prior playback behavior. Never preconsume it.
                            try {
                                val (childStatus, _, childBody) = requestText(child, headers)
                                childKind = if (childStatus in 200..299) hlsPlaylistKind(childBody) else "unavailable"
                                when (childKind) {
                                    "media" -> {
                                        chainState = "ok"
                                        chainReason = "media_playlist_child"
                                        duration = hlsDuration(childBody)
                                    }
                                    "multivariant" -> {
                                        chainState = "dead"
                                        chainReason = "child_unexpected_multivariant"
                                    }
                                    "invalid", "unknown" -> {
                                        chainState = "unknown"
                                        chainReason = "child_not_media_playlist"
                                    }
                                    else -> chainReason = "child_http_unverified"
                                }
                            } catch (_: Throwable) {
                                chainReason = "child_probe_unverified"
                            }
                        }
                    } else if (rootKind != "media") {
                        chainReason = "root_missing_media_tags"
                    }
                    val topology = hlsTrackTopology(body)
                    TransportProbe(
                        chainState, "hls", status, contentType, true, duration, host, hint,
                        rootPlaylistKind = rootKind,
                        childPlaylistKind = childKind,
                        hlsChainReason = chainReason,
                        audioTrackCount = topology.audioTrackCount,
                        audioTrackLanguages = topology.audioTrackLanguages,
                        subtitleTrackCount = topology.subtitleTrackCount,
                        subtitleTrackLanguages = topology.subtitleTrackLanguages,
                        audioVariantMatrix = topology.audioVariantMatrix,
                        subtitleVariantMatrix = topology.subtitleVariantMatrix,
                        variantHeights = topology.variantHeights,
                        variantCodecs = topology.variantCodecs,
                    )
                }
            } else if (contentType.contains("text/html", ignoreCase = true) || body.trimStart().startsWith("<!doctype html", ignoreCase = true) || body.trimStart().startsWith("<html", ignoreCase = true)) {
                TransportProbe("dead", "html", status, contentType, false, null, host, hint)
            } else if (directHint || contentType.startsWith("video/", ignoreCase = true) || status == 206) {
                TransportProbe("ok", "direct", status, contentType, false, null, host, hint,
                    mediaSignature = directContainerSignature(response.magicPrefix))
            } else {
                TransportProbe("unknown", "unknown", status, contentType, false, null, host, hint)
            }
        } catch (error: Throwable) {
            TransportProbe("error", "unknown", 0, error::class.simpleName.orEmpty(), false, null, host, hint)
        }
    }
'''


def desktop_test(fixture: dict, providers: list[dict]) -> str:
    f = common_fixture_values(fixture)
    return f'''package com.nuvio.app.features.plugins

import com.nuvio.app.features.plugins.runtime.PluginRuntime
import java.io.File
import java.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertTrue

class NiakvioNativeCorpusDesktopTest {{
    data class ProviderSpec(val id: String, val asset: String, val enabled: Boolean, val logo: String)

    private val workspace = File(System.getenv("GITHUB_WORKSPACE"))
    private val root = File(workspace, "niakvio/native-corpus-stage")
    private val resultFile = File(workspace, "desktop-native-corpus-{fixture['slug']}.log")
    private val providers = listOf(
        {provider_literal(providers)}
    )

    private fun b64(value: Any?): String = Base64.getUrlEncoder().withoutPadding()
        .encodeToString((value?.toString() ?: "").toByteArray(Charsets.UTF_8))

    private fun sha256(value: String): String =
        java.security.MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray(Charsets.UTF_8))
            .joinToString("") {{ "%02x".format(it.toInt() and 0xff) }}

    private fun emit(message: String) {{
        println(message)
        resultFile.appendText(message + "\\n")
    }}
{TRANSPORT_HELPERS}
    @Test
    fun selectedFixtureAcrossEveryProvider() = runBlocking {{
        val fixtureSlug = {f['slug']}
        val tmdbId = {f['tmdb']}
        val mediaType = {f['media_type']}
        val title = {f['title']}
        val season: Int? = {f['season']}
        val episode: Int? = {f['episode']}
        val errors = java.util.Collections.synchronizedList(mutableListOf<String>())
        emit("FIELD_NATIVE_CORPUS_BEGIN client=desktop fixture=$fixtureSlug title64=${{b64(title)}} providers=${{providers.size}}")
        for (providerBatch in providers.chunked(6)) {{
            val providerJobs = providerBatch.map {{ provider ->
                async(Dispatchers.IO) {{
                    val started = System.currentTimeMillis()
            try {{
                val rows = kotlinx.coroutines.withTimeout({f['provider_timeout_ms']}L) {{
                    PluginRuntime.executePlugin(
                        code = File(root, provider.asset).readText(),
                        tmdbId = tmdbId,
                        mediaType = mediaType,
                        season = season,
                        episode = episode,
                        scraperId = provider.id,
                    )
                }}
                val elapsedMs = System.currentTimeMillis() - started
                val blockingStage = if (rows.isEmpty()) "provider_returned_zero" else "none"
                val phaseState = if (rows.isEmpty()) "empty" else "completed"
                emit("FIELD_NATIVE_RESULT client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} enabled=${{provider.enabled}} duration_ms=$elapsedMs count=${{rows.size}} budget_ms={f['provider_timeout_ms']} timeout_origin=none blocking_stage=$blockingStage")
                emit("FIELD_NATIVE_PHASE_DIAGNOSTIC client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} phase=provider_execution state=$phaseState duration_ms=$elapsedMs budget_ms={f['provider_timeout_ms']} timeout_origin=none blocking_stage=$blockingStage returned_count=${{rows.size}} proof_authority=false raw_content_logged=false")
                rows.take(3).forEachIndexed {{ index, row ->
                    val hint = humanMediaHint(row.url)
                    emit("FIELD_NATIVE_ROW client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} index=$index title64=${{b64(row.title)}} name64=${{b64(row.name)}} logical_provider64=${{b64(row.provider)}} quality64=${{b64(row.quality)}} language64=${{b64(row.language)}} type64=${{b64(row.type)}} host64=${{b64(hostOnly(row.url))}} media_hint64=${{b64(hint)}} stream_sha256=${{sha256(row.url)}} stream_resource_sha256=${{originPathSha256(row.url)}}")
                }}
                rows.firstOrNull()?.let {{ row ->
                    val probe = probeTransport(row.url, row.headers)
                    emit("FIELD_NATIVE_TRANSPORT client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} state=${{probe.state}} kind=${{probe.kind}} status=${{probe.status}} content_type64=${{b64(probe.contentType)}} extm3u=${{probe.extm3u}} audio_track_count=${{probe.audioTrackCount}} audio_track_languages64=${{b64(probe.audioTrackLanguages)}} subtitle_track_count=${{probe.subtitleTrackCount}} subtitle_track_languages64=${{b64(probe.subtitleTrackLanguages)}} audio_variant_matrix64=${{b64(probe.audioVariantMatrix)}} subtitle_variant_matrix64=${{b64(probe.subtitleVariantMatrix)}} variant_heights64=${{b64(probe.variantHeights)}} variant_codecs64=${{b64(probe.variantCodecs)}} duration_seconds=${{probe.durationSeconds ?: 0.0}} host64=${{b64(probe.host)}} media_hint64=${{b64(probe.mediaHint)}}")
                }}
            }} catch (error: Throwable) {{
                val elapsedMs = System.currentTimeMillis() - started
                val timedOut = error is kotlinx.coroutines.TimeoutCancellationException
                val timeoutOrigin = if (timedOut) "provider_budget" else "none"
                val blockingStage = if (timedOut) "provider_timeout" else "provider_error"
                val phaseState = if (timedOut) "timeout" else "error"
                errors += provider.id + ":" + (error.message ?: error::class.simpleName.orEmpty())
                emit("FIELD_NATIVE_ERROR client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} duration_ms=$elapsedMs error64=${{b64(error.message ?: error.toString())}} budget_ms={f['provider_timeout_ms']} timeout_origin=$timeoutOrigin blocking_stage=$blockingStage")
                emit("FIELD_NATIVE_PHASE_DIAGNOSTIC client=desktop fixture=$fixtureSlug provider64=${{b64(provider.id)}} phase=provider_execution state=$phaseState duration_ms=$elapsedMs budget_ms={f['provider_timeout_ms']} timeout_origin=$timeoutOrigin blocking_stage=$blockingStage returned_count=0 proof_authority=false raw_content_logged=false")
            }}
                }}
            }}
            providerJobs.awaitAll()
        }}
        emit("FIELD_NATIVE_CORPUS_END client=desktop fixture=$fixtureSlug errors=${{errors.size}}")
        assertTrue(errors.isEmpty(), "native provider runtime errors: " + errors.take(12).joinToString(" | "))
    }}
}}
'''


def android_test(fixture: dict, providers: list[dict], client: str) -> str:
    f = common_fixture_values(fixture)
    # Normal corpus coverage keeps its 25s execution guard. One explicitly
    # selected provider on the *official* native client may need more than
    # 25s for its sequential embed fallbacks. The lab budget must be explicit,
    # bounded and test-owned: never silently extend every 140-provider census.
    raw_android_timeout = os.environ.get("NIAKVIO_ANDROID_PROVIDER_TIMEOUT_MS", "").strip()
    if raw_android_timeout:
        if not raw_android_timeout.isdecimal():
            raise ValueError("targeted native provider timeout must be an integer in milliseconds")
        requested_timeout = int(raw_android_timeout)
        if not 5_000 <= requested_timeout <= 60_000:
            raise ValueError("targeted native provider timeout must be between 5000 and 60000 ms")
        f["provider_timeout_ms"] = str(requested_timeout)
        print(f"FIELD_NATIVE_PROVIDER_BUDGET client={client} ms={requested_timeout} source=targeted_override playback_authority=false")
    else:
        f["provider_timeout_ms"] = str(min(int(f["provider_timeout_ms"]), 25_000))
        print(f"FIELD_NATIVE_PROVIDER_BUDGET client={client} ms={f['provider_timeout_ms']} source=default_corpus playback_authority=false")
    if client == "mobile":
        package = "com.nuvio.app.features.plugins"
        klass = "NiakvioNativeCorpusMobileTest"
        runtime_decl = ""
        execute = "PluginRuntime.executePlugin"
        imports = "import com.nuvio.app.features.plugins.runtime.PluginRuntime"
    else:
        package = "com.nuvio.tv.core.plugin"
        klass = "NiakvioNativeCorpusTvTest"
        # Never share a PluginRuntime with a provider worker that may outlive its
        # hard timeout. A timed-out daemon is abandoned with its own runtime.
        runtime_decl = ""
        execute = "PluginRuntime().executePlugin"
        imports = ""
    hydration_suffix = canonical_hydration_suffix(fixture)
    return f'''package {package}

import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
{imports}
import java.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Test

class {klass} {{
    data class ProviderSpec(val id: String, val asset: String, val enabled: Boolean, val logo: String)
{runtime_decl}    private val providers = listOf(
        {provider_literal(providers)}
    )

    private val canonicalMetadataHydrationSuffix: String = {kotlin_string(hydration_suffix)}

    private fun code(asset: String): String {{
        val source = InstrumentationRegistry.getInstrumentation().context.assets
            .open("niakvio/$asset").bufferedReader().use {{ it.readText() }}
        return source + canonicalMetadataHydrationSuffix
    }}

    private fun b64(value: Any?): String = Base64.getUrlEncoder().withoutPadding()
        .encodeToString((value?.toString() ?: "").toByteArray(Charsets.UTF_8))

    private fun sha256(value: String): String =
        java.security.MessageDigest.getInstance("SHA-256")
            .digest(value.toByteArray(Charsets.UTF_8))
            .joinToString("") {{ "%02x".format(it.toInt() and 0xff) }}

    private val emitLock = Any()

    private fun emit(message: String) {{
        synchronized(emitLock) {{
            println(message)
            Log.i("NiakvioCorpus", message)
        }}
    }}
{TRANSPORT_HELPERS}
    @Test
    fun selectedFixtureAcrossEveryProvider() = runBlocking {{
        val fixtureSlug = {f['slug']}
        val tmdbId = {f['tmdb']}
        val mediaType = {f['media_type']}
        val title = {f['title']}
        val season: Int? = {f['season']}
        val episode: Int? = {f['episode']}
        val errors = java.util.Collections.synchronizedList(mutableListOf<String>())
        emit("FIELD_NATIVE_CORPUS_BEGIN client={client} fixture=$fixtureSlug title64=${{b64(title)}} providers=${{providers.size}}")
        for (providerBatch in providers.chunked(6)) {{
            val providerJobs = providerBatch.map {{ provider ->
                async(Dispatchers.IO) {{
                    val started = System.currentTimeMillis()
                    var providerTimedOut = false
            try {{
                val providerExecutor = java.util.concurrent.Executors.newSingleThreadExecutor {{ runnable ->
                    Thread(runnable, "niakvio-provider-" + provider.id).apply {{ isDaemon = true }}
                }}
                val providerFuture = providerExecutor.submit(java.util.concurrent.Callable {{
                    runBlocking {{
                        {execute}(
                            code = code(provider.asset),
                            tmdbId = tmdbId,
                            mediaType = mediaType,
                            season = season,
                            episode = episode,
                            scraperId = provider.id,
                        )
                    }}
                }})
                val rows = try {{
                    providerFuture.get({f['provider_timeout_ms']}L, java.util.concurrent.TimeUnit.MILLISECONDS)
                }} catch (timeout: java.util.concurrent.TimeoutException) {{
                    providerTimedOut = true
                    providerFuture.cancel(true)
                    throw RuntimeException("provider_hard_timeout_ms={f['provider_timeout_ms']}", timeout)
                }} finally {{
                    if (providerTimedOut) {{
                        providerExecutor.shutdownNow()
                    }} else {{
                        providerExecutor.shutdown()
                    }}
                }}
                val elapsedMs = System.currentTimeMillis() - started
                val blockingStage = if (rows.isEmpty()) "provider_returned_zero" else "none"
                val phaseState = if (rows.isEmpty()) "empty" else "completed"
                emit("FIELD_NATIVE_RESULT client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} enabled=${{provider.enabled}} duration_ms=$elapsedMs count=${{rows.size}} budget_ms={f['provider_timeout_ms']} timeout_origin=none blocking_stage=$blockingStage")
                emit("FIELD_NATIVE_PHASE_DIAGNOSTIC client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} phase=provider_execution state=$phaseState duration_ms=$elapsedMs budget_ms={f['provider_timeout_ms']} timeout_origin=none blocking_stage=$blockingStage returned_count=${{rows.size}} proof_authority=false raw_content_logged=false")
                rows.take(3).forEachIndexed {{ index, row ->
                    val hint = humanMediaHint(row.url)
                    emit("FIELD_NATIVE_ROW client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} index=$index title64=${{b64(row.title)}} name64=${{b64(row.name)}} logical_provider64=${{b64(row.provider)}} quality64=${{b64(row.quality)}} language64=${{b64(row.language)}} type64=${{b64(row.type)}} host64=${{b64(hostOnly(row.url))}} media_hint64=${{b64(hint)}} stream_sha256=${{sha256(row.url)}} stream_resource_sha256=${{originPathSha256(row.url)}}")
                }}
                rows.firstOrNull()?.let {{ row ->
                    val probe = probeTransport(row.url, row.headers)
                    emit("FIELD_NATIVE_TRANSPORT client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} state=${{probe.state}} kind=${{probe.kind}} status=${{probe.status}} content_type64=${{b64(probe.contentType)}} extm3u=${{probe.extm3u}} audio_track_count=${{probe.audioTrackCount}} audio_track_languages64=${{b64(probe.audioTrackLanguages)}} subtitle_track_count=${{probe.subtitleTrackCount}} subtitle_track_languages64=${{b64(probe.subtitleTrackLanguages)}} audio_variant_matrix64=${{b64(probe.audioVariantMatrix)}} subtitle_variant_matrix64=${{b64(probe.subtitleVariantMatrix)}} variant_heights64=${{b64(probe.variantHeights)}} variant_codecs64=${{b64(probe.variantCodecs)}} duration_seconds=${{probe.durationSeconds ?: 0.0}} host64=${{b64(probe.host)}} media_hint64=${{b64(probe.mediaHint)}}")
                }}
            }} catch (error: Throwable) {{
                val elapsedMs = System.currentTimeMillis() - started
                val timedOut = providerTimedOut || error.message?.startsWith("provider_hard_timeout_ms={f['provider_timeout_ms']}") == true
                val timeoutOrigin = if (timedOut) "provider_budget" else "none"
                val blockingStage = if (timedOut) "provider_timeout" else "provider_error"
                val phaseState = if (timedOut) "timeout" else "error"
                errors += provider.id + ":" + (error.message ?: error::class.simpleName.orEmpty())
                emit("FIELD_NATIVE_ERROR client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} duration_ms=$elapsedMs error64=${{b64(error.message ?: error.toString())}} budget_ms={f['provider_timeout_ms']} timeout_origin=$timeoutOrigin blocking_stage=$blockingStage")
                emit("FIELD_NATIVE_PHASE_DIAGNOSTIC client={client} fixture=$fixtureSlug provider64=${{b64(provider.id)}} phase=provider_execution state=$phaseState duration_ms=$elapsedMs budget_ms={f['provider_timeout_ms']} timeout_origin=$timeoutOrigin blocking_stage=$blockingStage returned_count=0 proof_authority=false raw_content_logged=false")
            }}
                }}
            }}
            providerJobs.awaitAll()
        }}
        emit("FIELD_NATIVE_CORPUS_END client={client} fixture=$fixtureSlug errors=${{errors.size}}")
        assertTrue("native provider runtime errors: " + errors.take(12).joinToString(" | "), errors.isEmpty())
    }}
}}
'''


def prepare_desktop(workspace: Path, fixture: dict) -> None:
    providers = stage_providers(ROOT / "native-corpus-stage")
    target = workspace / "nuvio-desktop/composeApp/src/desktopTest/kotlin/com/nuvio/app/features/plugins/NiakvioNativeCorpusDesktopTest.kt"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(desktop_test(fixture, providers), encoding="utf-8")


def enable_mobile_device_tests(repo: Path) -> None:
    build = repo / "composeApp/build.gradle.kts"
    text = build.read_text(encoding="utf-8")
    compilation_needle = "        withHostTest {}\n\n        compilerOptions {"
    compilation_replacement = '''        withHostTest {}
        withDeviceTest {
            instrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
            execution = "HOST"
        }

        compilerOptions {'''
    if text.count(compilation_needle) != 1:
        raise SystemExit(f"mobile device-test compilation anchor count={text.count(compilation_needle)}")
    text = text.replace(compilation_needle, compilation_replacement, 1)
    source_needle = "        commonMain.dependencies {"
    source_replacement = '''        val androidDeviceTest by getting {
            dependencies {
                implementation("junit:junit:4.13.2")
                implementation("androidx.test.ext:junit:1.3.0")
                implementation("androidx.test:runner:1.7.0")
            }
        }
        commonMain.dependencies {'''
    if text.count(source_needle) != 1:
        raise SystemExit(f"mobile device-test dependency anchor count={text.count(source_needle)}")
    build.write_text(text.replace(source_needle, source_replacement, 1), encoding="utf-8")
    (repo / "composeApp/src/androidMain/AndroidManifest.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<manifest xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <uses-permission android:name="android.permission.INTERNET" />\n'
        '</manifest>\n',
        encoding="utf-8",
    )


def enable_tv_tests(repo: Path) -> None:
    build = repo / "app/build.gradle.kts"
    text = build.read_text(encoding="utf-8")
    signing = '        debug {\n            signingConfig = signingConfigs.getByName("release")'
    if signing not in text:
        raise SystemExit("NuvioTV debug signing anchor missing")
    text = text.replace(signing, '        debug {\n            signingConfig = signingConfigs.getByName("debug")', 1)
    runner_anchor = '        versionName = "0.8.4-beta"\n'
    if runner_anchor not in text:
        raise SystemExit("NuvioTV defaultConfig anchor missing")
    text = text.replace(runner_anchor, runner_anchor + '        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"\n', 1)
    text += (
        '\n\ndependencies {\n'
        '    androidTestImplementation("androidx.test.ext:junit:1.3.0")\n'
        '    androidTestImplementation("androidx.test:runner:1.7.0")\n'
        '    androidTestImplementation("androidx.test.uiautomator:uiautomator:2.3.0")\n'
        '}\n'
    )
    build.write_text(text, encoding="utf-8")


def prepare_android(workspace: Path, fixture: dict) -> None:
    providers = manifest_providers()

    mobile = workspace / "nuvio-mobile"
    enable_mobile_device_tests(mobile)
    mobile_assets = mobile / "composeApp/src/androidDeviceTest/assets/niakvio"
    staged = stage_providers(mobile_assets)
    mobile_test = mobile / "composeApp/src/androidDeviceTest/kotlin/com/nuvio/app/features/plugins/NiakvioNativeCorpusMobileTest.kt"
    mobile_test.parent.mkdir(parents=True, exist_ok=True)
    mobile_test.write_text(android_test(fixture, staged, "mobile"), encoding="utf-8")

    tv = workspace / "nuvio-tv"
    enable_tv_tests(tv)
    tv_assets = tv / "app/src/androidTest/assets/niakvio"
    tv_assets.mkdir(parents=True, exist_ok=True)
    for provider in staged:
        shutil.copy2(provider["source"], tv_assets / provider["asset"])
    tv_test = tv / "app/src/androidTest/java/com/nuvio/tv/core/plugin/NiakvioNativeCorpusTvTest.kt"
    tv_test.parent.mkdir(parents=True, exist_ok=True)
    tv_test.write_text(android_test(fixture, staged, "tv"), encoding="utf-8")

    if len(providers) != len(staged):
        raise SystemExit("native corpus staging changed provider population")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=("desktop", "android"))
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--workspace", default=str(ROOT.parent))
    args = parser.parse_args()
    fixture = fixture_by_slug(args.fixture)
    workspace = Path(args.workspace).resolve()
    if args.target == "desktop":
        prepare_desktop(workspace, fixture)
    else:
        prepare_android(workspace, fixture)
    print(
        f"FIELD_NATIVE_CORPUS_PREPARED target={args.target} fixture={args.fixture} "
        f"title={fixture.get('title')} tmdb={fixture.get('tmdbId')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

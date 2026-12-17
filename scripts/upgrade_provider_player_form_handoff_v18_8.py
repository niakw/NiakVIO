#!/usr/bin/env python3
"""V18.8: submit bounded same-origin hidden player forms after GET extraction misses.

Some generic file-host players expose the terminal media only after a hidden-form
handoff on the canonical player page. This capability is deliberately structural:
it recognizes a bounded F1-style hidden form, echoes only its hidden fields back
to the same origin, optionally restores the opaque file_code from the current
player URL, and then reuses the existing packed-player/media extraction path.

No provider/domain/fixture rule is encoded and no form body is ever traced.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "scripts" / "provider_base_store.py"
MARKER = "NIAKVIO_PROVIDER_PLAYER_FORM_HANDOFF_V18_8"


def once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise AssertionError(f"{label}: expected one anchor, got {count}")
    return text.replace(old, new, 1)


def patch() -> bool:
    text = BASE.read_text(encoding="utf-8")
    if MARKER in text:
        validate(text)
        return False
    for required in (
        "NIAKVIO_PROVIDER_PACKED_PLAYER_V18_6",
        "NIAKVIO_PROVIDER_PLAYER_ROUTE_VARIANT_V18_7",
    ):
        if required not in text:
            raise AssertionError(f"V18.8 requires {required}")

    anchor = "async function _crawlDirectMedia(seedUrls, referer, maxDepth) {\n"
    helper = r'''/* NIAKVIO_PROVIDER_PLAYER_FORM_HANDOFF_V18_8 */
function _spv188DecodeAttr(value) {
  return _text(value).replace(/&(amp|quot|#39);/gi, function(_match, entity) {
    const key = String(entity).toLowerCase();
    return key === "quot" ? '"' : key === "#39" ? "'" : "&";
  });
}
function _spv188HtmlAttr(tag, name) {
  const source = _text(tag);
  const key = _text(name);
  if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(key)) return "";
  const quoted = source.match(new RegExp("\\b" + key + "\\s*=\\s*([\\\"'])([\\s\\S]*?)\\1", "i"));
  if (quoted) return _spv188DecodeAttr(quoted[2]);
  const bare = source.match(new RegExp("\\b" + key + "\\s*=\\s*([^\\s>]+)", "i"));
  return bare ? _spv188DecodeAttr(bare[1]) : "";
}
function _spv188PlayerForm(html, pageUrl) {
  const source = _text(html).slice(0, 524288);
  if (!source || !/^https?:\/\//i.test(_text(pageUrl))) return null;
  const forms = /<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi;
  let match, scanned = 0;
  while ((match = forms.exec(source)) && scanned++ < 8) {
    const attrs = match[1] || "";
    if (_spv188HtmlAttr(attrs, "id").toUpperCase() !== "F1") continue;
    const method = _spv188HtmlAttr(attrs, "method").toUpperCase();
    if (method && method !== "POST") continue;
    let page, target;
    try {
      page = new URL(pageUrl);
      target = new URL(_spv188HtmlAttr(attrs, "action") || page.toString(), page.toString());
    } catch (_) { return null; }
    if (!/^https?:$/i.test(target.protocol) || target.origin !== page.origin) return null;
    const params = new URLSearchParams();
    const inputs = match[2].match(/<input\b[^>]*>/gi) || [];
    for (const tag of inputs.slice(0, 32)) {
      const type = _spv188HtmlAttr(tag, "type").toLowerCase();
      if (type && type !== "hidden") continue;
      const name = _spv188HtmlAttr(tag, "name");
      if (!/^[A-Za-z0-9_.:-]{1,64}$/.test(name)) continue;
      const value = _spv188HtmlAttr(tag, "value").slice(0, 2048);
      params.append(name, value);
    }
    if (!params.has("file_code")) {
      const code = page.pathname.split("/").filter(Boolean).pop() || "";
      if (/^[A-Za-z0-9_-]{3,160}$/.test(code)) params.set("file_code", code);
    }
    if (![...params.keys()].length) return null;
    target.hash = "";
    return { url: target.toString(), body: params.toString() };
  }
  return null;
}
'''
    text = once(text, anchor, helper + anchor, "v18.8-form-helper")

    # V18.6 changes the text branch before V18.7 adds its route variant. Anchor
    # only to the stable current ProviderBase shape: contentType includes("json").
    text = once(
        text,
        "      let urls = [];\n      if (contentType.includes(\"json\")) {\n",
        "      let urls = [];\n      let playerText = \"\";\n      if (contentType.includes(\"json\")) {\n",
        "v18.8-declare-player-html",
    )
    text = once(
        text,
        "        const playerText = await response.text();\n",
        "        playerText = await response.text();\n",
        "v18.8-retain-player-html",
    )

    old_handoff = '''      if (direct.length) {
        streams.push(..._streams(direct, responseUrl));
        continue;
      }
      // The same opaque player id is often exposed under a landing/embed path
'''
    new_handoff = '''      if (direct.length) {
        streams.push(..._streams(direct, responseUrl));
        continue;
      }
      const formRequest = playerText ? _spv188PlayerForm(playerText, responseUrl) : null;
      if (formRequest && requests < 10) {
        try {
          requests += 1;
          const postResponse = await fetch(formRequest.url, {
            method: "POST",
            headers: {
              Accept: "text/html,application/xhtml+xml,*/*;q=0.8",
              "Content-Type": "application/x-www-form-urlencoded",
              Referer: responseUrl
            },
            body: formRequest.body,
            redirect: "follow"
          });
          if (postResponse && postResponse.ok) {
            const postUrl = _text(postResponse.url || formRequest.url);
            const postText = await postResponse.text();
            const postDecoded = _spv186UnpackPackedPlayer(postText);
            const postUrls = _extractUrls(postDecoded, postUrl);
            const postDirect = postUrls.filter(_directMedia);
            if (postDirect.length) {
              streams.push(..._streams(postDirect, postUrl));
              continue;
            }
            if (row.depth < Math.max(0, Number(maxDepth) || 0)) {
              for (const nested of postUrls.filter(_crawlEligible).slice(0, 6)) {
                const next = _crawlCanonical(nested);
                if (next && !seen.has(next)) queue.push({ url: next, depth: row.depth + 1, referer: postUrl });
              }
            }
          }
        } catch (_) {}
      }
      // The same opaque player id is often exposed under a landing/embed path
'''
    text = once(text, old_handoff, new_handoff, "v18.8-submit-player-form")

    BASE.write_text(text, encoding="utf-8")
    validate(text)
    return True


def validate(text: str | None = None) -> None:
    value = text if text is not None else BASE.read_text(encoding="utf-8")
    if value.count(MARKER) != 1:
        raise AssertionError(f"V18.8 marker count={value.count(MARKER)}")
    for needle in (
        "function _spv188PlayerForm(html, pageUrl)",
        '!== "F1"',
        "target.origin !== page.origin",
        'params.has("file_code")',
        'let playerText = "";',
        "const formRequest = playerText ? _spv188PlayerForm(playerText, responseUrl) : null;",
        'method: "POST"',
        '"Content-Type": "application/x-www-form-urlencoded"',
        "const postDecoded = _spv186UnpackPackedPlayer(postText);",
        "_spv188DecodeAttr(quoted[2])",
    ):
        if needle not in value:
            raise AssertionError(f"V18.8 missing {needle}")
    # V33 deliberately narrowed URL-only media recognition. Keep historical
    # compatibility, but never accept the older broad filter on a V33 base.
    v33 = "NIAKVIO_PROVIDER_MEDIA_MIME_BEFORE_URL_V33"
    start = "if (postResponse && postResponse.ok) {"
    end = "for (const variant of _spv187PlayerRouteVariants(responseUrl))"
    if value.count(start) != 1 or value.count(end) != 1:
        raise AssertionError("V18.8 missing unique POST handoff boundary")
    post = value.split(start, 1)[1].split(end, 1)[0]
    legacy = "const postDirect = postUrls.filter(_directMedia);"
    current = "const postDirect = postUrls.filter(_crawlMediaFileUrl);"
    if v33 in value:
        if value.count(v33) != 1 or legacy in post or current not in post:
            raise AssertionError("V18.8 V33 narrowed POST media filter missing")
        if "streams.push(..._spv26ExplicitMediaRows(postDecoded, postUrl, postUrl));" not in post:
            raise AssertionError("V18.8 V33 structured POST media evidence missing")
        if "function _crawlMediaFileUrl(url)" not in value:
            raise AssertionError("V18.8 V33 media file predicate missing")
    elif legacy not in post:
        raise AssertionError("V18.8 legacy POST media filter missing")
    if "streams.push(..._streams(postDirect, postUrl));" not in post:
        raise AssertionError("V18.8 POST media output missing")
    section = value.split("/* NIAKVIO_PROVIDER_PLAYER_FORM_HANDOFF_V18_8 */", 1)[1].split(
        "async function _crawlDirectMedia", 1
    )[0].casefold()
    for forbidden in (
        "mugiwara",
        "smoothpre",
        "ansembed",
        "jujutsu",
        "vidhide",
        "eval(",
    ):
        if forbidden in section:
            raise AssertionError(f"V18.8 provider-specific/unsafe token leaked: {forbidden}")


def main() -> int:
    changed = patch()
    print(
        f"PROVIDER_PLAYER_FORM_HANDOFF_V18_8_OK changed={str(changed).lower()} "
        "same_origin=1 hidden_fields_max=32 html_bytes_max=524288 post_budgeted=1 provider_specific_rules=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import {
  applyCommittedProviderLogos,
  buildCatalogFromPublished,
  manifestsFromCatalog,
  validateProviderCatalog,
  writeJson,
  loadProviderCatalog,
} from "../src/provider-catalog.mjs";
import { applyCommittedProviderNames } from "../src/provider-branding.mjs";

const general = JSON.parse(fs.readFileSync("manifest.json", "utf8"));
const vf = JSON.parse(fs.readFileSync("vf/manifest.json", "utf8"));
const catalog = buildCatalogFromPublished({ generalManifest: general, vfManifest: vf });


const committedCatalog = loadProviderCatalog("provider_catalog.json");
let expectedCommittedCatalog = applyCommittedProviderNames(
  structuredClone(catalog),
  JSON.parse(fs.readFileSync("assets/providers/emojis.json", "utf8")),
);
expectedCommittedCatalog = applyCommittedProviderLogos(
  expectedCommittedCatalog,
  JSON.parse(fs.readFileSync("assets/providers/index.json", "utf8")),
);
assert.deepEqual(
  committedCatalog,
  expectedCommittedCatalog,
  "committed provider_catalog.json must exactly match the canonical catalog rebuilt from current manifests",
);

const committedById = new Map(committedCatalog.providers.map((row) => [row.canonicalId, row]));
for (const row of committedCatalog.providers) {
  const filename = String(row.scraper?.filename ?? "").trim();
  assert.ok(filename, `${row.canonicalId}: committed catalog filename is missing`);
  assert.ok(
    fs.existsSync(filename),
    `${row.canonicalId}: committed catalog references missing provider artifact ${filename}`,
  );
}
for (const scraper of general.scrapers) {
  const id = String(scraper.id ?? "").toLowerCase();
  const catalogRow = committedById.get(id);
  assert.ok(catalogRow, `${scraper.id}: general manifest provider missing from committed catalog`);
  assert.equal(
    String(scraper.filename ?? ""),
    String(catalogRow.scraper.filename ?? ""),
    `${scraper.id}: general manifest filename diverges from committed catalog`,
  );
}
for (const scraper of vf.scrapers) {
  const id = String(scraper.id ?? "").toLowerCase();
  const catalogRow = committedById.get(id);
  assert.ok(catalogRow, `${scraper.id}: VF provider missing from committed catalog`);
  assert.equal(
    String(scraper.filename ?? "").replace(/^\.\.\//, ""),
    String(catalogRow.scraper.filename ?? ""),
    `${scraper.id}: VF filename does not point to the same committed provider artifact`,
  );
}

assert.equal(
  catalog.providers.length,
  new Set([...general.scrapers, ...vf.scrapers].map((row) => String(row.id).toLowerCase())).size,
  "catalog must preserve the full union of Global and France providers",
);
assert.equal(catalog.manifestOrder.vf.length, vf.scrapers.length, "catalog must preserve every VF provider");
// France-only providers must never be silently duplicated into the Global
// installation URL by catalog construction or round-trip rendering.
const exclusive = structuredClone(vf.scrapers[0]);
exclusive.id = "france-exclusive-synthetic";
exclusive.name = "France Exclusive (synthetic)";
exclusive.filename = "../providers/france-exclusive-synthetic--v3--fixture.js";
exclusive.contentLanguage = ["fr"];
exclusive.enabled = false;
const extendedVf = { ...structuredClone(vf), scrapers: [...vf.scrapers, exclusive] };
const unionCatalog = buildCatalogFromPublished({ generalManifest: general, vfManifest: extendedVf });
const vfOnlyRow = unionCatalog.providers.find((row) => row.canonicalId === "france-exclusive-synthetic");
assert.ok(vfOnlyRow, "France-only entry must exist as an independent catalog object");
assert.deepEqual(vfOnlyRow.projections, { general: false, vf: true });
assert.equal(unionCatalog.manifestOrder.general.includes("france-exclusive-synthetic"), false);
assert.equal(unionCatalog.manifestOrder.vf.at(-1), "france-exclusive-synthetic");
const unionRendered = manifestsFromCatalog(unionCatalog);
assert.deepEqual(unionRendered.general, general, "Global projection must be unchanged by VF-only entry");
assert.deepEqual(unionRendered.vf, extendedVf, "VF-only projection must survive byte-semantic catalog round trip");
const missingProjection = structuredClone(unionCatalog);
missingProjection.providers.find((row) => row.canonicalId === "france-exclusive-synthetic").projections = {general:false,vf:false};
assert.throws(() => validateProviderCatalog(missingProjection), /must belong to Global or France/);
// A shared ID with conflicting metadata must still be rejected, not split.
const divergent = structuredClone(vf);
const sharedScraper = structuredClone(general.scrapers[0]);
sharedScraper.filename = `../${String(sharedScraper.filename || "").replace(/^\.\.\//, "")}`;
sharedScraper.description = "unrelated-content";
divergent.scrapers.push(sharedScraper);
assert.throws(
  () => buildCatalogFromPublished({ generalManifest: general, vfManifest: divergent }),
  /metadata diverges from general manifest/,
);

assert.equal(catalog.policy.repairBeforeTriage, true);
assert.equal(catalog.policy.retainLastKnownGoodOnInconclusive, true);
assert.equal(catalog.policy.quickRefreshMayRepairAndPublish, false);

const rendered = manifestsFromCatalog(catalog);
assert.deepEqual(rendered.general, general, "general manifest must round-trip byte-semantically through catalog");
assert.deepEqual(rendered.vf, vf, "VF manifest must round-trip byte-semantically through catalog");

for (const scraper of rendered.general.scrapers) {
  const canonical = Array.isArray(scraper.canonicalSupportedTypes) && scraper.canonicalSupportedTypes.length
    ? scraper.canonicalSupportedTypes
    : scraper.supportedTypes;
  const semantic = new Set((canonical ?? []).map((value) => String(value).toLowerCase()));
  const transport = new Set((scraper.supportedTypes ?? []).map((value) => String(value).toLowerCase()));
  if (semantic.has("anime") && !semantic.has("movie")) {
    assert.equal(
      transport.has("movie"),
      false,
      `${scraper.id}: anime capability must never invent ordinary movie transport`,
    );
  }
  if (semantic.has("anime") && !semantic.has("tv")) {
    assert.equal(
      transport.has("tv"),
      true,
      `${scraper.id}: episodic anime must retain the TV/series transport alias`,
    );
  }
}

const brandingIndex = JSON.parse(fs.readFileSync("assets/providers/emojis.json", "utf8"));
const brandingCatalog = applyCommittedProviderNames(structuredClone(catalog), brandingIndex);
const expectedNameRows = catalog.providers.length;
assert.equal(brandingCatalog.policy.committedProviderNames, true);
assert.equal(
  brandingCatalog.policy.committedProviderNameCount,
  expectedNameRows,
  "catalog must bind every currently published provider display name",
);
assert.ok(
  Object.keys(brandingIndex.providers ?? {}).length >= catalog.providers.length,
  "branding registry may retain historical providers but must cover the current catalog",
);
const brandingRendered = manifestsFromCatalog(brandingCatalog);
for (const scraper of brandingRendered.general.scrapers) {
  const branding = brandingIndex.providers?.[String(scraper.id).toLowerCase()];
  assert.ok(branding, `${scraper.id}: branding row missing`);
  assert.equal(scraper.name, `${branding.emoji} ${branding.name}`, `${scraper.id}: general display branding mismatch`);
}
for (const scraper of brandingRendered.vf.scrapers) {
  const branding = brandingIndex.providers?.[String(scraper.id).toLowerCase()];
  assert.ok(branding, `${scraper.id}: VF branding row missing`);
  assert.equal(scraper.name, `${branding.emoji} ${branding.name}`, `${scraper.id}: VF display branding mismatch`);
}
const incompleteBranding = structuredClone(brandingIndex);
delete incompleteBranding.providers[String(catalog.providers[0].canonicalId)];
assert.throws(
  () => applyCommittedProviderNames(structuredClone(catalog), incompleteBranding),
  /coverage mismatch/i,
  "catalog must reject incomplete current provider branding coverage",
);
const forwardBranding = structuredClone(brandingIndex);
forwardBranding.providers["historical-or-future-provider"] = { name: "Historical Or Future Provider", emoji: "🇫" };
assert.doesNotThrow(
  () => applyCommittedProviderNames(structuredClone(catalog), forwardBranding),
  "branding registry must tolerate rows outside the current catalog",
);

const logoIndex = JSON.parse(fs.readFileSync("assets/providers/index.json", "utf8"));
const logoCatalog = applyCommittedProviderLogos(structuredClone(catalog), logoIndex);
const currentCatalogIds = new Set(catalog.providers.map((row) => row.canonicalId));
const expectedLogoRows = Object.entries(logoIndex.providers ?? {}).filter(
  ([id, row]) => currentCatalogIds.has(String(id).toLowerCase()) && typeof row?.urls?.["96x96"] === "string" && row.urls["96x96"].length > 0,
);
assert.equal(logoCatalog.policy.committedProviderLogos, true);
assert.equal(
  logoCatalog.policy.committedProviderLogoCount,
  expectedLogoRows.length,
  "catalog must bind every current provider with a committed 96x96 logo",
);
const logoRendered = manifestsFromCatalog(logoCatalog);
const indexedIds = new Set(Object.keys(logoIndex.providers ?? {}).map((value) => value.toLowerCase()));
for (const scraper of logoRendered.general.scrapers) {
  if (!indexedIds.has(String(scraper.id).toLowerCase())) continue;
  assert.match(
    String(scraper.logo ?? ""),
    /^https:\/\/raw\.githubusercontent\.com\/niakw\/NiakVIO\/main\/assets\/providers\/96x96\//,
    `${scraper.id}: general manifest must use committed NiakVIO logo`,
  );
}
for (const scraper of logoRendered.vf.scrapers) {
  if (!indexedIds.has(String(scraper.id).toLowerCase())) continue;
  assert.match(
    String(scraper.logo ?? ""),
    /^https:\/\/raw\.githubusercontent\.com\/niakw\/NiakVIO\/main\/assets\/providers\/96x96\//,
    `${scraper.id}: VF manifest must use committed NiakVIO logo`,
  );
}
const incompleteLogoIndex = structuredClone(logoIndex);
delete incompleteLogoIndex.providers[String(catalog.providers[0].canonicalId)];
assert.throws(
  () => applyCommittedProviderLogos(structuredClone(catalog), incompleteLogoIndex),
  /coverage mismatch/i,
  "catalog must reject incomplete current provider logo coverage",
);
const historicalLogoIndex = structuredClone(logoIndex);
historicalLogoIndex.providers["historical-provider"] = {
  urls: { "96x96": "https://raw.githubusercontent.com/niakw/NiakVIO/main/assets/providers/96x96/historical-provider.webp" },
};
assert.doesNotThrow(
  () => applyCommittedProviderLogos(structuredClone(catalog), historicalLogoIndex),
  "logo registry must tolerate historical rows outside the current catalog",
);
const unsafeLogoIndex = structuredClone(logoIndex);
unsafeLogoIndex.futurePolicy = "network-regeneration";
assert.throws(
  () => applyCommittedProviderLogos(structuredClone(catalog), unsafeLogoIndex),
  /committed-assets-only/i,
  "catalog must reject a logo index that permits recurring network regeneration",
);

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "niakvio-catalog-"));
const file = path.join(dir, "provider_catalog.json");
writeJson(file, catalog);
assert.deepEqual(loadProviderCatalog(file), catalog, "written catalog must reload unchanged");

const duplicate = structuredClone(catalog);
duplicate.providers.push(structuredClone(duplicate.providers[0]));
assert.throws(() => validateProviderCatalog(duplicate), /duplicate provider/i);

const unsafe = structuredClone(catalog);
unsafe.policy.repairBeforeTriage = false;
assert.throws(() => validateProviderCatalog(unsafe), /repair-before-triage/i);

const foreignMetadata = structuredClone(catalog);
foreignMetadata.providers[0].scraper.foreignUpstreamField = "must-not-leak";
assert.throws(
  () => validateProviderCatalog(foreignMetadata),
  /non-NiakVIO manifest fields/i,
  "catalog must reject provider properties that were not deliberately adopted by NiakVIO",
);

console.log(
  `provider catalog tests passed: general=${general.scrapers.length} vf=${vf.scrapers.length} committed_names=${expectedNameRows} committed_logos=${expectedLogoRows.length}`,
);
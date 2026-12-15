import test from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, "..");
const require = createRequire(import.meta.url);

const ClockEngine = require(path.join(ROOT, "assets", "js", "clock-engine.js"));
const dbRaw = fs.readFileSync(path.join(ROOT, "data", "locations_db.json"), "utf8");
const db = JSON.parse(dbRaw);

test("node --check passes on all JS bundles", () => {
  const jsFiles = [
    path.join(ROOT, "assets", "js", "locations-data.js"),
    path.join(ROOT, "assets", "js", "clock-engine.js"),
    path.join(ROOT, "assets", "js", "clock-ui.js"),
  ];
  for (const file of jsFiles) {
    execFileSync(process.execPath, ["--check", file], { stdio: "pipe" });
  }
});

test("zero em-dashes or double hyphens in generated data and JS", () => {
  const files = [
    path.join(ROOT, "data", "locations_db.json"),
    path.join(ROOT, "assets", "js", "locations-data.js"),
    path.join(ROOT, "assets", "js", "clock-engine.js"),
    path.join(ROOT, "assets", "js", "clock-ui.js"),
  ];
  for (const file of files) {
    const content = fs.readFileSync(file, "utf8");
    assert.equal(content.includes("\u2014"), false, `Em-dash found in ${file}`);
    // Allow decrement operator i-- only in JS code if any, check string literals / JSON
    if (file.endsWith(".json") || file.endsWith("locations-data.js")) {
      assert.equal(content.includes("--"), false, `Double hyphen found in ${file}`);
    }
  }
});

test("locations_db.json schema, uniqueness, related_urls, and Node Intl resolution", () => {
  assert.ok(Array.isArray(db.locations));
  assert.ok(db.locations.length >= 220, `Expected >=220 locations, got ${db.locations.length}`);

  const urlSet = new Set();
  for (const loc of db.locations) {
    assert.equal(urlSet.has(loc.url), false, `Duplicate URL: ${loc.url}`);
    urlSet.add(loc.url);

    // Primary IANA resolves in Node Intl
    const fmt = new Intl.DateTimeFormat("en-US", { timeZone: loc.iana });
    assert.ok(fmt.resolvedOptions().timeZone, `Unresolved IANA ${loc.iana} on ${loc.url}`);

    // All sub-zones resolve in Node Intl
    assert.ok(Array.isArray(loc.zones) && loc.zones.length >= 1);
    for (const zn of loc.zones) {
      const zFmt = new Intl.DateTimeFormat("en-US", { timeZone: zn.iana });
      assert.ok(zFmt.resolvedOptions().timeZone, `Unresolved sub-zone ${zn.iana} on ${loc.url}`);
    }
  }

  for (const loc of db.locations) {
    assert.ok(loc.related_urls.length >= 5 && loc.related_urls.length <= 7);
    for (const ru of loc.related_urls) {
      assert.ok(urlSet.has(ru), `Broken related_url ${ru} on ${loc.url}`);
      assert.notEqual(ru, loc.url, `Self-referencing related_url on ${loc.url}`);
    }
  }
});

test("locations-data.js loads cleanly into window.CLOCK_LOCATIONS", () => {
  const code = fs.readFileSync(path.join(ROOT, "assets", "js", "locations-data.js"), "utf8");
  const sandbox = { window: {} };
  vm.runInNewContext(code, sandbox);
  assert.ok(Array.isArray(sandbox.window.CLOCK_LOCATIONS));
  assert.equal(sandbox.window.CLOCK_LOCATIONS.length, db.locations.length);
});

test("getZonedParts handles London summer vs winter, India UTC+05:30, Nepal UTC+05:45", () => {
  const summer = new Date("2026-07-15T12:00:00Z");
  const winter = new Date("2026-01-15T12:00:00Z");

  const lonSummer = ClockEngine.getZonedParts(summer, "Europe/London");
  assert.equal(lonSummer.offsetMinutes, 60);
  assert.equal(lonSummer.utcOffsetStr, "UTC+01:00");
  assert.equal(lonSummer.hour, 13);

  const lonWinter = ClockEngine.getZonedParts(winter, "Europe/London");
  assert.equal(lonWinter.offsetMinutes, 0);
  assert.equal(lonWinter.utcOffsetStr, "UTC+00:00");
  assert.equal(lonWinter.hour, 12);

  const india = ClockEngine.getZonedParts(summer, "Asia/Kolkata");
  assert.equal(india.offsetMinutes, 330);
  assert.equal(india.utcOffsetStr, "UTC+05:30");

  const nepal = ClockEngine.getZonedParts(winter, "Asia/Kathmandu");
  assert.equal(nepal.offsetMinutes, 345);
  assert.equal(nepal.utcOffsetStr, "UTC+05:45");

  const nySummer = ClockEngine.getZonedParts(summer, "America/New_York");
  assert.equal(nySummer.offsetMinutes, -240);
  assert.equal(nySummer.utcOffsetStr, "UTC-04:00");
  assert.equal(nySummer.hour, 8);
});

test("findNextDstTransition detects London transitions and fixed Phoenix/India", () => {
  const lonSpring = ClockEngine.findNextDstTransition("Europe/London", new Date("2026-01-15T00:00:00Z"));
  assert.equal(lonSpring.hasTransition, true);
  assert.equal(lonSpring.direction, "Spring Forward");
  assert.equal(lonSpring.deltaMinutes, 60);
  assert.ok(lonSpring.dateIso.startsWith("2026-03-29"));

  const lonFall = ClockEngine.findNextDstTransition("Europe/London", new Date("2026-07-15T00:00:00Z"));
  assert.equal(lonFall.hasTransition, true);
  assert.equal(lonFall.direction, "Fall Back");
  assert.equal(lonFall.deltaMinutes, -60);
  assert.ok(lonFall.dateIso.startsWith("2026-10-25"));

  const phx = ClockEngine.findNextDstTransition("America/Phoenix", new Date("2026-01-15T00:00:00Z"));
  assert.equal(phx.hasTransition, false);

  const ist = ClockEngine.findNextDstTransition("Asia/Kolkata", new Date("2026-01-15T00:00:00Z"));
  assert.equal(ist.hasTransition, false);
});

test("computeSolarInfo matches NOAA solar calculations across equator, London solstice, Tokyo, and Arctic", () => {
  const eq = ClockEngine.computeSolarInfo(0, 0, new Date("2026-03-20T12:00:00Z"), "UTC", true);
  assert.equal(eq.isDaylight, true);
  assert.ok(eq.sunAltitudeDeg > 85);
  assert.ok(eq.dayLengthMinutes >= 720 && eq.dayLengthMinutes <= 732);

  const lonSolstice = ClockEngine.computeSolarInfo(
    51.5074,
    -0.1278,
    new Date("2026-06-21T12:00:00Z"),
    "Europe/London",
    true
  );
  assert.equal(lonSolstice.isDaylight, true);
  assert.ok(lonSolstice.dayLengthMinutes > 990); // > 16h30m
  assert.ok(lonSolstice.sunrise.startsWith("04:4"));
  assert.ok(lonSolstice.sunset.startsWith("21:2"));

  // Tokyo solar noon (~03:00 UTC = 12:00 JST)
  const tokyoNoon = ClockEngine.computeSolarInfo(
    35.6762,
    139.6503,
    new Date("2026-06-21T03:00:00Z"),
    "Asia/Tokyo",
    true
  );
  assert.equal(tokyoNoon.isDaylight, true);
  assert.ok(tokyoNoon.sunAltitudeDeg > 70);

  // Arctic Midnight Sun & Polar Night edge cases
  const arcticSummer = ClockEngine.computeSolarInfo(
    78.2232,
    15.6267,
    new Date("2026-06-21T12:00:00Z"),
    "Arctic/Longyearbyen",
    true
  );
  assert.equal(arcticSummer.polarState, "Midnight Sun");
  assert.equal(arcticSummer.dayLength, "24h 00m");

  const arcticWinter = ClockEngine.computeSolarInfo(
    78.2232,
    15.6267,
    new Date("2026-12-21T12:00:00Z"),
    "Arctic/Longyearbyen",
    true
  );
  assert.equal(arcticWinter.polarState, "Polar Night");
  assert.equal(arcticWinter.dayLength, "0h 00m");
});

test("computeTerminatorPolygon produces valid SVG polygon points", () => {
  const term = ClockEngine.computeTerminatorPolygon(new Date("2026-12-15T12:00:00Z"));
  assert.ok(term.sunX >= 0 && term.sunX <= 1000);
  assert.ok(term.sunY >= 0 && term.sunY <= 500);
  const pts = term.points.trim().split(/\s+/);
  assert.equal(pts.length, 183);
  for (const pair of pts) {
    const [xStr, yStr] = pair.split(",");
    const x = Number(xStr);
    const y = Number(yStr);
    assert.ok(Number.isFinite(x) && x >= 0 && x <= 1000);
    assert.ok(Number.isFinite(y) && y >= 0 && y <= 500);
  }
});

test("formatDiffFromLocal and getBusinessStatus evaluate accurately", () => {
  assert.equal(ClockEngine.formatDiffFromLocal(330, 0), "+5h 30m ahead");
  assert.equal(ClockEngine.formatDiffFromLocal(-240, 0), "-4h behind");
  assert.equal(ClockEngine.formatDiffFromLocal(60, 60), "Same as local time");

  // Sunday 2026-12-13 10:00 UTC => Riyadh 13:00 AST (Sun-Thu open) vs London 10:00 GMT (Mon-Fri weekend)
  const sunMorning = new Date("2026-12-13T10:00:00Z");
  const riyadhBiz = ClockEngine.getBusinessStatus(sunMorning, "Asia/Riyadh", "Sun-Thu (08:30-17:00)");
  assert.equal(riyadhBiz.isOpen, true);
  assert.equal(riyadhBiz.label, "Business Hours");

  const londonBiz = ClockEngine.getBusinessStatus(sunMorning, "Europe/London", "Mon-Fri (09:00-17:30)");
  assert.equal(londonBiz.isOpen, false);
  assert.equal(londonBiz.label, "Weekend");
});

test("searchLocations ranks NYC, LHR, Dubai, and DEL accurately", () => {
  const compact = JSON.parse(
    fs.readFileSync(path.join(ROOT, "assets", "js", "locations-data.js"), "utf8")
      .replace(/^[\s\S]*?window\.CLOCK_LOCATIONS\s*=\s*/, "")
      .replace(/;\s*$/, "")
  );

  const nyc = ClockEngine.searchLocations("NYC", compact, 5);
  assert.equal(nyc[0].u, "/time/new-york/");

  const lhr = ClockEngine.searchLocations("LHR", compact, 5);
  assert.equal(lhr[0].u, "/time/london/");

  const dxb = ClockEngine.searchLocations("Dubai", compact, 5);
  assert.equal(dxb[0].u, "/time/dubai/");

  const del = ClockEngine.searchLocations("DEL", compact, 5);
  assert.equal(del[0].u, "/time/delhi/");
});

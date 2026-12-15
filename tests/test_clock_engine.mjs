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
    assert.equal(content.includes("--"), false, `Double hyphen found in ${file}`);
  }
});

test("locations_db.json V2 schema, 300+ count, tiers, archetypes, disambig, market, and Node Intl resolution", () => {
  assert.ok(Array.isArray(db.locations));
  assert.ok(db.locations.length >= 300, `Expected >=300 locations, got ${db.locations.length}`);

  const validArchetypes = new Set(["multi_zone_country", "single_zone_country", "global_hub_city", "state_or_region"]);
  const urlSet = new Set();
  for (const loc of db.locations) {
    assert.equal(urlSet.has(loc.url), false, `Duplicate URL: ${loc.url}`);
    urlSet.add(loc.url);

    assert.ok(loc.tier === "tier1" || loc.tier === "tier2", `Invalid tier on ${loc.url}`);
    assert.ok(validArchetypes.has(loc.archetype), `Invalid archetype ${loc.archetype} on ${loc.url}`);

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
    if (loc.disambig) {
      assert.ok(urlSet.has(loc.disambig.url), `Broken disambig URL ${loc.disambig.url} on ${loc.url}`);
      assert.ok(loc.disambig.label.length > 5);
    }
    if (loc.market) {
      assert.ok(loc.market.exchange && loc.market.hours && loc.market.days);
    }
  }

  for (const requiredUrl of [
    "/time/iran/",
    "/time/afghanistan/",
    "/time/belarus/",
    "/time/el-salvador/",
    "/time/bermuda/",
    "/time/cameroon/",
    "/time/laos/",
    "/time/moldova/",
    "/time/trinidad-and-tobago/",
    "/time/united-states/alabama/",
    "/time/united-states/georgia/",
    "/time/united-states/north-carolina/",
    "/time/united-states/tennessee/",
    "/time/united-states/michigan/",
    "/time/united-kingdom/scotland/",
    "/time/puerto-vallarta/",
    "/time/guadalajara/",
    "/time/edinburgh/",
  ]) {
    assert.ok(urlSet.has(requiredUrl), `Missing V2 required URL: ${requiredUrl}`);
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

test("searchLocations ranks NYC, LHR, Dubai, DEL, Iran, Alabama, Scotland, Puerto Vallarta", () => {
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

  const iran = ClockEngine.searchLocations("Iran", compact, 5);
  assert.equal(iran[0].u, "/time/iran/");

  const al = ClockEngine.searchLocations("Alabama", compact, 5);
  assert.equal(al[0].u, "/time/united-states/alabama/");

  const scot = ClockEngine.searchLocations("Scotland", compact, 5);
  assert.equal(scot[0].u, "/time/united-kingdom/scotland/");

  const pvr = ClockEngine.searchLocations("Puerto Vallarta", compact, 5);
  assert.equal(pvr[0].u, "/time/puerto-vallarta/");
});

test("V2 computeSolarInfo returns azimuths, dayLengthDeltaSec, civilDusk, duskCountdown, isoWeek, solarNoonDiffMin", () => {
  const lonDec = ClockEngine.computeSolarInfo(
    51.5074,
    -0.1278,
    new Date("2026-12-15T14:00:00Z"),
    "Europe/London",
    true
  );
  assert.match(lonDec.sunriseAzimuth, /^\d+ deg (E|SE|NE|S|N)$/);
  assert.match(lonDec.sunsetAzimuth, /^\d+ deg (W|SW|NW|S|N)$/);
  assert.equal(typeof lonDec.dayLengthDeltaSec, "number");
  assert.ok(lonDec.dayLengthDeltaSec < 0);
  assert.ok(lonDec.dayLengthDeltaLabel.endsWith("shorter"));
  assert.equal(lonDec.isoWeek, 51);
  assert.ok(lonDec.duskCountdown.startsWith("Gets dark in ") || lonDec.duskCountdown === "Dark now");
  assert.ok(lonDec.solarNoonDiffMin.includes("solar time"));

  const lonSpring = ClockEngine.computeSolarInfo(
    51.5074,
    -0.1278,
    new Date("2026-03-20T22:00:00Z"),
    "Europe/London",
    true
  );
  assert.ok(lonSpring.dayLengthDeltaSec > 200);
  assert.ok(lonSpring.dayLengthDeltaLabel.endsWith("longer"));
  assert.equal(lonSpring.duskCountdown, "Dark now");
});

test("V2 computeLunarInfo calculates moon age, phase name, and illumination percentage", () => {
  const newMoon = ClockEngine.computeLunarInfo(new Date("2026-12-09T01:00:00Z"));
  assert.ok(newMoon.illuminationPct >= 0 && newMoon.illuminationPct <= 10);
  assert.equal(newMoon.phaseName, "New Moon");

  const fullMoon = ClockEngine.computeLunarInfo(new Date("2026-12-24T01:00:00Z"));
  assert.ok(fullMoon.illuminationPct >= 90 && fullMoon.illuminationPct <= 100);
  assert.equal(fullMoon.phaseName, "Full Moon");
});

test("V2 computeCallingOverlap computes shared business windows across India, UK, NY, Tokyo, Riyadh", () => {
  const winter = new Date("2026-01-15T12:00:00Z");
  const indUk = ClockEngine.computeCallingOverlap(
    "Asia/Kolkata",
    "Europe/London",
    "Mon-Fri (09:00-17:30)",
    "Mon-Fri (09:00-17:30)",
    winter
  );
  assert.equal(indUk.hasOverlap, true);
  assert.equal(indUk.overlapMinutes, 180);
  assert.ok(indUk.summary.includes("14:30-17:30"));
  assert.ok(indUk.summary.includes("09:00-12:00"));

  const nyTyo = ClockEngine.computeCallingOverlap(
    "America/New_York",
    "Asia/Tokyo",
    "Mon-Fri (09:00-17:30)",
    "Mon-Fri (09:00-18:00)",
    winter
  );
  assert.equal(nyTyo.hasOverlap, false);
  assert.equal(nyTyo.summary, "No same-shift 9-to-5 overlap");

  const riyLon = ClockEngine.computeCallingOverlap(
    "Asia/Riyadh",
    "Europe/London",
    "Sun-Thu (08:30-17:00)",
    "Mon-Fri (09:00-17:30)",
    winter
  );
  assert.equal(riyLon.hasOverlap, true);
  assert.equal(riyLon.sharedWorkdays, 4);
  assert.equal(riyLon.overlapMinutes, 300);
});

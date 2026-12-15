/*!
 * WhatTimeIsItIn - Interactive World Clock UI Controller
 * Pure Vanilla JS (zero runtime dependencies, zero network calls).
 */
(function () {
  "use strict";

  var THEME_KEY = "wti_theme_v1";
  var FMT_KEY = "wti_fmt_v1";
  var SEC_KEY = "wti_sec_v1";
  var PIN_KEY = "wti_pinned_v1";
  var DEFAULT_PINS = [
    "/time/new-york/",
    "/time/london/",
    "/time/dubai/",
    "/time/delhi/",
    "/time/tokyo/",
    "/time/sydney/",
  ];

  var engine = window.ClockEngine;
  if (!engine) return;

  var locations = Array.isArray(window.CLOCK_LOCATIONS) ? window.CLOCK_LOCATIONS : [];
  var locByUrl = {};
  for (var i = 0; i < locations.length; i++) {
    locByUrl[locations[i].u] = locations[i];
  }

  var state = {
    theme: "day",
    use24h: true,
    showSeconds: true,
    previewOffsetMin: 0,
    pinnedUrls: [],
    activeSearchIdx: -1,
    activeContinent: "all",
    dirQuery: "",
    dstCache: {},
    lastTerminatorKey: "",
    fullscreenOpen: false,
    quickCompareUrl: "",
    cmpUrlA: "",
    cmpUrlB: "",
    lastCmpMatrixKey: "",
    activePinUrl: "",
  };

  var SLUG_ALIASES = {
    usa: "/time/united-states/",
    us: "/time/united-states/",
    uk: "/time/united-kingdom/",
    gb: "/time/united-kingdom/",
    uae: "/time/uae/",
    est: "/time/new-york/",
    edt: "/time/new-york/",
    cst: "/time/chicago/",
    cdt: "/time/chicago/",
    mst: "/time/denver/",
    mdt: "/time/denver/",
    pst: "/time/los-angeles/",
    pdt: "/time/los-angeles/",
    ist: "/time/india/",
    gmt: "/time/london/",
    bst: "/time/london/",
  };

  function resolveLocation(token) {
    if (!token) return null;
    var raw = String(token).trim();
    if (!raw) return null;
    if (locByUrl[raw]) return locByUrl[raw];
    var lower = raw.toLowerCase();
    if (SLUG_ALIASES[lower] && locByUrl[SLUG_ALIASES[lower]]) {
      return locByUrl[SLUG_ALIASES[lower]];
    }
    var direct = "/time/" + lower.replace(/^\/+|\/+$/g, "") + "/";
    if (locByUrl[direct]) return locByUrl[direct];
    var suffix = "/" + lower.replace(/^\/+|\/+$/g, "") + "/";
    for (var idx = 0; idx < locations.length; idx++) {
      if (locations[idx].u.slice(-suffix.length) === suffix) {
        return locations[idx];
      }
    }
    var found = engine.searchLocations(raw, locations, 1);
    return found.length > 0 ? found[0] : null;
  }

  function safeGetStorage(key) {
    try {
      return window.localStorage.getItem(key);
    } catch (e) {
      return null;
    }
  }

  function safeSetStorage(key, val) {
    try {
      window.localStorage.setItem(key, val);
    } catch (e) {
      // Ignore storage errors in private browsing
    }
  }

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getNowDate() {
    return new Date(Date.now() + state.previewOffsetMin * 60000);
  }

  function getVisitorIana() {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    } catch (e) {
      return "UTC";
    }
  }

  function loadPreferences() {
    var savedTheme = safeGetStorage(THEME_KEY);
    state.theme = savedTheme === "night" ? "night" : "day";

    var savedFmt = safeGetStorage(FMT_KEY);
    if (savedFmt === "12" || savedFmt === "24") {
      state.use24h = savedFmt === "24";
    } else {
      var btn12 = document.querySelector('#format-toggle [data-format="12"]');
      state.use24h = !(btn12 && btn12.getAttribute("aria-pressed") === "true");
    }

    var savedSec = safeGetStorage(SEC_KEY);
    if (savedSec === "0" || savedSec === "1") {
      state.showSeconds = savedSec === "1";
    } else {
      var secBtn = document.getElementById("toggle-seconds");
      state.showSeconds = !(secBtn && secBtn.getAttribute("aria-pressed") === "false");
    }

    var rawPins = safeGetStorage(PIN_KEY);
    var parsed = null;
    if (rawPins) {
      try {
        parsed = JSON.parse(rawPins);
      } catch (e) {
        parsed = null;
      }
    }
    if (Array.isArray(parsed)) {
      var valid = [];
      for (var j = 0; j < parsed.length; j++) {
        if (locByUrl[parsed[j]] && valid.indexOf(parsed[j]) === -1) {
          valid.push(parsed[j]);
        }
      }
      state.pinnedUrls = valid.length > 0 ? valid : DEFAULT_PINS.slice();
    } else {
      state.pinnedUrls = DEFAULT_PINS.slice();
    }
  }

  function savePins() {
    safeSetStorage(PIN_KEY, JSON.stringify(state.pinnedUrls));
  }

  function applyTheme(theme) {
    state.theme = theme === "night" ? "night" : "day";
    document.documentElement.setAttribute("data-theme", state.theme);
    safeSetStorage(THEME_KEY, state.theme);

    var toggleBtn = document.getElementById("theme-toggle");
    var sunIcon = document.getElementById("icon-sun");
    var moonIcon = document.getElementById("icon-moon");
    if (toggleBtn) {
      toggleBtn.setAttribute("aria-pressed", state.theme === "night" ? "true" : "false");
      toggleBtn.setAttribute(
        "aria-label",
        state.theme === "night" ? "Switch to Day theme" : "Switch to Night theme"
      );
    }
    if (sunIcon && moonIcon) {
      if (state.theme === "night") {
        sunIcon.removeAttribute("hidden");
        moonIcon.setAttribute("hidden", "");
      } else {
        moonIcon.removeAttribute("hidden");
        sunIcon.setAttribute("hidden", "");
      }
    }
  }

  function syncSettingsUI() {
    var fmtBtns = document.querySelectorAll("#format-toggle [data-format]");
    for (var i = 0; i < fmtBtns.length; i++) {
      var is24Btn = fmtBtns[i].getAttribute("data-format") === "24";
      var active = is24Btn === state.use24h;
      fmtBtns[i].setAttribute("aria-pressed", active ? "true" : "false");
      fmtBtns[i].classList.toggle("is-active", active);
    }
    var secBtn = document.getElementById("toggle-seconds");
    if (secBtn) {
      secBtn.setAttribute("aria-pressed", state.showSeconds ? "true" : "false");
      secBtn.classList.toggle("is-active", state.showSeconds);
      secBtn.textContent = state.showSeconds ? "Seconds: On" : "Seconds: Off";
    }
  }

  function updateScrubberReadout() {
    var readout = document.getElementById("scrubber-readout");
    var resetBtn = document.getElementById("scrubber-reset");
    var m = state.previewOffsetMin;
    if (readout) {
      if (m === 0) {
        readout.textContent = "Live (Now)";
      } else {
        var sign = m > 0 ? "+" : "-";
        var abs = Math.abs(m);
        var h = Math.floor(abs / 60);
        var rem = abs % 60;
        var span = h + "h " + (rem < 10 ? "0" + rem : rem) + "m";
        readout.textContent = "Preview " + sign + span;
      }
    }
    if (resetBtn) {
      resetBtn.disabled = m === 0;
    }
  }

  function getCachedDst(iana, refDate) {
    var key = iana + "|" + refDate.toISOString().slice(0, 10);
    if (!state.dstCache[key]) {
      state.dstCache[key] = engine.findNextDstTransition(iana, refDate);
    }
    return state.dstCache[key];
  }

  function renderVisitorAndUtc(now, visitorParts) {
    var vTime = document.getElementById("visitor-clock-time");
    var vComp = document.getElementById("visitor-clock-companion");
    var vDate = document.getElementById("visitor-clock-date");
    var vTz = document.getElementById("visitor-clock-tz");
    var uTime = document.getElementById("utc-clock-time");
    var uComp = document.getElementById("utc-clock-companion");
    var uDate = document.getElementById("utc-clock-date");
    var syncPill = document.getElementById("sync-precision-pill");

    if (vTime) vTime.textContent = engine.formatClockTime(visitorParts, state.use24h, state.showSeconds);
    if (vComp) {
      var vWeek = engine.getIsoWeek(visitorParts.year, visitorParts.month, visitorParts.day);
      vComp.textContent =
        engine.formatClockTime(visitorParts, !state.use24h, state.showSeconds) + " \u00b7 Week " + vWeek;
    }
    if (vDate) vDate.textContent = visitorParts.dateLabel;
    if (vTz) vTz.textContent = getVisitorIana() + " (" + visitorParts.utcOffsetStr + ")";

    if (uTime || uDate || uComp) {
      var utcParts = engine.getZonedParts(now, "UTC");
      if (uTime) uTime.textContent = engine.formatClockTime(utcParts, state.use24h, state.showSeconds);
      if (uComp) {
        var uWeek = engine.getIsoWeek(utcParts.year, utcParts.month, utcParts.day);
        uComp.textContent =
          engine.formatClockTime(utcParts, !state.use24h, state.showSeconds) + " \u00b7 Week " + uWeek;
      }
      if (uDate) uDate.textContent = utcParts.dateLabel;
    }

    if (syncPill) {
      syncPill.textContent =
        state.previewOffsetMin === 0
          ? "Synced \u00b7 +/-0.1s client drift"
          : "Preview mode \u00b7 Scrubber active";
    }
  }

  function renderLocationHero(now, visitorParts) {
    var wb = document.getElementById("clock-workbench");
    if (!wb || wb.getAttribute("data-page-kind") !== "location") return;

    var iana = wb.getAttribute("data-iana");
    if (!iana) return;

    var parts = engine.getZonedParts(now, iana);
    var lat = parseFloat(wb.getAttribute("data-lat"));
    var lon = parseFloat(wb.getAttribute("data-lon"));
    var workweek = wb.getAttribute("data-workweek") || "Mon-Fri (09:00-17:30)";

    var elTime = document.getElementById("hero-clock-time");
    var elComp = document.getElementById("hero-clock-companion");
    var elDate = document.getElementById("hero-clock-date");
    var elTz = document.getElementById("hero-clock-tz");
    var elOffset = document.getElementById("hero-clock-offset");
    var elDelta = document.getElementById("hero-clock-delta");
    var elMoon = document.getElementById("solar-moon");

    if (elTime) elTime.textContent = engine.formatClockTime(parts, state.use24h, state.showSeconds);
    if (elDate) elDate.textContent = parts.dateLabel;
    if (elTz) elTz.textContent = iana + " (" + parts.abbr + ")";
    if (elOffset) elOffset.textContent = parts.utcOffsetStr;
    if (elDelta) elDelta.textContent = engine.formatDiffFromLocal(parts.offsetMinutes, visitorParts.offsetMinutes);

    var lunar = engine.computeLunarInfo(now);
    if (elMoon) elMoon.textContent = lunar.label;

    var solar = null;
    if (!isNaN(lat) && !isNaN(lon)) {
      solar = engine.computeSolarInfo(lat, lon, now, iana, state.use24h);
      var dayBadge = document.getElementById("hero-day-badge");
      if (dayBadge) {
        dayBadge.textContent = solar.isDaylight ? "Daylight" : "Nighttime";
        dayBadge.classList.toggle("badge-day", solar.isDaylight);
        dayBadge.classList.toggle("badge-night", !solar.isDaylight);
      }

      var sRise = document.getElementById("solar-sunrise");
      var sSet = document.getElementById("solar-sunset");
      var sNoon = document.getElementById("solar-noon");
      var sLen = document.getElementById("solar-daylen");
      var sAlt = document.getElementById("solar-altitude");
      var sDusk = document.getElementById("solar-dusk");
      var sDelta = document.getElementById("solar-delta");
      var sAz = document.getElementById("solar-azimuth");
      if (sRise) sRise.textContent = solar.sunrise;
      if (sSet) sSet.textContent = solar.sunset;
      if (sNoon) sNoon.textContent = solar.solarNoon;
      if (sLen) sLen.textContent = solar.dayLength;
      if (sAlt) sAlt.textContent = solar.sunAltitudeDeg + " deg";
      if (sDusk) sDusk.textContent = solar.civilDusk + " (" + solar.duskCountdown + ")";
      if (sDelta) sDelta.textContent = solar.dayLengthDeltaLabel;
      if (sAz) sAz.textContent = "Rise " + solar.sunriseAzimuth + " / Set " + solar.sunsetAzimuth;
    }

    if (elComp) {
      var oppTime = engine.formatClockTime(parts, !state.use24h, state.showSeconds);
      var weekNum = solar ? solar.isoWeek : engine.getIsoWeek(parts.year, parts.month, parts.day);
      var solarNote = solar ? " \u00b7 Solar " + solar.solarDiffShort : "";
      elComp.textContent = oppTime + " \u00b7 Week " + weekNum + solarNote;
    }

    var bizBadge = document.getElementById("hero-biz-badge");
    if (bizBadge) {
      var biz = engine.getBusinessStatus(now, iana, workweek);
      bizBadge.textContent = biz.label;
      bizBadge.classList.toggle("badge-day", biz.isOpen);
      bizBadge.classList.toggle("badge-solar", !biz.isOpen);
    }

    var mktBadge = document.getElementById("hero-market-badge");
    if (mktBadge) {
      var mIana = mktBadge.getAttribute("data-iana") || iana;
      var mName = mktBadge.getAttribute("data-exchange-name") || "Market";
      var mHours = mktBadge.getAttribute("data-exchange-hours") || "09:30-16:00";
      var mDays = mktBadge.getAttribute("data-exchange-days") || "Mon-Fri";
      var mStatus = engine.getBusinessStatus(now, mIana, mDays + " (" + mHours + ")");
      var shortMkt = mName.split("(")[0].trim();
      mktBadge.textContent = shortMkt + ": " + (mStatus.isOpen ? "Open" : "Closed");
      mktBadge.classList.toggle("badge-day", mStatus.isOpen);
      mktBadge.classList.toggle("badge-solar", !mStatus.isOpen);
    }

    var dstBadge = document.getElementById("hero-dst-badge");
    var dstNext = document.getElementById("hero-dst-next");
    if (dstBadge || dstNext) {
      var dst = getCachedDst(iana, now);
      if (dstBadge) {
        dstBadge.textContent = dst.hasTransition ? "DST Observed" : "No DST (Fixed)";
      }
      if (dstNext) {
        dstNext.textContent = dst.hasTransition
          ? dst.direction + " on " + dst.localDateLabel
          : "Fixed year-round (" + parts.utcOffsetStr + ")";
      }
    }

    syncPinCurrentButton();
  }

  function renderQuickCompare(now, visitorParts) {
    var panel = document.getElementById("inline-compare-panel");
    if (!panel || !state.quickCompareUrl || panel.hasAttribute("hidden")) return;

    var targetLoc = locByUrl[state.quickCompareUrl] || resolveLocation(state.quickCompareUrl);
    if (!targetLoc) return;

    var wb = document.getElementById("clock-workbench");
    var pageKind = wb ? wb.getAttribute("data-page-kind") : "";
    var baseIana = pageKind === "location" && wb.getAttribute("data-iana") ? wb.getAttribute("data-iana") : getVisitorIana();
    var baseName = pageKind === "location" && wb.getAttribute("data-location-name") ? wb.getAttribute("data-location-name") : "Local Time";
    var baseUrl = pageKind === "location" && wb.getAttribute("data-location-url") ? wb.getAttribute("data-location-url") : "";
    var baseWorkweek = (wb && wb.getAttribute("data-workweek")) || "Mon-Fri (09:00-17:30)";
    var baseParts = pageKind === "location" ? engine.getZonedParts(now, baseIana) : visitorParts;

    var targetParts = engine.getZonedParts(now, targetLoc.i);
    var overlap = engine.computeCallingOverlap(baseIana, targetLoc.i, baseWorkweek, targetLoc.ww, now);
    var diffLabel = engine.formatDiffFromLocal(targetParts.offsetMinutes, baseParts.offsetMinutes);

    var elTitle = document.getElementById("cmp-inline-title");
    var elTime = document.getElementById("cmp-inline-time");
    var elDelta = document.getElementById("cmp-inline-delta");
    var elOverlap = document.getElementById("cmp-inline-overlap");
    var elLink = document.getElementById("cmp-inline-link");

    if (elTitle) elTitle.textContent = targetLoc.n + " (" + targetParts.abbr + ", " + targetParts.utcOffsetStr + ")";
    if (elTime) {
      elTime.textContent =
        engine.formatClockTime(targetParts, state.use24h, state.showSeconds) + " \u00b7 " + targetParts.dateLabel;
    }
    if (elDelta) {
      elDelta.textContent =
        diffLabel === "Same as local time" ? "Same clock as " + baseName : diffLabel + " vs " + baseName;
    }
    if (elOverlap) elOverlap.textContent = overlap.summary;
    if (elLink) {
      var baseLoc = baseUrl ? locByUrl[baseUrl] : null;
      var aParam = baseLoc ? baseLoc.u.replace(/^\/time\/|\/$/g, "") : "united-states";
      var bParam = targetLoc.u.replace(/^\/time\/|\/$/g, "");
      elLink.setAttribute("href", "/compare/?a=" + encodeURIComponent(aParam) + "&b=" + encodeURIComponent(bParam));
    }
  }

  function populateCompareSelect(selectEl, selectedUrl) {
    if (!selectEl) return;
    if (selectEl.options.length <= 1) {
      var sorted = locations.slice().sort(function (a, b) {
        return a.n.localeCompare(b.n);
      });
      var opts = [];
      for (var i = 0; i < sorted.length; i++) {
        var it = sorted[i];
        opts.push(
          '<option value="' +
            escapeHtml(it.u) +
            '">' +
            escapeHtml(it.f) +
            " (" +
            escapeHtml(it.i) +
            ")</option>"
        );
      }
      selectEl.innerHTML = opts.join("");
    }
    if (selectedUrl) {
      for (var j = 0; j < selectEl.options.length; j++) {
        if (selectEl.options[j].value === selectedUrl) {
          selectEl.selectedIndex = j;
          return;
        }
      }
      var slug = selectedUrl.replace(/^\/time\/|\/$/g, "");
      for (var k = 0; k < selectEl.options.length; k++) {
        if (selectEl.options[k].value === slug) {
          selectEl.selectedIndex = k;
          return;
        }
      }
    }
  }

  function renderCompareWorkbench(now) {
    var wb = document.getElementById("clock-workbench");
    if (!wb || wb.getAttribute("data-page-kind") !== "compare") return;

    var locA = resolveLocation(state.cmpUrlA) || locByUrl["/time/india/"] || locations[0];
    var locB = resolveLocation(state.cmpUrlB) || locByUrl["/time/united-states/"] || locations[1];
    if (!locA || !locB) return;

    state.cmpUrlA = locA.u;
    state.cmpUrlB = locB.u;

    var partsA = engine.getZonedParts(now, locA.i);
    var partsB = engine.getZonedParts(now, locB.i);

    var elClockA = document.getElementById("cmp-clock-a");
    var elDateA = document.getElementById("cmp-date-a");
    var elOffA = document.getElementById("cmp-offset-a");
    var elClockB = document.getElementById("cmp-clock-b");
    var elDateB = document.getElementById("cmp-date-b");
    var elOffB = document.getElementById("cmp-offset-b");
    var elDiff = document.getElementById("cmp-diff-badge");
    var elOverlap = document.getElementById("cmp-overlap-text");

    var elEyeA = document.getElementById("cmp-eyebrow-a");
    var elEyeB = document.getElementById("cmp-eyebrow-b");
    function setEyebrow(el, loc) {
      if (!el) return;
      el.textContent = "";
      var a = document.createElement("a");
      a.href = loc.u;
      a.textContent = loc.n;
      el.appendChild(a);
      el.appendChild(document.createTextNode(" \u00b7 " + loc.i));
    }
    setEyebrow(elEyeA, locA);
    setEyebrow(elEyeB, locB);

    if (elClockA) elClockA.textContent = engine.formatClockTime(partsA, state.use24h, state.showSeconds);
    if (elDateA) elDateA.textContent = partsA.dateLabel + " \u00b7 " + locA.n;
    if (elOffA) elOffA.textContent = partsA.utcOffsetStr + " (" + partsA.abbr + ")";

    if (elClockB) elClockB.textContent = engine.formatClockTime(partsB, state.use24h, state.showSeconds);
    if (elDateB) elDateB.textContent = partsB.dateLabel + " \u00b7 " + locB.n;
    if (elOffB) elOffB.textContent = partsB.utcOffsetStr + " (" + partsB.abbr + ")";

    if (elDiff) {
      var diffText = engine.formatDiffFromLocal(partsA.offsetMinutes, partsB.offsetMinutes);
      elDiff.textContent =
        diffText === "Same as local time"
          ? locA.n + " and " + locB.n + " share the same clock time"
          : locA.n + " is " + diffText + " of " + locB.n;
    }

    if (elOverlap) {
      var ov = engine.computeCallingOverlap(locA.i, locB.i, locA.ww, locB.ww, now);
      elOverlap.textContent = ov.summary;
    }

    var tbody = document.getElementById("cmp-matrix-body");
    if (tbody) {
      var mKey =
        locA.u + "|" + locB.u + "|" + (state.use24h ? "24" : "12") + "|" + partsA.isoDate + "|" + partsA.offsetMinutes + "|" + partsB.offsetMinutes;
      if (mKey !== state.lastCmpMatrixKey) {
        state.lastCmpMatrixKey = mKey;
        var baseMidnightUtcMs = Date.UTC(partsA.year, partsA.month - 1, partsA.day, 0, 0, 0) - partsA.offsetMinutes * 60000;
        var rowsHtml = [];
        for (var h = 0; h < 24; h++) {
          var rowDate = new Date(baseMidnightUtcMs + h * 3600000);
          var pA = engine.getZonedParts(rowDate, locA.i);
          var pB = engine.getZonedParts(rowDate, locB.i);
          var tA = engine.formatClockTime(pA, state.use24h, false);
          var tB = engine.formatClockTime(pB, state.use24h, false);
          var dayTag = pB.isoDate === pA.isoDate ? "Same day" : pB.isoDate > pA.isoDate ? "+1 day" : "-1 day";
          var bA = engine.getBusinessStatus(rowDate, locA.i, locA.ww);
          var bB = engine.getBusinessStatus(rowDate, locB.i, locB.ww);
          var badgeText = bA.isOpen && bB.isOpen ? "Shared Office" : bA.isOpen || bB.isOpen ? "Partial Shift" : "Off-Hours";
          var badgeClass = bA.isOpen && bB.isOpen ? "badge badge-day" : bA.isOpen || bB.isOpen ? "badge badge-solar" : "badge";
          rowsHtml.push(
            "<tr>" +
              "<td><strong>" + escapeHtml(tA) + "</strong> (" + escapeHtml(pA.abbr) + ")</td>" +
              "<td><strong>" + escapeHtml(tB) + "</strong> (" + escapeHtml(pB.abbr) + ")</td>" +
              "<td>" + escapeHtml(dayTag) + "</td>" +
              '<td><span class="' + badgeClass + '">' + escapeHtml(badgeText) + "</span></td>" +
              "</tr>"
          );
        }
        tbody.innerHTML = rowsHtml.join("");
      }
    }
  }

  function renderFullscreenOverlay(now, visitorParts) {
    var overlay = document.getElementById("fullscreen-overlay");
    if (!overlay || overlay.hasAttribute("hidden")) return;

    var wb = document.getElementById("clock-workbench");
    var pageKind = wb ? wb.getAttribute("data-page-kind") : "";
    var parts = visitorParts;
    var place = "Local Time (" + getVisitorIana() + ")";

    if (pageKind === "location" && wb.getAttribute("data-iana")) {
      parts = engine.getZonedParts(now, wb.getAttribute("data-iana"));
      place = wb.getAttribute("data-location-name") || wb.getAttribute("data-iana");
    } else if (pageKind === "compare" && state.cmpUrlA) {
      var locA = resolveLocation(state.cmpUrlA);
      if (locA) {
        parts = engine.getZonedParts(now, locA.i);
        place = locA.n;
      }
    }

    var fsPlace = document.getElementById("fs-place");
    var fsTime = document.getElementById("fs-time");
    var fsComp = document.getElementById("fs-companion");
    var fsDate = document.getElementById("fs-date");
    var fsWeek = engine.getIsoWeek(parts.year, parts.month, parts.day);

    if (fsPlace) fsPlace.textContent = place;
    if (fsTime) fsTime.textContent = engine.formatClockTime(parts, state.use24h, state.showSeconds);
    if (fsComp) {
      fsComp.textContent =
        engine.formatClockTime(parts, !state.use24h, state.showSeconds) + " \u00b7 Week " + fsWeek;
    }
    if (fsDate) {
      fsDate.textContent = parts.dateLabel + " \u00b7 " + parts.utcOffsetStr + " (" + parts.abbr + ")";
    }
  }

  function renderMultiZones(now) {
    var cards = document.querySelectorAll("#multi-zone-grid .zone-card[data-iana]");
    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      var iana = card.getAttribute("data-iana");
      if (!iana) continue;
      var parts = engine.getZonedParts(now, iana);
      var tEl = card.querySelector(".zone-time");
      var dEl = card.querySelector(".zone-date");
      var oEl = card.querySelector(".zone-offset");
      var bEl = card.querySelector(".zone-day-badge");
      if (tEl) tEl.textContent = engine.formatClockTime(parts, state.use24h, state.showSeconds);
      if (dEl) dEl.textContent = parts.dateLabel;
      if (oEl) oEl.textContent = parts.utcOffsetStr + " (" + parts.abbr + ")";
      if (bEl) {
        var isDay = parts.hour >= 6 && parts.hour < 18;
        bEl.textContent = isDay ? "Daylight" : "Night";
        bEl.classList.toggle("badge-day", isDay);
        bEl.classList.toggle("badge-night", !isDay);
      }
    }
  }

  function renderMatrixAndDirectoryTimes(now, visitorParts) {
    var matrixTimes = document.querySelectorAll(".matrix-time[data-live-iana]");
    for (var i = 0; i < matrixTimes.length; i++) {
      var el = matrixTimes[i];
      var iana = el.getAttribute("data-live-iana");
      if (!iana) continue;
      var parts = engine.getZonedParts(now, iana);
      el.textContent =
        engine.formatClockTime(parts, state.use24h, state.showSeconds) +
        " (" +
        parts.dateLabel.split(",")[0] +
        ")";
    }

    var matrixDeltas = document.querySelectorAll(".matrix-delta[data-live-iana]");
    for (var j = 0; j < matrixDeltas.length; j++) {
      var dEl = matrixDeltas[j];
      var dIana = dEl.getAttribute("data-live-iana");
      if (!dIana) continue;
      var dParts = engine.getZonedParts(now, dIana);
      var baseIana = dEl.getAttribute("data-base-iana");
      var baseOffset = baseIana
        ? engine.getZonedParts(now, baseIana).offsetMinutes
        : visitorParts.offsetMinutes;
      dEl.textContent = engine.formatDiffFromLocal(dParts.offsetMinutes, baseOffset);
    }

    var dirTimes = document.querySelectorAll(".dir-live-time[data-live-iana], .dir-live-time[data-iana]");
    for (var k = 0; k < dirTimes.length; k++) {
      var dirEl = dirTimes[k];
      if (dirEl.closest && dirEl.closest("[hidden]")) continue;
      var dirIana = dirEl.getAttribute("data-live-iana") || dirEl.getAttribute("data-iana");
      if (!dirIana) continue;
      var dirParts = engine.getZonedParts(now, dirIana);
      dirEl.textContent = engine.formatClockTime(dirParts, state.use24h, false);
    }
  }

  function buildPinnedCardHtml(item, now, visitorParts) {
    var parts = engine.getZonedParts(now, item.i);
    var solar = engine.computeSolarInfo(item.la, item.lo, now, item.i, state.use24h);
    var diffText = engine.formatDiffFromLocal(parts.offsetMinutes, visitorParts.offsetMinutes);
    var timeStr = engine.formatClockTime(parts, state.use24h, state.showSeconds);
    var dayLabel = solar.isDaylight ? "Daylight" : "Night";
    var solarClass = solar.isDaylight ? "badge-day" : "badge-night";

    return (
      '<article class="pin-card" data-pin-url="' +
      escapeHtml(item.u) +
      '">' +
      '<div class="pin-card-top">' +
      "<div>" +
      '<a href="' +
      escapeHtml(item.u) +
      '" class="pin-card-name">' +
      escapeHtml(item.n) +
      "</a>" +
      '<div class="pin-card-sub">' +
      escapeHtml(item.c) +
      " (" +
      escapeHtml(parts.abbr) +
      ")</div>" +
      "</div>" +
      '<button type="button" class="pin-remove" data-remove-pin="' +
      escapeHtml(item.u) +
      '" aria-label="Remove ' +
      escapeHtml(item.n) +
      '" title="Remove pin">&times;</button>' +
      "</div>" +
      '<div class="digital-readout digital-md pin-time">' +
      escapeHtml(timeStr) +
      "</div>" +
      '<div class="pin-card-sub pin-date">' +
      escapeHtml(parts.dateLabel) +
      "</div>" +
      '<div class="badge-row">' +
      '<span class="badge">' +
      escapeHtml(parts.utcOffsetStr) +
      "</span>" +
      '<span class="badge ' +
      solarClass +
      ' pin-day-badge">' +
      dayLabel +
      "</span>" +
      '<span class="badge badge-accent pin-delta">' +
      escapeHtml(diffText) +
      "</span>" +
      "</div>" +
      "</article>"
    );
  }

  function renderPinnedBoard(now, visitorParts) {
    var grid = document.getElementById("pinned-clocks-grid");
    if (!grid) return;

    if (state.pinnedUrls.length === 0) {
      grid.innerHTML =
        '<p class="pin-card-sub">No pinned clocks yet. Search any city or country above and click + Pin to add it here.</p>';
      return;
    }

    var html = [];
    for (var i = 0; i < state.pinnedUrls.length; i++) {
      var item = locByUrl[state.pinnedUrls[i]];
      if (item) {
        html.push(buildPinnedCardHtml(item, now, visitorParts));
      }
    }
    grid.innerHTML = html.join("");
  }

  function renderTerminatorMap(now, force) {
    var svg = document.getElementById("world-map-svg");
    if (!svg) return;

    var termKey = now.toISOString().slice(0, 16) + "|" + state.previewOffsetMin;
    if (force || termKey !== state.lastTerminatorKey) {
      state.lastTerminatorKey = termKey;
      var term = engine.computeTerminatorPolygon(now);

      var nightPoly = document.getElementById("terminator-night");
      if (nightPoly) {
        nightPoly.setAttribute("points", term.points);
      }

      var sunMarker = document.getElementById("sun-marker");
      if (sunMarker) {
        sunMarker.setAttribute("transform", "translate(" + term.sunX + "," + term.sunY + ")");
        if (!sunMarker.hasChildNodes()) {
          sunMarker.innerHTML =
            '<circle r="12" fill="rgba(217,119,6,0.28)"></circle>' +
            '<circle r="6" fill="#d97706" stroke="#ffffff" stroke-width="1.6"></circle>';
        }
      }
    }

    renderMapPins(now);
  }

  function renderMapPins(now) {
    var layer = document.getElementById("map-pins-layer");
    if (!layer) return;

    var wb = document.getElementById("clock-workbench");
    var currentUrl = wb ? wb.getAttribute("data-location-url") : null;
    var pinsToPlot = [];
    var seen = {};

    if (currentUrl && locByUrl[currentUrl]) {
      pinsToPlot.push(locByUrl[currentUrl]);
      seen[currentUrl] = true;
    }

    for (var i = 0; i < state.pinnedUrls.length; i++) {
      var u = state.pinnedUrls[i];
      if (!seen[u] && locByUrl[u]) {
        pinsToPlot.push(locByUrl[u]);
        seen[u] = true;
      }
    }

    if (pinsToPlot.length < 4) {
      for (var d = 0; d < DEFAULT_PINS.length; d++) {
        var du = DEFAULT_PINS[d];
        if (!seen[du] && locByUrl[du]) {
          pinsToPlot.push(locByUrl[du]);
          seen[du] = true;
        }
      }
    }

    var svgParts = [];
    for (var p = 0; p < pinsToPlot.length; p++) {
      var item = pinsToPlot[p];
      var x = (((item.lo + 180) / 360) * 1000).toFixed(1);
      var y = (((90 - item.la) / 180) * 500).toFixed(1);
      var isCurrent = item.u === currentUrl;
      var parts = engine.getZonedParts(now, item.i);
      var tStr = engine.formatClockTime(parts, state.use24h, false);
      var r = isCurrent ? "6.2" : "4.4";
      var fill = isCurrent ? "#d97706" : "#3730a3";
      var halo = isCurrent ? "rgba(217,119,6,0.32)" : "rgba(55,48,163,0.24)";

      svgParts.push(
        '<g class="map-pin' +
          (isCurrent ? " map-pin-current" : "") +
          '" transform="translate(' +
          x +
          "," +
          y +
          ')" tabindex="0" role="link" aria-label="' +
          escapeHtml(item.n + " " + tStr) +
          '" data-pin-url="' +
          escapeHtml(item.u) +
          '" data-pin-x="' +
          x +
          '" data-pin-y="' +
          y +
          '">' +
          '<circle r="' +
          (isCurrent ? "13" : "9") +
          '" fill="' +
          halo +
          '"></circle>' +
          '<circle r="' +
          r +
          '" fill="' +
          fill +
          '" stroke="#ffffff" stroke-width="1.5"></circle>' +
          "</g>"
      );
    }

    layer.innerHTML = svgParts.join("");
  }

  function renderAllClocks(forceMap) {
    var now = getNowDate();
    var visitorParts = engine.getZonedParts(now, getVisitorIana());

    renderVisitorAndUtc(now, visitorParts);
    renderLocationHero(now, visitorParts);
    renderQuickCompare(now, visitorParts);
    renderCompareWorkbench(now);
    renderFullscreenOverlay(now, visitorParts);
    renderMultiZones(now);
    renderMatrixAndDirectoryTimes(now, visitorParts);
    renderPinnedBoard(now, visitorParts);
    renderTerminatorMap(now, Boolean(forceMap));
  }

  function isPinned(url) {
    return state.pinnedUrls.indexOf(url) !== -1;
  }

  function togglePinUrl(url) {
    if (!locByUrl[url]) return;
    var idx = state.pinnedUrls.indexOf(url);
    if (idx === -1) {
      state.pinnedUrls.unshift(url);
      if (state.pinnedUrls.length > 12) {
        state.pinnedUrls = state.pinnedUrls.slice(0, 12);
      }
    } else {
      state.pinnedUrls.splice(idx, 1);
    }
    savePins();
    syncPinCurrentButton();
    renderAllClocks(true);
  }

  function syncPinCurrentButton() {
    var btn = document.getElementById("btn-pin-current");
    var wb = document.getElementById("clock-workbench");
    if (!btn || !wb) return;
    var url = wb.getAttribute("data-location-url");
    if (!url) return;
    var pinned = isPinned(url);
    btn.setAttribute("aria-pressed", pinned ? "true" : "false");
    btn.textContent = pinned ? "Pinned to Board" : "+ Pin to Board";
    btn.classList.toggle("is-pinned", pinned);
  }

  function renderSearchResults(query) {
    var box = document.getElementById("search-results");
    if (!box) return;

    var trimmed = String(query || "").trim();
    if (!trimmed) {
      box.innerHTML = "";
      box.setAttribute("hidden", "");
      state.activeSearchIdx = -1;
      return;
    }

    var matches = engine.searchLocations(trimmed, locations, 8);
    if (matches.length === 0) {
      box.innerHTML = '<div class="search-item"><span class="search-item-meta">No matching city, country, or airport code found.</span></div>';
      box.removeAttribute("hidden");
      state.activeSearchIdx = -1;
      return;
    }

    var now = getNowDate();
    var rows = [];
    for (var i = 0; i < matches.length; i++) {
      var item = matches[i];
      var parts = engine.getZonedParts(now, item.i);
      var timeStr = engine.formatClockTime(parts, state.use24h, false);
      var pinned = isPinned(item.u);
      var kindLabel = item.k === "country" ? "Country" : item.k === "region" ? "Region" : "City";

      rows.push(
        '<div class="search-item" role="option" aria-selected="false" data-url="' +
          escapeHtml(item.u) +
          '" data-idx="' +
          i +
          '">' +
          '<a class="search-item-main" href="' +
          escapeHtml(item.u) +
          '">' +
          '<div class="search-item-title">' +
          escapeHtml(item.f) +
          "</div>" +
          '<div class="search-item-meta">' +
          escapeHtml(kindLabel) +
          (item.ap && item.ap !== "N/A" ? " / " + escapeHtml(item.ap) : "") +
          " / " +
          escapeHtml(parts.utcOffsetStr) +
          "</div>" +
          "</a>" +
          '<div class="search-item-actions">' +
          '<span class="badge">' +
          escapeHtml(timeStr) +
          "</span>" +
          '<a class="btn-secondary" href="' +
          escapeHtml(item.u) +
          '">Open</a>' +
          '<button type="button" class="btn-secondary" data-search-pin="' +
          escapeHtml(item.u) +
          '">' +
          (pinned ? "Pinned" : "+ Pin") +
          "</button>" +
          "</div>" +
          "</div>"
      );
    }

    box.innerHTML = rows.join("");
    box.removeAttribute("hidden");
    state.activeSearchIdx = 0;
    highlightSearchRow();
  }

  function highlightSearchRow() {
    var box = document.getElementById("search-results");
    if (!box) return;
    var rows = box.querySelectorAll(".search-item[data-url]");
    for (var i = 0; i < rows.length; i++) {
      var active = i === state.activeSearchIdx;
      rows[i].classList.toggle("is-active", active);
      rows[i].setAttribute("aria-selected", active ? "true" : "false");
    }
  }

  function applyDirectoryFilters() {
    var grid = document.getElementById("directory-grid");
    if (!grid) return;

    var cards = grid.querySelectorAll(".dir-card");
    var q = state.dirQuery.trim().toLowerCase();
    var cont = state.activeContinent;
    var visibleCount = 0;

    for (var i = 0; i < cards.length; i++) {
      var card = cards[i];
      var cCont = card.getAttribute("data-continent") || "";
      var cSearch = (card.getAttribute("data-search") || card.textContent || "").toLowerCase();
      var matchCont = cont === "all" || cCont === cont;
      var matchQuery = !q || cSearch.indexOf(q) !== -1;

      if (matchCont && matchQuery) {
        card.removeAttribute("hidden");
        visibleCount++;
      } else {
        card.setAttribute("hidden", "");
      }
    }

    var emptyEl = document.getElementById("dir-empty");
    if (emptyEl) {
      if (visibleCount === 0) {
        emptyEl.removeAttribute("hidden");
      } else {
        emptyEl.setAttribute("hidden", "");
      }
    }
  }

  function bindEvents() {
    var themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", function () {
        applyTheme(state.theme === "night" ? "day" : "night");
      });
    }

    var navToggle = document.getElementById("nav-toggle");
    var mainNav = document.getElementById("main-nav");
    if (navToggle && mainNav) {
      navToggle.addEventListener("click", function () {
        var isOpen = mainNav.classList.toggle("is-open");
        navToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
      });
    }

    var startBtn = document.getElementById("nav-start-btn");
    if (startBtn) {
      startBtn.addEventListener("click", function (ev) {
        var wb = document.getElementById("clock-workbench");
        var searchInput = document.getElementById("city-search-input");
        var searchWrap = document.getElementById("search-wrap");
        if (wb && searchInput) {
          ev.preventDefault();
          wb.scrollIntoView({ behavior: "smooth", block: "start" });
          if (searchWrap) {
            searchWrap.classList.remove("spotlight-pulse");
            void searchWrap.offsetWidth;
            searchWrap.classList.add("spotlight-pulse");
            window.setTimeout(function () {
              searchWrap.classList.remove("spotlight-pulse");
            }, 1800);
          }
          window.setTimeout(function () {
            searchInput.focus();
          }, 220);
        }
      });
    }

    var fmtWrap = document.getElementById("format-toggle");
    if (fmtWrap) {
      fmtWrap.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("[data-format]") : null;
        if (!btn) return;
        state.use24h = btn.getAttribute("data-format") === "24";
        safeSetStorage(FMT_KEY, state.use24h ? "24" : "12");
        syncSettingsUI();
        renderAllClocks(false);
      });
    }

    var secBtn = document.getElementById("toggle-seconds");
    if (secBtn) {
      secBtn.addEventListener("click", function () {
        state.showSeconds = !state.showSeconds;
        safeSetStorage(SEC_KEY, state.showSeconds ? "1" : "0");
        syncSettingsUI();
        renderAllClocks(false);
      });
    }

    var scrubber = document.getElementById("time-scrubber");
    if (scrubber) {
      scrubber.addEventListener("input", function () {
        state.previewOffsetMin = parseInt(scrubber.value, 10) || 0;
        updateScrubberReadout();
        renderAllClocks(true);
      });
    }

    var scrubberReset = document.getElementById("scrubber-reset");
    if (scrubberReset) {
      scrubberReset.addEventListener("click", function () {
        state.previewOffsetMin = 0;
        if (scrubber) scrubber.value = "0";
        updateScrubberReadout();
        renderAllClocks(true);
      });
    }

    var searchInput = document.getElementById("city-search-input");
    var searchResults = document.getElementById("search-results");
    var searchWrap = document.getElementById("search-wrap");
    if (searchInput && searchResults) {
      searchInput.addEventListener("input", function () {
        renderSearchResults(searchInput.value);
      });
      searchInput.addEventListener("focus", function () {
        if (searchInput.value.trim()) {
          renderSearchResults(searchInput.value);
        }
      });
      searchInput.addEventListener("keydown", function (ev) {
        var rows = searchResults.querySelectorAll(".search-item[data-url]");
        if (ev.key === "Escape") {
          searchResults.setAttribute("hidden", "");
          state.activeSearchIdx = -1;
          return;
        }
        if (rows.length === 0) return;

        if (ev.key === "ArrowDown") {
          ev.preventDefault();
          state.activeSearchIdx = (state.activeSearchIdx + 1) % rows.length;
          highlightSearchRow();
        } else if (ev.key === "ArrowUp") {
          ev.preventDefault();
          state.activeSearchIdx = (state.activeSearchIdx - 1 + rows.length) % rows.length;
          highlightSearchRow();
        } else if (ev.key === "Enter") {
          var targetRow = rows[state.activeSearchIdx >= 0 ? state.activeSearchIdx : 0];
          if (targetRow) {
            ev.preventDefault();
            var url = targetRow.getAttribute("data-url");
            if (url) window.location.href = url;
          }
        }
      });

      searchResults.addEventListener("click", function (ev) {
        var pinBtn = ev.target.closest ? ev.target.closest("[data-search-pin]") : null;
        if (pinBtn) {
          ev.preventDefault();
          ev.stopPropagation();
          togglePinUrl(pinBtn.getAttribute("data-search-pin"));
          renderSearchResults(searchInput.value);
        }
      });

      document.addEventListener("click", function (ev) {
        if (searchWrap && !searchWrap.contains(ev.target)) {
          searchResults.setAttribute("hidden", "");
        }
      });
    }

    var pinnedGrid = document.getElementById("pinned-clocks-grid");
    if (pinnedGrid) {
      pinnedGrid.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("[data-remove-pin], [data-unpin-url]") : null;
        if (!btn) return;
        var pinUrl = btn.getAttribute("data-remove-pin") || btn.getAttribute("data-unpin-url");
        if (pinUrl) togglePinUrl(pinUrl);
      });
    }

    var resetPinsBtn = document.getElementById("btn-reset-pins");
    if (resetPinsBtn) {
      resetPinsBtn.addEventListener("click", function () {
        state.pinnedUrls = DEFAULT_PINS.slice();
        savePins();
        syncPinCurrentButton();
        renderAllClocks(true);
      });
    }

    var copyBtn = document.getElementById("btn-copy-time");
    if (copyBtn) {
      copyBtn.addEventListener("click", function () {
        var wb = document.getElementById("clock-workbench");
        var name = (wb && wb.getAttribute("data-location-name")) || "Local Time";
        var t = (document.getElementById("hero-clock-time") || {}).textContent || "";
        var d = (document.getElementById("hero-clock-date") || {}).textContent || "";
        var off = (document.getElementById("hero-clock-offset") || {}).textContent || "";
        var text = name + ": " + t + " " + d + " (" + off + ")";

        function markCopied() {
          var prev = copyBtn.textContent;
          copyBtn.textContent = "Copied!";
          window.setTimeout(function () {
            copyBtn.textContent = prev === "Copied!" ? "Copy Local Time" : prev;
          }, 1800);
        }

        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(markCopied, markCopied);
        } else {
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.select();
          try {
            document.execCommand("copy");
          } catch (e) {}
          document.body.removeChild(ta);
          markCopied();
        }
      });
    }

    var pinCurrentBtn = document.getElementById("btn-pin-current");
    if (pinCurrentBtn) {
      pinCurrentBtn.addEventListener("click", function () {
        var wb = document.getElementById("clock-workbench");
        var url = wb && wb.getAttribute("data-location-url");
        if (url) togglePinUrl(url);
      });
    }

    var mapSvg = document.getElementById("world-map-svg");
    var tooltip = document.getElementById("map-tooltip");
    if (mapSvg) {
      function showPinTip(pinEl) {
        if (!tooltip || !pinEl) return;
        var url = pinEl.getAttribute("data-pin-url");
        var item = locByUrl[url];
        if (!item) return;
        var now = getNowDate();
        var parts = engine.getZonedParts(now, item.i);
        var timeStr = engine.formatClockTime(parts, state.use24h, false);
        tooltip.innerHTML =
          "<span>" +
          escapeHtml(item.n + " (" + timeStr + ", " + parts.utcOffsetStr + ")") +
          '</span> <a class="map-tip-link" href="' +
          escapeHtml(item.u) +
          '">Open ' +
          escapeHtml(item.n) +
          " Clock -&gt;</a>";
        var px = parseFloat(pinEl.getAttribute("data-pin-x")) || 500;
        var py = parseFloat(pinEl.getAttribute("data-pin-y")) || 250;
        tooltip.style.left = Math.min(84, Math.max(12, px / 10)) + "%";
        tooltip.style.top = Math.min(82, Math.max(10, py / 5 - 8)) + "%";
        tooltip.removeAttribute("hidden");
      }

      function hidePinTip() {
        if (tooltip && !state.activePinUrl) tooltip.setAttribute("hidden", "");
      }

      mapSvg.addEventListener("mouseover", function (ev) {
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (pin) showPinTip(pin);
      });
      mapSvg.addEventListener("mouseout", function (ev) {
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (pin) hidePinTip();
      });
      mapSvg.addEventListener("focusin", function (ev) {
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (pin) showPinTip(pin);
      });
      mapSvg.addEventListener("focusout", function () {
        hidePinTip();
      });
      mapSvg.addEventListener("click", function (ev) {
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (!pin) return;
        var url = pin.getAttribute("data-pin-url");
        if (!url) return;
        if (state.activePinUrl === url) {
          window.location.href = url;
        } else {
          state.activePinUrl = url;
          showPinTip(pin);
        }
      });
      mapSvg.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter") return;
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (!pin) return;
        var url = pin.getAttribute("data-pin-url");
        if (url) window.location.href = url;
      });
      document.addEventListener("click", function (ev) {
        if (
          state.activePinUrl &&
          !mapSvg.contains(ev.target) &&
          (!tooltip || !tooltip.contains(ev.target))
        ) {
          state.activePinUrl = "";
          if (tooltip) tooltip.setAttribute("hidden", "");
        }
      });
    }

    var fsBtn = document.getElementById("btn-fullscreen-clock");
    var fsOverlay = document.getElementById("fullscreen-overlay");
    var fsCloseBtn = document.getElementById("fs-close-btn");

    function closeFullscreenOverlay() {
      state.fullscreenOpen = false;
      if (fsOverlay) fsOverlay.setAttribute("hidden", "");
      if (document.fullscreenElement && document.exitFullscreen) {
        try {
          var p = document.exitFullscreen();
          if (p && typeof p.catch === "function") p.catch(function () {});
        } catch (e) {}
      }
    }

    if (fsBtn && fsOverlay) {
      fsBtn.addEventListener("click", function () {
        state.fullscreenOpen = true;
        fsOverlay.removeAttribute("hidden");
        renderAllClocks(false);
        if (document.documentElement && document.documentElement.requestFullscreen) {
          try {
            var p = document.documentElement.requestFullscreen();
            if (p && typeof p.catch === "function") p.catch(function () {});
          } catch (e) {}
        }
      });
    }
    if (fsCloseBtn) {
      fsCloseBtn.addEventListener("click", closeFullscreenOverlay);
    }
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && state.fullscreenOpen) {
        closeFullscreenOverlay();
      }
    });

    var quickCompareBar = document.getElementById("quick-compare-bar");
    var inlinePanel = document.getElementById("inline-compare-panel");
    if (quickCompareBar && inlinePanel) {
      quickCompareBar.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("[data-compare-url]") : null;
        if (!btn) return;
        var url = btn.getAttribute("data-compare-url");
        if (!url) return;
        var isSame = state.quickCompareUrl === url && !inlinePanel.hasAttribute("hidden");
        var allBtns = quickCompareBar.querySelectorAll("[data-compare-url]");
        for (var q = 0; q < allBtns.length; q++) {
          allBtns[q].classList.remove("is-active");
          allBtns[q].setAttribute("aria-pressed", "false");
        }
        if (isSame) {
          state.quickCompareUrl = "";
          inlinePanel.setAttribute("hidden", "");
          return;
        }
        state.quickCompareUrl = url;
        btn.classList.add("is-active");
        btn.setAttribute("aria-pressed", "true");
        inlinePanel.removeAttribute("hidden");
        renderAllClocks(false);
      });
    }

    var cmpSelectA = document.getElementById("cmp-select-a");
    var cmpSelectB = document.getElementById("cmp-select-b");
    var cmpSwapBtn = document.getElementById("cmp-swap-btn");
    function syncCompareUrlQuery() {
      if (window.location.pathname === "/compare/" && window.history && window.history.replaceState) {
        var aSlug = state.cmpUrlA.replace(/^\/time\/|\/$/g, "");
        var bSlug = state.cmpUrlB.replace(/^\/time\/|\/$/g, "");
        window.history.replaceState(null, "", "/compare/?a=" + encodeURIComponent(aSlug) + "&b=" + encodeURIComponent(bSlug));
      }
    }
    if (cmpSelectA) {
      cmpSelectA.addEventListener("change", function () {
        var resolved = resolveLocation(cmpSelectA.value);
        if (resolved) {
          state.cmpUrlA = resolved.u;
          syncCompareUrlQuery();
          renderAllClocks(false);
        }
      });
    }
    if (cmpSelectB) {
      cmpSelectB.addEventListener("change", function () {
        var resolved = resolveLocation(cmpSelectB.value);
        if (resolved) {
          state.cmpUrlB = resolved.u;
          syncCompareUrlQuery();
          renderAllClocks(false);
        }
      });
    }
    if (cmpSwapBtn) {
      cmpSwapBtn.addEventListener("click", function () {
        var tmp = state.cmpUrlA;
        state.cmpUrlA = state.cmpUrlB;
        state.cmpUrlB = tmp;
        populateCompareSelect(cmpSelectA, state.cmpUrlA);
        populateCompareSelect(cmpSelectB, state.cmpUrlB);
        syncCompareUrlQuery();
        renderAllClocks(false);
      });
    }

    var dirInput = document.getElementById("dir-filter-input");
    if (dirInput) {
      dirInput.addEventListener("input", function () {
        state.dirQuery = dirInput.value;
        applyDirectoryFilters();
      });
    }

    var pillsWrap = document.getElementById("continent-pills");
    if (pillsWrap) {
      pillsWrap.addEventListener("click", function (ev) {
        var btn = ev.target.closest ? ev.target.closest("[data-continent]") : null;
        if (!btn) return;
        state.activeContinent = btn.getAttribute("data-continent") || "all";
        var allPills = pillsWrap.querySelectorAll("[data-continent]");
        for (var i = 0; i < allPills.length; i++) {
          var active = allPills[i] === btn;
          allPills[i].setAttribute("aria-pressed", active ? "true" : "false");
          allPills[i].classList.toggle("is-active", active);
        }
        applyDirectoryFilters();
      });
    }

    document.addEventListener("click", function (ev) {
      var trigger = ev.target.closest ? ev.target.closest(".faq-trigger[aria-expanded], .faq-question[aria-expanded]") : null;
      if (!trigger) return;
      var expanded = trigger.getAttribute("aria-expanded") === "true";
      trigger.setAttribute("aria-expanded", expanded ? "false" : "true");
      var panelId = trigger.getAttribute("aria-controls");
      var panel = panelId ? document.getElementById(panelId) : trigger.nextElementSibling;
      if (panel) {
        if (expanded) {
          panel.setAttribute("hidden", "");
        } else {
          panel.removeAttribute("hidden");
        }
      }
    });
  }

  function initCompareWorkbench() {
    var wb = document.getElementById("clock-workbench");
    if (!wb || wb.getAttribute("data-page-kind") !== "compare") return;

    var defA = wb.getAttribute("data-default-a") || "/time/india/";
    var defB = wb.getAttribute("data-default-b") || "/time/united-states/";
    if (window.location.search) {
      try {
        var params = new URLSearchParams(window.location.search);
        if (params.get("a")) defA = params.get("a");
        if (params.get("b")) defB = params.get("b");
      } catch (e) {}
    }

    var locA = resolveLocation(defA) || locByUrl["/time/india/"] || locations[0];
    var locB = resolveLocation(defB) || locByUrl["/time/united-states/"] || locations[1];
    state.cmpUrlA = locA ? locA.u : "";
    state.cmpUrlB = locB ? locB.u : "";

    populateCompareSelect(document.getElementById("cmp-select-a"), state.cmpUrlA);
    populateCompareSelect(document.getElementById("cmp-select-b"), state.cmpUrlB);
  }

  function init() {
    loadPreferences();
    applyTheme(state.theme);
    syncSettingsUI();
    updateScrubberReadout();
    initCompareWorkbench();
    bindEvents();

    // Hydrate directory search input from ?q= URL parameter (WebSite SearchAction)
    var dirInput = document.getElementById("dir-filter-input");
    if (dirInput && window.location.search) {
      try {
        var qParam = new URLSearchParams(window.location.search).get("q");
        if (qParam) {
          dirInput.value = qParam;
          state.dirQuery = qParam;
          applyDirectoryFilters();
        }
      } catch (e) {}
    }

    renderAllClocks(true);

    var msToNextSec = 1000 - (Date.now() % 1000);
    window.setTimeout(function () {
      renderAllClocks(false);
      window.setInterval(function () {
        renderAllClocks(false);
      }, 1000);
    }, msToNextSec);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();

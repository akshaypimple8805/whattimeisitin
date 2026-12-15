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
  };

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
    var vDate = document.getElementById("visitor-clock-date");
    var vTz = document.getElementById("visitor-clock-tz");
    var uTime = document.getElementById("utc-clock-time");
    var uDate = document.getElementById("utc-clock-date");

    if (vTime) vTime.textContent = engine.formatClockTime(visitorParts, state.use24h, state.showSeconds);
    if (vDate) vDate.textContent = visitorParts.dateLabel;
    if (vTz) vTz.textContent = getVisitorIana() + " (" + visitorParts.utcOffsetStr + ")";

    if (uTime || uDate) {
      var utcParts = engine.getZonedParts(now, "UTC");
      if (uTime) uTime.textContent = engine.formatClockTime(utcParts, state.use24h, state.showSeconds);
      if (uDate) uDate.textContent = utcParts.dateLabel;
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
    var elDate = document.getElementById("hero-clock-date");
    var elTz = document.getElementById("hero-clock-tz");
    var elOffset = document.getElementById("hero-clock-offset");
    var elDelta = document.getElementById("hero-clock-delta");

    if (elTime) elTime.textContent = engine.formatClockTime(parts, state.use24h, state.showSeconds);
    if (elDate) elDate.textContent = parts.dateLabel;
    if (elTz) elTz.textContent = iana + " (" + parts.abbr + ")";
    if (elOffset) elOffset.textContent = parts.utcOffsetStr;
    if (elDelta) elDelta.textContent = engine.formatDiffFromLocal(parts.offsetMinutes, visitorParts.offsetMinutes);

    if (!isNaN(lat) && !isNaN(lon)) {
      var solar = engine.computeSolarInfo(lat, lon, now, iana, state.use24h);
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
      if (sRise) sRise.textContent = solar.sunrise;
      if (sSet) sSet.textContent = solar.sunset;
      if (sNoon) sNoon.textContent = solar.solarNoon;
      if (sLen) sLen.textContent = solar.dayLength;
      if (sAlt) sAlt.textContent = solar.sunAltitudeDeg + " deg";
    }

    var bizBadge = document.getElementById("hero-biz-badge");
    if (bizBadge) {
      var biz = engine.getBusinessStatus(now, iana, workweek);
      bizBadge.textContent = biz.label;
      bizBadge.classList.toggle("badge-day", biz.isOpen);
      bizBadge.classList.toggle("badge-solar", !biz.isOpen);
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
        tooltip.textContent = item.n + " (" + timeStr + ", " + parts.utcOffsetStr + ")";
        var px = parseFloat(pinEl.getAttribute("data-pin-x")) || 500;
        var py = parseFloat(pinEl.getAttribute("data-pin-y")) || 250;
        tooltip.style.left = Math.min(86, Math.max(12, px / 10)) + "%";
        tooltip.style.top = Math.min(82, Math.max(10, py / 5 - 8)) + "%";
        tooltip.removeAttribute("hidden");
      }

      function hidePinTip() {
        if (tooltip) tooltip.setAttribute("hidden", "");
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
        if (url) window.location.href = url;
      });
      mapSvg.addEventListener("keydown", function (ev) {
        if (ev.key !== "Enter") return;
        var pin = ev.target.closest ? ev.target.closest(".map-pin") : null;
        if (!pin) return;
        var url = pin.getAttribute("data-pin-url");
        if (url) window.location.href = url;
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

  function init() {
    loadPreferences();
    applyTheme(state.theme);
    syncSettingsUI();
    updateScrubberReadout();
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

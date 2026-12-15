/*!
 * WhatTimeIsItIn - Pure Vanilla JS World Clock, DST, Solar & Terminator Engine
 * Zero external runtime dependencies, zero network calls.
 */
(function (root) {
  "use strict";

  var DEG2RAD = Math.PI / 180;
  var RAD2DEG = 180 / Math.PI;
  var DAY_MS = 86400000;
  var WEEKDAY_ORDER = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

  function clamp(v, lo, hi) {
    return v < lo ? lo : v > hi ? hi : v;
  }

  function normDeg(deg) {
    var r = deg % 360;
    return r < 0 ? r + 360 : r;
  }

  function pad2(n) {
    return n < 10 ? "0" + n : String(n);
  }

  function formatUtcOffset(offsetMinutes) {
    var sign = offsetMinutes >= 0 ? "+" : "-";
    var abs = Math.abs(Math.round(offsetMinutes));
    var h = Math.floor(abs / 60);
    var m = abs % 60;
    return "UTC" + sign + pad2(h) + ":" + pad2(m);
  }

  function getPartsFormatter(iana, withTzName) {
    return new Intl.DateTimeFormat("en-US", {
      timeZone: iana,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
      timeZoneName: withTzName ? "short" : undefined,
    });
  }

  function getDateFormatter(iana) {
    return new Intl.DateTimeFormat("en-US", {
      timeZone: iana,
      weekday: "short",
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  }

  function getZonedParts(date, iana) {
    var d = date instanceof Date ? date : new Date(date);
    var fmt = getPartsFormatter(iana, true);
    var rawParts = fmt.formatToParts(d);
    var map = {};
    for (var idx = 0; idx < rawParts.length; idx++) {
      map[rawParts[idx].type] = rawParts[idx].value;
    }

    var year = parseInt(map.year, 10);
    var month = parseInt(map.month, 10);
    var day = parseInt(map.day, 10);
    var hour = parseInt(map.hour, 10) % 24;
    var minute = parseInt(map.minute, 10);
    var second = parseInt(map.second, 10);
    var weekday = map.weekday || "";
    var abbr = map.timeZoneName || "";

    var utcSecMs = Math.floor(d.getTime() / 1000) * 1000;
    var localAsUtcMs = Date.UTC(year, month - 1, day, hour, minute, second);
    var offsetMinutes = Math.round((localAsUtcMs - utcSecMs) / 60000);
    var utcOffsetStr = formatUtcOffset(offsetMinutes);

    var hour12Num = hour % 12;
    if (hour12Num === 0) hour12Num = 12;
    var ampm = hour < 12 ? "AM" : "PM";

    return {
      year: year,
      month: month,
      day: day,
      weekday: weekday,
      weekdayIndex: WEEKDAY_ORDER[weekday] !== undefined ? WEEKDAY_ORDER[weekday] : 0,
      hour: hour,
      minute: minute,
      second: second,
      abbr: abbr,
      offsetMinutes: offsetMinutes,
      utcOffsetStr: utcOffsetStr,
      isoDate: year + "-" + pad2(month) + "-" + pad2(day),
      dateLabel: getDateFormatter(iana).format(d),
      time24: pad2(hour) + ":" + pad2(minute) + ":" + pad2(second),
      time24Short: pad2(hour) + ":" + pad2(minute),
      time12: hour12Num + ":" + pad2(minute) + ":" + pad2(second) + " " + ampm,
      time12Short: hour12Num + ":" + pad2(minute) + " " + ampm,
    };
  }

  function formatClockTime(parts, use24h, showSeconds) {
    if (use24h) {
      return showSeconds ? parts.time24 : parts.time24Short;
    }
    return showSeconds ? parts.time12 : parts.time12Short;
  }

  function getIsoWeek(yearOrDate, month, day) {
    var y = yearOrDate;
    var m = month;
    var d = day;
    if (yearOrDate instanceof Date) {
      y = yearOrDate.getUTCFullYear();
      m = yearOrDate.getUTCMonth() + 1;
      d = yearOrDate.getUTCDate();
    }
    var dt = new Date(Date.UTC(y, m - 1, d));
    var dayNum = dt.getUTCDay() || 7;
    dt.setUTCDate(dt.getUTCDate() + 4 - dayNum);
    var yearStart = new Date(Date.UTC(dt.getUTCFullYear(), 0, 1));
    return Math.ceil(((dt - yearStart) / DAY_MS + 1) / 7);
  }

  function getOffsetAtMs(ms, iana) {
    var d = new Date(ms);
    var rawParts = getPartsFormatter(iana, false).formatToParts(d);
    var map = {};
    for (var i = 0; i < rawParts.length; i++) {
      map[rawParts[i].type] = rawParts[i].value;
    }
    var localAsUtcMs = Date.UTC(
      parseInt(map.year, 10),
      parseInt(map.month, 10) - 1,
      parseInt(map.day, 10),
      parseInt(map.hour, 10) % 24,
      parseInt(map.minute, 10),
      parseInt(map.second, 10)
    );
    var utcSecMs = Math.floor(ms / 1000) * 1000;
    return Math.round((localAsUtcMs - utcSecMs) / 60000);
  }

  function findNextDstTransition(iana, refDate) {
    var d = refDate instanceof Date ? refDate : new Date(refDate || Date.now());
    var baseMs = Math.floor(d.getTime() / 60000) * 60000;
    var baseOffset = getOffsetAtMs(baseMs, iana);
    var stepMs = 6 * 3600000; // 6-hour steps over 366 days
    var maxSteps = 366 * 4;
    var prevMs = baseMs;
    var prevOffset = baseOffset;

    for (var step = 1; step <= maxSteps; step++) {
      var curMs = baseMs + step * stepMs;
      var curOffset = getOffsetAtMs(curMs, iana);
      if (curOffset !== prevOffset) {
        var totalMin = Math.round((curMs - prevMs) / 60000);
        var lo = 0;
        var hi = totalMin;
        while (lo + 1 < hi) {
          var mid = (lo + hi) >> 1;
          var midOffset = getOffsetAtMs(prevMs + mid * 60000, iana);
          if (midOffset === prevOffset) {
            lo = mid;
          } else {
            hi = mid;
          }
        }
        var transMs = prevMs + hi * 60000;
        var toOffset = getOffsetAtMs(transMs, iana);
        var delta = toOffset - prevOffset;
        var transParts = getZonedParts(new Date(transMs), iana);
        return {
          hasTransition: true,
          dateIso: new Date(transMs).toISOString(),
          localDateLabel: transParts.dateLabel + " " + transParts.time24Short + " " + transParts.abbr,
          direction: delta > 0 ? "Spring Forward" : "Fall Back",
          deltaMinutes: delta,
          fromOffsetMin: prevOffset,
          toOffsetMin: toOffset,
        };
      }
      prevMs = curMs;
      prevOffset = curOffset;
    }

    return {
      hasTransition: false,
      dateIso: null,
      localDateLabel: null,
      direction: null,
      deltaMinutes: 0,
      fromOffsetMin: baseOffset,
      toOffsetMin: baseOffset,
    };
  }

  function calcSolarEphemeris(jd) {
    var T = (jd - 2451545.0) / 36525.0;
    var L0 = normDeg(280.46646 + T * (36000.76983 + T * 0.0003032));
    var M = 357.52911 + T * (35999.05029 - 0.0001537 * T);
    var Mrad = M * DEG2RAD;
    var e = 0.016708634 - T * (0.000042037 + 0.0000001267 * T);
    var C =
      Math.sin(Mrad) * (1.914602 - T * (0.004817 + 0.000014 * T)) +
      Math.sin(2 * Mrad) * (0.019993 - 0.000101 * T) +
      Math.sin(3 * Mrad) * 0.000289;
    var trueLong = L0 + C;
    var omega = 125.04 - 1934.136 * T;
    var lambda = trueLong - 0.00569 - 0.00478 * Math.sin(omega * DEG2RAD);
    var obliq0 = 23 + (26 + (21.448 - T * (46.815 + T * (0.00059 - T * 0.001813))) / 60) / 60;
    var obliqCorr = obliq0 + 0.00256 * Math.cos(omega * DEG2RAD);
    var declRad = Math.asin(Math.sin(obliqCorr * DEG2RAD) * Math.sin(lambda * DEG2RAD));
    var y = Math.tan((obliqCorr * DEG2RAD) / 2);
    y = y * y;
    var L0rad = L0 * DEG2RAD;
    var eqTime =
      4 *
      RAD2DEG *
      (y * Math.sin(2 * L0rad) -
        2 * e * Math.sin(Mrad) +
        4 * e * y * Math.sin(Mrad) * Math.cos(2 * L0rad) -
        0.5 * y * y * Math.sin(4 * L0rad) -
        1.25 * e * e * Math.sin(2 * Mrad));

    return {
      declRad: declRad,
      declDeg: declRad * RAD2DEG,
      eqTime: eqTime,
    };
  }

  function formatDurationMinutes(totalMin) {
    var m = Math.max(0, Math.round(totalMin));
    var h = Math.floor(m / 60);
    var rem = m % 60;
    return h + "h " + pad2(rem) + "m";
  }

  function formatUtcDayMinutesInZone(utcMidnightMs, minutesFromMidnight, iana, use24h) {
    var ms = utcMidnightMs + minutesFromMidnight * 60000;
    var parts = getZonedParts(new Date(ms), iana);
    return formatClockTime(parts, Boolean(use24h), false);
  }

  function formatCompassBearing(deg) {
    var dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    var norm = ((Math.round(deg) % 360) + 360) % 360;
    var idx = Math.round(norm / 45) % 8;
    return norm + " deg " + dirs[idx];
  }

  function calcDaySolarMetrics(utcMidnightMs, latRad, lon) {
    var approxNoonMs = utcMidnightMs + (720 - 4 * lon) * 60000;
    var eph1 = calcSolarEphemeris(approxNoonMs / DAY_MS + 2440587.5);
    var solarNoonMinUTC = 720 - 4 * lon - eph1.eqTime;
    var noonMs = utcMidnightMs + solarNoonMinUTC * 60000;
    var ephNoon = calcSolarEphemeris(noonMs / DAY_MS + 2440587.5);
    solarNoonMinUTC = 720 - 4 * lon - ephNoon.eqTime;
    var declRad = ephNoon.declRad;
    var cosSun =
      Math.cos(90.833 * DEG2RAD) / (Math.cos(latRad) * Math.cos(declRad)) -
      Math.tan(latRad) * Math.tan(declRad);
    var dayLenSec = 0;
    if (cosSun < -1) {
      dayLenSec = 86400;
    } else if (cosSun <= 1) {
      dayLenSec = Math.acos(cosSun) * RAD2DEG * 480;
    }
    return {
      solarNoonMinUTC: solarNoonMinUTC,
      declRad: declRad,
      cosSun: cosSun,
      dayLenSec: dayLenSec,
    };
  }

  function computeSolarInfo(lat, lon, date, iana, use24h) {
    var d = date instanceof Date ? date : new Date(date || Date.now());
    var zoned = getZonedParts(d, iana);
    var utcMidnightMs = Date.UTC(zoned.year, zoned.month - 1, zoned.day, 0, 0, 0);
    var latRad = lat * DEG2RAD;

    var todayMetrics = calcDaySolarMetrics(utcMidnightMs, latRad, lon);
    var prevMetrics = calcDaySolarMetrics(utcMidnightMs - DAY_MS, latRad, lon);
    var solarNoonMinUTC = todayMetrics.solarNoonMinUTC;
    var declRad = todayMetrics.declRad;

    function calcHourAngle(zenithDeg) {
      var cosHA =
        Math.cos(zenithDeg * DEG2RAD) / (Math.cos(latRad) * Math.cos(declRad)) -
        Math.tan(latRad) * Math.tan(declRad);
      return cosHA;
    }

    var cosSun = todayMetrics.cosSun;
    var sunriseStr;
    var sunsetStr;
    var dayLengthStr;
    var dayLengthMin;
    var polarState = null;
    var sunriseAzimuth = "N/A";
    var sunsetAzimuth = "N/A";

    if (cosSun > 1) {
      polarState = "Polar Night";
      sunriseStr = "Polar Night";
      sunsetStr = "Polar Night";
      dayLengthMin = 0;
      dayLengthStr = "0h 00m";
    } else if (cosSun < -1) {
      polarState = "Midnight Sun";
      sunriseStr = "Midnight Sun";
      sunsetStr = "Midnight Sun";
      dayLengthMin = 1440;
      dayLengthStr = "24h 00m";
    } else {
      var haDeg = Math.acos(cosSun) * RAD2DEG;
      var sunriseMinUTC = solarNoonMinUTC - 4 * haDeg;
      var sunsetMinUTC = solarNoonMinUTC + 4 * haDeg;
      dayLengthMin = Math.round(8 * haDeg);
      dayLengthStr = formatDurationMinutes(dayLengthMin);
      sunriseStr = formatUtcDayMinutesInZone(utcMidnightMs, sunriseMinUTC, iana, use24h);
      sunsetStr = formatUtcDayMinutesInZone(utcMidnightMs, sunsetMinUTC, iana, use24h);

      var cosLat = Math.cos(latRad);
      if (Math.abs(cosLat) > 1e-6) {
        var cosAz =
          (Math.sin(declRad) - Math.sin(latRad) * Math.cos(90.833 * DEG2RAD)) /
          (cosLat * Math.sin(90.833 * DEG2RAD));
        var riseAzDeg = Math.acos(clamp(cosAz, -1, 1)) * RAD2DEG;
        var setAzDeg = (360 - riseAzDeg) % 360;
        sunriseAzimuth = formatCompassBearing(riseAzDeg);
        sunsetAzimuth = formatCompassBearing(setAzDeg);
      }
    }

    var dayLengthDeltaSec = Math.round(todayMetrics.dayLenSec - prevMetrics.dayLenSec);
    var dayLengthDeltaLabel =
      dayLengthDeltaSec > 0
        ? "+" + dayLengthDeltaSec + "s longer"
        : dayLengthDeltaSec < 0
        ? dayLengthDeltaSec + "s shorter"
        : "0s steady";

    var cosCivil = calcHourAngle(96.0);
    var civilDawnStr;
    var civilDuskStr;
    var duskCountdown;
    var nowMinFromUtcMidnight = (d.getTime() - utcMidnightMs) / 60000;

    if (cosCivil > 1) {
      civilDawnStr = "Polar Night";
      civilDuskStr = "Polar Night";
      duskCountdown = "Dark now";
    } else if (cosCivil < -1) {
      civilDawnStr = "Continuous Twilight";
      civilDuskStr = "Continuous Twilight";
      duskCountdown = "Before sunset";
    } else {
      var civilHaDeg = Math.acos(cosCivil) * RAD2DEG;
      var civilDawnMinUTC = solarNoonMinUTC - 4 * civilHaDeg;
      var civilDuskMinUTC = solarNoonMinUTC + 4 * civilHaDeg;
      civilDawnStr = formatUtcDayMinutesInZone(utcMidnightMs, civilDawnMinUTC, iana, use24h);
      civilDuskStr = formatUtcDayMinutesInZone(utcMidnightMs, civilDuskMinUTC, iana, use24h);

      if (nowMinFromUtcMidnight >= civilDawnMinUTC && nowMinFromUtcMidnight < civilDuskMinUTC) {
        var minsToDusk = civilDuskMinUTC - nowMinFromUtcMidnight;
        duskCountdown = minsToDusk < 1 ? "Gets dark in <1m" : "Gets dark in " + formatDurationMinutes(minsToDusk);
      } else {
        duskCountdown = "Dark now";
      }
    }

    var solarNoonStr = formatUtcDayMinutesInZone(utcMidnightMs, solarNoonMinUTC, iana, use24h);
    var solarNoonLocalMin = (((solarNoonMinUTC + zoned.offsetMinutes) % 1440) + 1440) % 1440;
    var solarDeltaMin = Math.round(720 - solarNoonLocalMin);
    var solarNoonDiffMin =
      solarDeltaMin === 0
        ? "Aligned with solar time"
        : solarDeltaMin > 0
        ? solarDeltaMin + "m behind solar time"
        : Math.abs(solarDeltaMin) + "m ahead of solar time";
    var solarDiffShort =
      (solarDeltaMin >= 0 ? "+" : "-") + Math.abs(solarDeltaMin) + "m";

    // Instantaneous solar altitude at the exact requested timestamp d
    var ephNow = calcSolarEphemeris(d.getTime() / DAY_MS + 2440587.5);
    var utcMinNow = d.getUTCHours() * 60 + d.getUTCMinutes() + d.getUTCSeconds() / 60;
    var trueSolarTime = ((utcMinNow + ephNow.eqTime + 4 * lon) % 1440 + 1440) % 1440;
    var haNowDeg = trueSolarTime / 4 < 0 ? trueSolarTime / 4 + 180 : trueSolarTime / 4 - 180;
    var cosZen =
      Math.sin(latRad) * Math.sin(ephNow.declRad) +
      Math.cos(latRad) * Math.cos(ephNow.declRad) * Math.cos(haNowDeg * DEG2RAD);
    var zenDeg = Math.acos(clamp(cosZen, -1, 1)) * RAD2DEG;
    var sunAltitudeDeg = Number((90 - zenDeg).toFixed(1));
    var isDaylight = sunAltitudeDeg > -0.833;
    var isoWeek = getIsoWeek(zoned.year, zoned.month, zoned.day);

    return {
      sunrise: sunriseStr,
      sunset: sunsetStr,
      solarNoon: solarNoonStr,
      dayLength: dayLengthStr,
      dayLengthMinutes: dayLengthMin,
      dayLengthDeltaSec: dayLengthDeltaSec,
      dayLengthDeltaLabel: dayLengthDeltaLabel,
      sunriseAzimuth: sunriseAzimuth,
      sunsetAzimuth: sunsetAzimuth,
      civilDawn: civilDawnStr,
      civilDusk: civilDuskStr,
      duskCountdown: duskCountdown,
      isoWeek: isoWeek,
      solarNoonDiffMin: solarNoonDiffMin,
      solarDiffShort: solarDiffShort,
      sunAltitudeDeg: sunAltitudeDeg,
      isDaylight: isDaylight,
      polarState: polarState,
    };
  }

  function computeLunarInfo(date) {
    var d = date instanceof Date ? date : new Date(date || Date.now());
    var synodicDays = 29.53058867;
    var epochNewMoonMs = Date.UTC(2000, 0, 6, 18, 14, 0);
    var daysSince = (d.getTime() - epochNewMoonMs) / DAY_MS;
    var ageDays = ((daysSince % synodicDays) + synodicDays) % synodicDays;
    var cycle = ageDays / synodicDays;
    var illuminationPct = Math.round(((1 - Math.cos(cycle * 2 * Math.PI)) / 2) * 100);
    var phaseName;
    if (cycle < 0.0625 || cycle >= 0.9375) {
      phaseName = "New Moon";
    } else if (cycle < 0.1875) {
      phaseName = "Waxing Crescent";
    } else if (cycle < 0.3125) {
      phaseName = "First Quarter";
    } else if (cycle < 0.4375) {
      phaseName = "Waxing Gibbous";
    } else if (cycle < 0.5625) {
      phaseName = "Full Moon";
    } else if (cycle < 0.6875) {
      phaseName = "Waning Gibbous";
    } else if (cycle < 0.8125) {
      phaseName = "Last Quarter";
    } else {
      phaseName = "Waning Crescent";
    }
    return {
      ageDays: Number(ageDays.toFixed(1)),
      phaseName: phaseName,
      illuminationPct: illuminationPct,
      label: phaseName + " (" + illuminationPct + "%)",
    };
  }

  function computeTerminatorPolygon(date) {
    var d = date instanceof Date ? date : new Date(date || Date.now());
    var eph = calcSolarEphemeris(d.getTime() / DAY_MS + 2440587.5);
    var utcMin = d.getUTCHours() * 60 + d.getUTCMinutes() + d.getUTCSeconds() / 60;
    var subLon = (720 - utcMin - eph.eqTime) / 4;
    while (subLon > 180) subLon -= 360;
    while (subLon < -180) subLon += 360;
    var subLat = eph.declDeg;

    var safeDecl = Math.abs(subLat) < 0.05 ? (subLat >= 0 ? 0.05 : -0.05) : subLat;
    var tanDecl = Math.tan(safeDecl * DEG2RAD);

    var coords = [];
    for (var lon = -180; lon <= 180; lon += 2) {
      var latTerm = Math.atan(-Math.cos((lon - subLon) * DEG2RAD) / tanDecl) * RAD2DEG;
      var x = ((lon + 180) / 360) * 1000;
      var y = ((90 - latTerm) / 180) * 500;
      coords.push(x.toFixed(1) + "," + y.toFixed(1));
    }

    // Close polygon over whichever pole is in darkness
    if (safeDecl > 0) {
      coords.push("1000,500");
      coords.push("0,500");
    } else {
      coords.push("1000,0");
      coords.push("0,0");
    }

    var sunX = Number((((subLon + 180) / 360) * 1000).toFixed(1));
    var sunY = Number((((90 - subLat) / 180) * 500).toFixed(1));

    return {
      subLat: Number(subLat.toFixed(2)),
      subLon: Number(subLon.toFixed(2)),
      sunX: sunX,
      sunY: sunY,
      points: coords.join(" "),
    };
  }

  function formatDiffFromLocal(targetOffsetMin, localOffsetMin) {
    var diff = Math.round(targetOffsetMin - localOffsetMin);
    if (diff === 0) {
      return "Same as local time";
    }
    var sign = diff > 0 ? "+" : "-";
    var abs = Math.abs(diff);
    var h = Math.floor(abs / 60);
    var m = abs % 60;
    var span = m === 0 ? h + "h" : h === 0 ? m + "m" : h + "h " + m + "m";
    return sign + span + (diff > 0 ? " ahead" : " behind");
  }

  function parseWorkweek(workweekStr) {
    var s = String(workweekStr || "Mon-Fri (09:00-17:30)");
    var match = s.match(/([A-Za-z]{3})-([A-Za-z]{3})\s*\((\d{2}):(\d{2})-(\d{2}):(\d{2})\)/);
    if (!match) {
      return {
        days: [1, 2, 3, 4, 5],
        startMin: 540,
        endMin: 1050,
      };
    }
    var startDay = WEEKDAY_ORDER[match[1]] !== undefined ? WEEKDAY_ORDER[match[1]] : 1;
    var endDay = WEEKDAY_ORDER[match[2]] !== undefined ? WEEKDAY_ORDER[match[2]] : 5;
    var days = [];
    var cur = startDay;
    for (var guard = 0; guard < 7; guard++) {
      days.push(cur);
      if (cur === endDay) break;
      cur = (cur + 1) % 7;
    }
    return {
      days: days,
      startMin: parseInt(match[3], 10) * 60 + parseInt(match[4], 10),
      endMin: parseInt(match[5], 10) * 60 + parseInt(match[6], 10),
    };
  }

  function getBusinessStatus(date, iana, workweekStr) {
    var d = date instanceof Date ? date : new Date(date || Date.now());
    var parts = getZonedParts(d, iana);
    var spec = parseWorkweek(workweekStr);
    var isWorkday = spec.days.indexOf(parts.weekdayIndex) !== -1;
    if (!isWorkday) {
      return {
        isOpen: false,
        state: "weekend",
        label: "Weekend",
        schedule: workweekStr || "Mon-Fri (09:00-17:30)",
      };
    }
    var nowMin = parts.hour * 60 + parts.minute;
    var isOpen = nowMin >= spec.startMin && nowMin < spec.endMin;
    return {
      isOpen: isOpen,
      state: isOpen ? "open" : "closed",
      label: isOpen ? "Business Hours" : "After Hours",
      schedule: workweekStr || "Mon-Fri (09:00-17:30)",
    };
  }

  function formatMinutesHHMM(min) {
    var norm = ((Math.round(min) % 1440) + 1440) % 1440;
    var h = Math.floor(norm / 60);
    var m = norm % 60;
    return pad2(h) + ":" + pad2(m);
  }

  function computeCallingOverlap(ianaA, ianaB, workweekA, workweekB, date) {
    var d = date instanceof Date ? date : new Date(date || Date.now());
    var partsA = getZonedParts(d, ianaA);
    var partsB = getZonedParts(d, ianaB);
    var specA = parseWorkweek(workweekA);
    var specB = parseWorkweek(workweekB);
    var diffAB = partsA.offsetMinutes - partsB.offsetMinutes;

    var sharedDays = 0;
    for (var i = 0; i < specA.days.length; i++) {
      if (specB.days.indexOf(specA.days[i]) !== -1) {
        sharedDays += 1;
      }
    }

    var bestMin = 0;
    var bestStartA = 0;
    var bestEndA = 0;
    var bestShift = 0;
    if (sharedDays > 0) {
      var shifts = [-1440, 0, 1440];
      for (var s = 0; s < shifts.length; s++) {
        var shift = shifts[s];
        var bStartInA = specB.startMin + diffAB + shift;
        var bEndInA = specB.endMin + diffAB + shift;
        var ovStart = Math.max(specA.startMin, bStartInA);
        var ovEnd = Math.min(specA.endMin, bEndInA);
        var span = ovEnd - ovStart;
        if (span > bestMin) {
          bestMin = span;
          bestStartA = ovStart;
          bestEndA = ovEnd;
          bestShift = shift;
        }
      }
    }

    if (bestMin <= 0) {
      return {
        hasOverlap: false,
        overlapMinutes: 0,
        overlapHours: 0,
        sharedWorkdays: sharedDays,
        windowA: null,
        windowB: null,
        summary: "No same-shift 9-to-5 overlap",
        diffMinutes: diffAB,
      };
    }

    var startB = bestStartA - diffAB - bestShift;
    var endB = bestEndA - diffAB - bestShift;
    var winA = formatMinutesHHMM(bestStartA) + "-" + formatMinutesHHMM(bestEndA) + " " + partsA.abbr;
    var winB = formatMinutesHHMM(startB) + "-" + formatMinutesHHMM(endB) + " " + partsB.abbr;

    return {
      hasOverlap: true,
      overlapMinutes: bestMin,
      overlapHours: Number((bestMin / 60).toFixed(2)),
      sharedWorkdays: sharedDays,
      windowA: winA,
      windowB: winB,
      summary: winA + " / " + winB,
      diffMinutes: diffAB,
    };
  }

  function searchLocations(query, list, limit) {
    var arr = Array.isArray(list) ? list : [];
    var maxResults = typeof limit === "number" && limit > 0 ? limit : 10;
    var q = String(query || "").trim().toLowerCase();
    if (!q) {
      return arr.slice(0, maxResults);
    }

    var scored = [];
    for (var i = 0; i < arr.length; i++) {
      var item = arr[i];
      var name = String(item.n || item.name || "").toLowerCase();
      var full = String(item.f || item.full_name || "").toLowerCase();
      var country = String(item.c || item.country || "").toLowerCase();
      var airport = String(item.ap || item.airport || "").toLowerCase();
      var iana = String(item.i || item.iana || "").toLowerCase();
      var kind = item.k || item.kind || "city";
      var aliases = item.al || item.aliases || [];

      var score = 0;
      if (name === q) {
        score = 1000;
      } else if (airport && airport !== "n/a" && airport === q) {
        score = 960;
      } else {
        for (var a = 0; a < aliases.length; a++) {
          var al = String(aliases[a] || "").toLowerCase();
          if (al === q) {
            score = Math.max(score, 940);
            break;
          }
          if (al.indexOf(q) === 0) {
            score = Math.max(score, 720);
          } else if (al.indexOf(q) !== -1) {
            score = Math.max(score, 320);
          }
        }
      }

      if (score < 850 && name.indexOf(q) === 0) {
        score = Math.max(score, 850);
      }
      if (score < 700 && airport && airport !== "n/a" && airport.indexOf(q) === 0) {
        score = Math.max(score, 700);
      }
      if (score < 620 && country.indexOf(q) === 0) {
        score = Math.max(score, 620);
      }
      if (score < 500 && name.indexOf(" " + q) !== -1) {
        score = Math.max(score, 500);
      }
      if (score < 420 && full.indexOf(q) !== -1) {
        score = Math.max(score, 420);
      }
      if (score < 220 && iana.indexOf(q) !== -1) {
        score = Math.max(score, 220);
      }

      if (score > 0) {
        var kindBoost = kind === "city" ? 15 : kind === "country" ? 10 : 5;
        scored.push({ item: item, score: score + kindBoost, len: name.length });
      }
    }

    scored.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      if (a.len !== b.len) return a.len - b.len;
      var an = String(a.item.n || a.item.name || "");
      var bn = String(b.item.n || b.item.name || "");
      return an.localeCompare(bn);
    });

    var out = [];
    for (var j = 0; j < scored.length && j < maxResults; j++) {
      out.push(scored[j].item);
    }
    return out;
  }

  var ClockEngine = {
    getZonedParts: getZonedParts,
    formatClockTime: formatClockTime,
    formatUtcOffset: formatUtcOffset,
    getIsoWeek: getIsoWeek,
    findNextDstTransition: findNextDstTransition,
    computeSolarInfo: computeSolarInfo,
    computeLunarInfo: computeLunarInfo,
    computeTerminatorPolygon: computeTerminatorPolygon,
    formatDiffFromLocal: formatDiffFromLocal,
    getBusinessStatus: getBusinessStatus,
    computeCallingOverlap: computeCallingOverlap,
    searchLocations: searchLocations,
  };

  root.ClockEngine = ClockEngine;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = ClockEngine;
  }
})(typeof globalThis !== "undefined" ? globalThis : window);

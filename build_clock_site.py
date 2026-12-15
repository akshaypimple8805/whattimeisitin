"""Static Site Generator for WhatTimeIsItIn (English-Only Global World Clock)."""
from __future__ import annotations

import hashlib
import html
import json
import math
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DATA_FILE = ROOT / "data" / "locations_db.json"
SITE_URL = "https://whattimeisitin.maharashtraboardsolutions.net"
SITE_NAME = "WhatTimeIsItIn"
CONTACT_EMAIL = "marathijosh143@gmail.com"
ADSENSE_PUB = "pub-9331729140178091"
BUILD_UTC = datetime.now(timezone.utc)
BUILD_DATE_ISO = BUILD_UTC.strftime("%Y-%m-%d")

DEFAULT_PINS = [
    "/time/new-york/",
    "/time/london/",
    "/time/dubai/",
    "/time/delhi/",
    "/time/tokyo/",
    "/time/sydney/",
]

REFERENCE_HUBS = [
    ("London", "Europe/London", "/time/london/"),
    ("New York", "America/New_York", "/time/new-york/"),
    ("Dubai", "Asia/Dubai", "/time/dubai/"),
    ("New Delhi", "Asia/Kolkata", "/time/delhi/"),
    ("Tokyo", "Asia/Tokyo", "/time/tokyo/"),
    ("Sydney", "Australia/Sydney", "/time/sydney/"),
]


def clean_prose(text: object) -> str:
    s = "" if text is None else str(text)
    s = s.replace("\u2014", ", ").replace("--", "-")
    return " ".join(s.split())


def esc(text: object) -> str:
    return html.escape(clean_prose(text), quote=True)


def sha8(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:8]


def format_offset(offset_min: int) -> str:
    sign = "+" if offset_min >= 0 else "-"
    a = abs(int(offset_min))
    return f"UTC{sign}{a // 60:02d}:{a % 60:02d}"


def format_delta(diff_min: int) -> str:
    if diff_min == 0:
        return "Same time"
    sign = "+" if diff_min > 0 else "-"
    a = abs(int(diff_min))
    hrs, mins = divmod(a, 60)
    parts = []
    if hrs:
        parts.append(f"{hrs}h")
    if mins:
        parts.append(f"{mins}m")
    direction = "ahead" if diff_min > 0 else "behind"
    return f"{sign}{' '.join(parts)} ({direction})"


def get_offset_minutes(iana: str, dt_utc: datetime) -> tuple[int, str, bool]:
    tz = ZoneInfo(iana)
    local_dt = dt_utc.astimezone(tz)
    off = local_dt.utcoffset() or timedelta(0)
    dst = local_dt.dst() or timedelta(0)
    abbr = local_dt.tzname() or "UTC"
    return int(off.total_seconds() // 60), abbr, dst.total_seconds() > 0


def find_next_dst(iana: str, dt_utc: datetime) -> dict:
    tz = ZoneInfo(iana)
    base_off = (dt_utc.astimezone(tz).utcoffset() or timedelta(0)).total_seconds()
    prev_dt = dt_utc
    for day in range(1, 367):
        probe = dt_utc + timedelta(days=day)
        probe_off = (probe.astimezone(tz).utcoffset() or timedelta(0)).total_seconds()
        if probe_off != base_off:
            lo = prev_dt
            hi = probe
            for _ in range(16):
                mid = lo + (hi - lo) / 2
                mid_off = (mid.astimezone(tz).utcoffset() or timedelta(0)).total_seconds()
                if mid_off == base_off:
                    lo = mid
                else:
                    hi = mid
            delta_min = int((probe_off - base_off) // 60)
            direction = "Spring Forward" if delta_min > 0 else "Fall Back"
            local_trans = hi.astimezone(tz)
            return {
                "has_transition": True,
                "date_str": local_trans.strftime("%Y-%m-%d %H:%M"),
                "direction": direction,
                "delta_min": delta_min,
            }
        prev_dt = probe
    return {"has_transition": False, "date_str": "None (Fixed Year-Round)", "direction": "None", "delta_min": 0}


def compute_solar_noaa(lat: float, lon: float, iana: str, dt_utc: datetime) -> dict:
    """NOAA Solar Equations computing Sunrise, Sunset, Solar Noon, Day Length, Altitude."""
    tz = ZoneInfo(iana)
    local_dt = dt_utc.astimezone(tz)
    doy = local_dt.timetuple().tm_yday
    off_hours = (local_dt.utcoffset() or timedelta(0)).total_seconds() / 3600.0

    # Fractional year gamma (radians)
    gamma = (2.0 * math.pi / 365.0) * (doy - 1 + (local_dt.hour - 12) / 24.0)
    eqtime = 229.18 * (
        0.000075
        + 0.001868 * math.cos(gamma)
        - 0.032077 * math.sin(gamma)
        - 0.014615 * math.cos(2 * gamma)
        - 0.040849 * math.sin(2 * gamma)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(gamma)
        + 0.070257 * math.sin(gamma)
        - 0.006758 * math.cos(2 * gamma)
        + 0.000907 * math.sin(2 * gamma)
        - 0.002697 * math.cos(3 * gamma)
        + 0.00148 * math.sin(3 * gamma)
    )

    lat_rad = math.radians(max(-89.8, min(89.8, lat)))
    zenith = math.radians(90.833)
    cos_ha = (math.cos(zenith) / (math.cos(lat_rad) * math.cos(decl))) - math.tan(lat_rad) * math.tan(decl)

    noon_min = 720.0 - 4.0 * lon - eqtime + off_hours * 60.0

    def fmt_min(m: float) -> str:
        m_mod = m % 1440.0
        hh = int(m_mod // 60)
        mm = int(round(m_mod % 60))
        if mm == 60:
            hh = (hh + 1) % 24
            mm = 0
        return f"{hh:02d}:{mm:02d}"

    # Sun altitude right now
    tst = (local_dt.hour * 60 + local_dt.minute + local_dt.second / 60.0) + eqtime + 4.0 * lon - 60.0 * off_hours
    ha_now = math.radians((tst / 4.0) - 180.0)
    sin_alt = math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl) * math.cos(ha_now)
    alt_deg = math.degrees(math.asin(max(-1.0, min(1.0, sin_alt))))

    if cos_ha > 1.0:
        return {
            "sunrise": "Polar Night",
            "sunset": "Polar Night",
            "solar_noon": fmt_min(noon_min),
            "day_length": "0h 00m",
            "altitude": f"{alt_deg:.1f} deg",
            "is_daylight": alt_deg > -0.833,
        }
    if cos_ha < -1.0:
        return {
            "sunrise": "Midnight Sun",
            "sunset": "Midnight Sun",
            "solar_noon": fmt_min(noon_min),
            "day_length": "24h 00m",
            "altitude": f"{alt_deg:.1f} deg",
            "is_daylight": True,
        }

    ha_deg = math.degrees(math.acos(cos_ha))
    sunrise_min = noon_min - 4.0 * ha_deg
    sunset_min = noon_min + 4.0 * ha_deg
    day_len_min = int(round(8.0 * ha_deg))
    return {
        "sunrise": fmt_min(sunrise_min),
        "sunset": fmt_min(sunset_min),
        "solar_noon": fmt_min(noon_min),
        "day_length": f"{day_len_min // 60}h {day_len_min % 60:02d}m",
        "altitude": f"{alt_deg:.1f} deg",
        "is_daylight": alt_deg > -0.833,
    }


def world_map_svg(focus_lat: float | None = None, focus_lon: float | None = None, focus_name: str = "") -> str:
    """Equirectangular vector continent paths on 1000x500 canvas (x=(lon+180)/360*1000, y=(90-lat)/180*500)."""
    pin_markup = ""
    if focus_lat is not None and focus_lon is not None:
        fx = round((focus_lon + 180.0) / 360.0 * 1000.0, 1)
        fy = round((90.0 - focus_lat) / 180.0 * 500.0, 1)
        pin_markup = (
            f'<g class="map-pin" data-city="{esc(focus_name)}">'
            f'<circle cx="{fx}" cy="{fy}" r="9" fill="#d97706" fill-opacity="0.28"/>'
            f'<circle cx="{fx}" cy="{fy}" r="4.5" fill="#d97706" stroke="#ffffff" stroke-width="1.5"/>'
            f"</g>"
        )

    return f"""<div id="world-map-wrap">
  <div class="map-head">
    <h3>Live Day and Night World Terminator Map</h3>
    <div class="map-legend">
      <span><span class="legend-dot" style="background:#f59e0b"></span>Solar Noon</span>
      <span><span class="legend-dot" style="background:#3730a3"></span>Tracked Clocks</span>
      <span><span class="legend-dot" style="background:#334155"></span>Night Shadow</span>
    </div>
  </div>
  <svg id="world-map-svg" viewBox="0 0 1000 500" role="img" aria-label="Interactive World Day and Night Terminator Map">
    <rect width="1000" height="500" class="map-ocean"/>
    <g class="map-grid">
      <line x1="0" y1="250" x2="1000" y2="250"/>
      <line x1="500" y1="0" x2="500" y2="500"/>
      <line x1="0" y1="125" x2="1000" y2="125"/>
      <line x1="0" y1="375" x2="1000" y2="375"/>
      <line x1="250" y1="0" x2="250" y2="500"/>
      <line x1="750" y1="0" x2="750" y2="500"/>
    </g>
    <g class="map-land">
      <!-- North America & Central America -->
      <path d="M 42 75 L 88 58 L 155 55 L 222 62 L 285 56 L 315 80 L 302 108 L 325 128 L 286 154 L 265 182 L 240 202 L 226 226 L 266 232 L 278 242 L 245 245 L 218 228 L 195 204 L 165 190 L 146 154 L 122 128 L 82 114 L 46 105 Z"/>
      <!-- Greenland -->
      <path d="M 326 22 L 408 16 L 434 38 L 405 72 L 368 88 L 344 74 L 330 48 Z"/>
      <!-- South America -->
      <path d="M 278 222 L 318 226 L 362 248 L 402 272 L 392 312 L 362 356 L 336 402 L 316 446 L 302 442 L 298 388 L 284 340 L 268 286 L 262 248 Z"/>
      <!-- UK & Ireland -->
      <path d="M 476 92 L 494 88 L 498 112 L 480 116 Z M 462 98 L 472 98 L 470 112 L 460 110 Z"/>
      <!-- Continental Europe -->
      <path d="M 478 148 L 484 126 L 512 110 L 526 80 L 560 56 L 604 54 L 614 88 L 584 114 L 598 136 L 578 152 L 548 156 L 534 146 L 512 152 L 488 152 Z"/>
      <!-- Africa & Madagascar -->
      <path d="M 454 162 L 492 154 L 542 162 L 588 174 L 614 206 L 642 222 L 622 258 L 604 298 L 582 346 L 556 346 L 540 310 L 534 268 L 512 244 L 466 228 L 448 198 Z M 622 302 L 634 298 L 628 332 L 616 330 Z"/>
      <!-- Asia & Middle East -->
      <path d="M 588 148 L 614 134 L 614 96 L 612 52 L 690 42 L 785 44 L 882 54 L 948 64 L 938 92 L 888 110 L 856 142 L 840 162 L 826 184 L 792 204 L 764 218 L 742 206 L 714 236 L 698 214 L 668 188 L 636 202 L 604 188 L 592 168 Z"/>
      <!-- Japan -->
      <path d="M 884 126 L 900 118 L 906 138 L 892 158 L 876 164 L 876 144 Z"/>
      <!-- Indonesia & Philippines -->
      <path d="M 768 238 L 792 244 L 802 260 L 774 262 Z M 812 240 L 834 236 L 832 258 L 810 256 Z M 840 206 L 852 204 L 856 226 L 842 226 Z M 860 258 L 896 266 L 894 282 L 858 272 Z"/>
      <!-- Australia -->
      <path d="M 818 320 L 866 296 L 904 302 L 926 336 L 914 374 L 878 386 L 840 374 L 812 356 Z"/>
      <!-- New Zealand -->
      <path d="M 966 374 L 978 368 L 976 394 L 958 408 L 952 396 Z"/>
    </g>
    <polygon id="terminator-night" class="map-night" points=""/>
    <g id="sun-marker"></g>
    <g id="map-pins-layer">{pin_markup}</g>
  </svg>
  <div id="map-tooltip" class="map-tooltip" hidden></div>
</div>"""


def render_head(
    title: str,
    desc: str,
    canonical: str,
    css_hash: str,
    json_ld_graph: list[dict],
) -> str:
    graph_json = json.dumps({"@context": "https://schema.org", "@graph": json_ld_graph}, ensure_ascii=False)
    graph_json = clean_prose(graph_json)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="day">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="google-site-verification" content="oMStCj0zk7dWoqtt4HiTJuTRxqi1zZ3og45bGlebfhA">
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}">
  <link rel="canonical" href="{esc(canonical)}">
  <meta property="og:type" content="website">
  <meta property="og:site_name" content="{SITE_NAME}">
  <meta property="og:title" content="{esc(title)}">
  <meta property="og:description" content="{esc(desc)}">
  <meta property="og:url" content="{esc(canonical)}">
  <meta property="og:image" content="{SITE_URL}/assets/img/og-image.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{esc(title)}">
  <meta name="twitter:description" content="{esc(desc)}">
  <meta name="twitter:image" content="{SITE_URL}/assets/img/og-image.png">
  <meta name="theme-color" content="#3730a3">
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="icon" type="image/svg+xml" href="/assets/img/icon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32x32.png">
  <link rel="icon" type="image/png" sizes="16x16" href="/assets/img/favicon-16x16.png">
  <link rel="apple-touch-icon" sizes="180x180" href="/assets/img/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <script>try{{var t=localStorage.getItem("wti_theme_v1");if(t==="night")document.documentElement.setAttribute("data-theme","night");}}catch(e){{}}</script>
  <link rel="stylesheet" href="/assets/css/styles.css?v={css_hash}">
  <script type="application/ld+json">{graph_json}</script>
</head>"""


def render_header(active_nav: str = "home") -> str:
    def cur(key: str) -> str:
        return ' aria-current="page"' if active_nav == key else ""

    logo_svg = (
        '<svg viewBox="0 0 64 64" width="30" height="30" fill="none" aria-hidden="true">'
        '<rect x="4" y="4" width="56" height="56" rx="14" fill="#3730a3"/>'
        '<circle cx="32" cy="32" r="19" stroke="#ffffff" stroke-opacity="0.3" stroke-width="2"/>'
        '<ellipse cx="32" cy="32" rx="9" ry="19" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.5"/>'
        '<path d="M 32 13 A 19 19 0 0 1 51 32" stroke="#fbbf24" stroke-width="3" stroke-linecap="round"/>'
        '<line x1="32" y1="32" x2="32" y2="18" stroke="#ffffff" stroke-width="3" stroke-linecap="round"/>'
        '<line x1="32" y1="32" x2="43" y2="37" stroke="#fbbf24" stroke-width="2.8" stroke-linecap="round"/>'
        '<circle cx="32" cy="32" r="3" fill="#fbbf24"/>'
        "</svg>"
    )
    return f"""<header class="site-header" id="site-header">
  <div class="container header-inner">
    <a href="/" class="brand">{logo_svg}<span>{SITE_NAME}</span></a>
    <nav class="main-nav" id="main-nav" aria-label="Primary navigation">
      <a href="/"{cur("home")}>World Clock</a>
      <a href="/countries/"{cur("countries")}>Countries</a>
      <a href="/cities/"{cur("cities")}>Cities</a>
      <a href="/about/"{cur("about")}>About</a>
    </nav>
    <div class="header-actions">
      <button type="button" class="btn-start" id="nav-start-btn">Start</button>
      <button type="button" class="btn-icon" id="theme-toggle" aria-label="Toggle day or night theme">
        <svg id="icon-sun" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" hidden><circle cx="12" cy="12" r="5"/><path d="M12 1v2M12 21v2M4.22 4.22l1.42 1.42M18.36 18.36l1.42 1.42M1 12h2M21 12h2M4.22 19.78l1.42-1.42M18.36 5.64l1.42-1.42"/></svg>
        <svg id="icon-moon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        <span id="theme-label">Night</span>
      </button>
      <button type="button" class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-controls="main-nav" aria-label="Menu">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
      </button>
    </div>
  </div>
</header>"""


def render_footer(hashes: dict[str, str], include_data: bool = True) -> str:
    scripts = []
    if include_data:
        scripts.append(f'<script src="/assets/js/locations-data.js?v={hashes["locations-data.js"]}" defer></script>')
    scripts.append(f'<script src="/assets/js/clock-engine.js?v={hashes["clock-engine.js"]}" defer></script>')
    scripts.append(f'<script src="/assets/js/clock-ui.js?v={hashes["clock-ui.js"]}" defer></script>')
    sw_reg = '<script>if("serviceWorker"in navigator){window.addEventListener("load",function(){navigator.serviceWorker.register("/sw.js").catch(function(){});});}</script>'
    return f"""<footer class="site-footer">
  <div class="container footer-grid">
    <div>&copy; 2026 {SITE_NAME}. Developed by <a href="https://akshaypimple8805.github.io/" rel="noopener">Akshay Pimple</a>.</div>
    <nav class="footer-links" aria-label="Footer navigation">
      <a href="/countries/">All Countries</a>
      <a href="/cities/">All Cities</a>
      <a href="/about/">About</a>
      <a href="/contact/">Contact</a>
      <a href="/privacy-policy/">Privacy Policy</a>
      <a href="/disclaimer/">Disclaimer</a>
      <a href="/terms/">Terms</a>
    </nav>
  </div>
</footer>
{"".join(scripts)}
{sw_reg}
</body>
</html>"""


def render_workbench_bar(placeholder: str = "Search any city, state, country, or airport code (e.g. London, NYC, Dubai, Tokyo)...") -> str:
    return f"""  <div class="workbench-toolbar">
    <div id="search-wrap">
      <div class="search-input-box">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <label for="city-search-input" class="sr-only">Search city or country clock</label>
        <input type="search" id="city-search-input" autocomplete="off" placeholder="{esc(placeholder)}">
      </div>
      <div id="search-results" role="listbox" aria-label="Matching locations" hidden></div>
    </div>
    <div class="display-controls">
      <div class="segmented" id="format-toggle" role="group" aria-label="Clock format">
        <button type="button" data-format="12">12h</button>
        <button type="button" data-format="24" class="is-active" aria-pressed="true">24h</button>
      </div>
      <button type="button" class="pill-toggle" id="toggle-seconds" aria-pressed="true">Seconds: On</button>
    </div>
  </div>
  <div class="scrubber-bar">
    <label class="scrubber-label" for="time-scrubber">Time Scrubber (-12h to +12h)</label>
    <input type="range" id="time-scrubber" min="-720" max="720" step="15" value="0">
    <span class="scrubber-readout" id="scrubber-readout">Live Now</span>
    <button type="button" class="btn-secondary" id="scrubber-reset">Live Sync</button>
  </div>"""


def build_homepage(locations: list[dict], loc_by_url: dict[str, dict], hashes: dict[str, str]) -> str:
    home_faqs = [
        (
            "How accurate is the live world clock on WhatTimeIsItIn?",
            "Every digital clock ticks directly from your device clock paired with your browser Internationalization API (Intl.DateTimeFormat) and the official IANA Time Zone Database. Time offsets, abbreviations, and Daylight Saving rules update automatically in real time with zero server lag."
        ),
        (
            "What is the difference between UTC and GMT?",
            "UTC (Coordinated Universal Time) is the atomic time standard used to synchronize civil clocks across the globe, whereas GMT (Greenwich Mean Time) is a time zone used in the United Kingdom and parts of West Africa during standard winter months. For everyday world clock checks, both share the zero-hour reference offset."
        ),
        (
            "Which country has the most time zones in the world?",
            "France has the most total time zones at 12 (spanning mainland France plus overseas territories across the Atlantic, Indian, and Pacific oceans). Excluding overseas territories, Russia spans 11 contiguous time zones from Kaliningrad (UTC+02:00) to Kamchatka (UTC+12:00)."
        ),
        (
            "Why does China use only one time zone?",
            "Although China spans roughly 60 degrees of longitude across five geographical zones, the government standardized the entire nation onto China Standard Time (UTC+08:00, centered on Beijing) in 1949 to simplify rail schedules, broadcasts, and national administration."
        ),
        (
            "How does the Time Scrubber work across pinned cities?",
            "Dragging the Time Scrubber shifts every clock card, multi-zone panel, and the Day/Night terminator shadow map forward or backward up to 12 hours in 15-minute increments. Click Live Sync anytime to snap all clocks back to the current second."
        ),
        (
            "Why do some countries use half-hour or 45-minute offsets?",
            "Several nations align civil noon closer to their central solar meridian rather than strict 15-degree hourly boundaries. India (UTC+05:30), Iran (UTC+03:30), Myanmar (UTC+06:30), central Australia (UTC+09:30), and Nepal (UTC+05:45) are prominent examples."
        ),
        (
            "Do Hawaii and Arizona observe Daylight Saving Time?",
            "No. Hawaii (HST, UTC-10:00) and almost all of Arizona (MST, UTC-07:00) remain on standard time year-round. Only the Navajo Nation within northeastern Arizona observes Daylight Saving Time alongside neighboring states."
        ),
        (
            "How are sunrise and sunset times calculated for each city?",
            "Each location page runs NOAA solar geometry formulas against the city's latitude, longitude, and calendar day of year. Results include sunrise, sunset, solar noon, total day length, and live solar altitude in degrees without external API calls."
        ),
        (
            "Can I pin my own custom list of global cities?",
            "Yes. Use the search bar to find any city, state, or country and click Pin to add it to your personal board. Your pinned list, 12h or 24h format preference, and Day or Night theme stay saved locally in your browser."
        ),
        (
            "Does WhatTimeIsItIn track or upload my location?",
            "No. All clock ticks, timezone offset calculations, solar twilight estimates, and search queries run entirely inside your browser using local JavaScript. No personal location coordinates or browsing history are sent to a remote server."
        ),
    ]

    # Pre-render 6 default pinned cards for zero-CLS SSR
    pin_cards_html = []
    for purl in DEFAULT_PINS:
        item = loc_by_url.get(purl)
        if not item:
            continue
        off_min, abbr, is_dst = get_offset_minutes(item["iana"], BUILD_UTC)
        local_dt = BUILD_UTC.astimezone(ZoneInfo(item["iana"]))
        sol = compute_solar_noaa(item["lat"], item["lon"], item["iana"], BUILD_UTC)
        day_cls = "badge-day" if sol["is_daylight"] else "badge-night"
        day_lbl = "Daylight" if sol["is_daylight"] else "Night"
        pin_cards_html.append(
            f'<article class="pin-card" data-pin-url="{esc(item["url"])}" data-iana="{esc(item["iana"])}" data-lat="{item["lat"]}" data-lon="{item["lon"]}">'
            f'<div class="pin-card-top">'
            f'<div><a href="{esc(item["url"])}" class="pin-card-name">{esc(item["name"])}</a>'
            f'<div class="pin-card-sub">{esc(item["country"])} ({esc(abbr)})</div></div>'
            f'<button type="button" class="pin-remove" data-remove-pin="{esc(item["url"])}" aria-label="Remove {esc(item["name"])}">&times;</button>'
            f"</div>"
            f'<div class="digital-readout digital-md pin-time">{local_dt.strftime("%H:%M:%S")}</div>'
            f'<div class="pin-card-sub pin-date">{local_dt.strftime("%a, %b %d, %Y")}</div>'
            f'<div class="badge-row">'
            f'<span class="badge">{format_offset(off_min)}</span>'
            f'<span class="badge {day_cls} pin-day-badge">{day_lbl}</span>'
            f'<span class="badge badge-accent pin-delta">Live</span>'
            f"</div>"
            f"</article>"
        )

    top_countries = [loc for loc in locations if loc["kind"] == "country"][:12]
    top_cities = [loc for loc in locations if loc["kind"] == "city"][:14]
    country_chips = "".join(
        f'<a class="chip-link" href="{esc(c["url"])}">{esc(c["name"])}</a>' for c in top_countries
    )
    city_chips = "".join(
        f'<a class="chip-link" href="{esc(c["url"])}">{esc(c["name"])}</a>' for c in top_cities
    )

    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in home_faqs
    )

    utc_str = BUILD_UTC.strftime("%H:%M:%S")
    utc_date = BUILD_UTC.strftime("%A, %B %d, %Y")

    json_graph = [
        {
            "@type": "WebSite",
            "@id": f"{SITE_URL}/#website",
            "url": f"{SITE_URL}/",
            "name": SITE_NAME,
            "description": "Live world clock with seconds, interactive day/night map, and local time across 220+ global cities, states, and countries.",
            "potentialAction": {
                "@type": "SearchAction",
                "target": f"{SITE_URL}/cities/?q={{search_term_string}}",
                "query-input": "required name=search_term_string",
            },
        },
        {
            "@type": "WebApplication",
            "name": f"{SITE_NAME} Live World Clock",
            "url": f"{SITE_URL}/",
            "applicationCategory": "UtilitiesApplication",
            "operatingSystem": "All",
            "browserRequirements": "Requires JavaScript",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "featureList": [
                "Live atomic-synced digital world clock with seconds",
                "Interactive -12h to +12h time scrubber across all pinned cities",
                "Real-time SVG world day and night terminator map",
                "Instant search across 220+ countries, regions, and global cities",
                "NOAA solar sunrise, sunset, and DST transition tracking",
            ],
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"}
            ],
        },
        {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in home_faqs
            ],
        },
    ]

    title = "What Time Is It Right Now? Live World Clock With Seconds & Map"
    desc = "Check what time it is right now in 220+ cities, US states, and countries. Live world clock with seconds, 12h/24h switch, time scrubber, sunrise data, and day/night map."

    head = render_head(title, desc, f"{SITE_URL}/", hashes["styles.css"], json_graph)
    header = render_header("home")
    footer = render_footer(hashes, include_data=True)

    return f"""{head}
<body>
{header}
<main class="container">
  <section class="hero-header">
    <h1>What Time Is It Right Now Around the World?</h1>
    <p class="hero-sub">Check live local time with ticking seconds across {len(locations)} countries, multi-zone regions, and global cities. Pin your own board, scrub any hour ahead or behind, and inspect real-time daylight across the globe.</p>
  </section>

  <section id="clock-workbench" data-page-kind="home">
{render_workbench_bar()}

    <div class="dual-clock-strip">
      <div class="card">
        <div class="clock-eyebrow">Your Local Reference Clock</div>
        <div class="digital-readout digital-lg" id="visitor-clock-time">{utc_str}</div>
        <div class="pin-card-sub" id="visitor-clock-date">{utc_date}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="visitor-clock-tz">Detecting local zone...</span>
        </div>
      </div>
      <div class="card">
        <div class="clock-eyebrow">Coordinated Universal Time (UTC)</div>
        <div class="digital-readout digital-lg" id="utc-clock-time">{utc_str}</div>
        <div class="pin-card-sub" id="utc-clock-date">{utc_date}</div>
        <div class="badge-row">
          <span class="badge">UTC+00:00</span>
          <span class="badge badge-solar">Prime Meridian Reference</span>
        </div>
      </div>
    </div>

    <div class="section-head-row">
      <h2>Pinned World Clocks</h2>
      <button type="button" class="btn-secondary" id="btn-reset-pins">Reset Default 6</button>
    </div>
    <div id="pinned-clocks-grid">
      {"".join(pin_cards_html)}
    </div>

    {world_map_svg()}

    <div class="card">
      <div class="section-head-row" style="margin-top:0">
        <h3>Quick Jump to Popular Countries &amp; Cities</h3>
        <div><a href="/countries/">Browse All Countries &rarr;</a> &nbsp; <a href="/cities/">Browse All Cities &rarr;</a></div>
      </div>
      <div class="quick-chips">{country_chips}</div>
      <div class="quick-chips">{city_chips}</div>
    </div>
  </section>

  <article class="content-section">
    <h2>What Time Is It Right Now Across Every Time Zone</h2>
    <p>Global civil time runs on a shared 24-hour reference anchored to Coordinated Universal Time (UTC). Instead of forcing noon everywhere to match the same wall-clock digit, Earth is divided into standardized longitudinal offsets from UTC-12:00 across the central Pacific to UTC+14:00 in Kiribati's Line Islands. When someone asks what time it is in London, New York, Dubai, or Tokyo right now, the answer depends on two factors: the destination's permanent base meridian offset and whether seasonal Daylight Saving Time (DST) is active on today's calendar date.</p>
    <p>Every digital clock on {SITE_NAME} reads directly from your device hardware clock and formats each city through the IANA Time Zone Database (often called the tzdb or Olson database). Because all formatting runs locally inside your browser without round-trip server queries, ticking seconds stay synchronized across multiple continents simultaneously, even when you drag the interactive Time Scrubber forward or backward to preview a call tomorrow morning.</p>

    <div class="insight-box">
      <strong>100% Client-Side Precision:</strong> Searching, pinning cities, switching between 12-hour and 24-hour notation, and inspecting daylight boundaries happen entirely inside your browser. Zero tracking cookies or geolocation prompts are required.
    </div>

    <h2>How Coordinated Universal Time and Meridian Offsets Work</h2>
    <p>Earth rotates 360 degrees on its axis every 24 hours, which equals 15 degrees of longitude per hour (or 1 degree every 4 minutes). Prior to the late nineteenth century, every town kept its own local solar noon by observing when the sun crossed its local meridian. That system broke down once railways and telegraphs linked cities hundreds of miles apart.</p>
    <p>At the 1884 International Meridian Conference, nations adopted the Greenwich Prime Meridian (0 degrees longitude) as the starting line for global longitude and timekeeping. Today, atomic clocks distributed across international metrology laboratories maintain International Atomic Time (TAI), and Coordinated Universal Time adds occasional leap seconds to keep civil midnight aligned with Earth's rotation.</p>

    <h3>Standard Hourly, Half-Hour, and Quarter-Hour Offsets</h3>
    <p>Most sovereign nations adopt whole-hour multiples of 15 degrees from Greenwich. However, political borders, geography, and domestic commerce frequently justify non-integer offsets. India spans nearly 30 degrees of longitude from Gujarat to Arunachal Pradesh and maintains a single national offset of UTC+05:30 centered near Prayagraj (82.5 degrees East). Nepal sits slightly farther east and uses UTC+05:45, making it one of only three territories worldwide with a 45-minute offset alongside the Chatham Islands (UTC+12:45) and Eucla in Western Australia (UTC+08:45).</p>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Global Hub</th>
            <th>IANA Identifier</th>
            <th>Standard Offset</th>
            <th>DST Offset</th>
            <th>Typical Workweek</th>
          </tr>
        </thead>
        <tbody>
          <tr><td><a href="/time/london/">London, UK</a></td><td>Europe/London</td><td>UTC+00:00 (GMT)</td><td>UTC+01:00 (BST)</td><td>Mon-Fri (09:00-17:30)</td></tr>
          <tr><td><a href="/time/new-york/">New York, US</a></td><td>America/New_York</td><td>UTC-05:00 (EST)</td><td>UTC-04:00 (EDT)</td><td>Mon-Fri (09:00-17:30)</td></tr>
          <tr><td><a href="/time/los-angeles/">Los Angeles, US</a></td><td>America/Los_Angeles</td><td>UTC-08:00 (PST)</td><td>UTC-07:00 (PDT)</td><td>Mon-Fri (09:00-17:30)</td></tr>
          <tr><td><a href="/time/dubai/">Dubai, UAE</a></td><td>Asia/Dubai</td><td>UTC+04:00 (GST)</td><td>None (Fixed)</td><td>Mon-Fri (08:30-17:30)</td></tr>
          <tr><td><a href="/time/delhi/">New Delhi, India</a></td><td>Asia/Kolkata</td><td>UTC+05:30 (IST)</td><td>None (Fixed)</td><td>Mon-Fri (09:30-18:00)</td></tr>
          <tr><td><a href="/time/singapore/">Singapore</a></td><td>Asia/Singapore</td><td>UTC+08:00 (SGT)</td><td>None (Fixed)</td><td>Mon-Fri (09:00-18:00)</td></tr>
          <tr><td><a href="/time/tokyo/">Tokyo, Japan</a></td><td>Asia/Tokyo</td><td>UTC+09:00 (JST)</td><td>None (Fixed)</td><td>Mon-Fri (09:00-18:00)</td></tr>
          <tr><td><a href="/time/sydney/">Sydney, Australia</a></td><td>Australia/Sydney</td><td>UTC+10:00 (AEST)</td><td>UTC+11:00 (AEDT)</td><td>Mon-Fri (09:00-17:30)</td></tr>
        </tbody>
      </table>
    </div>

    <h3>Why Political Boundaries Bend Time Zone Lines</h3>
    <p>Looking at a world time zone map reveals dramatic zigzags rather than straight vertical stripes. Spain sits geometrically above the United Kingdom and Portugal near the Prime Meridian, yet keeps Central European Time (UTC+01:00 / UTC+02:00) in alignment with France and Germany. China stretches across five theoretical solar bands yet keeps UTC+08:00 nationwide so domestic schedules never split. Conversely, Russia spans 11 contiguous zones across Eurasia, and Australia maintains three main zones where Queensland stays on UTC+10:00 year-round while New South Wales shifts to UTC+11:00 in summer.</p>

    <h2>Daylight Saving Time Rules Around the World</h2>
    <p>Daylight Saving Time shifts local wall clocks forward by 60 minutes during warmer months so evening daylight lasts later after work. Roughly 40% of countries observe DST today, concentrated in North America, Europe, and temperate parts of Australia, New Zealand, and Chile. Equatorial and tropical nations experience nearly uniform 12-hour days all year, so shifting clocks offers zero daylight advantage.</p>
    <p>The tricky pitfall for international callers is that Northern and Southern hemispheres run on opposite seasons, and even Northern Hemisphere allies switch clocks on different weekends. The United States and Canada spring forward on the second Sunday in March and fall back on the first Sunday in November. The European Union and the United Kingdom switch later in spring (the last Sunday of March) and earlier in autumn (the last Sunday of October). During those two gap weeks in March and late October, the time difference between New York and London shrinks temporarily from 5 hours to 4 hours.</p>

    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Region</th>
            <th>Spring Forward Rule</th>
            <th>Fall Back Rule</th>
            <th>Notable Non-DST Exceptions</th>
          </tr>
        </thead>
        <tbody>
          <tr><td><a href="/time/united-states/">United States</a> &amp; <a href="/time/canada/">Canada</a></td><td>2nd Sunday in March (02:00 local)</td><td>1st Sunday in November (02:00 local)</td><td>Hawaii, most of Arizona, Saskatchewan, Yukon</td></tr>
          <tr><td><a href="/time/united-kingdom/">UK</a> &amp; <a href="/time/germany/">European Union</a></td><td>Last Sunday in March (01:00 UTC)</td><td>Last Sunday in October (01:00 UTC)</td><td>Iceland, Belarus, Russia, Turkey</td></tr>
          <tr><td><a href="/time/australia/">Australia</a></td><td>1st Sunday in October (02:00 AEST)</td><td>1st Sunday in April (03:00 AEDT)</td><td>Queensland, Western Australia, Northern Territory</td></tr>
          <tr><td><a href="/time/new-zealand/">New Zealand</a></td><td>Last Sunday in September (02:00 NZST)</td><td>1st Sunday in April (03:00 NZDT)</td><td>None on mainland (Chatham Islands shift +45m offset)</td></tr>
          <tr><td><a href="/time/mexico/">Mexico</a></td><td>Abolished nationwide in 2022</td><td>No seasonal change</td><td>Northern border municipalities match US DST dates</td></tr>
        </tbody>
      </table>
    </div>

    <h2>Practical Global Calling and Business Overlap Windows</h2>
    <p>Finding a clean calling window across oceans comes down to identifying shared waking hours and local business schedules. Every location page on {SITE_NAME} computes live local business-hours status (respecting regional Mon-Fri schedules as well as Sun-Thu workweeks in Gulf nations such as Qatar and Saudi Arabia) alongside an international time-difference comparison matrix.</p>
    <ul>
      <li><strong>Transatlantic Corridor (New York to London &amp; Europe):</strong> New York (UTC-05:00) and London (UTC+00:00) share five full overlapping office hours every weekday between 09:00 and 12:00 EST (14:00 to 17:00 GMT). Central European hubs like <a href="/time/paris/">Paris</a>, <a href="/time/berlin/">Berlin</a>, and <a href="/time/zurich/">Zurich</a> sit one hour ahead of London, making 09:00 to 11:30 EST ideal.</li>
      <li><strong>Europe to Middle East &amp; India:</strong> <a href="/time/dubai/">Dubai</a> (UTC+04:00) and <a href="/time/delhi/">New Delhi</a> (UTC+05:30) align smoothly with European mornings. When London opens at 09:00 GMT, it is 13:00 in Dubai and 14:30 in India, offering four to five hours of same-day collaboration.</li>
      <li><strong>India to East Asia &amp; Australia:</strong> Mumbai and Bengaluru sit 3.5 hours behind <a href="/time/tokyo/">Tokyo</a> and 2.5 hours behind <a href="/time/singapore/">Singapore</a>, giving teams virtually an entire shared workday. Connecting <a href="/time/sydney/">Sydney</a> with <a href="/time/san-francisco/">San Francisco</a> works best late afternoon US Pacific time (16:00 PST equals 11:00 AEDT the next morning in Sydney).</li>
      <li><strong>Three-Continent All-Hands Calls:</strong> Connecting San Francisco, London, and Singapore simultaneously has no normal 9-to-5 overlap. The fairest compromise window sits at 08:00 PST / 16:00 GMT / 00:00 SGT, or rotating early-morning Asia calls at 17:00 PST / 01:00 GMT / 09:00 SGT.</li>
    </ul>

    <h3>Solar Noon, Civil Twilight, and the Day/Night Terminator</h3>
    <p>Notice on the live World Terminator Map above how the shadow boundary curves gently into a sine wave rather than a straight vertical line. Because Earth's rotational axis tilts 23.44 degrees relative to its orbital plane around the Sun, the subsolar latitude shifts between the Tropic of Cancer in June and the Tropic of Capricorn in December. During June, northern cities such as <a href="/time/london/">London</a>, <a href="/time/dublin/">Dublin</a>, and <a href="/time/reykjavik/">Reykjavik</a> enjoy long northern summer twilight extending past 21:30, while southern cities like <a href="/time/melbourne/">Melbourne</a> and <a href="/time/auckland/">Auckland</a> experience shorter winter afternoons. Use the Time Scrubber slider above to watch the terminator curve glide westward across the continents in 15-minute steps.</p>

    <h2>Worked Longitude Math, Aviation Zulu Time, and the International Date Line</h2>
    <p>You can estimate any city's solar offset directly from its longitude using a simple formula: divide geographic longitude in degrees by 15 to get approximate hours from the Prime Meridian. For example, <a href="/time/tokyo/">Tokyo</a> sits near 139.69 degrees East; dividing 139.69 by 15 yields +9.31 hours, which matches Japan Standard Time (UTC+09:00) within 19 minutes of true solar noon. Meanwhile, <a href="/time/new-york/">New York</a> lies at 74.01 degrees West; dividing -74.01 by 15 gives -4.93 hours, matching Eastern Standard Time (UTC-05:00) within 4 minutes.</p>
    <p>In aviation, maritime navigation, and meteorological telemetry, operators avoid confusion across regional borders by logging every timestamp in <strong>Zulu Time (Z)</strong>, the NATO phonetic name for UTC+00:00. Single-letter military and nautical time letters step eastward from Alpha (+1) through Mike (+12, skipping Juliet for local time) and westward from November (-1) through Yankee (-12), keeping flight plans unambiguous regardless of which country an aircraft flies over.</p>

    <h3>Crossing the International Date Line</h3>
    <p>Opposite the Greenwich Prime Meridian near 180 degrees longitude runs the International Date Line across the Pacific Ocean. Traveling westward from <a href="/time/honolulu/">Honolulu</a> (UTC-10:00) or <a href="/time/los-angeles/">Los Angeles</a> (UTC-08:00) toward <a href="/time/tokyo/">Tokyo</a> (UTC+09:00) or <a href="/time/sydney/">Sydney</a> (UTC+10:00) advances your calendar by one full day upon crossing the line. Conversely, flying eastward from <a href="/time/auckland/">Auckland</a> (UTC+12:00) toward California repeats the same calendar date, often letting passengers land before the local clock hour they departed.</p>
    <p>Rather than running along a rigid straight meridian, the International Date Line bends around <a href="/time/fiji/">Fiji</a>, Tonga, Samoa, and Kiribati so island nations share the same calendar day as their major Pacific trading partners. Kiribati's eastern Line Islands sit at UTC+14:00, creating a 26-hour spread between the earliest inhabited zone on Earth (UTC+14:00) and Baker or Howland Island (UTC-12:00) just across the boundary.</p>

    <h3>How Multi-Zone Countries Coordinate Domestic Schedules</h3>
    <p>Large nations spanning wide longitudes face a choice between a single unified clock and multiple regional zones. The <a href="/time/united-states/">United States</a> (6 primary zones from Eastern to Hawaii-Aleutian), <a href="/time/canada/">Canada</a> (6 zones including Newfoundland's half-hour UTC-03:30), <a href="/time/australia/">Australia</a> (3 mainland zones), <a href="/time/brazil/">Brazil</a> (4 zones), and <a href="/time/russia/">Russia</a> (11 zones) assign distinct regional clocks so morning daylight aligns with local school and office commutes. On any multi-zone country page across {SITE_NAME}, every official zone renders side-by-side in a synchronized live grid so you never mistake Sydney time for Perth or Miami time for San Francisco.</p>

    <h2>World Clock Frequently Asked Questions</h2>
    <div class="faq-list">
      {faq_html}
    </div>
  </article>

  <section class="content-section">
    <h2>Verification Methodology &amp; Editorial Independence</h2>
    <p><strong>{SITE_NAME}</strong> is engineered and maintained by <a href="https://akshaypimple8805.github.io/" rel="noopener">Akshay Pimple</a> as an open, ad-supported utility for travelers, remote teams, and aviation or dispatch coordinators. All {len(locations)} country, regional, and city datasets are cross-checked against IANA tzdb zone definitions, ISO 3166 country metadata, and NOAA solar equations.</p>
    <p class="pin-card-sub">Last updated: {BUILD_DATE_ISO} &middot; Need a correction or new city added? Visit our <a href="/contact/">Contact page</a>.</p>
  </section>
</main>
{footer}"""


def build_directory_page(
    kind_mode: str,
    locations: list[dict],
    hashes: dict[str, str],
) -> str:
    if kind_mode == "countries":
        items = [loc for loc in locations if loc["kind"] in ("country", "region")]
        title = "World Clock by Country & Region: Live Local Time Directory"
        desc = f"Browse live local time across {len(items)} countries and multi-zone regions worldwide. Filter by continent or search instantly."
        h1 = "World Clock Directory by Country and Region"
        sub = f"Select any of the {len(items)} sovereign countries and multi-zone states below to view live ticking clocks, regional zones, sunrise data, and DST schedules."
        canon = f"{SITE_URL}/countries/"
        crumb_name = "Countries"
        nav_key = "countries"
    else:
        items = [loc for loc in locations if loc["kind"] == "city"]
        title = "World Clock by Major Global City: Live Local Time Index"
        desc = f"Check current local time in {len(items)} major global cities grouped by continent. Live ticking clocks, airport codes, and UTC offsets."
        h1 = "World Clock Directory by Major Global City"
        sub = f"Explore live local time, solar daylight, and international offsets across {len(items)} major cities around the world."
        canon = f"{SITE_URL}/cities/"
        crumb_name = "Cities"
        nav_key = "cities"

    continents = ["North America", "Europe", "Asia", "Middle East", "Oceania", "South America", "Africa"]
    pills_html = ['<button type="button" class="pill is-active" data-continent="all">All (' + str(len(items)) + ")</button>"]
    for cont in continents:
        cnt = sum(1 for x in items if x["continent"] == cont)
        if cnt:
            pills_html.append(f'<button type="button" class="pill" data-continent="{esc(cont)}">{esc(cont)} ({cnt})</button>')

    cards = []
    for loc in sorted(items, key=lambda x: x["name"]):
        off_min, abbr, _ = get_offset_minutes(loc["iana"], BUILD_UTC)
        local_dt = BUILD_UTC.astimezone(ZoneInfo(loc["iana"]))
        search_blob = " ".join([loc["name"], loc["full_name"], loc["country"], loc.get("airport", ""), " ".join(loc.get("aliases", []))]).lower()
        sub_label = f"{loc['continent']} &middot; {format_offset(off_min)}"
        if loc["kind"] == "city" and loc.get("airport") and loc["airport"] != "N/A":
            sub_label = f"{loc['country']} ({loc['airport']}) &middot; {format_offset(off_min)}"
        elif loc["kind"] == "country" and len(loc.get("zones", [])) > 1:
            sub_label = f"{loc['continent']} &middot; {len(loc['zones'])} zones"
        cards.append(
            f'<a class="dir-card" href="{esc(loc["url"])}" data-continent="{esc(loc["continent"])}" data-search="{esc(search_blob)}">'
            f'<div><div class="dir-card-title">{esc(loc["name"])}</div>'
            f'<div class="dir-card-meta">{sub_label}</div></div>'
            f'<span class="dir-live-time" data-live-iana="{esc(loc["iana"])}">{local_dt.strftime("%H:%M")}</span>'
            f"</a>"
        )

    json_graph = [
        {
            "@type": "CollectionPage",
            "name": h1,
            "url": canon,
            "description": desc,
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": crumb_name, "item": canon},
            ],
        },
    ]

    if kind_mode == "countries":
        dir_faqs = [
            (
                "Why do some countries use multiple time zones while others use only one?",
                "Countries with wide east-to-west longitude spans such as the United States, Canada, Russia, Brazil, and Australia divide into multiple regional time zones so solar noon aligns with midday across coasts. Other wide countries like China and India adopt a single uniform national clock (UTC+08:00 and UTC+05:30) to keep domestic rail, banking, and government schedules synchronized nationwide.",
            ),
            (
                "Which sovereign country has the most time zones?",
                "Including overseas territories across the Atlantic, Pacific, and Indian oceans, France observes 12 standard time zones. Across contiguous territory alone, Russia spans 11 official time zones from Kaliningrad (UTC+02:00) to Kamchatka (UTC+12:00).",
            ),
            (
                "Why do half-hour and quarter-hour national offsets exist?",
                "Several countries choose half-hour (30-minute) or quarter-hour (45-minute) offsets from UTC so their national meridian bisects the country accurately. Prominent examples include India (UTC+05:30), Iran (UTC+03:30), Newfoundland in Canada (UTC-03:30), and Nepal (UTC+05:45).",
            ),
            (
                "How do country pages on WhatTimeIsItIn handle multi-zone nations?",
                "Every multi-zone country page lists all official regional time zones side by side with live ticking seconds, representative cities, DST badges, solar daylight telemetry, and one-click scrubbing for international scheduling.",
            ),
        ]
        dir_seo_html = f"""
  <article class="content-section">
    <h2>How Countries Standardize Legal Time Across Continents</h2>
    <p>Every sovereign nation establishes legal civil time through statutory legislation rather than pure solar longitude alone. While planetary rotation creates a 1-hour solar shift every 15 degrees of longitude, national governments weigh rail networks, stock market open hours, cross-border trade blocs, and population distribution when assigning official UTC offsets. Neighboring nations frequently align their clocks with major commercial partners, which explains why Spain, France, and the Benelux states follow Central European Time (UTC+01:00) alongside Germany and Italy despite sharing Atlantic longitudes closer to the United Kingdom and Portugal (UTC+00:00).</p>
    <p>Understanding national boundaries prevents scheduling errors on international calls, logistics dispatches, and remote team standups. Across our directory of {len(items)} countries and major multi-zone states or provinces, each dedicated page tracks the country's canonical IANA zone identifiers, telephone country dial code, currency context, standard local workweek (such as Monday through Friday versus Sunday through Thursday in Gulf and Levant economies), and upcoming Daylight Saving transition dates.</p>

    <h2>Multi-Zone Countries vs Single-Zone Nations</h2>
    <p>Large continental federations commonly operate regional offsets so morning rush hours and school start times align naturally with sunrise from coast to coast. The United States runs seven primary zones across its states and Pacific holdings, Canada spans six zones including half-hour Newfoundland Time, Brazil uses four coastal and interior zones, and Australia operates three base zones (AWST, ACST, and AEST) that diverge further during southern summer months because Queensland and Western Australia do not adopt Daylight Saving Time.</p>
    <p>Conversely, single-zone giants like India (UTC+05:30 across a 30-degree longitude span) and China (UTC+08:00 across 60 degrees of longitude) trade early eastern sunrises or late western sunsets for seamless nationwide coordination. Opening any country page above reveals every official domestic zone card in parallel alongside real-time sunrise, sunset, solar noon, and calling overlap hours against New York, London, Dubai, New Delhi, and Tokyo.</p>

    <h2>Country World Clock Frequently Asked Questions</h2>
    <div class="faq-list">
      {"".join(f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>' for q, a in dir_faqs)}
    </div>
  </article>"""
    else:
        dir_faqs = [
            (
                "What makes city-level world clocks more accurate than country names alone?",
                "Countries like the United States, Canada, Australia, Mexico, Brazil, and Russia contain multiple time zones and regional Daylight Saving exemptions (such as Phoenix in Arizona or Brisbane in Queensland). Looking up an exact city guarantees the correct regional IANA identifier, DST behavior, and airport hub offset.",
            ),
            (
                "What happens when two major cities change clocks on different Sundays?",
                "North America transitions to Daylight Saving Time on the second Sunday of March and returns on the first Sunday of November, whereas the United Kingdom and Europe shift on the last Sundays of March and October. During those gap weeks, the New York to London gap temporarily narrows from 5 hours to 4 hours.",
            ),
            (
                "How are sunrise and sunset times calculated on each city clock page?",
                "WhatTimeIsItIn computes solar declination and the equation of time directly from each city's latitude and longitude using NOAA astronomical equations in your browser, reporting local sunrise, sunset, solar noon, total daylight duration, and live sun altitude without server calls.",
            ),
            (
                "Can I pin multiple cities side by side for daily remote work?",
                "Yes. Every city page includes a Pin to Home Board button that saves your selected cities in local browser storage, synchronizing them live with the interactive -12h to +12h Time Scrubber and Day and Night Terminator Map.",
            ),
        ]
        dir_seo_html = f"""
  <article class="content-section">
    <h2>How Global Cities Anchor Financial Markets, Aviation, and Remote Work</h2>
    <p>International commerce runs on city clocks rather than static map grids. Equities trading follows opening bells in Tokyo (UTC+09:00), Hong Kong and Singapore (UTC+08:00), Mumbai (UTC+05:30), Dubai (UTC+04:00), Frankfurt, Zurich, and London (UTC+00:00 / UTC+01:00), and New York (UTC-05:00 / UTC-04:00), while global airfreight schedules coordinate departures through major three-letter IATA hubs such as LHR, JFK, DXB, SIN, DEL, HND, and SYD. Even within a single nation, coastal and inland cities often keep contrasting daylight rhythms or regional DST carve-outs.</p>
    <p>Each of the {len(items)} city pages in this index pairs a sub-second digital readout with its city-specific IANA rule, exact coordinate pair, airport identifier, local workweek pattern, and seasonal solstice sunlight range. Rather than guessing offsets in your head, you can click directly into any city card above to inspect whether local offices are currently open and slide the global Time Scrubber to preview exact meeting hours tomorrow.</p>

    <h2>Coordinating Calls Across Northern and Southern Hemisphere Cities</h2>
    <p>Scheduling across hemispheres requires tracking opposite daylight seasons alongside east-west longitude offsets. In December, southern cities such as Sydney, Melbourne, Auckland, Sao Paulo, and Santiago experience summer heat and longest daylight (or active summer DST), whereas New York, London, and Chicago sit near winter solstice with shortened afternoons and Standard Time. By April, the Australian and European shifts reverse once again.</p>
    <p>Our city pages highlight every active seasonal rule automatically, compute real-time business overlap windows across five global hubs, and surface annual equinox-to-solstice daylight swings so remote teams, international travelers, and family callers never mistime a call by an hour during seasonal clock transitions.</p>

    <h2>Global City Clock Frequently Asked Questions</h2>
    <div class="faq-list">
      {"".join(f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>' for q, a in dir_faqs)}
    </div>
  </article>"""

    json_graph.append(
        {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in dir_faqs
            ],
        }
    )

    head = render_head(title, desc, canon, hashes["styles.css"], json_graph)
    header = render_header(nav_key)
    footer = render_footer(hashes, include_data=True)

    return f"""{head}
<body>
{header}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb">
    <a href="/">World Clock</a> <span>/</span> <span>{esc(crumb_name)}</span>
  </nav>
  <section class="hero-header">
    <h1>{esc(h1)}</h1>
    <p class="hero-sub">{esc(sub)}</p>
  </section>

  <section id="clock-workbench" data-page-kind="directory">
    <div class="dir-controls">
      <label for="dir-filter-input" class="sr-only">Filter directory</label>
      <input type="search" id="dir-filter-input" placeholder="Filter by name, country, IANA zone, or airport code...">
      <div class="segmented" id="format-toggle" role="group" aria-label="Clock format">
        <button type="button" data-format="12">12h</button>
        <button type="button" data-format="24" class="is-active" aria-pressed="true">24h</button>
      </div>
    </div>
    <div id="continent-pills" class="dir-controls" style="margin-top:0">
      {"".join(pills_html)}
    </div>
    <div id="directory-grid">
      {"".join(cards)}
    </div>
    <p id="dir-empty" class="card" hidden>No matching locations found. Try clearing your continent filter or search query.</p>
  </section>
{dir_seo_html}
</main>
{footer}"""


_MINED_CACHE: dict[str, list[str]] | None = None


def load_mined_queries() -> dict[str, list[str]]:
    """Load real observed search phrases per URL from keyword mining output cleanly."""
    global _MINED_CACHE
    if _MINED_CACHE is not None:
        return _MINED_CACHE
    out: dict[str, list[str]] = {}
    sug_path = ROOT.parent / "keyword_mining_worldclock" / "suggest_raw.json"
    if sug_path.exists():
        try:
            raw = json.loads(sug_path.read_text(encoding="utf-8"))
            buckets: dict[str, list[tuple[int, str]]] = {}
            for row in raw.get("queries", []):
                u = row.get("recommended_url")
                q = clean_prose(row.get("query", ""))
                freq = int(row.get("freq", 1))
                if u and q:
                    buckets.setdefault(u, []).append((freq, q))
            for u, items in buckets.items():
                seen_q: set[str] = set()
                top_q: list[str] = []
                for _, q in sorted(items, reverse=True):
                    ql = q.lower()
                    if ql not in seen_q:
                        seen_q.add(ql)
                        top_q.append(q)
                    if len(top_q) >= 4:
                        break
                out[u] = top_q
        except Exception:
            out = {}
    _MINED_CACHE = out
    return out


def parse_day_len_min(dl_str: str) -> int:
    if dl_str == "24h 00m":
        return 1440
    if dl_str == "0h 00m":
        return 0
    try:
        parts = dl_str.replace("h", "").replace("m", "").split()
        return int(parts[0]) * 60 + int(parts[1])
    except Exception:
        return 720


def format_hm(min_val: int) -> str:
    min_mod = min_val % 1440
    return f"{min_mod // 60:02d}:{min_mod % 60:02d}"


def build_location_deep_seo(
    loc: dict,
    iana: str,
    off_min: int,
    abbr: str,
    off_str: str,
    solar: dict,
    dst_info: dict,
) -> tuple[str, list[tuple[str, str]]]:
    """Generate unique, researched astronomical, calling, DST, schedule, and travel SEO blocks."""
    name = loc["name"]
    lat = float(loc["lat"])
    lon = float(loc["lon"])
    workweek = loc["workweek"]
    mined_map = load_mined_queries()
    top_queries = mined_map.get(loc["url"], [])

    # 1. Astronomical meridian physics
    std_meridian = (off_min / 60.0) * 15.0
    meridian_dir = "East" if std_meridian >= 0 else "West"
    solar_min = round(lon * 4.0)
    clock_divergence = off_min - solar_min
    lat_hem = "Northern" if lat >= 0 else "Southern"
    lon_hem = "Eastern" if lon >= 0 else "Western"

    if abs(clock_divergence) <= 12:
        meridian_behavior = (
            f"Because this legal offset matches solar longitude almost identically (within {abs(clock_divergence)} minutes), "
            f"solar noon in {name} occurs very close to 12:00 on civil watches, splitting morning and afternoon daylight symmetrically."
        )
    elif clock_divergence > 12:
        meridian_behavior = (
            f"Because civil clocks sit {clock_divergence} minutes ahead of pure solar mean time at {abs(lon):.2f} degrees {lon_hem}, "
            f"solar noon in {name} lands later in the early afternoon (around {solar['solar_noon']}), shifting daylight further into evening commute hours."
        )
    else:
        meridian_behavior = (
            f"Because civil clocks run {abs(clock_divergence)} minutes behind local solar longitude at {abs(lon):.2f} degrees {lon_hem}, "
            f"sunrise and solar noon (near {solar['solar_noon']}) occur earlier on civil watches compared to standard meridian cities."
        )

    zone_span_note = ""
    if len(loc["zones"]) > 1:
        zone_offsets = []
        for z in loc["zones"]:
            zo, _, _ = get_offset_minutes(z["iana"], BUILD_UTC)
            zone_offsets.append(zo)
        zone_span_note = (
            f"{name} spans {len(loc['zones'])} official regional zones ranging from "
            f"{format_offset(min(zone_offsets))} on its western flank to {format_offset(max(zone_offsets))} in the east. "
            f"Travelers crossing overland or domestic flights inside {name} must verify regional state or provincial boundaries alongside {loc['capital']} reference time."
        )
    else:
        zone_span_note = (
            f"{name} observes a unified single civil time standard ({iana}, {abbr}), meaning schools, rail schedules, banking switches, "
            f"and aviation gates operate on one synchronized national or regional clock without internal time borders."
        )

    # 2. Seasonal Solstice & Equinox calculations (March Equinox, June Solstice, Dec Solstice)
    dt_mar = datetime(2026, 3, 20, 12, 0, tzinfo=timezone.utc)
    dt_jun = datetime(2026, 6, 21, 12, 0, tzinfo=timezone.utc)
    dt_dec = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    sol_mar = compute_solar_noaa(lat, lon, iana, dt_mar)
    sol_jun = compute_solar_noaa(lat, lon, iana, dt_jun)
    sol_dec = compute_solar_noaa(lat, lon, iana, dt_dec)

    jun_min = parse_day_len_min(sol_jun["day_length"])
    dec_min = parse_day_len_min(sol_dec["day_length"])
    swing_min = abs(jun_min - dec_min)
    longest_lbl = sol_jun["day_length"] if jun_min >= dec_min else sol_dec["day_length"]
    shortest_lbl = sol_dec["day_length"] if jun_min >= dec_min else sol_jun["day_length"]
    longest_season = "June" if lat >= 0 else "December"
    shortest_season = "December" if lat >= 0 else "June"

    abs_lat = abs(lat)
    if abs_lat >= 60.0:
        band_desc = f"High Sub-Polar {lat_hem} Latitude ({abs_lat:.2f} deg)"
        season_prose = (
            f"Sitting near {abs_lat:.1f} degrees {lat_hem} latitude, {name} experiences extreme seasonal daylight swings of "
            f"{swing_min // 60}h {swing_min % 60:02d}m across the calendar year. Near the {longest_season} solstice, days stretch to {longest_lbl}, "
            f"whereas mid-winter around {shortest_season} trims daylight down to {shortest_lbl}."
        )
    elif abs_lat >= 35.0:
        band_desc = f"Mid-Latitude {lat_hem} Temperate Belt ({abs_lat:.2f} deg)"
        season_prose = (
            f"At {abs_lat:.2f} degrees {lat_hem} latitude, {name} exhibits four distinct seasonal light regimes. "
            f"Annual daylight changes by {swing_min // 60}h {swing_min % 60:02d}m between the longest day in {longest_season} ({longest_lbl}) "
            f"and the shortest winter day in {shortest_season} ({shortest_lbl}), affecting outdoor commute safety and evening dining hours."
        )
    elif abs_lat >= 15.0:
        band_desc = f"Subtropical {lat_hem} Zone ({abs_lat:.2f} deg)"
        season_prose = (
            f"Located in the {lat_hem} Subtropics at {abs_lat:.2f} degrees latitude, {name} sees moderate daylight progression across the year. "
            f"Total annual daylight variation stays around {swing_min // 60}h {swing_min % 60:02d}m, oscillating smoothly between {shortest_lbl} in {shortest_season} and {longest_lbl} in {longest_season}."
        )
    else:
        band_desc = f"Low-Latitude Equatorial Belt ({abs_lat:.2f} deg)"
        season_prose = (
            f"Because {name} sits only {abs_lat:.2f} degrees from the Equator, sunrise and sunset vary very little across the calendar year. "
            f"Annual daylight varies by only {swing_min // 60}h {swing_min % 60:02d}m, staying steady near 12 hours every month regardless of Northern or Southern seasons."
        )

    # 3. Calling Overlap & Worked Hourly Conversion Matrix
    is_sun_thu = "sun-thu" in workweek.lower() or "sun - thu" in workweek.lower()
    work_days_note = (
        "Most corporate offices, ministries, and financial banks operate Sunday through Thursday rather than Monday through Friday, making Monday through Thursday the safest cross-border meeting days."
        if is_sun_thu
        else "Standard offices, stock exchanges, and logistics desks run Monday through Friday, leaving clean weekday scheduling overlap with international counterparts."
    )

    hub_targets = [
        ("New York", "America/New_York", "/time/new-york/", False),
        ("London", "Europe/London", "/time/london/", False),
        ("Dubai", "Asia/Dubai", "/time/dubai/", True),
        ("New Delhi", "Asia/Kolkata", "/time/delhi/", False),
        ("Tokyo", "Asia/Tokyo", "/time/tokyo/", False),
    ]
    overlap_sentences = []
    overlap_best_str = "Early morning or late evening local hours"
    for h_name, h_iana, _, h_sun_thu in hub_targets:
        if h_iana == iana:
            continue
        h_off, h_abbr, _ = get_offset_minutes(h_iana, BUILD_UTC)
        # Overlap of [9:00..17:30] in local vs [9:00..17:30] in target hub (in local minutes)
        target_start_in_local = 9 * 60 + (off_min - h_off)
        target_end_in_local = 17 * 60 + 30 + (off_min - h_off)
        # Normalize mod 1440 check cleanly by shifting -1440, 0, +1440
        best_a, best_b = None, None
        for shift in (-1440, 0, 1440):
            s = max(9 * 60, target_start_in_local + shift)
            e = min(17 * 60 + 30, target_end_in_local + shift)
            if e - s >= 60:
                best_a, best_b = s, e
                break
        shared_days = "Mon-Thu" if (is_sun_thu or h_sun_thu) else "Mon-Fri"
        if best_a is not None:
            hub_a = best_a - (off_min - h_off)
            hub_b = best_b - (off_min - h_off)
            seg = f"With {h_name} ({h_abbr}), standard 09:00 to 17:30 offices share direct same-day overlap on {shared_days} from {format_hm(best_a)} to {format_hm(best_b)} {abbr} ({format_hm(hub_a)} to {format_hm(hub_b)} in {h_name})."
            if h_name in ("London", "New York") and "Early morning" in overlap_best_str:
                overlap_best_str = f"{format_hm(best_a)} to {format_hm(best_b)} {abbr} (matches {h_name} business hours)"
        else:
            # Best shoulder call (08:30-10:30 AM local vs evening or vice versa)
            alt_hub = 9 * 60 - (off_min - h_off)
            seg = f"Direct 09:00 to 17:30 desk overlap with {h_name} ({h_abbr}) does not align on the same shift; teams normally schedule morning 09:00 {abbr} ({format_hm(alt_hub)} in {h_name}) or evening wrap-up calls."
        overlap_sentences.append(seg)

    sample_hours = [8, 10, 12, 15, 18, 21]
    sched_rows = []
    for hr in sample_hours:
        cells = [f"<td><strong>{hr:02d}:00 {esc(abbr)}</strong></td>"]
        for h_name, h_iana, _, _ in hub_targets:
            if h_iana == iana:
                continue
            h_off, _, _ = get_offset_minutes(h_iana, BUILD_UTC)
            h_min = hr * 60 + (h_off - off_min)
            day_tag = ""
            if h_min < 0:
                day_tag = " <small>(-1d)</small>"
            elif h_min >= 1440:
                day_tag = " <small>(+1d)</small>"
            cells.append(f"<td>{format_hm(h_min)}{day_tag}</td>")
        sched_rows.append(f"<tr>{''.join(cells)}</tr>")

    sched_headers = "".join(
        f"<th>{esc(h_name)}</th>" for h_name, h_iana, _, _ in hub_targets if h_iana != iana
    )

    # 4. DST Rules tailored to hemisphere / region
    if loc["observes_dst"]:
        if lat < 0:
            dst_prose = (
                f"{name} participates in Southern Hemisphere Daylight Saving Time ({loc['dst_rule']}). "
                f"Unlike European and North American cities that spring forward in March, Southern Hemisphere clocks advance during southern spring and fall back in autumn. "
                f"This creates two transition windows each year where international gaps shift by up to two full hours within weeks when Northern partners move clocks in the opposite direction."
            )
        elif loc["continent"] == "North America":
            dst_prose = (
                f"{name} follows the North American Daylight Saving schedule ({loc['dst_rule']}). "
                f"Because North America transitions earlier in March and later in November than the United Kingdom and European Union, transatlantic callers experience brief gap weeks where time gaps change by one hour temporarily. "
                f"Meanwhile, destinations across Asia, the Middle East, and Africa that keep constant year-round standard time shift by one hour relative to {name} from March to November."
            )
        else:
            dst_prose = (
                f"{name} follows seasonal Daylight Saving adjustments ({loc['dst_rule']}). "
                f"During summer saving periods, evening sunlight extends deeper into workdays while shifting offsets forward by one hour against UTC. "
                f"Because countries in Asia, Africa, and much of Latin America do not move clocks seasonally, callers from fixed-offset countries see a one-hour gap change relative to {name} every spring and autumn."
            )
    else:
        dst_prose = (
            f"{name} keeps a constant year-round clock at {off_str} ({abbr}) with zero seasonal clock changes ({loc['dst_rule']}). "
            f"While residents and domestic businesses never lose or gain an hour of sleep in March or October, international partners in North America, Europe, and parts of Oceania still shift toward or away from {name} by 60 minutes twice a year. "
            f"The interactive Time Scrubber above lets you verify future dates directly without manually tracking foreign DST calendar shifts."
        )

    # 5. Travel, aviation, telecom & mined search context
    query_note = ""
    if top_queries:
        shown = ", ".join(f'"{q}"' for q in top_queries[:3])
        query_note = (
            f" Search demand tracked across our world clock index shows visitors frequently look up phrases such as {shown}, "
            f"looking for an instant answer before dialing abroad, boarding international flights, or joining cross-border video calls."
        )

    airport_str = (
        f"major international gateway {loc['airport']}"
        if loc["airport"] and loc["airport"] != "N/A"
        else f"capital gateway {loc['capital']}"
    )

    sections_html = f"""
    <h2>Local Meridian Mechanics &amp; Legal Timekeeping in {esc(name)}</h2>
    <p>Legal time in {esc(loc['full_name'])} operates on the canonical IANA timezone database zone <code>{esc(iana)}</code> ({esc(abbr)}, {off_str}), anchored around reference meridian {abs(std_meridian):.2f} degrees {meridian_dir}. Geographically situated at latitude {lat:.4f} degrees and longitude {lon:.4f} degrees, {esc(name)} experiences true local mean solar time at approximately {solar_min:+} minutes from Greenwich Mean Time. {esc(meridian_behavior)}</p>
    <p>{esc(loc['unique_fact'])} {esc(zone_span_note)}{esc(query_note)}</p>

    <h2>Seasonal Sunlight, Solstice Windows &amp; Daylight Swing in {esc(name)}</h2>
    <p>Classed geographically within the {esc(band_desc)}, solar schedules shape commuting, solar generation, and retail opening hours throughout the year. {esc(season_prose)} Use the live Solar &amp; Local Telemetry panel at the top of this page alongside our seasonal benchmark table below to inspect sunrise, sunset, solar noon, and day length across key points of the year.</p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Seasonal Benchmark (2026)</th><th>Sunrise (Local)</th><th>Solar Noon</th><th>Sunset (Local)</th><th>Total Daylight</th></tr>
        </thead>
        <tbody>
          <tr><td><strong>Current Date ({BUILD_DATE_ISO})</strong></td><td>{esc(solar['sunrise'])}</td><td>{esc(solar['solar_noon'])}</td><td>{esc(solar['sunset'])}</td><td>{esc(solar['day_length'])}</td></tr>
          <tr><td>March Equinox (Mar 20)</td><td>{esc(sol_mar['sunrise'])}</td><td>{esc(sol_mar['solar_noon'])}</td><td>{esc(sol_mar['sunset'])}</td><td>{esc(sol_mar['day_length'])}</td></tr>
          <tr><td>June Solstice (Jun 21)</td><td>{esc(sol_jun['sunrise'])}</td><td>{esc(sol_jun['solar_noon'])}</td><td>{esc(sol_jun['sunset'])}</td><td>{esc(sol_jun['day_length'])}</td></tr>
          <tr><td>December Solstice (Dec 21)</td><td>{esc(sol_dec['sunrise'])}</td><td>{esc(sol_dec['solar_noon'])}</td><td>{esc(sol_dec['sunset'])}</td><td>{esc(sol_dec['day_length'])}</td></tr>
        </tbody>
      </table>
    </div>

    <h2>Daylight Saving Rules &amp; International Calendar Shifts for {esc(name)}</h2>
    <p>{esc(dst_prose)}</p>
    <p>When coordinating recurring standups, flight itineraries, or stock market executions with {esc(name)}, always verify the exact calendar week using the next scheduled transition notice ({esc(dst_info['date_str'])}). Static offset rules of thumb can silently drift by 60 minutes during March and late October transition windows.</p>

    <h2>Best Times to Call, Live Workweek Overlap &amp; Daily Conversion Schedule</h2>
    <p>Local commerce and institutions in {esc(name)} keep standard workweek hours of <strong>{esc(workweek)}</strong>. {esc(work_days_note)} Below is the current real-time calling overlap evaluation against global business hubs:</p>
    <p>{" ".join(esc(s) for s in overlap_sentences)}</p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Time in {esc(name)}</th>{sched_headers}</tr>
        </thead>
        <tbody>
          {"".join(sched_rows)}
        </tbody>
      </table>
    </div>

    <h2>Travel, Airport Transfers &amp; Practical Operations in {esc(name)}</h2>
    <p>International travelers arriving via {esc(airport_str)} reset flight watches to {off_str} ({esc(abbr)}) upon touchdown. International telephone calls into {esc(name)} require country dialing prefix <strong>{esc(loc['dial_code'])}</strong> followed by the local area or mobile subscriber number without leading domestic trunk zeros, while local purchases, hotel invoicing, and bank wires settle in <strong>{esc(loc['currency'])}</strong>.</p>
    <p>To prevent jet lag when flying across three or more meridians into {esc(name)}, expose yourself to local morning sunlight right after {esc(solar['sunrise'])} when flying eastward, or stay awake until early evening dinner past sunset ({esc(solar['sunset'])}) when traveling westward, letting the body's circadian rhythm anchor directly to {esc(name)} solar daylight.</p>
"""

    ny_off, _, _ = get_offset_minutes("America/New_York", BUILD_UTC)
    ldn_off, _, _ = get_offset_minutes("Europe/London", BUILD_UTC)
    tyo_off, _, _ = get_offset_minutes("Asia/Tokyo", BUILD_UTC)
    if name == "London":
        cmp_q = "What is the time difference between London, New York, and Tokyo?"
        cmp_a = f"Right now, London ({off_str}) is {format_delta(off_min - ny_off)} compared to New York, and {format_delta(off_min - tyo_off)} compared to Tokyo. Drag the Time Scrubber on this page to verify future dates across DST changes."
    elif name == "New York":
        cmp_q = "What is the time difference between New York, London, and Tokyo?"
        cmp_a = f"Right now, New York ({off_str}) is {format_delta(off_min - ldn_off)} compared to London, and {format_delta(off_min - tyo_off)} compared to Tokyo. Drag the Time Scrubber on this page to verify future dates across DST changes."
    else:
        cmp_q = f"What is the time difference between {name} and New York or London?"
        cmp_a = f"Right now, {name} ({off_str}) is {format_delta(off_min - ny_off)} compared to New York, and {format_delta(off_min - ldn_off)} compared to London. Drag the Time Scrubber on this page to verify future dates across DST changes."

    dst_answer = (
        f"Yes, {name} observes Daylight Saving Time ({loc['dst_rule']}). The next scheduled clock shift is {dst_info['date_str']} ({dst_info['direction']})."
        if loc["observes_dst"]
        else f"No, {name} does not observe Daylight Saving Time and stays at {off_str} ({abbr}) year-round ({loc['dst_rule']})."
    )

    loc_faqs = [
        (
            f"What time zone is {name} in right now?",
            f"{name} uses the IANA zone {iana}, currently operating on {abbr} ({off_str}). "
            + (f"As a multi-zone location, it spans {len(loc['zones'])} official regional zones listed above." if len(loc["zones"]) > 1 else f"All areas in {name} share this primary offset."),
        ),
        (
            f"Does {name} observe Daylight Saving Time?",
            dst_answer,
        ),
        (
            cmp_q,
            cmp_a,
        ),
        (
            f"When is the best time to call {name} during business hours?",
            f"Standard offices follow {workweek}. A practical window for cross-border calls is {overlap_best_str}, or use the conversion schedule table above to match New York, London, Dubai, New Delhi, and Tokyo.",
        ),
        (
            f"How long is daylight between longest and shortest days in {name}?",
            f"Today sunrise is around {solar['sunrise']} and sunset near {solar['sunset']} ({solar['day_length']}). Across the year, daylight ranges from {shortest_lbl} in {shortest_season} up to {longest_lbl} in {longest_season}.",
        ),
        (
            f"What is the international dialing code, currency, and airport hub for {name}?",
            f"Calls to {name} dial country code {loc['dial_code']}, transactions settle in {loc['currency']}, and primary air arrivals route via {loc['airport'] if loc['airport'] != 'N/A' else loc['capital']}.",
        ),
    ]

    return sections_html, loc_faqs


def build_location_page(loc: dict, loc_by_url: dict[str, dict], hashes: dict[str, str]) -> str:
    iana = loc["iana"]
    off_min, abbr, is_dst = get_offset_minutes(iana, BUILD_UTC)
    off_str = format_offset(off_min)
    local_dt = BUILD_UTC.astimezone(ZoneInfo(iana))
    solar = compute_solar_noaa(loc["lat"], loc["lon"], iana, BUILD_UTC)
    dst_info = find_next_dst(iana, BUILD_UTC)

    day_cls = "badge-day" if solar["is_daylight"] else "badge-night"
    day_lbl = "Daylight Now" if solar["is_daylight"] else "Nighttime Now"
    dst_lbl = f"DST Active ({abbr})" if is_dst else (f"Standard Time ({abbr})" if loc["observes_dst"] else f"No DST ({abbr})")

    # Unique title, desc, h1 per location
    if loc["kind"] == "city":
        h1 = f"What Time Is It in {loc['name']} Right Now?"
        title = f"Time in {loc['name']}, {loc['country']} Right Now ({abbr}) | {SITE_NAME}"
        desc = f"Check current local time in {loc['name']}, {loc['country']} with live seconds, {off_str} offset, sunrise ({solar['sunrise']}), sunset ({solar['sunset']}), and DST rules."
    elif loc["kind"] == "region":
        h1 = f"What Time Is It in {loc['full_name']} Right Now?"
        title = f"Current Time in {loc['full_name']} ({abbr}, {off_str}) | {SITE_NAME}"
        desc = f"Live local time in {loc['full_name']} right now. Includes regional time zones, sunrise and sunset telemetry, workweek hours, and international time differences."
    else:
        h1 = f"What Time Is It in {loc['name']} Right Now?"
        zone_note = f"{len(loc['zones'])} Time Zones" if len(loc["zones"]) > 1 else f"{abbr}, {off_str}"
        title = f"Current Time in {loc['name']} Right Now ({zone_note}) | {SITE_NAME}"
        desc = f"Live clock for {loc['name']} ({loc['continent']}) with ticking seconds, {zone_note}, solar sunrise/sunset, dialing code {loc['dial_code']}, and global offset comparison."

    # Multi-Zone Grid if zones.length > 1
    multi_zone_html = ""
    if len(loc["zones"]) > 1:
        zcards = []
        for z in loc["zones"]:
            z_iana = z["iana"]
            z_off, z_abbr, _ = get_offset_minutes(z_iana, BUILD_UTC)
            z_dt = BUILD_UTC.astimezone(ZoneInfo(z_iana))
            z_cities_raw = z.get("cities", "")
            z_cities = ", ".join(z_cities_raw) if isinstance(z_cities_raw, list) else str(z_cities_raw)
            zcards.append(
                f'<article class="zone-card" data-iana="{esc(z_iana)}">'
                f'<div class="pin-card-name">{esc(z["label"])}</div>'
                f'<div class="pin-card-sub">{esc(z_cities)}</div>'
                f'<div class="digital-readout digital-md zone-time">{z_dt.strftime("%H:%M:%S")}</div>'
                f'<div class="pin-card-sub zone-date">{z_dt.strftime("%a, %b %d, %Y")}</div>'
                f'<div class="badge-row">'
                f'<span class="badge zone-offset">{format_offset(z_off)} ({esc(z_abbr)})</span>'
                f'<span class="badge zone-day-badge">Live</span>'
                f"</div>"
                f"</article>"
            )
        multi_zone_html = f"""
  <div class="section-head-row">
    <h2>All Official Time Zones in {esc(loc["name"])} ({len(loc["zones"])} Zones)</h2>
  </div>
  <div id="multi-zone-grid">
    {"".join(zcards)}
  </div>"""

    # International comparison matrix
    matrix_rows = []
    for hub_name, hub_iana, hub_url in REFERENCE_HUBS:
        if hub_url == loc["url"]:
            continue
        hub_off, hub_abbr, _ = get_offset_minutes(hub_iana, BUILD_UTC)
        hub_dt = BUILD_UTC.astimezone(ZoneInfo(hub_iana))
        diff = hub_off - off_min
        matrix_rows.append(
            f'<tr>'
            f'<td><a href="{esc(hub_url)}">{esc(hub_name)}</a> ({esc(hub_abbr)})</td>'
            f'<td class="matrix-time" data-live-iana="{esc(hub_iana)}">{hub_dt.strftime("%H:%M:%S")}</td>'
            f'<td>{format_offset(hub_off)}</td>'
            f'<td class="matrix-delta" data-live-iana="{esc(hub_iana)}" data-base-iana="{esc(iana)}">{esc(format_delta(diff))}</td>'
            f'</tr>'
        )

    # Deep researched location-specific SEO prose + 6 unique Q&As
    deep_seo_html, loc_faqs = build_location_deep_seo(loc, iana, off_min, abbr, off_str, solar, dst_info)
    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in loc_faqs
    )

    # Related internal links
    rel_links = []
    for rurl in loc.get("related_urls", []):
        rel_item = loc_by_url.get(rurl)
        if rel_item:
            rel_links.append(f'<a class="chip-link" href="{esc(rel_item["url"])}">{esc(rel_item["name"])}</a>')
    if loc["kind"] != "country":
        country_url = f"/time/{loc['country_slug']}/"
        if country_url in loc_by_url and country_url not in loc.get("related_urls", []):
            c_item = loc_by_url[country_url]
            rel_links.insert(0, f'<a class="chip-link" href="{esc(c_item["url"])}">All {esc(c_item["name"])} Zones</a>')

    parent_hub = "/countries/" if loc["kind"] in ("country", "region") else "/cities/"
    parent_label = "Countries" if loc["kind"] in ("country", "region") else "Cities"
    canonical = f"{SITE_URL}{loc['url']}"

    json_graph = [
        {
            "@type": "WebPage",
            "name": title,
            "url": canonical,
            "description": desc,
            "dateModified": BUILD_DATE_ISO,
        },
        {
            "@type": "Place",
            "name": loc["full_name"],
            "url": canonical,
            "geo": {
                "@type": "GeoCoordinates",
                "latitude": loc["lat"],
                "longitude": loc["lon"],
            },
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": parent_label, "item": f"{SITE_URL}{parent_hub}"},
                {"@type": "ListItem", "position": 3, "name": loc["name"], "item": canonical},
            ],
        },
        {
            "@type": "FAQPage",
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in loc_faqs
            ],
        },
    ]

    head = render_head(title, desc, canonical, hashes["styles.css"], json_graph)
    header = render_header("countries" if loc["kind"] != "city" else "cities")
    footer = render_footer(hashes, include_data=True)

    return f"""{head}
<body>
{header}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb">
    <a href="/">World Clock</a> <span>/</span> <a href="{parent_hub}">{parent_label}</a> <span>/</span> <span>{esc(loc["name"])}</span>
  </nav>

  <section class="hero-header">
    <h1>{esc(h1)}</h1>
    <p class="hero-sub">Live local clock for {esc(loc["full_name"])} ({esc(iana)}, {off_str}) with ticking seconds, solar twilight metrics, and global offset comparison.</p>
  </section>

  <section id="clock-workbench"
    data-page-kind="location"
    data-location-url="{esc(loc["url"])}"
    data-iana="{esc(iana)}"
    data-lat="{loc["lat"]}"
    data-lon="{loc["lon"]}"
    data-workweek="{esc(loc["workweek"])}"
    data-location-name="{esc(loc["name"])}">
{render_workbench_bar()}

    <div class="hero-clock-grid">
      <div class="card" id="hero-clock-card">
        <div class="clock-eyebrow">{esc(loc["full_name"])} &middot; {esc(iana)}</div>
        <div class="digital-readout digital-lg" id="hero-clock-time">{local_dt.strftime("%H:%M:%S")}</div>
        <div class="pin-card-sub" id="hero-clock-date">{local_dt.strftime("%A, %B %d, %Y")}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="hero-clock-tz">{esc(abbr)}</span>
          <span class="badge" id="hero-clock-offset">{off_str}</span>
          <span class="badge" id="hero-clock-delta">Calculating local diff...</span>
          <span class="badge {day_cls}" id="hero-day-badge">{day_lbl}</span>
          <span class="badge badge-solar" id="hero-biz-badge">{esc(loc["workweek"])}</span>
          <span class="badge" id="hero-dst-badge">{esc(dst_lbl)}</span>
        </div>
        <div class="pin-card-sub" style="margin-top:10px">Next DST shift: <strong id="hero-dst-next">{esc(dst_info["date_str"])}</strong></div>
        <div class="action-row">
          <button type="button" class="btn-primary" id="btn-copy-time">Copy Local Time</button>
          <button type="button" class="btn-secondary" id="btn-pin-current">Pin to Home Board</button>
        </div>
      </div>

      <div class="card">
        <div class="clock-eyebrow">Solar &amp; Local Telemetry</div>
        <div class="telemetry-grid">
          <div class="tele-box"><div class="tele-k">Sunrise (Local)</div><div class="tele-v" id="solar-sunrise">{esc(solar["sunrise"])}</div></div>
          <div class="tele-box"><div class="tele-k">Sunset (Local)</div><div class="tele-v" id="solar-sunset">{esc(solar["sunset"])}</div></div>
          <div class="tele-box"><div class="tele-k">Solar Noon</div><div class="tele-v" id="solar-noon">{esc(solar["solar_noon"])}</div></div>
          <div class="tele-box"><div class="tele-k">Daylight Length</div><div class="tele-v" id="solar-daylen">{esc(solar["day_length"])}</div></div>
          <div class="tele-box"><div class="tele-k">Sun Altitude</div><div class="tele-v" id="solar-altitude">{esc(solar["altitude"])}</div></div>
          <div class="tele-box"><div class="tele-k">Dial Code / Currency</div><div class="tele-v">{esc(loc["dial_code"])} &middot; {esc(loc["currency"])}</div></div>
        </div>
        <div class="insight-box" style="margin-bottom:0">
          <strong>Local Meridian Fact:</strong> {esc(loc["unique_fact"])}
        </div>
      </div>
    </div>

    {multi_zone_html}

    {world_map_svg(loc["lat"], loc["lon"], loc["name"])}
  </section>

  <article class="content-section">
    <h2>Astronomical, Geographic &amp; Timekeeping Reference for {esc(loc["name"])}</h2>
    <div class="table-wrap">
      <table>
        <tbody>
          <tr><th>Official Name</th><td>{esc(loc["full_name"])}</td><th>Primary IANA Zone</th><td>{esc(iana)} ({esc(abbr)}, {off_str})</td></tr>
          <tr><th>Continent &amp; Country</th><td>{esc(loc["continent"])} &middot; {esc(loc["country"])} ({esc(loc["country_iso"])})</td><th>Capital / Hub</th><td>{esc(loc["capital"])}</td></tr>
          <tr><th>Coordinates</th><td>{loc["lat"]}, {loc["lon"]}</td><th>Primary Airport IATA</th><td>{esc(loc["airport"])}</td></tr>
          <tr><th>Population Tier</th><td>{esc(loc["population"])}</td><th>Telephone Dial Code</th><td>{esc(loc["dial_code"])}</td></tr>
          <tr><th>Currency</th><td>{esc(loc["currency"])}</td><th>Standard Workweek</th><td>{esc(loc["workweek"])}</td></tr>
          <tr><th>Daylight Saving Rule</th><td>{esc(loc["dst_rule"])}</td><th>Next Clock Change</th><td>{esc(dst_info["date_str"])}</td></tr>
        </tbody>
      </table>
    </div>

    <h2>Time Difference From {esc(loc["name"])} to Major Global Cities</h2>
    <p>Compare live local time in {esc(loc["name"])} ({off_str}) against six major financial and travel hubs. Drag the Time Scrubber above to test future calling hours.</p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>Global City</th><th>Live Time</th><th>UTC Offset</th><th>Difference vs {esc(loc["name"])}</th></tr>
        </thead>
        <tbody>
          {"".join(matrix_rows)}
        </tbody>
      </table>
    </div>
{deep_seo_html}
    <h2>{esc(loc["name"])} Time Frequently Asked Questions</h2>
    <div class="faq-list">
      {faq_html}
    </div>
  </article>

  <section class="content-section">
    <h3>Related Countries, Regions &amp; Cities</h3>
    <div class="quick-chips">
      {"".join(rel_links)}
      <a class="chip-link" href="{parent_hub}">All {parent_label} &rarr;</a>
    </div>
  </section>
</main>
{footer}"""


def build_legal_pages(locations: list[dict], hashes: dict[str, str]) -> dict[str, str]:
    pages: dict[str, str] = {}

    # 1. /about/ - Split Hero + Architecture Bento Cards + Verification Benchmark Table
    about_title = f"About {SITE_NAME}: Architecture, Accuracy & Editorial Standards"
    about_desc = f"Learn how {SITE_NAME} computes live client-side world clocks, IANA offsets, and NOAA solar twilight across {len(locations)} global locations."
    about_canon = f"{SITE_URL}/about/"
    about_graph = [
        {"@type": "AboutPage", "name": about_title, "url": about_canon, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "Person",
            "name": "Akshay Pimple",
            "url": "https://akshaypimple8805.github.io/",
            "sameAs": ["https://github.com/akshaypimple8805", "https://akshaypimple8805.github.io/"],
            "jobTitle": "Independent Software Engineer",
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "About", "item": about_canon},
            ],
        },
    ]
    pages["about"] = f"""{render_head(about_title, about_desc, about_canon, hashes["styles.css"], about_graph)}
<body>
{render_header("about")}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">World Clock</a> <span>/</span> <span>About</span></nav>
  <section class="legal-hero">
    <h1>About {SITE_NAME}</h1>
    <p class="hero-sub">A fast, zero-dependency global world clock built for remote teams, travelers, and dispatch planners who want exact local time without popups, server lag, or tracking clutter.</p>
    <p class="pin-card-sub">Creator: <a href="https://akshaypimple8805.github.io/" rel="noopener">Akshay Pimple</a> &middot; Last updated: {BUILD_DATE_ISO}</p>
  </section>
  <section class="bento-3">
    <div class="card">
      <h3>IANA tzdb Engine</h3>
      <p>Every country, state, and city clock binds directly to its canonical IANA identifier via your browser Intl.DateTimeFormat runtime, reflecting real political DST transitions automatically.</p>
    </div>
    <div class="card">
      <h3>NOAA Solar Math</h3>
      <p>Sunrise, sunset, solar noon, and the world day/night terminator curve are computed directly from latitude, longitude, and calendar day using pure client-side trigonometry.</p>
    </div>
    <div class="card">
      <h3>Zero Server Tracking</h3>
      <p>Your pinned cities, 12h/24h setting, and Day/Night preference stay inside browser localStorage. We never require geolocation permissions or store personal schedules.</p>
    </div>
  </section>
  <section class="content-section">
    <h2>Verification &amp; Quality Benchmark</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Subsystem</th><th>Verification Standard</th><th>Update Cadence</th></tr></thead>
        <tbody>
          <tr><td>Locations Database</td><td>{len(locations)} verified entries validated against Python zoneinfo and Node Intl</td><td>Reviewed monthly &amp; on DST law changes</td></tr>
          <tr><td>Solar Ephemeris</td><td>NOAA declination &amp; equation-of-time model (polar edge cases guarded)</td><td>Real-time on every scrubber tick</td></tr>
          <tr><td>Editorial Policy</td><td>Direct correction review via {CONTACT_EMAIL} within 24 to 48 hours UTC</td><td>Continuous</td></tr>
        </tbody>
      </table>
    </div>
    <p>{SITE_NAME} operates as a free, reader-accessible web utility supported by non-intrusive Google AdSense placements that remain isolated from interactive clock controls.</p>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

    # 2. /contact/ - Asymmetric 2-Column Pre-Flight Checklist + Interactive Mailto Form
    c_title = f"Contact {SITE_NAME}: Corrections, City Requests & Support"
    c_desc = f"Report a time zone update, request a new city page, or send technical feedback to the {SITE_NAME} engineering team."
    c_canon = f"{SITE_URL}/contact/"
    c_graph = [
        {"@type": "ContactPage", "name": c_title, "url": c_canon, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "Contact", "item": c_canon},
            ],
        },
    ]
    pages["contact"] = f"""{render_head(c_title, c_desc, c_canon, hashes["styles.css"], c_graph)}
<body>
{render_header("")}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">World Clock</a> <span>/</span> <span>Contact</span></nav>
  <section class="legal-hero">
    <h1>Contact {SITE_NAME}</h1>
    <p class="hero-sub">Worldwide support for city additions, legislative DST updates, and browser compatibility reports. Typical response time: 24 to 48 hours (UTC).</p>
  </section>
  <section class="grid-2">
    <div class="card">
      <h2>Direct Support Details</h2>
      <p><strong>Email:</strong> <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></p>
      <p><strong>GitHub Portfolio:</strong> <a href="https://akshaypimple8805.github.io/" rel="noopener">akshaypimple8805.github.io</a></p>
      <h3>Before Submitting a Clock Issue</h3>
      <ul>
        <li>Check whether your device operating system clock and time zone patch are up to date.</li>
        <li>Include the exact page URL (for example, <code>/time/mexico-city/</code>) and your browser version.</li>
        <li>For new city requests, share the city name, country, and official IANA zone if known.</li>
      </ul>
    </div>
    <div class="card">
      <h2>Send Bug Report or Feedback</h2>
      <form class="form-stack" id="contactFeedbackForm" onsubmit="event.preventDefault(); var sub=encodeURIComponent('[WhatTimeIsItIn] '+document.getElementById('cf-topic').value); var body=encodeURIComponent('Name: '+document.getElementById('cf-name').value+'\nEmail: '+document.getElementById('cf-email').value+'\nURL: '+document.getElementById('cf-url').value+'\n\n'+document.getElementById('cf-msg').value); window.location.href='mailto:{CONTACT_EMAIL}?subject='+sub+'&body='+body; document.getElementById('cf-status').hidden=false;">
        <label>Your Name<input type="text" id="cf-name" required placeholder="Alex Rivera"></label>
        <label>Reply Email<input type="email" id="cf-email" required placeholder="you@example.com"></label>
        <label>Topic<select id="cf-topic"><option>Request a New City</option><option>Report DST or Offset Change</option><option>UI or Accessibility Bug</option><option>General Inquiry</option></select></label>
        <label>Affected Page URL (optional)<input type="text" id="cf-url" placeholder="/time/london/"></label>
        <label>Details<textarea id="cf-msg" rows="4" required placeholder="Describe what you observed..."></textarea></label>
        <button type="submit" class="btn-primary">Compose Email Report</button>
        <p id="cf-status" class="badge badge-day" hidden>Opening your mail client addressed to {CONTACT_EMAIL}.</p>
      </form>
    </div>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

    # 3. /privacy-policy/ - Data Lifecycle Matrix + AdSense + GDPR/CCPA/COPPA
    p_title = f"Privacy Policy | {SITE_NAME}"
    p_desc = f"Read how {SITE_NAME} handles local browser storage, zero server clock tracking, Google AdSense cookies, GDPR, CCPA, and COPPA rights."
    p_canon = f"{SITE_URL}/privacy-policy/"
    p_graph = [
        {"@type": "WebPage", "name": p_title, "url": p_canon, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "Privacy Policy", "item": p_canon},
            ],
        },
    ]
    pages["privacy-policy"] = f"""{render_head(p_title, p_desc, p_canon, hashes["styles.css"], p_graph)}
<body>
{render_header("")}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">World Clock</a> <span>/</span> <span>Privacy Policy</span></nav>
  <section class="legal-hero">
    <h1>Privacy Policy</h1>
    <p class="hero-sub">Last updated: {BUILD_DATE_ISO}. {SITE_NAME} computes all world clock offsets, search filtering, and solar geometry strictly on your device.</p>
  </section>
  <section class="content-section">
    <h2>Data Lifecycle Matrix</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Data Category</th><th>Storage Location</th><th>Server Upload</th><th>Purpose</th></tr></thead>
        <tbody>
          <tr><td>Pinned Cities &amp; 12h/24h Mode</td><td>Browser localStorage (<code>wti_*</code>)</td><td>Never</td><td>Remember your custom world clock board across visits</td></tr>
          <tr><td>Day / Night Theme</td><td>Browser localStorage (<code>wti_theme_v1</code>)</td><td>Never</td><td>Preserve visual contrast choice</td></tr>
          <tr><td>Visitor Local Time Zone</td><td>In-memory JavaScript <code>Intl</code> call</td><td>Never</td><td>Compute live hour difference vs target cities</td></tr>
          <tr><td>Hosting Access Logs</td><td>Static CDN edge logs</td><td>Standard HTTP request</td><td>Security, uptime, and abuse prevention</td></tr>
        </tbody>
      </table>
    </div>
    <h2>Google AdSense &amp; Third-Party Advertising</h2>
    <p>We use Google AdSense to display advertisements and keep {SITE_NAME} free. Google and its partners may use cookies or device identifiers to serve ads based on your prior visits to this site or other websites across the web.</p>
    <ul>
      <li>You can review or opt out of personalized advertising anytime via <a href="https://www.google.com/settings/ads" rel="noopener noreferrer">Google Ad Settings (google.com/settings/ads)</a>.</li>
      <li>Learn how Google processes information from partner websites in the <a href="https://policies.google.com/technologies/partner-sites" rel="noopener noreferrer">Google Partner Sites Policy</a>.</li>
    </ul>
    <h2>Regional Privacy Rights (GDPR / EEA / UK &amp; CCPA / CPRA)</h2>
    <p>Visitors in the European Economic Area, the United Kingdom, and California retain full rights to access, restrict, or opt out of non-essential advertising cookies through browser settings or consent prompts where shown. {SITE_NAME} does not sell personal information.</p>
    <h2>Children's Privacy (COPPA)</h2>
    <p>{SITE_NAME} is a general-audience reference utility and does not knowingly collect personal information from children under 13 years of age. For any privacy inquiry, contact <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

    # 4. /disclaimer/ - Scope Callout + Civil vs Solar Boundary Table + Non-Affiliation
    d_title = f"Disclaimer | {SITE_NAME}"
    d_desc = f"Technical accuracy scope, solar twilight approximations, device clock dependency, and non-affiliation notice for {SITE_NAME}."
    d_canon = f"{SITE_URL}/disclaimer/"
    d_graph = [
        {"@type": "WebPage", "name": d_title, "url": d_canon, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "Disclaimer", "item": d_canon},
            ],
        },
    ]
    pages["disclaimer"] = f"""{render_head(d_title, d_desc, d_canon, hashes["styles.css"], d_graph)}
<body>
{render_header("")}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">World Clock</a> <span>/</span> <span>Disclaimer</span></nav>
  <section class="legal-hero">
    <h1>Technical &amp; Informational Disclaimer</h1>
    <p class="hero-sub">Last updated: {BUILD_DATE_ISO}. Understand the precision boundaries of browser-based clocks and solar twilight calculations.</p>
  </section>
  <section class="content-section">
    <div class="solar-callout">
      <strong>Device Clock Dependency:</strong> Because {SITE_NAME} runs without continuous NTP server polling, displayed seconds inherit the accuracy of your device's operating system clock and local IANA timezone patch.
    </div>
    <h2>Accuracy &amp; Usage Boundaries</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Metric</th><th>Intended Use</th><th>Not Certified For</th></tr></thead>
        <tbody>
          <tr><td>Live City &amp; Country Clocks</td><td>Travel planning, remote work, everyday scheduling</td><td>Legal filing timestamps, financial clearing, aviation dispatch</td></tr>
          <tr><td>Sunrise / Sunset &amp; Terminator</td><td>Daylight awareness and photography planning</td><td>Marine navigation, religious prayer precision without local horizon check</td></tr>
          <tr><td>Workweek &amp; Dial Codes</td><td>General international business reference</td><td>Binding commercial contract SLAs or emergency routing</td></tr>
        </tbody>
      </table>
    </div>
    <h2>Non-Affiliation Notice</h2>
    <p>{SITE_NAME} is an independent reference project and is not affiliated with, endorsed by, or officially connected to IANA, NOAA, NIST, Google, transit authorities, airlines, or any national timekeeping agency. All information is provided on an "as is" basis without warranty of uninterrupted accuracy.</p>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

    # 5. /terms/ - Permitted vs Prohibited Grid + Governing Law India
    t_title = f"Terms and Conditions | {SITE_NAME}"
    t_desc = f"Terms of use, acceptable automated access guidelines, intellectual property, liability limits, and governing law for {SITE_NAME}."
    t_canon = f"{SITE_URL}/terms/"
    t_graph = [
        {"@type": "WebPage", "name": t_title, "url": t_canon, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "Terms and Conditions", "item": t_canon},
            ],
        },
    ]
    pages["terms"] = f"""{render_head(t_title, t_desc, t_canon, hashes["styles.css"], t_graph)}
<body>
{render_header("")}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb"><a href="/">World Clock</a> <span>/</span> <span>Terms and Conditions</span></nav>
  <section class="legal-hero">
    <h1>Terms and Conditions</h1>
    <p class="hero-sub">Last updated: {BUILD_DATE_ISO}. By accessing {SITE_NAME}, you agree to these plain-English terms of service.</p>
  </section>
  <section class="grid-2">
    <div class="card">
      <h2>Permitted Use</h2>
      <ul>
        <li>Checking personal, academic, or commercial world clocks and time differences in any standard browser.</li>
        <li>Bookmarking or linking directly to country, region, or city pages.</li>
        <li>Inspecting standard public indexing files (<code>robots.txt</code>, <code>sitemap.xml</code>, <code>llms.txt</code>).</li>
      </ul>
    </div>
    <div class="card">
      <h2>Prohibited Use</h2>
      <ul>
        <li>Automated high-frequency scraping or denial-of-service requests against static hosting endpoints.</li>
        <li>Repackaging or mirroring the entire generated site under a competing deceptive brand.</li>
        <li>Bypassing or interfering with advertising scripts or security headers.</li>
      </ul>
    </div>
  </section>
  <section class="content-section">
    <h2>Limitation of Liability &amp; Governing Law</h2>
    <p>To the fullest extent permitted by applicable law, {SITE_NAME} and its creator shall not be liable for any direct, indirect, incidental, or consequential damages resulting from missed flights, scheduling conflicts, or reliance on calculated clock or solar data.</p>
    <p>These Terms and Conditions are governed by and construed in accordance with the laws of India, without regard to conflict-of-law principles. Questions may be sent to <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

    return pages


def write_root_infra(urls: list[str], combined_ver: str) -> None:
    (ROOT / "CNAME").write_text("whattimeisitin.maharashtraboardsolutions.net\n", encoding="utf-8")
    (ROOT / "ads.txt").write_text(f"google.com, {ADSENSE_PUB}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    (ROOT / "robots.txt").write_text(
        f"""User-agent: *
Allow: /

User-agent: Googlebot
Allow: /

User-agent: GPTBot
Allow: /

User-agent: OAI-SearchBot
Allow: /

User-agent: ChatGPT-User
Allow: /

User-agent: ClaudeBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Google-Extended
Allow: /

User-agent: Applebot-Extended
Allow: /

Sitemap: {SITE_URL}/sitemap.xml
""",
        encoding="utf-8",
    )

    manifest = {
        "name": f"{SITE_NAME} - Live World Clock",
        "short_name": SITE_NAME,
        "description": "Live world clock with seconds, interactive day/night terminator map, and local time across 220+ global cities and countries.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#f6f7fb",
        "theme_color": "#3730a3",
        "icons": [
            {"src": "/assets/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/assets/img/icon-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/assets/img/icon.svg", "sizes": "any", "type": "image/svg+xml"},
        ],
    }
    (ROOT / "site.webmanifest").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    (ROOT / "llms.txt").write_text(
        f"""# {SITE_NAME}

> Live English-only Global World Clock for checking exact local time right now across 220+ countries, multi-zone states, and major cities.

## Core Capabilities
- Instant search across 220+ global locations, airport IATA codes, and aliases
- Client-side IANA tzdb clocks with live seconds, 12h/24h switch, and -12h to +12h Time Scrubber
- Interactive Day/Night SVG World Terminator Map and NOAA solar sunrise/sunset/daylight telemetry
- Dedicated non-doorway country, region, and city clock pages with multi-zone sub-clocks and DST transition dates

## Key Routes
- Home Workbench: {SITE_URL}/
- Countries & Regions Directory: {SITE_URL}/countries/
- Major Cities Directory: {SITE_URL}/cities/
- About & Methodology: {SITE_URL}/about/
- Sitemap: {SITE_URL}/sitemap.xml
""",
        encoding="utf-8",
    )

    # Network-First Service Worker with deterministic ASSET_VER
    (ROOT / "sw.js").write_text(
        f"""const ASSET_VER = "{combined_ver}";
const CACHE_NAME = "wti-clock-" + ASSET_VER;

self.addEventListener("install", (event) => {{
  self.skipWaiting();
}});

self.addEventListener("activate", (event) => {{
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
}});

self.addEventListener("fetch", (event) => {{
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(event.request)
      .then((res) => {{
        if (res && res.status === 200 && res.type === "basic") {{
          const copy = res.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }}
        return res;
      }})
      .catch(() => caches.match(event.request))
  );
}});
""",
        encoding="utf-8",
    )

    url_entries = []
    for u in urls:
        prio = "1.0" if u == f"{SITE_URL}/" else ("0.9" if u.endswith(("/countries/", "/cities/")) else ("0.8" if "/time/" in u else "0.4"))
        url_entries.append(
            f"  <url>\n    <loc>{esc(u)}</loc>\n    <lastmod>{BUILD_DATE_ISO}</lastmod>\n    <priority>{prio}</priority>\n  </url>"
        )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(url_entries)
        + "\n</urlset>\n",
        encoding="utf-8",
    )


def main() -> None:
    if not DATA_FILE.is_file():
        raise FileNotFoundError(f"Missing {DATA_FILE}; wait for @clock-engine-dev to generate locations_db.json")

    db = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    locations: list[dict] = db["locations"] if isinstance(db, dict) and "locations" in db else db
    loc_by_url = {item["url"]: item for item in locations}

    # Compute asset SHA-256 hashes
    css_path = ROOT / "assets" / "css" / "styles.css"
    data_js_path = ROOT / "assets" / "js" / "locations-data.js"
    eng_js_path = ROOT / "assets" / "js" / "clock-engine.js"
    ui_js_path = ROOT / "assets" / "js" / "clock-ui.js"

    for req in (css_path, data_js_path, eng_js_path, ui_js_path):
        if not req.is_file():
            raise FileNotFoundError(f"Missing required asset: {req}")

    hashes = {
        "styles.css": sha8(css_path),
        "locations-data.js": sha8(data_js_path),
        "clock-engine.js": sha8(eng_js_path),
        "clock-ui.js": sha8(ui_js_path),
    }
    combined_ver = hashlib.sha256("".join(hashes.values()).encode("utf-8")).hexdigest()[:8]

    # Clean previously generated /time/, /countries/, /cities/ folders to avoid stale orphan HTMLs
    for stale_dir in ["time", "countries", "cities"]:
        p = ROOT / stale_dir
        if p.exists():
            shutil.rmtree(p)

    all_urls: list[str] = []

    # 1. Homepage
    (ROOT / "index.html").write_text(build_homepage(locations, loc_by_url, hashes), encoding="utf-8")
    all_urls.append(f"{SITE_URL}/")

    # 2. Directory hubs
    for hub in ("countries", "cities"):
        hub_dir = ROOT / hub
        hub_dir.mkdir(parents=True, exist_ok=True)
        (hub_dir / "index.html").write_text(build_directory_page(hub, locations, hashes), encoding="utf-8")
        all_urls.append(f"{SITE_URL}/{hub}/")

    # 3. Location pages
    for loc in locations:
        rel_dir = loc["url"].strip("/")
        out_dir = ROOT / rel_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(build_location_page(loc, loc_by_url, hashes), encoding="utf-8")
        all_urls.append(f"{SITE_URL}{loc['url']}")

    # 4. Legal pages
    legal_pages = build_legal_pages(locations, hashes)
    for slug, html_str in legal_pages.items():
        ldir = ROOT / slug
        ldir.mkdir(parents=True, exist_ok=True)
        (ldir / "index.html").write_text(html_str, encoding="utf-8")
        all_urls.append(f"{SITE_URL}/{slug}/")

    # 5. Root infra & sitemap
    write_root_infra(all_urls, combined_ver)

    print(
        f"BUILD_SUCCESS locations={len(locations)} total_urls={len(all_urls)} "
        f"asset_ver={combined_ver} hashes={hashes}"
    )


if __name__ == "__main__":
    main()

"""Static Site Generator for WhatTimeIsItIn V2 (English-Only Global World Clock)."""
from __future__ import annotations

import hashlib
import html
import json
import math
import re
import shutil
from collections import Counter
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

TIER1_SLUGS = {
    "united-kingdom", "india", "united-states", "canada", "australia",
    "mexico", "brazil", "russia", "japan", "iran",
    "california", "texas", "florida", "new-york", "ohio", "hawaii", "alabama",
    "london", "dubai", "tokyo", "los-angeles", "houston", "paris", "chicago",
    "sydney", "delhi", "toronto",
}

BILATERAL_PAIRS = [
    ("india-vs-usa", "India", "/time/india/", "United States (Eastern)", "/time/united-states/", "India Time vs USA Time Now: IST to US Time Difference"),
    ("india-vs-est", "India", "/time/india/", "EST (New York)", "/time/new-york/", "India Time vs EST Now: IST to Eastern Time Difference"),
    ("india-vs-uk", "India", "/time/india/", "United Kingdom", "/time/united-kingdom/", "India Time vs UK Time Now: IST to London GMT/BST Difference"),
    ("india-vs-dubai", "India", "/time/india/", "Dubai (UAE)", "/time/dubai/", "India Time vs Dubai Time Now: IST to GST Difference"),
    ("london-vs-new-york", "London", "/time/london/", "New York", "/time/new-york/", "London Time vs New York Time Now: UK to NYC Difference"),
    ("brazil-vs-est", "Brazil (Brasilia)", "/time/brazil/", "EST (Miami / Eastern)", "/time/united-states/florida/", "Brazil Time vs EST Now: BRT to Eastern Time Difference"),
    ("brazil-vs-new-york", "Brazil (Brasilia)", "/time/brazil/", "New York", "/time/new-york/", "Brazil Time vs New York Time Now: BRT to NYC Difference"),
    ("brazil-vs-uk", "Brazil (Brasilia)", "/time/brazil/", "United Kingdom", "/time/united-kingdom/", "Brazil Time vs UK Time Now: BRT to London Difference"),
    ("brazil-vs-india", "Brazil (Brasilia)", "/time/brazil/", "India", "/time/india/", "Brazil Time vs India Time Now: BRT to IST Difference"),
    ("tokyo-vs-new-york", "Tokyo", "/time/tokyo/", "New York", "/time/new-york/", "Tokyo Time vs New York Time Now: JST to NYC Difference"),
    ("california-vs-new-york", "California", "/time/united-states/california/", "New York", "/time/new-york/", "California Time vs New York Time Now: PT to ET Difference"),
    ("california-vs-india", "California", "/time/united-states/california/", "India", "/time/india/", "California Time vs India Time Now: PT to IST Difference"),
    ("canada-vs-uk", "Canada (Toronto)", "/time/canada/", "United Kingdom", "/time/united-kingdom/", "Canada Time vs UK Time Now: ET/PT to London Difference"),
    ("canada-vs-india", "Canada (Toronto)", "/time/canada/", "India", "/time/india/", "Canada Time vs India Time Now: Canada to IST Difference"),
    ("russia-vs-india", "Russia (Moscow)", "/time/russia/", "India", "/time/india/", "Russia Time vs India Time Now: MSK to IST Difference"),
    ("pakistan-vs-usa", "Pakistan", "/time/pakistan/", "United States (Eastern)", "/time/united-states/", "Pakistan Time vs USA Time Now: PKT to US Difference"),
]

UK_TERRITORIES = [
    ("Isle of Man", "Crown Dependency", "Europe/Isle_of_Man", "Douglas"),
    ("Jersey", "Crown Dependency", "Europe/Jersey", "Saint Helier"),
    ("Guernsey", "Crown Dependency", "Europe/Guernsey", "Saint Peter Port"),
    ("Gibraltar", "Overseas Territory", "Europe/Gibraltar", "Gibraltar"),
    ("Bermuda", "Overseas Territory", "Atlantic/Bermuda", "Hamilton"),
    ("Cayman Islands", "Overseas Territory", "America/Cayman", "George Town"),
    ("Turks and Caicos", "Overseas Territory", "America/Grand_Turk", "Cockburn Town"),
    ("British Virgin Islands", "Overseas Territory", "America/Tortola", "Road Town"),
    ("Anguilla", "Overseas Territory", "America/Anguilla", "The Valley"),
    ("Montserrat", "Overseas Territory", "America/Montserrat", "Plymouth / Brades"),
    ("Falkland Islands", "Overseas Territory", "Atlantic/Stanley", "Stanley"),
    ("Saint Helena", "Overseas Territory", "Atlantic/St_Helena", "Jamestown"),
    ("South Georgia", "Overseas Territory", "Atlantic/South_Georgia", "King Edward Point"),
    ("Pitcairn Islands", "Overseas Territory", "Pacific/Pitcairn", "Adamstown"),
    ("British Indian Ocean Territory", "Overseas Territory", "Indian/Chagos", "Diego Garcia"),
]

US_ZONE_BANDS = [
    ("Pacific Time (PT)", "America/Los_Angeles", "band-solar", "CA, WA, OR, NV"),
    ("Mountain Time (MT)", "America/Denver", "band-day", "CO, UT, NM, AZ*, ID, MT"),
    ("Central Time (CT)", "America/Chicago", "band-accent", "TX, IL, TN, AL, MN, MO, LA"),
    ("Eastern Time (ET)", "America/New_York", "band-accent", "NY, FL, GA, NC, VA, OH, PA, MI"),
    ("Alaska Time (AKT)", "America/Anchorage", "band-solar", "AK (Mainland)"),
    ("Hawaii Time (HST)", "Pacific/Honolulu", "band-day", "HI (Year-Round Standard)"),
]

CITY_MULTI_AIRPORTS = {
    "london": "LHR (Heathrow), LGW (Gatwick), STN (Stansted), LTN (Luton), LCY (City)",
    "new-york": "JFK (Kennedy), EWR (Newark Liberty), LGA (LaGuardia)",
    "tokyo": "HND (Haneda), NRT (Narita)",
    "paris": "CDG (Charles de Gaulle), ORY (Orly), BVA (Beauvais)",
    "los-angeles": "LAX (Los Angeles), BUR (Burbank), SNA (Orange County), ONT (Ontario)",
    "chicago": "ORD (O'Hare), MDW (Midway)",
    "houston": "IAH (Bush Intercontinental), HOU (Hobby)",
    "dubai": "DXB (Dubai International), DWC (Al Maktoum)",
    "toronto": "YYZ (Pearson), YTZ (Billy Bishop), YHM (Hamilton)",
    "washington-dc": "IAD (Dulles), DCA (Reagan National), BWI (Baltimore/Washington)",
    "milan": "MXP (Malpensa), LIN (Linate), BGY (Bergamo)",
    "moscow": "SVO (Sheremetyevo), DME (Domodedovo), VKO (Vnukovo)",
    "sao-paulo": "GRU (Guarulhos), CGH (Congonhas), VCP (Viracopos)",
    "melbourne": "MEL (Tullamarine), AVV (Avalon)",
    "guadalajara": "GDL (Miguel Hidalgo y Costilla International)",
    "puerto-vallarta": "PVR (Licenciado Gustavo Diaz Ordaz International)",
}

STATE_BORDER_NOTES = {
    "alabama": ("Georgia (ET, +1h ahead) and Florida Panhandle (CT, same time) / Tennessee (CT/ET split)", "Most of Alabama uses Central Time (CT), yet Phenix City and neighboring Russell County suburbs informally operate on Eastern Time (+1h) to match Columbus, Georgia across the Chattahoochee River."),
    "arizona": ("California & Nevada (PT, 0h in summer / -1h in winter), New Mexico & Utah (MT, +1h in summer)", "Arizona stays on Mountain Standard Time (UTC-07:00) all year except for the Navajo Nation in northeastern Arizona, which observes Daylight Saving Time while the Hopi Reservation inside it stays fixed."),
    "indiana": ("Illinois (CT, -1h), Ohio & Kentucky eastern counties (ET, same time)", "Indiana spans two time zones: 80 counties run on Eastern Time while 12 northwestern and southwestern counties near Chicago and Evansville run on Central Time (-1h)."),
    "michigan": ("Wisconsin (CT, -1h) and Ontario / Ohio (ET, same time)", "Most of Michigan uses Eastern Time, except four Upper Peninsula counties bordering Wisconsin (Gogebic, Iron, Dickinson, and Menominee) which follow Central Time."),
    "tennessee": ("Georgia & North Carolina (ET, +1h from Nashville), Arkansas & Mississippi (CT)", "Tennessee splits across two zones: West and Middle Tennessee (Nashville, Memphis) use Central Time, while East Tennessee (Knoxville, Chattanooga) sits one hour ahead on Eastern Time."),
    "florida": ("Georgia & Alabama (CT in western Panhandle vs ET in peninsula)", "Peninsular Florida (Miami, Orlando, Tampa) uses Eastern Time, while the western Panhandle west of the Apalachicola River (Pensacola, Panama City) operates on Central Time (-1h)."),
    "texas": ("New Mexico (MT, -1h from Dallas/Houston), Oklahoma & Louisiana (CT, same time)", "Nearly all of Texas uses Central Time, but El Paso and Hudspeth counties in far West Texas follow Mountain Time (-1h) alongside neighboring New Mexico."),
    "georgia": ("Alabama (CT, -1h), Florida/South Carolina/North Carolina/Tennessee east (ET)", "Georgia (US State) observes Eastern Time statewide, creating a 1-hour jump when crossing westward into most of Alabama."),
    "north-carolina": ("Virginia, South Carolina, eastern Tennessee (ET, same time)", "North Carolina operates uniformly on Eastern Time (EST/EDT) from the Outer Banks to Asheville."),
    "california": ("Nevada & Oregon (PT, same time), Arizona (0h summer / +1h winter)", "California uses Pacific Time statewide, matching Nevada and Oregon while sitting 1 hour behind Arizona during winter standard months."),
    "hawaii": ("US West Coast (PT, +2h winter / +3h summer), US East Coast (ET, +5h winter / +6h summer)", "Hawaii stays on Hawaii-Aleutian Standard Time (UTC-10:00) year-round without DST, shifting its gap against mainland US cities every March and November."),
    "scotland": ("England & Wales (GMT/BST, identical clock), Ireland (GMT/IST, identical clock)", "Scotland keeps identical legal clock time to London year-round, though its northern latitude (55N to 60N) delivers up to 18+ hours of daylight in June and short 6-hour days in December."),
    "queensland": ("New South Wales & Victoria (AEDT +1h in southern summer / AEST same in winter)", "Queensland rejects Daylight Saving Time and stays on AEST (UTC+10:00) all year, putting Brisbane 1 hour behind Sydney and Melbourne from October to April."),
}

HOLIDAY_CALENDARS = {
    "US": [("New Year's Day", "Jan 1"), ("Memorial Day", "Last Mon May"), ("Independence Day", "Jul 4"), ("Labor Day", "1st Mon Sep"), ("Thanksgiving", "4th Thu Nov"), ("Christmas Day", "Dec 25")],
    "GB": [("New Year's Day", "Jan 1"), ("Good Friday", "Spring Movable"), ("Early May Bank Holiday", "1st Mon May"), ("Spring Bank Holiday", "Last Mon May"), ("Summer Bank Holiday", "Last Mon Aug"), ("Christmas Day", "Dec 25")],
    "IN": [("Republic Day", "Jan 26"), ("Holi", "March Lunar"), ("Independence Day", "Aug 15"), ("Gandhi Jayanti", "Oct 2"), ("Diwali", "Oct/Nov Lunar"), ("Christmas Day", "Dec 25")],
    "BR": [("New Year's Day", "Jan 1"), ("Carnival", "Feb/Mar Movable"), ("Tiradentes Day", "Apr 21"), ("Labor Day", "May 1"), ("Independence Day", "Sep 7"), ("Proclamation of Republic", "Nov 15")],
    "MX": [("New Year's Day", "Jan 1"), ("Constitution Day", "1st Mon Feb"), ("Benito Juarez Day", "3rd Mon Mar"), ("Labor Day", "May 1"), ("Independence Day", "Sep 16"), ("Revolution Day", "3rd Mon Nov")],
    "CA": [("New Year's Day", "Jan 1"), ("Victoria Day", "Mon before May 25"), ("Canada Day", "Jul 1"), ("Labour Day", "1st Mon Sep"), ("Thanksgiving", "2nd Mon Oct"), ("Christmas Day", "Dec 25")],
    "AU": [("New Year's Day", "Jan 1"), ("Australia Day", "Jan 26"), ("ANZAC Day", "Apr 25"), ("King's Birthday", "2nd Mon Jun"), ("Christmas Day", "Dec 25"), ("Boxing Day", "Dec 26")],
    "JP": [("New Year's Day", "Jan 1"), ("Coming of Age Day", "2nd Mon Jan"), ("Showa Day", "Apr 29"), ("Constitution Memorial Day", "May 3"), ("Marine Day", "3rd Mon Jul"), ("Culture Day", "Nov 3")],
    "AE": [("New Year's Day", "Jan 1"), ("Eid al-Fitr", "Hijri Lunar"), ("Arafat Day & Eid al-Adha", "Hijri Lunar"), ("Islamic New Year", "Hijri Lunar"), ("Commemoration Day", "Nov 30"), ("UAE National Day", "Dec 2-3")],
    "DE": [("New Year's Day", "Jan 1"), ("Good Friday", "Spring Movable"), ("Labour Day", "May 1"), ("German Unity Day", "Oct 3"), ("Christmas Day", "Dec 25"), ("Boxing Day", "Dec 26")],
    "FR": [("New Year's Day", "Jan 1"), ("Labour Day", "May 1"), ("Victory in Europe Day", "May 8"), ("Bastille Day", "Jul 14"), ("All Saints' Day", "Nov 1"), ("Armistice Day", "Nov 11")],
    "RU": [("New Year Holiday", "Jan 1-8"), ("Defender of the Fatherland", "Feb 23"), ("International Women's Day", "Mar 8"), ("Spring & Labour Day", "May 1"), ("Victory Day", "May 9"), ("Russia Day", "Jun 12")],
    "IR": [("Nowruz (Persian New Year)", "Mar 20-24"), ("Islamic Republic Day", "Apr 1"), ("Nature Day (Sizdah Bedar)", "Apr 2"), ("Eid al-Fitr", "Hijri Lunar"), ("Oil Nationalization Day", "Mar 20"), ("Ashura", "Hijri Lunar")],
    "CN": [("New Year's Day", "Jan 1"), ("Chinese New Year", "Jan/Feb Lunar"), ("Qingming Festival", "Apr 4-5"), ("Labour Day", "May 1"), ("Dragon Boat Festival", "May/Jun Lunar"), ("National Day Golden Week", "Oct 1-7")],
}

WORLD_ZONE_ROWS = [
    ("UTC-12:00", "IDLW", "Baker Island, Howland Island (Uninhabited)", "Fixed", "/time/honolulu/"),
    ("UTC-11:00", "SST / NUT", "American Samoa, Niue", "Fixed", "/time/honolulu/"),
    ("UTC-10:00", "HST / CKT", "Hawaii (USA), Cook Islands, Tahiti", "Fixed", "/time/united-states/hawaii/"),
    ("UTC-09:30", "MART", "Marquesas Islands (French Polynesia)", "Fixed", "/time/france/"),
    ("UTC-09:00", "AKST / AKDT", "Alaska (USA), Gambier Islands", "DST (US)", "/time/united-states/alaska/"),
    ("UTC-08:00", "PST / PDT", "Los Angeles, Vancouver, Tijuana, Seattle", "DST (NA)", "/time/los-angeles/"),
    ("UTC-07:00", "MST / MDT", "Denver, Phoenix (Fixed), Calgary, Mazatlan", "Mixed DST", "/time/united-states/arizona/"),
    ("UTC-06:00", "CST / CDT", "Chicago, Dallas, Mexico City (Fixed), Winnipeg", "Mixed DST", "/time/chicago/"),
    ("UTC-05:00", "EST / EDT", "New York, Toronto, Miami, Lima, Bogota", "Mixed DST", "/time/new-york/"),
    ("UTC-04:00", "AST / CLT / AMT", "Halifax, Santiago, Caracas, Manaus, San Juan", "Mixed DST", "/time/canada/"),
    ("UTC-03:30", "NST / NDT", "Newfoundland & Labrador (Canada)", "DST (NA)", "/time/canada/"),
    ("UTC-03:00", "BRT / ART", "Sao Paulo, Rio de Janeiro, Buenos Aires, Montevideo", "Mostly Fixed", "/time/brazil/"),
    ("UTC-02:00", "FNT / GST", "Fernando de Noronha (Brazil), South Georgia", "Fixed", "/time/brazil/"),
    ("UTC-01:00", "AZOT / CVT", "Azores (Portugal), Cape Verde", "Mixed DST", "/time/portugal/"),
    ("UTC+00:00", "GMT / BST / UTC", "London, Dublin, Lisbon, Reykjavik, Accra", "Mixed DST", "/time/united-kingdom/"),
    ("UTC+01:00", "CET / WAT", "Paris, Berlin, Madrid, Rome, Lagos, Zurich", "Mixed DST", "/time/germany/"),
    ("UTC+02:00", "EET / SAST / CAT", "Athens, Bucharest, Kyiv, Cairo, Johannesburg", "Mixed DST", "/time/ukraine/"),
    ("UTC+03:00", "MSK / AST / EAT", "Moscow, Istanbul, Riyadh, Doha, Nairobi", "Fixed", "/time/russia/"),
    ("UTC+03:30", "IRST", "Tehran, Iran (Standard Meridian 52.5E)", "Fixed", "/time/iran/"),
    ("UTC+04:00", "GST / AZT", "Dubai, Abu Dhabi, Baku, Tbilisi, Muscat", "Fixed", "/time/dubai/"),
    ("UTC+04:30", "AFT", "Kabul, Afghanistan", "Fixed", "/time/afghanistan/"),
    ("UTC+05:00", "PKT / UZT", "Karachi, Islamabad, Tashkent, Yekaterinburg", "Fixed", "/time/pakistan/"),
    ("UTC+05:30", "IST / SLST", "New Delhi, Mumbai, Bengaluru, Colombo", "Fixed", "/time/india/"),
    ("UTC+05:45", "NPT", "Kathmandu, Nepal", "Fixed", "/time/nepal/"),
    ("UTC+06:00", "BST / KGT", "Dhaka, Almaty, Bishkek, Omsk", "Fixed", "/time/bangladesh/"),
    ("UTC+06:30", "MMT / CCT", "Yangon (Myanmar), Cocos Islands", "Fixed", "/time/myanmar/"),
    ("UTC+07:00", "ICT / WIB", "Bangkok, Jakarta, Ho Chi Minh City, Hanoi", "Fixed", "/time/thailand/"),
    ("UTC+08:00", "CST / SGT / AWST", "Beijing, Singapore, Hong Kong, Manila, Perth", "Fixed", "/time/singapore/"),
    ("UTC+08:45", "ACWST", "Eucla (Western Australia border town)", "Fixed", "/time/australia/"),
    ("UTC+09:00", "JST / KST / WIT", "Tokyo, Osaka, Seoul, Jayapura", "Fixed", "/time/tokyo/"),
    ("UTC+09:30", "ACST / ACDT", "Adelaide, Darwin (Fixed), Alice Springs", "Mixed DST", "/time/australia/"),
    ("UTC+10:00", "AEST / AEDT", "Sydney, Melbourne, Brisbane (Fixed), Vladivostok", "Mixed DST", "/time/sydney/"),
    ("UTC+10:30", "LHST / LHDT", "Lord Howe Island (30-min DST shift)", "DST (AU)", "/time/australia/"),
    ("UTC+11:00", "SBT / NCT", "Solomon Islands, New Caledonia, Magadan", "Fixed", "/time/russia/"),
    ("UTC+12:00", "NZST / FJT", "Auckland, Wellington, Fiji, Kamchatka", "Mixed DST", "/time/new-zealand/"),
    ("UTC+12:45", "CHAST / CHADT", "Chatham Islands (New Zealand)", "DST (NZ)", "/time/new-zealand/"),
    ("UTC+13:00", "TOT / WST", "Tonga, Samoa, Phoenix Islands (Kiribati)", "Fixed", "/time/fiji/"),
    ("UTC+14:00", "LINT", "Line Islands (Kiritimati, Kiribati)", "Fixed", "/time/fiji/"),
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


def format_hm(min_val: int) -> str:
    min_mod = min_val % 1440
    return f"{min_mod // 60:02d}:{min_mod % 60:02d}"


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


def compass_dir(deg: float) -> str:
    dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return dirs[int(((deg % 360) + 22.5) // 45) % 8]


def compute_moon_phase(dt_utc: datetime) -> str:
    synodic = 29.53058867
    ref = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)
    days = (dt_utc - ref).total_seconds() / 86400.0
    age = days % synodic
    frac = age / synodic
    illum = int(round((1.0 - math.cos(2.0 * math.pi * frac)) * 50.0))
    if age < 1.85 or age >= 27.68:
        name = "New Moon"
    elif age < 5.54:
        name = "Waxing Crescent"
    elif age < 9.23:
        name = "First Quarter"
    elif age < 12.92:
        name = "Waxing Gibbous"
    elif age < 16.61:
        name = "Full Moon"
    elif age < 20.30:
        name = "Waning Gibbous"
    elif age < 23.99:
        name = "Last Quarter"
    else:
        name = "Waning Crescent"
    return f"{name} ({illum}%)"


def _solar_raw(lat: float, lon: float, iana: str, dt_utc: datetime) -> dict:
    tz = ZoneInfo(iana)
    local_dt = dt_utc.astimezone(tz)
    doy = local_dt.timetuple().tm_yday
    off_hours = (local_dt.utcoffset() or timedelta(0)).total_seconds() / 3600.0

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
    cos_ha = (math.cos(math.radians(90.833)) / (math.cos(lat_rad) * math.cos(decl))) - math.tan(lat_rad) * math.tan(decl)
    cos_civil = (math.cos(math.radians(96.0)) / (math.cos(lat_rad) * math.cos(decl))) - math.tan(lat_rad) * math.tan(decl)
    noon_min = 720.0 - 4.0 * lon - eqtime + off_hours * 60.0

    tst = (local_dt.hour * 60 + local_dt.minute + local_dt.second / 60.0) + eqtime + 4.0 * lon - 60.0 * off_hours
    ha_now_deg = (tst / 4.0) - 180.0
    ha_now = math.radians(ha_now_deg)
    sin_alt = math.sin(lat_rad) * math.sin(decl) + math.cos(lat_rad) * math.cos(decl) * math.cos(ha_now)
    alt_rad = math.asin(max(-1.0, min(1.0, sin_alt)))
    alt_deg = math.degrees(alt_rad)

    cos_az = (math.sin(decl) - math.sin(lat_rad) * math.sin(alt_rad)) / max(1e-6, math.cos(lat_rad) * math.cos(alt_rad))
    az_deg = math.degrees(math.acos(max(-1.0, min(1.0, cos_az))))
    if math.sin(ha_now) > 0:
        az_deg = 360.0 - az_deg

    day_sec = 0 if cos_ha > 1.0 else (86400 if cos_ha < -1.0 else int(round(8.0 * math.degrees(math.acos(cos_ha)) * 60.0)))
    return {
        "cos_ha": cos_ha,
        "cos_civil": cos_civil,
        "noon_min": noon_min,
        "alt_deg": alt_deg,
        "az_deg": az_deg,
        "day_sec": day_sec,
        "decl": decl,
    }


def compute_solar_noaa(lat: float, lon: float, iana: str, dt_utc: datetime) -> dict:
    """NOAA Solar Equations computing Sunrise, Sunset, Civil Dusk, Daylight Delta, Moon, and Sun Bearing."""
    cur = _solar_raw(lat, lon, iana, dt_utc)
    prev = _solar_raw(lat, lon, iana, dt_utc - timedelta(days=1))

    def fmt_min(m: float) -> str:
        m_mod = m % 1440.0
        hh = int(m_mod // 60)
        mm = int(round(m_mod % 60))
        if mm == 60:
            hh = (hh + 1) % 24
            mm = 0
        return f"{hh:02d}:{mm:02d}"

    cos_ha = cur["cos_ha"]
    cos_civil = cur["cos_civil"]
    noon_min = cur["noon_min"]
    alt_deg = cur["alt_deg"]
    az_deg = cur["az_deg"]

    if cos_ha > 1.0:
        sunrise, sunset, day_len = "Polar Night", "Polar Night", "0h 00m"
    elif cos_ha < -1.0:
        sunrise, sunset, day_len = "Midnight Sun", "Midnight Sun", "24h 00m"
    else:
        ha_deg = math.degrees(math.acos(cos_ha))
        sunrise = fmt_min(noon_min - 4.0 * ha_deg)
        sunset = fmt_min(noon_min + 4.0 * ha_deg)
        day_len_min = int(round(8.0 * ha_deg))
        day_len = f"{day_len_min // 60}h {day_len_min % 60:02d}m"

    if cos_civil > 1.0:
        civil_dusk = "Polar Night"
    elif cos_civil < -1.0:
        civil_dusk = "Continuous Twilight"
    else:
        civil_ha = math.degrees(math.acos(cos_civil))
        civil_dusk = fmt_min(noon_min + 4.0 * civil_ha)

    diff_sec = cur["day_sec"] - prev["day_sec"]
    if abs(diff_sec) < 3:
        delta_str = "Steady (near solstice)"
    else:
        sign = "+" if diff_sec > 0 else "-"
        ad = abs(diff_sec)
        dm, ds = divmod(ad, 60)
        dir_w = "longer" if diff_sec > 0 else "shorter"
        delta_str = f"{sign}{dm}m {ds:02d}s {dir_w}" if dm else f"{sign}{ds}s {dir_w}"

    return {
        "sunrise": sunrise,
        "sunset": sunset,
        "civil_dusk": civil_dusk,
        "solar_noon": fmt_min(noon_min),
        "day_length": day_len,
        "daylight_delta": delta_str,
        "altitude": f"{alt_deg:.1f} deg",
        "azimuth": f"{int(round(az_deg))} deg {compass_dir(az_deg)}",
        "moon_phase": compute_moon_phase(dt_utc),
        "is_daylight": alt_deg > -0.833,
    }


def world_map_svg(focus_lat: float | None = None, focus_lon: float | None = None, focus_name: str = "") -> str:
    """Equirectangular vector continent paths on 1000x500 canvas."""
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
      <path d="M 42 75 L 88 58 L 155 55 L 222 62 L 285 56 L 315 80 L 302 108 L 325 128 L 286 154 L 265 182 L 240 202 L 226 226 L 266 232 L 278 242 L 245 245 L 218 228 L 195 204 L 165 190 L 146 154 L 122 128 L 82 114 L 46 105 Z"/>
      <path d="M 326 22 L 408 16 L 434 38 L 405 72 L 368 88 L 344 74 L 330 48 Z"/>
      <path d="M 278 222 L 318 226 L 362 248 L 402 272 L 392 312 L 362 356 L 336 402 L 316 446 L 302 442 L 298 388 L 284 340 L 268 286 L 262 248 Z"/>
      <path d="M 476 92 L 494 88 L 498 112 L 480 116 Z M 462 98 L 472 98 L 470 112 L 460 110 Z"/>
      <path d="M 478 148 L 484 126 L 512 110 L 526 80 L 560 56 L 604 54 L 614 88 L 584 114 L 598 136 L 578 152 L 548 156 L 534 146 L 512 152 L 488 152 Z"/>
      <path d="M 454 162 L 492 154 L 542 162 L 588 174 L 614 206 L 642 222 L 622 258 L 604 298 L 582 346 L 556 346 L 540 310 L 534 268 L 512 244 L 466 228 L 448 198 Z M 622 302 L 634 298 L 628 332 L 616 330 Z"/>
      <path d="M 588 148 L 614 134 L 614 96 L 612 52 L 690 42 L 785 44 L 882 54 L 948 64 L 938 92 L 888 110 L 856 142 L 840 162 L 826 184 L 792 204 L 764 218 L 742 206 L 714 236 L 698 214 L 668 188 L 636 202 L 604 188 L 592 168 Z"/>
      <path d="M 884 126 L 900 118 L 906 138 L 892 158 L 876 164 L 876 144 Z"/>
      <path d="M 768 238 L 792 244 L 802 260 L 774 262 Z M 812 240 L 834 236 L 832 258 L 810 256 Z M 840 206 L 852 204 L 856 226 L 842 226 Z M 860 258 L 896 266 L 894 282 L 858 272 Z"/>
      <path d="M 818 320 L 866 296 L 904 302 L 926 336 L 914 374 L 878 386 L 840 374 L 812 356 Z"/>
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
  <link rel="alternate" hreflang="en" href="{esc(canonical)}">
  <link rel="alternate" hreflang="x-default" href="{esc(canonical)}">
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
      <a href="/compare/"{cur("compare")}>Compare</a>
      <a href="/world-time-zones/"{cur("zones")}>Time Zones</a>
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
    fs_overlay = """<div id="fullscreen-overlay" hidden role="dialog" aria-modal="true" aria-label="Fullscreen Wall Clock">
  <div class="fs-inner">
    <div id="fs-place">World Clock</div>
    <div id="fs-time">00:00:00</div>
    <div id="fs-companion"></div>
    <div id="fs-date"></div>
    <button type="button" id="fs-close-btn">Exit Fullscreen (Esc)</button>
  </div>
</div>"""
    return f"""<footer class="site-footer">
  <div class="container footer-grid">
    <div>&copy; 2026 {SITE_NAME}. Developed by <a href="https://akshaypimple8805.github.io/" rel="noopener">Akshay Pimple</a>.</div>
    <nav class="footer-links" aria-label="Footer navigation">
      <a href="/countries/">All Countries</a>
      <a href="/cities/">All Cities</a>
      <a href="/compare/">Compare Times</a>
      <a href="/world-time-zones/">Time Zones</a>
      <a href="/about/">About</a>
      <a href="/contact/">Contact</a>
      <a href="/privacy-policy/">Privacy Policy</a>
      <a href="/disclaimer/">Disclaimer</a>
      <a href="/terms/">Terms</a>
    </nav>
  </div>
</footer>
{fs_overlay}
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


_MINED_CACHE: dict[str, list[str]] | None = None
_MINED_QUESTIONS_LIST: list[tuple[int, str]] | None = None


_NOISE_QUERY_RE = re.compile(
    r"\b(rain|raining|weather|forecast|temperature|snow|snowing|humidity|wind|nfl|nba|soccer|cricket|match|game|flight|train|bus|prayer|namaz|azan|tide|earthquake|eclipse)\b",
    flags=re.I,
)


def load_mined_queries() -> dict[str, list[str]]:
    """Load top observed search queries per URL and mined FAQ questions."""
    global _MINED_CACHE, _MINED_QUESTIONS_LIST
    if _MINED_CACHE is not None:
        return _MINED_CACHE
    out: dict[str, list[str]] = {}
    learn_qs: list[tuple[int, str]] = []
    sug_path = ROOT.parent / "keyword_mining_worldclock" / "suggest_raw.json"
    if sug_path.exists():
        try:
            raw = json.loads(sug_path.read_text(encoding="utf-8"))
            buckets: dict[str, list[tuple[int, str]]] = {}
            for row in raw.get("queries", []):
                u = row.get("recommended_url")
                q = clean_prose(row.get("query", ""))
                freq = int(row.get("freq", 1))
                bucket = row.get("bucket", "")
                if not q or _NOISE_QUERY_RE.search(q):
                    continue
                if u:
                    buckets.setdefault(u, []).append((freq, q))
                if bucket.startswith("Learn"):
                    learn_qs.append((freq, q))
            for u, items in buckets.items():
                seen_q: set[str] = set()
                top_q: list[str] = []
                for _, q in sorted(items, reverse=True):
                    ql = q.lower()
                    if ql not in seen_q:
                        seen_q.add(ql)
                        top_q.append(q)
                    if len(top_q) >= 5:
                        break
                out[u] = top_q
        except Exception:
            out = {}
    _MINED_CACHE = out
    _MINED_QUESTIONS_LIST = sorted(learn_qs, reverse=True)
    return out


def get_mined_questions_for_location(loc: dict, limit: int = 3) -> list[str]:
    """Match real Learn/Question queries mentioning this location cleanly."""
    load_mined_queries()
    if not _MINED_QUESTIONS_LIST:
        return []
    terms = [loc["name"].lower()]
    if loc["slug"] == "united-kingdom":
        terms.append("uk")
    elif loc["slug"] == "united-states":
        terms.extend(["usa", "us"])
    elif loc["slug"] == "los-angeles":
        terms.append("los angeles")
    pattern = re.compile(r"\b(" + "|".join(re.escape(t) for t in terms if len(t) >= 2) + r")\b", re.I)

    matched: list[str] = []
    seen: set[str] = set()
    for _, q in _MINED_QUESTIONS_LIST:
        ql = q.lower()
        if any(bad in ql for bad in ("reddit", "what say", "what's is", "gta", "nfl")):
            continue
        if pattern.search(ql):
            q_fmt = q.strip().rstrip("?") + "?"
            q_fmt = q_fmt[0].upper() + q_fmt[1:]
            for abbr_u in ("Uk", "Usa", "Us", "Est", "Pst", "Gmt", "Ist", "Utc"):
                q_fmt = re.sub(rf"\b{abbr_u}\b", abbr_u.upper(), q_fmt)
            if q_fmt.lower() not in seen:
                seen.add(q_fmt.lower())
                matched.append(q_fmt)
        if len(matched) >= limit:
            break
    return matched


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


def compute_overlap_summary(off_a: int, off_b: int, name_a: str, name_b: str, abbr_a: str, abbr_b: str, shared_days: str = "Mon-Fri") -> str:
    target_start_in_a = 9 * 60 + (off_a - off_b)
    target_end_in_a = 17 * 60 + 30 + (off_a - off_b)
    best_a, best_b = None, None
    for shift in (-1440, 0, 1440):
        s = max(9 * 60, target_start_in_a + shift)
        e = min(17 * 60 + 30, target_end_in_a + shift)
        if e - s >= 30:
            best_a, best_b = s, e
            break
    if best_a is not None:
        hb_s = best_a - (off_a - off_b)
        hb_e = best_b - (off_a - off_b)
        return (
            f"Shared 09:00 to 17:30 business window ({shared_days}): "
            f"{format_hm(best_a)} to {format_hm(best_b)} {abbr_a} in {name_a} "
            f"({format_hm(hb_s)} to {format_hm(hb_e)} {abbr_b} in {name_b})."
        )
    alt_b = 9 * 60 - (off_a - off_b)
    return (
        f"No direct 09:00 to 17:30 office overlap between {name_a} and {name_b}. "
        f"Best shoulder window: 09:00 {abbr_a} in {name_a} ({format_hm(alt_b)} {abbr_b} in {name_b})."
    )


def compute_bilateral_dst_calendar(iana_a: str, iana_b: str, name_a: str, name_b: str) -> list[dict]:
    """Compute exact 2026-2027 DST transition dates & hour gap shifts between two IANA zones."""
    tz_a = ZoneInfo(iana_a)
    tz_b = ZoneInfo(iana_b)
    start_dt = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)
    end_dt = datetime(2027, 12, 31, 12, 0, tzinfo=timezone.utc)
    cur = start_dt
    prev_a = int((cur.astimezone(tz_a).utcoffset() or timedelta(0)).total_seconds() // 60)
    prev_b = int((cur.astimezone(tz_b).utcoffset() or timedelta(0)).total_seconds() // 60)
    events = []
    while cur <= end_dt:
        nxt = cur + timedelta(days=1)
        off_a = int((nxt.astimezone(tz_a).utcoffset() or timedelta(0)).total_seconds() // 60)
        off_b = int((nxt.astimezone(tz_b).utcoffset() or timedelta(0)).total_seconds() // 60)
        if off_a != prev_a or off_b != prev_b:
            lo, hi = cur - timedelta(hours=12), nxt + timedelta(hours=12)
            for _ in range(16):
                mid = lo + (hi - lo) / 2
                ma = int((mid.astimezone(tz_a).utcoffset() or timedelta(0)).total_seconds() // 60)
                mb = int((mid.astimezone(tz_b).utcoffset() or timedelta(0)).total_seconds() // 60)
                if ma == prev_a and mb == prev_b:
                    lo = mid
                else:
                    hi = mid
            who = []
            if off_a != prev_a:
                who.append(f"{name_a} ({'Spring Forward' if off_a > prev_a else 'Fall Back'})")
            if off_b != prev_b:
                who.append(f"{name_b} ({'Spring Forward' if off_b > prev_b else 'Fall Back'})")
            events.append({
                "date": hi.strftime("%Y-%m-%d"),
                "who": " & ".join(who),
                "gap_before": format_delta(prev_a - prev_b),
                "gap_after": format_delta(off_a - off_b),
            })
            prev_a, prev_b = off_a, off_b
        cur = nxt
    return events


def build_homepage(locations: list[dict], loc_by_url: dict[str, dict], hashes: dict[str, str]) -> str:
    home_faqs = [
        (
            "How accurate is the live world clock on WhatTimeIsItIn?",
            "Every digital clock ticks directly from your device clock paired with your browser Internationalization API (Intl.DateTimeFormat) and the official IANA Time Zone Database. Time offsets, abbreviations, and Daylight Saving rules update automatically in real time with zero server lag.",
        ),
        (
            "What is the difference between UTC and GMT?",
            "UTC (Coordinated Universal Time) is the atomic time standard used to synchronize civil clocks across the globe, whereas GMT (Greenwich Mean Time) is a time zone used in the United Kingdom and parts of West Africa during standard winter months. For everyday world clock checks, both share the zero-hour reference offset.",
        ),
        (
            "Which country has the most time zones in the world?",
            "France has the most total time zones at 12 (spanning mainland France plus overseas territories across the Atlantic, Indian, and Pacific oceans). Excluding overseas territories, Russia spans 11 contiguous time zones from Kaliningrad (UTC+02:00) to Kamchatka (UTC+12:00).",
        ),
        (
            "Why does China use only one time zone?",
            "Although China spans roughly 60 degrees of longitude across five geographical zones, the government standardized the entire nation onto China Standard Time (UTC+08:00, centered on Beijing) in 1949 to simplify rail schedules, broadcasts, and national administration.",
        ),
        (
            "How does the Time Scrubber work across pinned cities?",
            "Dragging the Time Scrubber shifts every clock card, multi-zone panel, and the Day/Night terminator shadow map forward or backward up to 12 hours in 15-minute increments. Click Live Sync anytime to snap all clocks back to the current second.",
        ),
        (
            "Why do some countries use half-hour or 45-minute offsets?",
            "Several nations align civil noon closer to their central solar meridian rather than strict 15-degree hourly boundaries. India (UTC+05:30), Iran (UTC+03:30), Myanmar (UTC+06:30), central Australia (UTC+09:30), and Nepal (UTC+05:45) are prominent examples.",
        ),
        (
            "Do Hawaii and Arizona observe Daylight Saving Time?",
            "No. Hawaii (HST, UTC-10:00) and almost all of Arizona (MST, UTC-07:00) remain on standard time year-round. Only the Navajo Nation within northeastern Arizona observes Daylight Saving Time alongside neighboring states.",
        ),
        (
            "How are sunrise and sunset times calculated for each city?",
            "Each location page runs NOAA solar geometry formulas against the city's latitude, longitude, and calendar day of year. Results include sunrise, sunset, civil dusk, solar noon, moon illumination phase, and live solar azimuth without external API calls.",
        ),
        (
            "Can I pin my own custom list of global cities?",
            "Yes. Use the search bar to find any city, state, or country and click Pin to add it to your personal board. Your pinned list, 12h or 24h format preference, and Day or Night theme stay saved locally in your browser.",
        ),
        (
            "Does WhatTimeIsItIn track or upload my location?",
            "No. All clock ticks, timezone offset calculations, solar twilight estimates, and search queries run entirely inside your browser using local JavaScript. No personal location coordinates or browsing history are sent to a remote server.",
        ),
    ]

    pin_cards_html = []
    for purl in DEFAULT_PINS:
        item = loc_by_url.get(purl)
        if not item:
            continue
        off_min, abbr, _ = get_offset_minutes(item["iana"], BUILD_UTC)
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
    country_chips = "".join(f'<a class="chip-link" href="{esc(c["url"])}">{esc(c["name"])}</a>' for c in top_countries)
    city_chips = "".join(f'<a class="chip-link" href="{esc(c["url"])}">{esc(c["name"])}</a>' for c in top_cities)
    pair_chips = "".join(
        f'<a class="chip-link" href="/compare/{esc(slug)}/">{esc(na)} vs {esc(nb)}</a>'
        for slug, na, _, nb, _, _ in BILATERAL_PAIRS[:8]
    )

    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in home_faqs
    )

    utc_str = BUILD_UTC.strftime("%H:%M:%S")
    utc_12 = BUILD_UTC.strftime("%I:%M:%S %p").lstrip("0")
    utc_date = BUILD_UTC.strftime("%A, %B %d, %Y")
    iso_week = BUILD_UTC.isocalendar()[1]

    json_graph = [
        {
            "@type": "WebSite",
            "@id": f"{SITE_URL}/#website",
            "url": f"{SITE_URL}/",
            "name": SITE_NAME,
            "description": f"Live world clock with seconds, interactive day/night map, and local time across {len(locations)} global cities, states, and countries.",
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
                "Live atomic-synced digital world clock with seconds and dual 12h/24h companion readout",
                "Interactive -12h to +12h time scrubber across all pinned cities",
                "Real-time SVG world day and night terminator map",
                f"Instant search across {len(locations)} countries, regions, and global cities",
                "Fullscreen wall clock mode and bilateral time comparison tool",
            ],
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"}],
        },
        {
            "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in home_faqs],
        },
    ]

    title = "World Clock Now: What Time Is It Right Now? Live Clocks & Map | WhatTimeIsItIn"
    desc = f"Check what time it is right now in {len(locations)} cities, US states, and countries. Live world clock with seconds, dual 12h/24h readout, fullscreen wall clock, time scrubber, and day/night map."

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
        <div class="clock-companion" id="visitor-clock-companion">12h: {utc_12} &middot; ISO Week {iso_week}</div>
        <div class="pin-card-sub" id="visitor-clock-date">{utc_date}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="visitor-clock-tz">Detecting local zone...</span>
          <button type="button" class="btn-secondary" id="btn-fullscreen-clock">Fullscreen Clock</button>
        </div>
        <div class="sync-pill" id="sync-precision-pill">Device Clock Synced &middot; ISO Week {iso_week}</div>
      </div>
      <div class="card">
        <div class="clock-eyebrow">Coordinated Universal Time (UTC)</div>
        <div class="digital-readout digital-lg" id="utc-clock-time">{utc_str}</div>
        <div class="clock-companion" id="utc-clock-companion">12h: {utc_12} &middot; ISO Week {iso_week}</div>
        <div class="pin-card-sub" id="utc-clock-date">{utc_date}</div>
        <div class="badge-row">
          <span class="badge">UTC+00:00</span>
          <span class="badge badge-solar">Prime Meridian Reference</span>
          <a href="/compare/" class="badge badge-accent">Compare Two Zones &rarr;</a>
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
        <h3>Quick Jump to Countries, Cities &amp; Bilateral Comparisons</h3>
        <div><a href="/countries/">All Countries &rarr;</a> &nbsp; <a href="/cities/">All Cities &rarr;</a> &nbsp; <a href="/world-time-zones/">World Time Zones &rarr;</a></div>
      </div>
      <div class="quick-chips">{country_chips}</div>
      <div class="quick-chips">{city_chips}</div>
      <div class="quick-chips">{pair_chips}</div>
    </div>
  </section>

  <article class="content-section">
    <h2>What Time Is It Right Now Across Every Time Zone</h2>
    <p>Global civil time runs on a shared 24-hour reference anchored to Coordinated Universal Time (UTC). Instead of forcing noon everywhere to match the same wall-clock digit, Earth is divided into standardized longitudinal offsets from UTC-12:00 across the central Pacific to UTC+14:00 in Kiribati's Line Islands. When someone asks what time it is in London, New York, Dubai, or Tokyo right now, the answer depends on two factors: the destination's permanent base meridian offset and whether seasonal Daylight Saving Time (DST) is active on today's calendar date.</p>
    <p>Every digital clock on {SITE_NAME} reads directly from your device hardware clock and formats each city through the IANA Time Zone Database (often called the tzdb or Olson database). Because all formatting runs locally inside your browser without round-trip server queries, ticking seconds stay synchronized across multiple continents simultaneously, even when you drag the interactive Time Scrubber forward or backward to preview a call tomorrow morning.</p>

    <div class="insight-box">
      <strong>100% Client-Side Precision:</strong> Searching, pinning cities, switching between 12-hour and 24-hour notation, viewing fullscreen wall clock mode, and inspecting daylight boundaries happen entirely inside your browser. Zero tracking cookies or geolocation prompts are required.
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
    <p>Finding a clean calling window across oceans comes down to identifying shared waking hours and local business schedules. Every location page on {SITE_NAME} computes live local business-hours status alongside an international time-difference comparison matrix, or you can test any pair directly inside our <a href="/compare/">World Time Comparator</a>.</p>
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


def build_directory_page(kind_mode: str, locations: list[dict], hashes: dict[str, str]) -> str:
    if kind_mode == "countries":
        items = [loc for loc in locations if loc["kind"] in ("country", "region")]
        title = "World Clock by Country & Region: Live Local Time Directory | WhatTimeIsItIn"
        desc = f"Browse live local time across {len(items)} countries and multi-zone regions worldwide. Filter by continent or search instantly."
        h1 = "World Clock Directory by Country and Region"
        sub = f"Select any of the {len(items)} sovereign countries and multi-zone states below to view live ticking clocks, regional zones, sunrise data, and DST schedules."
        canon = f"{SITE_URL}/countries/"
        crumb_name = "Countries"
        nav_key = "countries"
    else:
        items = [loc for loc in locations if loc["kind"] == "city"]
        title = "World Clock by Major Global City: Live Local Time Index | WhatTimeIsItIn"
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
        off_min, _, _ = get_offset_minutes(loc["iana"], BUILD_UTC)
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
        {"@type": "CollectionPage", "name": h1, "url": canon, "description": desc},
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
    <p>Understanding national boundaries prevents scheduling errors on international calls, logistics dispatches, and remote team standups. Across our directory of {len(items)} countries and major multi-zone states or provinces, each dedicated page tracks the country's canonical IANA zone identifiers, telephone country dial code, currency context, standard local workweek, and upcoming Daylight Saving transition dates.</p>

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
                "WhatTimeIsItIn computes solar declination and the equation of time directly from each city's latitude and longitude using NOAA astronomical equations in your browser, reporting local sunrise, sunset, solar noon, civil dusk, moon phase, and sun altitude without server calls.",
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
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in dir_faqs]}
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


def build_world_time_zones_page(locations: list[dict], hashes: dict[str, str]) -> str:
    """Tier 0 Deep Informational Hub answering top 964 mined Learn / Question queries."""
    canon = f"{SITE_URL}/world-time-zones/"
    title = "World Time Zones Explained: Complete UTC-12 to UTC+14 Map & Reference | WhatTimeIsItIn"
    desc = "Learn how many time zones exist in the world, which country has the most time zones, why China uses one zone, how the International Date Line works, and browse UTC-12 to UTC+14."
    h1 = "World Time Zones Explained: How Global Time Works"

    zone_faqs = [
        (
            "How many time zones are there in the world?",
            "Geographically, Earth divides into 24 standard 15-degree longitudinal bands, each representing one hour. Politically, however, 37 to 38 distinct civil UTC offsets are in active use worldwide at any given season because several countries and islands adopt half-hour (+03:30, +05:30, +09:30) or quarter-hour (+05:45, +12:45) offsets plus UTC+13:00 and UTC+14:00 across the International Date Line.",
        ),
        (
            "What country has the most time zones in the world?",
            "France has the most total time zones at 12 (ranging from UTC-10:00 in French Polynesia to UTC+12:00 in Wallis and Futuna). Not including overseas territories, Russia has the most contiguous time zones at 11, stretching from Kaliningrad (UTC+02:00) to Kamchatka (UTC+12:00).",
        ),
        (
            "Why does China have only one time zone?",
            "Although China spans roughly 60 degrees of longitude across five geographical solar bands, the central government standardized the entire country onto Beijing Time (UTC+08:00) in 1949 to unify railways, telecom schedules, and national administration.",
        ),
        (
            "How does a world clock work?",
            "A world clock combines your device's hardware UTC timestamp with the IANA Time Zone Database (tzdb), applying each city's base UTC offset plus historical and current Daylight Saving legislation locally inside your browser.",
        ),
        (
            "What is the difference between the 24-hour clock and the 12-hour AM/PM clock?",
            "The 12-hour clock splits the day into two 12-hour cycles labeled AM (ante meridiem, before noon) and PM (post meridiem, after noon). The 24-hour clock counts continuously from 00:00 (midnight) to 23:59, eliminating morning versus evening ambiguity in aviation, hospitals, transit timetables, and international contracts.",
        ),
        (
            "What happens when you cross the International Date Line?",
            "Crossing the International Date Line near 180 degrees longitude in the Pacific Ocean changes the calendar date by one day. Traveling westward from Hawaii or California toward Tokyo or Sydney adds one day; traveling eastward from New Zealand toward North America repeats the same calendar date.",
        ),
        (
            "Why do some time zones use 30-minute or 45-minute offsets?",
            "Countries such as India (UTC+05:30), Iran (UTC+03:30), Myanmar (UTC+06:30), central Australia (UTC+09:30), and Nepal (UTC+05:45) sit halfway between standard 15-degree meridians and select fractional offsets so legal noon aligns more closely with true solar noon across their population centers.",
        ),
        (
            "Why do New York and London only differ by 4 hours during two weeks in March and October?",
            "North America begins Daylight Saving Time on the second Sunday of March and ends it on the first Sunday of November, whereas the UK and European Union shift on the last Sundays of March and October. During those transition gap weeks, the normal 5-hour difference shrinks temporarily to 4 hours.",
        ),
    ]

    table_rows = []
    for offset, abbr, hubs, dst_note, url in WORLD_ZONE_ROWS:
        table_rows.append(
            f'<tr><td><strong>{esc(offset)}</strong></td><td><code>{esc(abbr)}</code></td>'
            f'<td><a href="{esc(url)}">{esc(hubs)}</a></td><td>{esc(dst_note)}</td></tr>'
        )

    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in zone_faqs
    )

    json_graph = [
        {"@type": "Article", "headline": h1, "name": title, "url": canon, "description": desc, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
                {"@type": "ListItem", "position": 2, "name": "World Time Zones", "item": canon},
            ],
        },
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in zone_faqs]},
    ]

    head = render_head(title, desc, canon, hashes["styles.css"], json_graph)
    header = render_header("zones")
    footer = render_footer(hashes, include_data=True)

    return f"""{head}
<body>
{header}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb">
    <a href="/">World Clock</a> <span>/</span> <span>World Time Zones</span>
  </nav>
  <section class="hero-header">
    <h1>{esc(h1)}</h1>
    <p class="hero-sub">Understand how Earth's 24 solar meridians become 38 active civil time offsets from UTC-12:00 to UTC+14:00, why borders bend time lines, and how nations manage Daylight Saving Time across {len(locations)} tracked global clocks.</p>
  </section>

  {world_map_svg()}

  <article class="content-section">
    <h2>How Many Time Zones Are There in the World?</h2>
    <p>At first glance, the mathematics of global timekeeping looks clean and symmetrical: Earth completes one full 360-degree rotation relative to the Sun in 24 hours, which works out to 15 degrees of longitude per hour (or 4 minutes of solar shift per degree). Under pure geometry, the planet would sit inside 24 neat north-to-south slices centered on multiples of 15 degrees east and west of Greenwich, England. In real civil law, however, nations adjust clocks to fit commerce, rail networks, and political borders, resulting in <strong>37 to 38 distinct observed UTC offsets</strong> across the globe depending on whether seasonal Daylight Saving Time is active.</p>
    <p>That total exceeds 24 for two key reasons. First, several countries and island chains use 30-minute or 45-minute offsets rather than whole hours: <a href="/time/india/">India</a> runs on UTC+05:30, <a href="/time/iran/">Iran</a> keeps UTC+03:30, Newfoundland in <a href="/time/canada/">Canada</a> uses UTC-03:30, central <a href="/time/australia/">Australia</a> uses UTC+09:30, and <a href="/time/nepal/">Nepal</a> uses UTC+05:45. Second, Pacific nations east of the 180th meridian stretch the positive end of the calendar out to UTC+13:00 (Tonga, Samoa) and UTC+14:00 (Kiribati's Line Islands), giving Earth a 26-hour spread between its earliest and latest inhabited zones.</p>

    <h2>What Country Has the Most Time Zones?</h2>
    <p>Two answers apply depending on whether overseas territories are counted alongside mainland provinces:</p>
    <ul>
      <li><strong>Most Total Time Zones (12 Zones): <a href="/time/france/">France</a>.</strong> Mainland France operates on Central European Time (UTC+01:00 / UTC+02:00), while its overseas departments and territories across the Caribbean, South America, Indian Ocean, and South Pacific span 12 distinct zones from French Polynesia (UTC-10:00) to Wallis and Futuna (UTC+12:00).</li>
      <li><strong>Most Contiguous Mainland Time Zones (11 Zones): <a href="/time/russia/">Russia</a>.</strong> Stretching across Eurasia from the Baltic Sea to the Bering Strait, Russia observes 11 consecutive hourly zones year-round from Kaliningrad Time (UTC+02:00) through Moscow Time (UTC+03:00) all the way to Kamchatka Time (UTC+12:00).</li>
      <li><strong>Close Contenders: <a href="/time/united-states/">United States</a> (11 zones with territories / 6 across states) and <a href="/time/canada/">Canada</a> (6 zones).</strong> Across its 50 states, the US spans Eastern, Central, Mountain, Pacific, Alaska, and Hawaii-Aleutian zones, plus uninhabited Pacific holdings at UTC-12:00 and Atlantic/Pacific territories.</li>
    </ul>

    <h2>Why Does China Have One Time Zone While India Uses UTC+05:30?</h2>
    <p>Country size alone does not dictate multiple civil clocks. <a href="/time/china/">China</a> spans roughly 60 degrees of longitude from Xinjiang in the far west to Heilongjiang in the northeast, covering five theoretical solar time zones. Prior to 1949, China operated five official regional zones (Kunlun, Sinkiang-Tibet, Kansu-Szechuan, Chungyuan, and Changpai). After 1949, the central government unified the entire country onto Beijing Time (China Standard Time, UTC+08:00). While this simplifies airline timetables, television broadcasts, and financial clearing across Shanghai and Beijing, solar noon in far-western cities such as Kashgar falls closer to 15:00 on civil watches, and winter sunrises arrive after 10:00.</p>
    <p><a href="/time/india/">India</a> took a balanced compromise across its 30-degree east-to-west span from Gujarat to Arunachal Pradesh. Instead of picking an integer hour like UTC+05:00 or UTC+06:00, India anchored Indian Standard Time (IST) in 1906 to the 82.5-degree East meridian passing near Mirzapur and Prayagraj in Uttar Pradesh, producing UTC+05:30 nationwide. This keeps morning rush hour synchronized across Mumbai, New Delhi, Bengaluru, and Kolkata, though northeast states still experience early sunrises around 04:30 in summer.</p>

    <h2>How Does a World Clock Work?</h2>
    <p>Modern digital world clocks do not store static lists of hour offsets, because governments regularly pass legislation changing Daylight Saving rules or shifting provinces between zones (for instance, Mexico eliminated federal DST in 2022, and Brazil repealed DST in 2019). Instead, {SITE_NAME} pairs your device's millisecond UTC timestamp with the standardized <strong>IANA Time Zone Database (tzdb)</strong> built into your browser's <code>Intl.DateTimeFormat</code> engine.</p>
    <p>Each city and country points to an area/location identifier such as <code>Europe/London</code>, <code>America/New_York</code>, or <code>Asia/Kolkata</code>. Whenever the clock ticks or you drag the Time Scrubber, JavaScript queries the exact historical and future offset rule for that instant in UTC, automatically flipping abbreviations (such as EST to EDT or GMT to BST) and updating live calling overlap windows without touching a remote server.</p>

    <h2>24-Hour Clock vs 12-Hour AM/PM Notation</h2>
    <p>Global users split sharply between 12-hour and 24-hour preferences, which is why {SITE_NAME} renders both notations side by side on every clock card via our dual companion readout:</p>
    <ul>
      <li><strong>12-Hour Clock (AM / PM):</strong> Predominant in everyday conversation across the United States, Canada, India, Australia, and the Philippines. It runs from 12:00 AM (midnight) through 11:59 AM, then 12:00 PM (noon) through 11:59 PM. Confusion most commonly arises around midnight (12:00 AM) and noon (12:00 PM) on flight itineraries and deadlines.</li>
      <li><strong>24-Hour Clock (00:00 to 23:59):</strong> Standard across continental Europe, Latin America, East Asia, aviation timetables, railways, hospitals, and software logs. Midnight is cleanly written as 00:00 (start of day) and 13:00 through 23:59 map directly by subtracting 12 from the hour digit.</li>
    </ul>

    <h2>The International Date Line and the 26-Hour Global Spread</h2>
    <p>Directly opposite Greenwich (0 degrees longitude) lies the 180th meridian in the middle of the Pacific Ocean, serving as the core path of the <strong>International Date Line (IDL)</strong>. Because moving eastward adds 1 hour per 15 degrees and moving westward subtracts 1 hour per 15 degrees, stepping all the way around Earth from Greenwich in opposite directions creates a 24-hour collision at 180 degrees. Crossing the IDL westward (for example, flying from Honolulu or Los Angeles to Tokyo or Sydney) jumps the calendar forward by one day. Crossing eastward (from Auckland to San Francisco) repeats the same calendar date.</p>
    <p>To prevent split workweeks inside island nations, the IDL zigzags sharply eastward around Kiribati, Samoa, and Tonga. In 1995, Kiribati shifted its eastern Line Islands from UTC-10:00 to UTC+14:00 so the entire nation sits on the same side of the Date Line, creating Earth's earliest civil New Year celebrations each December 31 while Baker Island just across the line still sits on UTC-12:00.</p>

    <h2>Half-Hour and Quarter-Hour Offsets Around the World</h2>
    <p>While most jurisdictions pick integer-hour multiples of 15 degrees longitude, several densely populated regions and islands intentionally use 30-minute or 45-minute offsets so noon aligns closely with their geographic center. <a href="/time/india/">India</a> adopted UTC+05:30 based on the 82.5E meridian near Mirzapur, splitting the solar distance between Gujarat and Assam. <a href="/time/iran/">Iran</a> maintains UTC+03:30 centered near Tehran (52.5E), <a href="/time/afghanistan/">Afghanistan</a> uses UTC+04:30, Myanmar uses UTC+06:30, and <a href="/time/canada/">Newfoundland</a> uses UTC-03:30 (shifting to UTC-02:30 during summer DST).</p>
    <p>Three places worldwide go one step further with 45-minute offsets: <a href="/time/nepal/">Nepal</a> sits permanently at UTC+05:45 (15 minutes ahead of India), New Zealand's Chatham Islands sit at UTC+12:45 (45 minutes ahead of Auckland and Wellington), and the small Western Australian highway settlement of Eucla unofficially observes UTC+08:45 halfway between Perth and Adelaide.</p>

    <h2>History of Railway Time, Greenwich Mean Time, and Aviation Zulu Time</h2>
    <p>Before steam locomotives and electric telegraphs connected cities in the mid-nineteenth century, every municipality kept its own local solar time calculated from a town sundial. As rail traffic accelerated, incompatible town clocks caused dangerous timetable conflicts. British railways pioneered standardized "Railway Time" synchronized to London in the 1840s, followed by North American railroads adopting four standard continental bands in November 1883 and the 1884 International Meridian Conference establishing Greenwich as 0 degrees longitude.</p>
    <p>Today, global aviation, maritime weather routing, and military logistics extend that single-clock discipline through <strong>Zulu Time (Z)</strong>, the NATO phonetic label for UTC+00:00. Single-letter nautical zones step eastward from Alpha (+1) through Mike (+12, skipping Juliet for local device time) and westward from November (-1) through Yankee (-12), ensuring flight plans and air-traffic clearances never misread a local daylight transition.</p>

    <h2>Complete Global Time Zone Reference (UTC-12:00 to UTC+14:00)</h2>
    <p>Use the master table below to inspect every active standard UTC offset around the planet and jump directly to live clocks and solar telemetry for major hubs in each band.</p>
    <div class="table-wrap">
      <table>
        <thead>
          <tr><th>UTC Offset</th><th>Common Codes</th><th>Key Countries &amp; Cities</th><th>DST Behavior</th></tr>
        </thead>
        <tbody>
          {"".join(table_rows)}
        </tbody>
      </table>
    </div>

    <h2>World Time Zones Frequently Asked Questions</h2>
    <div class="faq-list">
      {faq_html}
    </div>
  </article>
</main>
{footer}"""


def build_compare_page(
    pair_slug: str | None,
    name_a: str,
    url_a: str,
    name_b: str,
    url_b: str,
    page_title: str | None,
    locations: list[dict],
    loc_by_url: dict[str, dict],
    hashes: dict[str, str],
) -> str:
    """Build /compare/ (Tier 0) or /compare/<pair>/ (Tier 3 Bilateral Comparison Page)."""
    loc_a = loc_by_url.get(url_a) or locations[0]
    loc_b = loc_by_url.get(url_b) or locations[1]
    iana_a, iana_b = loc_a["iana"], loc_b["iana"]
    off_a, abbr_a, _ = get_offset_minutes(iana_a, BUILD_UTC)
    off_b, abbr_b, _ = get_offset_minutes(iana_b, BUILD_UTC)
    dt_a = BUILD_UTC.astimezone(ZoneInfo(iana_a))
    dt_b = BUILD_UTC.astimezone(ZoneInfo(iana_b))
    diff_ab = off_a - off_b
    gap_str = format_delta(diff_ab)
    overlap_str = compute_overlap_summary(off_a, off_b, name_a, name_b, abbr_a, abbr_b)

    if pair_slug is None:
        canon = f"{SITE_URL}/compare/"
        title = "Compare Time Zones & Countries Live: Side-by-Side World Clock | WhatTimeIsItIn"
        desc = "Compare live local time between any two countries, US states, or global cities side by side. Includes 24-hour conversion chart, shared office overlap hours, and DST shift calendar."
        h1 = "Compare Live Local Time Between Two Countries or Cities"
        crumbs = '<a href="/">World Clock</a> <span>/</span> <span>Compare</span>'
        crumb_graph = [
            {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Compare", "item": canon},
        ]
    else:
        canon = f"{SITE_URL}/compare/{pair_slug}/"
        title = f"{page_title} | {SITE_NAME}"
        desc = f"Live {name_a} vs {name_b} time difference right now ({gap_str}). Side-by-side ticking clocks, 24-hour chart, 09:00-17:30 office overlap, and 2026-2027 DST shift dates."
        h1 = f"{name_a} vs {name_b}: Live Time Difference & Overlap"
        crumbs = f'<a href="/">World Clock</a> <span>/</span> <a href="/compare/">Compare</a> <span>/</span> <span>{esc(name_a)} vs {esc(name_b)}</span>'
        crumb_graph = [
            {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "Compare", "item": f"{SITE_URL}/compare/"},
            {"@type": "ListItem", "position": 3, "name": f"{name_a} vs {name_b}", "item": canon},
        ]

    # Select dropdown options sorted by name
    sorted_locs = sorted(locations, key=lambda x: x["full_name"])
    opts_a = "".join(
        f'<option value="{esc(x["url"])}"{" selected" if x["url"] == loc_a["url"] else ""}>{esc(x["full_name"])} ({esc(x["iana"])})</option>'
        for x in sorted_locs
    )
    opts_b = "".join(
        f'<option value="{esc(x["url"])}"{" selected" if x["url"] == loc_b["url"] else ""}>{esc(x["full_name"])} ({esc(x["iana"])})</option>'
        for x in sorted_locs
    )

    # Pre-rendered 24h conversion matrix rows (4 columns matching clock-ui.js)
    matrix_rows = []
    for hr in range(0, 24):
        tb_min = hr * 60 + (off_b - off_a)
        day_tag = "-1 day" if tb_min < 0 else ("+1 day" if tb_min >= 1440 else "Same day")
        b_hr = (tb_min % 1440) // 60
        a_open = 9 <= hr < 17
        b_open = 9 <= b_hr < 17
        badge_txt = "Shared Office" if (a_open and b_open) else ("Partial Shift" if (a_open or b_open) else "Off-Hours")
        badge_cls = "badge badge-day" if (a_open and b_open) else ("badge badge-solar" if (a_open or b_open) else "badge")
        matrix_rows.append(
            f"<tr><td><strong>{hr:02d}:00</strong> ({esc(abbr_a)})</td>"
            f"<td><strong>{format_hm(tb_min)}</strong> ({esc(abbr_b)})</td>"
            f"<td>{day_tag}</td>"
            f'<td><span class="{badge_cls}">{badge_txt}</span></td></tr>'
        )

    # Exact Bilateral DST Shift Calendar (2026-2027)
    dst_events = compute_bilateral_dst_calendar(iana_a, iana_b, name_a, name_b)
    if dst_events:
        dst_rows = "".join(
            f"<tr><td><strong>{esc(ev['date'])}</strong></td><td>{esc(ev['who'])}</td><td>{esc(ev['gap_before'])}</td><td>{esc(ev['gap_after'])}</td></tr>"
            for ev in dst_events
        )
        dst_cal_html = f"""
    <div class="table-wrap">
      <table>
        <thead><tr><th>Transition Date</th><th>Clock Change Event</th><th>Gap Before</th><th>Gap After</th></tr></thead>
        <tbody>{dst_rows}</tbody>
      </table>
    </div>"""
        dst_summary = f"Because at least one side adjusts clocks seasonally, the hour difference between {name_a} and {name_b} shifts on {len(dst_events)} scheduled dates across 2026 and 2027 as listed below."
    else:
        dst_cal_html = f"""
    <div class="insight-box">
      <strong>Constant Year-Round Gap:</strong> Neither {esc(name_a)} ({esc(abbr_a)}) nor {esc(name_b)} ({esc(abbr_b)}) observes Daylight Saving Time. The offset stays permanently locked at <strong>{esc(gap_str)}</strong> across all 12 months of 2026 and 2027.
    </div>"""
        dst_summary = f"Neither {name_a} nor {name_b} moves clocks for Daylight Saving Time, so the gap remains completely fixed year-round."

    pair_cards = []
    for p_slug, pa_n, pa_u, pb_n, pb_u, _ in BILATERAL_PAIRS:
        if p_slug == pair_slug:
            continue
        la = loc_by_url.get(pa_u)
        lb = loc_by_url.get(pb_u)
        gap_lbl = "Live Pair"
        if la and lb:
            oa, _, _ = get_offset_minutes(la["iana"], BUILD_UTC)
            ob, _, _ = get_offset_minutes(lb["iana"], BUILD_UTC)
            gap_lbl = format_delta(oa - ob)
        pair_cards.append(
            f'<a class="pair-card" href="/compare/{esc(p_slug)}/">'
            f'<div><div class="pair-card-title">{esc(pa_n)} vs {esc(pb_n)}</div>'
            f'<div class="pair-card-sub">Live dual clock &amp; DST shift calendar</div></div>'
            f'<span class="badge badge-accent">{esc(gap_lbl)}</span>'
            f"</a>"
        )

    cmp_faqs = [
        (
            f"What is the time difference between {name_a} and {name_b} right now?",
            f"Right now, {name_a} ({abbr_a}, {format_offset(off_a)}) is {gap_str} relative to {name_b} ({abbr_b}, {format_offset(off_b)}). Use the live clocks and Time Scrubber above to test any future hour.",
        ),
        (
            f"When is the best time to call between {name_a} and {name_b}?",
            overlap_str,
        ),
        (
            f"Does the time difference between {name_a} and {name_b} change during Daylight Saving Time?",
            dst_summary,
        ),
        (
            f"What is 9:00 AM in {name_a} compared to {name_b}?",
            f"When it is 09:00 {abbr_a} in {name_a}, local clocks in {name_b} read {format_hm(9 * 60 + (off_b - off_a))} {abbr_b}. Drag the Time Scrubber above to check any meeting slot in 15-minute steps.",
        ),
        (
            f"Can I compare other cities or US states with {name_a} or {name_b}?",
            f"Yes. Use either location dropdown selector above to pick from all {len(locations)} tracked countries, US states, and major cities, or click Swap to reverse the comparison direction instantly.",
        ),
    ]
    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in cmp_faqs
    )

    json_graph = [
        {"@type": "WebPage", "name": title, "url": canon, "description": desc, "dateModified": BUILD_DATE_ISO},
        {"@type": "BreadcrumbList", "itemListElement": crumb_graph},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in cmp_faqs]},
    ]

    head = render_head(title, desc, canon, hashes["styles.css"], json_graph)
    header = render_header("compare")
    footer = render_footer(hashes, include_data=True)

    return f"""{head}
<body>
{header}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb">{crumbs}</nav>
  <section class="hero-header">
    <h1>{esc(h1)}</h1>
    <p class="hero-sub">Track side-by-side ticking seconds between {esc(name_a)} ({esc(abbr_a)}) and {esc(name_b)} ({esc(abbr_b)}), scrub any future hour up to 12 hours ahead or behind, and verify exact Daylight Saving transition weeks.</p>
  </section>

  <section id="clock-workbench" data-page-kind="compare" data-default-a="{esc(loc_a['url'])}" data-default-b="{esc(loc_b['url'])}">
    <div class="workbench-toolbar">
      <div class="compare-controls-bar" style="margin-bottom:0;width:100%">
        <div class="compare-select-group">
          <label for="cmp-select-a">Location A</label>
          <select id="cmp-select-a">{opts_a}</select>
        </div>
        <button type="button" class="btn-secondary" id="cmp-swap-btn" aria-label="Swap locations">Swap &harr;</button>
        <div class="compare-select-group">
          <label for="cmp-select-b">Location B</label>
          <select id="cmp-select-b">{opts_b}</select>
        </div>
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
    </div>

    <div class="compare-grid">
      <div class="compare-card">
        <div class="clock-eyebrow" id="cmp-eyebrow-a"><a href="{esc(loc_a['url'])}">{esc(name_a)}</a> &middot; {esc(iana_a)}</div>
        <div class="digital-readout digital-lg" id="cmp-clock-a">{dt_a.strftime("%H:%M:%S")}</div>
        <div class="pin-card-sub" id="cmp-date-a">{dt_a.strftime("%A, %B %d, %Y")}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="cmp-offset-a">{format_offset(off_a)} ({esc(abbr_a)})</span>
        </div>
      </div>

      <div class="compare-vs-col">
        <div class="clock-eyebrow">Live Offset Gap</div>
        <span class="badge badge-solar" id="cmp-diff-badge">{esc(gap_str)}</span>
        <div class="pin-card-sub">A relative to B</div>
      </div>

      <div class="compare-card">
        <div class="clock-eyebrow" id="cmp-eyebrow-b"><a href="{esc(loc_b['url'])}">{esc(name_b)}</a> &middot; {esc(iana_b)}</div>
        <div class="digital-readout digital-lg" id="cmp-clock-b">{dt_b.strftime("%H:%M:%S")}</div>
        <div class="pin-card-sub" id="cmp-date-b">{dt_b.strftime("%A, %B %d, %Y")}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="cmp-offset-b">{format_offset(off_b)} ({esc(abbr_b)})</span>
        </div>
      </div>
    </div>

    <div class="compare-overlap-bar" id="cmp-overlap-text">{esc(overlap_str)}</div>

    <div class="card">
      <h2 style="margin-top:0">24-Hour Conversion Schedule: {esc(name_a)} to {esc(name_b)}</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th>{esc(name_a)} ({esc(abbr_a)})</th><th>{esc(name_b)} ({esc(abbr_b)})</th><th>Day Shift</th><th>Window Context</th></tr></thead>
          <tbody id="cmp-matrix-body">{"".join(matrix_rows)}</tbody>
        </table>
      </div>
    </div>
  </section>

  <article class="content-section">
    <h2>Exact Bilateral Daylight Saving Shift Calendar (2026 to 2027)</h2>
    <p>{esc(dst_summary)} Knowing exact calendar transition dates prevents accidental one-hour scheduling errors on recurring calls, financial market opens, and international flight connections.</p>
    {dst_cal_html}

    <h2>Shared Office Hours, Commuter Calls &amp; Travel Planning</h2>
    <p>{esc(overlap_str)} When scheduling recurring standups between <a href="{esc(loc_a['url'])}">{esc(name_a)}</a> and <a href="{esc(loc_b['url'])}">{esc(name_b)}</a>, keep local workweek conventions in mind: {esc(name_a)} follows <strong>{esc(loc_a['workweek'])}</strong> while {esc(name_b)} follows <strong>{esc(loc_b['workweek'])}</strong>.</p>
    <p>Air travelers flying between {esc(loc_a['airport'] if loc_a['airport'] != 'N/A' else loc_a['capital'])} and {esc(loc_b['airport'] if loc_b['airport'] != 'N/A' else loc_b['capital'])} cross a net legal offset difference of {esc(gap_str)}. Resetting watches at boarding and timing first-morning outdoor daylight exposure to the arrival city's sunrise schedule speeds circadian adaptation significantly.</p>

    <h2>Curated Bilateral World Time Comparisons</h2>
    <p>Jump straight into our highest-demand researched country and city time difference pairs below, each equipped with live dual clocks and exact 2026 to 2027 DST transition calendars.</p>
    <div class="pair-cards-grid">
      {"".join(pair_cards)}
    </div>

    <h2>{esc(name_a)} vs {esc(name_b)} Time Frequently Asked Questions</h2>
    <div class="faq-list">
      {faq_html}
    </div>
  </article>
</main>
{footer}"""


def build_archetype_blocks(
    loc: dict,
    archetype: str,
    tier: str,
    locations: list[dict],
    loc_by_url: dict[str, dict],
    iana: str,
    off_min: int,
    abbr: str,
    off_str: str,
    solar: dict,
) -> str:
    """Render distinct structural sections across the 4 V2 archetypes + Tier 1 deep context."""
    name = loc["name"]
    slug = loc["slug"]
    iso = loc.get("country_iso", "")
    blocks = []

    # Helper: child locations matching country_slug
    child_cities = [x for x in locations if x.get("country_slug") == slug and x["url"] != loc["url"] and x["kind"] == "city"]
    child_regions = [x for x in locations if x.get("country_slug") == slug and x["url"] != loc["url"] and x["kind"] == "region"]

    # Helper: Holiday table
    h_list = HOLIDAY_CALENDARS.get(iso)
    holiday_html = ""
    if h_list:
        h_rows = "".join(f"<tr><td><strong>{esc(hn)}</strong></td><td>{esc(hd)}</td><td>Banks &amp; Exchanges Closed / Reduced</td></tr>" for hn, hd in h_list)
        holiday_html = f"""
    <h3>Public Holidays &amp; Banking Closures in {esc(loc['country'])}</h3>
    <div class="table-wrap">
      <table class="holiday-table">
        <thead><tr><th>Holiday</th><th>Typical Date</th><th>Business Impact</th></tr></thead>
        <tbody>{h_rows}</tbody>
      </table>
    </div>"""

    # Helper: market card if present
    mkt = loc.get("market")
    market_html = ""
    if isinstance(mkt, dict) and mkt:
        ex_n = mkt.get("name") or mkt.get("exchange") or "National Stock Exchange"
        ex_h = mkt.get("hours") or "09:30-16:00"
        ex_d = mkt.get("days") or "Mon-Fri"
        market_html = (
            f'<div class="insight-box"><strong>Financial Market Session ({esc(ex_n)}):</strong> '
            f'Primary equities trading runs {esc(ex_h)} local time ({esc(ex_d)}) in {esc(name)} ({esc(abbr)}, {off_str}). '
            f'Pre-market and settlement windows align to {esc(iana)}.</div>'
        )

    if archetype == "multi_zone_country":
        # US interactive 6-band visual map
        if slug == "united-states":
            band_cards = []
            for b_name, b_iana, b_cls, b_states in US_ZONE_BANDS:
                b_dt = BUILD_UTC.astimezone(ZoneInfo(b_iana))
                b_off, b_abbr, _ = get_offset_minutes(b_iana, BUILD_UTC)
                band_cards.append(
                    f'<div class="us-zone-band-card {b_cls}">'
                    f'<div class="us-zone-band-name">{esc(b_name)}</div>'
                    f'<div class="us-zone-band-time dir-live-time" data-live-iana="{esc(b_iana)}">{b_dt.strftime("%H:%M")}</div>'
                    f'<div class="us-zone-band-states">{esc(b_abbr)} ({format_offset(b_off)})<br>{esc(b_states)}</div>'
                    f"</div>"
                )
            blocks.append(f"""
    <h2>United States Interactive Time Zone Band Map</h2>
    <p>Across the 50 states, civil clocks step westward across six primary bands from Eastern Time to Hawaii-Aleutian Standard Time. Note that Hawaii and most of Arizona never shift clocks in March or November, while 13 states split across two zones internally.</p>
    <div class="us-zone-map-band">{"".join(band_cards)}</div>""")

        if child_regions:
            reg_cards = []
            for r in sorted(child_regions, key=lambda x: x["name"]):
                rdt = BUILD_UTC.astimezone(ZoneInfo(r["iana"]))
                _, rabbr, _ = get_offset_minutes(r["iana"], BUILD_UTC)
                reg_cards.append(
                    f'<a class="city-strip-card" href="{esc(r["url"])}">'
                    f'<span><strong>{esc(r["name"])}</strong><br><small>{esc(rabbr)}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(r["iana"])}">{rdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>States, Provinces &amp; Regions in {esc(name)} ({len(child_regions)} Tracked)</h2>
    <div class="city-directory-strip">{"".join(reg_cards)}</div>""")

        if child_cities:
            c_cards = []
            for c in sorted(child_cities, key=lambda x: x["name"]):
                cdt = BUILD_UTC.astimezone(ZoneInfo(c["iana"]))
                _, cabbr, _ = get_offset_minutes(c["iana"], BUILD_UTC)
                c_cards.append(
                    f'<a class="city-strip-card" href="{esc(c["url"])}">'
                    f'<span><strong>{esc(c["name"])}</strong><br><small>{esc(cabbr)}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(c["iana"])}">{cdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>Major Cities in {esc(name)} ({len(c_cards)} Live Clocks)</h2>
    <div class="city-directory-strip">{"".join(c_cards)}</div>""")

        # Tier-1 country-specific historical/statutory deep context
        if slug == "brazil":
            blocks.append("""
    <h2>Brazil's 2019 DST Repeal and Four Regional Zones</h2>
    <p>In April 2019, Brazil abolished seasonal Daylight Saving Time (Horario de Verao) nationwide via Presidential Decree 9.772 after grid-load studies showed air-conditioning demand peaks had shifted to mid-afternoon rather than early evening. Today all four official Brazilian time zones stay constant year-round: Fernando de Noronha (FNT, UTC-02:00), Brasilia Time (BRT, UTC-03:00, covering Sao Paulo, Rio de Janeiro, and over 90% of Brazil's population), Amazon Time (AMT, UTC-04:00, covering Manaus and Cuiaba), and Acre Time (ACT, UTC-05:00).</p>
    <p>Because Brazil no longer springs forward in October or November while the United States and Europe do shift clocks, the time difference between Brasilia and New York moves from +2 hours during northern winter to +1 hour during northern summer.</p>""")
        elif slug == "mexico":
            blocks.append("""
    <h2>Mexico's 2022 DST Elimination and Border Exceptions</h2>
    <p>In October 2022, Mexico enacted the Ley de los Husos Horarios, permanently eliminating Daylight Saving Time across Mexico City, Guadalajara, Monterrey, Cancun, and Puerto Vallarta. Under the statute, most of the republic remains fixed year-round on Central Standard Time (UTC-06:00), Southeast Time in Quintana Roo (UTC-05:00), or Pacific Standard Time in Baja California Sur and Sonora (UTC-07:00).</p>
    <p>One critical travel and logistics exception remains: northern border municipalities within 20 kilometers of the United States frontier (including Tijuana, Mexicali, Ciudad Juarez, Nuevo Laredo, Reynosa, and Matamoros) continue advancing clocks alongside US Daylight Saving dates from March to November so cross-border commuters and manufacturing shifts stay aligned.</p>""")
        elif slug == "russia":
            blocks.append("""
    <h2>Russia's 11 Contiguous Time Zones Across Eurasia</h2>
    <p>Russia spans more contiguous time zones than any other country on Earth, operating 11 year-round offsets from UTC+02:00 in Kaliningrad to UTC+12:00 in Kamchatka and Chukotka. Following legislation enacted in 2014 (and minor regional adjustments through 2020), Russia stays permanently on standard time with zero seasonal clock changes. Long-distance domestic rail timetables along the Trans-Siberian corridor traditionally display schedules in Moscow Time (MSK, UTC+03:00) alongside local station arrivals.</p>""")
        elif slug == "canada":
            blocks.append("""
    <h2>Canada's Six Time Zones and Saskatchewan Exception</h2>
    <p>Canada divides into six primary civil zones: Newfoundland Time (UTC-03:30 / UTC-02:30, a rare half-hour offset), Atlantic Time (UTC-04:00), Eastern Time (UTC-05:00, serving Toronto, Ottawa, and Montreal), Central Time (UTC-06:00), Mountain Time (UTC-07:00), and Pacific Time (UTC-08:00, serving Vancouver). Most provinces follow the North American DST calendar, except nearly all of Saskatchewan (fixed on UTC-06:00 year-round) and Yukon (fixed on UTC-07:00 year-round).</p>""")
        elif slug == "australia":
            blocks.append("""
    <h2>Australia's Summer Split Between DST and Non-DST States</h2>
    <p>Australia runs three standard bases: Western (AWST, UTC+08:00), Central (ACST, UTC+09:30), and Eastern (AEST, UTC+10:00). Between the first Sunday in October and the first Sunday in April, New South Wales, Victoria, Tasmania, South Australia, and the ACT advance one hour while Queensland, Western Australia, and the Northern Territory stay fixed, temporarily splitting Australia into five distinct civil offsets (plus Lord Howe Island at UTC+10:30 / UTC+11:00).</p>""")

        blocks.append(market_html + holiday_html)

    elif archetype == "single_zone_country":
        if child_cities:
            c_cards = []
            for c in sorted(child_cities, key=lambda x: x["name"]):
                cdt = BUILD_UTC.astimezone(ZoneInfo(c["iana"]))
                _, cabbr, _ = get_offset_minutes(c["iana"], BUILD_UTC)
                c_cards.append(
                    f'<a class="city-strip-card" href="{esc(c["url"])}">'
                    f'<span><strong>{esc(c["name"])}</strong><br><small>{esc(cabbr)}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(c["iana"])}">{cdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>Cities in {esc(name)} ({len(c_cards)} Live Clocks)</h2>
    <div class="city-directory-strip">{"".join(c_cards)}</div>""")

        if child_regions:
            r_cards = []
            for r in sorted(child_regions, key=lambda x: x["name"]):
                rdt = BUILD_UTC.astimezone(ZoneInfo(r["iana"]))
                r_cards.append(
                    f'<a class="city-strip-card" href="{esc(r["url"])}">'
                    f'<span><strong>{esc(r["name"])}</strong><br><small>{esc(r["iana"])}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(r["iana"])}">{rdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>Regions &amp; Constituent Nations in {esc(name)}</h2>
    <div class="city-directory-strip">{"".join(r_cards)}</div>""")

        if slug == "united-kingdom":
            t_rows = []
            for t_name, t_kind, t_iana, t_cap in UK_TERRITORIES:
                t_off, t_abbr, _ = get_offset_minutes(t_iana, BUILD_UTC)
                t_dt = BUILD_UTC.astimezone(ZoneInfo(t_iana))
                t_rows.append(
                    f'<tr><td><strong>{esc(t_name)}</strong></td><td>{esc(t_kind)}</td><td>{esc(t_cap)}</td>'
                    f'<td><code>{esc(t_iana)}</code></td><td class="dir-live-time" data-live-iana="{esc(t_iana)}">{t_dt.strftime("%H:%M")}</td>'
                    f'<td>{format_offset(t_off)} ({esc(t_abbr)})</td></tr>'
                )
            blocks.append(f"""
    <h2>UK Crown Dependencies &amp; 15 Overseas Territories Across 9 Time Zones</h2>
    <p>While Great Britain and Northern Ireland share Europe/London (GMT/BST), the United Kingdom's three Crown Dependencies and twelve inhabited or administered Overseas Territories span nine global time zones from Pitcairn Island (UTC-08:00) in the South Pacific to the British Indian Ocean Territory (UTC+06:00).</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Territory</th><th>Status</th><th>Capital / Base</th><th>IANA Zone</th><th>Live Time</th><th>UTC Offset</th></tr></thead>
        <tbody>{"".join(t_rows)}</tbody>
      </table>
    </div>""")
        elif slug == "india":
            blocks.append("""
    <h2>India's 82.5E Mirzapur Meridian and East-West Solar Span</h2>
    <p>India stretches nearly 30 degrees of longitude from Guhar Moti in Gujarat (68.7E) to Kibithu in Arunachal Pradesh (97.4E), spanning almost two full hours of true solar sunrise difference. Rather than splitting domestic trains and financial markets across two clocks, India uses a single statutory offset: Indian Standard Time (IST, UTC+05:30), anchored to the 82.5 degrees East meridian passing near Mirzapur and Prayagraj in Uttar Pradesh.</p>
    <p>Because legal time sits 30 minutes ahead of UTC+05:00, cities in western India such as Mumbai and Ahmedabad see late summer sunsets past 19:15, while tea gardens and offices in Assam and Arunachal Pradesh experience sunrise before 04:30 in June. The National Stock Exchange (NSE) and Bombay Stock Exchange (BSE) operate unified equity trading from 09:15 to 15:30 IST Monday through Friday.</p>""")
        elif slug == "iran":
            blocks.append("""
    <h2>Iran Standard Time (IRST, UTC+03:30) and 2022 DST Abolition</h2>
    <p>Iran observes Iran Standard Time (IRST) at UTC+03:30 year-round, centered on the 52.5 degrees East meridian running near Tehran. In September 2022, Iran's parliament abolished seasonal Daylight Saving Time (IRDT, UTC+04:30), locking Tehran, Mashhad, Isfahan, and Shiraz onto permanent UTC+03:30 throughout the calendar year. Note that local corporate offices, ministries, and banks in Iran typically follow a Saturday through Wednesday workweek (with Thursday half-days and Friday weekend closures).</p>""")
        elif slug == "japan":
            blocks.append("""
    <h2>Japan Standard Time (JST, UTC+09:00) and the Akashi 135E Meridian</h2>
    <p>Japan operates on a single unified national clock, Japan Standard Time (JST, UTC+09:00), synchronized to the 135 degrees East meridian at Akashi Municipal Planetarium in Hyogo Prefecture. Japan has not observed Daylight Saving Time since 1951, keeping Tokyo, Osaka, Sapporo, and Fukuoka permanently fixed at UTC+09:00 year-round. The Tokyo Stock Exchange trades Monday through Friday with morning and afternoon sessions closing at 15:30 JST.</p>""")

        blocks.append(f"""
    <h2>Unified National Clock Governance in {esc(name)}</h2>
    <p>{esc(name)} runs on a single legal clock ({esc(iana)}, {esc(abbr)}, {off_str}), meaning domestic flights, intercity trains, government broadcasts, and financial settlements synchronize across every province without internal time boundaries. Note local workweek timing ({esc(loc['workweek'])}) when scheduling cross-border meetings.</p>
    {market_html}{holiday_html}""")

    elif archetype == "global_hub_city":
        # Neighbor cities sharing same IANA or UTC offset
        same_zone = [
            x for x in locations
            if x["url"] != loc["url"] and x["kind"] == "city" and x["iana"] == iana
        ]
        if len(same_zone) < 6:
            extra = [
                x for x in locations
                if x["url"] != loc["url"] and x["kind"] == "city" and x not in same_zone
                and get_offset_minutes(x["iana"], BUILD_UTC)[0] == off_min
            ]
            same_zone.extend(extra)
        same_zone = same_zone[:10]
        if same_zone:
            sz_cards = []
            for s in same_zone:
                sdt = BUILD_UTC.astimezone(ZoneInfo(s["iana"]))
                sz_cards.append(
                    f'<a class="city-strip-card" href="{esc(s["url"])}">'
                    f'<span><strong>{esc(s["name"])}</strong><br><small>{esc(s["country"])}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(s["iana"])}">{sdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>Cities Sharing This Time Zone ({esc(abbr)}, {off_str})</h2>
    <div class="city-directory-strip">{"".join(sz_cards)}</div>""")

        airports_txt = CITY_MULTI_AIRPORTS.get(slug, f"{loc['airport']} ({name} primary international gateway)")
        blocks.append(f"""
    <h2>Regional Transit, Airports &amp; Solar Horizon Telemetry in {esc(name)}</h2>
    <p>Air passengers arriving in {esc(name)} route through <strong>{esc(airports_txt)}</strong>. Upon landing, mobile devices lock onto <code>{esc(iana)}</code> ({esc(abbr)}, {off_str}). Today civil twilight ends around <strong>{esc(solar['civil_dusk'])}</strong> (local dusk), with solar azimuth currently near <strong>{esc(solar['azimuth'])}</strong> and lunar illumination at <strong>{esc(solar['moon_phase'])}</strong>.</p>
    {market_html}{holiday_html}""")

    else:  # state_or_region
        border_pair = STATE_BORDER_NOTES.get(slug)
        if border_pair:
            neighbors, b_detail = border_pair
        else:
            neighbors = f"Neighboring regions within {loc['country']}"
            b_detail = f"{name} follows {iana} ({abbr}, {off_str}). Always check adjacent state or provincial lines when driving across regional boundaries."

        blocks.append(f"""
    <h2>Border-Crossing Time Differences &amp; Regional DST Exceptions</h2>
    <div class="solar-callout">
      <strong>Adjacent Jurisdictions:</strong> {esc(neighbors)}<br>
      {esc(b_detail)}
    </div>""")

        if child_cities:
            c_cards = []
            for c in sorted(child_cities, key=lambda x: x["name"])[:12]:
                cdt = BUILD_UTC.astimezone(ZoneInfo(c["iana"]))
                c_cards.append(
                    f'<a class="city-strip-card" href="{esc(c["url"])}">'
                    f'<span><strong>{esc(c["name"])}</strong><br><small>{esc(c["iana"])}</small></span>'
                    f'<span class="dir-live-time" data-live-iana="{esc(c["iana"])}">{cdt.strftime("%H:%M")}</span></a>'
                )
            blocks.append(f"""
    <h2>Hub Cities in {esc(loc['country'])} Near {esc(name)}</h2>
    <div class="city-directory-strip">{"".join(c_cards)}</div>""")

        blocks.append(market_html + holiday_html)

    # Tier-1 word depth boost when tier == "tier1"
    if tier == "tier1":
        t1_hubs = [
            ("New York", "America/New_York", "/time/new-york/"),
            ("London", "Europe/London", "/time/london/"),
            ("Dubai", "Asia/Dubai", "/time/dubai/"),
            ("New Delhi", "Asia/Kolkata", "/time/delhi/"),
            ("Tokyo", "Asia/Tokyo", "/time/tokyo/"),
        ]
        t1_rows = []
        for th_n, th_iana, th_u in t1_hubs:
            if th_iana == iana:
                continue
            th_off, th_abbr, _ = get_offset_minutes(th_iana, BUILD_UTC)
            ov_txt = compute_overlap_summary(off_min, th_off, name, th_n, abbr, th_abbr)
            t1_rows.append(
                f'<tr><td><a href="{esc(th_u)}">{esc(th_n)}</a> ({esc(th_abbr)})</td>'
                f'<td>{esc(format_delta(off_min - th_off))}</td>'
                f'<td>{esc(ov_txt)}</td></tr>'
            )
        blocks.append(f"""
    <h2>International Dispatch, Remote Standups &amp; Seasonal Daylight Strategy for {esc(name)}</h2>
    <p>Because {esc(name)} acts as a primary international anchor for aviation, software engineering teams, and cross-border commerce, maintaining exact alignment with {esc(iana)} ({off_str}) prevents cascading calendar errors. Remote coordinators scheduling recurring meetings with {esc(name)} should avoid anchoring invitations to static UTC offsets; instead, bind calendar invites directly to the canonical IANA zone <code>{esc(iana)}</code> so March, April, October, and November transitions propagate automatically across participant devices.</p>
    <p>Across the annual solar cycle, civil daylight in {esc(name)} shapes commuter traffic, retail footfall, and solar telemetry. Morning golden hour opens right after {esc(solar['sunrise'])}, true solar noon peaks near {esc(solar['solar_noon'])}, sunset arrives at {esc(solar['sunset'])}, and civil dusk fades around {esc(solar['civil_dusk'])} with current sun bearings near {esc(solar['azimuth'])}. Combining our dual 12h/24h readout with the live Quick-Compare bar, fullscreen wall clock mode, and -12h to +12h Time Scrubber gives dispatchers a single zero-latency cockpit for every continent.</p>
    <h3>Cross-Border Collaboration Matrix for {esc(name)}</h3>
    <p>Use the reference matrix below when setting up recurring engineering standups, customer support handoffs, or executive briefings anchored to {esc(name)} ({esc(abbr)}). For side-by-side 24-hour scrubbing with any partner city, open the <a href="/compare/">World Time Comparator</a>.</p>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Partner Hub</th><th>{esc(name)} Gap</th><th>Recommended Weekday Window</th></tr></thead>
        <tbody>{"".join(t1_rows)}</tbody>
      </table>
    </div>
    <p>When managing multi-region operations out of {esc(name)}, note that seasonal clock adjustments in North America and Europe do not happen on identical weekends. Checking the Next DST shift indicator at the top of this page before locking recurring quarterly sprints ensures {esc(name)} teams never join client calls an hour early or late during spring and autumn transition weeks.</p>""")

    return "\n".join(blocks)


def build_location_deep_seo(
    loc: dict,
    iana: str,
    off_min: int,
    abbr: str,
    off_str: str,
    solar: dict,
    dst_info: dict,
    tier: str,
) -> tuple[str, list[tuple[str, str]]]:
    """Generate researched astronomical, calling, DST, schedule, and travel SEO blocks + mined FAQs."""
    name = loc["name"]
    lat = float(loc["lat"])
    lon = float(loc["lon"])
    workweek = loc["workweek"]
    mined_map = load_mined_queries()
    top_queries = mined_map.get(loc["url"], [])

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

    if len(loc["zones"]) > 1:
        zone_offsets = [get_offset_minutes(z["iana"], BUILD_UTC)[0] for z in loc["zones"]]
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
        target_start_in_local = 9 * 60 + (off_min - h_off)
        target_end_in_local = 17 * 60 + 30 + (off_min - h_off)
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
            day_tag = " <small>(-1d)</small>" if h_min < 0 else (" <small>(+1d)</small>" if h_min >= 1440 else "")
            cells.append(f"<td>{format_hm(h_min)}{day_tag}</td>")
        sched_rows.append(f"<tr>{''.join(cells)}</tr>")

    sched_headers = "".join(f"<th>{esc(h_name)}</th>" for h_name, h_iana, _, _ in hub_targets if h_iana != iana)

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

    <h2>Seasonal Sunlight, Civil Dusk &amp; Solstice Daylight Swing in {esc(name)}</h2>
    <p>Classed geographically within the {esc(band_desc)}, solar schedules shape commuting, solar generation, and retail opening hours throughout the year. {esc(season_prose)} Today civil twilight ends around <strong>{esc(solar['civil_dusk'])}</strong>, daily daylight is changing by <strong>{esc(solar['daylight_delta'])}</strong>, and lunar illumination stands at <strong>{esc(solar['moon_phase'])}</strong>.</p>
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
    ind_off, _, _ = get_offset_minutes("Asia/Kolkata", BUILD_UTC)
    if name in ("London", "United Kingdom", "Scotland"):
        cmp_q = f"What is the time difference between {name}, New York, and Tokyo?"
        cmp_a = f"Right now, {name} ({off_str}) is {format_delta(off_min - ny_off)} compared to New York, and {format_delta(off_min - tyo_off)} compared to Tokyo. Drag the Time Scrubber on this page to verify future dates across DST changes."
    elif name in ("New York", "United States"):
        cmp_q = f"What is the time difference between {name}, London, and Tokyo?"
        cmp_a = f"Right now, {name} ({off_str}) is {format_delta(off_min - ldn_off)} compared to London, and {format_delta(off_min - tyo_off)} compared to Tokyo. Drag the Time Scrubber on this page to verify future dates across DST changes."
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
        (f"Does {name} observe Daylight Saving Time?", dst_answer),
        (cmp_q, cmp_a),
        (
            f"When is the best time to call {name} during business hours?",
            f"Standard offices follow {workweek}. A practical window for cross-border calls is {overlap_best_str}, or use the conversion schedule table above to match New York, London, Dubai, New Delhi, and Tokyo.",
        ),
        (
            f"What time does it get dark in {name} today?",
            f"Sunset in {name} occurs at {solar['sunset']}, and civil dusk (when outdoor light fades completely) arrives around {solar['civil_dusk']}. Total daylight today is {solar['day_length']} ({solar['daylight_delta']}).",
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

    # Incorporate real mined Learn/Question queries if matched
    mined_qs = get_mined_questions_for_location(loc, limit=3 if tier == "tier1" else 2)
    existing_q_lower = {q.lower() for q, _ in loc_faqs}
    for mq in mined_qs:
        if mq.lower() in existing_q_lower:
            continue
        mql = mq.lower()
        if "vs" in mql or "ahead" in mql or "behind" in mql:
            ans = (
                f"Right now, {name} ({abbr}, {off_str}) is {format_delta(off_min - ny_off)} vs New York (EST/EDT), "
                f"{format_delta(off_min - ldn_off)} vs London (GMT/BST), and {format_delta(off_min - ind_off)} vs India (IST). "
                f"Use the Quick-Compare pills or our Compare tool to inspect live side-by-side seconds."
            )
        elif "daylight" in mql or "change" in mql:
            ans = dst_answer
        else:
            ans = (
                f"The current live time in {name} follows {iana} ({abbr}, {off_str}), displayed with ticking seconds and dual 12-hour AM/PM plus 24-hour notation at the top of this page."
            )
        loc_faqs.append((mq, ans))
        existing_q_lower.add(mq.lower())

    return sections_html, loc_faqs


def pick_quick_compare_targets(loc: dict, loc_by_url: dict[str, dict]) -> list[tuple[str, str]]:
    candidates = [
        ("/time/new-york/", "EST / New York"),
        ("/time/united-kingdom/", "UK"),
        ("/time/united-states/", "USA"),
        ("/time/dubai/", "Dubai"),
        ("/time/india/", "India"),
        ("/time/tokyo/", "Tokyo"),
    ]
    out = []
    for u, lbl in candidates:
        if u == loc["url"] or (loc["kind"] == "country" and u == f"/time/{loc['slug']}/"):
            continue
        if u in loc_by_url:
            out.append((u, lbl))
        if len(out) >= 4:
            break
    return out


def build_location_page(
    loc: dict,
    locations: list[dict],
    loc_by_url: dict[str, dict],
    name_counts: Counter,
    hashes: dict[str, str],
) -> str:
    iana = loc["iana"]
    off_min, abbr, is_dst = get_offset_minutes(iana, BUILD_UTC)
    off_str = format_offset(off_min)
    local_dt = BUILD_UTC.astimezone(ZoneInfo(iana))
    iso_week = local_dt.isocalendar()[1]
    solar = compute_solar_noaa(loc["lat"], loc["lon"], iana, BUILD_UTC)
    dst_info = find_next_dst(iana, BUILD_UTC)

    tier = loc.get("tier") or ("tier1" if loc["slug"] in TIER1_SLUGS else "tier2")
    archetype = loc.get("archetype")
    if not archetype:
        if loc["kind"] == "region":
            archetype = "state_or_region"
        elif loc["kind"] == "city":
            archetype = "global_hub_city"
        elif len(loc.get("zones", [])) > 1:
            archetype = "multi_zone_country"
        else:
            archetype = "single_zone_country"

    day_cls = "badge-day" if solar["is_daylight"] else "badge-night"
    day_lbl = "Daylight Now" if solar["is_daylight"] else "Nighttime Now"
    dst_lbl = f"DST Active ({abbr})" if is_dst else (f"Standard Time ({abbr})" if loc["observes_dst"] else f"No DST ({abbr})")

    # Short-Form Title Winners + Question H1 (with collision guard)
    disp_name = loc["full_name"] if (name_counts[loc["name"]] > 1 and loc["kind"] != "country") else loc["name"]
    h1 = f"What Time Is It in {disp_name} Right Now?"
    if loc["kind"] == "country":
        zone_or_off = f"{len(loc['zones'])} Time Zones" if len(loc["zones"]) > 1 else f"{abbr}, {off_str}"
        title = f"{loc['name']} Time Now: Current Time in {loc['name']} ({zone_or_off}) | {SITE_NAME}"
        desc = f"Current time in {loc['name']} ({loc['continent']}) with live seconds, dual 12h/24h readout, {zone_or_off}, solar sunrise/sunset, dialing code {loc['dial_code']}, and global comparison."
    else:
        title = f"{disp_name} Time Now: What Time Is It in {disp_name} ({abbr}) | {SITE_NAME}"
        desc = f"Check current local time in {loc['full_name']} with live seconds, {off_str} offset, sunrise ({solar['sunrise']}), sunset ({solar['sunset']}), civil dusk, and DST rules."

    # Market badge if loc.get("market") exists
    market_badge_html = ""
    mkt = loc.get("market")
    if isinstance(mkt, dict) and mkt:
        ex_name = mkt.get("name") or mkt.get("exchange") or "Market"
        ex_hours = mkt.get("hours") or "09:30-16:00"
        ex_days = mkt.get("days") or "Mon-Fri"
        ex_iana = mkt.get("iana") or iana
        market_badge_html = (
            f'<span class="badge badge-accent" id="hero-market-badge" '
            f'data-exchange-name="{esc(ex_name)}" data-exchange-hours="{esc(ex_hours)}" '
            f'data-exchange-days="{esc(ex_days)}" data-iana="{esc(ex_iana)}">'
            f'{esc(ex_name)}: {esc(ex_hours)}</span>'
        )

    # Disambiguation banner if loc.get("disambig") exists
    disambig_html = ""
    disambig = loc.get("disambig")
    if disambig:
        d_items = disambig if isinstance(disambig, list) else [disambig]
        links_d = []
        for d in d_items:
            if isinstance(d, dict) and d.get("url"):
                links_d.append(f'<a class="chip-link" href="{esc(d["url"])}">{esc(d.get("label", d["url"]))} &rarr;</a>')
            elif isinstance(d, str) and d in loc_by_url:
                t_loc = loc_by_url[d]
                links_d.append(f'<a class="chip-link" href="{esc(t_loc["url"])}">{esc(t_loc["full_name"])} &rarr;</a>')
        if links_d:
            disambig_html = (
                f'<div id="disambig-banner">'
                f'<span><strong>Disambiguation:</strong> Viewing <strong>{esc(loc["full_name"])}</strong> ({esc(iana)}). Looking for another match?</span>'
                f'<div>{" ".join(links_d)}</div>'
                f"</div>"
            )

    # Quick-compare pills
    cmp_targets = pick_quick_compare_targets(loc, loc_by_url)
    cmp_btns = "".join(
        f'<button type="button" data-compare-url="{esc(cu)}">vs {esc(clbl)}</button>'
        for cu, clbl in cmp_targets
    )
    quick_cmp_html = f"""
        <div id="quick-compare-bar">
          <span class="quick-cmp-label">Quick Compare:</span>
          {cmp_btns}
        </div>
        <div id="inline-compare-panel" hidden>
          <div>
            <div id="cmp-inline-title">Live Comparison</div>
            <div id="cmp-inline-delta"></div>
            <div id="cmp-inline-overlap"></div>
          </div>
          <div style="text-align:right">
            <div id="cmp-inline-time">00:00:00</div>
            <a id="cmp-inline-link" href="/compare/">Open Full Comparison &rarr;</a>
          </div>
        </div>"""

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

    archetype_html = build_archetype_blocks(loc, archetype, tier, locations, loc_by_url, iana, off_min, abbr, off_str, solar)
    deep_seo_html, loc_faqs = build_location_deep_seo(loc, iana, off_min, abbr, off_str, solar, dst_info, tier)
    faq_html = "\n".join(
        f'<details class="faq-item"><summary>{esc(q)}</summary><div class="faq-body"><p>{esc(a)}</p></div></details>'
        for q, a in loc_faqs
    )

    rel_links = []
    for rurl in loc.get("related_urls", []):
        rel_item = loc_by_url.get(rurl)
        if rel_item:
            rel_links.append(f'<a class="chip-link" href="{esc(rel_item["url"])}">{esc(rel_item["name"])}</a>')
    country_url = f"/time/{loc['country_slug']}/"
    if loc["kind"] != "country" and country_url in loc_by_url and country_url not in loc.get("related_urls", []):
        c_item = loc_by_url[country_url]
        rel_links.insert(0, f'<a class="chip-link" href="{esc(c_item["url"])}">All {esc(c_item["name"])} Zones</a>')

    parent_hub = "/countries/" if loc["kind"] in ("country", "region") else "/cities/"
    parent_label = "Countries" if loc["kind"] in ("country", "region") else "Cities"
    canonical = f"{SITE_URL}{loc['url']}"

    # Hierarchical breadcrumbs on Cities & Regions
    if loc["kind"] != "country" and country_url in loc_by_url:
        c_obj = loc_by_url[country_url]
        crumb_html = (
            f'<a href="/">World Clock</a> <span>/</span> '
            f'<a href="{esc(c_obj["url"])}">{esc(c_obj["name"])}</a> <span>/</span> '
            f'<span>{esc(loc["name"])}</span>'
        )
        crumb_items = [
            {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": c_obj["name"], "item": f"{SITE_URL}{c_obj['url']}"},
            {"@type": "ListItem", "position": 3, "name": loc["name"], "item": canonical},
        ]
    else:
        crumb_html = f'<a href="/">World Clock</a> <span>/</span> <a href="{parent_hub}">{parent_label}</a> <span>/</span> <span>{esc(loc["name"])}</span>'
        crumb_items = [
            {"@type": "ListItem", "position": 1, "name": "World Clock", "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": parent_label, "item": f"{SITE_URL}{parent_hub}"},
            {"@type": "ListItem", "position": 3, "name": loc["name"], "item": canonical},
        ]

    json_graph = [
        {"@type": "WebPage", "name": title, "url": canonical, "description": desc, "dateModified": BUILD_DATE_ISO},
        {
            "@type": "Place",
            "name": loc["full_name"],
            "url": canonical,
            "geo": {"@type": "GeoCoordinates", "latitude": loc["lat"], "longitude": loc["lon"]},
        },
        {"@type": "BreadcrumbList", "itemListElement": crumb_items},
        {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in loc_faqs]},
    ]

    head = render_head(title, desc, canonical, hashes["styles.css"], json_graph)
    header = render_header("countries" if loc["kind"] != "city" else "cities")
    footer = render_footer(hashes, include_data=True)
    companion_12 = local_dt.strftime("%I:%M:%S %p").lstrip("0")

    return f"""{head}
<body>
{header}
<main class="container">
  <nav class="breadcrumbs" aria-label="Breadcrumb">{crumb_html}</nav>
  {disambig_html}

  <section class="hero-header">
    <h1>{esc(h1)}</h1>
    <p class="hero-sub">Live local clock for {esc(loc["full_name"])} ({esc(iana)}, {off_str}) with ticking seconds, dual 12h/24h readout, solar twilight telemetry, and global offset comparison.</p>
  </section>

  <section id="clock-workbench"
    data-page-kind="location"
    data-location-url="{esc(loc["url"])}"
    data-iana="{esc(iana)}"
    data-lat="{loc["lat"]}"
    data-lon="{loc["lon"]}"
    data-workweek="{esc(loc["workweek"])}"
    data-location-name="{esc(loc["name"])}"
    data-archetype="{esc(archetype)}">
{render_workbench_bar()}

    <div class="hero-clock-grid">
      <div class="card" id="hero-clock-card">
        <div class="clock-eyebrow">{esc(loc["full_name"])} &middot; {esc(iana)}</div>
        <div class="digital-readout digital-lg" id="hero-clock-time">{local_dt.strftime("%H:%M:%S")}</div>
        <div class="clock-companion" id="hero-clock-companion">12h: {companion_12} &middot; ISO Week {iso_week}</div>
        <div class="pin-card-sub" id="hero-clock-date">{local_dt.strftime("%A, %B %d, %Y")}</div>
        <div class="badge-row">
          <span class="badge badge-accent" id="hero-clock-tz">{esc(abbr)}</span>
          <span class="badge" id="hero-clock-offset">{off_str}</span>
          <span class="badge" id="hero-clock-delta">Calculating local diff...</span>
          <span class="badge {day_cls}" id="hero-day-badge">{day_lbl}</span>
          <span class="badge badge-solar" id="hero-biz-badge">{esc(loc["workweek"])}</span>
          <span class="badge" id="hero-dst-badge">{esc(dst_lbl)}</span>
          {market_badge_html}
        </div>
        <div class="pin-card-sub" style="margin-top:10px">Next DST shift: <strong id="hero-dst-next">{esc(dst_info["date_str"])}</strong></div>
        <div class="sync-pill" id="sync-precision-pill">Device Sync Active &middot; ISO Week {iso_week}</div>
        <div class="action-row">
          <button type="button" class="btn-primary" id="btn-copy-time">Copy Local Time</button>
          <button type="button" class="btn-secondary" id="btn-pin-current">Pin to Home Board</button>
          <button type="button" class="btn-secondary" id="btn-fullscreen-clock">Fullscreen Clock</button>
        </div>
        {quick_cmp_html}
      </div>

      <div class="card">
        <div class="clock-eyebrow">Solar, Civil Dusk &amp; Lunar Telemetry</div>
        <div class="telemetry-grid">
          <div class="tele-box"><div class="tele-k">Sunrise (Local)</div><div class="tele-v" id="solar-sunrise">{esc(solar["sunrise"])}</div></div>
          <div class="tele-box"><div class="tele-k">Sunset (Local)</div><div class="tele-v" id="solar-sunset">{esc(solar["sunset"])}</div></div>
          <div class="tele-box"><div class="tele-k">Gets Dark / Civil Dusk</div><div class="tele-v" id="solar-dusk">{esc(solar["civil_dusk"])}</div></div>
          <div class="tele-box"><div class="tele-k">Solar Noon</div><div class="tele-v" id="solar-noon">{esc(solar["solar_noon"])}</div></div>
          <div class="tele-box"><div class="tele-k">Daylight Length</div><div class="tele-v" id="solar-daylen">{esc(solar["day_length"])}</div></div>
          <div class="tele-box"><div class="tele-k">Daily Daylight Change</div><div class="tele-v" id="solar-delta">{esc(solar["daylight_delta"])}</div></div>
          <div class="tele-box"><div class="tele-k">Sun Altitude</div><div class="tele-v" id="solar-altitude">{esc(solar["altitude"])}</div></div>
          <div class="tele-box"><div class="tele-k">Sun Bearings</div><div class="tele-v" id="solar-azimuth">{esc(solar["azimuth"])}</div></div>
          <div class="tele-box"><div class="tele-k">Moon Phase</div><div class="tele-v" id="solar-moon">{esc(solar["moon_phase"])}</div></div>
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
    {archetype_html}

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

    about_title = f"About {SITE_NAME}: Architecture, Accuracy & Editorial Standards"
    about_desc = f"Learn how {SITE_NAME} computes live client-side world clocks, IANA offsets, and NOAA solar twilight across {len(locations)} global locations."
    about_canon = f"{SITE_URL}/about/"
    about_graph = [
        {
            "@type": "AboutPage",
            "name": about_title,
            "url": about_canon,
            "dateModified": "2026-12-16",
            "mainEntity": {"@id": f"{SITE_URL}/#person"},
            "about": {"@id": f"{SITE_URL}/#organization"},
        },
        {
            "@type": "Person",
            "@id": f"{SITE_URL}/#person",
            "name": "Akshay Pimple",
            "url": "https://akshaypimple8805.github.io/",
            "sameAs": ["https://github.com/akshaypimple8805", "https://akshaypimple8805.github.io/"],
            "jobTitle": "Independent Software Engineer",
        },
        {
            "@type": "Organization",
            "@id": f"{SITE_URL}/#organization",
            "name": SITE_NAME,
            "url": f"{SITE_URL}/",
            "logo": f"{SITE_URL}/assets/img/icon-512.png",
            "founder": {"@id": f"{SITE_URL}/#person"},
            "contactPoint": {
                "@type": "ContactPoint",
                "contactType": "editorial support",
                "email": CONTACT_EMAIL,
            },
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
    <h1>About {SITE_NAME}: IANA World Clock &amp; Solar Ephemeris Studio</h1>
    <p class="hero-sub">Built by independent engineer <a href="https://akshaypimple8805.github.io/" target="_blank" rel="noopener">Akshay Pimple</a>, {SITE_NAME} delivers accurate local city times, DST shift dates, solar twilight schedules, and meeting overlap planning across {len(locations)} verified global locations without intrusive popups or server lag.</p>
    <p>Global remote teams, airline dispatchers, and students frequently get tripped up by seasonal Daylight Saving Time law changes or confusing UTC labels like IST and CST. Every clock on {SITE_NAME} computes directly inside your browser using native ECMAScript <code>Intl.DateTimeFormat</code> rules paired with curated location coordinates.</p>
    <p class="pin-card-sub">Creator: <a href="https://akshaypimple8805.github.io/" target="_blank" rel="noopener">Akshay Pimple</a> (<a href="https://github.com/akshaypimple8805" target="_blank" rel="noopener">GitHub</a>) &middot; Last updated: December 16, 2026</p>
  </section>
  <section class="bento-3">
    <div class="card">
      <h3>IANA tzdb &amp; DST Transition Engine</h3>
      <p>Every country, state, and city clock binds strictly to its canonical IANA zone identifier inside <code>clock-engine.js</code>, resolving ISO week numbers (<code>getIsoWeek</code>), live UTC offsets (<code>formatUtcOffset</code>), and forward daylight-saving clock jumps (<code>findNextDstTransition</code>) locally.</p>
    </div>
    <div class="card">
      <h3>NOAA Solar Ephemeris Math</h3>
      <p>Sunrise, sunset, solar noon, civil dusk, moon illumination, and the interactive day/night world terminator (<code>calcSolarEphemeris</code>) calculate cleanly from geographic latitude, longitude, and calendar day using client-side trigonometry with zero third-party telemetry.</p>
    </div>
    <div class="card">
      <h3>Local Preferences &amp; Privacy</h3>
      <p>Pinned city boards, 12h/24h toggles, and Day/Night preferences remain purely inside browser <code>localStorage</code> via <code>clock-ui.js</code>. We never request intrusive GPS permissions or track your personal travel calendar.</p>
    </div>
  </section>
  <section class="content-section">
    <h2>Verification &amp; Quality Benchmark</h2>
    <div class="table-wrap">
      <table>
        <thead><tr><th>Subsystem</th><th>Verification Standard</th><th>Accuracy Boundary</th></tr></thead>
        <tbody>
          <tr><td>Locations Database</td><td>{len(locations)} curated entries cross-checked against Python zoneinfo and Node Intl</td><td>Depends on updated OS/browser tzdata for abrupt DST decrees</td></tr>
          <tr><td>Solar Ephemeris</td><td>NOAA solar declination &amp; equation-of-time model</td><td>Polar midnight-sun / polar-night latitudes degrade gracefully cleanly</td></tr>
          <tr><td>Schedule Advisory</td><td>Informational planning utility only</td><td>Confirm flight, exam, court, and market opening bells with official issuers</td></tr>
          <tr><td>Editorial Policy</td><td>Direct review via <a href="/contact/">Contact Us</a> &amp; <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a></td><td>24 to 48 hours review SLA worldwide</td></tr>
        </tbody>
      </table>
    </div>
    <p>{SITE_NAME} is engineered by independent developer <a href="https://akshaypimple8805.github.io/" target="_blank" rel="noopener">Akshay Pimple</a> as part of a focused collection of lightweight browser utilities built without login walls or behavioral tracking. Before each release deploys, all {len(locations)} city pages, time difference comparators, half-hour offsets, and mobile/desktop layouts pass automated parity and accuracy QA.</p>
    <p>{SITE_NAME} stays free forever worldwide through non-intrusive Google AdSense placements (<code>ca-pub-9331729140178091</code>) isolated outside interactive clock controls. Review full policies on <a href="/privacy-policy/">Privacy Policy</a>, <a href="/disclaimer/">Disclaimer</a>, and <a href="/terms/">Terms &amp; Conditions</a>.</p>
  </section>
</main>
{render_footer(hashes, include_data=False)}"""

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


def write_root_infra(urls: list[str], combined_ver: str, loc_count: int) -> None:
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
        "description": f"Live world clock with seconds, interactive day/night terminator map, and local time across {loc_count} global cities, states, and countries.",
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

> Live English-only Global World Clock for checking exact local time right now across {loc_count} countries, multi-zone states, and major cities.

## Core Capabilities
- Instant search across {loc_count} global locations, airport IATA codes, and aliases
- Client-side IANA tzdb clocks with live seconds, dual 12h/24h companion readout, fullscreen wall clock, and -12h to +12h Time Scrubber
- Interactive Day/Night SVG World Terminator Map and NOAA solar sunrise/sunset/civil dusk/moon telemetry
- Dedicated bilateral comparison hub (/compare/) and 16 high-demand country/city time difference guides with 2026-2027 DST calendars

## Key Routes
- Home Workbench: {SITE_URL}/
- Countries & Regions Directory: {SITE_URL}/countries/
- Major Cities Directory: {SITE_URL}/cities/
- Interactive Time Comparator: {SITE_URL}/compare/
- World Time Zones Reference: {SITE_URL}/world-time-zones/
- About & Methodology: {SITE_URL}/about/
- Sitemap: {SITE_URL}/sitemap.xml
""",
        encoding="utf-8",
    )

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
        if u == f"{SITE_URL}/":
            prio = "1.0"
        elif u.endswith(("/countries/", "/cities/", "/compare/", "/world-time-zones/")):
            prio = "0.9"
        elif "/time/" in u or "/compare/" in u:
            prio = "0.8"
        else:
            prio = "0.4"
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
        raise FileNotFoundError(f"Missing {DATA_FILE}; wait for @v2-engine-data to generate locations_db.json")

    db = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    locations: list[dict] = db["locations"] if isinstance(db, dict) and "locations" in db else db
    loc_by_url = {item["url"]: item for item in locations}
    name_counts = Counter(item["name"] for item in locations)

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

    for stale_dir in ["time", "countries", "cities", "compare", "world-time-zones"]:
        p = ROOT / stale_dir
        if p.exists():
            shutil.rmtree(p)

    all_urls: list[str] = []

    # 1. Tier 0 Homepage
    (ROOT / "index.html").write_text(build_homepage(locations, loc_by_url, hashes), encoding="utf-8")
    all_urls.append(f"{SITE_URL}/")

    # 2. Tier 0 Directory hubs
    for hub in ("countries", "cities"):
        hub_dir = ROOT / hub
        hub_dir.mkdir(parents=True, exist_ok=True)
        (hub_dir / "index.html").write_text(build_directory_page(hub, locations, hashes), encoding="utf-8")
        all_urls.append(f"{SITE_URL}/{hub}/")

    # 3. Tier 0 World Time Zones & Compare hubs
    wtz_dir = ROOT / "world-time-zones"
    wtz_dir.mkdir(parents=True, exist_ok=True)
    (wtz_dir / "index.html").write_text(build_world_time_zones_page(locations, hashes), encoding="utf-8")
    all_urls.append(f"{SITE_URL}/world-time-zones/")

    cmp_dir = ROOT / "compare"
    cmp_dir.mkdir(parents=True, exist_ok=True)
    (cmp_dir / "index.html").write_text(
        build_compare_page(None, "India", "/time/india/", "United States", "/time/united-states/", None, locations, loc_by_url, hashes),
        encoding="utf-8",
    )
    all_urls.append(f"{SITE_URL}/compare/")

    # 4. Tier 3 Curated Bilateral Comparison Pages (16 pairs)
    for pair_slug, na, ua, nb, ub, p_title in BILATERAL_PAIRS:
        pdir = cmp_dir / pair_slug
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "index.html").write_text(
            build_compare_page(pair_slug, na, ua, nb, ub, p_title, locations, loc_by_url, hashes),
            encoding="utf-8",
        )
        all_urls.append(f"{SITE_URL}/compare/{pair_slug}/")

    # 5. Tier 1 & Tier 2 Location pages
    for loc in locations:
        rel_dir = loc["url"].strip("/")
        out_dir = ROOT / rel_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(
            build_location_page(loc, locations, loc_by_url, name_counts, hashes),
            encoding="utf-8",
        )
        all_urls.append(f"{SITE_URL}{loc['url']}")

    # 6. Legal pages
    legal_pages = build_legal_pages(locations, hashes)
    for slug, html_str in legal_pages.items():
        ldir = ROOT / slug
        ldir.mkdir(parents=True, exist_ok=True)
        (ldir / "index.html").write_text(html_str, encoding="utf-8")
        all_urls.append(f"{SITE_URL}/{slug}/")

    # 7. Root infra & sitemap
    write_root_infra(all_urls, combined_ver, len(locations))

    print(
        f"BUILD_SUCCESS locations={len(locations)} total_urls={len(all_urls)} "
        f"asset_ver={combined_ver} hashes={hashes}"
    )


if __name__ == "__main__":
    main()

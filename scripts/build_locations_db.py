#!/usr/bin/env python3
"""
Build the verified global locations dataset for WhatTimeIsItIn.
Outputs:
  - data/locations_db.json
  - assets/js/locations-data.js
Validates all IANA zones via zoneinfo.ZoneInfo, checks URL uniqueness,
verifies related_urls integrity, and enforces zero em-dashes or double hyphens.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
JS_DIR = ROOT / "assets" / "js"

VALID_CONTINENTS = {
    "North America",
    "Europe",
    "Asia",
    "Middle East",
    "Oceania",
    "South America",
    "Africa",
}


def z(iana: str, label: str, cities: str) -> dict[str, str]:
    return {"iana": iana, "label": label, "cities": cities}


# Multi-zone definitions reused by countries/regions
US_ZONES = [
    z("America/New_York", "Eastern Time (ET)", "New York, Washington DC, Miami, Atlanta"),
    z("America/Chicago", "Central Time (CT)", "Chicago, Houston, Dallas, Nashville"),
    z("America/Denver", "Mountain Time (MT)", "Denver, Salt Lake City, Albuquerque"),
    z("America/Phoenix", "Mountain Standard Time (MST, no DST)", "Phoenix, Tucson, Mesa"),
    z("America/Los_Angeles", "Pacific Time (PT)", "Los Angeles, San Francisco, Seattle, Las Vegas"),
    z("America/Anchorage", "Alaska Time (AKT)", "Anchorage, Fairbanks, Juneau"),
    z("Pacific/Honolulu", "Hawaii-Aleutian Standard Time (HST)", "Honolulu, Hilo, Kailua"),
]

CA_ZONES = [
    z("America/St_Johns", "Newfoundland Time (NT)", "St. John's, Corner Brook"),
    z("America/Halifax", "Atlantic Time (AT)", "Halifax, Moncton, Fredericton"),
    z("America/Toronto", "Eastern Time (ET)", "Toronto, Ottawa, Montreal, Quebec City"),
    z("America/Winnipeg", "Central Time (CT)", "Winnipeg, Regina (Saskatchewan fixed CST)"),
    z("America/Edmonton", "Mountain Time (MT)", "Calgary, Edmonton, Banff"),
    z("America/Vancouver", "Pacific Time (PT)", "Vancouver, Victoria, Kelowna"),
]

AU_ZONES = [
    z("Australia/Sydney", "Australian Eastern Time (AEST/AEDT)", "Sydney, Melbourne, Canberra, Hobart"),
    z("Australia/Brisbane", "Australian Eastern Standard Time (AEST, no DST)", "Brisbane, Gold Coast, Cairns"),
    z("Australia/Adelaide", "Australian Central Time (ACST/ACDT)", "Adelaide, Broken Hill"),
    z("Australia/Darwin", "Australian Central Standard Time (ACST, no DST)", "Darwin, Alice Springs"),
    z("Australia/Perth", "Australian Western Standard Time (AWST, no DST)", "Perth, Fremantle, Bunbury"),
    z("Australia/Lord_Howe", "Lord Howe Time (LHST/LHDT)", "Lord Howe Island"),
]

MX_ZONES = [
    z("America/Mexico_City", "Central Zone (CST, no DST)", "Mexico City, Guadalajara, Monterrey"),
    z("America/Cancun", "Southeast Zone (EST, no DST)", "Cancun, Playa del Carmen, Chetumal"),
    z("America/Mazatlan", "Pacific Zone (MST, no DST)", "Mazatlan, Culiacan, La Paz"),
    z("America/Tijuana", "Northwest Zone (PT, observes DST)", "Tijuana, Mexicali, Ensenada"),
]

BR_ZONES = [
    z("America/Noronha", "Fernando de Noronha Time (FNT)", "Fernando de Noronha"),
    z("America/Sao_Paulo", "Brasilia Time (BRT)", "Sao Paulo, Rio de Janeiro, Brasilia"),
    z("America/Manaus", "Amazon Time (AMT)", "Manaus, Cuiaba, Campo Grande"),
    z("America/Rio_Branco", "Acre Time (ACT)", "Rio Branco, Cruzeiro do Sul"),
]

RU_ZONES = [
    z("Europe/Kaliningrad", "Kaliningrad Time (UTC+02:00)", "Kaliningrad"),
    z("Europe/Moscow", "Moscow Time (UTC+03:00)", "Moscow, Saint Petersburg, Kazan"),
    z("Europe/Samara", "Samara Time (UTC+04:00)", "Samara, Izhevsk, Saratov"),
    z("Asia/Yekaterinburg", "Yekaterinburg Time (UTC+05:00)", "Yekaterinburg, Chelyabinsk, Perm"),
    z("Asia/Omsk", "Omsk Time (UTC+06:00)", "Omsk"),
    z("Asia/Krasnoyarsk", "Krasnoyarsk Time (UTC+07:00)", "Krasnoyarsk, Novosibirsk, Tomsk"),
    z("Asia/Irkutsk", "Irkutsk Time (UTC+08:00)", "Irkutsk, Ulan-Ude"),
    z("Asia/Yakutsk", "Yakutsk Time (UTC+09:00)", "Yakutsk, Chita, Blagoveshchensk"),
    z("Asia/Vladivostok", "Vladivostok Time (UTC+10:00)", "Vladivostok, Khabarovsk"),
    z("Asia/Magadan", "Magadan Time (UTC+11:00)", "Magadan, Yuzhno-Sakhalinsk"),
    z("Asia/Kamchatka", "Kamchatka Time (UTC+12:00)", "Petropavlovsk-Kamchatsky, Anadyr"),
]

ID_ZONES = [
    z("Asia/Jakarta", "Western Indonesian Time (WIB, UTC+07:00)", "Jakarta, Surabaya, Bandung, Medan"),
    z("Asia/Makassar", "Central Indonesian Time (WITA, UTC+08:00)", "Bali (Denpasar), Makassar, Balikpapan"),
    z("Asia/Jayapura", "Eastern Indonesian Time (WIT, UTC+09:00)", "Jayapura, Ambon, Sorong"),
]

ES_ZONES = [
    z("Europe/Madrid", "Central European Time (CET/CEST)", "Madrid, Barcelona, Valencia, Seville"),
    z("Atlantic/Canary", "Western European Time (WET/WEST)", "Las Palmas, Santa Cruz de Tenerife, Lanzarote"),
]

PT_ZONES = [
    z("Europe/Lisbon", "Western European Time (WET/WEST)", "Lisbon, Porto, Faro"),
    z("Atlantic/Azores", "Azores Time (AZOT/AZOST)", "Ponta Delgada, Angra do Heroismo"),
]

EC_ZONES = [
    z("America/Guayaquil", "Ecuador Time (ECT, UTC-05:00)", "Quito, Guayaquil, Cuenca"),
    z("Pacific/Galapagos", "Galapagos Time (GALT, UTC-06:00)", "Puerto Ayora, San Cristobal"),
]

CL_ZONES = [
    z("America/Santiago", "Chile Time (CLT/CLST)", "Santiago, Valparaiso, Concepcion"),
    z("America/Punta_Arenas", "Magallanes Time (UTC-03:00 fixed)", "Punta Arenas, Puerto Natales"),
    z("Pacific/Easter", "Easter Island Time (EAST/EASST)", "Hanga Roa"),
]

NZ_ZONES = [
    z("Pacific/Auckland", "New Zealand Time (NZST/NZDT)", "Auckland, Wellington, Christchurch"),
    z("Pacific/Chatham", "Chatham Islands Time (CHAST/CHADT)", "Waitangi (45 min ahead of mainland)"),
]

KZ_ZONES = [
    z("Asia/Almaty", "Kazakhstan Unified Time (UTC+05:00)", "Almaty, Astana, Shymkent"),
    z("Asia/Aqtau", "Western Kazakhstan (UTC+05:00)", "Aktau, Atyrau, Aktobe"),
]

KI_ZONES = [
    z("Pacific/Tarawa", "Gilbert Islands Time (UTC+12:00)", "Tarawa"),
    z("Pacific/Kanton", "Phoenix Islands Time (UTC+13:00)", "Kanton Island"),
    z("Pacific/Kiritimati", "Line Islands Time (UTC+14:00)", "Kiritimati (first inhabited place to greet each day)"),
]

PG_ZONES = [
    z("Pacific/Port_Moresby", "Papua New Guinea Time (UTC+10:00)", "Port Moresby, Lae"),
    z("Pacific/Bougainville", "Bougainville Standard Time (UTC+11:00)", "Buka, Arawa"),
]

MN_ZONES = [
    z("Asia/Ulaanbaatar", "Ulaanbaatar Time (UTC+08:00)", "Ulaanbaatar, Darkhan"),
    z("Asia/Hovd", "Hovd Time (UTC+07:00)", "Khovd, Ulaangom"),
]

# Country definitions:
# (slug, name, iso, continent, iana, lat, lon, dial, currency, airport, capital, pop, workweek, dst_rule, observes_dst, aliases, fact, zones_override)
COUNTRIES = [
    # Europe
    ("united-kingdom", "United Kingdom", "GB", "Europe", "Europe/London", 51.5074, -0.1278, "+44", "GBP (Pound)", "LHR", "London", "67.7M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["UK", "Great Britain", "England", "Scotland", "Wales", "GMT", "BST", "GB"], "Greenwich Mean Time originates from the Royal Observatory in London at zero degrees longitude, serving as the historical baseline for global timekeeping.", None),
    ("germany", "Germany", "DE", "Europe", "Europe/Berlin", 52.5200, 13.4050, "+49", "EUR (Euro)", "FRA", "Berlin", "84.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["DE", "Deutschland", "CET", "CEST"], "Germany operates on Central European Time across all sixteen federal states, synchronized around the 15 degree east meridian passing near Gorlitz.", None),
    ("france", "France", "FR", "Europe", "Europe/Paris", 48.8566, 2.3522, "+33", "EUR (Euro)", "CDG", "Paris", "68.0M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["FR", "CET", "CEST"], "Including its overseas departments and territories across the Pacific, Indian, and Atlantic oceans, France spans twelve distinct time zones, more than any other sovereign state.", None),
    ("italy", "Italy", "IT", "Europe", "Europe/Rome", 41.9028, 12.4964, "+39", "EUR (Euro)", "FCO", "Rome", "58.9M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["IT", "Italia", "CET", "CEST"], "Italy standardized its national clock around Rome mean time in 1866 before adopting Central European Time in 1893.", None),
    ("spain", "Spain", "ES", "Europe", "Europe/Madrid", 40.4168, -3.7038, "+34", "EUR (Euro)", "MAD", "Madrid", "48.3M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST/WEST)", True, ["ES", "Espana", "CET", "Canary Islands"], "Mainland Spain uses Central European Time despite sitting largely west of the Prime Meridian, while the Canary Islands stay one hour behind on Western European Time.", ES_ZONES),
    ("ukraine", "Ukraine", "UA", "Europe", "Europe/Kyiv", 50.4501, 30.5234, "+380", "UAH (Hryvnia)", "KBP", "Kyiv", "37.0M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["UA", "EET", "EEST"], "Ukraine spans roughly eighteen degrees of longitude across Eastern Europe and maintains a single uniform time zone anchored on Eastern European Time.", None),
    ("romania", "Romania", "RO", "Europe", "Europe/Bucharest", 44.4268, 26.1025, "+40", "RON (Leu)", "OTP", "Bucharest", "19.0M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["RO", "EET", "EEST"], "Romania sits squarely on the 25th meridian east inside Eastern European Time, putting Bucharest solar noon close to 12:15 PM standard time.", None),
    ("greece", "Greece", "GR", "Europe", "Europe/Athens", 37.9838, 23.7275, "+30", "EUR (Euro)", "ATH", "Athens", "10.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["GR", "Hellas", "EET", "EEST"], "Greece follows Eastern European Time across its mainland and Aegean islands, running two hours ahead of London and Greenwich throughout the year.", None),
    ("ireland", "Ireland", "IE", "Europe", "Europe/Dublin", 53.3498, -6.2603, "+353", "EUR (Euro)", "DUB", "Dublin", "5.3M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (IST)", True, ["IE", "Eire", "IST", "GMT"], "Statutorily, Ireland defines Irish Standard Time (UTC+01:00) as its base summer time and shifts backward to Greenwich Mean Time during winter.", None),
    ("finland", "Finland", "FI", "Europe", "Europe/Helsinki", 60.1699, 24.9384, "+358", "EUR (Euro)", "HEL", "Helsinki", "5.6M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["FI", "Suomi", "EET", "EEST"], "Because of Finland's high northern latitude, summer daylight in Helsinki exceeds eighteen hours while northern Lapland experiences the midnight sun.", None),
    ("portugal", "Portugal", "PT", "Europe", "Europe/Lisbon", 38.7223, -9.1393, "+351", "EUR (Euro)", "LIS", "Lisbon", "10.5M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (WEST/AZOST)", True, ["PT", "WET", "WEST", "Azores"], "Portugal observes Western European Time alongside London on the continent, while the mid-Atlantic Azores archipelago runs one hour behind Lisbon.", PT_ZONES),
    ("netherlands", "Netherlands", "NL", "Europe", "Europe/Amsterdam", 52.3676, 4.9041, "+31", "EUR (Euro)", "AMS", "Amsterdam", "17.9M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["NL", "Holland", "CET", "CEST"], "Until 1940 the Netherlands maintained unique Amsterdam Time set at UTC+00:19:32 before aligning with Central European Time.", None),
    ("switzerland", "Switzerland", "CH", "Europe", "Europe/Zurich", 46.9480, 7.4474, "+41", "CHF (Swiss Franc)", "ZRH", "Bern", "8.9M", "Mon-Fri (08:30-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["CH", "Swiss", "CET", "CEST"], "Switzerland adopted unified railway time from Bern in 1894, becoming a global hub for precision mechanical and atomic horology.", None),
    ("austria", "Austria", "AT", "Europe", "Europe/Vienna", 48.2082, 16.3738, "+43", "EUR (Euro)", "VIE", "Vienna", "9.1M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["AT", "Osterreich", "CET", "CEST"], "Vienna sits near 16.37 degrees east, giving Austria one of the closest alignments between civil Central European Time and true local solar noon.", None),
    ("belgium", "Belgium", "BE", "Europe", "Europe/Brussels", 50.8503, 4.3517, "+32", "EUR (Euro)", "BRU", "Brussels", "11.8M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["BE", "CET", "CEST"], "Brussels synchronizes EU institutional schedules on Central European Time, matching Paris, Berlin, and Amsterdam year-round.", None),
    ("sweden", "Sweden", "SE", "Europe", "Europe/Stockholm", 59.3293, 18.0686, "+46", "SEK (Krona)", "ARN", "Stockholm", "10.5M", "Mon-Fri (08:30-17:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["SE", "Sverige", "CET", "CEST"], "In 1900 Sweden became one of the first nations to adopt a single standard meridian clock nationwide along the 15th east meridian.", None),
    ("norway", "Norway", "NO", "Europe", "Europe/Oslo", 59.9139, 10.7522, "+47", "NOK (Krone)", "OSL", "Oslo", "5.5M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["NO", "Norge", "CET", "CEST"], "Norway stretches across 26 degrees of longitude from Oslo to Vardo in the Arctic, yet keeps a single national clock on Central European Time.", None),
    ("denmark", "Denmark", "DK", "Europe", "Europe/Copenhagen", 55.6761, 12.5683, "+45", "DKK (Krone)", "CPH", "Copenhagen", "5.9M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["DK", "Danmark", "CET", "CEST"], "Metropolitan Denmark uses Central European Time, while autonomous territories Greenland and the Faroe Islands maintain separate Atlantic clocks.", None),
    ("poland", "Poland", "PL", "Europe", "Europe/Warsaw", 52.2297, 21.0122, "+48", "PLN (Zloty)", "WAW", "Warsaw", "37.6M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["PL", "Polska", "CET", "CEST"], "Warsaw sits near 21 degrees east, making Polish winter daylight fade before 15:40 in December while staying bright past 21:00 in June.", None),
    ("czechia", "Czechia", "CZ", "Europe", "Europe/Prague", 50.0755, 14.4378, "+420", "CZK (Koruna)", "PRG", "Prague", "10.9M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["CZ", "Czech Republic", "CET", "CEST"], "Prague sits almost directly on the 15 degree east reference meridian for Central European Time, keeping civil noon within minutes of solar noon.", None),
    ("hungary", "Hungary", "HU", "Europe", "Europe/Budapest", 47.4979, 19.0402, "+36", "HUF (Forint)", "BUD", "Budapest", "9.6M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["HU", "Magyarorszag", "CET", "CEST"], "Hungary follows Central European Time year-round with EU synchronized summer clock transitions on the last Sundays of March and October.", None),
    ("estonia", "Estonia", "EE", "Europe", "Europe/Tallinn", 59.4370, 24.7536, "+372", "EUR (Euro)", "TLL", "Tallinn", "1.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["EE", "Eesti", "EET", "EEST"], "Estonia operates on Eastern European Time, sharing its business clock with Finland, Latvia, Lithuania, and Greece.", None),
    ("croatia", "Croatia", "HR", "Europe", "Europe/Zagreb", 45.8150, 15.9819, "+385", "EUR (Euro)", "ZAG", "Zagreb", "3.9M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["HR", "Hrvatska", "CET", "CEST"], "Croatia observes Central European Time from Zagreb down the Adriatic coast to Dubrovnik.", None),
    ("russia", "Russia", "RU", "Europe", "Europe/Moscow", 55.7558, 37.6173, "+7", "RUB (Ruble)", "SVO", "Moscow", "144.2M", "Mon-Fri (09:00-18:00)", "No DST (Permanent year-round since 2014)", False, ["RU", "MSK", "Moscow Time"], "Russia spans eleven contiguous time zones from Kaliningrad (UTC+02:00) to Kamchatka (UTC+12:00) and abolished seasonal clock changes permanently in 2014.", RU_ZONES),
    ("iceland", "Iceland", "IS", "Europe", "Atlantic/Reykjavik", 64.1466, -21.9426, "+354", "ISK (Krona)", "KEF", "Reykjavik", "0.4M", "Mon-Fri (09:00-17:00)", "No DST (UTC+00:00 year-round)", False, ["IS", "GMT", "UTC"], "Iceland stays on UTC+00:00 all year even though Reykjavik sits geographically near 22 degrees west, aligning its workday with European markets.", None),
    ("bulgaria", "Bulgaria", "BG", "Europe", "Europe/Sofia", 42.6977, 23.3219, "+359", "BGN (Lev)", "SOF", "Sofia", "6.4M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["BG", "EET", "EEST"], "Bulgaria uses Eastern European Time, keeping Sofia two hours ahead of Greenwich Mean Time in winter and three ahead in summer.", None),
    ("serbia", "Serbia", "RS", "Europe", "Europe/Belgrade", 44.7866, 20.4489, "+381", "RSD (Dinar)", "BEG", "Belgrade", "6.6M", "Mon-Fri (09:00-17:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["RS", "CET", "CEST"], "Serbia follows Central European Time across Belgrade and Novi Sad, aligned with neighboring Hungary and Croatia.", None),
    ("latvia", "Latvia", "LV", "Europe", "Europe/Riga", 56.9496, 24.1052, "+371", "EUR (Euro)", "RIX", "Riga", "1.9M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["LV", "EET", "EEST"], "Latvia keeps Eastern European Time year-round with EU daylight saving transitions.", None),
    ("lithuania", "Lithuania", "LT", "Europe", "Europe/Vilnius", 54.6872, 25.2797, "+370", "EUR (Euro)", "VNO", "Vilnius", "2.9M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["LT", "EET", "EEST"], "Vilnius operates on Eastern European Time, placing it one hour ahead of Warsaw despite sharing a direct border with Poland.", None),
    ("slovakia", "Slovakia", "SK", "Europe", "Europe/Bratislava", 48.1486, 17.1077, "+421", "EUR (Euro)", "BTS", "Bratislava", "5.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["SK", "CET", "CEST"], "Bratislava sits less than sixty kilometers from Vienna and shares identical Central European Time hours with Austria and Czechia.", None),
    ("luxembourg", "Luxembourg", "LU", "Europe", "Europe/Luxembourg", 49.6116, 6.1319, "+352", "EUR (Euro)", "LUX", "Luxembourg", "0.7M", "Mon-Fri (08:30-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["LU", "CET", "CEST"], "Luxembourg runs on Central European Time, matching major Eurozone financial centers in Frankfurt and Paris.", None),
    ("moldova", "Moldova", "MD", "Europe", "Europe/Chisinau", 47.0105, 28.8638, "+373", "MDL (Leu)", "RMO", "Chisinau", "2.5M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["MD", "EET", "EEST", "Chisinau"], "Moldova follows Eastern European Time (UTC+02:00) in winter and shifts to UTC+03:00 on the same European schedule as Romania and Ukraine.", None),
    ("belarus", "Belarus", "BY", "Europe", "Europe/Minsk", 53.9006, 27.5590, "+375", "BYN (Ruble)", "MSQ", "Minsk", "9.2M", "Mon-Fri (09:00-18:00)", "No DST (FET UTC+03:00 year-round)", False, ["BY", "MSK", "FET", "Minsk"], "Belarus stays on Further-Eastern European Time (UTC+03:00) permanently, matching Moscow and Istanbul year-round after ending DST in 2011.", None),
    ("malta", "Malta", "MT", "Europe", "Europe/Malta", 35.8989, 14.5146, "+356", "EUR (Euro)", "MLA", "Valletta", "0.5M", "Mon-Fri (08:30-17:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["MT", "CET", "CEST"], "Situated near 14.5 degrees east in the central Mediterranean, Malta enjoys one of Europe's cleanest alignments with the CET 15 degree meridian.", None),

    # North America
    ("united-states", "United States", "US", "North America", "America/New_York", 38.9072, -77.0369, "+1", "USD ($)", "JFK", "Washington DC", "334.9M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (except AZ/HI)", True, ["USA", "US", "America", "EST", "CST", "MST", "PST"], "The contiguous United States spans four primary time zones from Eastern to Pacific, while Alaska, Hawaii, and island territories extend total coverage across nine zones.", US_ZONES),
    ("canada", "Canada", "CA", "North America", "America/Toronto", 45.4215, -75.6972, "+1", "CAD ($)", "YYZ", "Ottawa", "40.1M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (except SK)", True, ["CA", "EST", "CST", "MST", "PST", "NST"], "Canada spans six primary time zones from Pacific Time in British Columbia to Newfoundland Time at UTC-03:30, a rare half-hour offset.", CA_ZONES),
    ("mexico", "Mexico", "MX", "North America", "America/Mexico_City", 19.4326, -99.1332, "+52", "MXN ($)", "MEX", "Mexico City", "128.5M", "Mon-Fri (09:00-18:00)", "No DST in most regions (since Oct 2022)", False, ["MX", "CST", "CDMX"], "Mexico ended seasonal daylight saving across most of the country in late 2022, leaving only select northern border municipalities synchronized with US clock changes.", MX_ZONES),
    ("jamaica", "Jamaica", "JM", "North America", "America/Jamaica", 17.9712, -76.7936, "+1-876", "JMD ($)", "KIN", "Kingston", "2.8M", "Mon-Fri (08:30-17:00)", "No DST (EST year-round)", False, ["JM", "EST"], "Jamaica stays on UTC-05:00 all year without daylight saving, matching US Eastern Time in winter and US Central Daylight Time in summer.", None),
    ("costa-rica", "Costa Rica", "CR", "North America", "America/Costa_Rica", 9.9281, -84.0907, "+506", "CRC (Colon)", "SJO", "San Jose", "5.2M", "Mon-Fri (08:00-17:00)", "No DST (CST year-round)", False, ["CR", "CST"], "Located near ten degrees north latitude, Costa Rica enjoys nearly equal twelve-hour days year-round on fixed UTC-06:00.", None),
    ("dominican-republic", "Dominican Republic", "DO", "North America", "America/Santo_Domingo", 18.4861, -69.9312, "+1-809", "DOP ($)", "SDQ", "Santo Domingo", "11.3M", "Mon-Fri (08:30-17:30)", "No DST (AST year-round)", False, ["DO", "AST"], "The Dominican Republic observes Atlantic Standard Time (UTC-04:00) permanently, aligning with New York during US summer months.", None),
    ("guatemala", "Guatemala", "GT", "North America", "America/Guatemala", 14.6349, -90.5069, "+502", "GTQ (Quetzal)", "GUA", "Guatemala City", "18.1M", "Mon-Fri (08:00-17:00)", "No DST (CST year-round)", False, ["GT", "CST"], "Guatemala runs on fixed Central Standard Time (UTC-06:00) without seasonal clock adjustments.", None),
    ("honduras", "Honduras", "HN", "North America", "America/Tegucigalpa", 14.0723, -87.1921, "+504", "HNL (Lempira)", "TGU", "Tegucigalpa", "10.6M", "Mon-Fri (08:00-17:00)", "No DST (CST year-round)", False, ["HN", "CST"], "Honduras uses Central Standard Time (UTC-06:00) year-round across Tegucigalpa, San Pedro Sula, and the Bay Islands.", None),
    ("panama", "Panama", "PA", "North America", "America/Panama", 8.9824, -79.5199, "+507", "PAB (Balboa)", "PTY", "Panama City", "4.5M", "Mon-Fri (08:30-17:30)", "No DST (EST year-round)", False, ["PA", "EST"], "Panama keeps Eastern Standard Time (UTC-05:00) year-round, aligning maritime and financial traffic through the Panama Canal.", None),
    ("cuba", "Cuba", "CU", "North America", "America/Havana", 23.1136, -82.3666, "+53", "CUP (Peso)", "HAV", "Havana", "11.1M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["CU", "CST", "CDT"], "Cuba observes Cuba Daylight Time on the same calendar dates as North American Eastern Time.", None),
    ("bahamas", "Bahamas", "BS", "North America", "America/Nassau", 25.0443, -77.3504, "+1-242", "BSD ($)", "NAS", "Nassau", "0.4M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["BS", "EST", "EDT"], "The Bahamas mirrors US Eastern Time and its spring and autumn daylight saving transitions.", None),
    ("barbados", "Barbados", "BB", "North America", "America/Barbados", 13.1132, -59.5988, "+1-246", "BBD ($)", "BGI", "Bridgetown", "0.3M", "Mon-Fri (08:30-16:30)", "No DST (AST year-round)", False, ["BB", "AST"], "Located at the eastern edge of the Caribbean, Barbados maintains Atlantic Standard Time (UTC-04:00) all year.", None),
    ("puerto-rico", "Puerto Rico", "PR", "North America", "America/Puerto_Rico", 18.4655, -66.1057, "+1-787", "USD ($)", "SJU", "San Juan", "3.2M", "Mon-Fri (08:30-17:00)", "No DST (AST year-round)", False, ["PR", "AST"], "Puerto Rico uses Atlantic Standard Time (UTC-04:00) year-round without daylight saving, matching US Eastern Time in summer.", None),
    ("el-salvador", "El Salvador", "SV", "North America", "America/El_Salvador", 13.6929, -89.2182, "+503", "USD ($)", "SAL", "San Salvador", "6.3M", "Mon-Fri (08:00-17:00)", "No DST (CST UTC-06:00 year-round)", False, ["SV", "CST", "San Salvador"], "El Salvador maintains fixed Central Standard Time (UTC-06:00) year-round across San Salvador, Santa Ana, and coastal La Libertad.", None),
    ("bermuda", "Bermuda", "BM", "North America", "Atlantic/Bermuda", 32.3078, -64.7505, "+1-441", "BMD ($)", "BDA", "Hamilton", "0.06M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (ADT)", True, ["BM", "AST", "ADT", "Hamilton"], "Positioned in the North Atlantic near 65 degrees west, Bermuda keeps Atlantic Time one hour ahead of New York across both standard and daylight seasons.", None),
    ("trinidad-and-tobago", "Trinidad and Tobago", "TT", "North America", "America/Port_of_Spain", 10.6918, -61.2225, "+1-868", "TTD ($)", "POS", "Port of Spain", "1.5M", "Mon-Fri (08:00-16:30)", "No DST (AST UTC-04:00 year-round)", False, ["TT", "AST", "Port of Spain"], "Trinidad and Tobago runs on permanent Atlantic Standard Time (UTC-04:00), aligning Port of Spain with Caracas and eastern Caribbean finance.", None),

    # South America
    ("brazil", "Brazil", "BR", "South America", "America/Sao_Paulo", -15.7975, -47.8919, "+55", "BRL (Real)", "GRU", "Brasilia", "216.4M", "Mon-Fri (09:00-18:00)", "No DST (abolished in 2019)", False, ["BR", "Brasil", "BRT"], "Brazil spans four time zones across South America, with over ninety percent of its population living on Brasilia Time (UTC-03:00), which dropped DST in 2019.", BR_ZONES),
    ("argentina", "Argentina", "AR", "South America", "America/Argentina/Buenos_Aires", -34.6037, -58.3816, "+54", "ARS (Peso)", "EZE", "Buenos Aires", "46.7M", "Mon-Fri (09:00-18:00)", "No DST (ART year-round)", False, ["AR", "ART"], "Argentina maintains UTC-03:00 across the entire country despite sitting geographically closer to the UTC-04:00 meridian.", None),
    ("chile", "Chile", "CL", "South America", "America/Santiago", -33.4489, -70.6693, "+56", "CLP (Peso)", "SCL", "Santiago", "19.6M", "Mon-Fri (09:00-18:00)", "1st Sun Sep to 1st Sun Apr (except Magallanes)", True, ["CL", "CLT", "CLST"], "Because Chile lies in the Southern Hemisphere, its daylight saving runs from September through April, while southern Magallanes remains on UTC-03:00 all year.", CL_ZONES),
    ("colombia", "Colombia", "CO", "South America", "America/Bogota", 4.7110, -74.0721, "+57", "COP (Peso)", "BOG", "Bogota", "52.2M", "Mon-Fri (08:00-17:30)", "No DST (COT year-round)", False, ["CO", "COT"], "Sitting near the equator, Colombia maintains fixed UTC-05:00 with minimal seasonal variation in sunrise and sunset times.", None),
    ("peru", "Peru", "PE", "South America", "America/Lima", -12.0464, -77.0428, "+51", "PEN (Sol)", "LIM", "Lima", "34.4M", "Mon-Fri (09:00-18:00)", "No DST (PET year-round)", False, ["PE", "PET"], "Peru operates on fixed Peru Time (UTC-05:00), sharing its clock with Colombia and winter US Eastern Time.", None),
    ("ecuador", "Ecuador", "EC", "South America", "America/Guayaquil", -0.1807, -78.4678, "+593", "USD ($)", "UIO", "Quito", "18.2M", "Mon-Fri (08:30-17:30)", "No DST (ECT/GALT year-round)", False, ["EC", "ECT", "Galapagos"], "Mainland Ecuador sits directly on the equator at UTC-05:00, while the Galapagos Islands lie one hour west at UTC-06:00.", EC_ZONES),
    ("venezuela", "Venezuela", "VE", "South America", "America/Caracas", 10.4806, -66.9036, "+58", "VES (Bolivar)", "CCS", "Caracas", "28.8M", "Mon-Fri (08:30-17:00)", "No DST (VET year-round)", False, ["VE", "VET"], "Venezuela reverted from a half-hour offset back to full UTC-04:00 in 2016 to conserve morning daylight.", None),
    ("uruguay", "Uruguay", "UY", "South America", "America/Montevideo", -34.9011, -56.1645, "+598", "UYU (Peso)", "MVD", "Montevideo", "3.4M", "Mon-Fri (09:00-18:00)", "No DST (UYT year-round)", False, ["UY", "UYT"], "Uruguay observes fixed UTC-03:00 year-round, sharing identical banking hours with Buenos Aires and Sao Paulo.", None),
    ("bolivia", "Bolivia", "BO", "South America", "America/La_Paz", -16.4897, -68.1193, "+591", "BOB (Boliviano)", "LPB", "La Paz", "12.4M", "Mon-Fri (08:30-17:30)", "No DST (BOT year-round)", False, ["BO", "BOT"], "Bolivia stays on Bolivia Time (UTC-04:00) all year without seasonal clock adjustments.", None),
    ("paraguay", "Paraguay", "PY", "South America", "America/Asuncion", -25.2637, -57.5759, "+595", "PYG (Guarani)", "ASU", "Asuncion", "6.9M", "Mon-Fri (08:00-17:30)", "No DST (Permanent UTC-03:00 since 2024)", False, ["PY", "PYT"], "Paraguay moved permanently to UTC-03:00 in 2024 to eliminate biannual clock shifts and align with Mercosur neighbors.", None),

    # Asia
    ("india", "India", "IN", "Asia", "Asia/Kolkata", 28.6139, 77.2090, "+91", "INR (Rupee)", "DEL", "New Delhi", "1.43B", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["IN", "Bharat", "IST"], "India spans nearly thirty degrees of longitude under a single Indian Standard Time zone (UTC+05:30) anchored on the 82.5 degree east meridian near Mirzapur.", None),
    ("japan", "Japan", "JP", "Asia", "Asia/Tokyo", 35.6762, 139.6503, "+81", "JPY (Yen)", "HND", "Tokyo", "124.5M", "Mon-Fri (09:00-18:00)", "No DST (JST UTC+09:00 year-round)", False, ["JP", "Nippon", "JST"], "Japan Standard Time (UTC+09:00) is set from the 135 degree east meridian passing through Akashi City and has not observed DST since 1951.", None),
    ("china", "China", "CN", "Asia", "Asia/Shanghai", 39.9042, 116.4074, "+86", "CNY (Yuan)", "PEK", "Beijing", "1.41B", "Mon-Fri (09:00-18:00)", "No DST (CST UTC+08:00 year-round)", False, ["CN", "PRC", "CST", "Beijing Time"], "Despite spanning five geographical solar zones from Xinjiang to Heilongjiang, all of mainland China follows unified Beijing Time (UTC+08:00).", None),
    ("singapore", "Singapore", "SG", "Asia", "Asia/Singapore", 1.3521, 103.8198, "+65", "SGD ($)", "SIN", "Singapore", "5.9M", "Mon-Fri (09:00-18:00)", "No DST (SGT UTC+08:00 year-round)", False, ["SG", "SGT"], "Located just north of the equator, Singapore shifted permanently to UTC+08:00 in 1982 to match regional trading partners in Hong Kong and Taipei.", None),
    ("philippines", "Philippines", "PH", "Asia", "Asia/Manila", 14.5995, 120.9842, "+63", "PHP (Peso)", "MNL", "Manila", "117.3M", "Mon-Fri (08:30-17:30)", "No DST (PHT UTC+08:00 year-round)", False, ["PH", "PST", "PHT"], "Philippine Standard Time (UTC+08:00) sits cleanly on the 120 degree east meridian running right past Manila.", None),
    ("pakistan", "Pakistan", "PK", "Asia", "Asia/Karachi", 33.6844, 73.0479, "+92", "PKR (Rupee)", "KHI", "Islamabad", "240.5M", "Mon-Fri (09:00-17:30)", "No DST (PKT UTC+05:00 year-round)", False, ["PK", "PKT"], "Pakistan Standard Time (UTC+05:00) sits thirty minutes behind neighboring India and aligns with Western Asian and Central Asian hubs.", None),
    ("hong-kong", "Hong Kong", "HK", "Asia", "Asia/Hong_Kong", 22.3193, 114.1694, "+852", "HKD ($)", "HKG", "Hong Kong", "7.5M", "Mon-Fri (09:00-18:00)", "No DST (HKT UTC+08:00 year-round)", False, ["HK", "HKT"], "Hong Kong Time (UTC+08:00) is maintained by the Hong Kong Observatory and has remained fixed without daylight saving since 1979.", None),
    ("thailand", "Thailand", "TH", "Asia", "Asia/Bangkok", 13.7563, 100.5018, "+66", "THB (Baht)", "BKK", "Bangkok", "71.8M", "Mon-Fri (08:30-17:30)", "No DST (ICT UTC+07:00 year-round)", False, ["TH", "ICT"], "Thailand keeps Indochina Time (UTC+07:00) year-round, putting Bangkok exactly one hour behind Singapore and seven ahead of UTC.", None),
    ("georgia", "Georgia", "GE", "Asia", "Asia/Tbilisi", 41.7151, 44.8271, "+995", "GEL (Lari)", "TBS", "Tbilisi", "3.7M", "Mon-Fri (09:30-18:00)", "No DST (GET UTC+04:00 year-round)", False, ["GE", "GET"], "Situated in the Caucasus crossroads between Europe and Asia, Georgia uses fixed UTC+04:00 year-round alongside Dubai and Baku.", None),
    ("south-korea", "South Korea", "KR", "Asia", "Asia/Seoul", 37.5665, 126.9780, "+82", "KRW (Won)", "ICN", "Seoul", "51.7M", "Mon-Fri (09:00-18:00)", "No DST (KST UTC+09:00 year-round)", False, ["KR", "Korea", "KST"], "Korea Standard Time (UTC+09:00) keeps Seoul in the exact same time zone as Tokyo all year without seasonal clock adjustments.", None),
    ("vietnam", "Vietnam", "VN", "Asia", "Asia/Ho_Chi_Minh", 21.0285, 105.8542, "+84", "VND (Dong)", "SGN", "Hanoi", "98.9M", "Mon-Fri (08:30-17:30)", "No DST (ICT UTC+07:00 year-round)", False, ["VN", "ICT"], "Unified Vietnam observes Indochina Time (UTC+07:00) from Hanoi in the north to Ho Chi Minh City in the south.", None),
    ("bangladesh", "Bangladesh", "BD", "Asia", "Asia/Dhaka", 23.8103, 90.4125, "+880", "BDT (Taka)", "DAC", "Dhaka", "173.0M", "Sun-Thu (09:00-17:00)", "No DST (BST UTC+06:00 year-round)", False, ["BD", "BDT"], "Bangladesh Standard Time sits on the 90 degree east meridian at UTC+06:00, exactly thirty minutes ahead of India.", None),
    ("sri-lanka", "Sri Lanka", "LK", "Asia", "Asia/Colombo", 6.9271, 79.8612, "+94", "LKR (Rupee)", "CMB", "Colombo", "22.0M", "Mon-Fri (08:30-17:00)", "No DST (SLST UTC+05:30 year-round)", False, ["LK", "SLST", "IST"], "Sri Lanka maintains UTC+05:30 all year, synchronizing its commercial clock directly with India.", None),
    ("nepal", "Nepal", "NP", "Asia", "Asia/Kathmandu", 27.7172, 85.3240, "+977", "NPR (Rupee)", "KTM", "Kathmandu", "30.9M", "Sun-Fri (09:30-17:00)", "No DST (NPT UTC+05:45 year-round)", False, ["NP", "NPT"], "Nepal Time (UTC+05:45) is the world's most famous quarter-hour official offset, measured from Mount Gaurishankar at 86.25 degrees east.", None),
    ("malaysia", "Malaysia", "MY", "Asia", "Asia/Kuala_Lumpur", 3.1390, 101.6869, "+60", "MYR (Ringgit)", "KUL", "Kuala Lumpur", "34.3M", "Mon-Fri (09:00-18:00)", "No DST (MYT UTC+08:00 year-round)", False, ["MY", "MYT"], "Peninsular Malaysia and East Malaysia on Borneo both follow UTC+08:00, creating a single national business clock across the South China Sea.", None),
    ("indonesia", "Indonesia", "ID", "Asia", "Asia/Jakarta", -6.2088, 106.8456, "+62", "IDR (Rupiah)", "CGK", "Jakarta", "277.5M", "Mon-Fri (08:30-17:30)", "No DST (WIB/WITA/WIT year-round)", False, ["ID", "WIB", "WITA", "WIT"], "Extending over five thousand kilometers along the equator, Indonesia divides its archipelago into three fixed zones: WIB, WITA, and WIT.", ID_ZONES),
    ("taiwan", "Taiwan", "TW", "Asia", "Asia/Taipei", 25.0330, 121.5654, "+886", "TWD ($)", "TPE", "Taipei", "23.4M", "Mon-Fri (09:00-18:00)", "No DST (NST UTC+08:00 year-round)", False, ["TW", "Taipei"], "Taiwan runs on fixed UTC+08:00, aligned geographically with the 120 degree east meridian.", None),
    ("kazakhstan", "Kazakhstan", "KZ", "Asia", "Asia/Almaty", 51.1694, 71.4491, "+7", "KZT (Tenge)", "NQZ", "Astana", "20.0M", "Mon-Fri (09:00-18:00)", "No DST (Unified UTC+05:00 since 2024)", False, ["KZ", "AQTT", "ALMT"], "In March 2024 Kazakhstan merged its eastern and western zones into a single nationwide UTC+05:00 clock spanning the entire steppe.", KZ_ZONES),
    ("armenia", "Armenia", "AM", "Asia", "Asia/Yerevan", 40.1792, 44.4991, "+374", "AMD (Dram)", "EVN", "Yerevan", "2.8M", "Mon-Fri (09:00-18:00)", "No DST (AMT UTC+04:00 year-round)", False, ["AM", "AMT"], "Armenia maintains fixed UTC+04:00 year-round after discontinuing daylight saving transitions in 2012.", None),
    ("azerbaijan", "Azerbaijan", "AZ", "Asia", "Asia/Baku", 40.4093, 49.8671, "+994", "AZN (Manat)", "GYD", "Baku", "10.2M", "Mon-Fri (09:00-18:00)", "No DST (AZT UTC+04:00 year-round)", False, ["AZ", "AZT"], "Sitting along the Caspian Sea, Azerbaijan stays on UTC+04:00 all year.", None),
    ("uzbekistan", "Uzbekistan", "UZ", "Asia", "Asia/Tashkent", 41.2995, 69.2401, "+998", "UZS (Som)", "TAS", "Tashkent", "36.4M", "Mon-Fri (09:00-18:00)", "No DST (UZT UTC+05:00 year-round)", False, ["UZ", "UZT"], "Uzbekistan uses Uzbekistan Time (UTC+05:00) nationwide across Tashkent, Samarkand, and Bukhara.", None),
    ("cambodia", "Cambodia", "KH", "Asia", "Asia/Phnom_Penh", 11.5564, 104.9282, "+855", "KHR (Riel)", "PNH", "Phnom Penh", "17.0M", "Mon-Fri (08:00-17:00)", "No DST (ICT UTC+07:00 year-round)", False, ["KH", "ICT"], "Cambodia observes Indochina Time (UTC+07:00) alongside Thailand and Vietnam.", None),
    ("myanmar", "Myanmar", "MM", "Asia", "Asia/Yangon", 16.8661, 96.1951, "+95", "MMK (Kyat)", "RGN", "Naypyidaw", "54.6M", "Mon-Fri (09:00-17:00)", "No DST (MMT UTC+06:30 year-round)", False, ["MM", "Burma", "MMT"], "Myanmar Standard Time (UTC+06:30) sits midway between Thailand and Bangladesh on a dedicated half-hour meridian.", None),
    ("maldives", "Maldives", "MV", "Asia", "Indian/Maldives", 4.1755, 73.5093, "+960", "MVR (Rufiyaa)", "MLE", "Male", "0.5M", "Sun-Thu (08:00-16:00)", "No DST (MVT UTC+05:00 year-round)", False, ["MV", "MVT"], "The Maldives archipelago runs on UTC+05:00, though select private island resorts informally add one hour of resort time for extra evening sunlight.", None),
    ("mongolia", "Mongolia", "MN", "Asia", "Asia/Ulaanbaatar", 47.8864, 106.9057, "+976", "MNT (Tugrik)", "UBN", "Ulaanbaatar", "3.5M", "Mon-Fri (09:00-18:00)", "No DST (ULAT/HOVT year-round)", False, ["MN", "ULAT"], "Mongolia spans two fixed time zones, with Ulaanbaatar on UTC+08:00 and the western provinces around Khovd on UTC+07:00.", MN_ZONES),
    ("afghanistan", "Afghanistan", "AF", "Asia", "Asia/Kabul", 34.5553, 69.2075, "+93", "AFN (Afghani)", "KBL", "Kabul", "42.2M", "Sat-Wed (08:30-16:30)", "No DST (AFT UTC+04:30 year-round)", False, ["AF", "AFT", "Kabul"], "Afghanistan Standard Time (UTC+04:30) sits on a dedicated half-hour meridian, placing Kabul one hour ahead of Iran and one hour behind India.", None),
    ("laos", "Laos", "LA", "Asia", "Asia/Vientiane", 17.9757, 102.6331, "+856", "LAK (Kip)", "VTE", "Vientiane", "7.6M", "Mon-Fri (08:00-17:00)", "No DST (ICT UTC+07:00 year-round)", False, ["LA", "ICT", "Vientiane"], "Laos runs on Indochina Time (UTC+07:00) year-round, sharing identical clock hours with neighboring Thailand, Vietnam, and Cambodia.", None),

    # Middle East
    ("iran", "Iran", "IR", "Middle East", "Asia/Tehran", 35.6892, 51.3890, "+98", "Iranian Rial (IRR)", "IKA", "Tehran", "89.2M", "Sat-Wed (08:30-16:30)", "No DST (IRST UTC+03:30 year-round since 2022)", False, ["IR", "IRST", "IRDT", "Tehran"], "Iran Standard Time (UTC+03:30) sits on the 52.5 degree east meridian, placing Tehran permanently thirty minutes behind Dubai and one hour behind Afghanistan after abolishing DST in 2022.", None),
    ("uae", "United Arab Emirates", "AE", "Middle East", "Asia/Dubai", 24.4539, 54.3773, "+971", "AED (Dirham)", "DXB", "Abu Dhabi", "9.5M", "Mon-Fri (08:30-17:30)", "No DST (GST UTC+04:00 year-round)", False, ["UAE", "AE", "Emirates", "GST"], "Gulf Standard Time (UTC+04:00) gives the UAE seamless same-day overlap between morning Asian trading and afternoon European sessions.", None),
    ("saudi-arabia", "Saudi Arabia", "SA", "Middle East", "Asia/Riyadh", 24.7136, 46.6753, "+966", "SAR (Riyal)", "RUH", "Riyadh", "36.9M", "Sun-Thu (08:30-17:00)", "No DST (AST UTC+03:00 year-round)", False, ["SA", "KSA", "AST"], "Saudi Arabia operates on Arabia Standard Time (UTC+03:00) all year with a Sunday through Thursday commercial workweek.", None),
    ("qatar", "Qatar", "QA", "Middle East", "Asia/Qatar", 25.2854, 51.5310, "+974", "QAR (Riyal)", "DOH", "Doha", "2.7M", "Sun-Thu (08:00-16:30)", "No DST (AST UTC+03:00 year-round)", False, ["QA", "AST"], "Qatar follows Arabia Standard Time (UTC+03:00) year-round without daylight saving changes.", None),
    ("kuwait", "Kuwait", "KW", "Middle East", "Asia/Kuwait", 29.3759, 47.9774, "+965", "KWD (Dinar)", "KWI", "Kuwait City", "4.3M", "Sun-Thu (08:00-16:30)", "No DST (AST UTC+03:00 year-round)", False, ["KW", "AST"], "Kuwait stays fixed on Arabia Standard Time (UTC+03:00) across all seasons.", None),
    ("israel", "Israel", "IL", "Middle East", "Asia/Jerusalem", 31.7683, 35.2137, "+972", "ILS (Shekel)", "TLV", "Jerusalem", "9.8M", "Sun-Thu (09:00-18:00)", "Fri before last Sun Mar to last Sun Oct (IDT)", True, ["IL", "IST", "IDT"], "Israel transitions into Israel Daylight Time on the Friday preceding the last Sunday of March, running a Sunday to Thursday business week.", None),
    ("jordan", "Jordan", "JO", "Middle East", "Asia/Amman", 31.9454, 35.9284, "+962", "JOD (Dinar)", "AMM", "Amman", "11.3M", "Sun-Thu (08:30-17:00)", "No DST (Permanent UTC+03:00 since 2022)", False, ["JO", "EET", "AST"], "Jordan adopted permanent UTC+03:00 in late 2022, aligning Amman year-round with Saudi Arabia and Qatar.", None),
    ("turkey", "Turkey", "TR", "Middle East", "Europe/Istanbul", 39.9334, 32.8597, "+90", "TRY (Lira)", "IST", "Ankara", "85.8M", "Mon-Fri (09:00-18:00)", "No DST (Permanent TRT UTC+03:00 since 2016)", False, ["TR", "Turkiye", "TRT"], "Turkey moved to permanent UTC+03:00 in 2016, keeping Ankara and Istanbul aligned with Moscow and Riyadh year-round.", None),
    ("yemen", "Yemen", "YE", "Middle East", "Asia/Aden", 15.3694, 44.1910, "+967", "YER (Rial)", "SAH", "Sanaa", "34.4M", "Sun-Thu (08:00-15:00)", "No DST (AST UTC+03:00 year-round)", False, ["YE", "AST"], "Yemen maintains Arabia Standard Time (UTC+03:00) across Sanaa, Aden, and Socotra without daylight saving.", None),
    ("oman", "Oman", "OM", "Middle East", "Asia/Muscat", 23.5880, 58.3829, "+968", "OMR (Rial)", "MCT", "Muscat", "4.6M", "Sun-Thu (08:00-16:30)", "No DST (GST UTC+04:00 year-round)", False, ["OM", "GST"], "Oman sits at the eastern tip of the Arabian Peninsula on Gulf Standard Time (UTC+04:00), matching Dubai and Abu Dhabi.", None),
    ("bahrain", "Bahrain", "BH", "Middle East", "Asia/Bahrain", 26.2285, 50.5860, "+973", "BHD (Dinar)", "BAH", "Manama", "1.5M", "Sun-Thu (08:00-16:30)", "No DST (AST UTC+03:00 year-round)", False, ["BH", "AST"], "Bahrain follows Arabia Standard Time (UTC+03:00), keeping Manama financial hours one hour behind Dubai.", None),
    ("cyprus", "Cyprus", "CY", "Middle East", "Asia/Nicosia", 35.1856, 33.3823, "+357", "EUR (Euro)", "LCA", "Nicosia", "1.3M", "Mon-Fri (08:30-17:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["CY", "EET", "EEST"], "Cyprus uses Eastern European Time with EU summer clock changes, matching Athens and Bucharest.", None),
    ("lebanon", "Lebanon", "LB", "Middle East", "Asia/Beirut", 33.8938, 35.5018, "+961", "LBP (Pound)", "BEY", "Beirut", "5.3M", "Mon-Fri (08:30-17:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["LB", "EET", "EEST"], "Lebanon shifts between Eastern European Time (UTC+02:00) in winter and UTC+03:00 during summer months.", None),
    ("iraq", "Iraq", "IQ", "Middle East", "Asia/Baghdad", 33.3152, 44.3661, "+964", "IQD (Dinar)", "BGW", "Baghdad", "45.5M", "Sun-Thu (08:00-15:00)", "No DST (AST UTC+03:00 year-round)", False, ["IQ", "AST"], "Iraq uses Arabia Standard Time (UTC+03:00) year-round after abolishing daylight saving in 2008.", None),

    # Africa
    ("nigeria", "Nigeria", "NG", "Africa", "Africa/Lagos", 9.0765, 7.3986, "+234", "NGN (Naira)", "LOS", "Abuja", "223.8M", "Mon-Fri (08:00-17:00)", "No DST (WAT UTC+01:00 year-round)", False, ["NG", "WAT"], "Nigeria keeps West Africa Time (UTC+01:00) year-round, putting Abuja and Lagos in sync with London during British Summer Time.", None),
    ("egypt", "Egypt", "EG", "Africa", "Africa/Cairo", 30.0444, 31.2357, "+20", "EGP (Pound)", "CAI", "Cairo", "112.7M", "Sun-Thu (09:00-17:00)", "Last Fri Apr to Last Thu Oct (EEST)", True, ["EG", "EET", "EEST"], "Egypt reinstated seasonal daylight saving in 2023, advancing Cairo clocks on the final Friday of April and returning on the final Thursday of October.", None),
    ("south-africa", "South Africa", "ZA", "Africa", "Africa/Johannesburg", -25.7479, 28.2293, "+27", "ZAR (Rand)", "JNB", "Pretoria", "60.4M", "Mon-Fri (08:30-17:00)", "No DST (SAST UTC+02:00 year-round)", False, ["ZA", "RSA", "SAST"], "South Africa Standard Time (UTC+02:00) runs uniformly across Pretoria, Johannesburg, and Cape Town without seasonal adjustments.", None),
    ("kenya", "Kenya", "KE", "Africa", "Africa/Nairobi", -1.2921, 36.8219, "+254", "KES (Shilling)", "NBO", "Nairobi", "55.1M", "Mon-Fri (08:30-17:00)", "No DST (EAT UTC+03:00 year-round)", False, ["KE", "EAT"], "Crossing the equator, Kenya operates on fixed East Africa Time (UTC+03:00) with sunrise consistently near 06:30 every month.", None),
    ("ghana", "Ghana", "GH", "Africa", "Africa/Accra", 5.6037, -0.1870, "+233", "GHS (Cedi)", "ACC", "Accra", "34.1M", "Mon-Fri (08:30-17:00)", "No DST (GMT UTC+00:00 year-round)", False, ["GH", "GMT"], "Tema near Accra sits virtually at the intersection of the Prime Meridian and the equator, keeping Ghana on true UTC+00:00 all year.", None),
    ("zimbabwe", "Zimbabwe", "ZW", "Africa", "Africa/Harare", -17.8252, 31.0335, "+263", "ZWL (Dollar)", "HRE", "Harare", "16.7M", "Mon-Fri (08:00-17:00)", "No DST (CAT UTC+02:00 year-round)", False, ["ZW", "CAT"], "Zimbabwe stays on Central Africa Time (UTC+02:00) year-round, sharing identical clock hours with South Africa and Zambia.", None),
    ("zambia", "Zambia", "ZM", "Africa", "Africa/Lusaka", -15.3875, 28.3228, "+260", "ZMW (Kwacha)", "LUN", "Lusaka", "20.6M", "Mon-Fri (08:00-17:00)", "No DST (CAT UTC+02:00 year-round)", False, ["ZM", "CAT"], "Zambia sits squarely around 28 degrees east in Central Africa Time (UTC+02:00).", None),
    ("morocco", "Morocco", "MA", "Africa", "Africa/Casablanca", 34.0209, -6.8416, "+212", "MAD (Dirham)", "CMN", "Rabat", "37.8M", "Mon-Fri (09:00-17:00)", "Permanent UTC+01:00 except during Ramadan", True, ["MA", "WEST"], "Morocco maintains UTC+01:00 year-round except for a temporary one-hour shift back to UTC+00:00 during the lunar month of Ramadan.", None),
    ("ethiopia", "Ethiopia", "ET", "Africa", "Africa/Addis_Ababa", 9.0320, 38.7469, "+251", "ETB (Birr)", "ADD", "Addis Ababa", "126.5M", "Mon-Fri (08:30-17:30)", "No DST (EAT UTC+03:00 year-round)", False, ["ET", "EAT"], "While official international clocks use EAT (UTC+03:00), traditional Ethiopian time counts daylight hours from 06:00 AM sunrise as hour one.", None),
    ("tanzania", "Tanzania", "TZ", "Africa", "Africa/Dar_es_Salaam", -6.7924, 39.2083, "+255", "TZS (Shilling)", "DAR", "Dodoma", "67.4M", "Mon-Fri (08:00-17:00)", "No DST (EAT UTC+03:00 year-round)", False, ["TZ", "Zanzibar", "EAT"], "Tanzania including Dar es Salaam and Zanzibar maintains East Africa Time (UTC+03:00) year-round.", None),
    ("uganda", "Uganda", "UG", "Africa", "Africa/Kampala", 0.3476, 32.5825, "+256", "UGX (Shilling)", "EBB", "Kampala", "48.6M", "Mon-Fri (08:30-17:00)", "No DST (EAT UTC+03:00 year-round)", False, ["UG", "EAT"], "Straddling the equator across Lake Victoria, Uganda follows East Africa Time (UTC+03:00) all year.", None),
    ("mozambique", "Mozambique", "MZ", "Africa", "Africa/Maputo", -25.9692, 32.5732, "+258", "MZN (Metical)", "MPM", "Maputo", "33.9M", "Mon-Fri (08:00-16:30)", "No DST (CAT UTC+02:00 year-round)", False, ["MZ", "CAT"], "Mozambique keeps Central Africa Time (UTC+02:00) along its entire Indian Ocean coastline.", None),
    ("algeria", "Algeria", "DZ", "Africa", "Africa/Algiers", 36.7538, 3.0588, "+213", "DZD (Dinar)", "ALG", "Algiers", "45.6M", "Sun-Thu (08:30-16:30)", "No DST (CET UTC+01:00 year-round)", False, ["DZ", "CET"], "Algeria observes Central European Time (UTC+01:00) all year without summer clock advances.", None),
    ("tunisia", "Tunisia", "TN", "Africa", "Africa/Tunis", 36.8065, 10.1815, "+216", "TND (Dinar)", "TUN", "Tunis", "12.5M", "Mon-Fri (08:30-17:00)", "No DST (CET UTC+01:00 year-round)", False, ["TN", "CET"], "Tunisia remains fixed on Central European Time (UTC+01:00) throughout all twelve months.", None),
    ("senegal", "Senegal", "SN", "Africa", "Africa/Dakar", 14.7167, -17.4677, "+221", "XOF (CFA Franc)", "DSS", "Dakar", "17.8M", "Mon-Fri (08:30-17:30)", "No DST (GMT UTC+00:00 year-round)", False, ["SN", "GMT"], "Positioned at Africa's westernmost peninsula, Senegal operates on fixed Greenwich Mean Time (UTC+00:00).", None),
    ("mauritius", "Mauritius", "MU", "Africa", "Indian/Mauritius", -20.1609, 57.5012, "+230", "MUR (Rupee)", "MRU", "Port Louis", "1.3M", "Mon-Fri (09:00-17:00)", "No DST (MUT UTC+04:00 year-round)", False, ["MU", "MUT"], "Mauritius operates on Mauritius Time (UTC+04:00), keeping Port Louis in sync with Dubai and Seychelles.", None),
    ("cameroon", "Cameroon", "CM", "Africa", "Africa/Douala", 3.8480, 11.5021, "+237", "XAF (CFA Franc)", "NSI", "Yaounde", "28.6M", "Mon-Fri (08:00-17:00)", "No DST (WAT UTC+01:00 year-round)", False, ["CM", "WAT", "Douala", "Yaounde"], "Cameroon follows West Africa Time (UTC+01:00) all year across Douala and Yaounde, aligned with Nigeria and winter Central Europe.", None),

    # Oceania
    ("australia", "Australia", "AU", "Oceania", "Australia/Sydney", -35.2809, 149.1300, "+61", "AUD ($)", "SYD", "Canberra", "26.6M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (NSW/VIC/SA/TAS/ACT only)", True, ["AU", "AEST", "ACST", "AWST"], "Australia runs three standard mainland zones plus split daylight saving rules where New South Wales and Victoria advance clocks in October while Queensland and Western Australia stay fixed.", AU_ZONES),
    ("new-zealand", "New Zealand", "NZ", "Oceania", "Pacific/Auckland", -41.2865, 174.7762, "+64", "NZD ($)", "AKL", "Wellington", "5.2M", "Mon-Fri (08:30-17:00)", "Last Sun Sep to 1st Sun Apr (NZDT)", True, ["NZ", "NZST", "NZDT"], "Positioned near the International Date Line, New Zealand is among the first major nations to enter each calendar day, with the Chatham Islands sitting 45 minutes further ahead.", NZ_ZONES),
    ("fiji", "Fiji", "FJ", "Oceania", "Pacific/Fiji", -18.1248, 178.4501, "+679", "FJD ($)", "NAN", "Suva", "0.9M", "Mon-Fri (08:00-17:00)", "No DST (Suspended since 2021)", False, ["FJ", "FJT"], "Fiji sits near the 180th meridian on UTC+12:00, making Suva one of the earliest major cities to ring in each new day.", None),
    ("guam", "Guam", "GU", "Oceania", "Pacific/Guam", 13.4443, 144.7937, "+1-671", "USD ($)", "GUM", "Hagatna", "0.17M", "Mon-Fri (08:00-17:00)", "No DST (ChST UTC+10:00 year-round)", False, ["GU", "ChST"], "Lying west of the International Date Line at UTC+10:00, Guam is commonly known as where America's day begins.", None),
    ("kiribati", "Kiribati", "KI", "Oceania", "Pacific/Tarawa", 1.3291, 172.9790, "+686", "AUD ($)", "TRW", "Tarawa", "0.13M", "Mon-Fri (08:00-16:30)", "No DST (UTC+12:00 / +13:00 / +14:00)", False, ["KI", "Kiritimati", "LINT"], "Kiribati spans UTC+12:00 through UTC+14:00 across the central Pacific, making Kiritimati the first populated place on Earth to greet New Year's Day.", KI_ZONES),
    ("papua-new-guinea", "Papua New Guinea", "PG", "Oceania", "Pacific/Port_Moresby", -9.4438, 147.1803, "+675", "PGK (Kina)", "POM", "Port Moresby", "10.3M", "Mon-Fri (08:00-16:30)", "No DST (PGT UTC+10:00 year-round)", False, ["PG", "PGT"], "Most of Papua New Guinea follows UTC+10:00, while autonomous Bougainville uses UTC+11:00.", PG_ZONES),
    ("samoa", "Samoa", "WS", "Oceania", "Pacific/Apia", -13.8507, -171.7514, "+685", "WST (Tala)", "APW", "Apia", "0.22M", "Mon-Fri (08:30-17:00)", "No DST (UTC+13:00 year-round since 2021)", False, ["WS", "WST"], "Samoa jumped across the International Date Line in December 2011 to align its business week with Australia and New Zealand at UTC+13:00.", None),
]

# Regions:
# (slug, name, country, country_slug, iso, continent, iana, lat, lon, dial, currency, airport, capital, pop, workweek, dst_rule, observes_dst, aliases, fact, zones_override)
REGIONS = [
    ("california", "California", "United States", "united-states", "US", "North America", "America/Los_Angeles", 36.7783, -119.4179, "+1", "USD ($)", "LAX", "Sacramento", "39.0M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["CA", "Pacific Time", "PST", "PDT", "SoCal", "NorCal"], "California runs entirely on Pacific Time, putting Silicon Valley and Los Angeles three hours behind New York and eight hours behind UTC in winter.", None),
    ("texas", "Texas", "United States", "united-states", "US", "North America", "America/Chicago", 31.9686, -99.9018, "+1", "USD ($)", "DFW", "Austin", "30.5M", "Mon-Fri (08:30-17:30)", "2nd Sun Mar to 1st Sun Nov (CDT/MDT)", True, ["TX", "Central Time", "CST", "CDT"], "Most of Texas including Houston, Dallas, and Austin uses Central Time, while El Paso and Hudspeth County in far West Texas observe Mountain Time.", [z("America/Chicago", "Central Time (CT)", "Houston, Dallas, Austin, San Antonio"), z("America/Denver", "Mountain Time (MT)", "El Paso, Hudspeth County")]),
    ("florida", "Florida", "United States", "united-states", "US", "North America", "America/New_York", 27.6648, -81.5158, "+1", "USD ($)", "MIA", "Tallahassee", "22.6M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT/CDT)", True, ["FL", "Eastern Time", "EST", "EDT"], "Peninsular Florida from Miami to Orlando runs on Eastern Time, while the western Panhandle west of the Apalachicola River operates on Central Time.", [z("America/New_York", "Eastern Time (ET)", "Miami, Orlando, Tampa, Jacksonville"), z("America/Chicago", "Central Time (CT)", "Pensacola, Panama City")]),
    ("ohio", "Ohio", "United States", "united-states", "US", "North America", "America/New_York", 40.4173, -82.9071, "+1", "USD ($)", "CLE", "Columbus", "11.8M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["OH", "Eastern Time", "EST", "EDT"], "All eighty-eight counties in Ohio observe Eastern Time, matching New York and Washington DC throughout the year.", None),
    ("hawaii", "Hawaii", "United States", "united-states", "US", "North America", "Pacific/Honolulu", 21.3069, -157.8583, "+1", "USD ($)", "HNL", "Honolulu", "1.4M", "Mon-Fri (08:30-17:00)", "No DST (HST UTC-10:00 year-round)", False, ["HI", "HST", "Hawaii Time"], "Hawaii never observes daylight saving time, keeping Honolulu five hours behind New York in winter and six hours behind during summer.", None),
    ("virginia", "Virginia", "United States", "united-states", "US", "North America", "America/New_York", 37.4316, -78.6569, "+1", "USD ($)", "IAD", "Richmond", "8.7M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["VA", "Eastern Time", "EST", "EDT"], "Virginia operates wholly on Eastern Time, synchronizing Northern Virginia data centers and Richmond directly with federal hours in Washington DC.", None),
    ("arizona", "Arizona", "United States", "united-states", "US", "North America", "America/Phoenix", 34.0489, -111.0937, "+1", "USD ($)", "PHX", "Phoenix", "7.4M", "Mon-Fri (08:30-17:00)", "No DST (except Navajo Nation)", False, ["AZ", "MST", "Phoenix Time"], "Most of Arizona stays on Mountain Standard Time year-round to avoid late summer sunsets, while the Navajo Nation in the northeast observes Mountain Daylight Time.", [z("America/Phoenix", "Mountain Standard Time (MST, no DST)", "Phoenix, Tucson, Flagstaff, Scottsdale"), z("America/Denver", "Mountain Time (Navajo Nation, observes DST)", "Window Rock, Kayenta, Tuba City")]),
    ("washington", "Washington State", "United States", "united-states", "US", "North America", "America/Los_Angeles", 47.7511, -120.7401, "+1", "USD ($)", "SEA", "Olympia", "7.8M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["WA", "Pacific Time", "PST", "PDT"], "Washington State uses Pacific Time statewide from Seattle to Spokane, distinct from Washington DC on the East Coast.", None),
    ("wisconsin", "Wisconsin", "United States", "united-states", "US", "North America", "America/Chicago", 43.7844, -88.7879, "+1", "USD ($)", "MKE", "Madison", "5.9M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["WI", "Central Time", "CST", "CDT"], "Wisconsin follows Central Time across Milwaukee, Madison, and Green Bay year-round.", None),
    ("colorado", "Colorado", "United States", "united-states", "US", "North America", "America/Denver", 39.5501, -105.7821, "+1", "USD ($)", "DEN", "Denver", "5.9M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["CO", "Mountain Time", "MST", "MDT"], "Colorado sits at the heart of the Mountain Time Zone, anchoring UTC-07:00 standard time on the 105th meridian west just outside Denver.", None),
    ("alaska", "Alaska", "United States", "united-states", "US", "North America", "America/Anchorage", 64.2008, -149.4937, "+1", "USD ($)", "ANC", "Juneau", "0.73M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (AKDT/HDT)", True, ["AK", "AKT", "AKST", "AKDT"], "Mainland Alaska uses Alaska Time one hour behind Pacific Time, while the distant Aleutian Islands west of 169.5 degrees west keep Hawaii-Aleutian Time with DST.", [z("America/Anchorage", "Alaska Time (AKT)", "Anchorage, Fairbanks, Juneau"), z("America/Adak", "Hawaii-Aleutian Time (with DST)", "Adak, Atka")]),
    ("illinois", "Illinois", "United States", "united-states", "US", "North America", "America/Chicago", 40.6331, -89.3985, "+1", "USD ($)", "ORD", "Springfield", "12.5M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["IL", "Central Time", "CST", "CDT"], "Illinois runs entirely on Central Time, serving as the financial center of the US Midwest via Chicago.", None),
    ("oregon", "Oregon", "United States", "united-states", "US", "North America", "America/Los_Angeles", 43.8041, -120.5542, "+1", "USD ($)", "PDX", "Salem", "4.2M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT/MDT)", True, ["OR", "Pacific Time", "PST", "PDT"], "Nearly all of Oregon follows Pacific Time, except northern Malheur County along the Idaho border which operates on Mountain Time.", [z("America/Los_Angeles", "Pacific Time (PT)", "Portland, Salem, Eugene, Bend"), z("America/Boise", "Mountain Time (MT)", "Ontario, Vale (Malheur County)")]),
    ("indiana", "Indiana", "United States", "united-states", "US", "North America", "America/Indiana/Indianapolis", 40.2672, -86.1349, "+1", "USD ($)", "IND", "Indianapolis", "6.9M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT/CDT)", True, ["IN", "Eastern Time", "Central Time"], "Eighty of Indiana's ninety-two counties follow Eastern Time, while twelve counties near Chicago and Evansville run on Central Time.", [z("America/Indiana/Indianapolis", "Eastern Time (ET)", "Indianapolis, Fort Wayne, Bloomington"), z("America/Chicago", "Central Time (CT)", "Gary, Hammond, Evansville")]),
    ("new-mexico", "New Mexico", "United States", "united-states", "US", "North America", "America/Denver", 34.5199, -105.8701, "+1", "USD ($)", "ABQ", "Santa Fe", "2.1M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["NM", "Mountain Time", "MST", "MDT"], "New Mexico operates statewide on Mountain Time with seasonal spring and autumn transitions.", None),
    ("utah", "Utah", "United States", "united-states", "US", "North America", "America/Denver", 39.3210, -111.0937, "+1", "USD ($)", "SLC", "Salt Lake City", "3.4M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["UT", "Mountain Time", "MST", "MDT"], "Utah uses Mountain Time statewide, putting Salt Lake City two hours behind New York and one hour ahead of California.", None),
    ("alabama", "Alabama", "United States", "united-states", "US", "North America", "America/Chicago", 32.3182, -86.9023, "+1", "USD ($)", "BHM", "Montgomery", "5.1M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["AL", "Central Time", "CST", "CDT", "Phenix City"], "Alabama officially uses Central Time statewide from Birmingham to Mobile, though Phenix City and neighboring eastern Russell County communities informally keep Eastern Time to match Columbus, Georgia.", None),
    ("connecticut", "Connecticut", "United States", "united-states", "US", "North America", "America/New_York", 41.6032, -73.0877, "+1", "USD ($)", "BDL", "Hartford", "3.6M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["CT", "Eastern Time", "EST", "EDT"], "Connecticut runs entirely on Eastern Time, synchronizing Hartford insurance offices and Fairfield County with New York City.", None),
    ("georgia", "Georgia (US)", "United States", "united-states", "US", "North America", "America/New_York", 32.1656, -82.9001, "+1", "USD ($)", "ATL", "Atlanta", "11.0M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["GA", "Georgia State", "Eastern Time", "EST", "EDT"], "Georgia operates statewide on US Eastern Time, giving Atlanta and Savannah later evening sunsets than East Coast hubs near 75 degrees west.", None),
    ("idaho", "Idaho", "United States", "united-states", "US", "North America", "America/Boise", 44.0682, -114.7420, "+1", "USD ($)", "BOI", "Boise", "1.96M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT/PDT)", True, ["ID", "Mountain Time", "Pacific Time", "MDT", "PDT"], "Idaho splits across two US time zones along the Salmon River: southern Idaho including Boise runs on Mountain Time, while the northern Panhandle follows Pacific Time.", [z("America/Boise", "Mountain Time (MT)", "Boise, Idaho Falls, Twin Falls, Pocatello"), z("America/Los_Angeles", "Pacific Time (PT)", "Coeur d'Alene, Moscow, Lewiston")]),
    ("iowa", "Iowa", "United States", "united-states", "US", "North America", "America/Chicago", 41.8780, -93.0977, "+1", "USD ($)", "DSM", "Des Moines", "3.2M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["IA", "Central Time", "CST", "CDT"], "Iowa operates wholly on Central Time across Des Moines, Cedar Rapids, and Davenport.", None),
    ("kansas", "Kansas", "United States", "united-states", "US", "North America", "America/Chicago", 39.0119, -98.4842, "+1", "USD ($)", "ICT", "Topeka", "2.9M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT/MDT)", True, ["KS", "Central Time", "Mountain Time", "CST", "MST"], "Most of Kansas including Wichita, Topeka, and Kansas City runs on Central Time, while four western counties along the Colorado border use Mountain Time.", [z("America/Chicago", "Central Time (CT)", "Wichita, Topeka, Overland Park, Kansas City"), z("America/Denver", "Mountain Time (MT)", "Goodland, Sharon Springs, Tribune")]),
    ("kentucky", "Kentucky", "United States", "united-states", "US", "North America", "America/Kentucky/Louisville", 37.8393, -84.2700, "+1", "USD ($)", "SDF", "Frankfort", "4.5M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT/CDT)", True, ["KY", "Eastern Time", "Central Time", "Louisville"], "Kentucky divides roughly down the middle between Eastern Time in Louisville and Lexington and Central Time across Bowling Green, Owensboro, and Paducah.", [z("America/Kentucky/Louisville", "Eastern Time (ET)", "Louisville, Lexington, Frankfort, Covington"), z("America/Chicago", "Central Time (CT)", "Bowling Green, Owensboro, Paducah")]),
    ("louisiana", "Louisiana", "United States", "united-states", "US", "North America", "America/Chicago", 30.9843, -91.9623, "+1", "USD ($)", "MSY", "Baton Rouge", "4.6M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["LA", "Central Time", "CST", "CDT"], "Louisiana follows Central Time across New Orleans, Baton Rouge, and Shreveport, sitting directly along the 90th west reference meridian.", None),
    ("maryland", "Maryland", "United States", "united-states", "US", "North America", "America/New_York", 39.0458, -76.6413, "+1", "USD ($)", "BWI", "Annapolis", "6.2M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["MD", "Eastern Time", "EST", "EDT"], "Maryland operates wholly on Eastern Time, aligning Baltimore and Annapolis directly with Washington DC federal schedules.", None),
    ("massachusetts", "Massachusetts", "United States", "united-states", "US", "North America", "America/New_York", 42.4072, -71.3824, "+1", "USD ($)", "BOS", "Boston", "7.0M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["MA", "Eastern Time", "EST", "EDT"], "Massachusetts observes Eastern Time statewide, experiencing earlier sunrises than New York due to its eastern New England longitude.", None),
    ("michigan", "Michigan", "United States", "united-states", "US", "North America", "America/Detroit", 44.3148, -85.6024, "+1", "USD ($)", "DTW", "Lansing", "10.0M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT/CDT)", True, ["MI", "Eastern Time", "Central Time", "Detroit", "Upper Peninsula"], "Michigan's Lower Peninsula and most of the Upper Peninsula run on Eastern Time, while four western Upper Peninsula counties bordering Wisconsin observe Central Time.", [z("America/Detroit", "Eastern Time (ET)", "Detroit, Grand Rapids, Ann Arbor, Lansing"), z("America/Menominee", "Central Time (CT)", "Iron Mountain, Menominee, Ironwood, Escanaba")]),
    ("minnesota", "Minnesota", "United States", "united-states", "US", "North America", "America/Chicago", 46.7296, -94.6859, "+1", "USD ($)", "MSP", "Saint Paul", "5.7M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["MN", "Central Time", "CST", "CDT"], "Minnesota uses Central Time across Minneapolis, Saint Paul, and Duluth throughout the year.", None),
    ("missouri", "Missouri", "United States", "united-states", "US", "North America", "America/Chicago", 37.9643, -91.8318, "+1", "USD ($)", "STL", "Jefferson City", "6.2M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["MO", "Central Time", "CST", "CDT"], "Missouri sits squarely inside the Central Time Zone from St. Louis along the Mississippi to Kansas City in the west.", None),
    ("montana", "Montana", "United States", "united-states", "US", "North America", "America/Denver", 46.8797, -110.3626, "+1", "USD ($)", "BZN", "Helena", "1.1M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["MT", "Mountain Time", "MST", "MDT"], "Montana observes Mountain Time across Billings, Missoula, Bozeman, and Helena all year.", None),
    ("nebraska", "Nebraska", "United States", "united-states", "US", "North America", "America/Chicago", 41.4925, -99.9018, "+1", "USD ($)", "OMA", "Lincoln", "1.98M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT/MDT)", True, ["NE", "Central Time", "Mountain Time", "CST", "MST"], "Eastern and central Nebraska including Omaha and Lincoln keep Central Time, while the western Panhandle observes Mountain Time.", [z("America/Chicago", "Central Time (CT)", "Omaha, Lincoln, Grand Island, Kearney"), z("America/Denver", "Mountain Time (MT)", "Scottsbluff, Alliance, Sidney")]),
    ("nevada", "Nevada", "United States", "united-states", "US", "North America", "America/Los_Angeles", 38.8026, -116.4194, "+1", "USD ($)", "LAS", "Carson City", "3.2M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT/MDT)", True, ["NV", "Pacific Time", "PST", "PDT"], "Nearly all of Nevada including Las Vegas and Reno follows Pacific Time, with tiny border towns like West Wendover and Jackpot using Mountain Time.", [z("America/Los_Angeles", "Pacific Time (PT)", "Las Vegas, Reno, Henderson, Carson City"), z("America/Denver", "Mountain Time (MT)", "West Wendover, Jackpot")]),
    ("new-jersey", "New Jersey", "United States", "united-states", "US", "North America", "America/New_York", 40.0583, -74.4057, "+1", "USD ($)", "EWR", "Trenton", "9.3M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["NJ", "Eastern Time", "EST", "EDT"], "New Jersey operates wholly on Eastern Time, sharing metro commuter and financial schedules with New York and Philadelphia.", None),
    ("north-carolina", "North Carolina", "United States", "united-states", "US", "North America", "America/New_York", 35.7596, -79.0193, "+1", "USD ($)", "CLT", "Raleigh", "10.8M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["NC", "Eastern Time", "EST", "EDT"], "North Carolina runs entirely on US Eastern Time across Charlotte, Raleigh, Durham, and Asheville.", None),
    ("north-dakota", "North Dakota", "United States", "united-states", "US", "North America", "America/Chicago", 47.5515, -101.0020, "+1", "USD ($)", "FAR", "Bismarck", "0.78M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT/MDT)", True, ["ND", "Central Time", "Mountain Time", "CST", "MST"], "Most of North Dakota including Fargo and Bismarck follows Central Time, while southwestern counties west of the Missouri River use Mountain Time.", [z("America/Chicago", "Central Time (CT)", "Fargo, Bismarck, Grand Forks, Minot"), z("America/Denver", "Mountain Time (MT)", "Dickinson, Bowman, Beach")]),
    ("oklahoma", "Oklahoma", "United States", "united-states", "US", "North America", "America/Chicago", 35.4676, -97.5164, "+1", "USD ($)", "OKC", "Oklahoma City", "4.0M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["OK", "Central Time", "CST", "CDT"], "Oklahoma observes Central Time statewide across Oklahoma City and Tulsa, except the tiny border town of Kenton which informally uses Mountain Time.", None),
    ("pennsylvania", "Pennsylvania", "United States", "united-states", "US", "North America", "America/New_York", 41.2033, -77.1945, "+1", "USD ($)", "PHL", "Harrisburg", "13.0M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["PA", "Eastern Time", "EST", "EDT"], "Pennsylvania operates wholly on US Eastern Time, anchored on the 75th west meridian passing right through Philadelphia.", None),
    ("south-carolina", "South Carolina", "United States", "united-states", "US", "North America", "America/New_York", 33.8361, -81.1637, "+1", "USD ($)", "CHS", "Columbia", "5.4M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["SC", "Eastern Time", "EST", "EDT"], "South Carolina runs on US Eastern Time statewide across Charleston, Columbia, and Greenville.", None),
    ("tennessee", "Tennessee", "United States", "united-states", "US", "North America", "America/Chicago", 35.5175, -86.5804, "+1", "USD ($)", "BNA", "Nashville", "7.1M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT/EDT)", True, ["TN", "Central Time", "Eastern Time", "CST", "EST"], "Tennessee splits into two time zones: Middle and West Tennessee including Nashville and Memphis keep Central Time, while East Tennessee including Knoxville and Chattanooga runs on Eastern Time.", [z("America/Chicago", "Central Time (CT)", "Nashville, Memphis, Clarksville, Murfreesboro"), z("America/New_York", "Eastern Time (ET)", "Knoxville, Chattanooga, Johnson City")]),
    ("scotland", "Scotland", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 56.4907, -4.2026, "+44", "GBP (Pound)", "EDI", "Edinburgh", "5.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["Scotland UK", "GMT", "BST", "Edinburgh", "Glasgow"], "Scotland observes Greenwich Mean Time (UTC+00:00) in winter and British Summer Time (UTC+01:00) from March to October, experiencing extended northern summer twilight past 22:00.", None),
    ("queensland", "Queensland", "Australia", "australia", "AU", "Oceania", "Australia/Brisbane", -20.9176, 142.7028, "+61", "AUD ($)", "BNE", "Brisbane", "5.5M", "Mon-Fri (09:00-17:30)", "No DST (AEST UTC+10:00 year-round)", False, ["QLD", "AEST", "Brisbane Time"], "Queensland stays on Australian Eastern Standard Time (UTC+10:00) all year, making it one hour behind Sydney and Melbourne from October to April.", None),
    ("victoria", "Victoria", "Australia", "australia", "AU", "Oceania", "Australia/Melbourne", -37.4713, 144.7852, "+61", "AUD ($)", "MEL", "Melbourne", "6.8M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (AEDT)", True, ["VIC", "AEST", "AEDT"], "Victoria observes Australian Eastern Time with daylight saving from the first Sunday in October to the first Sunday in April.", None),
    ("new-south-wales", "New South Wales", "Australia", "australia", "AU", "Oceania", "Australia/Sydney", -31.2532, 146.9211, "+61", "AUD ($)", "SYD", "Sydney", "8.3M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (AEDT/ACDT)", True, ["NSW", "AEST", "AEDT"], "Most of New South Wales runs on Sydney Eastern Time, while far-western Broken Hill observes Central Time and Lord Howe Island shifts by just 30 minutes for DST.", [z("Australia/Sydney", "Australian Eastern Time (AEST/AEDT)", "Sydney, Newcastle, Wollongong"), z("Australia/Broken_Hill", "Australian Central Time (ACST/ACDT)", "Broken Hill"), z("Australia/Lord_Howe", "Lord Howe Time (LHST/LHDT)", "Lord Howe Island")]),
    ("western-australia", "Western Australia", "Australia", "australia", "AU", "Oceania", "Australia/Perth", -25.0423, 121.6407, "+61", "AUD ($)", "PER", "Perth", "2.9M", "Mon-Fri (09:00-17:00)", "No DST (AWST UTC+08:00 year-round)", False, ["WA", "AWST", "Perth Time"], "Western Australia keeps fixed UTC+08:00 year-round, sharing the exact same clock as Singapore, Beijing, and Hong Kong.", None),
    ("ontario", "Ontario", "Canada", "canada", "CA", "North America", "America/Toronto", 51.2538, -85.3232, "+1", "CAD ($)", "YYZ", "Toronto", "15.8M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT/CDT)", True, ["ON", "Eastern Time", "Central Time"], "Eastern and Southern Ontario including Toronto and Ottawa run on Eastern Time, while northwestern Ontario west of 90 degrees west uses Central Time.", [z("America/Toronto", "Eastern Time (ET)", "Toronto, Ottawa, Mississauga, Hamilton"), z("America/Winnipeg", "Central Time (CT)", "Kenora, Dryden, Fort Frances")]),
    ("quebec", "Quebec", "Canada", "canada", "CA", "North America", "America/Toronto", 52.9399, -73.5491, "+1", "CAD ($)", "YUL", "Quebec City", "8.9M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["QC", "Eastern Time", "EST", "EDT"], "Most of Quebec including Montreal and Quebec City observes Eastern Time, while far-eastern communities along the Lower North Shore stay on Atlantic Standard Time.", None),
    ("british-columbia", "British Columbia", "Canada", "canada", "CA", "North America", "America/Vancouver", 53.7267, -127.6476, "+1", "CAD ($)", "YVR", "Victoria", "5.5M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (PDT/MDT)", True, ["BC", "Pacific Time", "PST", "PDT"], "Most of British Columbia operates on Pacific Time, while southeastern regions keep Mountain Time and the Peace River district observes fixed MST.", [z("America/Vancouver", "Pacific Time (PT)", "Vancouver, Victoria, Kelowna"), z("America/Edmonton", "Mountain Time (MT)", "Cranbrook, Fernie, Golden"), z("America/Dawson_Creek", "Mountain Standard Time (no DST)", "Fort St. John, Dawson Creek")]),
    ("alberta", "Alberta", "Canada", "canada", "CA", "North America", "America/Edmonton", 53.9333, -116.5765, "+1", "CAD ($)", "YYC", "Edmonton", "4.7M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["AB", "Mountain Time", "MST", "MDT"], "Alberta operates entirely on Mountain Time across Calgary, Edmonton, and Banff.", None),
]

# Cities:
# (slug, name, country, country_slug, iso, continent, iana, lat, lon, dial, currency, airport, pop, workweek, dst_rule, observes_dst, aliases, fact)
CITIES = [
    ("london", "London", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 51.5074, -0.1278, "+44", "GBP (Pound)", "LHR", "8.9M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["LDN", "LON", "GMT", "BST", "UK"], "London anchors the Prime Meridian at Greenwich, where global UTC calculations originate before British Summer Time adds one hour each spring."),
    ("new-york", "New York", "United States", "united-states", "US", "North America", "America/New_York", 40.7128, -74.0060, "+1", "USD ($)", "JFK", "8.3M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["NYC", "NY", "Manhattan", "EST", "EDT", "EWR", "LGA"], "New York City sets the tempo for North American financial markets on Eastern Time, running five hours behind London in standard winter months."),
    ("houston", "Houston", "United States", "united-states", "US", "North America", "America/Chicago", 29.7604, -95.3698, "+1", "USD ($)", "IAH", "2.3M", "Mon-Fri (08:30-17:30)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["HOU", "TX", "CST", "CDT"], "Houston operates on Central Time all year with spring and autumn daylight transitions, putting space and energy operations one hour behind New York."),
    ("dubai", "Dubai", "United Arab Emirates", "uae", "AE", "Middle East", "Asia/Dubai", 25.2048, 55.2708, "+971", "AED (Dirham)", "DXB", "3.6M", "Mon-Fri (08:30-17:30)", "No DST (GST UTC+04:00 year-round)", False, ["DXB", "UAE", "GST"], "Dubai stays permanently on Gulf Standard Time (UTC+04:00), allowing a single workday to overlap morning Asia and afternoon Europe."),
    ("los-angeles", "Los Angeles", "United States", "united-states", "US", "North America", "America/Los_Angeles", 34.0522, -118.2437, "+1", "USD ($)", "LAX", "3.8M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["LA", "LAX", "PST", "PDT", "Hollywood"], "Los Angeles operates on Pacific Time three hours behind New York, giving West Coast media and tech studios late-afternoon overlap with Asia."),
    ("las-vegas", "Las Vegas", "United States", "united-states", "US", "North America", "America/Los_Angeles", 36.1699, -115.1398, "+1", "USD ($)", "LAS", "0.66M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["LAS", "Vegas", "NV", "PST", "PDT"], "Despite sitting far east inside the Mojave Desert, Nevada places Las Vegas on Pacific Time rather than Mountain Time."),
    ("vancouver", "Vancouver", "Canada", "canada", "CA", "North America", "America/Vancouver", 49.2827, -123.1207, "+1", "CAD ($)", "YVR", "0.68M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["YVR", "BC", "PST", "PDT"], "Vancouver shares Pacific Time with Seattle and Los Angeles, running three hours behind Toronto and eight hours behind UTC in winter."),
    ("chicago", "Chicago", "United States", "united-states", "US", "North America", "America/Chicago", 41.8781, -87.6298, "+1", "USD ($)", "ORD", "2.7M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["CHI", "ORD", "MDW", "CST", "CDT"], "Chicago anchors the Central Time Zone, sitting right along the 90 degree west meridian near the midpoint of US business hours."),
    ("paris", "Paris", "France", "france", "FR", "Europe", "Europe/Paris", 48.8566, 2.3522, "+33", "EUR (Euro)", "CDG", "2.1M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["PAR", "CDG", "ORY", "CET", "CEST"], "Paris runs on Central European Time one hour ahead of London despite sitting just over two degrees east of the Prime Meridian."),
    ("tokyo", "Tokyo", "Japan", "japan", "JP", "Asia", "Asia/Tokyo", 35.6762, 139.6503, "+81", "JPY (Yen)", "HND", "14.0M", "Mon-Fri (09:00-18:00)", "No DST (JST UTC+09:00 year-round)", False, ["TYO", "HND", "NRT", "JST"], "Tokyo runs on fixed Japan Standard Time (UTC+09:00), giving early sunrises before 04:30 AM in June without summer daylight saving."),
    ("mexico-city", "Mexico City", "Mexico", "mexico", "MX", "North America", "America/Mexico_City", 19.4326, -99.1332, "+52", "MXN ($)", "MEX", "9.2M", "Mon-Fri (09:00-18:00)", "No DST (Fixed UTC-06:00 since 2022)", False, ["CDMX", "MEX", "CST"], "Mexico City discontinued seasonal daylight saving in October 2022, remaining on permanent UTC-06:00 across every season."),
    ("zurich", "Zurich", "Switzerland", "switzerland", "CH", "Europe", "Europe/Zurich", 47.3769, 8.5417, "+41", "CHF (Swiss Franc)", "ZRH", "0.43M", "Mon-Fri (08:30-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["ZRH", "CET", "CEST"], "Zurich operates on Central European Time, matching Frankfurt, Milan, and Paris throughout both standard and summer seasons."),
    ("rome", "Rome", "Italy", "italy", "IT", "Europe", "Europe/Rome", 41.9028, 12.4964, "+39", "EUR (Euro)", "FCO", "2.8M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["ROM", "FCO", "Roma", "CET", "CEST"], "Rome sits close to the 12.5 degree east meridian, keeping Central European Time closely aligned with Mediterranean solar daylight."),
    ("istanbul", "Istanbul", "Turkey", "turkey", "TR", "Middle East", "Europe/Istanbul", 41.0082, 28.9784, "+90", "TRY (Lira)", "IST", "15.9M", "Mon-Fri (09:00-18:00)", "No DST (Fixed UTC+03:00 year-round)", False, ["IST", "SAW", "TRT"], "Straddling Europe and Asia across the Bosphorus, Istanbul remains fixed on UTC+03:00 year-round, placing it in sync with Athens in summer and one hour ahead in winter."),
    ("washington-dc", "Washington DC", "United States", "united-states", "US", "North America", "America/New_York", 38.9072, -77.0369, "+1", "USD ($)", "IAD", "0.68M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["DC", "IAD", "DCA", "BWI", "EST", "EDT"], "Washington DC operates on US Eastern Time, synchronizing federal government schedules directly with New York and Boston."),
    ("toronto", "Toronto", "Canada", "canada", "CA", "North America", "America/Toronto", 43.6532, -79.3832, "+1", "CAD ($)", "YYZ", "2.8M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["YYZ", "YTZ", "TO", "EST", "EDT"], "Toronto runs on Eastern Time alongside New York, famously adopting Standard Time globally through engineer Sir Sandford Fleming's 1879 proposal."),
    ("sydney", "Sydney", "Australia", "australia", "AU", "Oceania", "Australia/Sydney", -33.8688, 151.2093, "+61", "AUD ($)", "SYD", "5.4M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (AEDT)", True, ["SYD", "AEST", "AEDT"], "Sydney sits almost directly on the 150 degree east meridian (UTC+10:00) and shifts to UTC+11:00 during the Southern Hemisphere summer."),
    ("melbourne", "Melbourne", "Australia", "australia", "AU", "Oceania", "Australia/Melbourne", -37.8136, 144.9631, "+61", "AUD ($)", "MEL", "5.2M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (AEDT)", True, ["MEL", "AEST", "AEDT"], "Melbourne shares identical clock hours with Sydney year-round, running ten hours ahead of UTC in winter and eleven in summer."),
    ("rio-de-janeiro", "Rio de Janeiro", "Brazil", "brazil", "BR", "South America", "America/Sao_Paulo", -22.9068, -43.1729, "+55", "BRL (Real)", "GIG", "6.2M", "Mon-Fri (09:00-18:00)", "No DST (BRT UTC-03:00 year-round)", False, ["RIO", "GIG", "SDU", "BRT"], "Rio de Janeiro runs on fixed Brasilia Time (UTC-03:00), giving it a direct 43-degree longitude alignment with Atlantic daylight."),
    ("dallas", "Dallas", "United States", "united-states", "US", "North America", "America/Chicago", 32.7767, -96.7970, "+1", "USD ($)", "DFW", "1.3M", "Mon-Fri (08:30-17:30)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["DFW", "DAL", "CST", "CDT"], "Dallas runs on US Central Time, placing major aviation and corporate headquarters one hour behind New York and two ahead of Los Angeles."),
    ("brisbane", "Brisbane", "Australia", "australia", "AU", "Oceania", "Australia/Brisbane", -27.4705, 153.0260, "+61", "AUD ($)", "BNE", "2.7M", "Mon-Fri (09:00-17:30)", "No DST (AEST UTC+10:00 year-round)", False, ["BNE", "QLD", "AEST"], "Brisbane stays fixed on Australian Eastern Standard Time (UTC+10:00), sitting one hour behind Sydney during summer daylight saving."),
    ("delhi", "New Delhi", "India", "india", "IN", "Asia", "Asia/Kolkata", 28.6139, 77.2090, "+91", "INR (Rupee)", "DEL", "32.9M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["Delhi", "DEL", "NDLS", "IST"], "New Delhi runs on Indian Standard Time (UTC+05:30), putting India's capital five and a half hours ahead of Greenwich Mean Time all year."),
    ("orlando", "Orlando", "United States", "united-states", "US", "North America", "America/New_York", 28.5383, -81.3792, "+1", "USD ($)", "MCO", "0.32M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["MCO", "FL", "EST", "EDT"], "Orlando runs on US Eastern Time, matching Miami, Atlanta, and New York across every season."),
    ("moscow", "Moscow", "Russia", "russia", "RU", "Europe", "Europe/Moscow", 55.7558, 37.6173, "+7", "RUB (Ruble)", "SVO", "13.1M", "Mon-Fri (09:00-18:00)", "No DST (MSK UTC+03:00 year-round)", False, ["MOW", "SVO", "DME", "MSK"], "Moscow Time (UTC+03:00) serves as the national reference clock across Russia's railway and flight timetables."),
    ("perth", "Perth", "Australia", "australia", "AU", "Oceania", "Australia/Perth", -31.9505, 115.8605, "+61", "AUD ($)", "PER", "2.3M", "Mon-Fri (09:00-17:00)", "No DST (AWST UTC+08:00 year-round)", False, ["PER", "WA", "AWST"], "Perth sits in the same UTC+08:00 time zone as Singapore, Hong Kong, and Beijing, making it one of the most isolated yet Asia-aligned capitals."),
    ("cancun", "Cancun", "Mexico", "mexico", "MX", "North America", "America/Cancun", 21.1619, -86.8515, "+52", "MXN ($)", "CUN", "0.9M", "Mon-Fri (09:00-18:00)", "No DST (EST UTC-05:00 year-round)", False, ["CUN", "Quintana Roo", "EST"], "Cancun and Quintana Roo stay on fixed UTC-05:00 all year, keeping them one hour ahead of Mexico City and matched with Miami in winter."),
    ("honolulu", "Honolulu", "United States", "united-states", "US", "North America", "Pacific/Honolulu", 21.3069, -157.8583, "+1", "USD ($)", "HNL", "0.35M", "Mon-Fri (08:30-17:00)", "No DST (HST UTC-10:00 year-round)", False, ["HNL", "Oahu", "Hawaii", "HST"], "Honolulu sits near 158 degrees west on fixed Hawaii-Aleutian Standard Time (UTC-10:00) without seasonal clock changes."),
    ("doha", "Doha", "Qatar", "qatar", "QA", "Middle East", "Asia/Qatar", 25.2854, 51.5310, "+974", "QAR (Riyal)", "DOH", "1.2M", "Sun-Thu (08:00-16:30)", "No DST (AST UTC+03:00 year-round)", False, ["DOH", "Qatar", "AST"], "Doha maintains Arabia Standard Time (UTC+03:00) year-round, staying one hour behind Dubai and aligned with Riyadh."),
    ("bangkok", "Bangkok", "Thailand", "thailand", "TH", "Asia", "Asia/Bangkok", 13.7563, 100.5018, "+66", "THB (Baht)", "BKK", "11.1M", "Mon-Fri (08:30-17:30)", "No DST (ICT UTC+07:00 year-round)", False, ["BKK", "DMK", "ICT"], "Bangkok sits squarely on the 100.5 degree east longitude inside Indochina Time (UTC+07:00), keeping solar noon close to 12:18 PM."),
    ("liverpool", "Liverpool", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 53.4084, -2.9916, "+44", "GBP (Pound)", "LPL", "0.50M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["LPL", "UK", "GMT", "BST"], "Liverpool shares Greenwich Mean Time and British Summer Time with London while sitting three degrees west, giving slightly later evening sunsets."),
    ("montreal", "Montreal", "Canada", "canada", "CA", "North America", "America/Toronto", 45.5017, -73.5673, "+1", "CAD ($)", "YUL", "1.8M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["YUL", "MTL", "QC", "EST", "EDT"], "Montreal operates on Eastern Time, sitting right near the 75th meridian west where standard solar noon falls close to noon."),
    ("sao-paulo", "Sao Paulo", "Brazil", "brazil", "BR", "South America", "America/Sao_Paulo", -23.5505, -46.6333, "+55", "BRL (Real)", "GRU", "11.5M", "Mon-Fri (09:00-18:00)", "No DST (BRT UTC-03:00 year-round)", False, ["GRU", "CGH", "SP", "BRT"], "Sao Paulo drives South America's largest equity and banking hours on permanent Brasilia Time (UTC-03:00)."),
    ("denver", "Denver", "United States", "united-states", "US", "North America", "America/Denver", 39.7392, -104.9903, "+1", "USD ($)", "DEN", "0.71M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["DEN", "CO", "MST", "MDT"], "Sitting right on the 105th west meridian, Denver defines the exact solar reference line for Mountain Standard Time (UTC-07:00)."),
    ("miami", "Miami", "United States", "united-states", "US", "North America", "America/New_York", 25.7617, -80.1918, "+1", "USD ($)", "MIA", "0.45M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["MIA", "FL", "EST", "EDT"], "Miami operates on Eastern Time, giving South Florida seamless business-day alignment with New York, Bogota, and Lima."),
    ("mumbai", "Mumbai", "India", "india", "IN", "Asia", "Asia/Kolkata", 19.0760, 72.8777, "+91", "INR (Rupee)", "BOM", "21.3M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["BOM", "Bombay", "IST"], "Mumbai follows Indian Standard Time (UTC+05:30) and sits ten degrees west of India's reference meridian, making evening light linger past 19:15 in summer."),
    ("dublin", "Dublin", "Ireland", "ireland", "IE", "Europe", "Europe/Dublin", 53.3498, -6.2603, "+353", "EUR (Euro)", "DUB", "0.59M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (IST)", True, ["DUB", "IE", "IST", "GMT"], "Dublin keeps identical wall-clock hours to London all year while running one hour behind continental Eurozone capitals like Paris and Frankfurt."),
    ("calgary", "Calgary", "Canada", "canada", "CA", "North America", "America/Edmonton", 51.0447, -114.0719, "+1", "CAD ($)", "YYC", "1.4M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["YYC", "AB", "MST", "MDT"], "Calgary operates on Mountain Time, enjoying over sixteen hours of daylight near the June solstice at fifty-one degrees north."),
    ("berlin", "Berlin", "Germany", "germany", "DE", "Europe", "Europe/Berlin", 52.5200, 13.4050, "+49", "EUR (Euro)", "BER", "3.8M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["BER", "DE", "CET", "CEST"], "Berlin sits at 13.4 degrees east, placing Germany's capital very close to the 15-degree east meridian that defines Central European Time."),
    ("atlanta", "Atlanta", "United States", "united-states", "US", "North America", "America/New_York", 33.7490, -84.3880, "+1", "USD ($)", "ATL", "0.50M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["ATL", "GA", "EST", "EDT"], "Atlanta operates on Eastern Time while sitting at 84.4 degrees west, giving Georgia noticeably later sunsets than New York or Boston."),
    ("frankfurt", "Frankfurt", "Germany", "germany", "DE", "Europe", "Europe/Berlin", 50.1109, 8.6821, "+49", "EUR (Euro)", "FRA", "0.77M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["FRA", "CET", "CEST"], "Frankfurt anchors continental European banking and Eurosystem settlement hours on Central European Time."),
    ("seattle", "Seattle", "United States", "united-states", "US", "North America", "America/Los_Angeles", 47.6062, -122.3321, "+1", "USD ($)", "SEA", "0.75M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["SEA", "WA", "PST", "PDT"], "Seattle runs on Pacific Time at nearly forty-eight degrees north, producing bright summer evenings past 21:10 and early 16:20 winter dusk."),
    ("beijing", "Beijing", "China", "china", "CN", "Asia", "Asia/Shanghai", 39.9042, 116.4074, "+86", "CNY (Yuan)", "PEK", "21.9M", "Mon-Fri (09:00-18:00)", "No DST (CST UTC+08:00 year-round)", False, ["PEK", "PKX", "BJS", "CST"], "Beijing Time (UTC+08:00) serves as the single unified time standard across all provinces of mainland China."),
    ("ottawa", "Ottawa", "Canada", "canada", "CA", "North America", "America/Toronto", 45.4215, -75.6972, "+1", "CAD ($)", "YOW", "1.0M", "Mon-Fri (09:00-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["YOW", "ON", "EST", "EDT"], "Sitting nearly on the 75th west meridian, Ottawa aligns federal government hours directly with Eastern Time."),
    ("hyderabad", "Hyderabad", "India", "india", "IN", "Asia", "Asia/Kolkata", 17.3850, 78.4867, "+91", "INR (Rupee)", "HYD", "10.8M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["HYD", "IST"], "Located around 78.5 degrees east, Hyderabad runs on Indian Standard Time (UTC+05:30) with solar noon near 12:16 PM."),
    ("phoenix", "Phoenix", "United States", "united-states", "US", "North America", "America/Phoenix", 33.4484, -112.0740, "+1", "USD ($)", "PHX", "1.6M", "Mon-Fri (08:30-17:00)", "No DST (MST UTC-07:00 year-round)", False, ["PHX", "AZ", "MST"], "Phoenix does not observe daylight saving time, matching Denver in winter and Los Angeles during summer months."),
    ("barcelona", "Barcelona", "Spain", "spain", "ES", "Europe", "Europe/Madrid", 41.3874, 2.1686, "+34", "EUR (Euro)", "BCN", "1.6M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["BCN", "ES", "CET", "CEST"], "Barcelona operates on Central European Time along the Mediterranean coast, making sunrises earlier than in Madrid while sharing identical wall clocks."),
    ("jakarta", "Jakarta", "Indonesia", "indonesia", "ID", "Asia", "Asia/Jakarta", -6.2088, 106.8456, "+62", "IDR (Rupiah)", "CGK", "11.2M", "Mon-Fri (08:30-17:30)", "No DST (WIB UTC+07:00 year-round)", False, ["CGK", "JKT", "WIB"], "Jakarta keeps Western Indonesian Time (UTC+07:00), sitting one hour behind Bali and Singapore."),
    ("indianapolis", "Indianapolis", "United States", "united-states", "US", "North America", "America/Indiana/Indianapolis", 39.7684, -86.1581, "+1", "USD ($)", "IND", "0.88M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["IND", "IN", "EST", "EDT"], "Indianapolis adopted standard daylight saving on Eastern Time in 2006 after decades of staying fixed without seasonal clock shifts."),
    ("cairo", "Cairo", "Egypt", "egypt", "EG", "Africa", "Africa/Cairo", 30.0444, 31.2357, "+20", "EGP (Pound)", "CAI", "22.2M", "Sun-Thu (09:00-17:00)", "Last Fri Apr to Last Thu Oct (EEST)", True, ["CAI", "EG", "EET", "EEST"], "Cairo runs on Eastern European Time (UTC+02:00) and moves forward to UTC+03:00 during Egypt's summer daylight saving window."),
    ("boston", "Boston", "United States", "united-states", "US", "North America", "America/New_York", 42.3601, -71.0589, "+1", "USD ($)", "BOS", "0.65M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["BOS", "MA", "EST", "EDT"], "Situated east of the 75th west meridian, Boston experiences some of the earliest sunrises and sunsets in the US Eastern Time Zone."),
    ("san-francisco", "San Francisco", "United States", "united-states", "US", "North America", "America/Los_Angeles", 37.7749, -122.4194, "+1", "USD ($)", "SFO", "0.81M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["SF", "SFO", "Bay Area", "PST", "PDT"], "San Francisco sits close to the 120th west meridian on Pacific Time, keeping solar noon near 12:10 PM in winter."),
    ("austin", "Austin", "United States", "united-states", "US", "North America", "America/Chicago", 30.2672, -97.7431, "+1", "USD ($)", "AUS", "0.97M", "Mon-Fri (08:30-17:30)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["AUS", "TX", "CST", "CDT"], "Austin operates on US Central Time, giving Texas tech teams clean morning and afternoon overlap with both coasts."),
    ("lagos", "Lagos", "Nigeria", "nigeria", "NG", "Africa", "Africa/Lagos", 6.5244, 3.3792, "+234", "NGN (Naira)", "LOS", "15.9M", "Mon-Fri (08:00-17:00)", "No DST (WAT UTC+01:00 year-round)", False, ["LOS", "NG", "WAT"], "Lagos follows West Africa Time (UTC+01:00) all year, putting Nigeria's commercial capital in step with London during British summer."),
    ("auckland", "Auckland", "New Zealand", "new-zealand", "NZ", "Oceania", "Pacific/Auckland", -36.8485, 174.7633, "+64", "NZD ($)", "AKL", "1.7M", "Mon-Fri (08:30-17:00)", "Last Sun Sep to 1st Sun Apr (NZDT)", True, ["AKL", "NZ", "NZST", "NZDT"], "Auckland is one of the first major global financial cities to begin each business day at UTC+12:00 (or UTC+13:00 in summer)."),
    ("abu-dhabi", "Abu Dhabi", "United Arab Emirates", "uae", "AE", "Middle East", "Asia/Dubai", 24.4539, 54.3773, "+971", "AED (Dirham)", "AUH", "1.5M", "Mon-Fri (08:30-17:30)", "No DST (GST UTC+04:00 year-round)", False, ["AUH", "UAE", "GST"], "Abu Dhabi operates on fixed Gulf Standard Time (UTC+04:00) alongside Dubai and Oman."),
    ("wellington", "Wellington", "New Zealand", "new-zealand", "NZ", "Oceania", "Pacific/Auckland", -41.2865, 174.7762, "+64", "NZD ($)", "WLG", "0.22M", "Mon-Fri (08:30-17:00)", "Last Sun Sep to 1st Sun Apr (NZDT)", True, ["WLG", "NZ", "NZST", "NZDT"], "As the world's southernmost national capital, Wellington experiences wide seasonal swings in daylight on New Zealand Time."),
    ("johannesburg", "Johannesburg", "South Africa", "south-africa", "ZA", "Africa", "Africa/Johannesburg", -26.2041, 28.0473, "+27", "ZAR (Rand)", "JNB", "6.2M", "Mon-Fri (08:30-17:00)", "No DST (SAST UTC+02:00 year-round)", False, ["JNB", "Joburg", "ZA", "SAST"], "Johannesburg anchors Southern African finance on fixed UTC+02:00, overlapping the full European business day."),
    ("bali", "Bali (Denpasar)", "Indonesia", "indonesia", "ID", "Asia", "Asia/Makassar", -8.6705, 115.2126, "+62", "IDR (Rupiah)", "DPS", "0.73M", "Mon-Fri (09:00-17:30)", "No DST (WITA UTC+08:00 year-round)", False, ["Denpasar", "DPS", "WITA", "Indonesia"], "Bali follows Central Indonesian Time (WITA, UTC+08:00), running one hour ahead of Jakarta and matching Singapore and Perth."),
    ("jerusalem", "Jerusalem", "Israel", "israel", "IL", "Middle East", "Asia/Jerusalem", 31.7683, 35.2137, "+972", "ILS (Shekel)", "TLV", "0.98M", "Sun-Thu (09:00-18:00)", "Fri before last Sun Mar to last Sun Oct (IDT)", True, ["JRS", "IL", "IST", "IDT"], "Jerusalem runs on Israel Standard Time (UTC+02:00) in winter and shifts to UTC+03:00 during summer daylight saving."),
    ("winnipeg", "Winnipeg", "Canada", "canada", "CA", "North America", "America/Winnipeg", 49.8951, -97.1384, "+1", "CAD ($)", "YWG", "0.75M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["YWG", "MB", "CST", "CDT"], "Winnipeg operates on Central Time one hour behind Toronto, keeping Manitoba aligned with Chicago and Dallas."),
    ("vienna", "Vienna", "Austria", "austria", "AT", "Europe", "Europe/Vienna", 48.2082, 16.3738, "+43", "EUR (Euro)", "VIE", "2.0M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["VIE", "AT", "CET", "CEST"], "Vienna uses Central European Time, placing solar noon close to 11:55 AM standard time along the Danube."),
    ("milan", "Milan", "Italy", "italy", "IT", "Europe", "Europe/Rome", 45.4642, 9.1900, "+39", "EUR (Euro)", "MXP", "1.4M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["MIL", "MXP", "LIN", "CET", "CEST"], "Milan follows Central European Time alongside Rome, Zurich, and Frankfurt."),
    ("shanghai", "Shanghai", "China", "china", "CN", "Asia", "Asia/Shanghai", 31.2304, 121.4737, "+86", "CNY (Yuan)", "PVG", "29.2M", "Mon-Fri (09:00-18:00)", "No DST (CST UTC+08:00 year-round)", False, ["SHA", "PVG", "CST"], "Sitting near 121.5 degrees east, Shanghai has nearly ideal geographic alignment with China's UTC+08:00 reference meridian."),
    ("nairobi", "Nairobi", "Kenya", "kenya", "KE", "Africa", "Africa/Nairobi", -1.2921, 36.8219, "+254", "KES (Shilling)", "NBO", "5.3M", "Mon-Fri (08:30-17:00)", "No DST (EAT UTC+03:00 year-round)", False, ["NBO", "KE", "EAT"], "Sitting just south of the equator, Nairobi enjoys roughly twelve hours of daylight every day on fixed East Africa Time (UTC+03:00)."),
    ("osaka", "Osaka", "Japan", "japan", "JP", "Asia", "Asia/Tokyo", 34.6937, 135.5023, "+81", "JPY (Yen)", "KIX", "2.8M", "Mon-Fri (09:00-18:00)", "No DST (JST UTC+09:00 year-round)", False, ["OSA", "KIX", "ITM", "JST"], "Osaka sits right next to the 135 degree east meridian in Akashi, where Japan Standard Time (UTC+09:00) is astronomically calibrated."),
    ("bengaluru", "Bengaluru", "India", "india", "IN", "Asia", "Asia/Kolkata", 12.9716, 77.5946, "+91", "INR (Rupee)", "BLR", "13.6M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["Bangalore", "BLR", "IST"], "Bengaluru runs on Indian Standard Time (UTC+05:30), coordinating software teams across European mornings and US late evenings."),
    ("manchester", "Manchester", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 53.4808, -2.2426, "+44", "GBP (Pound)", "MAN", "0.56M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["MAN", "UK", "GMT", "BST"], "Manchester operates on Greenwich Mean Time in winter and British Summer Time from late March to late October."),
    ("athens", "Athens", "Greece", "greece", "GR", "Europe", "Europe/Athens", 37.9838, 23.7275, "+30", "EUR (Euro)", "ATH", "3.2M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["ATH", "GR", "EET", "EEST"], "Athens observes Eastern European Time, putting Greece two hours ahead of London throughout the year."),
    ("xiamen", "Xiamen", "China", "china", "CN", "Asia", "Asia/Shanghai", 24.4798, 118.0894, "+86", "CNY (Yuan)", "XMN", "5.3M", "Mon-Fri (09:00-18:00)", "No DST (CST UTC+08:00 year-round)", False, ["XMN", "CN", "CST"], "Xiamen sits near 118 degrees east along the Taiwan Strait on fixed China Standard Time (UTC+08:00)."),
    ("birmingham", "Birmingham", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 52.4862, -1.8904, "+44", "GBP (Pound)", "BHX", "1.1M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["BHX", "UK", "GMT", "BST"], "Birmingham sits in the English Midlands on GMT in winter and British Summer Time in summer."),
    ("pune", "Pune", "India", "india", "IN", "Asia", "Asia/Kolkata", 18.5204, 73.8567, "+91", "INR (Rupee)", "PNQ", "7.1M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["PNQ", "IN", "IST"], "Pune operates on Indian Standard Time (UTC+05:30), sitting roughly thirty-four minutes west of the Mirzapur solar meridian."),
    ("riyadh", "Riyadh", "Saudi Arabia", "saudi-arabia", "SA", "Middle East", "Asia/Riyadh", 24.7136, 46.6753, "+966", "SAR (Riyal)", "RUH", "7.7M", "Sun-Thu (08:30-17:00)", "No DST (AST UTC+03:00 year-round)", False, ["RUH", "KSA", "AST"], "Riyadh keeps Arabia Standard Time (UTC+03:00) all year with a Sunday to Thursday business week."),
    ("madrid", "Madrid", "Spain", "spain", "ES", "Europe", "Europe/Madrid", 40.4168, -3.7038, "+34", "EUR (Euro)", "MAD", "3.3M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["MAD", "ES", "CET", "CEST"], "Positioned west of London yet on Central European Time, Madrid sees solar noon around 13:15 in winter and 14:15 in summer."),
    ("hanoi", "Hanoi", "Vietnam", "vietnam", "VN", "Asia", "Asia/Bangkok", 21.0285, 105.8542, "+84", "VND (Dong)", "HAN", "5.3M", "Mon-Fri (08:30-17:30)", "No DST (ICT UTC+07:00 year-round)", False, ["HAN", "VN", "ICT"], "Hanoi follows Indochina Time (UTC+07:00) all year, matching Bangkok and Jakarta."),
    ("nashville", "Nashville", "United States", "united-states", "US", "North America", "America/Chicago", 36.1627, -86.7816, "+1", "USD ($)", "BNA", "0.69M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["BNA", "TN", "CST", "CDT"], "Sitting near the eastern edge of the Central Time Zone, Nashville experiences notably early sunrises and sunsets compared with West Tennessee."),
    ("karachi", "Karachi", "Pakistan", "pakistan", "PK", "Asia", "Asia/Karachi", 24.8607, 67.0011, "+92", "PKR (Rupee)", "KHI", "17.2M", "Mon-Fri (09:00-17:30)", "No DST (PKT UTC+05:00 year-round)", False, ["KHI", "PK", "PKT"], "Karachi runs on fixed Pakistan Standard Time (UTC+05:00), five hours ahead of Greenwich Mean Time."),
    ("helsinki", "Helsinki", "Finland", "finland", "FI", "Europe", "Europe/Helsinki", 60.1699, 24.9384, "+358", "EUR (Euro)", "HEL", "0.66M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["HEL", "FI", "EET", "EEST"], "At sixty degrees north latitude, Helsinki sees nearly nineteen hours of summer light on Eastern European Summer Time."),
    ("amsterdam", "Amsterdam", "Netherlands", "netherlands", "NL", "Europe", "Europe/Amsterdam", 52.3676, 4.9041, "+31", "EUR (Euro)", "AMS", "0.92M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["AMS", "NL", "CET", "CEST"], "Amsterdam runs on Central European Time, matching Brussels, Berlin, and Paris while sitting one hour ahead of London."),
    ("seoul", "Seoul", "South Korea", "south-korea", "KR", "Asia", "Asia/Seoul", 37.5665, 126.9780, "+82", "KRW (Won)", "ICN", "9.6M", "Mon-Fri (09:00-18:00)", "No DST (KST UTC+09:00 year-round)", False, ["SEL", "ICN", "GMP", "KST"], "Seoul follows Korea Standard Time (UTC+09:00) all year, keeping South Korea's financial market synchronized with Tokyo."),
    ("manila", "Manila", "Philippines", "philippines", "PH", "Asia", "Asia/Manila", 14.5995, 120.9842, "+63", "PHP (Peso)", "MNL", "14.7M", "Mon-Fri (08:30-17:30)", "No DST (PHT UTC+08:00 year-round)", False, ["MNL", "PH", "PHT", "PST"], "Manila sits right on 121 degrees east inside Philippine Standard Time (UTC+08:00), keeping solar noon close to 12:00."),
    ("lahore", "Lahore", "Pakistan", "pakistan", "PK", "Asia", "Asia/Karachi", 31.5204, 74.3587, "+92", "PKR (Rupee)", "LHE", "14.0M", "Mon-Fri (09:00-17:30)", "No DST (PKT UTC+05:00 year-round)", False, ["LHE", "PK", "PKT"], "Sitting near 74.3 degrees east on Pakistan Standard Time (UTC+05:00), Lahore sees sunrise nearly thirty minutes earlier than Karachi."),
    ("detroit", "Detroit", "United States", "united-states", "US", "North America", "America/Detroit", 42.3314, -83.0458, "+1", "USD ($)", "DTW", "0.62M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["DTW", "MI", "EST", "EDT"], "Detroit operates on Eastern Time along the western boundary of the zone, sharing exact clock hours with Windsor across the river in Canada."),
    ("adelaide", "Adelaide", "Australia", "australia", "AU", "Oceania", "Australia/Adelaide", -34.9285, 138.6007, "+61", "AUD ($)", "ADL", "1.4M", "Mon-Fri (09:00-17:30)", "1st Sun Oct to 1st Sun Apr (ACDT)", True, ["ADL", "SA", "ACST", "ACDT"], "Adelaide runs on Australian Central Time (UTC+09:30 / UTC+10:30), sitting exactly thirty minutes behind Sydney and Melbourne."),
    ("tampa", "Tampa", "United States", "united-states", "US", "North America", "America/New_York", 27.9506, -82.4572, "+1", "USD ($)", "TPA", "0.40M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["TPA", "FL", "EST", "EDT"], "Tampa runs on Eastern Time along Florida's Gulf Coast, matching Miami and New York year-round."),
    ("maputo", "Maputo", "Mozambique", "mozambique", "MZ", "Africa", "Africa/Maputo", -25.9692, 32.5732, "+258", "MZN (Metical)", "MPM", "1.2M", "Mon-Fri (08:00-16:30)", "No DST (CAT UTC+02:00 year-round)", False, ["MPM", "MZ", "CAT"], "Maputo keeps Central Africa Time (UTC+02:00) all year, aligning directly with Johannesburg."),
    ("jeddah", "Jeddah", "Saudi Arabia", "saudi-arabia", "SA", "Middle East", "Asia/Riyadh", 21.4858, 39.1925, "+966", "SAR (Riyal)", "JED", "4.8M", "Sun-Thu (08:30-17:00)", "No DST (AST UTC+03:00 year-round)", False, ["JED", "KSA", "AST"], "Sitting along the Red Sea coast on Arabia Standard Time (UTC+03:00), Jeddah experiences sunset roughly thirty minutes later than Riyadh."),
    ("kolkata", "Kolkata", "India", "india", "IN", "Asia", "Asia/Kolkata", 22.5726, 88.3639, "+91", "INR (Rupee)", "CCU", "15.3M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["CCU", "Calcutta", "IST"], "Kolkata gives its name to India's official IANA zone (Asia/Kolkata) and experiences earlier sunrises than western India at 88.4 degrees east."),
    ("portland", "Portland", "United States", "united-states", "US", "North America", "America/Los_Angeles", 45.5152, -122.6784, "+1", "USD ($)", "PDX", "0.63M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["PDX", "OR", "PST", "PDT"], "Portland operates on Pacific Time alongside Seattle and San Francisco across Oregon's Willamette Valley."),
    ("bucharest", "Bucharest", "Romania", "romania", "RO", "Europe", "Europe/Bucharest", 44.4268, 26.1025, "+40", "RON (Leu)", "OTP", "1.7M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["OTP", "BUH", "RO", "EET", "EEST"], "Bucharest observes Eastern European Time, keeping Romania two hours ahead of London and one hour ahead of Berlin."),
    ("accra", "Accra", "Ghana", "ghana", "GH", "Africa", "Africa/Accra", 5.6037, -0.1870, "+233", "GHS (Cedi)", "ACC", "2.7M", "Mon-Fri (08:30-17:00)", "No DST (GMT UTC+00:00 year-round)", False, ["ACC", "GH", "GMT"], "Sitting directly on the Prime Meridian, Accra stays on true UTC+00:00 all year without summer clock adjustments."),
    ("zagreb", "Zagreb", "Croatia", "croatia", "HR", "Europe", "Europe/Zagreb", 45.8150, 15.9819, "+385", "EUR (Euro)", "ZAG", "0.77M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["ZAG", "HR", "CET", "CEST"], "Zagreb follows Central European Time, sitting near 16 degrees east where civil time matches solar daylight closely."),
    ("munich", "Munich", "Germany", "germany", "DE", "Europe", "Europe/Berlin", 48.1351, 11.5820, "+49", "EUR (Euro)", "MUC", "1.5M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["MUC", "DE", "CET", "CEST"], "Munich operates on Central European Time alongside Berlin and Zurich throughout the year."),
    ("newcastle", "Newcastle", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 54.9783, -1.6178, "+44", "GBP (Pound)", "NCL", "0.30M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["NCL", "UK", "GMT", "BST"], "Newcastle upon Tyne keeps Greenwich Mean Time in winter and British Summer Time in summer, with long northern evenings in June."),
    ("lisbon", "Lisbon", "Portugal", "portugal", "PT", "Europe", "Europe/Lisbon", 38.7223, -9.1393, "+351", "EUR (Euro)", "LIS", "0.55M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (WEST)", True, ["LIS", "PT", "WET", "WEST"], "Lisbon uses Western European Time, matching London and Dublin year-round while remaining one hour behind Madrid."),
    ("yerevan", "Yerevan", "Armenia", "armenia", "AM", "Asia", "Asia/Yerevan", 40.1792, 44.4991, "+374", "AMD (Dram)", "EVN", "1.1M", "Mon-Fri (09:00-18:00)", "No DST (AMT UTC+04:00 year-round)", False, ["EVN", "AM", "AMT"], "Yerevan remains fixed on UTC+04:00 all year, matching Dubai and Tbilisi."),
    ("kuala-lumpur", "Kuala Lumpur", "Malaysia", "malaysia", "MY", "Asia", "Asia/Kuala_Lumpur", 3.1390, 101.6869, "+60", "MYR (Ringgit)", "KUL", "8.6M", "Mon-Fri (09:00-18:00)", "No DST (MYT UTC+08:00 year-round)", False, ["KL", "KUL", "MY", "MYT"], "Sitting near 101.7 degrees east on UTC+08:00, Kuala Lumpur experiences solar noon near 13:15 PM and bright evenings past 19:20."),
    ("tel-aviv", "Tel Aviv", "Israel", "israel", "IL", "Middle East", "Asia/Jerusalem", 32.0853, 34.7818, "+972", "ILS (Shekel)", "TLV", "0.47M", "Sun-Thu (09:00-18:00)", "Fri before last Sun Mar to last Sun Oct (IDT)", True, ["TLV", "IL", "IST", "IDT"], "Tel Aviv operates on Israel Time with a Sunday through Thursday workweek aligned around global tech and finance hubs."),
    ("warsaw", "Warsaw", "Poland", "poland", "PL", "Europe", "Europe/Warsaw", 52.2297, 21.0122, "+48", "PLN (Zloty)", "WAW", "1.9M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["WAW", "PL", "CET", "CEST"], "Warsaw runs on Central European Time along the eastern edge of the zone, creating earlier sunrises than Berlin or Paris."),
    ("sacramento", "Sacramento", "United States", "united-states", "US", "North America", "America/Los_Angeles", 38.5816, -121.4944, "+1", "USD ($)", "SMF", "0.53M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["SMF", "CA", "PST", "PDT"], "As California's capital, Sacramento follows Pacific Time alongside San Francisco and Los Angeles."),
    ("philadelphia", "Philadelphia", "United States", "united-states", "US", "North America", "America/New_York", 39.9526, -75.1652, "+1", "USD ($)", "PHL", "1.6M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (EDT)", True, ["PHL", "PA", "EST", "EDT"], "Located right on the 75th west meridian, Philadelphia sits virtually at the astronomical center of US Eastern Standard Time."),
    ("chennai", "Chennai", "India", "india", "IN", "Asia", "Asia/Kolkata", 13.0827, 80.2707, "+91", "INR (Rupee)", "MAA", "11.9M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["MAA", "Madras", "IST"], "Near 80.3 degrees east, Chennai sits very close to India's 82.5-degree IST reference longitude, giving balanced sunrise and sunset times."),
    ("islamabad", "Islamabad", "Pakistan", "pakistan", "PK", "Asia", "Asia/Karachi", 33.6844, 73.0479, "+92", "PKR (Rupee)", "ISB", "1.2M", "Mon-Fri (09:00-17:30)", "No DST (PKT UTC+05:00 year-round)", False, ["ISB", "PK", "PKT"], "Islamabad operates on Pakistan Standard Time (UTC+05:00), sitting thirty minutes behind New Delhi."),
    ("san-diego", "San Diego", "United States", "united-states", "US", "North America", "America/Los_Angeles", 32.7157, -117.1611, "+1", "USD ($)", "SAN", "1.4M", "Mon-Fri (09:00-17:30)", "2nd Sun Mar to 1st Sun Nov (PDT)", True, ["SAN", "CA", "PST", "PDT"], "San Diego runs on Pacific Time and mirrors Tijuana directly across the border, which also observes US daylight saving dates."),
    ("kyiv", "Kyiv", "Ukraine", "ukraine", "UA", "Europe", "Europe/Kyiv", 50.4501, 30.5234, "+380", "UAH (Hryvnia)", "KBP", "3.0M", "Mon-Fri (09:00-18:00)", "Last Sun Mar to Last Sun Oct (EEST)", True, ["KBP", "IEV", "UA", "EET", "EEST"], "Kyiv lies right on the 30 degree east meridian that serves as the exact solar baseline for Eastern European Time (UTC+02:00)."),
    ("ho-chi-minh-city", "Ho Chi Minh City", "Vietnam", "vietnam", "VN", "Asia", "Asia/Ho_Chi_Minh", 10.8231, 106.6297, "+84", "VND (Dong)", "SGN", "9.3M", "Mon-Fri (08:30-17:30)", "No DST (ICT UTC+07:00 year-round)", False, ["SGN", "Saigon", "HCMC", "ICT"], "Ho Chi Minh City operates on fixed Indochina Time (UTC+07:00), matching Hanoi and Bangkok across all seasons."),
    ("dhaka", "Dhaka", "Bangladesh", "bangladesh", "BD", "Asia", "Asia/Dhaka", 23.8103, 90.4125, "+880", "BDT (Taka)", "DAC", "23.2M", "Sun-Thu (09:00-17:00)", "No DST (BST UTC+06:00 year-round)", False, ["DAC", "BD", "BDT"], "Sitting on the 90th east meridian, Dhaka aligns almost perfectly with Bangladesh Standard Time (UTC+06:00)."),
    ("edinburgh", "Edinburgh", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 55.9533, -3.1883, "+44", "GBP (Pound)", "EDI", "0.53M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["EDI", "Scotland", "UK", "GMT", "BST"], "Edinburgh shares GMT and British Summer Time with London, enjoying over seventeen hours of daylight near the summer solstice."),
    ("glasgow", "Glasgow", "United Kingdom", "united-kingdom", "GB", "Europe", "Europe/London", 55.8642, -4.2518, "+44", "GBP (Pound)", "GLA", "0.63M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (BST)", True, ["GLA", "Scotland", "UK", "GMT", "BST"], "Glasgow runs on UK time (GMT/BST), with western Scottish twilight extending past 22:00 in late June."),
    ("oslo", "Oslo", "Norway", "norway", "NO", "Europe", "Europe/Oslo", 59.9139, 10.7522, "+47", "NOK (Krone)", "OSL", "0.71M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["OSL", "NO", "CET", "CEST"], "Oslo uses Central European Time at sixty degrees north, shifting from six hours of winter daylight to nearly nineteen in June."),
    ("prague", "Prague", "Czechia", "czechia", "CZ", "Europe", "Europe/Prague", 50.0755, 14.4378, "+420", "CZK (Koruna)", "PRG", "1.4M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["PRG", "CZ", "CET", "CEST"], "Prague houses the famous 1410 Astronomical Clock and sits almost directly on the 15-degree CET meridian."),
    ("lima", "Lima", "Peru", "peru", "PE", "South America", "America/Lima", -12.0464, -77.0428, "+51", "PEN (Sol)", "LIM", "11.2M", "Mon-Fri (09:00-18:00)", "No DST (PET UTC-05:00 year-round)", False, ["LIM", "PE", "PET"], "Lima keeps fixed Peru Time (UTC-05:00) all year, matching New York during North American winter months."),
    ("geneva", "Geneva", "Switzerland", "switzerland", "CH", "Europe", "Europe/Zurich", 46.2044, 6.1432, "+41", "CHF (Swiss Franc)", "GVA", "0.21M", "Mon-Fri (08:30-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["GVA", "CH", "CET", "CEST"], "Geneva runs on Central European Time, anchoring United Nations and international diplomatic clocks across Europe."),
    ("jaipur", "Jaipur", "India", "india", "IN", "Asia", "Asia/Kolkata", 26.9124, 75.7873, "+91", "INR (Rupee)", "JAI", "4.2M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["JAI", "IN", "IST"], "Jaipur operates on Indian Standard Time (UTC+05:30) and is home to the Jantar Mantar monumental stone sundial observatory."),
    ("kathmandu", "Kathmandu", "Nepal", "nepal", "NP", "Asia", "Asia/Kathmandu", 27.7172, 85.3240, "+977", "NPR (Rupee)", "KTM", "1.5M", "Sun-Fri (09:30-17:00)", "No DST (NPT UTC+05:45 year-round)", False, ["KTM", "NP", "NPT"], "Kathmandu runs on Nepal Time (UTC+05:45), sitting exactly fifteen minutes ahead of India and forty-five minutes ahead of Pakistan."),
    ("cape-town", "Cape Town", "South Africa", "south-africa", "ZA", "Africa", "Africa/Johannesburg", -33.9249, 18.4241, "+27", "ZAR (Rand)", "CPT", "4.9M", "Mon-Fri (08:30-17:00)", "No DST (SAST UTC+02:00 year-round)", False, ["CPT", "ZA", "SAST"], "Although Cape Town lies closer to 18.4 degrees east, it shares South Africa Standard Time (UTC+02:00) with Johannesburg."),
    ("buenos-aires", "Buenos Aires", "Argentina", "argentina", "AR", "South America", "America/Argentina/Buenos_Aires", -34.6037, -58.3816, "+54", "ARS (Peso)", "EZE", "15.5M", "Mon-Fri (09:00-18:00)", "No DST (ART UTC-03:00 year-round)", False, ["BUE", "EZE", "AEP", "ART"], "Buenos Aires maintains fixed Argentina Time (UTC-03:00) year-round without summer clock changes."),
    ("budapest", "Budapest", "Hungary", "hungary", "HU", "Europe", "Europe/Budapest", 47.4979, 19.0402, "+36", "HUF (Forint)", "BUD", "1.7M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["BUD", "HU", "CET", "CEST"], "Budapest follows Central European Time along the Danube, matching Vienna, Prague, and Berlin."),
    ("salt-lake-city", "Salt Lake City", "United States", "united-states", "US", "North America", "America/Denver", 40.7608, -111.8910, "+1", "USD ($)", "SLC", "0.21M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (MDT)", True, ["SLC", "UT", "MST", "MDT"], "Salt Lake City runs on Mountain Time, sitting near the western edge of the zone with noticeably later summer twilight than Denver."),
    ("anchorage", "Anchorage", "United States", "united-states", "US", "North America", "America/Anchorage", 61.2181, -149.9003, "+1", "USD ($)", "ANC", "0.29M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (AKDT)", True, ["ANC", "AK", "AKST", "AKDT"], "Anchorage keeps Alaska Time one hour behind Seattle and Los Angeles, stretching summer daylight beyond nineteen hours at sixty-one degrees north."),
    ("santiago", "Santiago", "Chile", "chile", "CL", "South America", "America/Santiago", -33.4489, -70.6693, "+56", "CLP (Peso)", "SCL", "6.9M", "Mon-Fri (09:00-18:00)", "1st Sun Sep to 1st Sun Apr (CLST)", True, ["SCL", "CL", "CLT", "CLST"], "Santiago shifts ahead to UTC-03:00 during the Southern Hemisphere summer from September through early April."),
    ("bogota", "Bogota", "Colombia", "colombia", "CO", "South America", "America/Bogota", 4.7110, -74.0721, "+57", "COP (Peso)", "BOG", "11.5M", "Mon-Fri (08:00-17:30)", "No DST (COT UTC-05:00 year-round)", False, ["BOG", "CO", "COT"], "Sitting near 74 degrees west just north of the equator, Bogota stays on fixed UTC-05:00 with minimal day-length shift year-round."),
    ("new-orleans", "New Orleans", "United States", "united-states", "US", "North America", "America/Chicago", 29.9511, -90.0715, "+1", "USD ($)", "MSY", "0.37M", "Mon-Fri (08:30-17:00)", "2nd Sun Mar to 1st Sun Nov (CDT)", True, ["MSY", "NOLA", "LA", "CST", "CDT"], "Located almost directly on the 90th west meridian, New Orleans sits squarely on the astronomical center of US Central Standard Time."),
    ("brussels", "Brussels", "Belgium", "belgium", "BE", "Europe", "Europe/Brussels", 50.8503, 4.3517, "+32", "EUR (Euro)", "BRU", "1.2M", "Mon-Fri (09:00-17:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["BRU", "BE", "CET", "CEST"], "Brussels synchronizes European Union institutions on Central European Time year-round."),
    ("ahmedabad", "Ahmedabad", "India", "india", "IN", "Asia", "Asia/Kolkata", 23.0225, 72.5714, "+91", "INR (Rupee)", "AMD", "8.6M", "Mon-Fri (09:30-18:30)", "No DST (IST UTC+05:30 year-round)", False, ["AMD", "IN", "IST"], "Positioned in western India at 72.6 degrees east, Ahmedabad uses Indian Standard Time (UTC+05:30) and enjoys later sunsets than eastern hubs."),
    ("copenhagen", "Copenhagen", "Denmark", "denmark", "DK", "Europe", "Europe/Copenhagen", 55.6761, 12.5683, "+45", "DKK (Krone)", "CPH", "0.66M", "Mon-Fri (08:30-16:30)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["CPH", "DK", "CET", "CEST"], "Copenhagen operates on Central European Time, sitting near 12.6 degrees east where local solar noon aligns closely with standard noon."),
    ("stockholm", "Stockholm", "Sweden", "sweden", "SE", "Europe", "Europe/Stockholm", 59.3293, 18.0686, "+46", "SEK (Krona)", "ARN", "0.98M", "Mon-Fri (08:30-17:00)", "Last Sun Mar to Last Sun Oct (CEST)", True, ["STO", "ARN", "SE", "CET", "CEST"], "Stockholm uses Central European Time at fifty-nine degrees north, producing over eighteen hours of summer sun and brief six-hour winter days."),
    ("reykjavik", "Reykjavik", "Iceland", "iceland", "IS", "Europe", "Atlantic/Reykjavik", 64.1466, -21.9426, "+354", "ISK (Krona)", "KEF", "0.14M", "Mon-Fri (09:00-17:00)", "No DST (GMT UTC+00:00 year-round)", False, ["REK", "KEF", "IS", "GMT"], "Reykjavik remains on fixed UTC+00:00 all year, giving the world's northernmost capital near-continuous twilight in mid-June."),
    ("colombo", "Colombo", "Sri Lanka", "sri-lanka", "LK", "Asia", "Asia/Colombo", 6.9271, 79.8612, "+94", "LKR (Rupee)", "CMB", "0.64M", "Mon-Fri (08:30-17:00)", "No DST (SLST UTC+05:30 year-round)", False, ["CMB", "LK", "SLST"], "Colombo keeps fixed UTC+05:30 year-round, sharing identical clock time with Mumbai, Bengaluru, and New Delhi."),
    ("addis-ababa", "Addis Ababa", "Ethiopia", "ethiopia", "ET", "Africa", "Africa/Addis_Ababa", 9.0320, 38.7469, "+251", "ETB (Birr)", "ADD", "5.5M", "Mon-Fri (08:30-17:30)", "No DST (EAT UTC+03:00 year-round)", False, ["ADD", "ET", "EAT"], "Addis Ababa uses East Africa Time (UTC+03:00) for international coordination while local daily life also references traditional 12-hour daylight cycles."),
    ("casablanca", "Casablanca", "Morocco", "morocco", "MA", "Africa", "Africa/Casablanca", 33.5731, -7.5898, "+212", "MAD (Dirham)", "CMN", "3.9M", "Mon-Fri (09:00-17:00)", "Permanent UTC+01:00 except during Ramadan", True, ["CAS", "CMN", "MA", "WEST"], "Casablanca runs on UTC+01:00 for most of the year, pausing temporarily to UTC+00:00 during the month of Ramadan."),
    ("taipei", "Taipei", "Taiwan", "taiwan", "TW", "Asia", "Asia/Taipei", 25.0330, 121.5654, "+886", "TWD ($)", "TPE", "2.5M", "Mon-Fri (09:00-18:00)", "No DST (UTC+08:00 year-round)", False, ["TPE", "TSA", "TW"], "Sitting at 121.5 degrees east on UTC+08:00, Taipei matches Singapore, Hong Kong, and Beijing across every season."),
    ("puerto-vallarta", "Puerto Vallarta", "Mexico", "mexico", "MX", "North America", "America/Mexico_City", 20.6534, -105.2253, "+52", "MXN ($)", "PVR", "0.29M", "Mon-Fri (09:00-18:00)", "No DST (Fixed CST UTC-06:00 since 2022)", False, ["PVR", "Jalisco", "MX", "CST"], "Located on Mexico's Pacific coast in Jalisco, Puerto Vallarta uses fixed Central Standard Time (UTC-06:00) despite neighboring Bahia de Banderas sitting in Nayarit's Mountain zone."),
    ("guadalajara", "Guadalajara", "Mexico", "mexico", "MX", "North America", "America/Mexico_City", 20.6597, -103.3496, "+52", "MXN ($)", "GDL", "1.4M", "Mon-Fri (09:00-18:00)", "No DST (Fixed CST UTC-06:00 since 2022)", False, ["GDL", "Jalisco", "MX", "CST"], "Guadalajara operates on fixed Central Standard Time (UTC-06:00) year-round after Mexico abolished daylight saving across Jalisco in 2022."),
]

# Global hub URLs used as fallback related links
GLOBAL_HUB_URLS = [
    "/time/new-york/",
    "/time/london/",
    "/time/dubai/",
    "/time/delhi/",
    "/time/tokyo/",
    "/time/sydney/",
    "/time/singapore/",
    "/time/paris/",
    "/time/toronto/",
    "/time/frankfurt/",
]

TIER1_SLUGS = {
    "united-kingdom",
    "india",
    "canada",
    "australia",
    "mexico",
    "united-states",
    "russia",
    "brazil",
    "japan",
    "iran",
    "california",
    "texas",
    "florida",
    "ohio",
    "hawaii",
    "alabama",
    "london",
    "new-york",
    "dubai",
    "tokyo",
    "los-angeles",
    "houston",
    "paris",
    "chicago",
    "sydney",
    "delhi",
    "toronto",
}

DISAMBIG_MAP = {
    "/time/georgia/": {
        "label": "Looking for Georgia, United States (US Eastern Time)?",
        "url": "/time/united-states/georgia/",
    },
    "/time/united-states/georgia/": {
        "label": "Looking for the country of Georgia in the Caucasus (UTC+04:00)?",
        "url": "/time/georgia/",
    },
    "/time/washington-dc/": {
        "label": "Looking for Washington State on the US West Coast (Pacific Time)?",
        "url": "/time/united-states/washington/",
    },
    "/time/united-states/washington/": {
        "label": "Looking for Washington, D.C. (US Eastern Time)?",
        "url": "/time/washington-dc/",
    },
    "/time/liverpool/": {
        "label": "Looking for Sydney / New South Wales time (including Liverpool, NSW, Australia)?",
        "url": "/time/australia/new-south-wales/",
    },
    "/time/london/": {
        "label": "Explore all United Kingdom zones, cities, and Crown Dependencies",
        "url": "/time/united-kingdom/",
    },
    "/time/united-kingdom/": {
        "label": "Jump directly to London local time, solar telemetry, and LSE hours",
        "url": "/time/london/",
    },
}

MARKET_MAP = {
    "/time/new-york/": {"exchange": "NYSE & NASDAQ", "hours": "09:30-16:00", "days": "Mon-Fri"},
    "/time/united-states/": {"exchange": "NYSE & NASDAQ", "hours": "09:30-16:00", "days": "Mon-Fri"},
    "/time/london/": {"exchange": "LSE (London Stock Exchange)", "hours": "08:00-16:30", "days": "Mon-Fri"},
    "/time/united-kingdom/": {"exchange": "LSE (London Stock Exchange)", "hours": "08:00-16:30", "days": "Mon-Fri"},
    "/time/tokyo/": {"exchange": "TSE (Tokyo Stock Exchange)", "hours": "09:00-15:30", "days": "Mon-Fri"},
    "/time/japan/": {"exchange": "TSE (Tokyo Stock Exchange)", "hours": "09:00-15:30", "days": "Mon-Fri"},
    "/time/hong-kong/": {"exchange": "HKEX", "hours": "09:30-16:00", "days": "Mon-Fri"},
    "/time/singapore/": {"exchange": "SGX", "hours": "09:00-17:00", "days": "Mon-Fri"},
    "/time/frankfurt/": {"exchange": "Frankfurt XETRA", "hours": "09:00-17:30", "days": "Mon-Fri"},
    "/time/zurich/": {"exchange": "SIX Swiss Exchange", "hours": "09:00-17:30", "days": "Mon-Fri"},
    "/time/mumbai/": {"exchange": "NSE & BSE", "hours": "09:15-15:30", "days": "Mon-Fri"},
    "/time/india/": {"exchange": "NSE & BSE", "hours": "09:15-15:30", "days": "Mon-Fri"},
    "/time/toronto/": {"exchange": "TSX (Toronto Stock Exchange)", "hours": "09:30-16:00", "days": "Mon-Fri"},
    "/time/sydney/": {"exchange": "ASX", "hours": "10:00-16:00", "days": "Mon-Fri"},
    "/time/shanghai/": {"exchange": "SSE (Shanghai Stock Exchange)", "hours": "09:30-15:00", "days": "Mon-Fri"},
    "/time/paris/": {"exchange": "Euronext Paris", "hours": "09:00-17:30", "days": "Mon-Fri"},
    "/time/dubai/": {"exchange": "DFM (Dubai Financial Market)", "hours": "10:00-15:00", "days": "Mon-Fri"},
    "/time/sao-paulo/": {"exchange": "B3 (Brasil Bolsa Balcao)", "hours": "10:00-17:00", "days": "Mon-Fri"},
}

REGION_FULL_NAME_OVERRIDES = {
    "/time/united-states/georgia/": "Georgia, United States",
}


def assert_clean_text(value: str, field_name: str, url: str) -> None:
    if "\u2014" in value or "\u2013" in value or "--" in value:
        raise ValueError(f"Prohibited dash in {url} [{field_name}]: {value!r}")


def build_dataset() -> list[dict]:
    items: list[dict] = []

    # 1. Countries
    for (
        slug,
        name,
        iso,
        continent,
        iana,
        lat,
        lon,
        dial_code,
        currency,
        airport,
        capital,
        population,
        workweek,
        dst_rule,
        observes_dst,
        aliases,
        unique_fact,
        zones_override,
    ) in COUNTRIES:
        zones = zones_override or [z(iana, f"{name} Time", capital)]
        items.append(
            {
                "slug": slug,
                "url": f"/time/{slug}/",
                "kind": "country",
                "name": name,
                "full_name": name,
                "country": name,
                "country_slug": slug,
                "country_iso": iso,
                "continent": continent,
                "iana": iana,
                "zones": zones,
                "lat": round(float(lat), 4),
                "lon": round(float(lon), 4),
                "dial_code": dial_code,
                "currency": currency,
                "airport": airport,
                "capital": capital,
                "population": population,
                "workweek": workweek,
                "dst_rule": dst_rule,
                "observes_dst": bool(observes_dst),
                "aliases": list(dict.fromkeys([name, slug.replace("-", " "), iso, capital, airport] + aliases)),
                "unique_fact": unique_fact,
                "related_urls": [],
            }
        )

    # 2. Regions
    for (
        slug,
        name,
        country,
        country_slug,
        iso,
        continent,
        iana,
        lat,
        lon,
        dial_code,
        currency,
        airport,
        capital,
        population,
        workweek,
        dst_rule,
        observes_dst,
        aliases,
        unique_fact,
        zones_override,
    ) in REGIONS:
        zones = zones_override or [z(iana, f"{name} Time", capital)]
        url = f"/time/{country_slug}/{slug}/"
        items.append(
            {
                "slug": slug,
                "url": url,
                "kind": "region",
                "name": name,
                "full_name": REGION_FULL_NAME_OVERRIDES.get(url, f"{name}, {country}"),
                "country": country,
                "country_slug": country_slug,
                "country_iso": iso,
                "continent": continent,
                "iana": iana,
                "zones": zones,
                "lat": round(float(lat), 4),
                "lon": round(float(lon), 4),
                "dial_code": dial_code,
                "currency": currency,
                "airport": airport,
                "capital": capital,
                "population": population,
                "workweek": workweek,
                "dst_rule": dst_rule,
                "observes_dst": bool(observes_dst),
                "aliases": list(dict.fromkeys([name, f"{name} {country}", capital, airport] + aliases)),
                "unique_fact": unique_fact,
                "related_urls": [],
            }
        )

    # 3. Cities
    country_capital_map = {c[0]: c[10] for c in COUNTRIES}
    for (
        slug,
        name,
        country,
        country_slug,
        iso,
        continent,
        iana,
        lat,
        lon,
        dial_code,
        currency,
        airport,
        population,
        workweek,
        dst_rule,
        observes_dst,
        aliases,
        unique_fact,
    ) in CITIES:
        items.append(
            {
                "slug": slug,
                "url": f"/time/{slug}/",
                "kind": "city",
                "name": name,
                "full_name": f"{name}, {country}",
                "country": country,
                "country_slug": country_slug,
                "country_iso": iso,
                "continent": continent,
                "iana": iana,
                "zones": [z(iana, f"{name} Local Time", name)],
                "lat": round(float(lat), 4),
                "lon": round(float(lon), 4),
                "dial_code": dial_code,
                "currency": currency,
                "airport": airport,
                "capital": country_capital_map.get(country_slug, name),
                "population": population,
                "workweek": workweek,
                "dst_rule": dst_rule,
                "observes_dst": bool(observes_dst),
                "aliases": list(dict.fromkeys([name, slug.replace("-", " "), country, iso, airport] + aliases)),
                "unique_fact": unique_fact,
                "related_urls": [],
            }
        )

    # Build lookup indexes for validation and related_urls assignment
    url_map = {item["url"]: item for item in items}
    if len(url_map) != len(items):
        seen = set()
        for it in items:
            if it["url"] in seen:
                raise ValueError(f"Duplicate URL detected: {it['url']}")
            seen.add(it["url"])

    by_country: dict[str, list[str]] = {}
    by_continent: dict[str, list[str]] = {}
    for it in items:
        by_country.setdefault(it["country_slug"], []).append(it["url"])
        by_continent.setdefault(it["continent"], []).append(it["url"])

    # Assign 5-7 valid existing related_urls per item
    for it in items:
        u = it["url"]
        c_slug = it["country_slug"]
        cont = it["continent"]
        candidates: list[str] = []

        # Parent country first if not country itself
        parent_country_url = f"/time/{c_slug}/"
        if parent_country_url != u and parent_country_url in url_map:
            candidates.append(parent_country_url)

        # Same-country items (cities/regions)
        for cand in by_country.get(c_slug, []):
            if cand != u and cand not in candidates:
                candidates.append(cand)

        # Same-continent items (preferring countries for countries, cities for cities)
        same_cont = by_continent.get(cont, [])
        for cand in same_cont:
            if cand != u and cand not in candidates and url_map[cand]["kind"] == it["kind"]:
                candidates.append(cand)
        for cand in same_cont:
            if cand != u and cand not in candidates:
                candidates.append(cand)

        # Global hub fallback
        for hub in GLOBAL_HUB_URLS:
            if hub != u and hub not in candidates and hub in url_map:
                candidates.append(hub)

        it["related_urls"] = candidates[:6]

    # Assign V2 rich fields (tier, archetype, disambig, market)
    for it in items:
        u = it["url"]
        it["tier"] = "tier1" if it["slug"] in TIER1_SLUGS else "tier2"
        if it["kind"] == "country":
            it["archetype"] = "multi_zone_country" if len(it["zones"]) > 1 else "single_zone_country"
        elif it["kind"] == "region":
            it["archetype"] = "state_or_region"
        else:
            it["archetype"] = "global_hub_city"

        if u in DISAMBIG_MAP:
            it["disambig"] = DISAMBIG_MAP[u]
        if u in MARKET_MAP:
            it["market"] = MARKET_MAP[u]

    # Comprehensive validation
    valid_archetypes = {"multi_zone_country", "single_zone_country", "global_hub_city", "state_or_region"}
    for it in items:
        if it["continent"] not in VALID_CONTINENTS:
            raise ValueError(f"Invalid continent {it['continent']} for {it['url']}")
        if it["tier"] not in ("tier1", "tier2"):
            raise ValueError(f"Invalid tier {it['tier']} for {it['url']}")
        if it["archetype"] not in valid_archetypes:
            raise ValueError(f"Invalid archetype {it['archetype']} for {it['url']}")
        if "disambig" in it:
            dis = it["disambig"]
            if dis["url"] not in url_map or dis["url"] == it["url"]:
                raise ValueError(f"Invalid disambig url {dis['url']} on {it['url']}")
            assert_clean_text(dis["label"], "disambig.label", it["url"])
        if "market" in it:
            mk = it["market"]
            assert_clean_text(mk["exchange"], "market.exchange", it["url"])
            assert_clean_text(mk["hours"], "market.hours", it["url"])
            assert_clean_text(mk["days"], "market.days", it["url"])

        ZoneInfo(it["iana"])
        for zn in it["zones"]:
            ZoneInfo(zn["iana"])
            assert_clean_text(zn["label"], "zone.label", it["url"])
            assert_clean_text(zn["cities"], "zone.cities", it["url"])

        if not (5 <= len(it["related_urls"]) <= 7):
            raise ValueError(f"Invalid related_urls count for {it['url']}: {len(it['related_urls'])}")
        for ru in it["related_urls"]:
            if ru not in url_map or ru == it["url"]:
                raise ValueError(f"Invalid related_url {ru} on {it['url']}")

        for key in ("name", "full_name", "country", "workweek", "dst_rule", "unique_fact", "currency", "capital"):
            assert_clean_text(str(it[key]), key, it["url"])

    return items


def to_compact(item: dict) -> dict:
    compact = {
        "u": item["url"],
        "k": item["kind"],
        "n": item["name"],
        "f": item["full_name"],
        "c": item["country"],
        "cs": item["country_slug"],
        "co": item["continent"],
        "i": item["iana"],
        "z": [{"i": zn["iana"], "l": zn["label"], "c": zn["cities"]} for zn in item["zones"]],
        "la": item["lat"],
        "lo": item["lon"],
        "dc": item["dial_code"],
        "cur": item["currency"],
        "ap": item["airport"],
        "pop": item["population"],
        "ww": item["workweek"],
        "dst": item["dst_rule"],
        "od": item["observes_dst"],
        "al": item["aliases"],
        "t": item["tier"],
        "ar": item["archetype"],
    }
    if "market" in item:
        compact["mk"] = item["market"]
    return compact


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    JS_DIR.mkdir(parents=True, exist_ok=True)

    locations = build_dataset()
    counts = {
        "total": len(locations),
        "country": sum(1 for x in locations if x["kind"] == "country"),
        "region": sum(1 for x in locations if x["kind"] == "region"),
        "city": sum(1 for x in locations if x["kind"] == "city"),
        "tier1": sum(1 for x in locations if x["tier"] == "tier1"),
        "tier2": sum(1 for x in locations if x["tier"] == "tier2"),
    }

    db_payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "counts": counts,
        "locations": locations,
    }

    db_path = DATA_DIR / "locations_db.json"
    db_path.write_text(json.dumps(db_payload, indent=2, ensure_ascii=True), encoding="utf-8")

    compact_list = [to_compact(x) for x in locations]
    js_path = JS_DIR / "locations-data.js"
    js_content = (
        "/* Auto-generated by scripts/build_locations_db.py */\n"
        "window.CLOCK_LOCATIONS = "
        + json.dumps(compact_list, separators=(",", ":"), ensure_ascii=True)
        + ";\n"
    )
    js_path.write_text(js_content, encoding="utf-8")

    print(
        f"Built locations DB: {counts['total']} total "
        f"({counts['country']} countries, {counts['region']} regions, {counts['city']} cities)"
    )
    print(f"Wrote {db_path} ({db_path.stat().st_size:,} bytes)")
    print(f"Wrote {js_path} ({js_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()

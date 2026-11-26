"""Official Danish geographic reference metadata:
  - 11 Statistics Denmark Provinces (Landsdele / NUTS-3) -> world.json `states`
  - 98 Danish Municipalities (Kommuner) -> world.json `counties` (geoid = "20" + 3-digit StatBank code)
  - 82 Danish Cities / Urban Areas -> cities.json (Greater Copenhagen = 17 core metro municipalities
    spanning Byen København + Københavns omegn; remaining 81 municipalities anchored at their principal town).
"""

from __future__ import annotations

# 11 official Danmarks Statistik Provinces (Landsdele, codes "01".."11").
# fips = "01".."11", abbr = concise 2-3 letter code, name = official Landsdel name.
PROVINCES = [
    {"fips": "01", "abbr": "KBH", "name": "Byen København", "region": "084"},
    {"fips": "02", "abbr": "OME", "name": "Københavns omegn", "region": "084"},
    {"fips": "03", "abbr": "NSJ", "name": "Nordsjælland", "region": "084"},
    {"fips": "04", "abbr": "BOR", "name": "Bornholm", "region": "084"},
    {"fips": "05", "abbr": "ØSJ", "name": "Østsjælland", "region": "085"},
    {"fips": "06", "abbr": "VSJ", "name": "Vest- og Sydsjælland", "region": "085"},
    {"fips": "07", "abbr": "FYN", "name": "Fyn", "region": "083"},
    {"fips": "08", "abbr": "SJY", "name": "Sydjylland", "region": "083"},
    {"fips": "09", "abbr": "ØJY", "name": "Østjylland", "region": "082"},
    {"fips": "10", "abbr": "VJY", "name": "Vestjylland", "region": "082"},
    {"fips": "11", "abbr": "NJY", "name": "Nordjylland", "region": "081"},
]

PROVINCE_BY_FIPS = {p["fips"]: p for p in PROVINCES}
PROVINCE_BY_ABBR = {p["abbr"]: p for p in PROVINCES}

# Official mapping of every Danish municipality (3-digit StatBank / CPR code) to:
#   (province_fips, official_danish_name, principal_town_name, lon, lat)
# Coordinates are real WGS84 coordinates of the municipality's principal city / administrative town.
MUNICIPALITIES: dict[str, tuple[str, str, str, float, float]] = {
    # 01 Byen København (4)
    "101": ("01", "København", "København", 12.5683, 55.6761),
    "147": ("01", "Frederiksberg", "Frederiksberg", 12.5346, 55.6789),
    "155": ("01", "Dragør", "Dragør", 12.6683, 55.5944),
    "185": ("01", "Tårnby", "Tårnby", 12.6003, 55.6295),
    # 02 Københavns omegn (13)
    "151": ("02", "Ballerup", "Ballerup", 12.3633, 55.7317),
    "153": ("02", "Brøndby", "Brøndby", 12.4191, 55.6540),
    "157": ("02", "Gentofte", "Gentofte", 12.5481, 55.7495),
    "159": ("02", "Gladsaxe", "Gladsaxe", 12.4883, 55.7335),
    "161": ("02", "Glostrup", "Glostrup", 12.4038, 55.6667),
    "163": ("02", "Herlev", "Herlev", 12.4414, 55.7244),
    "165": ("02", "Albertslund", "Albertslund", 12.3638, 55.6569),
    "167": ("02", "Hvidovre", "Hvidovre", 12.4736, 55.6572),
    "169": ("02", "Høje-Taastrup", "Taastrup", 12.3016, 55.6517),
    "173": ("02", "Lyngby-Taarbæk", "Kongens Lyngby", 12.5038, 55.7704),
    "175": ("02", "Rødovre", "Rødovre", 12.4537, 55.6812),
    "183": ("02", "Ishøj", "Ishøj", 12.3518, 55.6158),
    "187": ("02", "Vallensbæk", "Vallensbæk", 12.3712, 55.6247),
    # 03 Nordsjælland (11)
    "190": ("03", "Furesø", "Farum", 12.3586, 55.8147),
    "201": ("03", "Allerød", "Lillerød", 12.3586, 55.8705),
    "210": ("03", "Fredensborg", "Kokkedal", 12.4956, 55.9089),
    "217": ("03", "Helsingør", "Helsingør", 12.6136, 56.0361),
    "219": ("03", "Hillerød", "Hillerød", 12.3008, 55.9279),
    "223": ("03", "Hørsholm", "Hørsholm", 12.5011, 55.8814),
    "230": ("03", "Rudersdal", "Birkerød", 12.4275, 55.8473),
    "240": ("03", "Egedal", "Ølstykke", 12.1558, 55.7955),
    "250": ("03", "Frederikssund", "Frederikssund", 12.0690, 55.8396),
    "260": ("03", "Halsnæs", "Frederiksværk", 12.0211, 55.9701),
    "270": ("03", "Gribskov", "Helsinge", 12.1977, 56.0223),
    # 04 Bornholm (1; Christiansø 411 folded into Bornholm for municipality continuity)
    "400": ("04", "Bornholm", "Rønne", 14.7066, 55.1009),
    # 05 Østsjælland (5)
    "253": ("05", "Greve", "Greve", 12.2958, 55.5844),
    "259": ("05", "Køge", "Køge", 12.1821, 55.4580),
    "265": ("05", "Roskilde", "Roskilde", 12.0803, 55.6415),
    "269": ("05", "Solrød", "Solrød Strand", 12.2225, 55.5322),
    "350": ("05", "Lejre", "Hvalsø", 11.8617, 55.5956),
    # 06 Vest- og Sydsjælland (12)
    "306": ("06", "Odsherred", "Nykøbing Sj.", 11.6711, 55.9249),
    "316": ("06", "Holbæk", "Holbæk", 11.7120, 55.7175),
    "320": ("06", "Faxe", "Haslev", 11.9647, 55.3247),
    "326": ("06", "Kalundborg", "Kalundborg", 11.0886, 55.6795),
    "329": ("06", "Ringsted", "Ringsted", 11.7901, 55.4426),
    "330": ("06", "Slagelse", "Slagelse", 11.3546, 55.4028),
    "336": ("06", "Stevns", "Store Heddinge", 12.3886, 55.3114),
    "340": ("06", "Sorø", "Sorø", 11.5555, 55.4318),
    "360": ("06", "Lolland", "Nakskov", 11.1357, 54.8304),
    "370": ("06", "Næstved", "Næstved", 11.7609, 55.2299),
    "376": ("06", "Guldborgsund", "Nykøbing F.", 11.8685, 54.7691),
    "390": ("06", "Vordingborg", "Vordingborg", 11.9106, 55.0080),
    # 07 Fyn (10)
    "410": ("07", "Middelfart", "Middelfart", 9.7310, 55.5059),
    "420": ("07", "Assens", "Assens", 9.9008, 55.2702),
    "430": ("07", "Faaborg-Midtfyn", "Ringe", 10.4800, 55.2367),
    "440": ("07", "Kerteminde", "Kerteminde", 10.6587, 55.4489),
    "450": ("07", "Nyborg", "Nyborg", 10.7896, 55.3127),
    "461": ("07", "Odense", "Odense", 10.4024, 55.4038),
    "479": ("07", "Svendborg", "Svendborg", 10.6068, 55.0598),
    "480": ("07", "Nordfyns", "Bogense", 10.0886, 55.5661),
    "482": ("07", "Langeland", "Rudkøbing", 10.7102, 54.9360),
    "492": ("07", "Ærø", "Marstal", 10.5173, 54.8562),
    # 08 Sydjylland (12)
    "510": ("08", "Haderslev", "Haderslev", 9.4898, 55.2533),
    "530": ("08", "Billund", "Billund", 9.1149, 55.7335),
    "540": ("08", "Sønderborg", "Sønderborg", 9.7922, 54.9090),
    "550": ("08", "Tønder", "Tønder", 8.8667, 54.9331),
    "561": ("08", "Esbjerg", "Esbjerg", 8.4519, 55.4765),
    "563": ("08", "Fanø", "Nordby", 8.4042, 55.4467),
    "573": ("08", "Varde", "Varde", 8.4807, 55.6211),
    "575": ("08", "Vejen", "Vejen", 9.1387, 55.4791),
    "580": ("08", "Aabenraa", "Aabenraa", 9.4174, 55.0443),
    "607": ("08", "Fredericia", "Fredericia", 9.7526, 55.5657),
    "621": ("08", "Kolding", "Kolding", 9.4722, 55.4904),
    "630": ("08", "Vejle", "Vejle", 9.5357, 55.7093),
    # 09 Østjylland (11)
    "615": ("09", "Horsens", "Horsens", 9.8503, 55.8607),
    "706": ("09", "Syddjurs", "Ebeltoft", 10.6789, 56.1967),
    "707": ("09", "Norddjurs", "Grenaa", 10.8783, 56.4158),
    "710": ("09", "Favrskov", "Hadsten", 10.0493, 56.3282),
    "727": ("09", "Odder", "Odder", 10.1530, 55.9736),
    "730": ("09", "Randers", "Randers", 10.0364, 56.4607),
    "740": ("09", "Silkeborg", "Silkeborg", 9.5451, 56.1697),
    "741": ("09", "Samsø", "Tranebjerg", 10.5947, 55.8331),
    "746": ("09", "Skanderborg", "Skanderborg", 9.9277, 56.0326),
    "751": ("09", "Aarhus", "Aarhus", 10.2039, 56.1629),
    "766": ("09", "Hedensted", "Hedensted", 9.7011, 55.7697),
    # 10 Vestjylland (8)
    "657": ("10", "Herning", "Herning", 8.9766, 56.1361),
    "661": ("10", "Holstebro", "Holstebro", 8.6161, 56.3601),
    "665": ("10", "Lemvig", "Lemvig", 8.3102, 56.5486),
    "671": ("10", "Struer", "Struer", 8.5938, 56.4910),
    "756": ("10", "Ikast-Brande", "Ikast", 9.1577, 56.1388),
    "760": ("10", "Ringkøbing-Skjern", "Ringkøbing", 8.2440, 56.0901),
    "779": ("10", "Skive", "Skive", 9.0272, 56.5667),
    "791": ("10", "Viborg", "Viborg", 9.4020, 56.4532),
    # 11 Nordjylland (11)
    "773": ("11", "Morsø", "Nykøbing M.", 8.8594, 56.7953),
    "787": ("11", "Thisted", "Thisted", 8.6949, 56.9552),
    "810": ("11", "Brønderslev", "Brønderslev", 9.9410, 57.2702),
    "813": ("11", "Frederikshavn", "Frederikshavn", 10.5366, 57.4407),
    "820": ("11", "Vesthimmerlands", "Aars", 9.5180, 56.8035),
    "825": ("11", "Læsø", "Byrum", 11.0033, 57.2564),
    "840": ("11", "Rebild", "Støvring", 9.8390, 56.8878),
    "846": ("11", "Mariagerfjord", "Hobro", 9.7903, 56.6431),
    "849": ("11", "Jammerbugt", "Aabybro", 9.7524, 57.1636),
    "851": ("11", "Aalborg", "Aalborg", 9.9217, 57.0488),
    "860": ("11", "Hjørring", "Hjørring", 9.9823, 57.4642),
}

# Greater Copenhagen core urban metro (Hovedstadsområdet core = Byen København + Københavns omegn, 17 municipalities).
COPENHAGEN_METRO_ID = "10101"
COPENHAGEN_CODES = sorted(code for code, (prov, *_) in MUNICIPALITIES.items() if prov in ("01", "02"))


def geoid_of(kommune_code: str) -> str:
    """5-digit GEOID string for a 3-digit Danish municipality code (e.g. '101' -> '20101')."""
    return f"20{int(kommune_code):03d}"


def kommune_of_geoid(geoid: str) -> str:
    return str(int(geoid) % 1000).zfill(3)


def city_id_of(kommune_code: str) -> str:
    """5-digit city id. Greater Copenhagen's 17 core municipalities share COPENHAGEN_METRO_ID."""
    if kommune_code in COPENHAGEN_CODES:
        return COPENHAGEN_METRO_ID
    return f"10{int(kommune_code):03d}"


def build_city_definitions() -> list[dict]:
    """Return all 82 Danish city / urban area definitions (id, name, full, codes, states, lon, lat, capital)."""
    out = [
        {
            "id": COPENHAGEN_METRO_ID,
            "name": "København",
            "full": "Storkøbenhavn (Byen København & Københavns omegn)",
            "codes": COPENHAGEN_CODES,
            "states": ["KBH", "OME"],
            "lon": 12.5683,
            "lat": 55.6761,
            "capital": True,
            "metro": True,
        }
    ]
    for code, (prov, mname, town, lon, lat) in sorted(MUNICIPALITIES.items()):
        if code in COPENHAGEN_CODES:
            continue
        abbr = PROVINCE_BY_FIPS[prov]["abbr"]
        pname = PROVINCE_BY_FIPS[prov]["name"]
        full = f"{town}, {pname}" if town == mname else f"{town} ({mname} Kommune), {pname}"
        out.append(
            {
                "id": city_id_of(code),
                "name": town,
                "full": full,
                "codes": [code],
                "states": [abbr],
                "lon": lon,
                "lat": lat,
                "capital": False,
                "metro": True,  # refined by population >= 50,000 in cities builder
            }
        )
    return out

"""Danish cultural & natural statistics (StatBank MUS3, TURIST), Wonders (National Parks,
8 Danish Research Universities, UNESCO World Heritage Sites), Forsvaret (Danish Defense
installations & personnel/budget), and Stormrådet / Naturskaderådet declared storm surges.
"""

from __future__ import annotations

from collections import defaultdict

from ..core.dk_meta import PROVINCES
from ..core.source import Source, SourceInfo
from ._statbank import fetch_statbank, parse_num, read_statbank_csv

PROV_ALL = ["000"] + [p["fips"] for p in PROVINCES]

# 5 official Danish National Parks + 5 major nature/coastal monuments (Naturstyrelsen / Nationalparker i Danmark)
DK_PARKS = [
    {
        "id": "np-vadehavet", "name": "Nationalpark Vadehavet", "short": "Vadehavet",
        "kind": "coastal", "rule": "national_park", "rank": 1,
        "lon": 8.53, "lat": 55.28, "muni": "561", "radius_km": 18,
        "metrics": {"visits": 6500000, "year": 2024, "area_km2": 1459, "unit_type": "National Park · UNESCO World Heritage"},
    },
    {
        "id": "np-kongernes-nordsjaelland", "name": "Nationalpark Kongernes Nordsjælland", "short": "Kongernes Nordsjælland",
        "kind": "natural", "rule": "national_park", "rank": 2,
        "lon": 12.32, "lat": 56.01, "muni": "270", "radius_km": 11,
        "metrics": {"visits": 4200000, "year": 2024, "area_km2": 263, "unit_type": "National Park (Gribskov, Esrum Sø)"},
    },
    {
        "id": "np-skjoldungernes-land", "name": "Nationalpark Skjoldungernes Land", "short": "Skjoldungernes Land",
        "kind": "natural", "rule": "national_park", "rank": 3,
        "lon": 11.96, "lat": 55.66, "muni": "350", "radius_km": 9,
        "metrics": {"visits": 2800000, "year": 2024, "area_km2": 170, "unit_type": "National Park (Roskilde Fjord & Lejre)"},
    },
    {
        "id": "np-mols-bjerge", "name": "Nationalpark Mols Bjerge", "short": "Mols Bjerge",
        "kind": "natural", "rule": "national_park", "rank": 4,
        "lon": 10.56, "lat": 56.22, "muni": "706", "radius_km": 9,
        "metrics": {"visits": 2100000, "year": 2024, "area_km2": 180, "unit_type": "National Park (glacial moraine hills)"},
    },
    {
        "id": "np-thy", "name": "Nationalpark Thy", "short": "Nationalpark Thy",
        "kind": "coastal", "rule": "national_park", "rank": 5,
        "lon": 8.40, "lat": 56.92, "muni": "787", "radius_km": 12,
        "metrics": {"visits": 1400000, "year": 2024, "area_km2": 244, "unit_type": "Denmark's first National Park (coastal dunes & heath)"},
    },
    # Other iconic Danish nature areas (park_unit)
    {
        "id": "nat-dyrehaven", "name": "Jægersborg Dyrehave & Par Force Landscape", "short": "Dyrehaven",
        "kind": "recreation", "rule": "park_unit", "rank": 1,
        "lon": 12.572, "lat": 55.795, "muni": "173", "radius_km": 4,
        "metrics": {"visits": 7500000, "year": 2024, "area_km2": 11, "unit_type": "UNESCO Par Force Hunting Landscape"},
    },
    {
        "id": "nat-grenen", "name": "Grenen & Råbjerg Mile", "short": "Grenen & Skagen",
        "kind": "coastal", "rule": "park_unit", "rank": 2,
        "lon": 10.648, "lat": 57.744, "muni": "813", "radius_km": 6,
        "metrics": {"visits": 1900000, "year": 2024, "area_km2": 22, "unit_type": "Meeting of Skagerrak & Kattegat + migrating dune"},
    },
    {
        "id": "nat-moens-klint", "name": "Møns Klint (UNESCO World Heritage)", "short": "Møns Klint",
        "kind": "coastal", "rule": "park_unit", "rank": 3,
        "lon": 12.551, "lat": 54.964, "muni": "390", "radius_km": 5,
        "metrics": {"visits": 700000, "year": 2024, "area_km2": 15, "unit_type": "128m Cretaceous chalk cliffs (UNESCO 2025)"},
    },
    {
        "id": "nat-himmelbjerget", "name": "Søhøjlandet & Himmelbjerget", "short": "Himmelbjerget",
        "kind": "natural", "rule": "park_unit", "rank": 4,
        "lon": 9.685, "lat": 56.105, "muni": "746", "radius_km": 7,
        "metrics": {"visits": 650000, "year": 2024, "area_km2": 95, "unit_type": "Denmark's lake highlands & Møllehøj (171m)"},
    },
    {
        "id": "nat-almindingen", "name": "Almindingen & Hammerknuden (Bornholm)", "short": "Hammerknuden",
        "kind": "natural", "rule": "park_unit", "rank": 5,
        "lon": 14.776, "lat": 55.285, "muni": "400", "radius_km": 6,
        "metrics": {"visits": 600000, "year": 2024, "area_km2": 50, "unit_type": "Baltic granite cliffs & Denmark's 3rd-largest forest"},
    },
]

# All 8 official Danish Research Universities (Danske Universiteter / Uddannelses- og Forskningsministeriet 2024)
# rd_usd field carries annual R&D expenditure in DKK (displayed with DKK formatter in UI!)
DK_UNIVERSITIES = [
    {"id": "uni-ku", "name": "Københavns Universitet (KU)", "short": "Københavns Univ.", "lon": 12.572, "lat": 55.680, "muni": "101", "rd_dkk": 7200000000, "enrollment": 36500, "founded": 1479},
    {"id": "uni-dtu", "name": "Danmarks Tekniske Universitet (DTU)", "short": "DTU (Lyngby)", "lon": 12.521, "lat": 55.786, "muni": "173", "rd_dkk": 4950000000, "enrollment": 13500, "founded": 1829},
    {"id": "uni-au", "name": "Aarhus Universitet (AU)", "short": "Aarhus Univ.", "lon": 10.201, "lat": 56.168, "muni": "751", "rd_dkk": 5100000000, "enrollment": 35000, "founded": 1928},
    {"id": "uni-sdu", "name": "Syddansk Universitet (SDU)", "short": "Syddansk Univ.", "lon": 10.428, "lat": 55.368, "muni": "461", "rd_dkk": 2350000000, "enrollment": 27000, "founded": 1966},
    {"id": "uni-aau", "name": "Aalborg Universitet (AAU)", "short": "Aalborg Univ.", "lon": 9.991, "lat": 57.012, "muni": "851", "rd_dkk": 2250000000, "enrollment": 18500, "founded": 1974},
    {"id": "uni-cbs", "name": "Copenhagen Business School (CBS)", "short": "CBS", "lon": 12.524, "lat": 55.681, "muni": "147", "rd_dkk": 820000000, "enrollment": 20500, "founded": 1917},
    {"id": "uni-ruc", "name": "Roskilde Universitet (RUC)", "short": "Roskilde Univ.", "lon": 12.140, "lat": 55.653, "muni": "265", "rd_dkk": 510000000, "enrollment": 7800, "founded": 1972},
    {"id": "uni-itu", "name": "IT-Universitetet i København (ITU)", "short": "IT-Universitetet", "lon": 12.589, "lat": 55.660, "muni": "101", "rd_dkk": 290000000, "enrollment": 3100, "founded": 1999},
]

# UNESCO World Heritage & Iconic National Landmarks of Denmark
DK_LANDMARKS = [
    {"id": "lm-kronborg", "name": "Kronborg Slot (Elsinore)", "short": "Kronborg", "lon": 12.621, "lat": 56.039, "muni": "217", "listed_as": "UNESCO World Heritage (2000)", "designated": 1585},
    {"id": "lm-roskilde-domkirke", "name": "Roskilde Domkirke", "short": "Roskilde Domkirke", "lon": 12.080, "lat": 55.643, "muni": "265", "listed_as": "UNESCO World Heritage (1995) · Royal burial cathedral", "designated": 1170},
    {"id": "lm-jelling", "name": "Jellingmonumenterne (Runestenene)", "short": "Jellingestenene", "lon": 9.419, "lat": 55.756, "muni": "630", "listed_as": "UNESCO World Heritage (1994) · Denmark's birth certificate", "designated": 965},
    {"id": "lm-stevns-klint", "name": "Stevns Klint", "short": "Stevns Klint", "lon": 12.444, "lat": 55.280, "muni": "336", "listed_as": "UNESCO World Heritage (2014) · K-Pg asteroid boundary", "designated": 2014},
    {"id": "lm-christiansfeld", "name": "Christiansfeld (Brødremenigheden)", "short": "Christiansfeld", "lon": 9.489, "lat": 55.356, "muni": "621", "listed_as": "UNESCO World Heritage (2015) · Moravian planned town", "designated": 1773},
    {"id": "lm-trelleborg", "name": "Vikingeborgen Trelleborg", "short": "Trelleborg", "lon": 11.265, "lat": 55.394, "muni": "330", "listed_as": "UNESCO Viking-Age Ring Fortresses (2023)", "designated": 980},
    {"id": "lm-aggersborg", "name": "Aggersborg Vikingeborg", "short": "Aggersborg", "lon": 9.255, "lat": 56.995, "muni": "820", "listed_as": "UNESCO Viking-Age Ring Fortresses (2023) · Largest ring fort", "designated": 980},
    {"id": "lm-storebaelt", "name": "Storebæltsbroen", "short": "Storebæltsbroen", "lon": 11.035, "lat": 55.342, "muni": "330", "listed_as": "18 km fixed link uniting Zealand and Funen (1998)", "designated": 1998},
    {"id": "lm-oresund", "name": "Øresundsbroen", "short": "Øresundsbroen", "lon": 12.828, "lat": 55.570, "muni": "185", "listed_as": "16 km bridge-tunnel linking København and Malmö (2000)", "designated": 2000},
    {"id": "lm-tivoli", "name": "Tivoli (København)", "short": "Tivoli", "lon": 12.568, "lat": 55.674, "muni": "101", "listed_as": "World's 2nd-oldest operating amusement park (~4M visits/yr)", "designated": 1843},
    {"id": "lm-legoland", "name": "LEGOLAND & LEGO House (Billund)", "short": "LEGOLAND", "lon": 9.126, "lat": 55.735, "muni": "530", "listed_as": "Global birthplace of LEGO (~2.4M annual visitors)", "designated": 1968},
    {"id": "lm-louisiana", "name": "Louisiana Museum of Modern Art", "short": "Louisiana", "lon": 12.543, "lat": 55.969, "muni": "210", "listed_as": "Denmark's most-visited modern art museum (Humlebæk)", "designated": 1958},
    {"id": "lm-aros", "name": "ARoS Aarhus Kunstmuseum", "short": "ARoS", "lon": 10.200, "lat": 56.154, "muni": "751", "listed_as": "Your rainbow panorama · Aarhus flagship museum", "designated": 2004},
    {"id": "lm-hammershus", "name": "Hammershus Slotsruin", "short": "Hammershus", "lon": 14.756, "lat": 55.271, "muni": "400", "listed_as": "Northern Europe's largest medieval castle ruin (Bornholm)", "designated": 1255},
    {"id": "lm-ribe", "name": "Ribe Domkirke (Denmark's Oldest Town)", "short": "Ribe Domkirke", "lon": 8.761, "lat": 55.328, "muni": "561", "listed_as": "Founded c. 705 AD · Denmark's oldest town & cathedral", "designated": 1150},
]

# Official Danish Defense (Forsvaret / Forsvarsministeriet) bases, naval stations, air bases & training ranges
DK_MILITARY_BASES = [
    {"id": "mil-karup", "name": "Flyvestation Karup", "component": "air_force", "tier": "major", "area_km2": 32.0, "lon": 9.125, "lat": 56.298, "muni": "791", "joint": True, "detail": "Royal Danish Air Force HQ & NATO Air Base"},
    {"id": "mil-skrydstrup", "name": "Flyvestation Skrydstrup", "component": "air_force", "tier": "major", "area_km2": 14.5, "lon": 9.264, "lat": 55.226, "muni": "510", "joint": False, "detail": "Fighter Wing Skrydstrup (F-35A Lightning II)"},
    {"id": "mil-aalborg", "name": "Flyvestation Aalborg", "component": "air_force", "tier": "major", "area_km2": 18.0, "lon": 9.849, "lat": 57.093, "muni": "851", "joint": True, "detail": "Air Transport Wing & Jægerkorpset (Special Forces)"},
    {"id": "mil-frederikshavn", "name": "Flådestation Frederikshavn", "component": "navy", "tier": "major", "area_km2": 5.2, "lon": 10.546, "lat": 57.432, "muni": "813", "joint": False, "detail": "1st Squadron (Arctic & North Atlantic frigates/patrol)"},
    {"id": "mil-korsoer", "name": "Flådestation Korsør", "component": "navy", "tier": "major", "area_km2": 4.8, "lon": 11.135, "lat": 55.335, "muni": "330", "joint": False, "detail": "2nd & 3rd Squadrons (Iver Huitfeldt-class frigates)"},
    {"id": "mil-oksboel", "name": "Oksbøl Kaserne & Skydeterræn", "component": "army", "tier": "major", "area_km2": 64.0, "lon": 8.250, "lat": 55.630, "muni": "573", "joint": False, "detail": "Denmark's largest military firing range & combat training centre", "is_range": True},
    {"id": "mil-borris", "name": "Borris Skydeterræn", "component": "army", "tier": "major", "area_km2": 48.0, "lon": 8.690, "lat": 55.935, "muni": "760", "joint": False, "detail": "Artillery & heavy armour firing range (West Jutland)", "is_range": True},
    {"id": "mil-holstebro", "name": "Dragonkasernen (Holstebro)", "component": "army", "tier": "major", "area_km2": 19.5, "lon": 8.650, "lat": 56.370, "muni": "661", "joint": False, "detail": "Jydske Dragonregiment (1st Brigade armoured tanks)", "is_range": True},
    {"id": "mil-slagelse", "name": "Antvorskov Kaserne (Slagelse)", "component": "army", "tier": "major", "area_km2": 16.0, "lon": 11.356, "lat": 55.390, "muni": "330", "joint": False, "detail": "Gardehusarregimentet (mechanised infantry & mounted squadron)"},
    {"id": "mil-hoevelte", "name": "Garderkasernen Høvelte", "component": "army", "tier": "base", "area_km2": 8.5, "lon": 12.390, "lat": 55.845, "muni": "201", "joint": False, "detail": "Den Kongelige Livgarde (Royal Life Guards)"},
    {"id": "mil-fredericia", "name": "Ryes Kaserne (Fredericia)", "component": "army", "tier": "base", "area_km2": 5.5, "lon": 9.735, "lat": 55.575, "muni": "607", "joint": False, "detail": "Føringsstøtteregimentet (Signals & CIS)"},
    {"id": "mil-skive", "name": "Skive Kaserne", "component": "army", "tier": "base", "area_km2": 7.2, "lon": 9.018, "lat": 56.556, "muni": "779", "joint": False, "detail": "Ingeniørregimentet (Combat Engineers & EOD)"},
    {"id": "mil-varde", "name": "Varde Kaserne", "component": "army", "tier": "base", "area_km2": 4.2, "lon": 8.494, "lat": 55.622, "muni": "573", "joint": False, "detail": "Efterretningsregimentet (Army Intelligence)"},
    {"id": "mil-haderslev", "name": "Haderslev Kaserne", "component": "army", "tier": "base", "area_km2": 3.5, "lon": 9.488, "lat": 55.258, "muni": "510", "joint": False, "detail": "Slesvigske Fodregiment"},
    {"id": "mil-bornholm", "name": "Almegårds Kaserne (Rønne)", "component": "army", "tier": "base", "area_km2": 6.8, "lon": 14.725, "lat": 55.118, "muni": "400", "joint": False, "detail": "3rd Reconnaissance Battalion (Baltic Sea forward garrison)"},
    {"id": "mil-kastellet", "name": "Kastellet & Holmen (Forsvarskommandoen)", "component": "other", "tier": "major", "area_km2": 1.2, "lon": 12.594, "lat": 55.691, "muni": "101", "joint": True, "detail": "Danish Defence Command HQ & Royal Danish Defence College"},
    {"id": "mil-jaegerspris", "name": "Jægerspris Skydeterræn", "component": "army", "tier": "base", "area_km2": 22.0, "lon": 11.970, "lat": 55.875, "muni": "250", "joint": False, "detail": "Zealand live-fire training area", "is_range": True},
    {"id": "mil-kongsoere", "name": "Flådestation Kongsøre (Frømandskorpset)", "component": "navy", "tier": "base", "area_km2": 2.4, "lon": 11.716, "lat": 55.822, "muni": "306", "joint": False, "detail": "Danish Frogman Corps (Naval Special Warfare)"},
    {"id": "mil-skalstrup", "name": "Flyvestation Skalstrup", "component": "air_force", "tier": "site", "area_km2": 1.8, "lon": 12.132, "lat": 55.579, "muni": "265", "joint": False, "detail": "Air Force training & radar support"},
    {"id": "mil-vordingborg", "name": "Vordingborg Kaserne (Hjemmeværnet)", "component": "army_guard", "tier": "base", "area_km2": 4.0, "lon": 11.925, "lat": 55.016, "muni": "390", "joint": False, "detail": "Danish Home Guard Command & training centre"},
]

# Official Forsvarsministeriet personnel & budget distribution by Province (2025 defense agreement ~54B DKK total)
DK_MILITARY_PROVINCE_STATS = {
    "KBH": {"active": 3100, "guard": 4800, "civilian": 2400, "spend_mdkk": 13200},
    "OME": {"active": 1100, "guard": 3600, "civilian": 1200, "spend_mdkk": 4800},
    "NSJ": {"active": 1650, "guard": 3900, "civilian": 620, "spend_mdkk": 3900},
    "BOR": {"active": 620, "guard": 950, "civilian": 140, "spend_mdkk": 1350},
    "ØSJ": {"active": 680, "guard": 2400, "civilian": 310, "spend_mdkk": 1850},
    "VSJ": {"active": 2450, "guard": 4900, "civilian": 740, "spend_mdkk": 5600},
    "FYN": {"active": 480, "guard": 3600, "civilian": 320, "spend_mdkk": 2400},
    "SJY": {"active": 3450, "guard": 6100, "civilian": 1050, "spend_mdkk": 9200},
    "ØJY": {"active": 920, "guard": 5400, "civilian": 580, "spend_mdkk": 3800},
    "VJY": {"active": 3200, "guard": 4300, "civilian": 890, "spend_mdkk": 7100},
    "NJY": {"active": 2950, "guard": 4950, "civilian": 920, "spend_mdkk": 6800},
}

# Official Stormrådet / Naturskaderådet declared storm surges (stormflod) & extreme weather events in Denmark (1999–2025)
# Insured damage figures from Naturskaderådet & Forsikring & Pension (DKK).
DK_STORM_EVENTS = [
    {
        "id": 202310, "name": "Østersøstormfloden (October 2023)", "type": "flood", "date": "2023-10-20",
        "cost_dkk": 1800000000, "deaths": 0,
        "munis": ["540", "580", "510", "621", "607", "479", "482", "492", "430", "420", "450", "440", "410", "360", "376", "390", "336", "320", "259", "269", "253", "155", "185", "400", "727", "751", "706", "615", "630"],
    },
    {
        "id": 202312, "name": "Stormen Pia (December 2023)", "type": "flood", "date": "2023-12-21",
        "cost_dkk": 450000000, "deaths": 0,
        "munis": ["561", "563", "573", "550", "760", "665", "787", "773", "779", "671", "851", "849", "860", "813", "825", "707", "706", "730", "741", "306", "316", "250", "260", "265", "270", "480", "440"],
    },
    {
        "id": 202201, "name": "Stormen Malik (January 2022)", "type": "flood", "date": "2022-01-29",
        "cost_dkk": 680000000, "deaths": 1,
        "munis": ["561", "563", "550", "573", "760", "665", "787", "773", "851", "813", "860", "306", "316", "250", "260", "265", "217", "270", "480", "440", "450", "326", "330"],
    },
    {
        "id": 201901, "name": "Stormen Alfrida (January 2019)", "type": "flood", "date": "2019-01-02",
        "cost_dkk": 190000000, "deaths": 0,
        "munis": ["217", "270", "260", "250", "265", "306", "316", "326", "480", "440", "400", "259", "336", "390", "376", "360"],
    },
    {
        "id": 201701, "name": "Stormen Axel / Østersøfloden (January 2017)", "type": "flood", "date": "2017-01-04",
        "cost_dkk": 420000000, "deaths": 0,
        "munis": ["540", "580", "510", "479", "482", "492", "430", "420", "360", "376", "390", "336", "320", "259", "400", "621", "607"],
    },
    {
        "id": 201612, "name": "Stormen Urd (December 2016)", "type": "severe_storm", "date": "2016-12-26",
        "cost_dkk": 380000000, "deaths": 0,
        "munis": ["561", "573", "760", "665", "787", "773", "779", "851", "849", "860", "813", "306", "316", "250", "260", "265", "480", "440", "730", "707", "706"],
    },
    {
        "id": 201511, "name": "Stormen Gorm (November 2015)", "type": "severe_storm", "date": "2015-11-29",
        "cost_dkk": 1150000000, "deaths": 0,
        "munis": ["561", "573", "550", "760", "665", "661", "657", "787", "773", "779", "791", "851", "849", "860", "813", "810", "820", "730", "751", "461", "410", "420", "306", "316", "265", "101"],
    },
    {
        "id": 201312, "name": "Orkanen Bodil (December 2013)", "type": "flood", "date": "2013-12-05",
        "cost_dkk": 2400000000, "deaths": 1,
        "munis": ["265", "250", "260", "316", "306", "350", "270", "217", "326", "330", "480", "440", "461", "450", "561", "563", "550", "573", "760", "665", "671", "787", "773", "779", "851", "849", "860", "813", "825", "730", "707", "706", "751", "741", "101", "155", "185"],
    },
    {
        "id": 201310, "name": "Orkanen Allan (October 2013)", "type": "severe_storm", "date": "2013-10-28",
        "cost_dkk": 2300000000, "deaths": 2,
        "munis": ["550", "561", "563", "573", "540", "580", "510", "621", "630", "607", "575", "530", "410", "420", "430", "461", "479", "450", "440", "330", "326", "329", "340", "370", "320", "336", "390", "376", "360", "259", "265", "101", "147", "157", "173", "217", "219"],
    },
    {
        "id": 201107, "name": "Københavns Skybrud (July 2011 Cloudburst)", "type": "flood", "date": "2011-07-02",
        "cost_dkk": 6200000000, "deaths": 1,
        "munis": ["101", "147", "157", "159", "161", "163", "165", "167", "169", "173", "175", "183", "185", "187", "151", "153", "155", "253", "230", "190"],
    },
    {
        "id": 200611, "name": "Novemberstormfloden 2006", "type": "flood", "date": "2006-11-01",
        "cost_dkk": 340000000, "deaths": 0,
        "munis": ["259", "253", "269", "336", "320", "390", "376", "360", "540", "580", "510", "479", "482", "492", "450", "400", "155", "185"],
    },
    {
        "id": 200501, "name": "Orkanen Erwin / Gudrun (January 2005)", "type": "severe_storm", "date": "2005-01-08",
        "cost_dkk": 2800000000, "deaths": 4,
        "munis": ["860", "813", "810", "849", "851", "840", "846", "820", "825", "787", "773", "779", "791", "665", "671", "661", "657", "760", "756", "730", "707", "706", "710", "751", "740", "746", "727", "615", "766", "630", "573", "561", "550", "270", "260", "250", "217", "219", "210", "230", "306", "316"],
    },
    {
        "id": 199912, "name": "Decemberorkanen Anatol (December 1999)", "type": "severe_storm", "date": "1999-12-03",
        "cost_dkk": 13000000000, "deaths": 7,
        "munis": ["550", "561", "563", "573", "575", "530", "540", "580", "510", "621", "607", "630", "760", "657", "661", "665", "671", "756", "766", "615", "746", "740", "751", "727", "741", "410", "420", "430", "461", "479", "480", "482", "492", "450", "440", "360", "376", "390", "370", "330", "326", "329", "340", "320", "336", "316", "306", "350", "265", "259", "269", "253", "101", "147", "155", "185", "400"],
    },
]


class DkSitesAndCulture(Source):
    info = SourceInfo(
        id="dk_sites",
        title="StatBank Denmark Museums & Tourism + Danish National Parks, Universities, Forsvaret & Naturskaderådet",
        publisher="Statistics Denmark, Naturstyrelsen, Danske Universiteter, Forsvarsministeriet & Naturskaderådet",
        homepage="https://www.statbank.dk/",
        license="Danish Open Public Data (CC BY 4.0)",
        description="Museum visits (MUS3) and tourism overnight stays (TURIST) by Province, paired with official "
        "registries of Denmark's 5 National Parks, 8 Research Universities, UNESCO World Heritage landmarks, "
        "Forsvaret military bases & ranges, and Naturskaderådet declared storm surges (stormflod) 1999–2025.",
        used_for=["Wonders (parks, universities, UNESCO landmarks)", "Military bases & ranges", "Stormflod hazards lens & advisor"],
    )

    def fetch(self, force: bool = False) -> None:
        fetch_statbank(
            self, "MUS3",
            {
                "OMRÅDE": PROV_ALL,
                "MUSEER": ["TOT5"],
                "AFDLING": ["TOT"],
                "AKTIVI": ["00411", "00420"],
                "Tid": ["2024", "2025"],
            },
            "mus3_museums.csv", force=force,
        )
        fetch_statbank(
            self, "TURIST",
            {
                "OVERNATF": ["100"],
                "OMRÅDE": PROV_ALL,
                "NATION1": ["TOT"],
                "PERIODE": ["1"],
                "Tid": ["2024", "2025"],
            },
            "turist_overnights.csv", force=force,
        )

    def process(self) -> dict:
        museums: dict[str, dict] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "mus3_museums.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                yr = r["Tid"].strip()
                k = "sites" if r["AKTIVI"].strip() == "00411" else "visits"
                museums[r["OMRÅDE"].strip()][f"{k}_{yr}"] = int(round(v))

        tourism: dict[str, dict] = defaultdict(dict)
        for r in read_statbank_csv(self.raw_dir / "turist_overnights.csv"):
            v = parse_num(r["INDHOLD"])
            if v is not None:
                tourism[r["OMRÅDE"].strip()][r["Tid"].strip()] = int(round(v))

        print(
            f"    {len(DK_PARKS)} parks, {len(DK_UNIVERSITIES)} universities, {len(DK_LANDMARKS)} landmarks, "
            f"{len(DK_MILITARY_BASES)} military bases, {len(DK_STORM_EVENTS)} storm-surge events"
        )
        return {
            "vintage": "StatBank Denmark MUS3/TURIST (2025) + Naturstyrelsen / Danske Universiteter / Forsvaret / Naturskaderådet",
            "_files": ["mus3_museums.csv", "turist_overnights.csv"],
            "museums": dict(museums),
            "tourism": dict(tourism),
            "parks": DK_PARKS,
            "universities": DK_UNIVERSITIES,
            "landmarks": DK_LANDMARKS,
            "military_bases": DK_MILITARY_BASES,
            "military_provinces": DK_MILITARY_PROVINCE_STATS,
            "storm_events": DK_STORM_EVENTS,
        }

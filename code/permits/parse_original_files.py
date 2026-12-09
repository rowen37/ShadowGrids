#!/usr/bin/env python3
"""Parse every permit source dropped into <repo>/data/raw/permits/ into one unified table.

Output (output/unified/permits_unified.csv), household backup generators only:
    region, county_fips, permit_id, issued_date, address, city, longitude, latitude, description

Design notes
------------
* The source folder is continuously updated: each file is parsed once and its rows are
  cached under output/cache/parser/; re-runs only parse files that are new
  or changed (size/mtime), then rebuild the unified output from cache.  Bump
  PARSER_VERSION to force a full re-parse after changing parsing logic.
* Tabular sources (csv/xlsx/xls/html-table/json) go through a fuzzy header matcher
  that maps column names onto the canonical fields; addresses are composed from
  house/dir/street/suffix parts when no single address column exists.
* known "special layouts" are handled by dedicated adapters:
    - Mendocino.xls report-card label blocks (PERMIT NO./ADDRESS/DATE/DESCRIPTION...)
    - kerncounty-FINALED.pdf  : junk prefix + label blocks (fixes a corrupt header)
    - CityClerk-2016-2026.pdf : Moreno Valley line records (owner/$/APN/permit/date)
    - San Luis Obispo PDF     : column reconstruction from word x-positions
    - Alameda monthly PDFs    : column reconstruction from header word x-positions
    - pdf default             : pdfplumber table extraction -> generic header matcher
    - Mono County .xls        : actually an HTML table -> html parser
* Skipped-with-reason (in manifest + report): Hayward PDFs (report has no work-description
  column, so generators cannot be identified), trinity-generator inquiry.pdf (scanned
  image PDF, needs OCR).
* A source whose region cannot be inferred from its path goes to
  output/permits_unmapped.csv (with a source_file column) instead of the unified file -
  add an entry to SRC_PATTERNS / FIPS dicts and re-run.
* Filtering: rows must mention a generator (GEN_RE; relaxed to Generac/standby/ATS...
  only in files whose own name/sheet already marks them as generator exports), then the
  household screen (screening.household_ok) is applied at assembly time.
* issued_date falls back within a row: issued -> filed/opened/submitted/applied date ->
  year embedded in the permit id (e.g. K2002..., PMT2014-...).  Dates outside
  1995-2027 and Excel serials are normalized; year-only values are kept as "YYYY".
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)                        # project root (ShadowGrid)
sys.path.insert(0, CODE)

import openpyxl
import pandas as pd
import pdfplumber
import pypdf
import xlrd

from screening import household_ok  # household screen, single source of truth

OF = f"{REPO}/data/raw/permits"                      # drop folder, state subfolders (input)
OUTD = f"{REPO}/output"
UNIFIED_DIR = f"{OUTD}/unified"
CACHE = f"{OUTD}/cache/parser"
ROWS_DIR = f"{CACHE}/rows"
MANIFEST = f"{CACHE}/manifest.json"
OUT = f"{UNIFIED_DIR}/permits_unified.csv"
OUT_UNMAPPED = f"{UNIFIED_DIR}/permits_unmapped.csv"
PARSER_VERSION = 6

FIELDS = ["region", "county_fips", "permit_id", "issued_date", "address", "city",
          "longitude", "latitude", "description"]
GEN_RE = re.compile(r"\bgenerators?\b", re.I)
RELAX_RE = re.compile(r"generac|gen-?set|stand-?by|back-?up|transfer switch|transef?r switch|\bats\b", re.I)
MIN_YEAR, MAX_YEAR = 1995, 2027  # sane window for issue dates
DESC_MAX = 500

# ---------------------------------------------------------------- region inference
# (path substring, region, county_fips) - checked in order against the lowercased,
# [-_] -> ' ' normalized relative path. Keep more specific entries first.
SRC_PATTERNS = [
    ("los angeles city", "la_city", "06037"),
    ("los angeles county", "la_county", "06037"),
    ("la electrical", "la_city", "06037"),    # LA city portal exports (electrical)
    ("la mechanical", "la_city", "06037"),    # LA city portal exports (mechanical)
    ("sf building", "san_francisco", "06075"),  # SF building permits portal export
    ("elk grove", "elk_grove", "06067"),
    ("garden grove", "garden_grove", "06059"),
    ("orange activity", "orange_county", "06059"),
    ("orange county", "orange_county", "06059"),
    ("east baton rouge", "east_baton_rouge", "22033"),
    ("new orleans", "new_orleans", "22071"),
    ("miami", "miami_dade", "12086"),
    ("austin", "austin", "48453"),
    ("dallas", "dallas", "48113"),
    ("fortworth", "fort_worth", "48439"),
    ("fort worth", "fort_worth", "48439"),
    ("sanantonio", "san_antonio", "48029"),
    ("san antonio", "san_antonio", "48029"),
    ("sugarland", "sugar_land", "48157"),
    ("sugar land", "sugar_land", "48157"),
    ("philadelphia", "philadelphia", "42101"),
    ("washington county", "washington_pa", "42125"),
    ("lower merion", "lower_merion", "42091"),  # Montgomery PA township (municipality source)
    ("placer", "placer", "06061"),
    ("marin", "marin", "06041"),
    ("el dorado", "el_dorado", "06017"),
    ("sonoma county", "sonoma", "06097"),
    ("santa rosa", "santa_rosa", "06097"),
    ("santa barbara", "santa_barbara", "06083"),
    ("san joaquin", "san_joaquin", "06077"),
    ("sjc request", "san_joaquin", "06077"),
    ("san francisco", "san_francisco", "06075"),
    ("san jose", "san_jose", "06085"),
    ("riverside", "riverside", "06065"),
    ("cityclerk", "moreno_valley", "06065"),  # CityClerk-*.pdf = Moreno Valley report
    ("moreno valley", "moreno_valley", "06065"),
    ("anaheim", "anaheim", "06059"),
    ("amador", "amador", "06005"),
    ("salinas", "salinas", "06053"),
    ("huntington", "huntington_beach", "06059"),
    ("napa", "napa", "06055"),
    ("sierra", "sierra", "06091"),
    ("irvine", "irvine", "06059"),
    ("simi valley", "simi_valley", "06111"),
    ("mendocino", "mendocino", "06045"),
    ("kern", "kern", "06029"),
    ("calaveras", "calaveras", "06009"),
    ("lassen", "lassen", "06035"),
    ("fresno", "fresno", "06019"),
    ("sacramento", "sacramento", "06067"),
    ("modoc", "modoc", "06049"),
    ("san luis obispo", "san_luis_obispo", "06079"),
    ("humboldt", "humboldt", "06023"),
    ("trinity", "trinity", "06105"),
    ("palmdale", "palmdale", "06037"),
    ("colusa", "colusa", "06011"),
    ("hayward", "hayward", "06001"),
    ("berkeley", "berkeley", "06001"),
    ("glenn", "glenn", "06021"),
    ("mono county", "mono", "06051"),
    ("alameda", "alameda", "06001"),
]

# fallback dictionaries for future files: county name (or city) -> (region slug, fips)
CA_COUNTIES = {  # all 58, alphabetical by FIPS
    "Alameda": "06001", "Alpine": "06003", "Amador": "06005", "Butte": "06007",
    "Calaveras": "06009", "Colusa": "06011", "Contra Costa": "06013", "Del Norte": "06015",
    "El Dorado": "06017", "Fresno": "06019", "Glenn": "06021", "Humboldt": "06023",
    "Imperial": "06025", "Inyo": "06027", "Kern": "06029", "Kings": "06031",
    "Lake": "06033", "Lassen": "06035", "Los Angeles": "06037", "Madera": "06039",
    "Marin": "06041", "Mariposa": "06043", "Mendocino": "06045", "Merced": "06047",
    "Modoc": "06049", "Mono": "06051", "Monterey": "06053", "Napa": "06055",
    "Nevada": "06057", "Orange": "06059", "Placer": "06061", "Plumas": "06063",
    "Riverside": "06065", "Sacramento": "06067", "San Benito": "06069", "San Bernardino": "06071",
    "San Diego": "06073", "San Francisco": "06075", "San Joaquin": "06077", "San Luis Obispo": "06079",
    "San Mateo": "06081", "Santa Barbara": "06083", "Santa Clara": "06085", "Santa Cruz": "06087",
    "Shasta": "06089", "Sierra": "06091", "Siskiyou": "06093", "Solano": "06095",
    "Sonoma": "06097", "Stanislaus": "06099", "Sutter": "06101", "Tehama": "06103",
    "Trinity": "06105", "Tulare": "06107", "Tuolumne": "06109", "Ventura": "06111",
    "Yolo": "06113", "Yuba": "06115",
}
CA_CITIES = {  # city -> county fips (for city-named files)
    "salinas": "06053", "santa rosa": "06097", "irvine": "06059", "huntington beach": "06059",
    "anaheim": "06059", "garden grove": "06059", "fullerton": "06059", "moreno valley": "06065",
    "temecula": "06065", "murrieta": "06065", "corona": "06065", "palm springs": "06065",
    "palmdale": "06037", "lancaster": "06037", "long beach": "06037", "torrance": "06037",
    "pasadena": "06037", "glendale": "06037", "burbank": "06037", "pomona": "06037",
    "hayward": "06001", "berkeley": "06001", "fremont": "06001", "livermore": "06001",
    "pleasanton": "06001", "oakland": "06001", "simi valley": "06111", "thousand oaks": "06111",
    "camarillo": "06111", "oxnard": "06111", "ventura": "06111", "san jose": "06085",
    "sunnyvale": "06085", "palo alto": "06085", "santa clara": "06085", "mountain view": "06085",
    "gilroy": "06085", "elk grove": "06067", "rancho cordova": "06067", "folsom": "06067",
    "citrus heights": "06067", "roseville": "06061", "rocklin": "06061", "auburn": "06061",
    "san mateo": "06081", "redwood city": "06081", "daly city": "06081", "concord": "06013",
    "walnut creek": "06013", "antioch": "06013", "richmond": "06013", "fairfield": "06095",
    "vallejo": "06095", "chico": "06007", "redding": "06089", "eureka": "06023",
    "visalia": "06107", "bakersfield": "06029", "stockton": "06077", "modesto": "06099",
    "turlock": "06099", "santa cruz": "06087", "watsonville": "06087", "davis": "06113",
    "merced": "06047", "madera": "06039", "yuba city": "06115", "sonora": "06109",
    "placerville": "06017", "nevada city": "06057", "grass valley": "06057", "jackson": "06005",
    "san andreas": "06009", "hollister": "06069", "santa maria": "06083", "lompoc": "06083",
    "pismo beach": "06079", "atascadero": "06079", "paso robles": "06079",
    "san bernardino": "06071", "hemet": "06065", "victorville": "06071", "hesperia": "06071",
}
NON_CA = {  # counties for the project states PA/FL/LA/TX (explicit-only names excluded)
    "philadelphia": "42101", "montgomery": "42091", "allegheny": "42003", "bucks": "42017",
    "chester": "42029", "delaware": "42045", "lancaster": "42071", "york": "42133",
    "lehigh": "42077", "berks": "42011", "dauphin": "42043", "erie": "42049",
    "lackawanna": "42069", "northampton": "42095",
    "miami dade": "12086", "broward": "12011", "palm beach": "12099", "duval": "12031",
    "hillsborough": "12057",
    "east baton rouge": "22033", "orleans": "22071", "lafayette": "22055", "caddo": "22017",
    "calcasieu": "22019", "st tammany": "22103",
    "travis": "48453", "harris": "48201", "dallas": "48113", "tarrant": "48439",
    "bexar": "48029", "el paso": "48141", "collin": "48085", "denton": "48121",
    "williamson": "48491", "hays": "48209", "fort bend": "48157",
}


def norm_path_key(relpath):
    return re.sub(r"[-_]+", " ", relpath.lower())


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def infer_region(relpath):
    key = norm_path_key(relpath)
    for pat, region, fips in SRC_PATTERNS:
        if pat in key:
            return region, fips
    fallback = sorted(
        [(n.lower(), f) for n, f in CA_COUNTIES.items()]
        + [(c.lower(), f) for c, f in CA_CITIES.items()]
        + [(n.lower(), f) for n, f in NON_CA.items()],
        key=lambda t: -len(t[0]))
    padded = " " + key.replace("/", " / ") + " "
    nospace = key.replace(" ", "")
    for name, fips in fallback:
        if f" {name} " in padded or (len(name) > 5 and name.replace(" ", "") in nospace):
            return slug(name), fips
    return None, None


# ---------------------------------------------------------------- header matching
def norm_header(h):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(h))  # camelCase -> camel Case
    s = re.sub(r"[^a-zA-Z0-9#]+", " ", s).strip().lower()
    return s


P_TYPE = [r"^permit ?type", r"^permit ?sub ?type", r"^sub ?type$|^subtype", r"^record ?type",
          r"^record ?type ?alias", r"^work ?class", r"^workclass", r"^permit ?class",
          r"^com ?or ?res$|^comres$", r"^residential ?(or ?)?commercial|^commercial ?(or ?)?residential",
          r"^use ?type$", r"^use ?desc$|^use ?code$", r"^use ?curr|^use ?proposed", r"^existing ?use$",
          r"^proposed ?use$", r"^project ?type$", r"^occupancy", r"^work ?type$|^worktype",
          r"^folder ?desc", r"^designation$", r"^type$|^type ?of ?work$", r"^application ?type",
          r"^permittypedesc|^permit ?type ?desc", r"^type ?permit$|^permit ?category$"]
P_DESC = [r"description", r"^work ?des", r"^short notes$", r"scope ?of ?work", r"^project$"]
P_EXTRAS = [r"^application ?name$", r"^screen ?cat", r"^note ?\d+$", r"^user ?\d+$"]
P_PID = [r"^permit ?(no\.?|number|num|nbr|#|id)", r"^permit.*\b(number|no\.?)$",
         r"^record ?(id|no\.?|number|num|#)",
         r"^(case|folder|file) ?number", r"^application ?number", r"^old permit #"]
P_ISSUED = [r"^issued ?date$|^issue ?date$|^issued$|^issuedate$|^issueddate$|^date issued$",
            r"^permit ?issu", r"^issuance ?date$|^issuance date$"]
P_ISSUED_FB = [r"^filed ?date$|^file ?date$", r"^open(ed)? ?date$|^opened$|^date opened$",
               r"^date submitted$|^submittal ?date$", r"^in ?date$", r"^applied$|^applied ?date$",
               r"^permit ?applied$", r"^apply ?date$|^date applied$", r"^application ?date$|^application ?submitted$",
               r"^received$", r"^permit ?date$", r"^submitted ?date$|^last submitted$"]
P_CITY = [r"city"]  # guarded below
P_ADDR = [r"^address$", r"^address1$", r"address", r"\baddr\b", r"^original ?address1?$",
          r"^(permit|project) ?location$", r"^location$"]
P_PARTS = {"house": [r"^#$", r"^house ?no\.?$|^house ?number$", r"^street ?number$|^street ?num$",
                     r"^streetno$|^housenumber$"],
           "frac": [r"^frac$"],
           "dir": [r"^dir$|^direction$|^street ?direction$|^dir ?prefix$"],
           "street": [r"^street$|^street ?name$"],
           "suffix": [r"^suffix$|^street ?type$|^street ?suffix$|^sfx$|^street ?sfx$"],
           "sfxdir": [r"^sfx ?dir$|^suffix ?dir$"],
           "unit": [r"^unit$|^unit ?no\.?$|^unit ?number$"]}
P_LON = [r"^lon$|^long$|^longitude$"]
P_LAT = [r"^lat$|^latitude$"]
P_GEOM = [r"^geolocation$|^geo_location$"]
P_WKB = [r"^the ?geom$|^geom$"]
P_APN = [r"^apn", r"^parcel( |$)|^parcel$", r"^assessor", r"^folio", r"^main ?ain", r"^pin",
         r"^gis ?apn"]

ADDR_GUARD = re.compile(r"contractor|owner|lp |business|mailing|email|applicant", re.I)
CITY_GUARD = re.compile(r"contractor|owner|lp |business|mailing|applicant", re.I)

# per-source column overrides: path substring -> {field: header substring | None | list}
# fields: permit_id, issued, address, city, desc(list=extra descs), extras(list),
#         tag(list), apn, parts(dict), screen(list: columns used ONLY for the generator
#         screen, not written into the output description), numfix_address(bool)
SRC_OVERRIDES = [
    ("washington county", {  # Washington County PA export (muse)
        "issued": "permdt",
        "extras": ["note1", "note2", "note3", "user22", "user23"],
        "apn": "par"}),
    ("placer active", {  # Placer active-building export: mangled ArcGIS headers
        "permit_id": "b1", "desc": ["des"], "address": "add", "tag": ["sco", "sta"],
        "apn": "apn", "numfix_address": True}),
    ("garden grove", {"address": None, "parts": {"house": "address", "street": "street"}}),
    ("fresnocounty generator installations", {"address": "folder name"}),
    ("sanjose", {  # generator context only in the full-text index column
        "screen": ["full text"]}),
]


def hdr_match(norm, patterns):
    return any(re.search(p, norm) for p in patterns)


def find_col(headers_norm, sub):
    """first column index whose normalized header contains *sub* (override helper)."""
    for i, h in enumerate(headers_norm):
        if sub in h:
            return i
    return None


def match_columns(headers):
    """map canonical field names onto column indices for one table"""
    norm = [norm_header(h) for h in headers]
    used = set()
    m = {"tag": [], "desc": [], "extras": [], "issued_fb": [], "parts": {}}

    def claim(patterns, guard=None):
        for pat in patterns:  # pattern priority, then column order
            for i, h in enumerate(norm):
                if i in used or not h:
                    continue
                if re.search(pat, h) and (guard is None or not guard.search(h)):
                    used.add(i)
                    return i
        return None

    for _ in range(6):  # up to 6 type-ish columns
        i = claim(P_TYPE)
        if i is None:
            break
        m["tag"].append(i)
    for _ in range(4):
        i = claim(P_DESC)
        if i is None:
            break
        m["desc"].append(i)
    for _ in range(4):
        i = claim(P_EXTRAS)
        if i is None:
            break
        m["extras"].append(i)
    m["permit_id"] = claim(P_PID)
    m["issued"] = claim(P_ISSUED)
    for _ in range(3):
        i = claim(P_ISSUED_FB)
        if i is None:
            break
        m["issued_fb"].append(i)
    m["city"] = claim(P_CITY, CITY_GUARD)
    m["address"] = claim(P_ADDR, ADDR_GUARD)
    for part, pats in P_PARTS.items():
        m["parts"][part] = claim(pats)
    m["lon"] = claim(P_LON)
    m["lat"] = claim(P_LAT)
    m["geoloc"] = claim(P_GEOM)
    m["wkb"] = claim(P_WKB)
    m["apn"] = claim(P_APN)

    # bare "#" becomes the permit id only when nothing else claimed it (Washington PA)
    if m["permit_id"] is None and m["parts"].get("house") is not None:
        m["permit_id"] = m["parts"].pop("house")
    return m


def apply_overrides(relpath, m, headers):
    norm = [norm_header(h) for h in headers]
    m.setdefault("screen", [])
    for key, ov in SRC_OVERRIDES:
        if key in norm_path_key(relpath):
            for field, val in ov.items():
                if field == "parts":
                    for part, sub in val.items():
                        if sub is not None:
                            m["parts"][part] = find_col(norm, sub)
                elif field == "numfix_address":
                    m["_numfix_address"] = bool(val)
                elif isinstance(val, list):
                    for sub in val:
                        i = find_col(norm, sub)
                        if i is not None:
                            m[field].append(i)
                elif val is None:
                    m[field] = None
                elif isinstance(val, str):
                    i = find_col(norm, val)
                    if i is not None:
                        if isinstance(m.get(field), list):
                            m[field].append(i)
                        else:
                            m[field] = i
            break
    return m


# ---------------------------------------------------------------- value cleanup
def num_to_str(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def clean(v):
    """cell value -> tidy string ('' for blanks/None/NaN)"""
    if v is None:
        return ""
    if isinstance(v, bool):
        return ""
    if isinstance(v, float) and v != v:  # NaN
        return ""
    s = num_to_str(v) if isinstance(v, (int, float)) else str(v)
    s = s.replace("_x000D_", " ").replace("\r", " ").replace("\n", " ")
    s = re.sub(r"\s+", " ", s).strip()
    if s.lower() in ("none", "null", "nan", "n/a", "nat", "undefined"):
        return ""
    return s


def norm_date(v, datemode=0):
    """-> 'YYYY-MM-DD' | 'YYYY' (year-only) | ''"""
    if v is None or v == "":
        return ""
    if isinstance(v, pd.Timestamp):
        v = v.to_pydatetime()
    if hasattr(v, "strftime"):  # datetime/date
        if MIN_YEAR <= v.year <= MAX_YEAR:
            return v.strftime("%Y-%m-%d")
        return ""
    if isinstance(v, (int, float)):
        x = float(v)
        if 30000 <= x <= 60000:  # excel serial
            try:
                return norm_date(xlrd.xldate_as_datetime(x, datemode))
            except Exception:
                return ""
        if 1e12 <= x < 3e12:  # epoch ms
            return norm_date(pd.to_datetime(x, unit="ms"))
        if 1e9 <= x < 3e9:  # epoch s
            return norm_date(pd.to_datetime(x, unit="s"))
        return ""
    s = clean(v)
    if not s:
        return ""
    m4 = re.match(r"^((?:19|20)\d{2})$", s)
    if m4:
        y = int(m4.group(1))
        return s if MIN_YEAR <= y <= MAX_YEAR else ""
    if re.fullmatch(r"\d{4,6}(\.\d+)?", s):  # excel serial as string
        x = float(s)
        if 30000 <= x <= 60000:
            try:
                return norm_date(xlrd.xldate_as_datetime(x, datemode))
            except Exception:
                return ""
        return ""
    if re.fullmatch(r"\d{13}", s):  # epoch ms as string
        return norm_date(pd.to_datetime(int(s), unit="ms"))
    if re.fullmatch(r"\d{10}", s):  # epoch s as string
        return norm_date(pd.to_datetime(int(s), unit="s"))
    s = s.split(" UTC")[0].strip()
    try:
        d = pd.to_datetime(s, errors="coerce")
    except Exception:
        return ""
    if pd.isna(d):
        return ""
    d = d.to_pydatetime()
    if not (MIN_YEAR <= d.year <= MAX_YEAR):
        return ""
    return d.strftime("%Y-%m-%d")


YEAR_IN_ID4 = re.compile(r"((?:19|20)\d{2})")
YEAR_IN_ID2 = re.compile(r"^[A-Z]{0,4}(\d{2})[-_]")


def year_from_pid(pid):
    if not pid:
        return ""
    m = YEAR_IN_ID4.search(pid)
    if m and MIN_YEAR <= int(m.group(1)) <= MAX_YEAR:
        return m.group(1)
    m = YEAR_IN_ID2.match(pid)
    if m:
        yy = int(m.group(1))
        y = 2000 + yy if yy <= (MAX_YEAR - 2000) else 1900 + yy
        if MIN_YEAR <= y <= MAX_YEAR:
            return str(y)
    return ""


NUMFIX = re.compile(r"^([\d,]+)(?:\.\d+)?\s+")


def norm_lonlat(lon, lat):
    out = ["", ""]
    for i, v in enumerate((lon, lat)):
        if v in ("", None):
            continue
        try:
            f = float(v)
        except ValueError:
            continue
        if (i == 0 and (-180 < f < 180)) or (i == 1 and (-90 < f < 90)):
            out[i] = repr(f)
    if out[0] in ("0.0", "0") and out[1] in ("0.0", "0"):
        out = ["", ""]
    return out


def parse_geom_wkb(hexs):
    try:
        from shapely import wkb as _wkb
        g = _wkb.loads(bytes.fromhex(hexs))
        return repr(g.x), repr(g.y)
    except Exception:
        return "", ""


def parse_geolocation(s):
    m = re.search(r"POINT\s*\(\s*(-?\d+\.?\d*)\s+(-?\d+\.?\d*)\s*\)", s or "")
    return (m.group(1), m.group(2)) if m else ("", "")


def build_row(region, fips, pid, issued, addr, city, lon, lat, desc, apn="", numfix=False,
              prefiltered=False, screen_extra=""):
    pid = clean(pid)
    addr = clean(addr)
    if numfix and addr:
        addr = NUMFIX.sub(lambda mm: mm.group(1).replace(",", "") + " ", addr)
    city = clean(city)
    desc = clean(desc)[:DESC_MAX]
    screen_text = (desc + " " + clean(screen_extra)).strip()
    if not (GEN_RE.search(screen_text) or (prefiltered and RELAX_RE.search(screen_text))):
        return None
    if not pid and not addr:
        return None
    date = norm_date(issued)
    if not date:
        date = year_from_pid(pid)
    lon, lat = norm_lonlat(lon, lat)
    return dict(region=region, county_fips=fips, permit_id=pid, issued_date=date,
                address=addr, city=city, longitude=lon, latitude=lat, description=desc,
                _apn=clean(apn))


def assemble_desc(m, row):
    """[tag] description-text extras, joined per project convention."""
    tags = []
    for i in m["tag"]:
        v = clean(row[i]) if i < len(row) else ""
        if not v:
            continue
        if v.upper() in ("C", "COM", "COMM"):
            v = "Commercial"
        elif v.upper() in ("R", "RES"):
            v = "Residential"
        tags.append(v.upper())
    parts = []
    for i in m["desc"] + m["extras"]:
        v = clean(row[i]) if i < len(row) else ""
        if v:
            parts.append(v)
    desc = " ".join(parts)
    return (f"[{'/'.join(t for t in tags if t)}] {desc}" if tags else desc), parts


def getv(m, row, key, fallback_keys=()):
    for k in [key] + list(fallback_keys):
        i = m.get(k)
        if i is None:
            continue
        for ii in (i if isinstance(i, list) else [i]):
            if ii < len(row):
                v = clean(row[ii])
                if v:
                    return v
    return ""


def tabular_rows(region, fips, m, rows, prefiltered, numfix=False):
    """generic header-mapped rows -> canonical row dicts (already generator-filtered)"""
    out = []
    for r in rows:
        r = list(r)
        desc, _ = assemble_desc(m, r)
        pid = getv(m, r, "permit_id")
        issued = getv(m, r, "issued", ["issued_fb"])
        addr = getv(m, r, "address")
        if not addr:
            parts = []
            for part in ("house", "frac", "dir", "street", "suffix", "sfxdir", "unit"):
                i = m["parts"].get(part)
                if i is not None and i < len(r):
                    v = clean(r[i])
                    if v:
                        parts.append(v)
            addr = " ".join(parts)
        city = getv(m, r, "city")
        lon = getv(m, r, "lon")
        lat = getv(m, r, "lat")
        if not lon or not lat:
            gi = m.get("wkb")
            if gi is not None and gi < len(r) and clean(r[gi]):
                lon, lat = parse_geom_wkb(clean(r[gi]))
            else:
                gi = m.get("geoloc")
                if gi is not None and gi < len(r) and clean(r[gi]):
                    lon, lat = parse_geolocation(clean(r[gi]))
        apn = getv(m, r, "apn")
        screen_extra = " ".join(clean(r[i]) for i in m.get("screen", []) if i < len(r))
        row = build_row(region, fips, pid, issued, addr, city, lon, lat, desc, apn=apn,
                        numfix=numfix, prefiltered=prefiltered, screen_extra=screen_extra)
        if row:
            out.append(row)
    return out


# ---------------------------------------------------------------- header-row detection
def header_score(row):
    n = 0
    for c in row:
        h = norm_header(c)
        if not h:
            continue
        if any(hdr_match(h, pats) for pats in (P_TYPE, P_DESC, P_PID, P_ISSUED, P_ADDR, P_CITY)):
            n += 1
    return n


def find_header(rows, scan=25):
    best, best_i = 0, None
    for i, r in enumerate(rows[:scan]):
        s = header_score(r)
        if s >= 2 and s > best:
            best, best_i = s, i
    return best_i


# ---------------------------------------------------------------- file handlers
def read_csv_rows(path):
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(path, dtype=str, sep=None, engine="python", encoding=enc,
                             keep_default_na=False)
            return [list(df.columns)] + df.astype(str).values.tolist()
        except UnicodeDecodeError:
            continue
    raise IOError(f"cannot decode {path}")


def read_xlsx_rows(path):
    wb = openpyxl.load_workbook(path, read_only=True)
    for sn in wb.sheetnames:
        ws = wb[sn]
        yield sn, [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()


def read_xls_rows(path):
    wb = xlrd.open_workbook(path, on_demand=True)
    for sn in wb.sheet_names():
        sh = wb.sheet_by_name(sn)
        yield sn, [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)], wb.datemode
        wb.unload_sheet(sn)


HTML_CELL = re.compile(r"<t[hd][^>]*>(.*?)</t[hd]>", re.S | re.I)
HTML_ROW = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)


def read_html_table_rows(path):
    import html as _html
    with open(path, encoding="ISO-8859-1", errors="replace") as f:
        doc = f.read()
    out = []
    for rm in HTML_ROW.finditer(doc):
        cells = [re.sub(r"<[^>]+>", " ", _html.unescape(c)) for c in HTML_CELL.findall(rm.group(1))]
        cells = [re.sub(r"\s+", " ", c).strip() for c in cells]
        out.append(cells)
    return out


def flatten_json(d):
    """list-of-dicts (unwrapping a single 'attributes' wrapper) or dict-of-list -> rows of dicts"""
    if isinstance(d, dict):
        for v in d.values():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                d = v
                break
        else:
            return []
    rows = []
    for it in d:
        if isinstance(it, dict) and list(it.keys()) == ["attributes"] or (
                isinstance(it, dict) and "attributes" in it and len(it) == 1):
            it = it["attributes"]
        if isinstance(it, dict):
            rows.append(it)
    return rows


# ---------------------------------------------------------------- Mendocino label blocks
BLK_LABELS = {"PERMIT NO.", "ADDRESS", "CITY", "DATE", "DESCRIPTION", "USE TYPE", "STATUS",
              "OWNER", "CONTRACTOR", "FEES", "PAID", "APN", "PERMIT", "SUBTYPE", "JOB VALUE",
              "Code", "SQ FT"}


def is_block_sheet(rows):
    n = 0
    for r in rows[:2000]:
        vals = {str(c).strip() for c in r}
        if "PERMIT NO." in vals:
            n += 1
            if n >= 3:
                return True
    return False


def block_starts(rows):
    return [i for i, r in enumerate(rows)
            if "PERMIT NO." in {str(c).strip() for c in r}]


def labeled_value(block, label):
    """value in the first row containing *label*, as the next non-empty cell right of it"""
    for row in block:
        vals = [str(c).strip() for c in row]
        if label in vals:
            i = vals.index(label)
            for v in vals[i + 1:]:
                if v:
                    return v
            return ""
    return ""


def block_description(block):
    """DESCRIPTION label value + continuation rows without known labels"""
    parts = []
    for bi, row in enumerate(block):
        vals = [str(c).strip() for c in row]
        if "DESCRIPTION" in vals:
            i = vals.index("DESCRIPTION")
            parts += [v for v in vals[i + 1:] if v]
        elif bi and parts and not any(v in BLK_LABELS for v in vals):
            parts += [v for v in vals if v and len(v) > 3]
    return " ".join(parts)


def parse_label_blocks(region, fips, rows, datemode, prefiltered):
    starts = block_starts(rows)
    out = []
    for bi, r0 in enumerate(starts):
        r1 = starts[bi + 1] if bi + 1 < len(starts) else len(rows)
        block = rows[r0:r1]
        if not block:
            continue
        use_type = labeled_value(block, "USE TYPE")
        desc = block_description(block)
        full = f"[{use_type.upper()}] {desc}".strip()
        date = norm_date(labeled_value(block, "DATE"), datemode)  # DATE cell = excel serial
        row = build_row(region, fips,
                        pid=labeled_value(block, "PERMIT NO."),
                        issued=date,
                        addr=labeled_value(block, "ADDRESS"),
                        city=labeled_value(block, "CITY"),
                        lon="", lat="", desc=full,
                        apn=labeled_value(block, "APN"), prefiltered=prefiltered)
        if row:
            out.append(row)
    return out


# ---------------------------------------------------------------- PDF adapters
def fix_kern(path):
    with open(path, "rb") as f:
        data = f.read()
    i = data.find(b"%PDF")
    fixed = "/tmp/_kern_fixed.pdf"
    with open(fixed, "wb") as f:
        f.write(data[i:] if i > 0 else data)
    return fixed


KERN_LABEL = re.compile(r"^(Permits|Parcel|Site Address|Description|Owner|Applicant|"
                        r"Contractor|Bldgs|Valuation|Occupancy|Type|Sq\. Feet|Inspector Area):?\s*(.*)$")


def parse_kern_pdf(path, region, fips, prefiltered):
    reader = pypdf.PdfReader(fix_kern(path))
    out = []
    cur = None
    for page in reader.pages:
        for line in (page.extract_text() or "").splitlines():
            m = KERN_LABEL.match(line.strip())
            if m:
                lbl, val = m.group(1), m.group(2).strip()
                if lbl == "Permits":
                    if cur:
                        out.append(cur)
                    # e.g. "K200201579 Type: Residential Accessory Occupancy: 999"
                    t = re.match(r"(\S+)\s*Type:\s*(.*?)(?:\s*Occupancy:\s*(\S+))?$", val)
                    if t:
                        cur = {"pid": t.group(1), "type": (t.group(2) or "").strip(), "desc": ""}
                    else:
                        cur = {"pid": val, "type": "", "desc": ""}
                elif cur is not None:
                    if lbl == "Site Address":
                        cur["addr"] = re.split(r"\s+Inspector Area:", val)[0].strip(" ,")
                    elif lbl == "Type":
                        cur["type"] = re.split(r"\s*Occupancy:", val)[0].strip()
                    elif lbl == "Description":
                        cur["desc"] = val
                    # Owner/Applicant/Contractor/Bldgs/Valuation/Parcel ignored
            elif cur is not None and cur["desc"] and line.strip():
                cur["desc"] += " " + line.strip()  # wrapped description line
    if cur:
        out.append(cur)
    rows = []
    for rec in out:
        # pypdf can interleave the Type/Occupancy fields into wrapped description text
        desc = re.sub(r"\s*Type:\s+.*?(?:Occupancy:\s*\S+)?\s*$", "", rec["desc"]).strip()
        tag = f"[{rec['type'].upper()}] " if rec["type"] else ""
        rows.append(build_row(region, fips, rec["pid"], "", rec.get("addr", ""), "", "", "",
                              tag + desc, prefiltered=prefiltered))
    return [r for r in rows if r]


MV_RECPAT = re.compile(
    r"^(?P<tail>.*?)\s*\$[\d,]+(?:\.\d+)?\s+(?P<addr>.+?)\s+(?P<apn>\d{6,11})\s+"
    r"(?P<pid>[A-Z]{1,5}\d{2}-\d{3,6}|[A-Z]\d{6,8})\s+(?P<date>\d{1,2}/\d{1,2}/\d{4})\s*$")
MV_FOOTER = re.compile(r"\d{1,2}/\d{1,2}/\d{4} www\.moval\.org|Page \d+ of \d+")
MV_HDR = ["city of moreno valley", "building & safety", "monthly permits issued report",
          "reporting period between"]


def parse_moreno_valley_pdf(path, region, fips, prefiltered):
    reader = pypdf.PdfReader(path)
    section = ""
    buf = []
    records = []
    for page in reader.pages:
        lines = (page.extract_text() or "").splitlines()
        if lines and lines[0].strip().lower().startswith(MV_HDR[0]):
            # page header: 4 fixed lines + section + column-header line
            if len(lines) > 5 and lines[4].strip() and "record no" not in lines[4].lower():
                section = lines[4].strip()
            lines = lines[5:]
        for ln in lines:
            if MV_FOOTER.search(ln) or "www.moval.org" in ln:
                continue
            if "record no" in ln.lower() and "issued date" in ln.lower():
                continue  # repeated column header
            if ln.strip():
                buf.append(ln.strip())
            m = MV_RECPAT.match(ln.strip())
            if m:
                desc = " ".join(buf).strip()
                if m.group("tail"):
                    desc = (desc + " " + m.group("tail")).strip()
                tag = f"[{section.upper()}]" if section else ""
                records.append(build_row(
                    region, fips, m.group("pid"), m.group("date"), m.group("addr"), "",
                    "", "", f"{tag} {desc}".strip(), apn=m.group("apn"),
                    prefiltered=prefiltered))
                buf = []
    return [r for r in records if r]


# SLO fixed x-bands (landscape report without column headers)
# x<135 permit-id | 135-200 record name | 200-415 dates/district | 415-566 occupancy/
# type/status | 566-633 street | 633-690 city+zip | >=690 fire/hazard columns
# Records start either at their Residential/Commercial occupancy word, or - for
# records without one (e.g. RENW) - at their permit-id token, unless the current
# record started less than 28pt earlier (the id then belongs to it).
SLO_ID_TOKEN = re.compile(r"^[A-Z][A-Z-]*\d{4}-?\d{0,5}$")
SLO_STATUS_TOKENS = {"SUBMITTED", "FINALED", "ISSUED", "APPROVED", "EXPIRED", "REVIEW",
                     "POTENTIAL", "REVOKED", "CANCELLED", "WITHDRAWN"}
SLO_BANDS = ((135, "id"), (200, "name"), (415, "mid"), (566, "types"),
             (633, "street"), (690, "city"))


def slo_band(x):
    for cut, band in SLO_BANDS:
        if x < cut:
            return band
    return "haz"


def parse_slo_pdf(path, region, fips, prefiltered):
    out = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words()
            recs = []
            cur = None

            def start_rec(occ=""):
                nonlocal cur
                if cur:
                    recs.append(cur)
                cur = {b: [] for b in ("id", "name", "mid", "types", "street", "city", "haz")}
                cur["_occ"] = occ
                cur["_top"] = None
                cur["_id_seen"] = False

            for w in sorted(words, key=lambda w: (round(w["top"] / 3), w["x0"])):
                x, txt, top = w["x0"], w["text"], w["top"]
                band = slo_band(x)
                new_rec = False
                if band == "types" and txt in ("Residential", "Commercial") and 415 <= x < 475:
                    new_rec = True
                    occ = txt
                elif (band == "id" and SLO_ID_TOKEN.match(txt) and txt.upper() not in
                      SLO_STATUS_TOKENS and cur is not None and not cur["_id_seen"]
                      and cur["_top"] is not None and top - cur["_top"] > 28):
                    new_rec = True
                    occ = ""
                elif cur is None and band == "id" and SLO_ID_TOKEN.match(txt):
                    new_rec = True
                    occ = ""
                if new_rec:
                    start_rec(occ)
                if cur is not None:
                    if cur["_top"] is None:
                        cur["_top"] = top
                    if band == "id" and SLO_ID_TOKEN.match(txt):
                        cur["_id_seen"] = True
                    cur[band].append(txt)
            if cur:
                recs.append(cur)
            for rec in recs:
                idtxt = " ".join(rec["id"])
                m = re.search(r"((?:[A-Z]{2,4}-)?[A-Z]{2,5}\d{4})-\s?(\d{4,5})", idtxt)
                pid = re.sub(r"\s+", "", f"{m.group(1)}-{m.group(2)}") if m else ""
                name = " ".join(rec["name"])
                types = " ".join(rec["types"])
                status = " ".join(t for t in types.split() if t.upper() in SLO_STATUS_TOKENS)
                street = " ".join(rec["street"])
                # records without an occupancy word (RENW/battery installs) leak their
                # top line into the previous record's street band; trim at a second
                # house-number token ("703 AVOCET WAY 1272 11TH ST" -> "703 AVOCET WAY")
                toks = street.split()
                nums = [i for i, t in enumerate(toks) if re.match(r"^\d+[A-Z]?$", t)]
                if len(nums) >= 2:
                    street = " ".join(toks[:nums[1]])
                cityraw = " ".join(rec["city"])
                city = re.split(r",\s*CA\b", cityraw)[0].strip(" ,")
                if not city or re.match(r"^CA\b", city.upper()):
                    city = ""  # band bleed between street and city columns
                desc = f"[{rec.get('_occ', '').upper()}/{status}] {name}".strip()
                if not pid:
                    continue  # split bleed / battery-record junk without a permit id
                out.append(build_row(region, fips, pid, "", street, city, "", "", desc,
                                     prefiltered=prefiltered))
    return [r for r in out if r]


ALAMEDA_HDR_WORDS = {"permit": "pid", "no.": None, "received": "fb", "issued": "issued",
                     "finaled": None, "status": None, "address": "address", "apn": "apn",
                     "permitee": None, "description": "desc", "type": "tag", "of": None,
                     "work": None, "valuation": None}


def parse_alameda_pdf(path, region, fips, prefiltered):
    """x-position bands derived from the header line; one record per permit-number line."""
    with pdfplumber.open(path) as pdf:
        # build band cut points from the page-1 header line; words within 40pt of the
        # previous column start are continuations of the same header (e.g. "Type of Work")
        cuts, fields = [], []
        last_x = None
        for w in sorted(pdf.pages[0].extract_words(), key=lambda w: w["x0"]):
            if not (30 < w["top"] < 48):
                continue
            if last_x is None or w["x0"] - last_x > 30:
                role = ALAMEDA_HDR_WORDS.get(w["text"].lower().strip(".:"), None)
                cuts.append(w["x0"] - 1)
                fields.append(role)
                last_x = w["x0"]
        if not cuts or "pid" not in fields:
            return []
        rows_out = []
        for page in pdf.pages:
            words = sorted(page.extract_words(), key=lambda w: (w["top"], w["x0"]))
            rec = None
            for w in words:
                if w["top"] < 50:  # title + column-header zone
                    continue
                bi = len(cuts) - 1
                while bi > 0 and w["x0"] < cuts[bi]:
                    bi -= 1
                band = fields[bi]
                if band == "pid":
                    if rec:
                        rows_out.append(rec)
                    rec = {f: [] for f in set(fields) if f}
                if rec is not None and band:
                    rec[band].append(w["text"])
            if rec:
                rows_out.append(rec)
        out = []
        for rec in rows_out:
            def join(f):
                return " ".join(rec.get(f) or [])
            desc = f"[{join('tag').upper()}] {join('desc')}".strip()
            out.append(build_row(region, fips, join("pid"), join("issued") or join("fb"),
                                 join("address"), "", "", "", desc, apn=join("apn"),
                                 prefiltered=prefiltered))
        return [r for r in out if r]


def parse_pdf_tables(path, region, fips, prefiltered):
    """default PDF adapter: pdfplumber table extraction + generic header mapping"""
    tables = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for tbl in page.extract_tables() or []:
                if not tbl:
                    continue
                hdr = tbl[0]
                if header_score(hdr) >= 2:
                    tables.append(tbl)
    if not tables:
        return []
    first = tables[0][0]
    m = match_columns(first)
    m = apply_overrides(os.path.basename(path), m, first)
    rows = []
    for tbl in tables:
        for r in tbl[1:]:
            if any(clean(c) for c in r):
                rows.append(r)
    return tabular_rows(region, fips, m, rows, prefiltered)


def parse_pdf(path, relpath, region, fips, prefiltered):
    key = norm_path_key(relpath)
    if "hayward" in key:
        return [], "unsupported: report has no work-description column (cannot identify generators)"
    if "trinity" in key:
        return [], "unsupported: scanned image PDF (needs OCR)"
    if "kern" in key:
        return parse_kern_pdf(path, region, fips, prefiltered), "ok"
    if "cityclerk" in key:
        return parse_moreno_valley_pdf(path, region, fips, prefiltered), "ok"
    if "san luis obispo" in key:
        return parse_slo_pdf(path, region, fips, prefiltered), "ok"
    if "alameda" in key:
        return parse_alameda_pdf(path, region, fips, prefiltered), "ok"
    rows = parse_pdf_tables(path, region, fips, prefiltered)
    if rows:
        return rows, "ok"
    return [], "unsupported: no parsable tables found (add a PDF adapter in parse_pdf)"


# ---------------------------------------------------------------- per-file dispatch
EXTS = (".csv", ".xlsx", ".xls", ".json", ".pdf")


def is_prefiltered(relpath, sheetname=""):
    hay = norm_path_key(relpath + " " + sheetname)
    return bool(re.search(r"\bgenerators?\b", hay))


def alameda_original_dup(relpath):
    """AC 2024 06 '... (Original).xls' has a corrected sibling; skip the (Original) copy."""
    if "(original)" not in norm_path_key(relpath):
        return False
    base = os.path.basename(relpath)
    sib = os.path.dirname(relpath)
    canon = norm_path_key(base).replace("(original)", "").replace("correct", "").strip(" .")
    for f in os.listdir(os.path.join(OF, sib)):
        if f == base:
            continue
        c2 = norm_path_key(f).replace("(original)", "").replace("correct", "").strip(" .")
        if c2 == canon and "(original)" not in norm_path_key(f):
            return True
    return False


def parse_file(path, relpath):
    region, fips = infer_region(relpath)
    ext = os.path.splitext(path)[1].lower()
    if alameda_original_dup(relpath):
        return [], "skip: duplicate of corrected Alameda monthly report"
    try:
        if ext == ".pdf":
            rows, status = parse_pdf(path, relpath, region or "", fips or "",
                                     is_prefiltered(relpath))
            return rows, status
        if ext == ".csv":
            table = read_csv_rows(path)
            hi = find_header(table)
            if hi is None and any(k in norm_path_key(relpath) for k, _ in SRC_OVERRIDES):
                hi = 0  # mangled headers known via per-source overrides
            if hi is None:
                return [], "unsupported: no header row found"
            m = apply_overrides(relpath, match_columns(table[hi]), table[hi])
            return tabular_rows(region or "", fips or "", m, table[hi + 1:],
                                is_prefiltered(relpath),
                                m.get("_numfix_address", False)), "ok"
        if ext == ".json":
            with open(path) as f:
                d = json.load(f)
            recs = flatten_json(d)
            if not recs:
                return [], "unsupported: no list-of-records found"
            hdr = list(recs[0].keys())
            m = apply_overrides(relpath, match_columns(hdr), hdr)
            rows = [[rec.get(k) for k in hdr] for rec in recs]
            return tabular_rows(region or "", fips or "", m, rows, is_prefiltered(relpath)), "ok"
        if ext == ".xlsx":
            all_rows = []
            for sn, table in read_xlsx_rows(path):
                all_rows += sheet_rows(region, fips, relpath, sn, table, 0)
            return all_rows, "ok"
        if ext == ".xls":
            with open(path, "rb") as f:
                if f.read(8).lstrip().startswith(b"<"):
                    table = read_html_table_rows(path)  # Mono County: HTML disguised as .xls
                    hi = find_header(table)
                    if hi is None:
                        return [], "unsupported: no header row in html table"
                    m = apply_overrides(relpath, match_columns(table[hi]), table[hi])
                    return tabular_rows(region or "", fips or "", m, table[hi + 1:],
                                        is_prefiltered(relpath)), "ok"
            all_rows = []
            for sn, table, datemode in read_xls_rows(path):
                all_rows += sheet_rows(region, fips, relpath, sn, table, datemode)
            return all_rows, "ok"
    except Exception as e:
        return [], f"error: {type(e).__name__}: {e}"
    return [], "unsupported: unknown extension"


def sheet_rows(region, fips, relpath, sheetname, table, datemode):
    if is_block_sheet(table):  # Mendocino-style report-card blocks
        return parse_label_blocks(region or "", fips or "", table, datemode,
                                  is_prefiltered(relpath, sheetname))
    hi = find_header(table)
    if hi is None:
        return []
    m = apply_overrides(relpath, match_columns(table[hi]), table[hi])
    return tabular_rows(region or "", fips or "", m, table[hi + 1:],
                        is_prefiltered(relpath, sheetname), m.get("_numfix_address", False))


# ---------------------------------------------------------------- cache / manifest
def cache_key(relpath):
    return hashlib.sha1(relpath.encode()).hexdigest()


def load_manifest():
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            return json.load(f)
    return {}


def save_manifest(m):
    tmp = MANIFEST + ".tmp"
    with open(tmp, "w") as f:
        json.dump(m, f, indent=1, sort_keys=True)
    os.replace(tmp, MANIFEST)


def scan_files():
    files = []
    for root, dirs, names in os.walk(OF):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for n in sorted(names):
            if n.startswith("."):
                continue
            if os.path.splitext(n)[1].lower() in EXTS:
                files.append(os.path.join(root, n))
    return [os.path.relpath(f, OF) for f in files]


# ---------------------------------------------------------------- assembly
def assemble(manifest):
    all_rows = []
    for rel in sorted(manifest):
        ent = manifest[rel]
        if ent.get("status") != "ok":
            continue
        p = f"{ROWS_DIR}/{cache_key(rel)}.json"
        if not os.path.exists(p):
            continue
        with open(p) as f:
            rows = json.load(f)
        for r in rows:
            r["_src"] = rel
        all_rows.append(rows)
    all_rows = [r for rows in all_rows for r in rows]

    mapped, unmapped = [], []
    for r in all_rows:
        if r.get("region"):
            mapped.append(r)
        else:
            unmapped.append(r)

    # household screen (project-wide single definition)
    kept = [r for r in mapped if household_ok(r["description"], r.get("region", None))]
    screened_out = len(mapped) - len(kept)

    # dedup within region: permit id wins (unless the id itself looks like a street
    # address - some exports put the address there); address-keyed when there is no id
    seen = {}
    deduped = []
    streetword = re.compile(r"\b(boulevard|blvd|street|avenue|ave|road|rd|drive|way|"
                            r"court|ct|lane|highway|hwy|parkway|circle|place|terrace|"
                            r"trail)\b", re.I)
    for r in kept:  # _src ordering = deterministic (sorted relpaths)
        addr_norm = re.sub(r"\s+", " ", r["address"].upper()).strip(" ,")
        pid_norm = r["permit_id"].upper()
        if pid_norm and not streetword.search(pid_norm):
            key = (r["region"], pid_norm)
        elif pid_norm:
            key = (r["region"], pid_norm, addr_norm)
        else:
            key = (r["region"], addr_norm)
        if key in seen:
            continue
        seen[key] = True
        deduped.append(r)

    # la_city: one row per parcel (matches the sweep convention: latest issued per APN)
    la = [r for r in deduped if r["region"] == "la_city" and r.get("_apn")]
    if la:
        la.sort(key=lambda r: (r.get("_apn", ""), r.get("issued_date", "")))
        keep_apn = {}
        for r in la:
            keep_apn[r["_apn"]] = r
        keep_ids = {id(r) for r in keep_apn.values()}
        deduped = [r for r in deduped if r["region"] != "la_city" or not r.get("_apn")
                   or id(r) in keep_ids]

    deduped.sort(key=lambda r: (r["region"], r.get("issued_date", ""), r["permit_id"]))
    df = pd.DataFrame(deduped)
    if len(df):
        df = df[FIELDS]
    else:
        df = pd.DataFrame(columns=FIELDS)
    df.to_csv(OUT, index=False)

    if unmapped:
        udf = pd.DataFrame(unmapped).sort_values("_src")
        udf = udf[FIELDS + ["_src"]].rename(columns={"_src": "source_file"})
        udf.to_csv(OUT_UNMAPPED, index=False)
    elif os.path.exists(OUT_UNMAPPED):
        os.remove(OUT_UNMAPPED)

    return df, screened_out, len(kept) - len(deduped), unmapped


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true", help="re-parse every file (ignore cache)")
    ap.add_argument("--only", help="only (re)parse files whose path contains this substring")
    ap.add_argument("--no-assemble", action="store_true", help="parse only; skip output rebuild")
    args = ap.parse_args()

    os.makedirs(ROWS_DIR, exist_ok=True)
    manifest = load_manifest()
    files = scan_files()

    # drop cache entries for files that no longer exist
    gone = [k for k in manifest if k not in files]
    for k in gone:
        manifest.pop(k, None)
        p = f"{ROWS_DIR}/{cache_key(k)}.json"
        if os.path.exists(p):
            os.remove(p)
    if gone:
        print(f"removed {len(gone)} stale cache entries")

    nparsed = nskipped = 0
    t0 = time.time()
    unknown_ext = []
    for rel in files:
        if args.only and args.only.lower() not in norm_path_key(rel):
            continue
        st = os.stat(os.path.join(OF, rel))
        ent = manifest.get(rel, {})
        if (not args.force and ent.get("v") == PARSER_VERSION
                and ent.get("size") == st.st_size and ent.get("mtime") == int(st.st_mtime)
                and (ent.get("status") or "").startswith(("ok", "unsupported", "skip", "empty"))):
            nskipped += 1
            continue
        region, fips = infer_region(rel)
        rows, status = parse_file(os.path.join(OF, rel), rel)
        with open(f"{ROWS_DIR}/{cache_key(rel)}.json", "w") as f:
            json.dump(rows, f)
        manifest[rel] = dict(size=st.st_size, mtime=int(st.st_mtime), v=PARSER_VERSION,
                             region=region or "", fips=fips or "", rows=len(rows),
                             status=status)
        nparsed += 1
        note = "" if region else "  <-- UNMAPPED REGION"
        print(f"  {rel}: {len(rows)} rows ({status}){note}")
    save_manifest(manifest)
    print(f"\nparsed {nparsed} file(s), {nskipped} unchanged (cached); {time.time()-t0:.0f}s")

    # files present but not parseable by extension
    for root, dirs, names in os.walk(OF):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in names:
            if not n.startswith(".") and os.path.splitext(n)[1].lower() not in EXTS:
                unknown_ext.append(os.path.relpath(os.path.join(root, n), OF))
    if unknown_ext:
        print("WARNING - ignored files (unsupported extension):")
        for f in unknown_ext:
            print(f"  {f}")

    unmapped_files = sorted(r for r, e in manifest.items() if not e.get("region"))
    if unmapped_files:
        print("WARNING - files with unmapped region (rows -> output/unified/permits_unmapped.csv; "
              "add to SRC_PATTERNS):")
        for f in unmapped_files:
            print(f"  {f}")

    if args.no_assemble:
        return
    df, screened_out, dedup_dropped, unmapped_rows = assemble(manifest)
    print(f"\n== {OUT}")
    print(f"rows: {len(df)} (household-screened out: {screened_out}, dedup dropped: "
          f"{dedup_dropped}, unmapped-region rows: {len(unmapped_rows)})")
    if len(df):
        by = df.groupby("region").size().sort_values(ascending=False)
        print(by.to_string())
        yrs = df.issued_date.str[:4]
        yrs = yrs[yrs.str.match(r"\d{4}", na=False)]
        if len(yrs):
            print(f"issued_date years: {yrs.min()} .. {yrs.max()}; "
                  f"rows without year: {len(df) - len(yrs)}")
        print(f"rows with coordinates: {(df.longitude != '').sum()}")
    if unmapped_rows:
        print(f"== {OUT_UNMAPPED}: {len(unmapped_rows)} rows awaiting region mapping")


if __name__ == "__main__":
    main()

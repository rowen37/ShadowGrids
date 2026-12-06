#!/usr/bin/env python3
"""Build dynamic_map/output/permits_CA.csv (California only) from permits_unified.csv.

Output schema (12 columns):
    region, place_name, place_kind, state, county_fips, permit_id, issued_date,
    address, city, longitude, latitude, description

Rules
-----
* CA only: rows whose county_fips starts with "06".  Non-CA rows stay in
  permits_unified.csv (held out for later state-by-state builds).
* place_name / place_kind ("city" | "county") / state are filled on EVERY row from
  REGION_INFO (region slug -> curated place metadata; build fails with a clear
  message if a new region appears).
* city: source column -> parsed from an address tail like "..., KENTFIELD, CA"
  -> "" (county rows still carry their county via place_name).
* coordinates, in priority order:
    1. native coordinates from the source file (kept as-is);
    2. mapcache/coord_reuse.csv (imported once from a previous prepared export,
       e.g. ~/Downloads/ca.csv: census/google/nominatim results);
    3. mapcache/google_geocoded.csv (filled by geocode_google.py);
    4. still empty -> row goes to the geocode queue (mapcache/geocode_queue.csv).
* sort: grouped by place_name (A->Z), within a group by issued_date ascending
  (year-only "YYYY" sorts at the start of its year; undated rows last).

Run `python build_permits_CA.py` after `parse_original_files.py`, and again after
`geocode_google.py` fills its cache.  The first successful run renames any legacy
data/permits_CA.csv to data/permits_CA_legacy.csv.
"""
import argparse
import csv
import os
import re
import sys

import pandas as pd

CODE = os.path.dirname(os.path.abspath(__file__))   # dynamic_map/code
PIPE = os.path.dirname(CODE)                        # dynamic_map
OUTD = f"{PIPE}/output"                             # all pipeline artifacts live here
CACHE = f"{OUTD}/mapcache"
UNIFIED = f"{OUTD}/permits_unified.csv"
OUT = f"{OUTD}/permits_CA.csv"
LEGACY = f"{OUTD}/permits_CA_legacy.csv"
REUSE = f"{CACHE}/coord_reuse.csv"
GOOGLE = f"{CACHE}/google_geocoded.csv"
QUEUE = f"{CACHE}/geocode_queue.csv"
CA_PREPARED_EXPORT = os.path.expanduser("~/Downloads/ca.csv")  # optional import source

FIELDS = ["region", "place_name", "place_kind", "state", "county_fips", "permit_id",
          "issued_date", "address", "city", "longitude", "latitude", "description"]

# region -> (place_name, place_kind)
REGION_INFO = {
    "alameda":           ("Alameda County", "county"),
    "amador":            ("Amador County", "county"),
    "anaheim":           ("Anaheim", "city"),
    "berkeley":          ("Berkeley", "city"),
    "calaveras":         ("Calaveras County", "county"),
    "colusa":            ("Colusa County", "county"),
    "el_dorado":         ("El Dorado County", "county"),
    "elk_grove":         ("Elk Grove", "city"),
    "fresno":            ("Fresno County", "county"),
    "garden_grove":      ("Garden Grove", "city"),
    "glenn":             ("Glenn County", "county"),
    "humboldt":          ("Humboldt County", "county"),
    "huntington_beach":  ("Huntington Beach", "city"),
    "irvine":            ("Irvine", "city"),
    "kern":              ("Kern County", "county"),
    "la_city":           ("Los Angeles", "city"),
    "la_county":         ("Los Angeles County", "county"),
    "lassen":            ("Lassen County", "county"),
    "marin":             ("Marin County", "county"),
    "mendocino":         ("Mendocino County", "county"),
    "modoc":             ("Modoc County", "county"),
    "mono":              ("Mono County", "county"),
    "moreno_valley":     ("Moreno Valley", "city"),
    "napa":              ("Napa County", "county"),
    "orange_county":     ("Orange County", "county"),
    "palmdale":          ("Palmdale", "city"),
    "placer":            ("Placer County", "county"),
    "riverside":         ("Riverside County", "county"),
    "sacramento":        ("Sacramento County", "county"),
    "salinas":           ("Salinas", "city"),
    "san_francisco":     ("San Francisco", "city"),
    "san_joaquin":       ("San Joaquin County", "county"),
    "san_jose":          ("San Jose", "city"),
    "san_luis_obispo":   ("San Luis Obispo County", "county"),
    "santa_barbara":     ("Santa Barbara County", "county"),
    "santa_rosa":        ("Santa Rosa", "city"),
    "sierra":            ("Sierra County", "county"),
    "simi_valley":       ("Simi Valley", "city"),
    "sonoma":            ("Sonoma County", "county"),
}

# old export used a different slug for one region
REGION_ALIASES = {"orange_county": ["orange"]}

STREET_SUFFIXES = {"ST", "STREET", "AVE", "AV", "AVENUE", "RD", "ROAD", "DR", "DRIVE",
                   "BLVD", "BOULEVARD", "LN", "LANE", "CT", "COURT", "WAY", "CIR",
                   "CIRCLE", "PL", "PLACE", "TER", "TERRACE", "HWY", "HIGHWAY",
                   "PKWY", "PARKWAY", "TR", "TRAIL", "ALY", "ALLY"}
CITY_IN_COMMA = re.compile(r",\s*([A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*CA\b")
CITY_NO_COMMA = re.compile(r"([A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*CA\b")
HAS_STATE_TAIL = re.compile(r"\bCA(?:\s*\d{5})?\s*$")
# placeholder addresses: never geocode these (google would return a county-center
# point, which would show up as a fake dot on the map)
JUNK_ADDR = re.compile(r"^\s*0\s+(no address|u |vac|vic\b)|\bno address street\b|"
                       r"\bno street\b|^\s*1\s+unknown\b|^unknown\b|^n/a\b|^see\b|^tbd\b", re.I)


def norm_addr(s):
    return re.sub(r"\s+", " ", str(s).upper()).strip(" ,")


def city_from_address(addr):
    """city from an address tail: '... , KENTFIELD, CA' / 'Rd Garberville, CA'."""
    m = CITY_IN_COMMA.search(addr)
    if m:
        return m.group(1).strip(" ,")
    m = CITY_NO_COMMA.search(addr)
    if not m:
        return ""
    toks = m.group(1).strip(" ,").split()
    city = []
    for t in reversed(toks):
        if t.upper().rstrip(".") in STREET_SUFFIXES or t[0].isdigit():
            break
        city.insert(0, t)
        if len(city) >= 3:
            break
    return " ".join(city) if city else ""


def geocode_query(addr, city, place_name):
    """full query string for the Google geocoder (disambiguated to its county/city)."""
    q = addr.strip(" ,")
    if city and city.upper() not in q.upper():
        q += f", {city}"
    if not HAS_STATE_TAIL.search(q):
        q += f", {place_name}, CA"
    return q


# ---------------------------------------------------------------- reuse cache
def ensure_reuse_cache():
    """one-time import of previously geocoded coordinates (e.g. ~/Downloads/ca.csv,
    an old prepared export with census/google/nominatim results baked in)."""
    if os.path.exists(REUSE):
        return
    if not os.path.exists(CA_PREPARED_EXPORT):
        open(REUSE, "w").close()  # empty cache so we stop looking
        return
    src = pd.read_csv(CA_PREPARED_EXPORT, dtype=str).fillna("")
    src = src[(src.longitude != "") & (src.latitude != "")]
    rows = {}
    for r in src.itertuples():
        reg = getattr(r, "region", "")
        lon, lat = r.longitude, r.latitude
        pid = getattr(r, "permit_id", "")
        if pid:
            rows[f"P:{reg}:{pid.upper()}"] = (lon, lat)
        an = norm_addr(getattr(r, "address", ""))
        if an:
            rows[f"A:{reg}:{an}"] = (lon, lat)
            if any(c.isdigit() for c in an):
                rows.setdefault(f"G:{an}", (lon, lat))
    os.makedirs(CACHE, exist_ok=True)
    with open(REUSE, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "lon", "lat"])
        for k, (lon, lat) in rows.items():
            w.writerow([k, lon, lat])
    print(f"coord_reuse: imported {len(src)} geocoded rows -> {len(rows)} keys")


def load_kv(path, value_cols=2):
    out = {}
    if os.path.exists(path):
        with open(path) as f:
            for row in csv.reader(f):
                if len(row) > value_cols and row[0] != "key":
                    out[row[0]] = tuple(row[1:value_cols + 1])
    return out


def reuse_lookup(reuse, region, pid, addr_n):
    regs = [region] + REGION_ALIASES.get(region, [])
    for reg in regs:
        if pid and f"P:{reg}:{pid.upper()}" in reuse:
            return reuse[f"P:{reg}:{pid.upper()}"]
    for reg in regs:
        if addr_n and f"A:{reg}:{addr_n}" in reuse:
            return reuse[f"A:{reg}:{addr_n}"]
    if addr_n and any(c.isdigit() for c in addr_n) and f"G:{addr_n}" in reuse:
        return reuse[f"G:{addr_n}"]
    return None


# ---------------------------------------------------------------- build
def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args = ap.parse_args()

    uni = pd.read_csv(UNIFIED, dtype=str).fillna("")
    ca = uni[uni.county_fips.str.startswith("06")].copy()
    missing = sorted(set(ca.region) - set(REGION_INFO))
    if missing:
        sys.exit(f"ERROR: CA regions missing from REGION_INFO (add entries): {missing}")

    ensure_reuse_cache()
    reuse = load_kv(REUSE)
    google = load_kv(GOOGLE)

    ca["addr_n"] = ca.address.map(norm_addr)
    ca["q"] = ca.apply(lambda r: geocode_query(r.address, r.city, REGION_INFO[r.region][0])
                       if r.address else "", axis=1)
    ca["q_n"] = ca.q.str.upper().str.replace(r"\s+", " ", regex=True).str.strip(" ,")

    n_native = n_reuse = n_google = n_queue = n_noaddr = n_junk = 0
    lons, lats = [], []
    queue_keys = set()
    queue_rows = []
    for r in ca.itertuples():
        if r.longitude and r.latitude:
            lon, lat, n_native = r.longitude, r.latitude, n_native + 1
        elif JUNK_ADDR.search(r.address):
            lon, lat, n_junk = "", "", n_junk + 1
        else:
            hit = reuse_lookup(reuse, r.region, r.permit_id, r.addr_n)
            if hit:
                lon, lat, n_reuse = hit[0], hit[1], n_reuse + 1
            elif r.q_n and r.q_n in google:
                lon, lat, n_google = google[r.q_n][0], google[r.q_n][1], n_google + 1
            elif r.address:
                lon, lat = "", ""
                n_queue += 1
                if r.q_n not in queue_keys:
                    queue_keys.add(r.q_n)
                    queue_rows.append(dict(region=r.region, place_name=REGION_INFO[r.region][0],
                                           query=r.q))
            else:
                lon, lat, n_noaddr = "", "", n_noaddr + 1
        lons.append(lon)
        lats.append(lat)
    ca["longitude"], ca["latitude"] = lons, lats

    # place metadata + city backfill
    ca["place_name"] = ca.region.map(lambda rg: REGION_INFO[rg][0])
    ca["place_kind"] = ca.region.map(lambda rg: REGION_INFO[rg][1])
    ca["state"] = "CA"
    backfilled = 0
    cities = []
    for r in ca.itertuples():
        if r.city:
            cities.append(r.city)
        else:
            c = city_from_address(r.address)
            backfilled += bool(c)
            cities.append(c)
    ca["city"] = cities

    # sort: place A->Z, then issued_date ascending (undated last, then permit_id)
    ca["_nosort"] = ca.issued_date == ""
    ca = ca.sort_values(
        by=["place_name", "_nosort", "issued_date", "permit_id"],
        kind="mergesort").drop(columns=["_nosort", "addr_n", "q", "q_n"])
    ca = ca[FIELDS]

    # one-time legacy backup
    if os.path.exists(OUT):
        with open(OUT) as f:
            if "source_file" in f.readline():  # old schema
                dest = LEGACY if not os.path.exists(LEGACY) else LEGACY + ".1"
                os.rename(OUT, dest)
                print(f"backed up old permits_CA.csv -> {os.path.basename(dest)}")

    ca.to_csv(OUT, index=False)

    # geocode queue for geocode_google.py
    os.makedirs(CACHE, exist_ok=True)
    with open(QUEUE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["region", "place_name", "query"])
        w.writeheader()
        w.writerows(sorted(queue_rows, key=lambda d: d["query"]))

    # report
    print(f"\n== {OUT}")
    print(f"rows: {len(ca)} | places: {ca.place_name.nunique()}")
    print(f"coords: native {n_native} + reused {n_reuse} + google-cache {n_google} "
          f"= {(ca.longitude != '').sum()} with coordinates ({100*(ca.longitude != '').sum()/max(len(ca),1):.0f}%)")
    print(f"queued for Google: {n_queue} rows / {len(queue_rows)} unique addresses "
          f"(est. ${len(queue_rows)*5/1000:.0f} at $5/1k)")
    print(f"no address (cannot geocode): {n_noaddr} | junk addresses (coords skipped): {n_junk} "
          f"| city backfilled from address tail: {backfilled}")
    yr = ca.issued_date.str.extract(r"^(\d{4})", expand=False)
    print(f"issued years: {yr.dropna().min()} .. {yr.dropna().max()} "
          f"({(yr.astype(float) < 2000).sum()} rows before 2000, kept in file)")
    print("\nper place:")
    for pn, grp in ca.groupby("place_name", sort=True):
        kind = grp.place_kind.iloc[0]
        yrs = grp.issued_date.str.extract(r"^(\d{4})", expand=False).dropna()
        rng = f"{yrs.min()}..{yrs.max()}" if len(yrs) else "n/a"
        withxy = (grp.longitude != "").sum()
        print(f"  {pn + ' (' + kind + ')':44s} {len(grp):6d} rows  {withxy:6d} xy  {rng}")


if __name__ == "__main__":
    main()

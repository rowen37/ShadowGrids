#!/usr/bin/env python3
"""Build output/unified/permits_PA.csv (Pennsylvania only) from permits_unified.csv.

Output schema (12 columns) — same as permit_CA.csv / permits_TX.csv:
    region, place_name, place_kind, state, county_fips, permit_id, issued_date,
    address, city, longitude, latitude, description

Rules (mirrors build_permits_TX.py)
-----------------------------------
* PA only: rows whose county_fips starts with "42".
* place_name / place_kind / state filled on EVERY row from REGION_INFO.
  Lower Merion is a municipality-level source (a township inside Montgomery
  County), so its place_kind is "township" — the only non-city/non-county kind
  in the project; kept explicit rather than silently calling it a city.
* city: source column -> "" (place_name still carries the place on every row).
* coordinates: native coordinates from the recovered file (100% coverage for
  lower_merion); google cache lookup as fallback; remaining -> queue file.
* sort: place_name (A->Z), then issued_date ascending, undated last.

Run `python build_permits_PA.py` after `parse_original_files.py`.
"""
import argparse
import os
import re
import sys

import pandas as pd

from permit_common import geocode_query, load_kv, norm_addr  # shared with CA/TX pipelines

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)
UNIFIED_DIR = f"{REPO}/output/unified"
CACHE = f"{REPO}/output/map/cache"
UNIFIED = f"{UNIFIED_DIR}/permits_unified.csv"
OUT = f"{UNIFIED_DIR}/permits_PA.csv"
GOOGLE = f"{CACHE}/google_geocoded.csv"
QUEUE = f"{CACHE}/geocode_queue_pa.csv"

FIELDS = ["region", "place_name", "place_kind", "state", "county_fips", "permit_id",
          "issued_date", "address", "city", "longitude", "latitude", "description"]

# region -> (place_name, place_kind)
REGION_INFO = {
    "philadelphia":  ("Philadelphia", "city"),
    "washington_pa": ("Washington County", "county"),
    "lower_merion":  ("Lower Merion Township", "township"),
}

# placeholder addresses: never geocode these
JUNK_ADDR = re.compile(r"^\s*0\s+(no address|u |vac|vic\b)|\bno address street\b|"
                       r"\bno street\b|^\s*1\s+unknown\b|^unknown\b|^n/a\b|^see\b|^tbd\b", re.I)


def city_from_address(addr):
    """city from an address tail: '... , Philadelphia, PA 19104'."""
    m = re.search(r",\s*([A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*PA\b", addr)
    if m:
        return m.group(1).strip(" ,")
    m = re.search(r"([A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*PA\b", addr)
    return m.group(1).strip(" ,") if m else ""


def geocode_query_pa(addr, city, place_name):
    return geocode_query(addr, city, place_name, state="PA")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args = ap.parse_args()

    uni = pd.read_csv(UNIFIED, dtype=str).fillna("")
    pa = uni[uni.county_fips.str.startswith("42")].copy()
    missing = sorted(set(pa.region) - set(REGION_INFO))
    if missing:
        sys.exit(f"ERROR: PA regions missing from REGION_INFO (add entries): {missing}")

    google = load_kv(GOOGLE)

    pa["addr_n"] = pa.address.map(norm_addr)
    pa["q"] = pa.apply(lambda r: geocode_query_pa(r.address, r.city, REGION_INFO[r.region][0])
                       if r.address else "", axis=1)
    pa["q_n"] = pa.q.str.upper().str.replace(r"\s+", " ", regex=True).str.strip(" ,")

    n_native = n_google = n_queue = n_noaddr = n_junk = 0
    lons, lats = [], []
    queue_keys = set()
    queue_rows = []
    for r in pa.itertuples():
        if r.longitude and r.latitude:
            lon, lat, n_native = r.longitude, r.latitude, n_native + 1
        elif JUNK_ADDR.search(r.address):
            lon, lat, n_junk = "", "", n_junk + 1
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
    pa["longitude"], pa["latitude"] = lons, lats

    # place metadata + city backfill
    pa["place_name"] = pa.region.map(lambda rg: REGION_INFO[rg][0])
    pa["place_kind"] = pa.region.map(lambda rg: REGION_INFO[rg][1])
    pa["state"] = "PA"
    backfilled = 0
    cities = []
    for r in pa.itertuples():
        if r.city:
            cities.append(r.city)
        else:
            c = city_from_address(r.address)
            backfilled += bool(c)
            cities.append(c)
    pa["city"] = cities

    # sort: place A->Z, then issued_date ascending (undated last, then permit_id)
    pa["_nosort"] = pa.issued_date == ""
    pa = pa.sort_values(
        by=["place_name", "_nosort", "issued_date", "permit_id"],
        kind="mergesort").drop(columns=["_nosort", "addr_n", "q", "q_n"])
    pa = pa[FIELDS]

    from permit_common import write_csv_atomic
    write_csv_atomic(pa, OUT)

    # geocode queue (PA-specific)
    os.makedirs(CACHE, exist_ok=True)
    with open(QUEUE, "w", newline="") as f:
        w = __import__("csv").DictWriter(f, fieldnames=["region", "place_name", "query"])
        w.writeheader()
        w.writerows(sorted(queue_rows, key=lambda d: d["query"]))

    # report
    print(f"\n== {OUT}")
    print(f"rows: {len(pa)} | places: {pa.place_name.nunique()}")
    print(f"coords: native {n_native} + google-cache {n_google} "
          f"= {(pa.longitude != '').sum()} with coordinates "
          f"({100*(pa.longitude != '').sum()/max(len(pa),1):.0f}%)")
    print(f"queued for Google: {n_queue} rows / {len(queue_rows)} unique addresses")
    print(f"no address: {n_noaddr} | junk addresses: {n_junk} "
          f"| city backfilled from address tail: {backfilled}")
    yr = pa.issued_date.str.extract(r"^(\d{4})", expand=False)
    print(f"issued years: {yr.dropna().min()} .. {yr.dropna().max()}")
    print("\nper place:")
    for pn, grp in pa.groupby("place_name", sort=True):
        kind = grp.place_kind.iloc[0]
        yrs = grp.issued_date.str.extract(r"^(\d{4})", expand=False).dropna()
        rng = f"{yrs.min()}..{yrs.max()}" if len(yrs) else "n/a"
        withxy = (grp.longitude != "").sum()
        print(f"  {pn + ' (' + kind + ')':34s} {len(grp):6d} rows  {withxy:6d} xy  {rng}")


if __name__ == "__main__":
    main()

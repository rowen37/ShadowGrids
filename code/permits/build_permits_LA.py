#!/usr/bin/env python3
"""Build output/unified/permits_LA.csv (Louisiana only) from permits_unified.csv.

Output schema (12 columns), matching the base columns of permits_CA.csv:
    region, place_name, place_kind, state, county_fips, permit_id, issued_date,
    address, city, longitude, latitude, description

Rules (mirrors build_permits_CA.py, adapted for Louisiana)
---------------------------------------------------
* Louisiana only: rows whose county_fips starts with the state prefix.
* place_name / place_kind ("city") / state filled on EVERY row from REGION_INFO
  (build fails with a clear message if a new region appears).
* city: source column (sugar_land) -> parsed from an address tail like
  '..., New Orleans, LA' (leading "City of" stripped) -> ""
  (place_name still carries the city on every row).
* coordinates, in priority order:
    1. native coordinates from the source file (kept as-is when present);
    2. output/map/cache/google_geocoded.csv (shared with CA; query keys end in ", LA"
       so they never collide with CA queries);
    3. still empty -> row goes to output/map/cache/geocode_queue_la.csv.
  NOTE: geocode_google.py currently hardcodes components=CA - before running
  it on this state's queue, add a state parameter (or a second components value).
  cost scales with un-geocoded rows ($5/1k unique addresses); decide before spending.
* sort: grouped by place_name (A->Z), within a group by issued_date ascending
  (year-only "YYYY" sorts at the start of its year; undated rows last).

Run `python build_permits_LA.py` after `parse_original_files.py`.
"""
import argparse
import csv
import os
import re
import sys

import pandas as pd

from permit_common import geocode_query, load_kv, norm_addr  # shared with CA pipeline

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)                        # project root
UNIFIED_DIR = f"{REPO}/output/unified"
CACHE = f"{REPO}/output/map/cache"
UNIFIED = f"{UNIFIED_DIR}/permits_unified.csv"
OUT = f"{UNIFIED_DIR}/permits_LA.csv"
GOOGLE = f"{CACHE}/google_geocoded.csv"
QUEUE = f"{CACHE}/geocode_queue_la.csv"

FIELDS = ["region", "place_name", "place_kind", "state", "county_fips", "permit_id",
          "issued_date", "address", "city", "longitude", "latitude", "description"]

# region -> (place_name, place_kind)
REGION_INFO = {
    "east_baton_rouge": ("East Baton Rouge Parish", "parish"),
    "new_orleans":      ("New Orleans", "city"),
}

CITY_IN_COMMA = re.compile(r",\s*(?:city of\s+)?([A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*LA\b", re.I)
CITY_NO_COMMA = re.compile(r"((?:city of\s+)?[A-Za-z][A-Za-z .\'&/-]*?)\s*,\s*LA\b", re.I)
# placeholder addresses: never geocode these
JUNK_ADDR = re.compile(r"^\s*0\s+(no address|u |vac|vic\b)|\bno address street\b|"
                       r"\bno street\b|^\s*1\s+unknown\b|^unknown\b|^n/a\b|^see\b|^tbd\b", re.I)


def city_from_address(addr):
    """city from an address tail: '..., New Orleans, LA'."""
    m = CITY_IN_COMMA.search(addr)
    if m:
        return m.group(1).strip(" ,")
    m = CITY_NO_COMMA.search(addr)
    if not m:
        return ""
    return m.group(1).strip(" ,")


# norm_addr / geocode_query (state-aware) / load_kv: imported from permit_common


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    args = ap.parse_args()

    uni = pd.read_csv(UNIFIED, dtype=str).fillna("")
    la = uni[uni.county_fips.str.startswith("22")].copy()
    missing = sorted(set(la.region) - set(REGION_INFO))
    if missing:
        sys.exit(f"ERROR: LA regions missing from REGION_INFO (add entries): {missing}")

    google = load_kv(GOOGLE)

    la["addr_n"] = la.address.map(norm_addr)
    la["q"] = la.apply(lambda r: geocode_query(r.address, r.city, REGION_INFO[r.region][0],
                                               state="LA")
                       if r.address else "", axis=1)
    la["q_n"] = la.q.str.upper().str.replace(r"\s+", " ", regex=True).str.strip(" ,")

    n_native = n_google = n_queue = n_noaddr = n_junk = 0
    lons, lats = [], []
    queue_keys = set()
    queue_rows = []
    for r in la.itertuples():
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
    la["longitude"], la["latitude"] = lons, lats

    # place metadata + city backfill
    la["place_name"] = la.region.map(lambda rg: REGION_INFO[rg][0])
    la["place_kind"] = la.region.map(lambda rg: REGION_INFO[rg][1])
    la["state"] = "LA"
    backfilled = 0
    cities = []
    for r in la.itertuples():
        if r.city:
            cities.append(r.city)
        else:
            c = city_from_address(r.address)
            backfilled += bool(c)
            cities.append(c)
    la["city"] = cities

    # sort: place A->Z, then issued_date ascending (undated last, then permit_id)
    la["_nosort"] = la.issued_date == ""
    la = la.sort_values(
        by=["place_name", "_nosort", "issued_date", "permit_id"],
        kind="mergesort").drop(columns=["_nosort", "addr_n", "q", "q_n"])
    la = la[FIELDS]

    la.to_csv(OUT, index=False)

    # geocode queue (LA-specific; geocode_google.py must learn a state param
    # before it can consume this file)
    os.makedirs(CACHE, exist_ok=True)
    with open(QUEUE, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["region", "place_name", "query"])
        w.writeheader()
        w.writerows(sorted(queue_rows, key=lambda d: d["query"]))

    # report
    print(f"\n== {OUT}")
    print(f"rows: {len(la)} | places: {la.place_name.nunique()}")
    print(f"coords: native {n_native} + google-cache {n_google} "
          f"= {(la.longitude != '').sum()} with coordinates "
          f"({100*(la.longitude != '').sum()/max(len(la),1):.0f}%)")
    print(f"queued for Google: {n_queue} rows / {len(queue_rows)} unique addresses "
          f"(est. ${len(queue_rows)*5/1000:.0f} at $5/1k; geocode_google.py needs a "
          f"a state param before running this queue)")
    print(f"no address (cannot geocode): {n_noaddr} | junk addresses (coords skipped): {n_junk} "
          f"| city backfilled from address tail: {backfilled}")
    yr = la.issued_date.str.extract(r"^(\d{4})", expand=False)
    print(f"issued years: {yr.dropna().min()} .. {yr.dropna().max()}")
    print("\nper place:")
    for pn, grp in la.groupby("place_name", sort=True):
        kind = grp.place_kind.iloc[0]
        yrs = grp.issued_date.str.extract(r"^(\d{4})", expand=False).dropna()
        rng = f"{yrs.min()}..{yrs.max()}" if len(yrs) else "n/a"
        withxy = (grp.longitude != "").sum()
        print(f"  {pn + ' (' + kind + ')':24s} {len(grp):6d} rows  {withxy:6d} xy  {rng}")


if __name__ == "__main__":
    main()

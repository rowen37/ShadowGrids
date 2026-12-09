#!/usr/bin/env python3
"""Validate output/unified/permits_unified.csv: schema, region/fips consistency, date sanity,
comparison against the legacy permits_*.csv counts (data/legacy/)."""
import os
import re

import pandas as pd

FIELDS = ["region", "county_fips", "permit_id", "issued_date", "address", "city",
          "longitude", "latitude", "description"]

df = pd.read_csv("output/unified/permits_unified.csv", dtype=str).fillna("")
print("=== SCHEMA ===")
print("columns ok:", list(df.columns) == FIELDS, "|", list(df.columns))
print("rows:", len(df))

print("\n=== INTEGRITY ===")
print("empty region:", (df.region == "").sum(), "| empty fips:", (df.county_fips == "").sum())
print("empty permit_id:", (df.permit_id == "").sum())
print("empty address:", (df.address == "").sum())
print("empty description:", (df.description == "").sum())
print("empty issued_date:", (df.issued_date == "").sum())

yr = df.issued_date.str.extract(r"^((?:19|20)\d{2})", expand=False)
print("\n=== DATES ===")
print("year histogram (first per decade):")
print(yr.value_counts().sort_index().head(12).to_string())
print("years < 2000:", (yr.astype(float) < 2000).sum())
print("rows with full YYYY-MM-DD:", df.issued_date.str.match(r"^\d{4}-\d{2}-\d{2}$").sum())
print("rows year-only YYYY:", df.issued_date.str.match(r"^\d{4}$").sum())
bad = df[df.issued_date != ""]
bad = bad[~bad.issued_date.str.match(r"^\d{4}(-\d{2}-\d{2})?$")]
print("malformed dates:", len(bad))
if len(bad):
    print(bad.issued_date.value_counts().head())

print("\n=== FIPS CONSISTENCY (region -> single fips?) ===")
g = df.groupby(["region", "county_fips"]).size().reset_index()
dup = g.region.value_counts()
bad_reg = dup[dup > 1]
print("regions with >1 fips:", list(bad_reg.index))

print("\n=== COORDINATES ===")
lon = pd.to_numeric(df.longitude, errors="coerce")
lat = pd.to_numeric(df.latitude, errors="coerce")
print("with lon/lat:", lon.notna().sum())
print("lon range:", lon.min(), "..", lon.max())
print("lat range:", lat.min(), "..", lat.max())

print("\n=== vs LEGACY permits_*.csv (data/legacy) ===")
LEGACY = [f"data/legacy/permits_{s}.csv" for s in ("PA", "FL", "TX", "louisiana")]
old = pd.concat([pd.read_csv(f, dtype=str).fillna("") for f in LEGACY if os.path.exists(f)],
                ignore_index=True)
oc = old.groupby("region").size()
nc = df.groupby("region").size()
cmp = pd.DataFrame({"old": oc, "new": nc}).fillna(0).astype(int)
cmp["delta"] = cmp["new"] - cmp["old"]
print(cmp.sort_values("delta").to_string())
print("\nlegacy regions with no source in original_files:",
      sorted(set(oc.index) - set(nc.index)))

print("\n=== SAMPLE ROWS PER NEW REGION ===")
for reg in ("kern", "sacramento", "san_luis_obispo", "mono", "humboldt", "moreno_valley",
            "napa", "irvine"):
    sub = df[df.region == reg]
    if not len(sub):
        continue
    r = sub.iloc[min(3, len(sub) - 1)]
    print(f"{reg:16s} {r.permit_id[:14]:14s} {r.issued_date:10s} {r.address[:34]:34s} "
          f"{r.description[:60]}")

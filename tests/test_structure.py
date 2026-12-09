#!/usr/bin/env python3
"""Structure smoke test: dirs, key files, schemas, row counts, script compile.

Standalone runnable (no pytest needed):
    .venv/bin/python tests/test_structure.py
Exits non-zero on the first failed check.
"""
import os
import py_compile
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DIRS = [
    "code/fetch", "code/permits", "code/analysis", "code/map", "tests",
    "data/raw/eaglei/CA", "data/raw/eaglei/PA", "data/raw/eaglei/TX",
    "data/raw/permits/CA", "data/raw/permits/PA", "data/raw/permits/TX",
    "data/raw/permits/FL", "data/raw/permits/LA",
    "data/processed", "data/legacy",
    "output/unified", "output/analysis/CA/tables", "output/analysis/TX/tables",
    "output/analysis/all/tables", "output/map/cache", "output/map/web",
    "output/cache/parser", "output/cache/geography_2020",
]
FILES = [
    "output/unified/permits_unified.csv",
    "output/unified/permits_CA.csv",
    "output/unified/permits_TX.csv",
    "output/unified/permits_PA.csv",
    "output/unified/permits_FL.csv",
    "output/unified/permits_LA.csv",
    "data/processed/eaglei_county_daily.csv",
    "data/processed/eaglei_county_daily_CA.csv",
    "data/processed/eaglei_county_daily_PA.csv",
    "data/processed/eaglei_county_daily_TX.csv",
    "output/cache/geography_2020/tl_2020_06_tract.zip",
    "output/cache/geography_2020/tl_2020_42_tract.zip",
    "output/cache/geography_2020/tl_2020_42_cousub.zip",
    "output/cache/geography_2020/tl_2020_48_tract.zip",
    "output/map/web/index.html",
    "output/cache/parser/manifest.json",
]

UNIFIED_FIELDS = ["region", "county_fips", "permit_id", "issued_date", "address", "city",
                  "longitude", "latitude", "description"]
FULL_34 = ["region", "place_name", "place_kind", "state", "county_fips", "permit_id",
           "issued_date", "address", "city", "longitude", "latitude", "description",
           "kw_size", "brand", "fuel", "install_type", "permit_row_id", "record_year",
           "date_precision", "source_file", "source_status_scope", "coordinate_source",
           "coordinate_precision", "candidate_tract_geoids_2020", "tract_match_count",
           "tract_geoid_2020", "tract_boundary_year", "county_fips_spatial_2020",
           "county_agrees_with_source", "tract_assignment_status", "tract_usable_exploratory",
           "tract_precision_verified", "incorporated_place_geoid_2020",
           "incorporated_place_name_2020"]

failures = []


def check(name, ok, detail=""):
    tag = "ok " if ok else "FAIL"
    print(f"[{tag}] {name}" + (f"  ({detail})" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def main():
    for d in DIRS:
        check(f"dir {d}", os.path.isdir(os.path.join(ROOT, d)))
    for f in FILES:
        check(f"file {f}", os.path.isfile(os.path.join(ROOT, f)))

    # scripts compile
    for sub in ("code/fetch", "code/permits", "code/analysis", "code/map", "tests"):
        for fn in sorted(os.listdir(os.path.join(ROOT, sub))):
            if fn.endswith(".py"):
                try:
                    py_compile.compile(os.path.join(ROOT, sub, fn), doraise=True)
                    check(f"compile {sub}/{fn}", True)
                except py_compile.PyCompileError as e:
                    check(f"compile {sub}/{fn}", False, str(e)[:100])

    # unified table
    u = pd.read_csv(os.path.join(ROOT, "output/unified/permits_unified.csv"),
                    dtype=str, keep_default_na=False)
    check("unified schema", list(u.columns) == UNIFIED_FIELDS, str(list(u.columns)))
    check("unified row count", len(u) == 48028, f"got {len(u)}")
    ca = pd.read_csv(os.path.join(ROOT, "output/unified/permits_CA.csv"),
                     dtype=str, keep_default_na=False)
    check("permits_CA rows == 10601", len(ca) == 10601, str(len(ca)))
    check("unified region count", u.region.nunique() == 51, str(u.region.nunique()))

    st_n = u.county_fips.str[:2].value_counts().to_dict()
    check("unified states", set(st_n) == {"06", "12", "22", "42", "48"}, str(st_n))

    # state tables: 34-column schema identical to CA
    ca = pd.read_csv(os.path.join(ROOT, "output/unified/permits_CA.csv"),
                     dtype=str, keep_default_na=False, nrows=0)
    tx = pd.read_csv(os.path.join(ROOT, "output/unified/permits_TX.csv"),
                     dtype=str, keep_default_na=False)
    check("permits_CA 34-col schema", list(ca.columns) == FULL_34)
    check("permits_TX 34-col schema == CA", list(tx.columns) == FULL_34)
    check("permits_TX rows == 15581", len(tx) == 15581, str(len(tx)))
    for st, n in (("PA", 3762), ("FL", 2299), ("LA", 12832)):
        q = pd.read_csv(os.path.join(ROOT, f"output/unified/permits_{st}.csv"),
                        dtype=str, keep_default_na=False)
        check(f"permits_{st} 34-col schema == CA", list(q.columns) == FULL_34)
        check(f"permits_{st} rows == {n}", len(q) == n, str(len(q)))

    # processed daily: state slices consistent with the merged file
    daily = pd.read_csv(os.path.join(ROOT, "data/processed/eaglei_county_daily.csv"),
                        dtype={"fips": str})
    for st in ("CA", "PA", "TX"):
        path = os.path.join(ROOT, f"data/processed/eaglei_county_daily_{st}.csv")
        sl = pd.read_csv(path, dtype={"fips": str})
        pre = {"CA": "06", "PA": "42", "TX": "48"}[st]
        n_merged = (daily.fips.str.startswith(pre)).sum()
        check(f"daily_{st} rows == merged {st} rows", len(sl) == n_merged,
              f"{len(sl)} != {n_merged}")
    check("merged daily has 7 columns incl county/state",
          list(daily.columns) == ["fips", "county", "state", "day", "customers_out",
                                 "total_customers", "outage_fraction"])

    print()
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()

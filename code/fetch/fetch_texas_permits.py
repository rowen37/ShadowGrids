#!/usr/bin/env python3
"""Fetch Texas bulk permit sources, filter to generator rows, drop into the muse folder.

Sources (all verified public, no auth):
  Dallas       Socrata   data.dallasopendata.com/resource/e7gq-4sah
  Fort Worth   ArcGIS    CFW_Open_Data_Development_Permits_View FeatureServer
  San Antonio  CKAN      data.sanantonio.gov permits_issued (2020-2024 archive + current)
  Sugar Land   CKAN      data.sugarlandtx.gov permits.csv (explicit GENERATOR workclass)

Output: data/raw/permits/TX/<City>/<city>_generator_permits.csv
Rows are kept when a description/project/type column mentions a generator (Sugar
Land also keeps its explicit Workclass=GENERATOR rows).  parse_original_files.py
picks the files up on its next run; only light column renames are applied where
the parser's header matcher would miss a needed field (e.g. B1_WORK_DESC).

Idempotent: a source is skipped when its output file exists (use --refresh to redo).
Run:  .venv/bin/python dynamic_map/code/fetch_texas_permits.py [--source dallas]
"""
import argparse
import io
import os
import sys
import time

import pandas as pd
import requests

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)
MUSE = f"{REPO}/data/raw/permits/TX"

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ShadowGrid-research"}
GEN = "generator"
SOURCES = ["dallas", "fortworth", "sanantonio", "sugarland"]


def get(url, params=None, retries=3, timeout=120):
    for attempt in range(retries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
            r.raise_for_status()
            return r
        except requests.RequestException as e:
            if attempt == retries - 1:
                raise
            print(f"  retry {attempt + 1} after: {e}")
            time.sleep(5 * (attempt + 1))


def read_csv_bytes(content):
    """pd.read_csv with utf-8 -> cp1252 fallback (CKAN exports often use Windows dashes)."""
    for enc in ("utf-8", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False,
                               encoding=enc)
        except UnicodeDecodeError:
            continue
    raise IOError("cannot decode CSV as utf-8 or cp1252")


def write_csv(df, city, name):
    d = f"{MUSE}/{city}"
    os.makedirs(d, exist_ok=True)
    out = f"{d}/{name}"
    df.to_csv(out, index=False)
    print(f"  -> {out}: {len(df):,} rows, {len(df.columns)} cols")
    return out


# ── Dallas ───────────────────────────────────────────────────────────────────
def fetch_dallas():
    base = "https://www.dallasopendata.com/resource/e7gq-4sah.csv"
    where = f"lower(work_description) like '%{GEN}%'"
    frames, offset = [], 0
    while True:
        r = get(base, {"$where": where, "$limit": 50000, "$offset": offset})
        page = pd.read_csv(io.BytesIO(r.content), dtype=str, keep_default_na=False)
        if page.empty:
            break
        frames.append(page)
        print(f"  page at offset {offset}: {len(page):,} rows")
        if len(page) < 50000:
            break
        offset += 50000
    df = pd.concat(frames, ignore_index=True).drop_duplicates()
    df = df.rename(columns={"street_address": "address", "land_use": "use_type"})
    return write_csv(df, "Dallas", "dallas_generator_permits.csv")


# ── Fort Worth ────────────────────────────────────────────────────────────────
def fetch_fortworth():
    url = ("https://services5.arcgis.com/3ddLCBXe1bRt7mzj/arcgis/rest/services/"
           "CFW_Open_Data_Development_Permits_View/FeatureServer/0/query")
    params = {
        "where": f"lower(B1_WORK_DESC) LIKE '%{GEN}%'",
        "outFields": "*",
        "returnGeometry": "true",
        "f": "json",
        "resultRecordCount": 1000,
        "orderByFields": "OBJECTID",
    }
    feats, offset = [], 0
    while True:
        params["resultOffset"] = offset
        d = get(url, params=params).json()
        if "error" in d:
            raise RuntimeError(f"ArcGIS error: {d['error']}")
        batch = d.get("features", [])
        feats.extend(batch)
        print(f"  page at offset {offset}: {len(batch):,} features")
        if len(batch) < 1000:
            break
        offset += 1000
    rows = []
    for f in feats:
        a = dict(f.get("attributes", {}))
        g = f.get("geometry") or {}
        if "x" in g and "y" in g:
            a["lon"], a["lat"] = g["x"], g["y"]
        rows.append(a)
    df = pd.DataFrame(rows).drop_duplicates()
    df = df.rename(columns={"B1_WORK_DESC": "work_description"})
    # File_Date arrives as epoch milliseconds -> ISO date (parser only reads date strings)
    if "File_Date" in df.columns:
        fd = pd.to_numeric(df["File_Date"], errors="coerce")
        df["File_Date"] = fd.map(lambda v: "" if pd.isna(v)
                                 else time.strftime("%Y-%m-%d", time.gmtime(v / 1000)))
    return write_csv(df, "FortWorth", "fortworth_generator_permits.csv")


# ── San Antonio ───────────────────────────────────────────────────────────────
SA_FILES = [
    "https://data.sanantonio.gov/dataset/05012dcb-ba1b-4ade-b5f3-7403bc7f52eb/resource/"
    "c22b1ef2-dcf8-4d77-be1a-ee3638092aab/download/permits_issued_ending_12312024.csv",
    "https://data.sanantonio.gov/dataset/05012dcb-ba1b-4ade-b5f3-7403bc7f52eb/resource/"
    "c21106f9-3ef5-4f3a-8604-f992b4db7512/download/permits_issued.csv",
]


def fetch_sanantonio():
    frames = []
    for i, url in enumerate(SA_FILES):
        print(f"  file {i + 1}/{len(SA_FILES)}: {url.rsplit('/', 1)[-1]}")
        r = get(url, timeout=300)
        df = read_csv_bytes(r.content)
        print(f"    downloaded {len(df):,} rows; columns: {list(df.columns)[:14]}")
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    text_cols = [c for c in df.columns
                 if any(k in c.lower() for k in ("project", "description", "work", "type", "class"))]
    print(f"  screening columns: {text_cols}")
    mask = False
    for c in text_cols:
        mask = mask | df[c].str.lower().str.contains(GEN, na=False)
    df = df.loc[mask].drop_duplicates()
    # PROJECT NAME holds the generator text but matches no P_DESC pattern -> rename.
    # X_COORD/Y_COORD are State Plane feet, NOT lon/lat: leave unmapped on purpose.
    df = df.rename(columns={"ADDRESS": "address", "PROJECT NAME": "description"})
    return write_csv(df, "SanAntonio", "sanantonio_generator_permits.csv")


# ── Sugar Land ────────────────────────────────────────────────────────────────
def fetch_sugarland():
    url = ("https://data.sugarlandtx.gov/dataset/8a28f5d0-6622-462c-b54b-6ef218451b2d/"
           "resource/cba72fda-a133-4f3e-88d2-d8ebcb901963/download/permits.csv")
    r = get(url, timeout=300)
    df = read_csv_bytes(r.content)
    print(f"  downloaded {len(df):,} rows; columns: {list(df.columns)}")
    text_cols = [c for c in df.columns
                 if any(k in c.lower() for k in ("description", "type", "work", "class"))]
    mask = False
    for c in text_cols:
        mask = mask | df[c].str.lower().str.contains(GEN, na=False)
    df = df.loc[mask].drop_duplicates()
    return write_csv(df, "SugarLand", "sugarland_generator_permits.csv")


FETCHERS = {"dallas": fetch_dallas, "fortworth": fetch_fortworth,
            "sanantonio": fetch_sanantonio, "sugarland": fetch_sugarland}
OUT_NAMES = {"dallas": "dallas_generator_permits.csv",
             "fortworth": "fortworth_generator_permits.csv",
             "sanantonio": "sanantonio_generator_permits.csv",
             "sugarland": "sugarland_generator_permits.csv"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=SOURCES, help="only fetch this source")
    ap.add_argument("--refresh", action="store_true", help="re-fetch even if output exists")
    args = ap.parse_args()

    todo = [args.source] if args.source else SOURCES
    for name in todo:
        out = f"{MUSE}/{name.capitalize()}/{OUT_NAMES[name]}"
        if name == "fortworth":
            out = f"{MUSE}/FortWorth/{OUT_NAMES[name]}"
        if os.path.exists(out) and not args.refresh:
            print(f"[{name}] exists, skipping ({out})")
            continue
        print(f"[{name}] fetching ...")
        FETCHERS[name]()
    print("\ndone. next: .venv/bin/python dynamic_map/code/parse_original_files.py")


if __name__ == "__main__":
    main()

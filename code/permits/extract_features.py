#!/usr/bin/env python3
"""P0.5 extract structured features from permit descriptions into extra columns.

Appends to a permit table (state-agnostic; any base schema):
    kw_size      - generator power in kW (first size mentioned; 50kW+ rows are
                   non-household leftovers, left as-is for transparency)
    fuel         - natural_gas | propane | diesel | solar_hybrid | "" (unknown)
    brand        - GENERAC | KOHLER | BRIGGS&STRATTON | ... | ""
    install_type - standby (whole-home) | portable_interlock | ""
The extraction depends only on the description text, so it serves both the CA
and TX builds: --input/--output default to output/unified/permits_CA.csv (updated in
place); the TX run passes output/unified/permits_TX.csv.  Other columns and row order
are preserved, and extraction rates are printed.
"""
import argparse
import os
import re

import pandas as pd

from permit_common import write_csv_atomic

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)                        # project root
DEFAULT = f"{REPO}/output/unified/permits_CA.csv"

KW_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*(?:kw|kilowatt)", re.I)
# avoid matching amp sizes ("200A") or battery kWh values: require kw not preceded by 'h'
KWH_GUARD = re.compile(r"kwh", re.I)
NUM_BEFORE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*kwh", re.I)

BRANDS = [
    ("GENERAC", r"\bgenerac\b"),
    ("KOHLER", r"\bkohler\b"),
    ("BRIGGS&STRATTON", r"\bbriggs\s*&?\s*stratton\b|\bb&s\b|\bbriggs\b"),
    ("CUMMINS", r"\bcummins\b"),
    ("HONDA", r"\bhonda\b"),
    ("CHAMPION", r"\bchampion\b"),
    ("CAT", r"\bcat\b(?=.*generator)"),
    ("WINCO", r"\bwinco\b"),
]

FUELS = [
    ("natural_gas", r"\bnatural\s*gas\b|\bng\b(?=[a-z\s]*generator)|\bgas\s*line\b|\bgas\s*meter\b"),
    ("propane", r"\bpropane\b|\blpg\b|\blp\b(?=[a-z\s]*(?:generator|tank|vapor))|\blpv\b"),
    ("diesel", r"\bdiesel\b"),
    ("solar_hybrid", r"\bpv\b|\bsolar\b"),
]

PORTABLE_RE = re.compile(r"portable|interlock|inlet\s*box|power\s*inlet|manual\s*transfer", re.I)
STANDBY_RE = re.compile(r"stand\s*-?\s*by|standby|whole\s*[-\s]?home|whole\s*[-\s]?house|"
                        r"automatic\s*transfer|auto\s*transfer|\bats\b|backup\s*generator|"
                        r"back\s*-?\s*up\s*generator", re.I)


SOLAR_CONTEXT = re.compile(r"(solar|\bpv\b|photovoltaic|\bpv\s|panel|module|inverter)", re.I)
SOLAR_TAG = re.compile(r"^\[[^\]]*(solar|photovoltaic|pv)[^\]]*\]", re.I)


def extract_kw(desc):
    # blank out kWh battery mentions first, then take the first kW value
    d = NUM_BEFORE.sub(" ", desc)
    solar_row = bool(SOLAR_TAG.match(desc))
    for m in KW_RE.finditer(d):
        # values inside a solar/PV sentence belong to the array, not the backup
        # generator ("4kW roof mount solar, battery and generator") - skip them
        window = d[max(0, m.start() - 70):m.end() + 30]
        if SOLAR_CONTEXT.search(window):
            continue
        try:
            v = float(m.group(1))
        except ValueError:
            return None
        if 0 < v < 500:
            return v
    return None


def extract_brand(desc):
    for name, pat in BRANDS:
        if re.search(pat, desc, re.I):
            return name
    return ""


def extract_fuel(desc):
    hits = [name for name, pat in FUELS if re.search(pat, desc, re.I)]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        return hits[0]  # primary fuel first in list order
    return ""


def extract_install(desc):
    p, s = PORTABLE_RE.search(desc), STANDBY_RE.search(desc)
    if p and not s:
        return "portable_interlock"
    if s:
        return "standby"
    if p:
        return "portable_interlock"
    return ""


def enrich_features(frame):
    df = frame.copy()
    df["kw_size"] = df.description.map(extract_kw)
    df["brand"] = df.description.map(extract_brand)
    df["fuel"] = df.description.map(extract_fuel)
    df["install_type"] = df.description.map(extract_install)
    return df


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", default=DEFAULT, help="permit table to enrich "
                   f"(default: {DEFAULT})")
    ap.add_argument("--output", default=None, help="write path (default: same as --input)")
    args = ap.parse_args()
    out = args.output or args.input

    df = enrich_features(pd.read_csv(args.input, dtype=str).fillna(""))
    write_csv_atomic(df, out)

    n = len(df)
    print(f"rows: {n} -> {out}")
    print(f"kw_size:      {df.kw_size.notna().sum():6d} ({df.kw_size.notna().mean()*100:4.1f}%)")
    print(f"brand:        {(df.brand != '').sum():6d} ({(df.brand != '').mean()*100:4.1f}%)")
    print(f"fuel:         {(df.fuel != '').sum():6d} ({(df.fuel != '').mean()*100:4.1f}%)")
    print(f"install_type: {(df.install_type != '').sum():6d} ({(df.install_type != '').mean()*100:4.1f}%)")
    print()
    print("brand counts:"); print(df[df.brand != ""].brand.value_counts().to_string())
    print()
    print("fuel counts:"); print(df[df.fuel != ""].fuel.value_counts().to_string())
    print()
    print("install counts:"); print(df[df.install_type != ""].install_type.value_counts().to_string())
    print()
    print("kw distribution:")
    print(df.kw_size.describe().to_string())
    print()
    print("sanity - kw vs install_type medians:")
    print(df.groupby("install_type").kw_size.median().to_string())
    print()
    print("sample extracted rows:")
    cols = ["place_name", "permit_id", "kw_size", "brand", "fuel", "install_type"]
    print(df[df.kw_size.notna()][cols].head(8).to_string(index=False))


if __name__ == "__main__":
    main()

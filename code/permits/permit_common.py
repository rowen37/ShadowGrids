"""Shared helpers for the permit build/enrich scripts (state-parameterized).

Moved from build_permits_CA.py so both the CA and TX pipelines use one
implementation.  build_permits_CA.py re-exports these names, so existing
imports (extract_features.py, tract2020_analysis.py) keep working.
"""
import csv
import os
import re
import tempfile


def norm_addr(s):
    return re.sub(r"\s+", " ", str(s).upper()).strip(" ,")


def geocode_query(addr, city, place_name, state="CA"):
    """Full query string for the Google geocoder (disambiguated to its county/city).

    The state suffix keeps CA and TX queries from ever colliding in the shared
    google_geocoded.csv cache (keys are matched on the uppercased query).
    """
    q = addr.strip(" ,")
    if city and city.upper() not in q.upper():
        q += f", {city}"
    if not re.search(rf"\b{state}(?:\s*\d{{5}})?\s*$", q):
        q += f", {place_name}, {state}"
    return q


def load_kv(path, value_cols=2):
    """key -> tuple of the next value_cols columns, from an output/map/cache csv."""
    out = {}
    if os.path.exists(path):
        with open(path) as f:
            for row in csv.reader(f):
                if len(row) > value_cols and row[0] != "key":
                    out[row[0]] = tuple(row[1:value_cols + 1])
    return out


def reuse_lookup(reuse, region, pid, addr_n, aliases=None):
    """Coordinate from the coord_reuse cache: permit_id -> region address -> global."""
    if aliases is None:
        aliases = {"orange_county": ["orange"]}  # historical CA export slug
    regs = [region] + aliases.get(region, [])
    for reg in regs:
        if pid and f"P:{reg}:{pid.upper()}" in reuse:
            return reuse[f"P:{reg}:{pid.upper()}"]
    for reg in regs:
        if addr_n and f"A:{reg}:{addr_n}" in reuse:
            return reuse[f"A:{reg}:{addr_n}"]
    if addr_n and any(c.isdigit() for c in addr_n) and f"G:{addr_n}" in reuse:
        return reuse[f"G:{addr_n}"]
    return None


def write_csv_atomic(frame, destination):
    """Publish the complete table only after its CSV has been fully written."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=os.path.dirname(destination),
                                         suffix=".csv", delete=False) as handle:
            temporary = handle.name
            frame.to_csv(handle, index=False)
        os.replace(temporary, destination)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)

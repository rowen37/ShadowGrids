#!/usr/bin/env python3
"""Assign existing permits to 2020 TIGER/Line tracts and audit coverage.

State-parameterized: --state 06 (California, default; reads/writes permits_CA.csv)
or --state 48 (Texas; reads/writes permits_TX.csv).  Requires the official
tl_2020_<state>_{tract,place}.zip in output/cache/geography_2020/.  Writes the
enriched permit table in place (34 columns) plus CSV audits under
output/analysis.  Source completeness is never inferred from the existence of
permits or from the first and last observed permit dates.
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

import sys

CODE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CODE))

from permits.permit_common import geocode_query, norm_addr, reuse_lookup, write_csv_atomic  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "output"
ANALYSIS = OUTPUT / "analysis"
TABLES = ANALYSIS / "tables"
METADATA = ANALYSIS / "metadata"
CACHE = OUTPUT / "cache" / "geography_2020"
IDENTITY = ["region", "permit_id", "issued_date", "address", "description"]
URL_ROOT = "https://www2.census.gov/geo/tiger/TIGER2020"
ANALYSIS_STATE_DIR = {"06": "CA", "42": "PA", "48": "TX", "12": "FL", "22": "LA"}

# per-state configuration: census vintage facts are declared by the state's
# own downloaded geography (EXPECTED_TRACT_COUNT) rather than copied between
# states; the CA entry matches the long-standing validated run.
STATE_CONFIG = {
    "06": {
        "name": "California",
        "permit_file": "permits_CA.csv",
        "geoid_prefix": "06",
        "expected_tract_count": 9129,
        "outside_label": "outside_CA_2020_tracts",
        "geocode_state": "CA",
        # equal-area projection for city/tract area fractions (state Albers)
        "projection": "EPSG:3310",
        "analysis_dir": "CA",
    },
    "48": {
        "name": "Texas",
        "permit_file": "permits_TX.csv",
        "geoid_prefix": "48",
        "expected_tract_count": 6896,   # counted from tl_2020_48_tract.zip itself
        "outside_label": "outside_TX_2020_tracts",
        "geocode_state": "TX",
        # CONUS Albers equal-area (EPSG:3310 is undefined for Texas)
        "projection": "EPSG:5070",
        "analysis_dir": "TX",
    },
    "12": {
        "name": "Florida",
        "permit_file": "permits_FL.csv",
        "geoid_prefix": "12",
        "expected_tract_count": 5160,   # counted from tl_2020_12_tract.zip itself
        "outside_label": "outside_FL_2020_tracts",
        "geocode_state": "FL",
        "projection": "EPSG:5070",
        "analysis_dir": "FL",
    },
    "22": {
        "name": "Louisiana",
        "permit_file": "permits_LA.csv",
        "geoid_prefix": "22",
        "expected_tract_count": 1388,   # counted from tl_2020_22_tract.zip itself
        "outside_label": "outside_LA_2020_tracts",
        "geocode_state": "LA",
        "projection": "EPSG:5070",
        "analysis_dir": "LA",
    },
    "42": {
        "name": "Pennsylvania",
        "permit_file": "permits_PA.csv",
        "geoid_prefix": "42",
        "expected_tract_count": 3446,   # placeholder; validated against the zip below
        "outside_label": "outside_PA_2020_tracts",
        "geocode_state": "PA",
        # CONUS Albers equal-area (area fractions are unit-free ratios)
        "projection": "EPSG:5070",
        "analysis_dir": "PA",
    },
}
CONFIG = STATE_CONFIG["06"]  # set by --state in main()


def table_path(name):
    """Analysis-table path inside the state's own output/analysis/<ST>/tables dir."""
    return TABLES / name


def read_csv(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def restore_provenance(permits):
    """Find the first identical cached row in the parser's source-file order."""
    manifest = json.loads((OUTPUT / "cache" / "parser" / "manifest.json").read_text())
    wanted = set(permits[IDENTITY].itertuples(index=False, name=None))
    provenance = {}
    inventory = []
    regions = set(permits.region)
    for filename, entry in sorted(manifest.items()):
        if entry["region"] not in regions:
            continue
        cached = OUTPUT / "cache" / "parser" / "rows" / (hashlib.sha1(filename.encode()).hexdigest() + ".json")
        rows = json.loads(cached.read_text()) if cached.exists() else []
        for row in rows:
            key = tuple(row.get(c, "") for c in IDENTITY)
            if key in wanted:
                provenance.setdefault(key, filename)
        dates = sorted(row["issued_date"] for row in rows if row.get("issued_date"))
        subset = "unknown"
        for token, label in [("expired_permits", "expired_only"),
                             ("active_building", "active_only"),
                             ("finaled.pdf", "finaled_only")]:
            if token in filename.lower():
                subset = label
        declared_start, declared_end, period_evidence = "", "", ""
        declared = re.search(r"(?<!\d)((?:19|20)\d{2})[-_]((?:19|20)\d{2})(?!\d)", Path(filename).name)
        if declared:
            declared_start, declared_end = declared.groups()
            period_evidence = "filename_claim_only"
        if Path(filename).name.startswith("NAPA_BUILDING_RESIDENTIAL_GENERATORS_010100-113026"):
            declared_start, declared_end = "2000", "2026"
            period_evidence = "filename_claim_2000-01-01_through_2026-11-30"
        if "Alameda-Monthly Building Permit Report/" in filename:
            report = re.search(r"AC (\d{4}) (\d{2})", Path(filename).name)
            if report:
                declared_start = declared_end = report.group(1)
                period_evidence = f"monthly_report_filename_{report.group(1)}-{report.group(2)}"
        inventory.append({
            "source_file": filename, "region": entry["region"],
            "county_fips_source": entry["fips"], "parser_status": entry["status"],
            "cached_generator_rows_before_household_screen": len(rows),
            "first_observed_record_date": dates[0] if dates else "",
            "last_observed_record_date": dates[-1] if dates else "",
            "status_scope": subset,
            "declared_start_year": declared_start, "declared_end_year": declared_end,
            "declared_period_evidence": period_evidence,
            "spatial_extent_status": "unverified",
            "temporal_completeness_status": "unverified",
        })
    permits["source_file"] = [provenance.get(k, "") for k in permits[IDENTITY].itertuples(index=False, name=None)]
    if permits.source_file.eq("").any():
        raise ValueError("Some permits could not be traced to their parser cache")
    inventory = pd.DataFrame(inventory)
    inventory["retained_permit_records"] = inventory.source_file.map(permits.source_file.value_counts()).fillna(0).astype(int)
    permits["source_status_scope"] = permits.source_file.map(inventory.set_index("source_file").status_scope)
    return inventory


def coordinate_quality(permits):
    unified = read_csv(OUTPUT / "unified" / "permits_unified.csv")
    unified = unified[unified.region.isin(set(permits.region))]
    if unified.duplicated(IDENTITY).any():
        raise ValueError("Permit provenance key is not unique")
    original = unified.set_index(IDENTITY)
    reuse = read_csv(OUTPUT / "map/cache/coord_reuse.csv")
    reuse = dict(zip(reuse.key, zip(reuse.lon, reuse.lat)))
    google = read_csv(OUTPUT / "map/cache/google_geocoded.csv")
    google_by_query = google.set_index("key")
    quality_by_xy = defaultdict(set)
    for row in google.itertuples():
        if row.lon and row.lat and row.status == "OK":
            quality_by_xy[(round(float(row.lon), 8), round(float(row.lat), 8))].add(row.match_type)
    providers, qualities = [], []
    for row in permits.to_dict("records"):
        raw = original.loc[tuple(row[c] for c in IDENTITY)]
        provider, quality = "missing", "missing"
        if row["longitude"] and row["latitude"]:
            provider = "google"
            if raw.longitude and raw.latitude:
                provider = "native"
            elif reuse_lookup(reuse, row["region"], row["permit_id"], norm_addr(row["address"])):
                provider = "reused"
            query = geocode_query(row["address"], raw.city, row["place_name"],
                                  state=CONFIG["geocode_state"])
            query = " ".join(query.upper().split()).strip(" ,")
            if provider == "google" and query in google_by_query.index:
                quality = google_by_query.loc[query, "match_type"]
            else:
                xy = (round(float(row["longitude"]), 8), round(float(row["latitude"]), 8))
                known = quality_by_xy.get(xy, set())
                quality = next(iter(known)) if len(known) == 1 else "precision_unverified"
        providers.append(provider)
        qualities.append(quality)
    permits["coordinate_source"] = providers
    permits["coordinate_precision"] = qualities


def assign_tracts(permits, tracts, places):
    xy = permits[["longitude", "latitude"]].apply(pd.to_numeric, errors="coerce")
    valid = xy.longitude.between(-180, 180) & xy.latitude.between(-90, 90)
    points = gpd.GeoDataFrame(
        permits.loc[valid, []], geometry=gpd.points_from_xy(xy.loc[valid, "longitude"], xy.loc[valid, "latitude"]),
        crs="EPSG:4326").to_crs(tracts.crs)
    joined = gpd.sjoin(points, tracts[["GEOID", "geometry"]], how="left", predicate="intersects")
    candidates = joined.groupby(level=0).GEOID.agg(lambda s: "|".join(sorted(set(s.dropna()))))
    permits["candidate_tract_geoids_2020"] = candidates.reindex(permits.index, fill_value="")
    permits["tract_match_count"] = permits.candidate_tract_geoids_2020.map(lambda s: len(s.split("|")) if s else 0)
    permits["tract_geoid_2020"] = permits.candidate_tract_geoids_2020.where(permits.tract_match_count.eq(1), "")
    permits["tract_boundary_year"] = 2020
    permits["county_fips_spatial_2020"] = permits.tract_geoid_2020.str[:5]
    permits["county_agrees_with_source"] = permits.county_fips_spatial_2020.eq(permits.county_fips)
    permits["tract_assignment_status"] = np.select(
        [~valid, permits.tract_match_count.eq(0), permits.tract_match_count.gt(1)],
        ["missing_or_invalid_coordinate", CONFIG["outside_label"], "multiple_boundary_matches"], default="unique_match")
    low_precision = permits.coordinate_precision.isin(["APPROXIMATE", "GEOMETRIC_CENTER"])
    permits["tract_usable_exploratory"] = permits.tract_match_count.eq(1) & permits.county_agrees_with_source & ~low_precision
    permits["tract_precision_verified"] = permits.tract_usable_exploratory & permits.coordinate_precision.isin(["ROOFTOP", "RANGE_INTERPOLATED"])
    city_hits = gpd.sjoin(points, places.loc[places.CLASSFP.str.startswith("C"), ["GEOID", "NAME", "geometry"]],
                         how="left", predicate="intersects")
    city_codes = city_hits.groupby(level=0).GEOID.agg(lambda s: "|".join(sorted(set(s.dropna()))))
    city_names = city_hits.groupby(level=0).NAME.agg(lambda s: "|".join(sorted(set(s.dropna()))))
    permits["incorporated_place_geoid_2020"] = city_codes.reindex(permits.index, fill_value="")
    permits["incorporated_place_name_2020"] = city_names.reindex(permits.index, fill_value="")


def jurisdiction_crosswalk(permits, tracts, places, cousub=None):
    """Potential footprints only. County source extent remains unverified.

    place_kind "township" sources (municipality-level, e.g. Lower Merion PA)
    are matched in the 2020 county-subdivision layer instead of the place
    layer — Census files townships under COUSUB, not PLACE.
    """
    projected = tracts.to_crs(CONFIG["projection"])
    place_projected = places.to_crs(projected.crs)
    if cousub is not None:
        cousub_projected = cousub.to_crs(projected.crs)
    metadata = permits[["region", "place_name", "place_kind", "county_fips"]].drop_duplicates()
    rows = []
    for source in metadata.itertuples(index=False):
        relevant = projected[projected.GEOID.str[:5].eq(source.county_fips)]
        if source.place_kind in ("county", "parish"):
            rows.extend({"region": source.region, "tract_geoid_2020": geoid,
                         "relation": "county_source_extent_unverified", "tract_area_fraction_in_city_2020": np.nan}
                        for geoid in relevant.GEOID)
            continue
        if source.place_kind == "township":
            if cousub_projected is None:
                raise ValueError("township source present but no COUSUB layer loaded")
            # place_name carries the " Township" suffix (Census NAMELSAD style);
            # NAME keeps the bare legal name ("Lower Merion")
            bare = re.sub(r"\s+(township|borough|city)$", "", source.place_name, flags=re.I)
            footprint_gdf = cousub_projected[cousub_projected.NAME.str.lower().eq(bare.lower())
                                             | cousub_projected.NAMELSAD.str.lower().eq(
                                                 source.place_name.lower())]
            if len(footprint_gdf) != 1:
                raise ValueError(f"Expected one 2020 county subdivision for {source.place_name}")
        else:
            footprint_gdf = place_projected[place_projected.NAME.eq(source.place_name)
                                           & place_projected.CLASSFP.str.startswith("C")]
            if len(footprint_gdf) != 1:
                raise ValueError(f"Expected one incorporated 2020 place for {source.place_name}")
        footprint = footprint_gdf.geometry.iloc[0]
        relevant = relevant[relevant.intersects(footprint)].copy()
        fraction = relevant.geometry.intersection(footprint).area / relevant.geometry.area
        prefix = "township_2020" if source.place_kind == "township" else "city_2020"
        for geoid, share in zip(relevant.GEOID, fraction):
            if share > 1e-8:
                rows.append({"region": source.region, "tract_geoid_2020": geoid,
                             "relation": f"{prefix}_full_tract" if share >= 0.999999 else f"{prefix}_partial_tract",
                             "tract_area_fraction_in_city_2020": share})
    crosswalk = pd.DataFrame(rows)
    observed = permits.loc[permits.tract_match_count.eq(1), ["region", "tract_geoid_2020"]].drop_duplicates()
    outside = observed.merge(crosswalk[["region", "tract_geoid_2020"]], on=["region", "tract_geoid_2020"], how="left", indicator=True)
    outside = outside[outside._merge.eq("left_only")].drop(columns="_merge")
    outside["relation"] = "observed_point_outside_candidate_jurisdiction"
    outside["tract_area_fraction_in_city_2020"] = np.nan
    crosswalk = pd.concat([crosswalk, outside], ignore_index=True)
    return crosswalk


def coverage_table(permits, tracts, crosswalk, inventory):
    years = permits.record_year.dropna().astype(int)
    grid = pd.MultiIndex.from_product([tracts.GEOID.sort_values(), range(years.min(), years.max() + 1)],
                                     names=["tract_geoid_2020", "record_year"]).to_frame(index=False)
    # Counts describe the collected sample. Zero does not certify observation.
    assigned = permits[permits.tract_match_count.eq(1) & permits.record_year.notna()]
    counts = assigned.groupby(["tract_geoid_2020", "record_year"]).agg(
        observed_permit_records=("permit_row_id", "size"),
        exploratory_usable_records=("tract_usable_exploratory", "sum"),
        precision_verified_records=("tract_precision_verified", "sum"))
    grid = grid.merge(counts, on=["tract_geoid_2020", "record_year"], how="left")
    for col in counts.columns:
        grid[col] = grid[col].fillna(0).astype(int)
    candidates = crosswalk.groupby("tract_geoid_2020").agg(
        candidate_source_regions=("region", lambda s: "|".join(sorted(set(s)))),
        spatial_relations=("relation", lambda s: "|".join(sorted(set(s)))))
    grid = grid.merge(candidates, on="tract_geoid_2020", how="left").fillna({"candidate_source_regions": "", "spatial_relations": ""})
    # Observed source-year availability is evidence of records, not complete coverage.
    ry = permits.dropna(subset=["record_year"]).groupby(["region", "record_year"]).size().rename("source_year_records").reset_index()
    availability = crosswalk.merge(ry, on="region")
    availability = availability.groupby(["tract_geoid_2020", "record_year"]).region.agg(lambda s: "|".join(sorted(set(s)))).rename("regions_with_records_this_year")
    grid = grid.merge(availability, on=["tract_geoid_2020", "record_year"], how="left").fillna({"regions_with_records_this_year": ""})
    declared_years = []
    for source in inventory.itertuples():
        if source.declared_start_year and source.declared_end_year:
            declared_years.extend((source.region, year) for year in range(int(source.declared_start_year), int(source.declared_end_year) + 1))
    declared = pd.DataFrame(declared_years, columns=["region", "record_year"]).drop_duplicates()
    declared = crosswalk.merge(declared, on="region").groupby(["tract_geoid_2020", "record_year"]).region.agg(
        lambda s: "|".join(sorted(set(s)))).rename("regions_with_filename_claimed_period")
    grid = grid.merge(declared, on=["tract_geoid_2020", "record_year"], how="left").fillna({"regions_with_filename_claimed_period": ""})
    grid["coverage_status"] = np.select(
        [grid.observed_permit_records.gt(0), grid.regions_with_records_this_year.ne(""), grid.candidate_source_regions.ne("")],
        ["records_present_completeness_unverified", "candidate_source_has_records_elsewhere_completeness_unverified",
         "candidate_source_temporal_coverage_unverified"], default="no_identified_source")
    grid["county_fips_2020"] = grid.tract_geoid_2020.str[:5]
    grid["tract_boundary_year"] = 2020
    grid["full_tract_year_coverage_confirmed"] = False
    grid["zero_permits_confirmed"] = False
    grid["annual_complete_coverage_permit_count"] = pd.NA
    grid["coverage_basis"] = "2020_candidate_jurisdiction_and_collected_records_only"
    grid.to_csv(table_path("tract_year_coverage_2020.csv"), index=False)
    return grid


def compare_statistics(permits):
    """Hold the old cohort, county FE, and month FE fixed for sensitivity checks."""
    import pyfixest as pf

    baseline = pd.read_csv(TABLES / "panel.csv", dtype={"county_fips": str, "place_fe": str})
    dated = permits[permits.issued_date.str.match(r"^\d{4}-\d{2}")].copy()
    dated["y"] = dated.issued_date.str[:4].astype(int)
    dated["m"] = dated.issued_date.str[5:7].astype(int)
    gates = dated.groupby("place_name").agg(ymin=("y", "min"), mmin=("m", "min"), ymax=("y", "max"), mmax=("m", "max"))
    # Preserve the existing script's gates exactly for a like-for-like comparison.
    included = gates[(gates.ymin * 100 + gates.mmin <= 201806) & (gates.ymax * 100 + gates.mmax >= 201912)].index
    dated = dated[dated.place_name.isin(included)]
    keys = ["county_fips", "y", "m"]
    all_counts = dated.groupby(keys).size().rename("reconstructed").reset_index()
    check = baseline.merge(all_counts, on=keys, how="left").fillna({"reconstructed": 0})
    np.testing.assert_array_equal(check.permits, check.reconstructed)
    samples = {
        "previous_county_panel": pd.Series(True, index=dated.index),
        "unique_2020_tract_match": dated.tract_match_count.eq(1),
        "county_consistent_noncoarse_coordinates": dated.tract_usable_exploratory,
        "verified_coordinate_precision": dated.tract_precision_verified,
    }
    monthly_results, effects = [], []
    windows = [(-48, -2, -25, -2, "fire_era_vs_prefire"),
               (-48, -26, 0, 24, "post24_vs_prefire"),
               (-48, -26, 0, 11, "post12_vs_prefire"),
               (-25, 24, 0, 24, "post24_vs_fire_era")]
    for name, selected in samples.items():
        counts = dated[selected].groupby(keys).size().rename("new_count").reset_index()
        p = baseline.merge(counts, on=keys, how="left")
        p["permits"] = p.new_count.fillna(0).astype(int)
        monthly = p.groupby(["y", "m", "treated"], as_index=False).permits.sum()
        monthly["sample"] = name
        monthly_results.append(monthly)
        for sample_lo, sample_hi, win_lo, win_hi, label in windows:
            in_sample = p.event_k.between(sample_lo, sample_hi)
            if sample_hi < 0 and win_lo >= 0:
                in_sample |= p.event_k.between(win_lo, win_hi)
            q = p[in_sample].copy()
            q["inwin"] = q.event_k.between(win_lo, win_hi).astype(float)
            fit = pf.fepois("permits ~ inwin:treated | place_fe + yearmonth", data=q, vcov={"CRV1": "county_fips"})
            beta = float(fit.coef().iloc[0])
            effects.append({"sample": name, "comparison": label, "beta": beta,
                            "relative_change_pct": float(np.expm1(beta) * 100),
                            "county_clustered_se": float(fit.se().iloc[0]),
                            "county_clustered_p": float(fit.pvalue().iloc[0]),
                            "model_observations": fit._N, "interpretation": "same_county_model_coordinate_filter_sensitivity"})
    monthly = pd.concat(monthly_results, ignore_index=True)
    monthly.to_csv(TABLES / "tract2020_monthly_comparison.csv", index=False)
    pd.DataFrame(effects).to_csv(TABLES / "tract2020_did_sensitivity.csv", index=False)
    annual = monthly.groupby(["sample", "y", "treated"], as_index=False).permits.sum()
    old = annual[annual["sample"].eq("previous_county_panel")].drop(columns="sample").rename(columns={"permits": "previous_permits"})
    annual = annual.merge(old, on=["y", "treated"])
    annual["difference"] = annual.permits - annual.previous_permits
    annual.to_csv(TABLES / "tract2020_annual_comparison.csv", index=False)
    return effects


TRACT_COLUMNS = [
    'permit_row_id',
    'record_year',
    'date_precision',
    'source_file',
    'source_status_scope',
    'coordinate_source',
    'coordinate_precision',
    'candidate_tract_geoids_2020',
    'tract_match_count',
    'tract_geoid_2020',
    'tract_boundary_year',
    'county_fips_spatial_2020',
    'county_agrees_with_source',
    'tract_assignment_status',
    'tract_usable_exploratory',
    'tract_precision_verified',
    'incorporated_place_geoid_2020',
    'incorporated_place_name_2020',
]


def enrich_permits(frame):
    permits = frame.copy()
    permits["permit_row_id"] = np.arange(1, len(permits) + 1)
    permits["record_year"] = pd.to_numeric(permits.issued_date.str.extract(r"^(\d{4})", expand=False), errors="coerce").astype("Int64")
    permits["date_precision"] = np.select([permits.issued_date.str.match(r"^\d{4}-\d{2}-\d{2}$"), permits.issued_date.str.match(r"^\d{4}$")],
                                          ["day", "year"], default="missing_or_other")
    inventory = restore_provenance(permits)
    coordinate_quality(permits)
    tracts = gpd.read_file(CACHE / f"tl_2020_{CONFIG['geoid_prefix']}_tract.zip")
    places = gpd.read_file(CACHE / f"tl_2020_{CONFIG['geoid_prefix']}_place.zip")
    cousub = None
    if "township" in set(permits.place_kind):
        cousub = gpd.read_file(CACHE / f"tl_2020_{CONFIG['geoid_prefix']}_cousub.zip")
    expected = CONFIG["expected_tract_count"]
    if len(tracts) != expected or not tracts.GEOID.str.match(rf"^{CONFIG['geoid_prefix']}\d{{9}}$").all():
        raise ValueError(f"Unexpected {CONFIG['name']} 2020 tract geography "
                         f"(got {len(tracts)} tracts, expected {expected})")
    assign_tracts(permits, tracts, places)
    return permits, tracts, places, inventory, cousub


def main():
    global CONFIG, ANALYSIS, TABLES, METADATA
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state", choices=sorted(STATE_CONFIG), default="06",
                    help="state FIPS to process (default: 06 = California)")
    args = ap.parse_args()
    CONFIG = STATE_CONFIG[args.state]

    ANALYSIS = OUTPUT / "analysis" / ANALYSIS_STATE_DIR[args.state]
    TABLES = ANALYSIS / "tables"
    METADATA = ANALYSIS / "metadata"
    permit_path = OUTPUT / "unified" / CONFIG["permit_file"]
    TABLES.mkdir(parents=True, exist_ok=True)
    METADATA.mkdir(parents=True, exist_ok=True)
    permits = read_csv(permit_path)
    original_columns = [column for column in permits.columns if column not in TRACT_COLUMNS]
    original = permits[original_columns].copy()
    input_sha256 = hashlib.sha256(permit_path.read_bytes()).hexdigest()
    permits, tracts, places, inventory, cousub = enrich_permits(permits)
    crosswalk = jurisdiction_crosswalk(permits, tracts, places, cousub)
    crosswalk.to_csv(table_path("tract2020_jurisdiction_candidates.csv"), index=False)
    inventory.to_csv(table_path("tract2020_source_inventory.csv"), index=False)
    review = (~permits.tract_usable_exploratory | permits.coordinate_precision.eq("precision_unverified") |
              permits.source_status_scope.ne("unknown"))
    permits[review].to_csv(table_path("tract2020_records_for_review.csv"), index=False)
    grid = coverage_table(permits, tracts, crosswalk, inventory)
    audit = permits.groupby("place_name").agg(
        previous_records=("permit_row_id", "size"),
        unique_tract_matches=("tract_match_count", lambda s: s.eq(1).sum()),
        exploratory_usable_records=("tract_usable_exploratory", "sum"),
        precision_verified_records=("tract_precision_verified", "sum"),
        source_county_mismatches=("county_agrees_with_source", lambda s: (~s).sum()))
    # Separate absent/ambiguous coordinates from actual, uniquely matched county discrepancies.
    mismatches = permits[permits.tract_match_count.eq(1) & ~permits.county_agrees_with_source].groupby("place_name").size()
    audit["source_county_mismatches"] = mismatches.reindex(audit.index, fill_value=0)
    audit.to_csv(table_path("tract2020_assignment_summary.csv"))
    pd.testing.assert_frame_equal(original, permits[original_columns])
    write_csv_atomic(permits, permit_path)
    assert not grid.duplicated(["tract_geoid_2020", "record_year"]).any()
    assert grid.observed_permit_records.sum() == (permits.tract_match_count.eq(1) & permits.record_year.notna()).sum()
    assert grid.exploratory_usable_records.sum() == (permits.tract_usable_exploratory & permits.record_year.notna()).sum()
    print(audit.to_string(), flush=True)
    # the DiD sensitivity check compares against the CA PSPS panel (panel.csv);
    # it is a CA-only artifact and is skipped for other states
    effects = compare_statistics(permits) if args.state == "06" else []
    sources = []
    for layer in ["tract", "place"]:
        filename = f"tl_2020_{CONFIG['geoid_prefix']}_{layer}.zip"
        sources.append({"url": f"{URL_ROOT}/{layer.upper()}/{filename}", "sha256": hashlib.sha256((CACHE / filename).read_bytes()).hexdigest()})
    metadata = {
        "boundary_year": 2020, "state": args.state, "geography_sources": sources,
        "permit_coordinate_crs_assumption": "WGS84 EPSG:4326, transformed to TIGER/Line NAD83 EPSG:4269 for spatial joins",
        "input_sha256": input_sha256,
        "records": len(permits), "assignment_status_counts": permits.tract_assignment_status.value_counts().to_dict(),
        "coordinate_precision_counts": permits.coordinate_precision.value_counts().to_dict(),
        "unique_tracts_with_records": permits.loc[permits.tract_match_count.eq(1), "tract_geoid_2020"].nunique(),
        "exploratory_usable_records": int(permits.tract_usable_exploratory.sum()),
        "precision_verified_records": int(permits.tract_precision_verified.sum()),
        "unique_matched_county_mismatches": int((permits.tract_match_count.eq(1) & ~permits.county_agrees_with_source).sum()),
        "coverage_rows": len(grid), "coverage_years": [int(grid.record_year.min()), int(grid.record_year.max())],
        "coverage_rules": {
            "observed_permit_records": "Collected records with one unique coordinate-to-tract match, including coarse or unverified coordinates. Zero is a collected-record count only.",
            "tract_usable_exploratory": "Unique tract, agrees with source county, and no known coarse coordinate. Native/reused coordinates without precision metadata remain unverified.",
            "tract_precision_verified": "Exploratory rule plus cached Google ROOFTOP or RANGE_INTERPOLATED precision.",
            "candidate_source_regions": "2020 city-footprint intersections or county sources with unverified jurisdiction extent. These do not establish coverage.",
            "regions_with_records_this_year": "A candidate source region has at least one dated record somewhere that year. This does not establish complete collection.",
            "regions_with_filename_claimed_period": "A source filename declares a range or a monthly report date including this year. May cover only part of the year. This does not certify collection completeness.",
            "full_tract_year_coverage_confirmed": "False pending source-level evidence of geographic extent, all-status collection and complete annual observation.",
            "annual_complete_coverage_permit_count": "Blank when complete coverage is unverified. Never fill unknown coverage with a true zero.",
            "tract_area_fraction_in_city_2020": "Geometric area intersection, including water. Never use as a population share or as historical jurisdiction evidence.",
        },
        "limitations": [
            "Record dates inherit existing issued/application/open-date fallbacks. Tract mapping does not validate issuance dates or installations.",
            "Historical records are assigned to fixed 2020 geography. City annexations are not reconstructed.",
            "No tract denominator or population rate is inferred from tracts that happen to contain permits.",
            "No project-level deduplication is introduced. Existing permits and model cohort are preserved for comparison.",
            "DiD sensitivity retains the old county-level model and county-clustered inference. It is not a tract-level treatment model or a new bootstrap run.",
        ], "did_sensitivity": effects,
    }
    (METADATA / "tract2020_metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: metadata[k] for k in ["records", "assignment_status_counts", "coordinate_precision_counts", "unique_tracts_with_records", "exploratory_usable_records", "precision_verified_records", "unique_matched_county_mismatches", "coverage_rows"]}, indent=2), flush=True)
    if effects:
        print(pd.DataFrame(effects).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()

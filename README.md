# ShadowGrids

Household backup-generator permits and power outages. All commands run from the repository root.

## Layout

```text
code/
  fetch/       EAGLE-I and public permit-data fetchers
  permits/     raw-permit parsing, feature extraction, normalization, geocoding
  analysis/    outage–permit analyses, coverage, population/tract analyses
  map/         map data and figure generation (see code/map/README.md)
tests/         structure smoke tests and unified-table validation
data/
  raw/
    eaglei/{CA,PA,TX}/            EAGLE-I 15-minute raw rows, by state (local, not in Git)
    permits/{CA,PA,TX,FL,LA}/     raw permit drop folders, by state (local, not in Git)
  processed/                      county-day outage tables (main table tracked in Git)
  legacy/                         NTL-era legacy state tables (kept locally)
output/
  unified/       permits_unified.csv, permits_CA.csv, permits_TX.csv, ...
  analysis/      CA/ PA/ TX/ all/, each with metadata/ tables/ figures/; cross-state tables in all/tables/
  map/           cache/ (coordinate cache and geocode queues), web/ (map demo)
  cache/         parser/ (incremental permit-parse cache), geography_2020/ (TIGER geography cache)
```

`permits_unified.csv` is the parsed cross-state nine-column base table (48,028 rows / 51 regions).
`permits_CA.csv` / `permits_TX.csv` / `permits_PA.csv` / `permits_FL.csv` / `permits_LA.csv` are the
per-state 34-column extension tables (build 12 columns → features 16 → tract enrichment 34).

## Common commands

```bash
.venv/bin/python code/permits/parse_original_files.py        # incrementally parse the drop folders
.venv/bin/python code/permits/build_permits_CA.py            # or build_permits_TX.py
.venv/bin/python code/permits/extract_features.py --input output/unified/permits_CA.csv
.venv/bin/python code/analysis/tract2020_analysis.py --state 06   # CA; --state 48 = TX
.venv/bin/python code/map/make_map_demo.py
.venv/bin/python code/analysis/analysis.py                   # event–bump correlation
.venv/bin/python code/analysis/analysis_seasonal.py          # seasonal adjustment / exposure panel / SCE diagnostic
.venv/bin/python -m http.server 8899 -d output/map/web
```

Fetchers: `code/fetch/fetch_eaglei.py --state 06|48` and `code/fetch/fetch_texas_permits.py`.
Google geocoding costs money; run `code/permits/geocode_google.py` manually with a key only when
coordinates need refreshing.

The parse cache lives in `output/cache/parser/`. Moving a raw file changes its relpath, so the parser
re-parses moved files (results should be identical; verify with row counts). The outage denominator
is the 2022 modeled county customer count shipped with EAGLE-I (DQI file).

## Data conventions

- Treated counties (PSPS list) draw from county building-department exports ≈ whole county; control
  counties are mostly city concatenations (LA/Orange, ...) rolled up to the county by
  `county_fips`; see the `county_agrees_with_source` audit in tract2020.
- In unincorporated Texas, residential electrical permits are not legally required at the county
  level ("no data" is a legal gap, not missing data).
- Sugar Land: one installation ≈ 3 permits (ELECTRICAL/PLUMBING/GENERATOR work classes).
- Amarillo deferred: the old layout (2008–2022) has no electrical permits; the new layout averages
  only ~1 generator record per month.

The nighttime-lights (NTL) floor study — an earlier design that failed its pre-registered
detection gate — is archived with its results in `docs/ntl/`; legacy NTL-era permit tables live in
`data/legacy/`.

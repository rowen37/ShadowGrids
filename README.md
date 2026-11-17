# ShadowGrid — generator permits vs outages

- `data/permits_unified.csv` — 8,302 generator permits, 16 regions, unified schema
  (region, county_fips, permit_id, issued_date, address, city, longitude, latitude, description, source_file)
- `data/eaglei_county_daily.csv` — EAGLE-I daily county-max outage fraction, 14 counties, 2014-11→2025-12
- `analysis.py` — the single kept analysis: major-outage events vs subsequent permit issuance
  (90-day pre/post bump; event-magnitude ↔ bump correlation with permutation inference)

Run: `.venv/bin/python analysis.py` → prints region/event tables, writes `outputs_correlation/event_bumps.csv`.

All NTL-era code/outputs live in `../ShadowGrid_archive_2026-11-17/`.

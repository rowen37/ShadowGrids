# BTM-disaster-modeling

**What keeps the lights on?** Identifying and quantifying the *outage-persistent
illumination layer* of urban electricity systems from satellite observation —
and testing its consistency with behind-the-meter (BTM) self-generation using
independent generator-permit anchors.

Target venue: IEEE BigData 2026 Special Session on Neo Urban Metabolism.

## Structure

```
frozen_config.json        ← all thresholds & decisions, frozen before anchor use
code/
  stage1_screening.py         eligibility screening, legacy 26-event pool
  stage1_screening_2425.py    eligibility screening, new 2022/2024/2025 candidates
  gee_export_ntl.py           own-recipe VIIRS Black Marble export (20 events)
data/
  raw/                     (gitignored; public sources, see provenance below)
  result/
    stage1_screening.csv       legacy pool verdicts
    stage1_screening_new.csv   new-candidate verdicts
```

## Study design (one-line each)

1. **Measurement** — F(x) = median NTL on deep-interruption nights / baseline
   median; deep nights defined by EAGLE-I county outage fraction (≥0.8×peak).
2. **Phenomenon** — persistent-illumination units detected against
   placebo-calibrated thresholds (pseudo-windows within the pre period).
3. **Attribution** — anchor-supervised separability test (generator permits /
   facility anchors vs matched controls), monotone-prior logistic model.
4. **Resolution** — commercial → residential signal attenuation hypothesis.
5. **Replication** — San Juan spatial rank stability across Fiona 2022 and the
   April 2025 island blackout (two independent interruptions, same territory).
6. **Application** — resilience curve decomposition R(t) = G(t) + floor.

## Data provenance (no third-party code executed)

| data | source |
|---|---|
| NTL imagery | NASA VIIRS Black Marble VNP46A2 via GEE (own exports, proj `btm-modeling`) |
| Outages | EAGLE-I official (figshare 24237376 raw 15-min; 2014–2023 episode-level from public repo copy for screening) |
| Households | Census ACS 2022 B11001_001E |
| Counties | Census TIGER 2020 |
| Generator anchors | Miami-Dade Open Data (permits), OSM (facility anchors) |

Known data caveats are recorded in `frozen_config.json` (EAGLE-I has no Puerto
Rico before 2022; PR outage fractions use within-county patterns only).

## Status

- [x] Stage 1 eligibility screening: 20-event pool frozen
- [x] GEE exports: 80/80 tasks completed (Drive folder `floor_study_ntl`)
- [ ] TIF verification protocol (own exports vs reference downloads)
- [ ] E3 measurement layer (F, temporal descriptors, placebo)
- [ ] E4 phenomenon gate G1 → E5 attribution → E6 resolution → E7 replication

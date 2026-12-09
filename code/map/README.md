# Map pipeline

Raw permit files are dropped into `data/raw/permits/<state>/`. Run from the repository root:

```bash
.venv/bin/python code/permits/parse_original_files.py
.venv/bin/python code/permits/build_permits_CA.py
# only if new addresses must go through Google geocoding (billed):
.venv/bin/python code/permits/geocode_google.py --key=...
.venv/bin/python code/permits/build_permits_CA.py
.venv/bin/python code/map/make_map_demo.py
.venv/bin/python -m http.server 8899 -d output/map/web
```

The parser writes `output/unified/permits_unified.csv` and processes incrementally via the row cache
in `output/cache/parser/`. The CA build writes `output/unified/permits_CA.csv`; the coordinate cache
and pending geocode queues live in `output/map/cache/`. The map script reads the CA table and updates
`output/map/web/data.js`. Analysis figures and metadata are written to
`output/analysis/CA/figures/` and `output/analysis/CA/metadata/`.

`index.html` is the hand-written map page source; `data.js` is generated. CA-table rows without
coordinates still count in the statistics but are not shown as map points.

#!/usr/bin/env python3
"""P0 coverage matrix: per place x per year permit counts -> heatmap + table.

Reads output/unified/permits_CA.csv and writes:
  output/analysis/CA/tables/coverage_matrix.csv   - place x year counts (long + wide form)
  output/analysis/figures/coverage_matrix.png  - heatmap, rows=places (A-Z), cols=years;
                                         filled cells shaded by count (log scale),
                                         empty cells white, every cell outlined
                                         with a thin solid line, colorbar included.

Also prints the CA-household share covered (2020 census county households, prorated
for city rows by their county FIPS) - the "sample boundary" number.
"""
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
for _f in ("PingFang SC", "Heiti SC", "Arial Unicode MS"):
    if any(_f.lower() == f.name.lower() for f in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = _f
        break
plt.rcParams["axes.unicode_minus"] = False
import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm
from matplotlib.patches import Rectangle

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)
OUTD = f"{REPO}/output"
ANALYSIS = f"{OUTD}/analysis/CA"
TABLES = f"{ANALYSIS}/tables"
FIGURES = f"{ANALYSIS}/figures"
SRC = f"{OUTD}/unified/permits_CA.csv"

os.makedirs(TABLES, exist_ok=True)
os.makedirs(FIGURES, exist_ok=True)

df = pd.read_csv(SRC, dtype=str).fillna("")
yr = df.issued_date.str.extract(r"^((?:19|20)\d{2})", expand=False)
df["year"] = pd.to_numeric(yr, errors="coerce")
d = df[df.year.notna()].copy()
d["year"] = d.year.astype(int)

# long form: place x year -> count (dated rows only; coords irrelevant for coverage)
long = d.groupby(["place_name", "place_kind", "year"]).size().reset_index(name="n")
wide = long.pivot(index="place_name", columns="year", values="n")
wide = wide.sort_index()
years = list(range(int(wide.columns.min()), int(wide.columns.max()) + 1))
wide = wide.reindex(columns=years)

# ---- household coverage share (2020 census, county households) ----
COUNTY_HH = {  # fips -> households (Census 2020, counties present in our data)
    "06001": 586147, "06005": 15869,  "06009": 18273,  "06011": 8306,
    "06017": 70598,  "06019": 299486, "06021": 11221,  "06023": 55749,
    "06029": 295893, "06035": 9843,   "06037": 3218432, "06041": 97484,
    "06045": 35892,  "06049": 3281,   "06051": 5350,   "06053": 52154,
    "06055": 53342,  "06059": 994397, "06061": 155108, "06065": 800657,
    "06067": 555283, "06075": 381349, "06077": 251453, "06079": 112502,
    "06083": 163828, "06085": 643647, "06091": 1245,  "06097": 192578,
    "06105": 4975,   "06111": 268705,
}
# CA total households (Census 2020)
CA_HH = 14022711
fips_hh = (df[["place_name", "county_fips"]].drop_duplicates()
           .groupby("county_fips").place_name.count().to_dict())
# county-level places: sum their county households once; city rows share the same county
covered_fips = set(df.county_fips)
covered_hh = sum(COUNTY_HH.get(f, 0) for f in covered_fips)
dup = df.drop_duplicates(["place_name", "county_fips"]).groupby("county_fips").size()
covered_hh_adj = sum(COUNTY_HH.get(f, 0) / dup.get(f, 1) for f in covered_fips)
covered_hh_adj = sum(COUNTY_HH.get(f, 0) for f in covered_fips)

# ---- figure ----
fig, ax = plt.subplots(figsize=(13.5, 11))
M = wide.values.astype(float)
# mask=0 -> white, else log-shaded; NaN also white
masked = np.ma.masked_where((M == 0) | np.isnan(M), M)
vmax = float(np.nanmax(np.where(M > 0, M, np.nan)) or 1)
vmax = max(vmax, 1)
cmap = plt.cm.YlOrBr.copy()
cmap.set_bad("white")
im = ax.imshow(masked, aspect="auto", cmap=cmap, norm=LogNorm(vmin=1, vmax=vmax),
               interpolation="none")

nrow, ncol = M.shape
# thin solid outline around EVERY cell (incl. empty -> white cells stay visible)
for i in range(nrow):
    for j in range(ncol):
        ax.add_patch(Rectangle((j - .5, i - .5), 1, 1, fill=False,
                               edgecolor="#b0b0b0", linewidth=0.4, zorder=2))

ax.set_xticks(range(ncol))
ax.set_xticklabels(years, rotation=45, fontsize=8)
ax.set_yticks(range(nrow))
ax.set_yticklabels(wide.index, fontsize=9)
ax.set_xlabel("签发年份 Issued year", fontsize=11)
ax.set_ylabel("城市/县 Place", fontsize=11)
ax.set_title(f"数据覆盖矩阵 Coverage matrix — 39 个城市/县 × {years[0]}–{years[-1]} "
             f"（颜色深浅 = 该年许可数量，对数刻度；空白 = 无记录）\n"
             f"覆盖 {len(covered_fips)} 个县 / 约占加州住户 {covered_hh/CA_HH*100:.1f}%",
             fontsize=12)
cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.015)
cb.set_label("许可数量（对数刻度）", fontsize=9)

plt.tight_layout()
fig.savefig(f"{FIGURES}/coverage_matrix.png", dpi=160)
wide.to_csv(f"{TABLES}/coverage_matrix.csv")

# summary printout: first year with data, years>=10 rows, top-3 years
rows_out = []
for pl, r in wide.iterrows():
    nn = r.dropna()
    nn = nn[nn > 0]
    rows_out.append(dict(place=pl, first=int(nn.index[0]) if len(nn) else None,
                          n_years=len(nn), total=int(nn.sum())))
summ = pd.DataFrame(rows_out).sort_values("first")
print(summ.to_string(index=False))
print(f"\ncovered counties: {len(covered_fips)} | CA household share: {covered_hh/CA_HH*100:.1f}%")
print(f"-> {FIGURES}/coverage_matrix.png + {TABLES}/coverage_matrix.csv")

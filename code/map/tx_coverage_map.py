#!/usr/bin/env python3
"""TX generator-permit data coverage map (one-off viz, 2026-12).

Lights up the counties where the project has bulk generator-permit data via
the city's official open-data portal (city footprint outlined, coverage% =
city households / county households, ACS 2022 B11001).  A second, lighter tier
marks counties whose cities have online permit portals but search-only access
(no bulk export).  Harris County is hatched: the portal exists but exposes no
work descriptions, so bulk data requires a Texas Public Information Act request.

Geography: TIGER 2020 (tl_2020_us_county.zip, tl_2020_48_place.zip) from
output/geography_cache_2020/.  Figure -> output/analysis/figures/tx_coverage_map.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm
import geopandas as gpd

CODE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.dirname(CODE)
REPO = os.path.dirname(PIPE)
CACHE = f"{REPO}/output/cache/geography_2020"
FIGS = f"{REPO}/output/analysis/TX/figures"

for _f in ("PingFang SC", "Heiti SC", "Arial Unicode MS"):
    if any(_f.lower() == x.name.lower() for x in fm.fontManager.ttflist):
        plt.rcParams["font.family"] = _f
        break
plt.rcParams["axes.unicode_minus"] = False

# county fips -> (city name, place GEOID, city-HH share of county-HH %)
BULK = {
    "48113": ("Dallas", "4819000", 54),
    "48439": ("Fort Worth", "4827000", 43),
    "48029": ("San Antonio", "4865000", 74),
    "48453": ("Austin", "4805000", 79),
    "48157": ("Sugar Land", "4870808", 14),
}
# verified online portals without bulk export (Accela ACA / eTRAKiT / EnerGov)
SEARCH_ONLY = {"48141": "El Paso", "48085": "Collin", "48167": "Galveston",
               "48491": "Williamson", "48309": "McLennan"}
HARRIS = "48201"

counties = gpd.read_file(f"{CACHE}/tl_2020_us_county.zip")
tx = counties[counties.STATEFP == "48"].copy()
places = gpd.read_file(f"{CACHE}/tl_2020_48_place.zip")

fig, ax = plt.subplots(figsize=(9.8, 9.2))
tx.plot(ax=ax, color="#efefef", edgecolor="white", linewidth=0.5)

tx[tx.GEOID.isin(SEARCH_ONLY)].plot(ax=ax, color="#cfe3f5", edgecolor="white",
                                    linewidth=0.5)
tx[tx.GEOID == HARRIS].plot(ax=ax, color="#f6d7d3", edgecolor="#c0392b",
                            linewidth=0.9, hatch="///")
covered = tx[tx.GEOID.isin(BULK)]
covered.plot(ax=ax, color="#f5b26b", edgecolor="#b8722c", linewidth=0.8)

city_polys = places[places.GEOID.isin({v[1] for v in BULK.values()})
                    & places.CLASSFP.str.startswith("C")]
city_polys.plot(ax=ax, color="none", edgecolor="#8a4b12", linewidth=1.0)

for fips, (city, pid, share) in BULK.items():
    poly = city_polys[city_polys.GEOID == pid]
    if poly.empty:
        continue
    c = poly.geometry.iloc[0].representative_point()
    ax.annotate(f"{city}\n{share}%", xy=(c.x, c.y), ha="center", fontsize=10.5,
                fontweight="bold", color="#5c3210")

h = tx[tx.GEOID == HARRIS].geometry.iloc[0].representative_point()
ax.annotate("Harris (Houston)\n门户无描述字段\n需 PIA 申请", xy=(h.x, h.y), ha="center",
            fontsize=9.5, color="#8a1f14", fontweight="bold")

handles = [
    plt.Rectangle((0, 0), 1, 1, color="#f5b26b", ec="#b8722c", label="已入库：市级开放数据门户（批量 API/CSV）"),
    plt.Rectangle((0, 0), 1, 1, color="#cfe3f5", ec="white", label="有门户：仅在线逐条检索"),
    plt.Rectangle((0, 0), 1, 1, color="#f6d7d3", ec="#c0392b", hatch="///", label="门户不可用（需公共记录申请）"),
    plt.Rectangle((0, 0), 1, 1, color="#efefef", ec="white", label="无公开许可数据"),
]
ax.legend(handles=handles, loc="lower left", fontsize=9.5, framealpha=0.95)
ax.set_title("德州发电机许可数据覆盖（2026-12）", fontsize=14)
ax.text(0.01, 0.012, "标签% = 该市家庭数占全县家庭数比例（ACS 2022 B11001）；橙县内的深色轮廓 = 市边界",
        transform=ax.transAxes, fontsize=8.5, color="#444")
ax.set_axis_off()

os.makedirs(FIGS, exist_ok=True)
fig.tight_layout()
fig.savefig(f"{FIGS}/tx_coverage_map.png", dpi=160, bbox_inches="tight")
print(f"saved: {FIGS}/tx_coverage_map.png")

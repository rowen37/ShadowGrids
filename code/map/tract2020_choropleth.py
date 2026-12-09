#!/usr/bin/env python3
"""Two-panel 2020-tract choropleth of collected permits and permits per 1,000 people.

Run .venv/bin/python dynamic_map/code/tract2020_choropleth.py.
Population cache is the Census2020/tigerWMS_Census2020 tract layer, POP100.
Absent sample records remain distinct from confirmed zero permits.
"""
import hashlib
import json
from pathlib import Path

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LogNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

OUTPUT = Path(__file__).resolve().parents[2] / "output"
ANALYSIS = OUTPUT / "analysis" / "CA"
TABLES = ANALYSIS / "tables"
METADATA = ANALYSIS / "metadata"
FIGURES = ANALYSIS / "figures"
CACHE = OUTPUT / "cache" / "geography_2020"
POPULATION_URL = "https://tigerweb.geo.census.gov/arcgis/rest/services/Census2020/tigerWMS_Census2020/MapServer/6/query"
NO_SOURCE = "#aeb7bf"
UNKNOWN = "#e7eaed"
QUALITY_ONLY = "#e8dfcc"
UNDEFINED = "#ebe1ef"
TREATED = "#b43144"
CONTROL = "#2b709d"
RATE_COLOR_CAP = 100


def build_table():
    tracts = gpd.read_file(CACHE / "tl_2020_06_tract.zip")
    response = json.loads((CACHE / "tract_population_2020_tigerweb.json").read_text())
    if response.get("error") or response.get("exceededTransferLimit"):
        raise ValueError("Population query failed or was truncated")
    population = pd.DataFrame([feature["attributes"] for feature in response["features"]])
    if len(population) != 9129 or population.GEOID.duplicated().any():
        raise ValueError("Expected all 9,129 California 2020 tracts exactly once")
    if population.POP100.sum() != 39_538_223 or population.HU100.sum() != 14_392_140:
        raise ValueError("2020 tract population or housing does not reconcile to the state total")
    table = tracts.merge(population, on="GEOID", how="left", validate="one_to_one")
    if table.POP100.isna().any():
        raise ValueError("Missing population for a 2020 tract")
    permits = pd.read_csv(OUTPUT / "unified" / "permits_CA.csv", dtype=str, keep_default_na=False)
    dated = permits[permits.record_year.ne("")]
    unique = dated[dated.tract_match_count.eq("1")]
    selected = dated[dated.tract_usable_exploratory.eq("True")]
    raw_counts = unique.groupby("tract_geoid_2020").size()
    counts = selected.groupby("tract_geoid_2020").size()
    table["all_unique_matched_dated_records"] = table.GEOID.map(raw_counts).fillna(0).astype(int)
    table["permit_records"] = table.GEOID.map(counts).fillna(0).astype(int)
    crosswalk = pd.read_csv(TABLES / "tract2020_jurisdiction_candidates.csv", dtype=str)
    candidates = crosswalk.groupby("tract_geoid_2020").region.agg(lambda s: "|".join(sorted(set(s))))
    table["candidate_source_regions"] = table.GEOID.map(candidates).fillna("")
    table["coverage_class"] = np.select(
        [table.permit_records.gt(0), table.all_unique_matched_dated_records.gt(0), table.candidate_source_regions.ne("")],
        ["records_present_completeness_unverified", "only_excluded_coordinate_records", "no_records_completeness_unverified"],
        default="no_source_identified")
    # A sample zero is not an observed population zero. Keep its rate missing.
    rate_valid = table.permit_records.gt(0) & table.POP100.gt(0)
    table["permits_per_1000_residents"] = np.nan
    table.loc[rate_valid, "permits_per_1000_residents"] = table.loc[rate_valid, "permit_records"] * 1_000 / table.loc[rate_valid, "POP100"]
    table["small_population_flag"] = table.POP100.gt(0) & table.POP100.lt(1_000)
    table["rate_undefined_zero_population"] = table.permit_records.gt(0) & table.POP100.eq(0)
    table["confirmed_true_zero"] = False
    table["boundary_year"] = 2020
    table["population_year"] = 2020
    table["period_start_year"] = int(dated.record_year.min())
    table["period_end_year"] = int(dated.record_year.max())
    table["county_fips_2020"] = table.GEOID.str[:5]
    if table.permit_records.sum() != len(selected):
        raise ValueError("Plotted counts do not reconcile to selected permits")
    return table, permits, selected


def draw_map(axis, table, county_boundaries, column, norm):
    axis.set_facecolor("white")
    table.plot(ax=axis, color=NO_SOURCE, edgecolor="white", linewidth=0.025, rasterized=True)
    unknown = table.coverage_class.eq("no_records_completeness_unverified")
    if unknown.any():
        table[unknown].plot(ax=axis, color=UNKNOWN, edgecolor="#c1c8ce", linewidth=0.04, hatch="///", rasterized=True)
    quality = table.coverage_class.eq("only_excluded_coordinate_records")
    if quality.any():
        table[quality].plot(ax=axis, color=QUALITY_ONLY, edgecolor="white", linewidth=0.03, rasterized=True)
    positive = table[column].gt(0)
    table[positive].plot(ax=axis, column=column, cmap="YlOrRd", norm=norm,
                         edgecolor="#f7f3e9", linewidth=0.06, rasterized=True)
    if column == "permits_per_1000_residents":
        small = table.small_population_flag & positive
        table[small].plot(ax=axis, facecolor="none", edgecolor="#5b5061", hatch="xxx", linewidth=0.25, rasterized=True)
        zero_pop = table.rate_undefined_zero_population
        if zero_pop.any():
            table[zero_pop].plot(ax=axis, color=UNDEFINED, edgecolor="#785f87", hatch="...", linewidth=0.25, rasterized=True)
    county_boundaries.boundary.plot(ax=axis, color="#7e8993", linewidth=0.25)
    for treated, color in [(0, CONTROL), (1, TREATED)]:
        boundary = county_boundaries[county_boundaries.treated.eq(treated)]
        boundary.boundary.plot(ax=axis, color=color, linewidth=0.85)
    axis.set_aspect("equal")
    axis.set_axis_off()


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    METADATA.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    for font in ["PingFang SC", "Heiti SC", "Arial Unicode MS"]:
        if any(font.lower() == entry.name.lower() for entry in fm.fontManager.ttflist):
            plt.rcParams["font.family"] = font
            break
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["hatch.linewidth"] = 0.22
    table, permits, selected = build_table()
    export = table.drop(columns="geometry").rename(columns={"GEOID": "tract_geoid_2020", "POP100": "population_2020", "HU100": "housing_units_2020"})
    export.to_csv(TABLES / "tract2020_choropleth_data.csv", index=False)
    table = table.to_crs("EPSG:3310")
    panel = pd.read_csv(TABLES / "panel.csv", dtype={"county_fips": str})
    groups = panel[["county_fips", "treated"]].drop_duplicates().set_index("county_fips").treated
    county_boundaries = table[["county_fips_2020", "geometry"]].dissolve(by="county_fips_2020").reset_index()
    county_boundaries["treated"] = county_boundaries.county_fips_2020.map(groups)

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 11.2))
    columns = ["permit_records", "permits_per_1000_residents"]
    titles = ["Panel A  累计许可记录数", "Panel B  每千名居民的累计许可记录数"]
    norms = []
    for axis, column, title in zip(axes, columns, titles):
        positive = table.loc[table[column].gt(0), column]
        is_rate = column == "permits_per_1000_residents"
        vmax = RATE_COLOR_CAP if is_rate else float(positive.max())
        norm = LogNorm(vmin=float(positive.min()), vmax=vmax, clip=True)
        norms.append(norm)
        draw_map(axis, table, county_boundaries, column, norm)
        axis.set_title(title, loc="left", fontsize=14, pad=10, fontweight="bold")
        bounds = table.total_bounds
        axis.set_xlim(bounds[0] - 15_000, bounds[2] + 15_000)
        axis.set_ylim(bounds[1] - 10_000, bounds[3] + 10_000)
        mappable = matplotlib.cm.ScalarMappable(norm=norm, cmap="YlOrRd")
        colorbar = fig.colorbar(mappable, ax=axis, orientation="horizontal", fraction=0.035,
                               pad=0.025, aspect=35, extend="max" if is_rate else "neither")
        ticks = [0.1, 1, 10, 50, RATE_COLOR_CAP] if is_rate else [1, 5, 20, 100, float(positive.max())]
        ticks = sorted(set(value for value in ticks if norm.vmin <= value <= norm.vmax))
        colorbar.set_ticks(ticks)
        labels = [f"{value:g}" for value in ticks]
        if is_rate:
            labels[-1] = f"{RATE_COLOR_CAP:g}+"
        colorbar.set_ticklabels(labels)
        colorbar.minorticks_off()
        colorbar.set_label("许可记录数（正值对数色阶）" if column == "permit_records" else
                           f"许可记录数 / 千人（对数色阶，上限 {RATE_COLOR_CAP:g}+）", fontsize=10)

    handles = [
        Patch(facecolor=NO_SOURCE, edgecolor="none", label="未识别到来源"),
        Patch(facecolor=UNKNOWN, edgecolor="#aab3bc", hatch="///", label="无记录，覆盖未核实"),
        Patch(facecolor=QUALITY_ONLY, edgecolor="none", label="仅有待核查定位记录"),
        Patch(facecolor="white", edgecolor="#5b5061", hatch="xxx", label="人口 < 1,000（右图）"),
        Patch(facecolor=UNDEFINED, edgecolor="#785f87", hatch="...", label="人口为零，率无法计算"),
        Line2D([0], [0], color=TREATED, lw=1.2, label="处理组县（原 DiD 样本）"),
        Line2D([0], [0], color=CONTROL, lw=1.2, label="对照组县（原 DiD 样本）"),
    ]
    fig.suptitle("加州备用电源许可的 Census tract 空间分布", x=0.07, y=0.97, ha="left", fontsize=19, fontweight="bold")
    fig.text(0.07, 0.935, f"已收录记录 {len(selected):,} 条 · {int(table.period_start_year.iloc[0])}–{int(table.period_end_year.iloc[0])} 年 · 2020 年固定 tract 边界与人口", fontsize=11, color="#4c5966")
    fig.legend(handles=handles, loc="lower left", bbox_to_anchor=(0.06, 0.065), ncol=4,
               frameon=False, fontsize=9, handlelength=2, columnspacing=1.6, labelspacing=1.1)
    fig.text(0.07, 0.06,
             "灰色和阴影区域均不作为真实零值。本次尚无已确认完整覆盖的零许可 tract。2026 年为截至各来源导出日的部分年度。\n"
             "来源覆盖年限不同，颜色表示已收录记录的强度。保留精度未核实的原生／复用坐标，排除已知粗定位、跨县冲突及日期缺失。\n"
             f"右图超过 {RATE_COLOR_CAP:g}／千人的 tract 使用最深色。最高三处仅有 4–30 名常住居民，记录涉及主题乐园、机场及通信设施。\n"
             "小人口区的比率可能很不稳定。人口与边界来源为 U.S. Census Bureau，均为 2020 年。投影为 California Albers（EPSG:3310）。",
             fontsize=8.7, color="#4c5966", va="top", linespacing=1.6)
    fig.subplots_adjust(left=0.05, right=0.97, top=0.89, bottom=0.18, wspace=0.12)
    destination = FIGURES / f"tract2020_counts_population_choropleth_cap{RATE_COLOR_CAP:g}.png"
    fig.savefig(destination, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.22)
    plt.close(fig)
    metadata = {
        "boundary_year": 2020, "population_year": 2020,
        "population_source": POPULATION_URL,
        "population_query": {"where": "STATE='06'", "outFields": "GEOID,POP100,HU100", "returnGeometry": "false"},
        "population_cache_sha256": hashlib.sha256((CACHE / "tract_population_2020_tigerweb.json").read_bytes()).hexdigest(),
        "population_total": int(table.POP100.sum()), "total_tracts": len(table),
        "permit_records_plotted": len(selected), "positive_count_tracts": int(table.permit_records.gt(0).sum()),
        "positive_rate_tracts": int(table.permits_per_1000_residents.gt(0).sum()),
        "positive_count_tracts_with_population_under_1000": int((table.permit_records.gt(0) & table.small_population_flag).sum()),
        "positive_count_tracts_with_zero_population": int(table.rate_undefined_zero_population.sum()),
        "records_in_zero_population_tracts": int(table.loc[table.rate_undefined_zero_population, "permit_records"].sum()),
        "coverage_class_counts": table.coverage_class.value_counts().to_dict(),
        "excluded_missing_or_invalid_date": int((permits.tract_usable_exploratory.eq("True") & permits.record_year.eq("")).sum()),
        "color_scale": [{"column": column, "vmin": norm.vmin, "vmax": norm.vmax, "type": "log"} for column, norm in zip(columns, norms)],
        "rate_color_cap": RATE_COLOR_CAP,
        "tracts_above_rate_color_cap": int(table.permits_per_1000_residents.gt(RATE_COLOR_CAP).sum()),
        "raw_rate_max": float(table.permits_per_1000_residents.max()),
        "display_capping_rule": "Raw rates are retained in the CSV. Rates at or above the color cap use the deepest color. The rate colorbar has an upper extension and a cap+ label.",
        "extreme_rate_review": {
            "06059980000": "Population 30, 14 permits. Descriptions include Disneyland service areas, events and convention-center work.",
            "06037980028": "Population 11, 4 permits. Descriptions include LAWA Parking Lot C, laydown yard and construction-trailer generation.",
            "06037980038": "Population 4, 1 permit. Description identifies an LA-RICS first-responder communication site.",
        },
        "interpretation": "Cumulative collected permit records and sample-record rates. Completeness, unique installations and causal PSPS effects are unverified.",
        "rate_formula": "permit_records / 2020_POP100 * 1000, defined only for positive collected counts and positive population",
        "small_population_rule": "Flag, retain and crosshatch positive-rate tracts with 0 < population < 1000. No smoothing or denominator flooring.",
        "outline_source": "Existing panel.csv county treatment assignments. County outlines do not encode circuit-level exposure.",
    }
    (METADATA / f"tract2020_choropleth_cap{RATE_COLOR_CAP:g}_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(metadata, ensure_ascii=False, indent=2))
    print(destination)


if __name__ == "__main__":
    main()

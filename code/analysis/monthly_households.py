#!/usr/bin/env python3
"""Plot the existing monthly permit sample per 1,000 Census 2020 households.

Run .venv/bin/python code/analysis/monthly_households.py.
The county cohort and month-specific observation windows come from panel.csv.
Households are occupied housing units in the official 2020 Census PL94 table.
"""
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl import load_workbook

OUTPUT = Path(__file__).resolve().parents[2] / "output"
ANALYSIS = OUTPUT / "analysis" / "CA"
TABLES = ANALYSIS / "tables"
METADATA = ANALYSIS / "metadata"
FIGURES = ANALYSIS / "figures"
SOURCE = OUTPUT / "cache/geography_2020/2020Census_C1_Summary_RedistrictingFile.xlsx"
SOURCE_URL = "https://dof.ca.gov/media/docs/forecasting/Demographics/2020-census-data/2020Census_C1_Summary_RedistrictingFile.xlsx"


def main():
    TABLES.mkdir(parents=True, exist_ok=True)
    METADATA.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    workbook = load_workbook(SOURCE, read_only=True, data_only=True)
    rows = list(workbook["Table C1 - Summary"].values)
    workbook.close()
    if rows[9][7] != "Occupied Housing Units (Households)":
        raise ValueError("Unexpected household table schema")
    county_rows = [
        {"county_fips": row[11] + row[12], "county_name": row[0],
         "households_2020": int(row[7]), "population_2020": int(row[1])}
        for row in rows if len(row) > 12 and row[10] == "050"
    ]
    counties = pd.DataFrame(county_rows)
    state = next(row for row in rows if len(row) > 10 and row[10] == "040")
    if len(counties) != 58 or counties.households_2020.sum() != int(state[7]):
        raise ValueError("County households do not reconcile to the state total")
    panel = pd.read_csv(TABLES / "panel.csv", dtype={"county_fips": str})
    if panel.duplicated(["county_fips", "y", "m"]).any():
        raise ValueError("Expected one row per county and month")
    panel = panel.merge(counties, on="county_fips", how="left", validate="many_to_one")
    if panel.households_2020.isna().any() or panel.households_2020.le(0).any():
        raise ValueError("Every included county needs a positive household denominator")
    monthly = panel.groupby(["y", "m", "treated"], as_index=False).agg(
        permits=("permits", "sum"), households_2020=("households_2020", "sum"),
        counties_observed=("county_fips", "nunique"))
    monthly["permits_per_1000_households"] = monthly.permits * 1_000 / monthly.households_2020
    monthly["date"] = pd.to_datetime(dict(year=monthly.y, month=monthly.m, day=1))
    monthly = monthly.sort_values(["treated", "date"])
    for column in ["permits", "permits_per_1000_households"]:
        monthly[column + "_12m_mean"] = monthly.groupby("treated")[column].transform(
            lambda values: values.rolling(12, center=True, min_periods=6).mean())

    for font in ["PingFang SC", "Heiti SC", "Arial Unicode MS"]:
        if any(font.lower() == item.name.lower() for item in fm.fontManager.ttflist):
            plt.rcParams["font.family"] = font
            break
    plt.rcParams["axes.unicode_minus"] = False
    fig, axes = plt.subplots(2, 1, figsize=(13.5, 8.2), sharex=True)
    for treated, color, label in [(1, "#c0392b", "Treated (PG&E phase-1 PSPS counties)"),
                                   (0, "#2a7ab0", "Control")]:
        group = monthly[monthly.treated.eq(treated)]
        for axis, column in zip(axes, ["permits", "permits_per_1000_households"]):
            axis.plot(group.date, group[column], lw=0.8, color=color, alpha=0.5)
            axis.plot(group.date, group[column + "_12m_mean"], lw=2.2, color=color, label=label)
    for axis in axes:
        axis.axvline(pd.Timestamp("2019-10-01"), color="#e07b2a", lw=1.1, ls="--", label="PSPS (Oct 2019)")
        axis.axvline(pd.Timestamp("2017-10-01"), color="#c0392b", lw=1, ls=":", label="North Bay fires (Oct 2017)")
        axis.set_ylim(bottom=0)
        axis.margins(y=0.12)
        axis.legend(fontsize=9, loc="upper left")
    axes[0].set_title("Monthly residential backup-power permit records in the sample", fontsize=11)
    axes[0].set_ylabel("Permit records")
    axes[1].set_title("Permits per 1,000 households per month", fontsize=11)
    axes[1].set_ylabel("Permits per 1,000 households")
    axes[1].set_xlabel("Year")
    axes[1].xaxis.set_major_locator(mdates.YearLocator(5))
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.suptitle("Residential backup-power permit records, California sample jurisdictions", fontsize=13)
    fig.text(0.5, 0.025,
             "Thin lines: monthly values; thick lines: 12-month centered moving average. "
             "Denominator: sum of 2020 Census occupied housing units across counties present each month.\n"
             "Some counties include only part of their jurisdictions. Records are not yet deduplicated "
             "per residential project. Source: CA DOF, 2020 Census Table C1.",
             ha="center", va="bottom", fontsize=9)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(FIGURES / "a1_monthly_households.png", dpi=160)
    plt.close(fig)
    monthly.to_csv(TABLES / "a1_monthly_households.csv", index=False)
    counties.to_csv(TABLES / "county_households_2020.csv", index=False)
    metadata = {
        "household_source": SOURCE_URL,
        "household_source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "denominator_definition": "Sum of Census 2020 occupied housing units for counties present in each group-month, including zero-permit counties.",
        "geographic_scope": "Existing county panel, with incomplete jurisdiction coverage inherited from the permit sources.",
        "numerator_definition": "Existing screened permit records. Multiple records may belong to one residential project.",
        "denominator_reference_year": 2020,
        "moving_average": "12-month centered, minimum 6 observed months, matching the existing population plot",
    }
    (METADATA / "a1_monthly_households_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(monthly[monthly.y.eq(2019) & monthly.m.eq(10)].to_string(index=False))
    print(f"Saved {len(monthly)} group-months and a1_monthly_households.png")


if __name__ == "__main__":
    main()

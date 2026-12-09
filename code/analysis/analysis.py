"""Generator-permit adoption vs major power outages — the single kept analysis.

Data (all paths relative to this file):
  output/unified/permits_unified.csv   generator permits, 45 regions (CA/PA/FL/LA/TX),
                               unified schema (region, county_fips, permit_id,
                               issued_date, address, city, longitude,
                               latitude, description) — rebuilt by
                               code/permits/parse_original_files.py
  data/processed/eaglei_county_daily.csv EAGLE-I daily county-max customers out,
                               14 CA/PA counties + TX metros, 2014-11 -> 2025-12

Question: do major county outages drive subsequent generator-permit
issuance?  For every county outage event (daily fraction >= EVENT_MIN_FRAC,
local peaks separated by >= SEPARATION_DAYS), compare permit issuance in the
POST window [+1, +WINDOW_DAYS] against the PRE window [-WINDOW_DAYS, -1]:
bump = post_count - pre_count.  Two analyses:

  A. event level  — Pearson/Spearman correlation between event magnitude
                    (county-day outage fraction) and the issuance bump,
                    with seeded permutation p-values (counties are pooled;
                    events within a county are separated by design).
  B. region level — mean bump per region vs region's event history.

Run:  python analysis.py            (needs pandas + numpy only)
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PERMITS = ROOT / "output" / "unified" / "permits_unified.csv"
OUTAGES = ROOT / "data" / "processed" / "eaglei_county_daily.csv"

EVENT_MIN_FRAC = 0.05      # county-day outage fraction defining a major event
SEPARATION_DAYS = 30       # local peaks closer than this collapse to one event
WINDOW_DAYS = 90           # pre/post issuance window length
PERMUTATIONS = 10_000
SEED = 20261117


def find_events(daily: pd.DataFrame) -> pd.DataFrame:
    """Local-maximum outage events per county, separated by SEPARATION_DAYS."""

    events = []
    for fips, group in daily.groupby("county_fips"):
        group = group.sort_values("day").reset_index(drop=True)
        group["date"] = pd.to_datetime(group["day"])
        candidate = group.loc[group["outage_fraction"] >= EVENT_MIN_FRAC]
        if candidate.empty:
            continue
        order = candidate["outage_fraction"].sort_values(ascending=False).index
        taken: list[pd.Timestamp] = []
        chosen: list[int] = []
        for index in order:
            stamp = candidate.loc[index, "date"]
            if all(abs((stamp - other).days) >= SEPARATION_DAYS for other in taken):
                taken.append(stamp)
                chosen.append(index)
        for index in chosen:
            events.append(
                {
                    "county_fips": fips,
                    "event_date": candidate.loc[index, "date"],
                    "peak_fraction": float(candidate.loc[index, "outage_fraction"]),
                }
            )
    return pd.DataFrame(events).sort_values(["county_fips", "event_date"]).reset_index(drop=True)


def issuance_bump(permits: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """Permit counts in pre/post windows around each event."""

    dated = permits.loc[permits["issued_date"].astype(str).str.len() == 10].copy()
    dated["issued"] = pd.to_datetime(dated["issued_date"])
    rows = []
    for _, event in events.iterrows():
        center = event["event_date"]
        region_rows = dated.loc[dated["county_fips"] == event["county_fips"], "issued"]
        pre = int(((region_rows >= center - pd.Timedelta(days=WINDOW_DAYS)) & (region_rows < center)).sum())
        post = int(((region_rows >= center) & (region_rows < center + pd.Timedelta(days=WINDOW_DAYS))).sum())
        rows.append({**event.to_dict(), "pre_count": pre, "post_count": post, "bump": post - pre})
    return pd.DataFrame(rows)


def correlation(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def main() -> None:
    permits = pd.read_csv(PERMITS, dtype={"county_fips": str})
    daily = pd.read_csv(OUTAGES, dtype={"fips": str}).rename(columns={"fips": "county_fips"})
    events = find_events(daily)
    bumps = issuance_bump(permits, events)

    print(f"Permits: {len(permits):,} across {permits['region'].nunique()} regions "
          f"({int((permits['issued_date'].astype(str).str.len() == 10).sum()):,} dated)")
    print(f"Major events (daily fraction >= {EVENT_MIN_FRAC:.0%}, >= {SEPARATION_DAYS}d apart): {len(events)}")
    print(f"Issuance windows: pre/post {WINDOW_DAYS} days\n")

    # ── B. region table ────────────────────────────────────────────────
    region_names = permits.groupby("county_fips")["region"].agg(lambda s: "+".join(sorted(set(s))))
    region_summary = (
        bumps.groupby("county_fips")
        .agg(events=("bump", "size"), mean_peak=("peak_fraction", "mean"),
             mean_bump=("bump", "mean"), total_bump=("bump", "sum"))
        .join(region_names.rename("regions"))
    )
    print("== Region summary ==")
    print(region_summary.to_string(float_format=lambda v: f"{v:,.3f}"))

    # ── A. event-level correlation ─────────────────────────────────────
    x = bumps["peak_fraction"].to_numpy(dtype=float)
    y = bumps["bump"].to_numpy(dtype=float)
    pearson = correlation(x, y)
    spearman = correlation(
        pd.Series(x).rank().to_numpy(dtype=float), pd.Series(y).rank().to_numpy(dtype=float)
    )
    rng = np.random.default_rng(SEED)
    exceedances = 0
    for _ in range(PERMUTATIONS):
        exceedances += abs(correlation(x, rng.permutation(y))) >= abs(pearson)
    perm_p = (exceedances + 1) / (PERMUTATIONS + 1)

    print("\n== Event-level: outage magnitude vs issuance bump ==")
    print(f"n events = {len(bumps)} | mean bump {y.mean():+.2f} permits "
          f"(pre {bumps['pre_count'].mean():.2f} -> post {bumps['post_count'].mean():.2f})")
    print(f"Pearson  r = {pearson:+.3f}  (R^2 = {pearson**2:.4f}, permutation p = {perm_p:.4f})")
    print(f"Spearman rho = {spearman:+.3f}")
    # 按事件规模分桶看均值(非线性检查)
    if len(bumps) >= 8:
        bumps["magnitude_bin"] = pd.qcut(bumps["peak_fraction"], q=4, duplicates="drop")
        binned = bumps.groupby("magnitude_bin", observed=True)["bump"].agg(["size", "mean"])
        print("\nBump by event-magnitude quartile:")
        print(binned.to_string(float_format=lambda v: f"{v:+.2f}"))

    out = ROOT / "output" / "analysis" / "all" / "tables"
    out.mkdir(parents=True, exist_ok=True)
    bumps.drop(columns=["event_date"]).assign(event_date=bumps["event_date"].dt.strftime("%Y-%m-%d")).to_csv(
        out / "event_bumps.csv", index=False
    )
    print(f"\nSaved: {out / 'event_bumps.csv'}")


if __name__ == "__main__":
    main()

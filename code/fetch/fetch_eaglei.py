#!/usr/bin/env python3
"""Stream-filter EAGLE-I outage CSVs (figshare 24237376.v4, ORNL) to project counties.

Source: "The Environment for Analysis of Geo-Located Energy Information's
Recorded Electricity Outages 2014-2025" (doi:10.6084/m9.figshare.24237376.v4)
— national county-level 15-minute outages, one ~0.1-1.4 GB CSV per year
(columns: fips_code, county, state, customers_out, run_start_time).
For the selected --state we stream each year file and keep only rows for
that state's project counties — every county present in permits_unified.csv,
plus configured extras (e.g. Potter/TX for a future Amarillo source) — so
the full national file never lands on disk.  NOT the whole state: one raw
year covers exactly COUNTIES (see fetch_year).

  --state 48  -> data/raw/eaglei/TX/eaglei_outages_<year>_tx.csv
  --state 06  -> data/raw/eaglei/CA/eaglei_outages_<year>_ca.csv

Denominator for outage_fraction: the dataset's own modeled 2022 county
customers (DQI.csv supplementary file, figshare id 42547708) — same product
family as the CA/PA denominators already in eaglei_county_daily.csv (earlier
vintage; SF county differs by only 0.07%).

Subcommands:
  --probe YEAR   print first rows of that year, save nothing
  --year YEAR    only that year (repeatable); default = all, event years first
  --build        aggregate that state's raw files -> data/processed/eaglei_county_daily.csv
                 (daily max, DQI customers denominator, counties with permit
                 data only; idempotent replace of that state's rows)

Run: .venv/bin/python code/fetch/fetch_eaglei.py --state 06|42|48 [--probe 2021]
"""
import argparse
import csv
import io
import json
import os
import time
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAILY = f"{REPO}/data/processed/eaglei_county_daily.csv"
UNIFIED = f"{REPO}/output/unified/permits_unified.csv"
DQI_FILE_ID = 42547708  # modeled county customers as of 2022 (supplementary file)

STATE_CONFIG = {
    "48": {"suffix": "tx", "dir_name": "TX",
           "extra": {"48381": "Potter (Amarillo source, permits deferred)"}},
    "06": {"suffix": "ca", "dir_name": "CA", "extra": {}},
    "42": {"suffix": "pa", "dir_name": "PA", "extra": {}},
}
STATE = "48"           # selected by --state in main()
COUNTIES = {}          # fips -> label, filled by load_counties()
PREFIXES = set()       # {"48113,", ...} fast row filter (fips_code is column 0)


def raw_dir():
    return f"{REPO}/data/raw/eaglei/{STATE_CONFIG[STATE]['dir_name']}"


def suffix():
    return STATE_CONFIG[STATE]["suffix"]


def load_counties():
    """counties to keep = every permit county of the state + configured extras."""
    import pandas as pd
    fips = set(pd.read_csv(UNIFIED, dtype={"county_fips": str},
                           usecols=["county_fips"])["county_fips"].unique())
    counties = {f: "" for f in sorted(f for f in fips if f.startswith(STATE))}
    counties.update(STATE_CONFIG[STATE]["extra"])
    print(f"state {STATE}: {len(counties)} counties "
          f"({len(counties) - len(STATE_CONFIG[STATE]['extra'])} from permits_unified"
          f"{', +' + str(len(STATE_CONFIG[STATE]['extra'])) + ' extra' if STATE_CONFIG[STATE]['extra'] else ''})")
    return counties

# figshare file ids (article 24237376 v4)
FILE_IDS = {
    2014: 42547717, 2015: 42547822, 2016: 42547825, 2017: 42547828,
    2018: 42547879, 2019: 42547885, 2020: 42547894, 2021: 42547891,
    2022: 42547897, 2023: 44574907, 2024: 53581661, 2025: 62164877,
}
# event-rich years first so a partial run already supports analysis
PRIORITY = [2021, 2024, 2022, 2025, 2020, 2023, 2019, 2018, 2017, 2016, 2015, 2014]

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) ShadowGrid-research"}


def urlopen_retry(url, timeout=600, retries=3):
    for attempt in range(retries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)
        except Exception as e:  # noqa: BLE001
            if attempt == retries - 1:
                raise
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(10 * (attempt + 1))


def iter_year_lines(year):
    """Line generator with proper chunk-boundary handling; logs progress."""
    url = f"https://ndownloader.figshare.com/files/{FILE_IDS[year]}"
    with urlopen_retry(url) as r:
        total, buf = 0, b""
        while True:
            chunk = r.read(1 << 22)
            if not chunk:
                break
            total += len(chunk)
            buf += chunk
            *complete, buf = buf.split(b"\n")
            yield from (ln.decode("utf-8", errors="replace") for ln in complete)
            if total % (512 << 20) < (4 << 20):
                print(f"    ...{total/1e9:.2f} GB read", flush=True)
        if buf:
            yield buf.decode("utf-8", errors="replace")


def fetch_year(year, probe=False):
    """Stream one year file, keep rows for COUNTIES; return (header, kept_rows).

    figshare occasionally answers 200 with an HTML error page (throttling);
    validate the CSV header and restart the stream when that happens."""
    for attempt in range(4):
        it = iter_year_lines(year)
        header_line = next(it, None)
        if header_line and "fips" in header_line.lower():
            break
        print(f"  {year}: bad response (not a CSV header), retry {attempt + 1}", flush=True)
        time.sleep(15 * (attempt + 1))
    else:
        raise RuntimeError(f"cannot get a valid CSV header for {year}")
    header = next(csv.reader(io.StringIO(header_line)))
    norm = [h.strip().lower() for h in header]
    fips_i = next(i for i, h in enumerate(norm) if "fips" in h)
    out_i = next((i for i, h in enumerate(norm)
                  if "customer" in h and "out" in h), None)  # 2014-22, 2024-25
    if out_i is None:
        out_i = next(i for i, h in enumerate(norm) if h == "sum")  # 2023 export
    ts_i = next(i for i, h in enumerate(norm) if "time" in h or h in ("date", "day", "timestamp"))
    print(f"  {year}: fips={header[fips_i]!r} out={header[out_i]!r} ts={header[ts_i]!r}")
    kept, n = [], 0
    for ln in it:
        n += 1
        if probe and n > 5:
            return header, kept
        # fast path: fips_code is column 0, so matching rows start with "48113," etc.
        if ln[:6] not in PREFIXES:
            continue
        parts = next(csv.reader(io.StringIO(ln)))
        if len(parts) > fips_i:
            kept.append(parts)
    print(f"  {year}: {n:,} rows scanned, {len(kept):,} kept", flush=True)
    return header, kept


def save_year(year, header, rows):
    os.makedirs(raw_dir(), exist_ok=True)
    out = f"{raw_dir()}/eaglei_outages_{year}_{suffix()}.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  -> {out} ({len(rows):,} rows)")


def probe(year):
    header, _ = fetch_year(year, probe=True)
    print(f"sample first rows kept out of first 5 lines; header={header}")


def denominators():
    """DQI.csv modeled county customers, cached under the state's raw dir."""
    os.makedirs(raw_dir(), exist_ok=True)
    dqi = f"{raw_dir()}/customers_per_county_2022_dqi.csv"
    if not os.path.exists(dqi):
        with urlopen_retry(f"https://ndownloader.figshare.com/files/{DQI_FILE_ID}", 120) as r:
            open(dqi, "wb").write(r.read())
    den = {}
    with open(dqi, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            fips = row["County_FIPS"].strip().zfill(5)
            if fips in COUNTIES:
                den[fips] = float(row["Customers"])
    return den


def build_daily():
    """Raw 15-min county files -> daily max rows appended to eaglei_county_daily.csv."""
    import pandas as pd

    frames = []
    for fn in sorted(os.listdir(raw_dir())):
        if not (fn.startswith("eaglei_outages_") and fn.endswith(f"_{suffix()}.csv")):
            continue
        df = pd.read_csv(f"{raw_dir()}/{fn}", dtype=str, keep_default_na=False)
        cols = {c: c.strip().lower() for c in df.columns}
        df = df.rename(columns=cols)
        fips_col = next(c for c in df.columns if "fips" in c)
        out_col = next((c for c in df.columns if "customer" in c and "out" in c), None)
        if out_col is None:
            out_col = next(c for c in df.columns if c == "sum")  # 2023 export
        ts_col = next(c for c in df.columns if "time" in c or c in ("date", "day"))
        frames.append(df[[fips_col, ts_col, out_col]].rename(
            columns={fips_col: "fips", ts_col: "ts", out_col: "customers_out"}))
    raw = pd.concat(frames, ignore_index=True)
    raw["customers_out"] = pd.to_numeric(raw["customers_out"], errors="coerce")
    # run_start_time is a naive "YYYY-MM-DD HH:MM:SS" string; bucket days as-is
    # (same convention the CA/PA rows were built with).
    raw["day"] = pd.to_datetime(raw["ts"], errors="coerce").dt.strftime("%Y-%m-%d")
    raw = raw.dropna(subset=["day"])
    daily = raw.groupby(["fips", "day"], as_index=False)["customers_out"].max()

    den = denominators()
    print("denominators (DQI modeled customers 2022):", den)
    daily["total_customers"] = daily["fips"].map(den)
    missing = daily.loc[daily["total_customers"].isna(), "fips"].unique()
    if len(missing):
        raise SystemExit(f"missing denominators for {missing}")
    daily["outage_fraction"] = daily["customers_out"] / daily["total_customers"]
    daily = daily[["fips", "day", "customers_out", "total_customers", "outage_fraction"]]

    # only merge counties that have permit rows (e.g. Potter is fetched for a
    # future Amarillo source; merging it now would add zero-permit noise events)
    permits_fips = set(pd.read_csv(UNIFIED,
                                   dtype={"county_fips": str}, usecols=["county_fips"])
                       ["county_fips"].unique())
    keep = {f for f in COUNTIES if f in permits_fips}
    dropped = sorted(set(COUNTIES) - keep)
    if dropped:
        print(f"raw-kept but not merged (no permit data yet): {dropped}")
    daily = daily[daily["fips"].isin(keep)]

    old = pd.read_csv(DAILY, dtype={"fips": str})
    old = old[~old["fips"].isin(COUNTIES)]  # idempotent replace
    merged = (pd.concat([old, daily], ignore_index=True)
              .sort_values(["fips", "day"]).reset_index(drop=True))
    merged.to_csv(DAILY, index=False)
    print(f"wrote {DAILY}: {len(merged):,} rows "
          f"(state {STATE}: {daily['fips'].nunique()} counties, {len(daily):,} rows)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", choices=sorted(STATE_CONFIG), default="48",
                    help="state FIPS to fetch/build (default: 48 = Texas)")
    ap.add_argument("--probe", type=int, help="print header/sample of one year and exit")
    ap.add_argument("--year", type=int, action="append", help="only fetch these year(s)")
    ap.add_argument("--build", action="store_true")
    args = ap.parse_args()

    global STATE, COUNTIES, PREFIXES
    STATE = args.state
    COUNTIES = load_counties()
    PREFIXES = {f"{f}," for f in COUNTIES}

    if args.probe:
        probe(args.probe)
        return
    years = args.year or PRIORITY
    for y in years:
        out = f"{raw_dir()}/eaglei_outages_{y}_{suffix()}.csv"
        if os.path.exists(out):
            print(f"[{y}] exists, skipping")
            continue
        print(f"[{y}] streaming figshare file {FILE_IDS[y]} ...", flush=True)
        t0 = time.time()
        header, rows = fetch_year(y)
        save_year(y, header, rows)
        print(f"[{y}] done in {time.time() - t0:.0f}s", flush=True)
    if args.build:
        build_daily()


if __name__ == "__main__":
    main()

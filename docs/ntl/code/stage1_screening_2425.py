"""
stage1_screening_2425.py
=======================
Stage 1 eligibility screening for NEW candidate events (2022 PR, 2024, 2025),
using official EAGLE-I raw 15-min files (2024/2025) and the repo 2022
episode file (PR covered there).

Same frozen rule as stage1_screening.py:
  peak county-day outage fraction >= 0.20 AND >=3 deep days (>=0.8 x peak)
Imagery side is pending own GEE export for all these events -> R3/R4 TBD.

Output: floor_study/data/result/stage1_screening_new.csv
"""

import os, csv, glob, json
import numpy as np
import pandas as pd
import geopandas as gpd
from datetime import timedelta, date
from shapely.geometry import box

HERE = os.path.dirname(os.path.abspath(__file__))
WS   = os.path.dirname(HERE)
# reference repo location is configurable; default = original zcode workspace copy
REPO = os.environ.get('PRACTICUM_NIGHT',
                      '/Users/rogerbqw/.zcode/workspace/default/practicum_night')
RAW  = os.path.join(WS, 'data', 'raw')
OFF  = os.path.join(RAW, 'eaglei_official')
OUT  = os.path.join(WS, 'data', 'result')

PEAK_MIN, DEEP_RATIO, DEEP_DAYS_N, WINDOW_DAYS = 0.20, 0.80, 3, 45

NEW_EVENTS = {
    # event                date        bbox (w, s, e, n)
    'Fiona_SanJuan':      ('2022-09-18', [-67.30, 17.90, -65.20, 18.60]),
    'Blackout_SanJuan25': ('2025-04-06', [-67.30, 17.90, -65.20, 18.60]),
    'Helene_Asheville':   ('2024-09-26', [-82.75, 35.45, -82.35, 35.75]),
    'Milton_Tampa':       ('2024-10-09', [-82.80, 27.75, -82.20, 28.15]),
    'Beryl_Houston':      ('2024-07-08', [-95.80, 29.45, -95.00, 30.20]),
}

def load_households():
    d = json.load(open(os.path.join(RAW, 'acs_county_households_2022.json')))
    df = pd.DataFrame(d[1:], columns=d[0])
    df['geoid'] = df['state'] + df['county']
    return dict(zip(df['geoid'], pd.to_numeric(df['B11001_001E'], errors='coerce')))

def counties_in_bbox(counties, bbox):
    return counties[counties.intersects(box(*bbox))]

def official_daily(fips_set, d_lo, d_hi, year):
    """Stream official 15-min csv, return {fips: Series(daily max customers_out)}."""
    f = os.path.join(OFF, f'eaglei_outages_{year}.csv')
    want = set(fips_set)
    agg = {}
    with open(f, newline='') as fh:
        rd = csv.reader(fh)
        header = next(rd)
        for row in rd:
            if row[0] not in want:
                continue
            t = row[4]
            if not (d_lo <= t[:10] <= d_hi):
                continue
            key = (row[0], t[:10])
            try:
                v = float(row[3])
            except ValueError:
                continue
            if key not in agg or v > agg[key]:
                agg[key] = v
    if not agg:
        return {}
    df = pd.DataFrame([(f_, d_, v) for (f_, d_), v in agg.items()],
                      columns=['fips', 'date', 'mx'])
    df['date'] = pd.to_datetime(df['date'])
    return {f_: g.set_index('date')['mx'] for f_, g in df.groupby('fips')}

def repo_episode_daily(fips_set, d_lo, d_hi, year):
    """Reuse repo episode-level file (PR covered from 2022)."""
    # local self-contained copy first, reference repo as fallback
    f = os.path.join(RAW, 'Outage_Dataset_R1', f'eaglei_outages_{year}_merged.csv')
    if not os.path.exists(f):
        f = os.path.join(REPO, 'project/data/raw/Outage_Dataset_R1',
                         f'eaglei_outages_{year}_merged.csv')
    df = pd.read_csv(f, dtype={'fips': str}, parse_dates=['start_time'])
    df['fips'] = df['fips'].str.zfill(5)
    df = df[df['fips'].isin(fips_set)]
    if df.empty:
        return {}
    df['end'] = df['start_time'] + pd.to_timedelta(df['duration'], unit='h')
    d0s = df['start_time'].dt.normalize().clip(lower=pd.Timestamp(d_lo))
    d1s = df['end'].dt.normalize().clip(upper=pd.Timestamp(d_hi))
    n_days = (d1s - d0s).dt.days + 1
    keep = n_days > 0
    df, n_days, d0s = df[keep], n_days[keep], d0s[keep]
    reps = np.repeat(np.arange(len(df)), n_days)
    offs = np.concatenate([np.arange(n) for n in n_days])
    ex = df.iloc[reps][['fips', 'max_customers']].copy()
    ex['date'] = np.repeat(d0s.values, n_days.values) + pd.to_timedelta(offs, unit='D').values
    daily = ex.groupby(['fips', 'date'])['max_customers'].max()
    return {f_: g.droplevel(0) for f_, g in daily.groupby(level=0)}

def main():
    print('=' * 78)
    print('Stage 1 screening · NEW candidates (PR 2022/2025, 2024 events)')
    print('=' * 78)
    hh = load_households()
    counties = gpd.read_file(os.path.join(RAW, 'counties', 'tl_2020_us_county.shp'))
    counties = counties[['GEOID', 'NAME', 'STATEFP', 'geometry']].copy()

    recs = []
    for ev, (d, bbox) in sorted(NEW_EVENTS.items()):
        date = pd.Timestamp(d)
        d_lo = (date - timedelta(days=WINDOW_DAYS)).strftime('%Y-%m-%d')
        d_hi = (date + timedelta(days=WINDOW_DAYS)).strftime('%Y-%m-%d')
        roi = counties_in_bbox(counties, bbox)
        fips_set = set(roi['GEOID'])

        if ev == 'Fiona_SanJuan':
            daily = repo_episode_daily(fips_set, d_lo, d_hi, 2022)
        elif ev == 'Blackout_SanJuan25':
            daily = official_daily(fips_set, d_lo, d_hi, 2025)
        else:
            daily = official_daily(fips_set, d_lo, d_hi, 2024)

        best = {'peak': 0.0, 'deep': 0, 'fips': None, 'name': ''}
        diag = []
        for f_ in sorted(fips_set):
            den = hh.get(f_, np.nan)
            s = daily.get(f_)
            if s is None or s.empty or not np.isfinite(den) or den <= 0:
                continue
            frac = s / den
            peak = frac.max()
            deep = int((frac >= DEEP_RATIO * peak).sum()) if peak > 0 else 0
            nm = roi.loc[roi['GEOID'] == f_, 'NAME'].iloc[0]
            diag.append((nm, round(peak, 2), deep))
            if peak < PEAK_MIN:
                continue
            if peak > best['peak'] or (peak == best['peak'] and deep > best['deep']):
                best = {'peak': peak, 'deep': deep, 'fips': f_, 'name': nm}
        print('    per-county (peak, deepdays):', diag[:8])

        ok = best['peak'] >= PEAK_MIN and best['deep'] >= DEEP_DAYS_N
        recs.append({'event': ev, 'date': d, 'n_counties': len(fips_set),
                     'best_county': best['name'], 'peak_frac': round(best['peak'], 3),
                     'deep_days': best['deep'],
                     'treatment': 'PASS' if ok else 'FAIL',
                     'imagery': 'pending own export',
                     'note': 'denominator = ACS 2022 county households'})
        print(f"  {ev:20s} {d}  nCTY={len(fips_set):3d}  best={best['name']:16s} "
              f"peak={best['peak']:.2f} deep={best['deep']:3d}  "
              f"{'PASS' if ok else 'FAIL'}")

    out = pd.DataFrame(recs)
    out.to_csv(os.path.join(OUT, 'stage1_screening_new.csv'), index=False)
    print('-' * 78)
    print(f"saved -> {os.path.join(OUT, 'stage1_screening_new.csv')}")

if __name__ == '__main__':
    main()

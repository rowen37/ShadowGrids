"""
stage1_screening.py
===================
Stage 1 eligibility screening for the floor study event pool.

Frozen rule (recorded before anchor data was touched):
  R1  US county territory covered by EAGLE-I
  R2  >=1 ROI county with peak county-day outage fraction >= 0.20
      AND >=3 deep days (daily fraction >= 0.8 x county peak, window +-45d)
  R3  >=25 usable pre-window imagery nights (proxy: pre TIF count)
  R4  >=300 SNR-passing pixels (proxy: pixel_panel rows, pre_mean_ntl > 0.5)

Denominator: ACS 2022 county households (Census API). Fallback: popest pop/2.5.

Inputs (local):
  EAGLE-I          practicum_night/project/data/raw/Outage_Dataset_R1/*_merged.csv
  event configs    practicum_night/project/data/raw/stage3_event_configs.json (16)
  event bboxes     derived from first TIF of each processed/{Event}-VNP46A2-pre dir
  households       floor_study/data/raw/acs_county_households_2022.json
  counties         floor_study/data/raw/counties/tl_2020_us_county.shp
  TIFs             practicum_night/project/data/processed/
  pixel counts     practicum_night/project/data/result/stage2/pixel_panel.parquet

Output:
  floor_study/data/result/stage1_screening.csv
"""

import os, re, json, glob
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from datetime import timedelta

HERE   = os.path.dirname(os.path.abspath(__file__))
WS     = os.path.dirname(HERE)                                    # floor_study/
# reference repo location is configurable; default = original zcode workspace copy
REPO   = os.environ.get('PRACTICUM_NIGHT',
                        '/Users/rogerbqw/.zcode/workspace/default/practicum_night')
RAW    = os.path.join(WS, 'data', 'raw')
OUTDIR = os.path.join(WS, 'data', 'result')
os.makedirs(OUTDIR, exist_ok=True)

# ── Frozen thresholds ────────────────────────────────────────────────
PEAK_MIN     = 0.20
DEEP_RATIO   = 0.80
DEEP_DAYS_N  = 3
PRE_NIGHTS_N = 25
SNR_PIX_N    = 300
WINDOW_DAYS  = 45

# ── Event pool: 25 events (16 config + 9 stage2-only + Dorian probe) ─
EVENT_DATES = {
    'Atmos_Seattle':        '2022-11-04', 'Derecho_Chicago':      '2020-08-10',
    'Earthquake_Hatay':     '2023-02-06', 'Earthquake_SanJuan':   '2020-01-07',
    'Florence_MyrtleBeach': '2018-09-15', 'Florence_Wilmington':  '2018-09-14',
    'Ian_CharlotteHarbor':  '2022-09-28', 'Ian_FortMyers':        '2022-09-28',
    'IceStorm_OKC':         '2020-10-27', 'Ida_NewOrleans':       '2021-08-29',
    'Irma_Miami':           '2017-09-10', 'Irma_Savannah':        '2017-09-11',
    'Isaias_Newark':        '2020-08-04', 'Isaias_Westchester':   '2020-08-04',
    'Laura_LakeCharles':    '2020-08-27', 'Maria_SanJuan':        '2017-09-20',
    'Matthew_Fayetteville': '2016-10-08', 'Matthew_Jacksonville': '2016-10-07',
    'Michael_PanamaCity':   '2018-10-10', 'Noreaster_Boston':     '2021-10-27',
    'Severe_Detroit':       '2019-07-20', 'Severe_Nashville':     '2023-07-18',
    'Uri_Houston':          '2021-02-15', 'Zeta_Atlanta':         '2020-10-29',
    'Zeta_Birmingham':      '2020-10-29', 'Dorian_Freeport':      '2019-09-03',
}

# repo dir-name overrides + fallback bbox for events whose TIFs are not in repo
DIR_OVERRIDE = {'Maria_SanJuan': 'Maria'}
# Earthquake_SanJuan (2020-01 M6.4): imagery absent from repo (must be GEE-exported);
# San Juan metro fallback bbox so the outage side can still be screened
FALLBACK_BBOX = {'Earthquake_SanJuan': [-67.30, 17.95, -65.60, 18.55]}

def load_events():
    """bbox from first pre TIF bounds, reprojected to EPSG:4326; date from table."""
    from rasterio.warp import transform_bounds
    events = {}
    proc = os.path.join(REPO, 'project/data/processed')
    for ev in EVENT_DATES:
        d = glob.glob(os.path.join(proc, f'{DIR_OVERRIDE.get(ev, ev)}-VNP46A2-pre'))
        if not d:
            if ev in FALLBACK_BBOX:
                events[ev] = {'bbox': FALLBACK_BBOX[ev], 'date': EVENT_DATES[ev],
                              'imagery': 'pending own export'}
            else:
                events[ev] = {'bbox': None, 'date': EVENT_DATES[ev]}
            continue
        tifs = sorted(glob.glob(os.path.join(d[0], '*.tif')))
        if tifs:
            with rasterio.open(tifs[0]) as src:
                w, s, e, n = transform_bounds(src.crs, 'EPSG:4326', *src.bounds)
            events[ev] = {'bbox': [w, s, e, n], 'date': EVENT_DATES[ev]}
        else:
            events[ev] = {'bbox': None, 'date': EVENT_DATES[ev]}
    return events

def load_households():
    d = json.load(open(os.path.join(RAW, 'acs_county_households_2022.json')))
    df = pd.DataFrame(d[1:], columns=d[0])
    df['geoid'] = df['state'] + df['county']
    df['hh'] = pd.to_numeric(df['B11001_001E'], errors='coerce')
    return df.set_index('geoid')['hh'].to_dict()

def county_in_bbox(counties_gdf, bbox):
    from shapely.geometry import box
    sel = counties_gdf[counties_gdf.intersects(box(*bbox))]
    return sel

_YEAR_CACHE = {}

def _load_year(y):
    if y not in _YEAR_CACHE:
        # local self-contained copy first, reference repo as fallback
        f = os.path.join(RAW, 'Outage_Dataset_R1', f'eaglei_outages_{y}_merged.csv')
        if not os.path.exists(f):
            f = os.path.join(REPO, 'project/data/raw/Outage_Dataset_R1',
                             f'eaglei_outages_{y}_merged.csv')
        _YEAR_CACHE[y] = (pd.read_csv(f, dtype={'fips': str}, parse_dates=['start_time'])
                          if os.path.exists(f) else None)
    return _YEAR_CACHE[y]

def eaglei_daily_county(fips_set, date_lo, date_hi):
    """Return dict fips -> pd.Series (daily max customers out) over window."""
    years = sorted(set(range(date_lo.year, date_hi.year + 1)))
    pieces = []
    for y in years:
        df = _load_year(y)
        if df is None:
            continue
        df = df[df['fips'].str.zfill(5).isin(fips_set)]
        if df.empty:
            continue
        df = df.assign(fips=df['fips'].str.zfill(5),
                       end=df['start_time'] + pd.to_timedelta(df['duration'], unit='h'))
        d0s = df['start_time'].dt.normalize().clip(lower=pd.Timestamp(date_lo))
        d1s = df['end'].dt.normalize().clip(upper=pd.Timestamp(date_hi))
        n_days = (d1s - d0s).dt.days + 1
        keep = n_days > 0
        df = df[keep]; n_days = n_days[keep]; d0s = d0s[keep]
        # explode each episode over its covered days
        reps = np.repeat(np.arange(len(df)), n_days)
        day_offsets = np.concatenate([np.arange(n) for n in n_days])
        ex = df.iloc[reps][['fips', 'max_customers']].copy()
        ex['date'] = np.repeat(d0s.values, n_days.values) + pd.to_timedelta(day_offsets, unit='D').values
        pieces.append(ex.groupby(['fips', 'date'])['max_customers'].max())
    if not pieces:
        return {}
    daily = pd.concat(pieces).groupby(['fips', 'date']).max()
    return {f: s.droplevel(0) for f, s in daily.groupby(level=0)}

def main():
    print('=' * 78)
    print('Stage 1 eligibility screening · frozen rule')
    print('=' * 78)
    events = load_events()
    hh = load_households()
    counties = gpd.read_file(os.path.join(RAW, 'counties', 'tl_2020_us_county.shp'))
    counties = counties[['GEOID', 'NAME', 'STATEFP', 'geometry']].copy()

    # pixel counts (proxy for SNR-passed universe)
    try:
        panel = pd.read_parquet(os.path.join(REPO,
            'project/data/result/stage2/pixel_panel.parquet'), columns=['event_id'])
        npix = panel['event_id'].value_counts().to_dict()
    except Exception as e:
        print(f'[warn] pixel_panel unavailable: {e}'); npix = {}

    recs = []
    for ev, info in sorted(events.items()):
        date = pd.Timestamp(info['date'])
        bbox = info['bbox']
        row = {'event': ev, 'date': info['date']}
        if bbox is None:
            row.update(peak_frac=np.nan, deep_days=np.nan, n_counties=0,
                       n_pre_tif=0, n_post_tif=0, n_snr_pix=npix.get(ev, 0),
                       verdict='FAIL', reason='no bbox/TIF data')
            recs.append(row); continue

        roi = county_in_bbox(counties, bbox)
        fips_set = set(roi['GEOID'])
        row['n_counties'] = len(fips_set)

        daily = eaglei_daily_county(fips_set, date - timedelta(days=WINDOW_DAYS),
                                    date + timedelta(days=WINDOW_DAYS))
        best = {'peak': 0.0, 'deep': 0, 'fips': None}
        for fips in fips_set:
            den = hh.get(fips, np.nan)
            if not np.isfinite(den) or den <= 0:
                # fallback popest proxy handled separately below
                continue
            s = daily.get(fips)
            if s is None or s.empty:
                continue
            frac = s / den
            peak = frac.max()
            if peak < PEAK_MIN:
                continue
            deep = int((frac >= DEEP_RATIO * peak).sum())
            if peak > best['peak'] or (peak == best['peak'] and deep > best['deep']):
                best = {'peak': peak, 'deep': deep, 'fips': fips}
        row['peak_frac'] = round(best['peak'], 3)
        row['deep_days'] = best['deep']

        pre_dir = os.path.join(REPO, 'project/data/processed',
                               f'{DIR_OVERRIDE.get(ev, ev)}-VNP46A2-pre')
        post_dir = os.path.join(REPO, 'project/data/processed',
                                f'{DIR_OVERRIDE.get(ev, ev)}-VNP46A2-post')
        row['n_pre_tif'] = len(glob.glob(os.path.join(pre_dir, '*.tif')))
        row['n_post_tif'] = len(glob.glob(os.path.join(post_dir, '*.tif')))
        row['n_snr_pix'] = int(npix.get(ev, 0))

        ok2 = (best['peak'] >= PEAK_MIN) and (best['deep'] >= DEEP_DAYS_N)
        ok3 = row['n_pre_tif'] >= PRE_NIGHTS_N
        ok4 = row['n_snr_pix'] >= SNR_PIX_N
        ok1 = best['peak'] > 0
        reasons = []
        if not ok1: reasons.append('no ROI county reached 20% peak (EAGLE-I absent or shallow)')
        if not ok2: reasons.append(f"depth (peak={best['peak']:.2f}, deep={best['deep']})")
        # R3/R4 judged provisionally on inherited download settings;
        # final call after own 60-night GEE export (see frozen_config note)
        prov = []
        if not ok3: prov.append(f"pre-nights ({row['n_pre_tif']}, inherited window)")
        if not ok4: prov.append(f"SNR pix ({row['n_snr_pix']})")
        row['verdict'] = 'PASS' if (ok1 and ok2 and not prov) else ('PASS*' if (ok1 and ok2) else 'FAIL')
        row['reason'] = '; '.join(reasons + prov)
        recs.append(row)
        print(f"  {ev:24s} {info['date']}  nCTY={row['n_counties']:2d}  peak={row['peak_frac']:.2f} "
              f"deep={row['deep_days']:3d}  pre={row['n_pre_tif']:3d}  "
              f"pix={row['n_snr_pix']:5d}  {row['verdict']}  {row.get('reason','')}")

    out = pd.DataFrame(recs)
    out.to_csv(os.path.join(OUTDIR, 'stage1_screening.csv'), index=False)
    n_pass = (out['verdict'] == 'PASS').sum()
    print('-' * 78)
    print(f"PASS {n_pass} / {len(out)}   -> {os.path.join(OUTDIR, 'stage1_screening.csv')}")
    print('Note: Hatay expected FAIL (no EAGLE-I, non-US). OKC/Uri fail snow rule separately.')

if __name__ == '__main__':
    main()

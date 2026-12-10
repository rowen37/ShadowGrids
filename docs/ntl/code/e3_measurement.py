"""
e3_measurement.py
=================
E3 measurement layer for the floor study (frozen recipe in ../frozen_config.json):

  baseline   = per-pixel median over cloud-screened pre nights
               (pre90 stack for the 3 re-exported cloudy events, else pre)
  SNR gate   = baseline median >= 0.5 nW/cm2/sr  (R4: >= 300 gated pixels)
  deep nights= county-day outage fraction >= 0.80 x county peak (EAGLE-I,
               anchor county = stage-1 best county), counted within +-45 d,
               intersected with available post-image nights
  F          = per-pixel median NTL over deep-available nights / baseline
  placebo    = K=20 random pseudo-windows drawn from the pre nights
               (window length = deep-available night count, w/o replacement)
  z_F        = (F - mean placebo F) / std placebo F, per pixel
  f95        = 95th pct of pooled placebo F (gated pixels), event level

Anchor county selection and county-day aggregation reuse the exact stage-1
functions (episode files 2014-2023; official 15-min files for 2024/2025;
Fiona 2022 = episode file, PR covered from 2022). Recomputed peak/deep are
cross-checked against the stage-1 screening CSVs (warn only).

Inputs (local):
  NTL stacks   ~/Downloads/penn_project/BTM-disaster-modeling/floor_study_ntl/
                floor_{event}_{pre|pre90|post}.tif (+ _mani.csv)
  frozen cfg   ../frozen_config.json   (final_pool_20)
  EAGLE-I      practicum_night episode files + data/raw/eaglei_official (data only)
  counties     data/raw/counties/tl_2020_us_county.shp
  households   data/raw/acs_county_households_2022.json

Outputs:
  data/result/e3/{event}.npz                per-pixel F, z, baseline, gate,
                                           placebo mean/std, night series
  data/result/e3_measurement_summary.csv    per-event summary (G1 input)
"""

import os, json
import numpy as np
import pandas as pd
import rasterio
import geopandas as gpd
from datetime import timedelta
from shapely.geometry import box

HERE = os.path.dirname(os.path.abspath(__file__))
WS   = os.path.dirname(HERE)
RAW  = os.path.join(WS, 'data', 'raw')
OUTD = os.path.join(WS, 'data', 'result', 'e3')
NTL  = os.path.expanduser(os.environ.get(
    'FLOOR_NTL_DIR', '~/Downloads/penn_project/BTM-disaster-modeling/floor_study_ntl'))
os.makedirs(OUTD, exist_ok=True)

# stage-1 modules provide: event dates, EAGLE-I loaders, ACS households
from stage1_screening import (EVENT_DATES, load_households,
                              eaglei_daily_county)
from stage1_screening_2425 import official_daily, repo_episode_daily

# ── Frozen thresholds (frozen_config.json) ────────────────────────────
CFG           = json.load(open(os.path.join(WS, 'frozen_config.json')))
POOL          = CFG['event_selection']['final_pool_20']
DEEP_RATIO    = CFG['event_selection']['treatment_rule']['deep_day_ratio_of_peak']
PEAK_MIN      = CFG['event_selection']['treatment_rule']['peak_county_day_outage_fraction_min']
WINDOW_DAYS   = CFG['event_selection']['treatment_rule']['window_days']
PRE_NIGHTS_N  = CFG['event_selection']['observation_rule_tbd_after_own_export']['pre_nights_min']
SNR_PIX_N     = CFG['event_selection']['observation_rule_tbd_after_own_export']['snr_pixels_min']
SNR_GATE      = CFG['measurement']['snr_gate_nW_cm2_sr']
K_PLACEBO     = 20
Z_STAR        = CFG['phenomenon_detection']['z_threshold']

# deterministic placebo seeds: 1000 + position in frozen pool order
SEEDS = {ev: 1000 + i for i, ev in enumerate(POOL)}


def event_date(ev):
    if ev in NEW_DATES:
        return pd.Timestamp(NEW_DATES[ev])
    return pd.Timestamp(EVENT_DATES[ev])

# new events' dates (stage1_screening_2425.NEW_EVENTS, Beryl not in pool)
NEW_DATES = {'Fiona_SanJuan': '2022-09-18', 'Blackout_SanJuan25': '2025-04-06',
             'Helene_Asheville': '2024-09-26', 'Milton_Tampa': '2024-10-09'}


def outage_daily(ev, fips_set, d_lo, d_hi):
    """County-day max customers out for the anchor window; routing as in stage 1."""
    if ev == 'Blackout_SanJuan25':
        return official_daily(fips_set, d_lo.strftime('%Y-%m-%d'), d_hi.strftime('%Y-%m-%d'), 2025)
    if ev in ('Helene_Asheville', 'Milton_Tampa'):
        return official_daily(fips_set, d_lo.strftime('%Y-%m-%d'), d_hi.strftime('%Y-%m-%d'), 2024)
    if ev == 'Fiona_SanJuan':   # PR covered in episode files from 2022
        return repo_episode_daily(fips_set, d_lo.strftime('%Y-%m-%d'),
                                  d_hi.strftime('%Y-%m-%d'), 2022)
    return eaglei_daily_county(fips_set, d_lo, d_hi)


def anchor_county(daily, fips_set, hh, roi):
    """Stage-1 rule: among counties with peak >= 0.20, take max peak (tie: deep days)."""
    best = {'peak': 0.0, 'deep': 0, 'fips': None, 'name': ''}
    for f_ in sorted(fips_set):
        den = hh.get(f_, np.nan)
        s = daily.get(f_)
        if s is None or s.empty or not np.isfinite(den) or den <= 0:
            continue
        frac = s / den
        peak = frac.max()
        if peak < PEAK_MIN:
            continue
        deep = int((frac >= DEEP_RATIO * peak).sum())
        if peak > best['peak'] or (peak == best['peak'] and deep > best['deep']):
            best = {'peak': peak, 'deep': deep, 'fips': f_,
                    'name': roi.loc[roi['GEOID'] == f_, 'NAME'].iloc[0]}
    return best


def load_aligned(ev):
    """Load pre (prefers pre90) + post stacks cropped to their exact common grid.

    The pre90 re-exports used slightly different ROIs than the original batch
    (verified: identical resolution, origins differ by EXACT integer pixels),
    so both sides are cropped to the intersection window -- no resampling.
    Returns stacks, date arrays, pre side label, and a crop note.
    """
    suffix = 'pre90' if os.path.exists(os.path.join(NTL, f'floor_{ev}_pre90.tif')) else 'pre'
    fa = os.path.join(NTL, f'floor_{ev}_{suffix}.tif')
    fb = os.path.join(NTL, f'floor_{ev}_post.tif')
    with rasterio.open(fa) as a, rasterio.open(fb) as b:
        assert abs(a.transform.a - b.transform.a) < 1e-12, f'{ev}: resolution mismatch'
        fx = (b.transform.c - a.transform.c) / a.transform.a
        fy = (b.transform.f - a.transform.f) / a.transform.e
        assert abs(fx - round(fx)) < 1e-4 and abs(fy - round(fy)) < 1e-4, \
            f'{ev}: non-integer grid offset ({fx:.4f}, {fy:.4f})'
        fx, fy = int(round(fx)), int(round(fy))
        r0, r1 = max(0, fy), min(a.height, fy + b.height)
        c0, c1 = max(0, fx), min(a.width, fx + b.width)
        pre = a.read(window=((r0, r1), (c0, c1))).astype(np.float64)
        post = b.read(window=((r0 - fy, r1 - fy), (c0 - fx, c1 - fx))).astype(np.float64)
        pre_dates = np.array([pd.Timestamp(d[:10].replace('_', '-')) for d in a.descriptions])
        post_dates = np.array([pd.Timestamp(d[:10].replace('_', '-')) for d in b.descriptions])
    crop = (fx != 0 or fy != 0 or r1 - r0 != a.height or c1 - c0 != a.width)
    note = (f'common grid {pre.shape[1]}x{pre.shape[2]} of pre90 {a_desc(fa)} / post {a_desc(fb)}'
            if crop else '')
    return pre, pre_dates, post, post_dates, suffix, note


def a_desc(f):
    with rasterio.open(f) as s:
        return f'{s.width}x{s.height}'


def main():
    print('=' * 96)
    print('E3 measurement layer · frozen recipe · 20-event pool')
    print('=' * 96)

    hh = load_households()
    counties = gpd.read_file(os.path.join(RAW, 'counties', 'tl_2020_us_county.shp'))
    counties = counties[['GEOID', 'NAME', 'STATEFP', 'geometry']].copy()

    # stage-1 screening cross-check tables
    scr_old = pd.read_csv(os.path.join(WS, 'data', 'result', 'stage1_screening.csv'))
    scr_new = pd.read_csv(os.path.join(WS, 'data', 'result', 'stage1_screening_new.csv'))

    recs = []
    for ev in POOL:
        date = event_date(ev)
        d_lo = date - timedelta(days=WINDOW_DAYS)
        d_hi = date + timedelta(days=WINDOW_DAYS)
        row = {'event': ev, 'date': str(date.date())}

        pre_stack, pre_dates, post_stack, post_dates, pre_side, grid_note = load_aligned(ev)
        row['pre_side'] = pre_side
        row['grid'] = grid_note
        row['n_pre_nights'] = len(pre_dates)
        row['n_post_nights'] = len(post_dates)
        row['r3'] = row['n_pre_nights'] >= PRE_NIGHTS_N

        # anchor county + deep nights (EAGLE-I)
        with rasterio.open(os.path.join(NTL, f'floor_{ev}_post.tif')) as src:
            bbox = list(src.bounds)                       # EPSG:4326 native
        roi = counties[counties.intersects(box(*bbox))]
        fips_set = set(roi['GEOID'])
        daily = outage_daily(ev, fips_set, d_lo, d_hi)
        best = anchor_county(daily, fips_set, hh, roi)
        if best['fips'] is None:
            row.update(e3='FAIL', note='no anchor county (EAGLE-I)')
            recs.append(row); print(f'  {ev:24s} FAIL no anchor county'); continue

        s = daily[best['fips']]
        frac = s / hh[best['fips']]
        deep_days = frac[frac >= DEEP_RATIO * best['peak']].index.normalize()
        deep_avail = pd.DatetimeIndex([d for d in deep_days if d in set(post_dates)])
        row.update(anchor_county=best['name'], anchor_fips=best['fips'],
                   peak_frac=round(float(best['peak']), 3),
                   deep_days=len(deep_days), n_deep_avail=len(deep_avail))

        # cross-check vs stage-1 screening (anchor rule identical; bbox from own TIF)
        ref = scr_old[scr_old.event == ev]
        if ref.empty:
            ref = scr_new[scr_new.event == ev]
        if not ref.empty:
            for col, mine in (('peak_frac', row['peak_frac']), ('deep_days', row['deep_days'])):
                theirs = ref[col].iloc[0]
                if theirs != mine:
                    print(f'  [warn] {ev}: {col} mine={mine} stage1={theirs} '
                          f"(bbox/county set differs)")

        # baseline + SNR gate
        baseline = np.nanmedian(pre_stack, axis=0)
        gate = np.isfinite(baseline) & (baseline >= SNR_GATE)
        row['n_snr_pix'] = int(gate.sum())
        row['r4'] = row['n_snr_pix'] >= SNR_PIX_N

        if len(deep_avail) == 0:
            row.update(e3='FAIL', note='no deep night with imagery',
                       share_z_gt_1p645=np.nan, f95=np.nan)
            recs.append(row)
            print(f"  {ev:24s} {row['date']}  anchor={row['anchor_county']:16s} "
                  f"deep={len(deep_days):3d} deep∩img=0  FAIL")
            continue

        # F over deep-available nights
        didx = np.array([np.where(post_dates == d)[0][0] for d in deep_avail])
        with np.errstate(divide='ignore', invalid='ignore'):
            F = np.nanmedian(post_stack[didx], axis=0) / baseline

        # placebo: K pseudo-windows from pre nights, same length, per-pixel F
        rng = np.random.default_rng(SEEDS[ev])
        L = min(len(deep_avail), len(pre_dates))
        Fp = np.full((K_PLACEBO,) + baseline.shape, np.nan)
        for k in range(K_PLACEBO):
            sel = rng.choice(len(pre_dates), L, replace=False)
            with np.errstate(divide='ignore', invalid='ignore'):
                Fp[k] = np.nanmedian(pre_stack[sel], axis=0) / baseline
        Fp_pool = Fp[:, gate].ravel()
        f95 = float(np.nanpercentile(Fp_pool, 95))

        pl_mean = np.nanmean(Fp, axis=0)
        pl_std  = np.nanstd(Fp, axis=0, ddof=1)
        z = np.where(pl_std > 1e-12, (F - pl_mean) / np.where(pl_std > 1e-12, pl_std, 1),
                     0.0)
        share = float((z[gate] > Z_STAR).mean())
        row.update(e3='OK', f95=round(f95, 4), share_z_gt_1p645=round(share, 4),
                   placebo_seed=SEEDS[ev],
                   note='PR denominator caveat' if best['fips'].startswith('72') else '')

        np.savez_compressed(
            os.path.join(OUTD, f'{ev}.npz'),
            F=F.astype(np.float32), z=z.astype(np.float32),
            baseline=baseline.astype(np.float32), gate=gate,
            placebo_mean=pl_mean.astype(np.float32),
            placebo_std=pl_std.astype(np.float32),
            f95_event=np.float32(f95),
            pre_dates=pre_dates.astype('datetime64[D]'),
            post_dates=post_dates.astype('datetime64[D]'),
            deep_avail=deep_avail.values.astype('datetime64[D]'),
            pre_mean_gated=np.nanmean(pre_stack[:, gate], axis=1).astype(np.float32),
            post_mean_gated=np.nanmean(post_stack[:, gate], axis=1).astype(np.float32))
        recs.append(row)
        print(f"  {ev:24s} {row['date']}  {pre_side:5s} anchor={row['anchor_county']:16s} "
              f"preN={row['n_pre_nights']:3d} deep={row['deep_days']:3d} "
              f"deep∩img={len(deep_avail):3d}  pix={row['n_snr_pix']:6d}  "
              f"f95={f95:.3f}  z>{Z_STAR}: {share*100:5.1f}%  {row['e3']}")

    out = pd.DataFrame(recs)
    out.to_csv(os.path.join(WS, 'data', 'result', 'e3_measurement_summary.csv'),
               index=False)
    print('-' * 96)
    ok = out[out.e3 == 'OK']
    print(f"E3 OK {len(ok)}/{len(out)}  ->  data/result/e3_measurement_summary.csv")
    if len(ok):
        print(f"  R3 fail: {int((~ok.r3).sum())}   R4 fail: {int((~ok.r4).sum())}")
        print(f"  median z>1.645 share across events: "
              f"{ok.share_z_gt_1p645.median()*100:.1f}%  (placebo expectation 5%)")


if __name__ == '__main__':
    main()

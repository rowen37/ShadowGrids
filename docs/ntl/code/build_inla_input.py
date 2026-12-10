"""
build_inla_input.py
===================
Build the per-pixel x per-night observation table for the latent-state model
(model_spec v1 §1-3) from the E3 inputs. Pure E1-E4 data (NTL + EAGLE-I +
baseline); no anchor/covariate data is touched.

Per event (events with E3 = OK):
  y(s,t) = log(L + c0) - log(B + c0)      c0 = 0.1 nW/cm2/sr (spec §2)
  q(t)   = anchor-county day outage fraction (ACS households denominator);
           PR events: q_hat = frac / peak (spec §1, never cross-compared)
  D(t)   = 1[post side AND frac >= 0.8 x county peak]   (frozen deep rule)
  Nights beyond the ±45 d treatment window (no EAGLE-I slice) are dropped.

Outputs (data/result/inla_input/<event>/):
  obs.csv.gz     long table, gated pixels only
  nights.csv     per-night q / D / side
  meta.json      county, peak, deep threshold, c0, counts

Usage: python build_inla_input.py [event ...]   (default: Laura_LakeCharles)
"""
import os, sys, json
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WS   = os.path.dirname(HERE)
from e3_measurement import (CFG, NTL, RAW, load_households, load_aligned,
                            outage_daily, anchor_county, event_date,
                            DEEP_RATIO, WINDOW_DAYS, SNR_GATE)
import geopandas as gpd

C0        = 0.1
OUT_ROOT  = os.path.join(WS, 'data', 'result', 'inla_input')
POOL      = CFG['event_selection']['final_pool_20']
E3_OK     = pd.read_csv(os.path.join(WS, 'data', 'result',
                    'e3_measurement_summary.csv')).query("e3=='OK'").event.tolist()
PR_EVENTS = {'Fiona_SanJuan', 'Blackout_SanJuan25'}


def build(ev):
    d_ev = event_date(ev)
    d_lo, d_hi = d_ev - pd.Timedelta(days=WINDOW_DAYS), d_ev + pd.Timedelta(days=WINDOW_DAYS)

    roi = gpd.read_file(os.path.join(RAW, 'counties', 'tl_2020_us_county.shp'),
                        bbox=None)
    # ROI counties = stage-1 rule: all counties whose TIF footprint intersects them
    # reuse e3 main()'s approach via the TIF bounds box
    import rasterio
    with rasterio.open(os.path.join(NTL, f'floor_{ev}_post.tif')) as b:
        from shapely.geometry import box as sbox
        from rasterio.warp import transform_bounds
        w, s_, e, n = transform_bounds(b.crs, 'EPSG:4326', *b.bounds)
    roi = roi[roi.intersects(sbox(w, s_, e, n))]
    fips_set = sorted(roi.GEOID.tolist())

    hh    = load_households()
    daily = outage_daily(ev, fips_set, d_lo, d_hi)
    best  = anchor_county(daily, fips_set, hh, roi)

    s      = daily[best['fips']]
    den    = hh[best['fips']]
    frac   = (s / den).dropna()
    peak   = float(frac.max())
    thresh = DEEP_RATIO * peak
    q_rel  = bool(ev in PR_EVENTS)

    pre, pre_dates, post, post_dates, suffix, note = load_aligned(ev)

    B    = np.median(pre, axis=0)                    # per-pixel baseline (E3 recipe)
    gate = B >= SNR_GATE

    # per-night covariates on observed nights, within the ±45d treatment window
    def night_row(side, date):
        if side == 'pre':
            return dict(q=0.0, D=0)
        if not (d_lo <= date <= d_hi) or date not in frac.index:
            return None                              # beyond window / no EAGLE-I
        f = float(frac.loc[date])
        return dict(q=(f / peak if q_rel else f), D=int(f >= thresh))

    rows, nights = [], []
    for side, stack, dates in (('pre', pre, pre_dates), ('post', post, post_dates)):
        for k, date in enumerate(dates):
            nr = night_row(side, date)
            if nr is None:
                continue
            nights.append(dict(event=ev, date=str(date.date()), side=side,
                               q=nr['q'], D=nr['D']))
            L_k = stack[k]
            y_k = np.log(L_k + C0) - np.log(B + C0)
            rr, cc = np.where(gate)
            for r, c in zip(rr, cc):
                rows.append((str(date.date()), k, side, r, c, float(L_k[r, c]),
                             float(B[r, c]), float(y_k[r, c])))

    obs = pd.DataFrame(rows, columns=['date', 'band_k', 'side', 'row', 'col',
                                      'L', 'B', 'y'])
    ngt = pd.DataFrame(nights)
    obs = obs.merge(ngt, on=['date', 'side'])
    # grid coordinates (EPSG:4326 centroids) for the SPDE mesh
    # (named lon/lat -- 'y' is the response and must not be overwritten)
    with rasterio.open(os.path.join(NTL, f'floor_{ev}_post.tif')) as b:
        T = b.transform
        nodata = b.nodata
    obs['lon'] = [T.c + (c + 0.5) * T.a for c in obs['col']]
    obs['lat'] = [T.f + (r + 0.5) * T.e for r in obs['row']]
    # drop gap-fill / nodata observations (per pixel-night); threshold covers
    # both declared nodata and the 5000 fill seen in the exports
    fill_cut = float(nodata) if nodata is not None else 5000.0
    n_fill = int((obs.L >= min(fill_cut, 5000.0) - 1e-6).sum())
    obs = obs[obs.L < min(fill_cut, 5000.0)]
    obs['pixel_id'] = obs['row'].astype(str) + '_' + obs['col'].astype(str)
    obs = obs[['event', 'date', 'side', 'q', 'D', 'pixel_id', 'row', 'col',
               'lon', 'lat', 'B', 'L', 'y']].sort_values(['date', 'pixel_id'])

    out = os.path.join(OUT_ROOT, ev)
    os.makedirs(out, exist_ok=True)
    obs.to_csv(os.path.join(out, 'obs.csv.gz'), index=False, compression='gzip')
    ngt.to_csv(os.path.join(out, 'nights.csv'), index=False)
    meta = dict(event=ev, anchor_county=best['name'], fips=best['fips'],
                peak_frac=round(peak, 4), deep_threshold=round(thresh, 4),
                q_scale='frac/peak (PR relative)' if q_rel else 'frac',
                c0=C0, pre_suffix=suffix, grid_note=note, nodata=nodata,
                n_fill_obs_dropped=n_fill,
                n_nights=len(ngt), n_pre=int((ngt.side == 'pre').sum()),
                n_post=int((ngt.side == 'post').sum()),
                n_deep=int(ngt.D.sum()), n_pixels=int(gate.sum()), n_obs=len(obs))
    json.dump(meta, open(os.path.join(out, 'meta.json'), 'w'), indent=2)
    print(f"{ev}: nights={meta['n_nights']} (pre {meta['n_pre']} / post "
          f"{meta['n_post']} / deep {meta['n_deep']})  pixels={meta['n_pixels']}"
          f"  obs={meta['n_obs']}  county={best['name']} peak={peak:.3f}")
    return obs, ngt, meta


if __name__ == '__main__':
    evs = sys.argv[1:] or ['Laura_LakeCharles']
    for ev in evs:
        assert ev in POOL and ev in E3_OK, f'{ev}: not in pool or E3!=OK'
        build(ev)

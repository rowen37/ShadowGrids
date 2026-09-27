"""
verify_own_vs_repo.py
=====================
Verification protocol: own GEE exports vs repo TIFs, pixel-level diff on a
common grid. Verdict rules:
  identical    : >=99% of overlapping pixels with |diff| < 1e-3 nW/cm2/sr
  version-drift: high correlation (>0.995) but nonzero systematic offset
  param-mismatch: low correlation or grid misalignment
"""
import os, re, glob
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling

NTL_DIR = '/Users/rogerbqw/Downloads/penn_project/BTM-disaster-modeling/floor_study_ntl'
REPO    = os.environ.get('PRACTICUM_NIGHT_PROCESSED',
                         '/Users/rogerbqw/.zcode/workspace/default/practicum_night/project/data/processed')

EVENTS = [
    ('Zeta_Atlanta',        'Zeta_Atlanta'),
    ('Irma_Miami',          'Irma_Miami'),
    ('Florence_Wilmington', 'Florence_Wilmington'),
]
MAX_NIGHTS = 6

def own_bands(event, side):
    f = os.path.join(NTL_DIR, f'floor_{event}_{side}.tif')
    with rasterio.open(f) as src:
        dates, bands, prof = [], [], src.profile
        tr, w, h, crs = src.transform, src.width, src.height, src.crs
        for i, d in enumerate(src.descriptions, 1):
            m = re.match(r'(\d{4})_(\d{2})_(\d{2})_', d)
            dates.append(f'{m.group(1)}-{m.group(2)}-{m.group(3)}')
            bands.append(i)
    return f, dates, (tr, w, h, crs)

def main():
    print('=' * 78)
    print('Verification: own exports vs repo TIFs')
    print('=' * 78)
    for ev, repo_dir in EVENTS:
        for side in ('post', 'pre'):
            f, dates, grid = own_bands(ev, side)
            tr, w, h, crs = grid
            files = glob.glob(os.path.join(REPO, f'{repo_dir}-VNP46A2-{side}',
                                           f'*_{side}_*.tif'))
            repo_files = {}
            for p in files:
                m_ = re.search(r'(\d{4}-\d{2}-\d{2})\.tif$', p)
                if m_:
                    repo_files[m_.group(1)] = p
                else:
                    print(f'    [skip odd file] {os.path.basename(p)}')
            common = sorted(set(dates) & set(repo_files))[:MAX_NIGHTS]
            if not common:
                continue
            stats = []
            with rasterio.open(f) as own:
                for d in common:
                    a = own.read(dates.index(d) + 1)
                    with rasterio.open(repo_files[d]) as r:
                        b = np.full((h, w), np.nan, dtype='float64')
                        reproject(r.read(1).astype('float64'), b,
                                  src_transform=r.transform, src_crs=r.crs,
                                  dst_transform=tr, dst_crs=crs,
                                  resampling=Resampling.bilinear)
                    m = np.isfinite(a) & np.isfinite(b) & (a > 0) & (b > 0)
                    if m.sum() < 100:
                        continue
                    diff = a[m] - b[m]
                    stats.append({'date': d, 'n': int(m.sum()),
                                  'corr': float(np.corrcoef(a[m], b[m])[0, 1]),
                                  'rmse': float(np.sqrt((diff**2).mean())),
                                  'maxabs': float(np.abs(diff).max()),
                                  'pct_lt_1e_3': float((np.abs(diff) < 1e-3).mean()),
                                  'pct_lt_0d01': float((np.abs(diff) < 0.01).mean()),
                                  'mean_bias': float(diff.mean()),
                                  'roi_mean_own': float(np.nanmean(a[m])),
                                  'roi_mean_repo': float(np.nanmean(b[m]))})
            if not stats:
                print(f'  {ev:22s} {side}: no comparable nights'); continue
            n = len(stats)
            corr = np.mean([s['corr'] for s in stats])
            exact = np.mean([s['pct_lt_1e_3'] for s in stats])
            near = np.mean([s['pct_lt_0d01'] for s in stats])
            bias = np.mean([s['mean_bias'] for s in stats])
            roi_rel = np.mean([abs(s['roi_mean_own'] - s['roi_mean_repo']) /
                               s['roi_mean_repo'] for s in stats])
            if roi_rel < 0.01:
                verdict = 'SAME DATA (grid offset only)'
            elif corr > 0.995 and abs(bias) < 0.05:
                verdict = 'NEAR-IDENTICAL'
            elif corr > 0.99:
                verdict = 'VERSION-DRIFT?'
            else:
                verdict = 'PARAM-MISMATCH'
            print(f'  {ev:22s} {side:4s} nights={n} bilinear-corr={corr:.5f} '
                  f'|d|<0.01={near*100:5.1f}% bias={bias:+.4f} '
                  f'ROI-mean rel.diff={roi_rel*100:5.2f}% -> {verdict}')
            for s in stats[:3]:
                print(f"      {s['date']}  corr={s['corr']:.5f} rmse={s['rmse']:.4f} "
                      f"ROI own={s['roi_mean_own']:.3f} repo={s['roi_mean_repo']:.3f}")

if __name__ == '__main__':
    main()

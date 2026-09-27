"""
extract_extreme_pixels.py
=========================
Lock the per-event extreme persistent-illumination pixel sets:
  extreme(e) = { gated pixels with z_F > 2.33 }   (frozen sensitivity threshold)

Coordinates: the E3 npz stores arrays on the pre/post COMMON grid (see
e3_measurement.load_aligned); the common-grid origin inside the post TIF is
recomputed here with the same integer-offset logic.

Output: data/result/e3/extreme_pixels_z233.csv
        event, row, col, lon, lat, F, z, baseline
"""
import os, sys
import numpy as np
import pandas as pd
import rasterio

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
WS   = os.path.dirname(HERE)
import json
from e3_measurement import NTL
CFG = json.load(open(os.path.join(WS, 'frozen_config.json')))
POOL = CFG['event_selection']['final_pool_20']
E3_OK = pd.read_csv(os.path.join(WS, 'data', 'result',
                    'e3_measurement_summary.csv')).query("e3=='OK'").event.tolist()
Z_CUT = 2.33


def common_origin(ev):
    """Origin (row, col) of the load_aligned common grid in post-TIF pixel coords."""
    suffix = 'pre90' if os.path.exists(os.path.join(NTL, f'floor_{ev}_pre90.tif')) else 'pre'
    with rasterio.open(os.path.join(NTL, f'floor_{ev}_{suffix}.tif')) as a, \
         rasterio.open(os.path.join(NTL, f'floor_{ev}_post.tif')) as b:
        fx = (b.transform.c - a.transform.c) / a.transform.a
        fy = (b.transform.f - a.transform.f) / a.transform.e
        fx, fy = int(round(fx)), int(round(fy))
        r0 = max(0, fy); c0 = max(0, fx)
        return b.transform, r0 - fy, c0 - fx      # origin of common grid in post coords


rows = []
for ev in E3_OK:
    z = np.load(os.path.join(WS, 'data', 'result', 'e3', f'{ev}.npz'))
    gate, F, zf, base = z['gate'], z['F'], z['z'], z['baseline']
    T, r0, c0 = common_origin(ev)
    rr, cc = np.where(gate & (zf > Z_CUT))
    for r, c in zip(rr, cc):
        rows.append(dict(event=ev, row=int(r), col=int(c),
                         lon=T.c + (c0 + c + 0.5) * T.a,
                         lat=T.f + (r0 + r + 0.5) * T.e,
                         F=round(float(F[r, c]), 4), z=round(float(zf[r, c]), 3),
                         baseline=round(float(base[r, c]), 4)))
    print(f'{ev:22s} extreme={len(rr):5d} / {int(gate.sum())} ({len(rr)/gate.sum()*100:.2f}%)')

out = pd.DataFrame(rows)
out.to_csv(os.path.join(WS, 'data', 'result', 'e3', 'extreme_pixels_z233.csv'),
           index=False)
print(f'\ntotal {len(out)} pixels -> data/result/e3/extreme_pixels_z233.csv')
print(out.groupby('event').size().describe().round(1).to_string(), '\n(pixels per event)')

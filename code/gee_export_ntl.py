"""
gee_export_ntl.py
=================
Own-recipe VIIRS Black Marble export for the floor study (20 events).

Recipe (frozen; mirrors repo download recipe for verification protocol):
  collection : NASA/VIIRS/002/VNP46A2
  band       : Gap_Filled_DNB_BRDF_Corrected_NTL  (x 0.1 scale)
  cloud      : QF_Cloud_Mask bits 6-7 (cloud), 8 (shadow), 9 (cirrus);
               image usable if ROI cloud fraction < 0.30
  window     : pre  = event_date-60d .. event_date-1d
               post = event_date .. event_date+89d
  grid       : 500 m native scale, EPSG:4326, nearest (default)
  output     : one multi-band GeoTIFF per event-side (band = date),
               plus per-event cloud-fraction manifest CSV. Google Drive
               folder 'floor_study_ntl'.
"""

import os, glob
from datetime import datetime, timedelta
import ee
import rasterio
from rasterio.warp import transform_bounds

WS   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# reference repo location is configurable; default = original zcode workspace copy
REPO = os.environ.get('PRACTICUM_NIGHT',
                      '/Users/rogerbqw/.zcode/workspace/default/practicum_night')

DRIVE_FOLDER = 'floor_study_ntl'
CLOUD_MAX    = 0.30

LEGACY = {  # event -> date (bboxes derived from repo TIF footprints, reproj to 4326)
    'Florence_MyrtleBeach': '2018-09-15', 'Florence_Wilmington': '2018-09-14',
    'IceStorm_OKC':         '2020-10-27', 'Irma_Savannah':       '2017-09-11',
    'Isaias_Newark':        '2020-08-04', 'Isaias_Westchester':  '2020-08-04',
    'Matthew_Fayetteville': '2016-10-08', 'Severe_Detroit':      '2019-07-20',
    'Uri_Houston':          '2021-02-15', 'Zeta_Atlanta':        '2020-10-29',
    'Zeta_Birmingham':      '2020-10-29', 'Ian_CharlotteHarbor': '2022-09-28',
    'Ian_FortMyers':        '2022-09-28', 'Ida_NewOrleans':      '2021-08-29',
    'Irma_Miami':           '2017-09-10', 'Laura_LakeCharles':   '2020-08-27',
}
NEW = {
    'Fiona_SanJuan':      ('2022-09-18', [-67.30, 17.90, -65.20, 18.60]),
    'Blackout_SanJuan25': ('2025-04-06', [-67.30, 17.90, -65.20, 18.60]),
    'Helene_Asheville':   ('2024-09-26', [-82.75, 35.45, -82.35, 35.75]),
    'Milton_Tampa':       ('2024-10-09', [-82.80, 27.75, -82.20, 28.15]),
}

def legacy_bbox(ev):
    d = glob.glob(os.path.join(REPO, 'project/data/processed', f'{ev}-VNP46A2-pre'))
    if not d:
        return None
    tifs = sorted(glob.glob(os.path.join(d[0], '*.tif')))
    if not tifs:
        return None
    with rasterio.open(tifs[0]) as src:
        w, s, e, n = transform_bounds(src.crs, 'EPSG:4326', *src.bounds)
    return [w, s, e, n]

def cloudy_fraction(img, region):
    qf = img.select('QF_Cloud_Mask')
    m = ee.Image(0)
    for b in (6, 7, 8, 9):
        m = m.Or(qf.rightShift(b).bitwiseAnd(1))
    frac = (m.rename('cloudy')
             .reduceRegion(reducer=ee.Reducer.mean(), geometry=region,
                           scale=500, bestEffort=True)
             .get('cloudy'))
    return img.set('cloudfrac', frac)

def ntl_bands(col):
    return col.map(lambda im: im.select('Gap_Filled_DNB_BRDF_Corrected_NTL')
                   .multiply(0.1).copyProperties(im, ['system:time_start']))

def submit_event(ev, date_str, bbox, events_out):
    d0 = datetime.strptime(date_str, '%Y-%m-%d')
    pre = (d0 - timedelta(days=60), d0 - timedelta(days=1))
    post = (d0, d0 + timedelta(days=89))
    roi = ee.Geometry.Rectangle(bbox, proj='EPSG:4326', evenInclusive=True)
    col = ee.ImageCollection('NASA/VIIRS/002/VNP46A2')

    tasks = []
    for side, (lo, hi) in (('pre', pre), ('post', post)):
        sub = (col.filterDate(lo.strftime('%Y-%m-%d'),
                              (hi + timedelta(days=1)).strftime('%Y-%m-%d'))
                  .filterBounds(roi))
        sub = sub.map(lambda im: cloudy_fraction(im, roi))
        usable = sub.filterMetadata('cloudfrac', 'less_than', CLOUD_MAX)
        n_usable = usable.size().getInfo()
        n_total = sub.size().getInfo()
        print(f"  {ev:22s} {side:4s}: {n_total} nights in window, {n_usable} usable")
        if n_usable == 0:
            continue
        stack = ntl_bands(usable).toBands()
        task = ee.batch.Export.image.toDrive(
            image=stack, description=f'floor_{ev}_{side}',
            folder=DRIVE_FOLDER, fileNamePrefix=f'floor_{ev}_{side}',
            region=roi, scale=500, crs='EPSG:4326', maxPixels=1e10)
        task.start(); tasks.append((f'floor_{ev}_{side}', task.id))
        # manifest: one row per night with cloud fraction
        mani = sub.map(lambda im: ee.Feature(None, {
            'event': ev, 'side': side,
            'date': ee.Date(im.get('system:time_start')).format('YYYY-MM-dd'),
            'cloudfrac': im.get('cloudfrac')}))
        t2 = ee.batch.Export.table.toDrive(
            collection=mani, description=f'floor_{ev}_{side}_mani',
            folder=DRIVE_FOLDER, fileNamePrefix=f'floor_{ev}_{side}_mani',
            fileFormat='CSV')
        t2.start(); tasks.append((f'floor_{ev}_{side}_mani', t2.id))
    events_out.extend(tasks)

def main():
    ee.Initialize(project='btm-modeling')
    print('=' * 74)
    print(f'GEE export · 20 events · pre60/post90 · cloud<0.30 · EPSG:4326 @500m')
    print('=' * 74)
    out = []
    for ev, ds in sorted(LEGACY.items()):
        bb = legacy_bbox(ev)
        if bb is None:
            print(f'  [SKIP] {ev}: no repo TIF footprint'); continue
        submit_event(ev, ds, bb, out)
    for ev, (ds, bb) in sorted(NEW.items()):
        submit_event(ev, ds, bb, out)
    print('-' * 74)
    print(f'{len(out)} tasks submitted -> Drive folder "{DRIVE_FOLDER}/"')
    for name, tid in out:
        print(f'  {tid}  {name}')

if __name__ == '__main__':
    main()

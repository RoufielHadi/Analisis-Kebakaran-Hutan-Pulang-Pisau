"""Unduh dan periksa potongan MODIS MCD64A1.061 h29v09 dari Planetary Computer."""
import argparse
import re
from pathlib import Path
import hashlib
import json
import time
from calendar import isleap
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

import numpy as np
import pandas as pd
import rasterio as rio
from rasterio.windows import Window

from gabung_gee import ROOT, FOLDER, STARTS, NODATA, SPHERE, check_grid, check_schema

NASA = 'https://cmr.earthdata.nasa.gov/search/granules.json?producer_granule_id='
API = 'https://planetarycomputer.microsoft.com/api/'
BLOB = 'https://modiseuwest.blob.core.windows.net/modis-061-cogs/'
CACHE = ROOT / 'data/raw/mcd64_pc'
OUTPUT = ROOT / 'output/v2'
BANDS = ('Burn_Date', 'QA')


def request(url):
    for attempt in range(4):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except OSError as exc:
            if attempt == 3:
                raise RuntimeError(f'{type(exc).__name__} untuk {url.split("?")[0]}') from None
            time.sleep(2**attempt)


def catalog(start):
    # The entire AOI falls inside one tile. Only the tile ID determines the crop.
    url = (API + 'stac/v1/search?collections=modis-64A1-061&bbox=113.8,-3.1,114.1,-1.8'
           f'&datetime={start}-01-01T00:00:00Z/{start+3}-12-31T23:59:59Z&limit=100')
    items = json.loads(request(url))['features']
    jobs = {}
    for item in items:
        if 'h29v09' not in item['id'].lower():
            continue
        prop = item['properties']
        month = (prop.get('start_datetime') or prop['datetime'])[:7].replace('-', '')
        for key in BANDS:
            href = item['assets'][key]['href'].split('?')[0]
            if not href.startswith(BLOB) or (month, key) in jobs:
                raise ValueError(f'Periksa URL atau duplikasi {month} {key}')
            jobs[month, key] = href
    expected = {(f'{y}{m:02d}', b) for y in range(start, start+4) for m in range(1, 13) for b in BANDS}
    if jobs.keys() - expected:
        raise ValueError(f'Periksa kelengkapan katalog {start}: {expected ^ jobs.keys()}')
    if expected - jobs.keys():
        print("Katalog tidak lengkap", sorted(expected - jobs.keys()))
    return jobs


def download(start_year=2001):
    CACHE.mkdir(parents=True, exist_ok=True)
    token = json.loads(request(API + 'sas/v1/token/modiseuwest/modis-061-cogs'))['token'].lstrip('?')

    def fetch(job):
        (stamp, key), href = job
        path = CACHE / f'{stamp}_{key}.tif'
        if path.exists():
            with rio.open(path) as stored:
                if stored.tags().get('source') == href:
                    return
            raise ValueError(f'URL berbeda: {path.name}')
        with rio.MemoryFile(request(href+'?'+token)) as mem, mem.open() as src:
            # Align to the buffered PP_RAW_MODIS export, using MODIS grid indices.
            col = 27207 - round(src.transform.c / src.res[0])
            row = 365 + round(src.transform.f / src.res[1])
            win = Window(col, row, 230, 470)
            a = src.read(1, window=win)
            if a.shape != (470, 230) or abs(src.res[0]-463.31271653) > .001:
                raise ValueError(path.name)
            tmp = path.with_suffix('.part')
            with rio.open(tmp, 'w', driver='GTiff', width=230, height=470, count=1,
                          dtype=a.dtype, crs=src.crs, transform=src.window_transform(win),
                          compress='deflate') as dst:
                dst.write(a, 1)
                dst.update_tags(source=href, item=stamp)
            tmp.replace(path)

    with ThreadPoolExecutor(8) as pool:
        for start in STARTS:
            if start < start_year:
                continue
            list(pool.map(fetch, catalog(start).items()))
            print(f'{start}-{start+3} unduhan dari katalog selesai')
    missing = [f'{year}{month:02d}_{key}.tif' for year in range(2001, 2025)
               for month in range(1, 13) for key in BANDS
               if not (CACHE/f'{year}{month:02d}_{key}.tif').is_file()]
    if missing and set(missing) != {'202309_Burn_Date.tif', '202309_QA.tif'}:
        raise FileNotFoundError(f'Belum tersedia: {missing}')


def import_september(path):
    """Read the original NASA HDF4 tile, preserving the native pixel indices."""
    try:
        from pyhdf.SD import SD, SDC
    except ImportError as exc:
        raise RuntimeError("Impor HDF4 memerlukan python -m pip install pyhdf") from exc
    if not re.fullmatch(r'MCD64A1\.A2023244\.h29v09\.061\.\d{13}\.hdf', path.name):
        raise ValueError('Harus granula MCD64A1.061 h29v09 September 2023')
    src = SD(str(path), SDC.READ)
    try:
        attrs = src.attributes()
        if path.name not in attrs.get('CoreMetadata.0', ''):
            raise ValueError('Identitas berkas dan metadata NASA berbeda')
        data = {}
        for key in BANDS:
            field = src.select(key.replace('_', ' '))
            try:
                if tuple(field.info()[2]) != (2400, 2400):
                    raise ValueError('Ukuran tile MODIS salah')
                # h29v09 starts at column 26400 east of x=0, row 0 south of y=0.
                data[key] = field[365:835, 807:1037]
            finally:
                field.endaccess()
    finally:
        src.end()
    with rio.open(FOLDER/'PP_RAW_MODIS_2021.tif') as ref:
        check_grid(ref, 'native')
        old, quality = ref.read([65, 66])
        hit = old > 0
        day, qa = data['Burn_Date'], data['QA']
        if (ref.descriptions[64:66] != ('202309_BurnDate', '202309_QA')
                or not hit.any() or not np.array_equal(day[hit], old[hit])
                or not np.array_equal(qa[hit], quality[hit])
                or not np.any((day == 0) & ((qa & 7) == 3))):
            raise ValueError('September 2023 tidak cocok dengan ekspor atau tanpa nol valid')
        transform = ref.transform
    CACHE.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    for key, a in data.items():
        target = CACHE/f'202309_{key}.tif'
        if target.exists():
            with rio.open(target) as existing:
                if not np.array_equal(existing.read(1), a):
                    raise ValueError(f'Konflik data {target.name}')
            continue
        tmp = target.with_suffix('.part')
        with rio.open(tmp, 'w', driver='GTiff', width=230, height=470, count=1,
                      dtype=a.dtype, crs=SPHERE, transform=transform, compress='deflate') as dst:
            dst.write(a, 1)
            dst.update_tags(source=NASA+path.name, item='202309', original_sha256=digest)
        tmp.replace(target)


def prepare(end_year=2024):
    """Bandingkan deteksi yang masih tersimpan di GEE sebelum memakai sumber baru."""
    if end_year not in (2020, 2024):
        raise ValueError('Pilih 2020 atau 2024')
    manifest, audit = [], []
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for start in range(2001, end_year+1, 4):
        target = FOLDER / f'PP_PC_MODIS_{start}.tif'
        tmp = target.with_suffix('.part')
        with rio.open(FOLDER / f'PP_RAW_MODIS_{start}.tif') as ref:
            check_grid(ref, 'native')
            check_schema(ref, [f'{y}{m:02d}_{k}' for y in range(start, start+4)
                               for m in range(1, 13) for k in ('BurnDate','QA')])
            with rio.open(tmp, 'w', driver='GTiff', width=ref.width, height=ref.height,
                          transform=ref.transform, crs=SPHERE, count=96, dtype='int16',
                          nodata=NODATA, compress='deflate') as dst:
                for i in range(48):
                    year = start + i//12
                    stamp = f'{year}{i%12+1:02d}'
                    if stamp == '202309' and not any((CACHE/f'{stamp}_{k}.tif').exists() for k in BANDS):
                        # A confirmed gap is kept masked in both comparisons, never set to zero.
                        print('September 2023 tidak tersedia. M dan full 2023 dikeluarkan.')
                        dst.update_tags(excluded_year='2023')
                        audit.append(dict(month=stamp, gee_positive=int((ref.read(2*i+1)>0).sum()),
                                          mismatch=np.nan, valid_zero=0, valid_positive=0))
                        for j, key in enumerate(('BurnDate','QA'), 1):
                            dst.write(np.full(ref.shape, NODATA, dtype='int16'), 2*i+j)
                            dst.set_band_description(2*i+j, f'{stamp}_{key}')
                        continue
                    data = {}
                    for key in BANDS:
                        path = CACHE / f'{stamp}_{key}.tif'
                        with rio.open(path) as src:
                            url = src.tags().get('source', '')
                            if (src.shape != ref.shape or not src.transform.almost_equals(
                                    ref.transform, precision=.2) or not (url.startswith(BLOB) or
                                        (stamp == '202309' and url.startswith(NASA+'MCD64A1.A2023244.h29v09.061.')
                                         and src.tags().get('original_sha256')))
                                    or src.tags().get('item') != stamp):
                                raise ValueError(f'Periksa asal atau registrasi {path.name}')
                            data[key] = src.read(1).astype('int16')
                            manifest.append(dict(month=stamp, band=key, url=url,
                                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
                    day, qa = data['Burn_Date'], data['QA']
                    old, oldqa = ref.read([2*i+1, 2*i+2])
                    hit = old > 0
                    diff = int((hit & ((day != old) | (qa != oldqa))).sum())
                    missing = (day < 0) | (day > 365+isleap(year))
                    good = ((qa & 7) == 3) & ~missing
                    neg = int((good & (day == 0)).sum())
                    audit.append(dict(month=stamp, gee_positive=int(hit.sum()), mismatch=diff,
                                      valid_zero=neg, valid_positive=int((good & (day > 0)).sum())))
                    if diff or not neg:
                        raise ValueError(f'Periksa {stamp}, perbedaan {diff}, nol valid {neg}')
                    for j, (field, a) in enumerate([('BurnDate',day),('QA',qa)], 1):
                        dst.write(np.where(missing,NODATA,a).astype('int16'), 2*i+j)
                        dst.set_band_description(2*i+j, f'{stamp}_{field}')
                dst.update_tags(product='MCD64A1.061', tile='h29v09', source='See manifest_mcd64.csv')
        tmp.replace(target)
    dest = OUTPUT if end_year == 2024 else OUTPUT/'sementara_2001_2020'
    dest.mkdir(exist_ok=True)
    pd.DataFrame(manifest).to_csv(dest/'manifest_mcd64.csv', index=False)
    pd.DataFrame(audit).to_csv(dest/'audit_mcd64.csv', index=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--end-year', type=int, choices=[2020,2024], default=2024)
    parser.add_argument('--start-year', type=int, choices=STARTS, default=2001,
                        help='Blok awal unduhan. Blok sebelumnya harus sudah tersedia.')
    parser.add_argument('--september-hdf', type=Path)
    args = parser.parse_args()
    if args.download:
        download(args.start_year)
    if args.september_hdf:
        import_september(args.september_hdf)
    prepare(args.end_year)

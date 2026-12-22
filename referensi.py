"""Potongan lokal COG publik. Jalankan dengan --download untuk mengambil data."""
from pathlib import Path
import argparse
import hashlib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio as rio
from rasterio.warp import transform_bounds, reproject, Resampling
from rasterio.windows import from_bounds

ROOT = Path(__file__).resolve().parent
RAW = ROOT / 'data/raw'
OUT = ROOT / 'output/v2'
DATES = ['20190725', '20190829', '20191023', '20191107']
SAMPLE = (114.06, -2.34, 114.11, -2.29)
NORTH = (114.08, -2.27, 114.11, -2.24)
PP = (113.56, -3.49, 114.37, -1.51)
HANSEN = 'Hansen_GFC-2023-v1.11_{}_00N_110E.tif'


def sources():
    for key in ['lossyear', 'datamask', 'treecover2000']:
        name = HANSEN.format(key)
        yield name, 'https://storage.googleapis.com/earthenginepartners-hansen/GFC-2023-v1.11/' + name, PP
    for day, sat in zip(DATES, 'ABAB'):
        item = f'S2{sat}_49MHT_{day}_0_L2A'
        base = 'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/'
        for key, band in zip(['scl', 'nir08', 'swir22', 'red', 'green'],
                             ['SCL', 'B8A', 'B12', 'B04', 'B03']):
            url = f'{base}49/M/HT/2019/{int(day[4:6])}/{item}/{band}.tif'
            yield f'{item}_{key}.tif', url, SAMPLE
            if day in (DATES[0], DATES[2]):
                yield f'north_{item}_{key}.tif', url, NORTH


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url, bbox in sources():
        path = RAW / name
        if path.exists():
            continue
        with rio.open(url) as src:
            bounds = transform_bounds('EPSG:4326', src.crs, *bbox)
            win = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
            data = src.read(1, window=win)
            if data.shape != (win.height, win.width):
                raise ValueError(name)
            tmp = path.with_suffix('.part')
            with rio.open(tmp, 'w', driver='GTiff', height=win.height, width=win.width,
                          count=1, dtype=data.dtype, crs=src.crs,
                          transform=src.window_transform(win), compress='deflate') as dst:
                dst.write(data, 1)
                dst.update_tags(source=url)
            tmp.replace(path)


def inspect():
    OUT.mkdir(parents=True, exist_ok=True)
    records, grids = [], {}
    for name, url, bbox in sources():
        path = RAW / name
        with rio.open(path) as src:
            low, high = {'lossyear': (0, 23), 'datamask': (0, 2),
                         'treecover2000': (0, 100), 'scl': (0, 11)}.get(
                             next((k for k in ['lossyear','datamask','treecover2000','scl'] if k in name), ''), (0, 65535))
            a = src.read(1)
            grid = src.crs, src.transform, src.shape
            key = 'Hansen' if name.startswith('Hansen') else (bbox,src.res)
            coords = transform_bounds('EPSG:4326', src.crs, *bbox)
            if (src.tags().get('source') != url or grids.setdefault(key, grid) != grid
                    or a.min() < low or a.max() > high or not a.any()
                    or max(abs(x-y) for x, y in zip(coords, src.bounds)) > 2*max(src.res)):
                raise ValueError(f'Periksa sumber, grid atau nilai {name}')
            records.append(dict(file=name, url=url, crs=str(src.crs), shape=str(src.shape),
                                minimum=a.min(), maximum=a.max(),
                                sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    pd.DataFrame(records).to_csv(OUT / 'manifest.csv', index=False)


def sentinel():
    fig, axes = plt.subplots(2, 2, figsize=(10, 10))
    results, pairs = [], []
    for day, ax in zip(DATES, axes.flat):
        files = {p.stem.split('_')[-1]: p for p in RAW.glob(f'S2*_{day}_*_L2A_*.tif')}
        with rio.open(files['scl']) as grid:
            clear = np.isin(grid.read(1), [4, 5])
            def channel(key):
                with rio.open(files[key]) as src:
                    return reproject(rio.band(src, 1), np.zeros(grid.shape, 'float32'),
                                     dst_transform=grid.transform, dst_crs=grid.crs,
                                     resampling=Resampling.average)[0]
            n, s, red, green = map(channel, ['nir08','swir22','red','green'])
            clear &= (n > 0) & (s > 0) & (red > 0) & (green > 0)
            nbr = (n-s) / np.maximum(n+s, 1)
            pairs.append((clear, nbr))
            common = pairs[0][0] & clear
            delta = pairs[0][1][common] - nbr[common]
            results.append(dict(date=day, clear_pct=100*clear.mean(), paired_pixels=common.sum(),
                                median_dnbr=np.median(delta) if delta.size else np.nan,
                                dnbr_gt_02=int((delta > .2).sum())))
            rgb = np.clip(np.dstack((s,n,green)) / 4000, 0, 1)
            rgb[~clear] = .87
            ax.imshow(rgb)
            ax.set_title(f'{day}   |   {clear.mean():.1%} lolos SCL')
            ax.axis('off')
    fig.tight_layout()
    fig.savefig(OUT / 'sentinel.png', dpi=140)
    plt.close(fig)
    pd.DataFrame(results).to_csv(OUT / 'sentinel.csv', index=False)
    return pd.DataFrame(results)


def compare_sample(codes, crs, transform, north=False):
    """Kelas 0/1/2/3, 255 bila tidak teramati. Pasangkan pusat piksel S2 ke sel produk."""
    prefix = 'north_' if north else ''
    dates = [DATES[0], DATES[2]]
    layers = []
    for day in dates:
        files = {p.stem.split('_')[-1]: p for p in RAW.glob(f'{prefix}S2*_{day}_*_L2A_*.tif')}
        with rio.open(files['scl']) as grid:
            valid = np.isin(grid.read(1), [4,5])
            with rio.open(files['nir08']) as nir, rio.open(files['swir22']) as swir:
                n, s = nir.read(1).astype(float), swir.read(1).astype(float)
            layers.append(np.where(valid & (n*s>0), (n-s)/np.maximum(n+s,1), np.nan))
            ids = reproject(np.arange(codes.size,dtype='int32').reshape(codes.shape)+1,
                            np.zeros(grid.shape, 'int32'), src_crs=crs, src_transform=transform,
                            dst_crs=grid.crs, dst_transform=grid.transform,
                            resampling=Resampling.nearest)[0]
    delta = layers[0]-layers[1]
    rows = []
    edge = set(np.concatenate([ids[0],ids[-1],ids[:,0],ids[:,-1]]))
    for idx in np.unique(ids):
        if idx in edge or idx == 0 or codes.flat[idx-1] == 255:
            continue
        values = delta[ids == idx]
        good = np.isfinite(values)
        if good.mean() < .8:
            continue
        row, col = divmod(int(idx)-1, codes.shape[1])
        rows.append(dict(site=prefix or 'central', row=row, col=col,
                         category=int(codes[row,col]), paired_fraction=good.mean(),
                         median_dnbr=np.median(values[good]),
                         fraction_gt_02=(values[good]>.2).mean()))
    return pd.DataFrame(rows, columns=['site', 'row', 'col', 'category', 'paired_fraction',
                                       'median_dnbr', 'fraction_gt_02'])


ARCHIVES = {'Reference_dataset.zip': '8ac9fea0d271694b16ddf122f7b48f29',
            '2019_burnedarea_indonesia.zip': 'b6625083cf74e635b2467861340fe240'}


def reference_points(dest, codes=None, crs=None, transform=None, fetch=False):
    """Label interpretasi tahunan 2019. Tidak digunakan untuk menyetel ambang."""
    from urllib.request import urlretrieve
    import geopandas as gpd

    for name, md5 in ARCHIVES.items():
        path = RAW / name
        if fetch and not path.exists():
            tmp = path.with_suffix('.part')
            urlretrieve('https://zenodo.org/records/4551243/files/'+name+'?download=1', tmp)
            if hashlib.md5(tmp.read_bytes()).hexdigest() != md5:
                raise ValueError(name)
            tmp.replace(path)
        if hashlib.md5(path.read_bytes()).hexdigest() != md5:
            raise ValueError(name)
    aoi = gpd.read_file(ROOT/'data/pulang_pisau.geojson').geometry.iloc[0]
    pts = gpd.read_file(RAW/'Reference_dataset.zip').to_crs(4326)
    if (len(pts) != 1298 or not pts.ID.is_unique or not pts.geometry.is_valid.all()
            or not pts.Reference.isin(['YES','NO']).all()):
        raise ValueError('Periksa referensi Zenodo')
    pts = pts.loc[pts.intersects(aoi), ['ID','Reference','geometry']].copy()
    polygons = gpd.read_file(RAW/'2019_burnedarea_indonesia.zip', bbox=aoi.bounds)
    if polygons.crs.to_epsg() != 4326 or not polygons.Class.eq('Burn').all():
        raise ValueError('Periksa proyeksi dan kelas peta pembanding')
    # Do not silently repair invalid features or use a classified polygon as truth.
    print('Poligon bbox / tidak valid:', len(polygons), (~polygons.is_valid).sum())
    pts['longitude'], pts['latitude'] = pts.geometry.x, pts.geometry.y
    if codes is not None:
        xy = pts.to_crs(crs).geometry
        rows, cols = rio.transform.rowcol(transform, xy.x, xy.y)
        pts['category'] = [int(codes[r,c]) if 0 <= r < codes.shape[0] and 0 <= c < codes.shape[1]
                           else 255 for r,c in zip(rows,cols)]
    table = pts.drop(columns='geometry').sort_values('ID')
    table.to_csv(dest/'reference_sites_2019.csv', index=False)
    return table


# Sampel tambahan dipilih setelah pemeriksaan awal. Jangan gunakan untuk kalibrasi.
EXTRA_IDS = {437, 533, 575, 635, 671, 915, 962, 1594}
EXTRA_DATES = ['20190705', '20191127']
SITE_BANDS = {'scl': 'SCL', 'nir08': 'B8A', 'swir22': 'B12', 'swir16': 'B11'}


def site_sources(points):
    """Jendela 620 m di sekitar titik Zenodo. ID 662 berada di tepi 49MHS."""
    for p in points.itertuples():
        tile = 'HS' if p.latitude < -2.79 else 'HU' if p.latitude > -1.805 else 'HT'
        if p.ID == 662:
            tile = 'GS'
        for day in DATES + (EXTRA_DATES if p.ID in EXTRA_IDS else []):
            sat = 'B' if day in ('20190829', '20191107', '20191127') else 'A'
            item = f'S2{sat}_49M{tile}_{day}_0_L2A'
            base = ('https://sentinel-cogs.s3.us-west-2.amazonaws.com/'
                    f'sentinel-s2-l2a-cogs/49/M/{tile}/2019/{int(day[4:6])}/{item}')
            for key, band in SITE_BANDS.items():
                yield p.ID, day, key, f'{p.ID}_{item}_{key}.tif', f'{base}/{band}.tif'


def audit_sites(points, dest=OUT, fetch=False, folder=RAW/'s2_sites'):
    """Hitung ulang indikator titik dari GeoTIFF. Label tahunan tetap berasal dari Zenodo."""
    from collections import defaultdict
    from pyproj import Transformer
    from rasterio.windows import Window

    if len(points) != 30 or not points.ID.is_unique or not EXTRA_IDS.issubset(points.ID):
        raise ValueError('Periksa ID dan jumlah titik Zenodo di Pulang Pisau')
    xy = Transformer.from_crs(4326, 32749, always_xy=True)
    coords = {p.ID: xy.transform(p.longitude, p.latitude) for p in points.itertuples()}
    inputs = list(site_sources(points))
    missing = defaultdict(list)
    for idx, day, key, name, url in inputs:
        if not (folder/name).is_file():
            missing[url].append((idx, name))
    if missing and not fetch:
        raise FileNotFoundError(f'{sum(map(len, missing.values()))} potongan Sentinel-2 belum ada. '
                                'Jalankan python referensi.py --download')
    folder.mkdir(parents=True, exist_ok=True)
    for url, jobs in missing.items():
        with rio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', GDAL_HTTP_MAX_RETRY='2'), rio.open(url) as src:
            if src.crs.to_epsg() != 32749 or src.res != (20, 20):
                raise ValueError(url)
            for idx, name in jobs:
                r, c = src.index(*coords[idx])
                win = Window(c-15, r-15, 31, 31)
                arr = src.read(1, window=win)
                if arr.shape != (31, 31):
                    raise ValueError(name)
                path = folder/name
                tmp = path.with_suffix('.part')
                with rio.open(tmp, 'w', driver='GTiff', width=31, height=31, count=1,
                              crs=src.crs, transform=src.window_transform(win),
                              dtype=arr.dtype, compress='deflate') as dst:
                    dst.write(arr, 1)
                    dst.update_tags(source=url)
                tmp.replace(path)

    manifest, observations, grids = [], [], {}
    layers = {}
    for idx, day, key, name, url in inputs:
        path = folder/name
        with rio.open(path) as src:
            if (src.count != 1 or src.shape != (31, 31) or src.crs.to_epsg() != 32749
                    or src.res != (20, 20) or src.index(*coords[idx]) != (15, 15)
                    or src.tags().get('source') != url or grids.setdefault(idx, src.transform) != src.transform):
                raise ValueError(f'Sumber atau grid titik tidak sesuai untuk {name}')
            arr = src.read(1).astype(float)
            if not np.isfinite(arr).all() or arr.min() < 0 or arr.max() > (11 if key == 'scl' else 65535):
                raise ValueError(name)
            layers.setdefault((idx, day), {})[key] = arr
            manifest.append(dict(file=name, source=url, minimum=arr.min(), maximum=arr.max(),
                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for (idx, day), bands in layers.items():
        scl, n, s, b = (bands[k] for k in SITE_BANDS)
        ok = np.isin(scl, [4, 5]) & (n > 0) & (s > 0) & (b > 0)
        nbr = (n-s)/np.maximum(n+s, 1)
        observations.append(dict(ID=idx, day=day, scl=int(scl[15, 15]), valid_pct=100*ok.mean(),
                                 nbr=nbr[15, 15] if ok[15, 15] else np.nan))
    obs = pd.DataFrame(observations)
    rows = []
    for p in points.itertuples():
        values = obs.loc[obs.ID == p.ID].set_index('day').nbr.dropna().to_dict()
        early = next((d for d in DATES[:2] if d in values), None)
        late = next((d for d in DATES[2:] if d in values), None)
        delta = values[early]-values[late] if early and late else np.nan
        pairs = [values[i]-values[j] for i in values for j in values if i < '20190901' <= j]
        rows.append(dict(ID=p.ID, early=early, late=late, dNBR=delta, extra=p.ID in EXTRA_IDS,
                         valid_pairs=len(pairs), min_dNBR=min(pairs, default=np.nan),
                         max_dNBR=max(pairs, default=np.nan)))
    sites = points.merge(pd.DataFrame(rows), on='ID', validate='one_to_one')
    sites['crosses_threshold'] = ((sites.min_dNBR < .1) & (sites.max_dNBR >= .1)).astype('boolean')
    sites.loc[sites.valid_pairs == 0, 'crosses_threshold'] = pd.NA
    dest.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(manifest).to_csv(dest/'sites_manifest.csv', index=False)
    obs.to_csv(dest/'sites_observations.csv', index=False)
    sites.to_csv(dest/'sites_2019.csv', index=False)
    return sites


def match_sites(sites, data, year_index, crs, transform, dest):
    """Simpan seluruh titik termasuk NoData. Kategori musiman terpisah dari MODIS tahunan."""
    from rasterio.warp import transform as project
    x, y = project('EPSG:4326', crs, sites.longitude.tolist(), sites.latitude.tolist())
    r, c = rio.transform.rowcol(transform, x, y)
    height, width = data['L'].shape[1:]
    inside = (r >= 0) & (c >= 0) & (r < height) & (c < width)
    table = sites.assign(row=r, col=c)
    for field in ['L', 'M', 'full', 'delta']:
        vals = np.full(len(sites), np.nan)
        vals[inside] = data[field][year_index, r[inside], c[inside]]
        table[field] = vals
    good = table.L.notna() & table.M.notna()
    table['category'] = np.where(good, (table.L >= .5).astype(int) + 2*(table.M == 1), 255)
    table.to_csv(dest/'reference_sites_2019.csv', index=False)
    rows = []
    for field, levels in [('category', [0, 1, 2, 3, 255]), ('full', [0, 1, 255])]:
        for level in levels:
            sub = table[table[field].fillna(255) == level]
            rows.append(dict(comparison=field, code=level, points=len(sub),
                             cells=len(sub[['row', 'col']].drop_duplicates()),
                             YES=(sub.Reference == 'YES').sum(), NO=(sub.Reference == 'NO').sum(),
                             paired=sub.dNBR.count(), median_dNBR=sub.dNBR.dropna().median()
                             if sub.dNBR.notna().any() else np.nan))
    pd.DataFrame(rows).to_csv(dest/'reference_summary.csv', index=False)
    return table


def archive_sample():
    layers = []
    for sensor in ['Landsat','MODIS']:
        with rio.open(ROOT/'Dataset'/f'{sensor}_Tahap4_Stack_Biner_2001_2024.tif') as src:
            sig = src.crs, src.transform, src.shape
            if layers and sig != previous:
                raise ValueError(sensor)
            previous = sig
            layers.append(src.read(src.descriptions.index('year_2019') + 1))
    codes = layers[0] + 2*layers[1]
    previous_dir = OUT/'archive'
    previous_dir.mkdir(exist_ok=True)
    sites = reference_points(previous_dir,codes,*sig[:2])
    print(pd.crosstab(sites.Reference, sites.category))
    result = pd.concat([compare_sample(codes, *sig[:2], flag) for flag in [False, True]])
    result.to_csv(OUT/'archive_2019_exploratory.csv', index=False)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', action='store_true')
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    if args.download:
        download()
    inspect()
    points = reference_points(OUT, fetch=args.download)
    audit_sites(points, fetch=args.download)
    print(sentinel().to_string(index=False))
    if args.archive:
        print(archive_sample().groupby('category').median_dnbr.agg(['size','median']))

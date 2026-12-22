"""Gabungkan Landsat dan perbaikan MODIS tanpa mengubah GeoTIFF sumber."""
from calendar import isleap
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio as rio
from rasterio.crs import CRS
from rasterio.warp import reproject, Resampling

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / 'data/gee'
STARTS = range(2001, 2025, 4)
LS = 'land coverage obs L N10 N14 S06 S10 delta'.split()
MOD = ['M', 'full']
FIELDS = LS + MOD
REPAIR = 'PP_MODIS_native_2001_2024.tif'
SPHERE = CRS.from_string('+proj=sinu +R=6371007.181 +units=m +no_defs')
NODATA = -9999


def names(start, stop, fields):
    return [f'{year}_{field}' for year in range(start, stop) for field in fields]


def check_grid(src, grid):
    """Hanya perbaiki label CRS untuk grid MODIS yang terverifikasi."""
    t = src.transform
    native = grid == 'native'
    step = 463.3127165279165 if native else 250.
    ok = src.crs and ('sinusoidal' in src.crs.to_wkt().lower() if native
                      else src.crs.to_epsg() == 6933)
    if (not ok or abs(t.a-step) > 1e-5 or abs(t.e+step) > 1e-5 or t.b or t.d
            or any(abs(z/step-round(z/step)) > 1e-4 for z in (t.c, t.f))):
        raise ValueError(f'CRS, resolusi atau asal grid salah: {src.name}')
    return SPHERE if native else src.crs


def check_schema(src, expected):
    if src.nodata != NODATA or list(src.descriptions) != expected:
        raise ValueError(f'Urutan band atau NoData tidak sesuai: {src.name}')


def read_band(src, index, field):
    a = src.read(index, out_dtype='float32')
    a[a == NODATA] = np.nan
    v = a[np.isfinite(a)]
    if (not v.size or np.isinf(a).any() or v.min() < 0
            or (field != 'obs' and v.max() > 1.00001)
            or (field in MOD and not np.isin(v, [0, 1]).all())):
        raise ValueError(f'Band kosong atau nilai salah: {src.name} {src.descriptions[index-1]}')
    return a


def landsat_inputs(folder, grid, start):
    for prefix in ('PP_LS', 'PP'):
        file = folder/f'{prefix}_{grid}_{start}.tif'
        if file.is_file():
            return [file]
    return [folder/f'PP_LS1_{grid}_{year}.tif' for year in range(start, start+4)]


def modis_input(folder, start):
    if any(folder.glob('PP_PC_MODIS_*.tif')):
        return folder/f'PP_PC_MODIS_{start}.tif'
    raw = folder/f'PP_RAW_MODIS_{start}.tif'
    return raw if raw.is_file() or not (folder/REPAIR).is_file() else folder/REPAIR


def inventory(folder=FOLDER):
    folder = Path(folder)
    rows = []
    for grid in ('native', '250'):
        for start in STARTS:
            files = landsat_inputs(folder, grid, start)
            missing = [p.name for p in files if not p.is_file()]
            mod = modis_input(folder, start)
            rows.append(dict(grid=grid, start=start, landsat=', '.join(p.name for p in files),
                             ls_ready=not missing, missing_ls=', '.join(missing),
                             modis=mod.name, modis_ready=mod.is_file()))
    return pd.DataFrame(rows)


def stack_years(files, grid, start, dest):
    """Susun empat tahun tanpa resampling. Tolak pergeseran grid."""
    if len(files) == 1:
        return files[0]
    target = dest/f'LS_{grid}_{start}.tif'
    tmp = target.with_suffix('.part')
    with rio.open(files[0]) as first:
        tr, dims = first.transform, first.shape
        crs = check_grid(first, grid)
    with rio.open(tmp, 'w', driver='GTiff', count=36, dtype='float32',
                  width=dims[1], height=dims[0], transform=tr, crs=crs,
                  nodata=NODATA, compress='deflate') as out:
        for offset, file in enumerate(files):
            with rio.open(file) as src:
                year = start+offset
                check_schema(src, names(year, year+1, LS))
                if (check_grid(src, grid) != crs or src.shape != dims
                        or not src.transform.almost_equals(tr)):
                    raise ValueError(f'Grid Landsat berubah: {file.name}')
                for j, field in enumerate(LS, 1):
                    a = read_band(src, j, field)
                    idx = offset*len(LS)+j
                    out.write(np.where(np.isfinite(a), a, NODATA), idx)
                    out.set_band_description(idx, f'{year}_{field}')
        out.update_tags(inputs=','.join(p.name for p in files))
    tmp.replace(target)
    return target


def monthly_modis(file, start, dest, audit):
    """Ubah BurnDate/QA bulanan menjadi label M dan full pada grid sumber."""
    if file.name == REPAIR:
        return file
    target = dest/f'MODIS_{start}.tif'
    tmp = target.with_suffix('.part')
    with rio.open(file) as src:
        expected = [f'{y}{m:02d}_{b}' for y in range(start, start+4)
                    for m in range(1, 13) for b in ('BurnDate', 'QA')]
        check_schema(src, expected)
        crs = check_grid(src, 'native')
        with rio.open(tmp, 'w', driver='GTiff', count=8, dtype='int16', crs=crs,
                      width=src.width, height=src.height, transform=src.transform,
                      nodata=NODATA, compress='deflate') as out:
            for offset in range(4):
                year = start+offset
                days = 365 + isleap(year)
                valid = np.zeros((12, *src.shape), dtype=bool)
                burned = np.zeros_like(valid)
                season = np.zeros(src.shape, dtype=bool)
                july = date(year, 7, 1).timetuple().tm_yday
                dec = date(year, 12, 1).timetuple().tm_yday
                for month in range(12):
                    idx = offset*24+2*month+1
                    day, qa = src.read([idx,idx+1], masked=True, out_dtype='float32').filled(NODATA)
                    day = np.nan_to_num(day, nan=NODATA)
                    qa = np.nan_to_num(qa, nan=NODATA)
                    present = (day != NODATA) & (qa != NODATA)
                    if np.any(present & ((day < 0) | (day > days) | (qa < 0) | (qa > 255)
                                         | (day != np.floor(day)) | (qa != np.floor(qa)))):
                        raise ValueError(f'Nilai BurnDate/QA salah: {year}-{month+1}')
                    good = present & ((qa.astype('int32') & 7) == 3)
                    valid[month] = good
                    burned[month] = good & (day > 0)
                    if 6 <= month < 11:
                        season |= good & (day >= july) & (day < dec)
                    audit.append(dict(year=year, month=month+1, observed=int(present.sum()),
                                      valid=int(good.sum()), positive=int(burned[month].sum()),
                                      negative=int((good & (day == 0)).sum()), source=file.name))
                for j, (name, sl) in enumerate([('M', slice(6,11)), ('full', slice(None))]):
                    complete = valid[sl].all(axis=0)
                    hit = season if name == 'M' else burned.any(axis=0)
                    result = np.where(complete, hit, NODATA).astype('int16')
                    out.write(result, offset*2+j+1)
                    out.set_band_description(offset*2+j+1, f'{year}_{name}')
            out.update_tags(source=file.name, excluded_year=src.tags().get('excluded_year','none'))
    tmp.replace(target)
    return target


def combine_block(src, mod, grid, start, target):
    crs = check_grid(src, grid)
    fields = LS if src.count == 36 else FIELDS
    check_schema(src, names(start, start+4, fields))
    # Only M/full are transferred. Use the same nearest neighbour for every year.
    profile = dict(driver='GTiff', crs=crs, transform=src.transform, height=src.height,
                   width=src.width, dtype='float32', count=44, nodata=NODATA, compress='deflate')
    stats = []
    tmp = target.with_suffix('.part')
    with rio.open(tmp, 'w', **profile) as out:
        for year in range(start, start+4):
            excluded = mod.tags().get('excluded_year') == str(year)
            row = dict(grid=grid, year=year, source=Path(src.name).name,
                       modis=mod.tags().get('source', Path(mod.name).name),
                       corrected_crs=src.crs != crs)
            for j, field in enumerate(FIELDS):
                if excluded and field in MOD:
                    out.write(np.full(src.shape, NODATA, dtype='float32'), (year-start)*11+j+1)
                    out.set_band_description((year-start)*11+j+1, f'{year}_{field}')
                    row[field] = 0
                    valid_m = np.zeros(src.shape, dtype=bool)
                    continue
                if field in LS:
                    a = read_band(src, (year-start)*len(fields)+j+1, field)
                    if field == 'land':
                        land = a >= .5
                    if field == 'L':
                        valid_l = np.isfinite(a)
                else:
                    raw = read_band(mod, mod.descriptions.index(f'{year}_{field}')+1, field)
                    a = np.full(src.shape, np.nan, dtype='float32')
                    reproject(raw, a, src_transform=mod.transform, src_crs=SPHERE,
                              src_nodata=np.nan, dst_transform=src.transform, dst_crs=crs,
                              dst_nodata=np.nan, resampling=Resampling.nearest)
                    a[~land] = np.nan
                    if field == 'M':
                        valid_m = np.isfinite(a)
                        seasonal = a
                    elif np.any((seasonal == 1) & (a == 0)):
                        raise ValueError(f'{year} MODIS musiman positif tetapi tahunan negatif')
                row[field] = int(np.isfinite(a).sum())
                if not row[field]:
                    raise ValueError(f'{grid} {year}_{field} kosong sesudah penyelarasan')
                idx = (year-start)*11+j+1
                out.write(np.where(np.isfinite(a), a, NODATA), idx)
                out.set_band_description(idx, f'{year}_{field}')
            row['common'] = int((valid_l & valid_m).sum())
            if not row['common'] and not excluded:
                raise ValueError(f'{grid} {year} tanpa sel valid bersama')
            stats.append(row)
        out.update_tags(landsat=Path(src.name).name, modis=mod.tags().get('source',REPAIR),
                        excluded_year=mod.tags().get('excluded_year','none'))
    tmp.replace(target)
    return stats


def prepare_grids(folder=FOLDER, end_year=2024):
    """Gabung blok lengkap dan laporkan input yang masih kurang."""
    folder = Path(folder)
    dest = folder/'merged'
    dest.mkdir(exist_ok=True)
    status = inventory(folder).query("start <= @end_year")
    missing = list(status.loc[~status.ls_ready, 'missing_ls'])
    missing += status.loc[~status.modis_ready, 'modis'].unique().tolist()
    if missing:
        print('Menunggu ekspor GEE', ', '.join(missing))
    stats, audit = [], []
    done = {'native': 0, '250': 0}
    starts = range(2001, end_year+1, 4)
    for year in starts:
        ls = {}
        for grid in done:
            files = landsat_inputs(folder, grid, year)
            if all(p.is_file() for p in files):
                ls[grid] = stack_years(files, grid, year, dest)
        raw = modis_input(folder, year)
        if not raw.is_file():
            continue
        file = monthly_modis(raw, year, dest, audit)
        if audit:
            pd.DataFrame(audit).to_csv(dest/'modis_monthly.csv', index=False)
        with rio.open(file) as mod:
            check_grid(mod, 'native')
            check_schema(mod, names(2001, 2025, MOD) if file.name == REPAIR
                         else names(year, year+4, MOD))
            for grid, path in ls.items():
                target = dest/f'PP_{grid}_{year}.tif'
                with rio.open(path) as src:
                    stats.extend(combine_block(src, mod, grid, year, target))
                done[grid] += 1
    if stats:
        pd.DataFrame(stats).to_csv(dest/'merge_audit.csv', index=False)
    return [g for g, count in done.items() if count == len(starts)]


if __name__ == '__main__':
    print('Grid lengkap', prepare_grids())

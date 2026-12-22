"""Gabungkan Landsat dan perbaikan MODIS tanpa mengubah GeoTIFF sumber."""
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


def source(folder, grid, start):
    ls = folder/f'PP_LS_{grid}_{start}.tif'
    return ls if ls.is_file() else folder/f'PP_{grid}_{start}.tif'


def inventory(folder=FOLDER):
    folder = Path(folder)
    rows = []
    for grid in ('native', '250'):
        for year in STARTS:
            file = source(folder, grid, year)
            rows.append(dict(grid=grid, start=year, landsat=file.name if file.is_file()
                             else f'PP_LS_{grid}_{year}.tif', ls_ready=file.is_file(),
                             modis_ready=(folder/REPAIR).is_file()))
    return pd.DataFrame(rows)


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
            row = dict(grid=grid, year=year, source=Path(src.name).name,
                       corrected_crs=src.crs != crs)
            for j, field in enumerate(FIELDS):
                if field in LS:
                    a = read_band(src, (year-start)*len(fields)+j+1, field)
                    if field == 'land':
                        land = a >= .5
                    if field == 'L':
                        valid_l = np.isfinite(a)
                else:
                    raw = read_band(mod, (year-2001)*2+MOD.index(field)+1, field)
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
            if not row['common']:
                raise ValueError(f'{grid} {year} tanpa sel valid bersama')
            stats.append(row)
        out.update_tags(landsat=Path(src.name).name, modis=REPAIR)
    tmp.replace(target)
    return stats


def prepare_grids(folder=FOLDER):
    """Bangun ulang blok yang sudah tersedia. Jangan gunakan keluaran lama untuk input hilang."""
    folder = Path(folder)
    dest = folder/'merged'
    status = inventory(folder)
    missing = status.loc[~status.ls_ready, 'landsat'].tolist()
    if not (folder/REPAIR).is_file():
        missing.insert(0, REPAIR)
    if missing:
        print('Menunggu ekspor GEE', ', '.join(missing))
    if not (folder/REPAIR).is_file() or not status.ls_ready.any():
        return []
    dest.mkdir(exist_ok=True)
    stats, ready = [], []
    with rio.open(folder/REPAIR) as mod:
        check_grid(mod, 'native')
        check_schema(mod, names(2001, 2025, MOD))
        for grid in ('native', '250'):
            done = 0
            for year in STARTS:
                path = source(folder, grid, year)
                if not path.is_file():
                    continue
                target = dest/f'PP_{grid}_{year}.tif'
                with rio.open(path) as src:
                    stats.extend(combine_block(src, mod, grid, year, target))
                done += 1
            if done == len(STARTS):
                ready.append(grid)
    pd.DataFrame(stats).to_csv(dest/'merge_audit.csv', index=False)
    return ready


if __name__ == '__main__':
    print('Grid lengkap', prepare_grids())

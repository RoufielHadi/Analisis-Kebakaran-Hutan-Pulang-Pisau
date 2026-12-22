"""Kesepakatan label kebakaran. Jalankan dari repositori setelah ekspor GEE."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio as rio
from pyproj import Geod
from rasterio.features import geometry_mask
from rasterio.warp import reproject, transform_geom, Resampling
from shapely.geometry import shape, box

from gabung_gee import FIELDS, FOLDER, SPHERE, prepare_grids
from referensi import (HANSEN, OUT, RAW, ROOT, audit_sites, compare_sample, inspect,
                       match_sites, reference_points)

YEARS = range(2001, 2025)
GEOM = json.loads((ROOT / 'data/pulang_pisau.geojson').read_text())['geometry']
GEOD = Geod(ellps='WGS84')


def domain(src):
    poly = shape(transform_geom('EPSG:4326', src.crs, GEOM))
    if not poly.is_valid or not box(*src.bounds).covers(poly):
        raise ValueError('Geometri tidak valid atau raster terpotong')
    return geometry_mask([poly], src.shape, src.transform, invert=True)


def read_grid(folder, grid, years=YEARS):
    stacks = {name: [] for name in FIELDS}
    signature = None
    excluded = set()
    for start in years[::4]:
        with rio.open(folder / f'PP_{grid}_{start}.tif') as src:
            if start == 2021 and src.tags().get('excluded_year') == '2023':
                excluded.add(2023)
            key = src.crs, src.transform, src.shape
            if signature is None:
                signature = key
                mask = domain(src)
                size = abs(src.transform.determinant) / 1e4
                if grid == '250' and (src.crs.to_epsg() != 6933 or abs(size-6.25) > .001):
                    raise ValueError('Grid EPSG:6933 250 m diperlukan')
                if grid == 'native' and (src.crs != SPHERE or not 21 < size < 22):
                    raise ValueError('Grid asli MODIS diperlukan')
                if abs(mask.sum()*size/965090 - 1) > .03:
                    raise ValueError('Periksa cakupan terhadap BPS 2022')
            expected = [f'{y}_{k}' for y in range(start, start+4) for k in FIELDS]
            if key != signature or src.nodata != -9999 or list(src.descriptions) != expected:
                raise ValueError(f'Grid, NoData atau band tidak sesuai: {src.name}')
            for i, name in enumerate(expected, 1):
                field = name.split('_')[1]
                data = src.read(i, masked=True).filled(np.nan)
                data[~mask] = np.nan
                values = data[np.isfinite(data)]
                if (np.any(values < 0) or (field != 'obs' and np.any(values > 1.00001))
                        or (field in ('M', 'full') and not np.isin(values, [0,1]).all())):
                    raise ValueError(name)
                stacks[field].append(data)
    for i, year in enumerate(years):
        valid = np.isfinite(stacks['M'][i]) & np.isfinite(stacks['L'][i])
        if year in excluded and not np.isfinite(stacks['M'][i]).any() and not np.isfinite(stacks['full'][i]).any():
            continue
        if not valid.any() or not np.isfinite(stacks['full'][i]).any():
            raise ValueError(f'Periksa MODIS dan cakupan bersama {grid} {year}')
    return {k: np.stack(v) for k, v in stacks.items()}, mask, signature, size


def agreement(a, b, valid):
    n = np.bincount((a[valid].astype('uint8') + 2*b[valid].astype('uint8')), minlength=4)
    union = n[1:].sum()
    return dict(valid=int(n.sum()), neither=n[0], only_L=n[1], only_M=n[2], both=n[3],
                iou=n[3]/union if union else np.nan,
                dice=2*n[3]/(union+n[3]) if union else np.nan)


def warp_labels(data, signature, target):
    crs, transform, _ = signature
    return reproject(data.astype('uint8'), np.zeros(target.shape, 'uint8'),
                     src_transform=transform, src_crs=crs, dst_transform=target.transform,
                     dst_crs=target.crs, resampling=Resampling.nearest)[0]


def hansen(a, b, valid, signature, dest, minimum=20):
    # Recompute recurrence through 2023. Keep loss area on native geographic cells.
    last = min(23, len(valid))
    while last and not valid[last-1].any():
        last -= 1
    use = valid[:last].sum(0) >= minimum
    left, right = [x[:last].sum(0) >= 2 for x in (a,b)]
    zone = np.where(use, 1 + left.astype('uint8') + 2*right, 0)
    i = YEARS.index(2015)
    events = np.where(valid[i], a[i].astype('uint8') + 2*b[i], 255)
    return summarize_loss(zone, signature, dest, events, last)


def summarize_loss(zone=None, signature=None, dest=OUT, events=None, last=23):
    """Luas pada piksel asli Hansen. Kode 0 di luar domain, 1 di luar zona berulang."""
    dest.mkdir(parents=True, exist_ok=True)
    with rio.open(RAW / HANSEN.format('lossyear')) as src:
        loss = src.read(1)
        if loss.min() < 0 or loss.max() > 23 or src.crs.to_epsg() != 4326:
            raise ValueError('Periksa versi dan CRS Hansen')
        loss[loss > last] = 0
        group = (warp_labels(zone, signature, src) if zone is not None
                 else np.ones(src.shape, dtype='uint8'))
        group[~domain(src)] = 0
        for band in ('datamask', 'treecover2000'):
            with rio.open(RAW / HANSEN.format(band)) as layer:
                if (src.crs, src.transform, src.shape) != (layer.crs, layer.transform, layer.shape):
                    raise ValueError(band)
                if band == 'datamask':
                    group[layer.read(1) != 1] = 0
                else:
                    cover = layer.read(1)
        tr = src.transform
        areas = np.array([abs(GEOD.geometry_area_perimeter(
            box(*(tr*(0,row+1)), *(tr*(1,row))))[0])/1e4 for row in range(src.height)])
        if events is not None:
            # Tahun 2015 bisa kosong meski sel memiliki 20 tahun valid.
            codes = warp_labels(events, signature, src)
            eligible = (group > 0) & (cover >= 30)
            seq = []
            for code in (0, 1, 2, 3, 255):
                subset = eligible & (codes == code)
                area = subset.sum(1) @ areas
                lost = (subset & (loss == 16)).sum(1) @ areas
                seq.append(dict(category_2015=code, eligible_ha=area, loss_2016_ha=lost,
                                fraction=lost/area if area else np.nan))
            pd.DataFrame(seq).to_csv(dest/'sequence_2015_2016.csv', index=False)

    zones = {'L':[2,4], 'M':[3,4], 'both':[4], 'union':[2,3,4],
             'outside':[1], 'all':[1,2,3,4]}
    rows, sensitivity = [], []
    for threshold in (10, 30, 50):
        summary = np.zeros((5, 24))
        for row, weight in enumerate(areas):
            group_row = np.where(cover[row] >= threshold, group[row], 0)
            idx = group_row*24 + loss[row]
            summary += weight*np.bincount(idx, minlength=120).reshape(5, 24)
        total = summary[1:, 1:].sum()
        for name, groups in zones.items():
            if zone is None and name != 'all':
                continue
            values = summary[groups].sum(0)
            area, lost = values.sum(), values[1:].sum()
            rate = lost/area if area else np.nan
            sensitivity.append(dict(zone=name, end_year=2000+last, treecover2000_min_pct=threshold,
                                    eligible_ha=area, **{f"loss_2001_{2000+last}_ha":lost},
                                    loss_pct=100*rate, loss_2016_ha=values[16]))
            if threshold == 30:
                for year, ha in enumerate(values[1:last+1], 2001):
                    rows.append(dict(zone=name, end_year=2000+last, year=year, loss_ha=ha, eligible_ha=area,
                                     total_loss_ha=lost, share=lost/total if total else np.nan, rate=rate))
    frame = pd.DataFrame(rows)
    tests = pd.DataFrame(sensitivity)
    if zone is None:
        tests.drop(columns='zone').to_csv(dest/'hansen_sensitivity_aoi.csv', index=False)
        control = frame[['year', 'loss_ha']]
        control.to_csv(dest/'hansen_aoi_2001_2023.csv', index=False)
        return control
    tests.to_csv(dest/'hansen_sensitivity.csv', index=False)
    frame.to_csv(dest/'hansen.csv', index=False)
    return frame


def available_grids(folder=FOLDER, end_year=2024):
    return prepare_grids(folder, end_year)


def analyze(grid, folder=None, sites=None, output=OUT, end_year=2024):
    if end_year not in (2020, 2024):
        raise ValueError("Lengkapi blok empat tahun hingga 2020 atau 2024")
    years = range(2001, end_year+1)
    min_valid = 20 if end_year == 2024 else 16
    if folder is None:
        if grid not in available_grids(end_year=end_year):
            raise FileNotFoundError(f'Grid {grid} belum lengkap')
        folder = FOLDER/'merged'
    data, mask, signature, ha = read_grid(Path(folder), grid, years)
    dest = output / grid
    dest.mkdir(parents=True, exist_ok=True)
    crs, tr, dims = signature
    audit = dict(end_year=end_year, min_valid=min_valid, crs=crs.to_wkt(), transform=list(tr), dimensions=dims,
                 vector_ha=abs(GEOD.geometry_area_perimeter(shape(GEOM))[0])/1e4,
                 grid_ha=float(mask.sum()*ha), cells=int(mask.sum()), bps2022_ha=965090)
    records, annual, hist, classes = [], [], [], []
    primary = np.isfinite(data['L']) & np.isfinite(data['M'])
    audit["excluded_years"] = [y for y, g in zip(years, primary) if not g.any()]
    for name, arr in [('L',np.isfinite(data['L'])), ('M',np.isfinite(data['M'])), ('common',primary)]:
        for n, count in enumerate(np.bincount(arr.sum(0)[mask], minlength=len(years)+1)):
            hist.append(dict(sensor=name, years=n, cells=count))
    for i, y in enumerate(years):
        good = primary[i]
        if not good.any():
            annual.append(dict(year=y, valid=0, valid_L=int(np.isfinite(data['L'][i]).sum()),
                               valid_M=0, valid_full=0, valid_matched_full=0))
            continue
        item = agreement(data['L'][i]>=.5, data['M'][i]==1, good)
        annual.append(dict(year=y, **item, valid_L=int(np.isfinite(data['L'][i]).sum()),
                           valid_M=int(np.isfinite(data['M'][i]).sum()),
                           valid_full=int(np.isfinite(data['full'][i]).sum()),
                           valid_matched_full=int((good & np.isfinite(data['full'][i])).sum()),
                           mean_obs=np.nanmean(data['obs'][i][good]),
                           mean_L_fraction=data['L'][i][good].mean(),
                           L_ha=ha*(item['both']+item['only_L']),
                           M_ha=ha*(item['both']+item['only_M'])))
    modes = [('L','M',.5), ('L','M',.25), ('L','M',.75)]
    for field, alt in [('L','full'), ('delta','M')]:
        matched = primary & np.isfinite(data[field]) & np.isfinite(data[alt])
        modes.extend([('L','M',.5,matched,field+alt+'_control'),
                      (field,alt,.5,matched,field+alt)])
    modes += [(k,'M',.5) for k in ['N10','N14','S06','S10']]
    for i, mode in enumerate(modes):
        l, m, threshold = mode[:3]
        valid = mode[3] if len(mode)>3 else primary & np.isfinite(data[l])
        label = mode[4] if len(mode)>3 else f'{l}_{m}_{threshold}'
        a, b = (data[l]>=threshold)&valid, (data[m]==1)&valid
        x, y, n = a.sum(0), b.sum(0), valid.sum(0)
        for minimum in (16, 20, 24) if end_year == 2024 else (16, 20):
            keep = n >= minimum
            for k in [1,2,5]:
                records.append(dict(scenario=label, minimum=minimum, F=k,
                                    **agreement(x>=k,y>=k,keep)))
        if i == 0:
            keep = n >= min_valid
            shared = (a & b).sum(0)
            same = shared > 0
            audit['recurrence'] = [
                dict(k=k, per_product=int((keep & (x >= k) & (y >= k)).sum()),
                     same_years=int((keep & (shared >= k)).sum())) for k in (1, 2, 5)]
            audit['different_years_only'] = int((keep & (x>0) & (y>0) & ~same).sum())
            audit['same_year'] = int((keep & same).sum())
            for name, freq in [('L',x),('M',y)]:
                for k,count in enumerate(np.bincount(np.digitize(freq[keep],[1,2,5,9]),minlength=5)):
                    classes.append(dict(sensor=name, lower=[0,1,2,5,9][k], cells=count, area_ha=count*ha))
            with rio.open(dest/'frequency.tif', 'w', driver='GTiff', width=dims[1], height=dims[0],
                          count=3, crs=crs, transform=tr, dtype='uint8', nodata=255, compress='deflate') as out:
                for j, (name, values) in enumerate([('L',x),('M',y),('years',n)],1):
                    out.write(np.where(mask if j==3 else keep,values,255).astype('uint8'),j)
                    out.set_band_description(j,name)
            if sites is None:
                sites = audit_sites(reference_points(output), dest=output)
            idx = YEARS.index(2019)
            codes = np.where(valid[idx], a[idx].astype('uint8') + 2*b[idx], 255)
            match_sites(sites, data, idx, crs, tr, dest)
            paired = pd.concat([compare_sample(codes, crs, tr, flag) for flag in (False,True)])
            paired.to_csv(dest/'sentinel_2019.csv', index=False)
            hansen(a,b,valid,signature,dest,min_valid)
    (dest/'domain.json').write_text(json.dumps(audit, indent=2))
    for filename, rows in [('annual',annual), ('sensitivity',records), ('coverage',hist), ('classes',classes)]:
        pd.DataFrame(rows).to_csv(dest/f'{filename}.csv',index=False)
    return pd.DataFrame(annual), pd.DataFrame(records)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--end-year', type=int, choices=[2020, 2024], default=2024)
    end = parser.parse_args().end_year
    dest = OUT if end == 2024 else OUT/'sementara_2001_2020'
    inspect()
    summarize_loss()
    sites = audit_sites(reference_points(OUT))
    for grid in available_grids(end_year=end):
        print(grid, analyze(grid, folder=FOLDER/'merged', sites=sites, output=dest, end_year=end)[0].to_string(index=False))

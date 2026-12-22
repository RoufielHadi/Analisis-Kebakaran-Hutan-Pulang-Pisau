"""Export public map previews and statistics from the audited local analysis."""
import csv
import json
from pathlib import Path

import numpy as np
from PIL import Image
from rasterio.transform import array_bounds
from rasterio.warp import Resampling, calculate_default_transform, reproject, transform_bounds

from analisis_raster import FOLDER, YEARS, read_grid

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output/v2'
MAPS = ROOT / 'assets/annual'
PALETTE = np.array([
    [0, 0, 0, 0], [207, 85, 39, 230], [200, 150, 34, 230],
    [115, 39, 86, 245], [63, 110, 126, 230], [131, 91, 57, 235],
], dtype='uint8')


def rows(path):
    with path.open(encoding='utf-8', newline='') as src:
        return list(csv.DictReader(src))


def number(value):
    return float(value) if value else None


def main():
    fields, _, (crs, transform, shape), _ = read_grid(FOLDER / 'merged', '250')
    bounds = array_bounds(*shape, transform)
    dst_crs = 'EPSG:3857'
    dst, width, height = calculate_default_transform(crs, dst_crs, shape[1], shape[0], *bounds)
    west, south, east, north = transform_bounds(dst_crs, 'EPSG:4326', *array_bounds(height, width, dst))
    annual = {int(row['year']): row for row in rows(OUT / '250/annual.csv')}
    MAPS.mkdir(parents=True, exist_ok=True)
    timeline = []
    for i, year in enumerate(YEARS):
        landsat, modis = fields['L'][i], fields['M'][i]
        valid_l, valid_m = np.isfinite(landsat), np.isfinite(modis)
        l, m = landsat >= .5, modis == 1
        common = valid_l & valid_m
        codes = np.where(common, l.astype('uint8') + 2*m, 0).astype('uint8')
        codes[l & ~valid_m] = 4
        codes[m & ~valid_l] = 5
        row = annual[year]
        assert int(common.sum()) == int(row['valid'])
        for code, name in enumerate(('neither', 'only_L', 'only_M', 'both')):
            assert int(((codes == code) & common).sum()) == int(number(row[name]) or 0)
        image = np.zeros((height, width), dtype='uint8')
        reproject(codes, image, src_transform=transform, src_crs=crs,
                  dst_transform=dst, dst_crs=dst_crs, resampling=Resampling.nearest)
        Image.fromarray(PALETTE[image]).save(MAPS / f'{year}.png', optimize=True)
        timeline.append({'year': year, 'valid': int(row['valid']),
                         'iou': number(row['iou']), 'dice': number(row['dice']),
                         'L_ha': number(row['L_ha']), 'M_ha': number(row['M_ha'])})
    points = [{'id': int(row['ID']), 'label': row['Reference'], 'lat': float(row['latitude']),
               'lon': float(row['longitude']), 'category': int(row['category'])}
              for row in rows(OUT / '250/reference_sites_2019.csv')]
    summary = rows(OUT / 'ringkasan_grid.csv')
    payload = dict(bounds=[[south, west], [north, east]], timeline=timeline,
                   reference={'year': 2019, 'points': points}, summary=summary)
    (ROOT / 'data/dashboard.json').write_text(json.dumps(payload, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()

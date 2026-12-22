"""Buat salinan lokal siap tempel dengan geometri OSM dari repositori."""
import json
from pathlib import Path
from shapely.geometry import shape
from pyproj import Geod


def prepare():
    root = Path(__file__).resolve().parent
    feature = json.loads((root/'data/pulang_pisau.geojson').read_text())
    poly = shape(feature['geometry'])
    ha = abs(Geod(ellps='WGS84').geometry_area_perimeter(poly)[0])/10000
    if not poly.is_valid or feature['properties']['osm_id'] != 16179714 or abs(ha/965090-1) > .03:
        raise ValueError('Periksa geometri OpenStreetMap dan luas BPS 2022')
    script = root/'gee/landsat_modis_fire_pipeline.js'
    source = script.read_text(encoding='utf8')
    marker = 'var boundary = '
    lines = source.splitlines(keepends=True)
    positions = [i for i, line in enumerate(lines) if line.startswith(marker)]
    if len(positions) != 1:
        raise ValueError('Periksa deklarasi batas GEE')
    geometry = json.dumps(feature['geometry'], separators=(',', ':'))
    inline = 'ee.FeatureCollection([ee.Feature(ee.Geometry(' + geometry + '))])'
    lines[positions[0]] = marker + inline + ';\n'
    body = ''.join(lines)
    if body != source:
        script.write_text(body, encoding='utf8')
    dest = root/'data/gee'
    dest.mkdir(exist_ok=True, parents=True)
    ready = dest/'Pulang_Pisau_GEE.js'
    ready.write_text(body, encoding='utf8')
    print(ready, round(ha, 1), 'ha')


if __name__ == '__main__':
    prepare()
